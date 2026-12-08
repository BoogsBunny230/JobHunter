# backend/agents/base_agent.py
import logging
import os
import re
import unicodedata
from abc import ABC, abstractmethod
from datetime import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

import requests

if TYPE_CHECKING:
    from server import ConnectionManager

from core.browser_manager import BrowserManager
from core.database import DatabaseManager
from core.extractor import LocalVacancyExtractor

logger = logging.getLogger(__name__)

MEXICO_STATES: List[str] = [
    "Aguascalientes", "Baja California", "Baja California Sur", "Campeche",
    "Chiapas", "Chihuahua", "Ciudad de México", "Coahuila", "Colima",
    "Durango", "Estado de México", "Guanajuato", "Guerrero", "Hidalgo",
    "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
    "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa",
    "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán",
    "Zacatecas",
]


def slugify_es(text: str) -> str:
    """Convierte un texto en español a slug URL sin acentos ni símbolos."""
    normalized = unicodedata.normalize("NFKD", (text or "").strip().lower())
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug


class BaseAgent(ABC):
    AGENT_NAME: str = 'base_agent'
    REQUIRES_COOKIES: bool = False
    EXTRACTION_API_URL: Optional[str] = os.getenv("EXTRACTION_API_URL")
    DEFAULT_KEYWORDS: str = ""

    def __init__(
        self,
        db_manager: DatabaseManager,
        connection_manager: 'ConnectionManager',
        headless: bool = True,
        search_config: Optional[Dict[str, Any]] = None,
    ):
        self.db_manager = db_manager
        self.browser_manager = BrowserManager(headless=headless)
        self.connection_manager = connection_manager
        self.extractor = LocalVacancyExtractor(db_manager)
        self._is_running = False
        self.last_error: Optional[str] = None

        defaults = self.get_default_search_config()
        cfg = search_config or {}
        self.search_config: Dict[str, Any] = {
            "keywords": cfg.get("keywords") if cfg.get("keywords") is not None else defaults["keywords"],
            "states": cfg.get("states") if cfg.get("states") is not None else defaults["states"],
            "days_ago": int(cfg.get("days_ago") or defaults["days_ago"]),
            "max_pages": int(cfg.get("max_pages") if cfg.get("max_pages") is not None else defaults["max_pages"]),
        }
        self.recent_logs: List[Dict[str, Any]] = []
        self.stats: Dict[str, Any] = {
            "found": 0,
            "saved": 0,
            "skipped": 0,
            "current_state": "",
            "current_page": 0,
        }

    @classmethod
    def get_default_search_config(cls) -> Dict[str, Any]:
        return {
            "keywords": cls.DEFAULT_KEYWORDS,
            "states": [],
            "days_ago": 3,
            "max_pages": 5,
        }

    @property
    def driver(self):
        """Devuelve la instancia actual del driver desde el BrowserManager."""
        return self.browser_manager.driver

    def broadcast_status(self, status: str, error: Optional[str] = None):
        """Notifica el estado del agente a los clientes WebSocket conectados (thread-safe)."""
        if self.connection_manager:
            payload: Dict[str, Any] = {
                "agent_name": self.AGENT_NAME,
                "status": status,
                "stats": dict(self.stats),
            }
            if error:
                payload["error"] = error
            self.connection_manager.broadcast_threadsafe({
                "type": "status_update",
                "payload": payload
            })

    def emit_log(self, message: str, level: str = "info"):
        """Registra un log en el historial del agente y lo transmite por WebSocket."""
        entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "level": level,
            "message": message,
        }
        self.recent_logs.append(entry)
        if len(self.recent_logs) > 60:
            self.recent_logs = self.recent_logs[-60:]

        log_fn = getattr(logger, level, logger.info)
        log_fn(f"[{self.AGENT_NAME}] {message}")

        if self.connection_manager:
            self.connection_manager.broadcast_threadsafe({
                "type": "agent_log",
                "payload": {
                    "agent_name": self.AGENT_NAME,
                    **entry,
                    "stats": dict(self.stats),
                },
            })

    def broadcast_progress(self):
        """Envía actualización de métricas actuales al frontend."""
        if self.connection_manager:
            self.connection_manager.broadcast_threadsafe({
                "type": "agent_log",
                "payload": {
                    "agent_name": self.AGENT_NAME,
                    "timestamp": datetime.now().strftime("%H:%M:%S"),
                    "level": "progress",
                    "message": "",
                    "stats": dict(self.stats),
                },
            })

    def _call_external_extraction_api(self, text: str, timeout: int = 8) -> Optional[Dict[str, Any]]:
        """Consulta una API externa de extracción únicamente si EXTRACTION_API_URL está configurada."""
        if not self.EXTRACTION_API_URL or not text:
            return None
        try:
            response = requests.post(self.EXTRACTION_API_URL, json={"text": text}, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except (requests.exceptions.RequestException, ValueError) as e:
            logger.warning(f"API externa de extracción no disponible, usando extractor local: {e}")
            return None

    def extract_and_merge(self, scraped_data: Dict[str, Any], sitio_web: str) -> Dict[str, Any]:
        """Enriquece los datos extraídos del portal usando la API externa (si existe) o el extractor local."""
        final_data = scraped_data.copy()
        final_data['sitio_web'] = sitio_web

        text = scraped_data.get('descripcion_cruda') or ''
        api_data = self._call_external_extraction_api(text)
        if not api_data:
            api_data = self.extractor.extract(
                puesto=scraped_data.get('puesto') or '',
                descripcion_cruda=text,
            )

        if not api_data:
            return final_data

        for field in ('puesto', 'empresa', 'tipo_contrato', 'nivel_experiencia'):
            if final_data.get(field) is None:
                final_data[field] = api_data.get(field)

        if not final_data.get('modalidad_trabajo') and api_data.get('modalidad_trabajo'):
            final_data['modalidad_trabajo'] = api_data.get('modalidad_trabajo')

        ubicacion_api = api_data.get('ubicacion') or {}
        if final_data.get('pais') is None:
            final_data['pais'] = ubicacion_api.get('pais')
        if final_data.get('estado') is None:
            final_data['estado'] = ubicacion_api.get('estado')
        if final_data.get('ciudad') is None:
            final_data['ciudad'] = ubicacion_api.get('ciudad')

        exp_api = api_data.get('anios_experiencia_requeridos') or {}
        if final_data.get('anios_exp_min') is None:
            final_data['anios_exp_min'] = exp_api.get('minimo')
        if final_data.get('anios_exp_max') is None:
            final_data['anios_exp_max'] = exp_api.get('maximo')

        salario_api = api_data.get('salario_ofrecido') or {}
        if final_data.get('salario_min') is None:
            final_data['salario_min'] = salario_api.get('minimo')
        if final_data.get('salario_max') is None:
            final_data['salario_max'] = salario_api.get('maximo')
        if final_data.get('salario_moneda') is None:
            final_data['salario_moneda'] = salario_api.get('moneda')
        if final_data.get('salario_periodicidad') is None:
            final_data['salario_periodicidad'] = salario_api.get('periodicidad')

        educacion_api = api_data.get('educacion_requerida') or {}
        if final_data.get('nivel_educacion') is None:
            final_data['nivel_educacion'] = educacion_api.get('nivel')
        final_data['areas_educacion'] = educacion_api.get('area') or []

        final_data['habilidades_blandas'] = api_data.get('habilidades_blandas') or []
        final_data['prestaciones_beneficios'] = api_data.get('prestaciones_beneficios') or []
        final_data['idiomas'] = api_data.get('idiomas') or []

        ht_api = api_data.get('habilidades_tecnicas') or {}
        habilidades_final: Dict[str, list] = {}
        for cat, sub_cat in ht_api.items():
            if isinstance(sub_cat, list) and sub_cat:
                habilidades_final[cat] = sub_cat
            elif isinstance(sub_cat, dict):
                for sub_key, skills in sub_cat.items():
                    if isinstance(skills, list) and skills:
                        habilidades_final[sub_key] = skills
        final_data['habilidades_tecnicas'] = habilidades_final
        return final_data

    def _setup_hook(self):
        """Hook opcional para configuración adicional del driver antes de scrape()."""
        pass

    def run(self):
        """Método principal que ejecuta el ciclo de vida del agente."""
        self._is_running = True
        self.last_error = None
        self.recent_logs = []
        self.stats = {"found": 0, "saved": 0, "skipped": 0, "current_state": "", "current_page": 0}

        try:
            self.broadcast_status('running')
            self.emit_log(
                f"Iniciando agente (keywords='{self.search_config.get('keywords') or 'default'}', "
                f"días={self.search_config.get('days_ago')}, máx_páginas={self.search_config.get('max_pages')})."
            )
            self.browser_manager.setup_driver()
            self._setup_hook()
            self.scrape()
            self.emit_log(
                f"Finalizado. Encontradas: {self.stats['found']} | Guardadas: {self.stats['saved']} | Existentes: {self.stats['skipped']}."
            )
            self.broadcast_status('stopped')

        except Exception as e:
            self.last_error = str(e)
            self.emit_log(f"Error fatal: {e}", level="error")
            self.broadcast_status('error', error=self.last_error)
        finally:
            try:
                self.browser_manager.quit()
            except Exception as quit_err:
                logger.warning(f"Error cerrando navegador de {self.AGENT_NAME}: {quit_err}")
            self._is_running = False
            logger.info(f"Agente {self.AGENT_NAME} finalizado.")

    @abstractmethod
    def scrape(self):
        pass

    def stop(self):
        self._is_running = False
        self.emit_log("Señal de detención recibida.", level="warning")
