import json
import logging
import re
import time
import traceback
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    ElementNotInteractableException,
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .base_agent import BaseAgent, slugify_es

logger = logging.getLogger(__name__)

COMPUTRABAJO_STATE_SLUGS = {
    "coahuila": "coahuila-de-zaragoza",
    "michoacan": "michoacan-de-ocampo",
    "veracruz": "veracruz-de-ignacio-de-la-llave",
}


class ComputrabajoAgent(BaseAgent):
    AGENT_NAME = 'computrabajo'
    REQUIRES_COOKIES = False

    SITIO_WEB = 'mx.computrabajo.com'
    BASE_URL = "https://mx.computrabajo.com"

    ESTADOS = [
        "aguascalientes", "baja-california", "baja-california-sur", "campeche",
        "chiapas", "chihuahua", "ciudad-de-mexico", "coahuila-de-zaragoza", "colima",
        "durango", "estado-de-mexico", "guanajuato", "guerrero", "hidalgo", "jalisco",
        "michoacan-de-ocampo", "morelos", "nayarit", "nuevo-leon", "oaxaca", "puebla",
        "queretaro", "quintana-roo", "san-luis-potosi", "sinaloa", "sonora",
        "tabasco", "tamaulipas", "tlaxcala", "veracruz-de-ignacio-de-la-llave",
        "yucatan", "zacatecas"
    ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.total_vacantes_procesadas = 0
        self.request_id_cache: Dict[str, str] = {}

    # --- MÉTODOS DE CAPTURA DE RED (CDP) ---
    def _network_event_handler(self, data: dict):
        try:
            params = data.get("params", {})
            response = params.get("response", {})
            url = response.get("url", "")
            if "oferta.computrabajo.com/offer/" in url:
                job_id = url.split('/offer/')[1].split('/')[0]
                if job_id:
                    self.request_id_cache[job_id] = params["requestId"]
        except Exception:
            pass

    def _get_network_response_body(self, job_id: str, timeout: float = 1.5) -> Optional[Dict]:
        end_time = time.time() + timeout
        while time.time() < end_time:
            if job_id in self.request_id_cache:
                request_id = self.request_id_cache[job_id]
                try:
                    body_data = self.driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
                    if body_data.get('body'):
                        return json.loads(body_data['body'])
                except Exception:
                    pass
            time.sleep(0.1)
        return None

    # --- MÉTODOS DE PARSEO Y TRADUCCIÓN ---
    def _parse_fecha_to_unix(self, fecha_str: str) -> Optional[int]:
        if not fecha_str:
            return None
        try:
            cleaned_str = re.sub(r'\s*UTC', '', fecha_str)
            dt_object = datetime.fromisoformat(cleaned_str)
            return int(dt_object.timestamp())
        except (ValueError, TypeError) as e:
            logger.warning(f"No se pudo parsear la fecha '{fecha_str}': {e}")
            return None

    def _convert_relative_date(self, text: str) -> Optional[int]:
        if not text:
            return None
        low = text.lower()
        now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        if re.search(r'\bhoy\b|\breci[eé]n\b|\bminuto|\bhora', low):
            return int(now.timestamp())
        if re.search(r'\bayer\b', low):
            return int((now - timedelta(days=1)).timestamp())
        m = re.search(r'hace\s+(\d+)\s+(d[ií]a|d[ií]as|semana|semanas|mes|meses)', low)
        if m:
            val = int(m.group(1))
            unit = m.group(2)
            if 'd' in unit:
                return int((now - timedelta(days=val)).timestamp())
            if 'semana' in unit:
                return int((now - timedelta(weeks=val)).timestamp())
            if 'mes' in unit:
                return int((now - timedelta(days=val * 30)).timestamp())
        return None

    def _get_periodicidad(self, texto: str) -> Optional[str]:
        if not texto:
            return None
        texto = texto.lower()
        periodos = ["mensual", "semanal", "por hora", "catorcenal", "quincenal", "anual"]
        for p in periodos:
            if p in texto:
                return p
        return None

    def _parse_salary_text(self, text: str) -> Dict:
        result = {"minimo": None, "maximo": None, "periodicidad": None}
        if not text:
            return result
        m_line = re.search(r'\$\s*[\d,.]+[^\n]*', text)
        if not m_line:
            return result
        snippet = m_line.group(0)
        result["periodicidad"] = self._get_periodicidad(snippet) or "mensual"
        nums = re.findall(r'(\d+(?:[.,]\d{3})*(?:\.\d{1,2})?)', snippet)
        parsed = []
        for n in nums:
            try:
                val = int(float(n.replace(',', '')))
                if val > 100:
                    parsed.append(val)
            except ValueError:
                pass
        if len(parsed) >= 2:
            result["minimo"], result["maximo"] = parsed[0], parsed[1]
        elif len(parsed) == 1:
            result["minimo"] = result["maximo"] = parsed[0]
        return result

    def _parse_job_details_from_network(self, job_id: str, estado: str, response_data: dict) -> Optional[Dict]:
        try:
            o = response_data['o']
            smin = o.get('smin')
            smax = o.get('smax')
            s = o.get('s')
            minimo = smin if smin not in [0, None] else s
            maximo = smax if smax not in [0, None] else s

            modalidad_map = {1: "Presencial", 2: "Remoto", 3: "Híbrido"}
            modalidad = modalidad_map.get(o.get('iwt'))

            text_parts = [
                o.get('ld'), o.get('me'), f"{o.get('ey')} años de experiencia" if o.get('ey') else None,
                f"Edad: entre {o['mina']} y {o['maxa']} años" if o.get('mina') and o.get('maxa') else None,
                f"Conocimientos: {o['k']}" if o.get('k') else None,
                f"Licencias de conducir: {o['dl']}" if o.get('dl') else None,
                o.get('lsj'), o.get('lset')
            ]
            full_text = "\n".join(filter(None, text_parts))

            return {
                "job_id": job_id,
                "job_url": f"{self.BASE_URL}/empleos-en-{estado}#{job_id}",
                "fecha_publicacion": self._parse_fecha_to_unix(o.get('dlu')),
                "puesto": o.get('ltr'),
                "empresa": o.get('cn', '').strip(),
                "salario_min": minimo if minimo else None,
                "salario_max": maximo if maximo else None,
                "salario_moneda": "MXN",
                "salario_periodicidad": self._get_periodicidad(o.get('lss')),
                "pais": "México",
                "estado": o.get('l'),
                "ciudad": o.get('c'),
                "modalidad_trabajo": modalidad,
                "descripcion_cruda": full_text
            }
        except (KeyError, TypeError) as e:
            logger.error(f"Error de estructura en el JSON de red para job_id {job_id}: {e}")
            return None

    def _parse_job_details_from_dom(self, job_id: str, estado: str, card_text: str = "") -> Optional[Dict]:
        """Extrae detalles desde el panel derecho DOM 2026 de Computrabajo."""
        detail_container = None
        end_time = time.time() + 5
        while time.time() < end_time:
            containers = self.driver.find_elements(By.CSS_SELECTOR, "div.box_detail div[data-offers-grid-detail-container]")
            for c in containers:
                if c.is_displayed():
                    detail_container = c
                    if c.get_attribute("data-id") == job_id:
                        break
            if detail_container and detail_container.get_attribute("data-id") == job_id:
                break
            time.sleep(0.25)

        if not detail_container:
            logger.warning(f"No se encontró contenedor DOM para Computrabajo job_id={job_id}.")
            return None

        try:
            puesto = detail_container.find_element(By.CSS_SELECTOR, "[data-offers-grid-detail-title]").text.strip()
        except NoSuchElementException:
            puesto = (card_text.splitlines()[0] if card_text else "").strip()

        empresa = None
        try:
            emp_link = detail_container.find_element(By.CSS_SELECTOR, 'div.header_detail a[href*="/empresas/"]')
            empresa = emp_link.text.strip()
        except NoSuchElementException:
            pass

        ciudad, estado_nombre = None, None
        header_lines = []
        try:
            header_el = detail_container.find_element(By.CSS_SELECTOR, "div.header_detail")
            header_lines = [ln.strip() for ln in (header_el.text or "").splitlines() if ln.strip()]
        except NoSuchElementException:
            pass

        for ln in header_lines:
            if not empresa and "evaluaciones" in ln.lower():
                cleaned_emp = re.sub(r'^\d+(\.\d+)?\s*', '', ln)
                cleaned_emp = re.sub(r'\s*\d[\d,]*\s+evaluaciones.*$', '', cleaned_emp, flags=re.IGNORECASE).strip()
                if cleaned_emp:
                    empresa = cleaned_emp
            if "," in ln and "$" not in ln and "evaluaciones" not in ln.lower():
                parts = [p.strip() for p in ln.split(",")]
                if len(parts) >= 2:
                    ciudad = parts[0]
                    est = parts[-1]
                    if est.lower() == "ciudad de méxico df":
                        est = "Ciudad de México"
                    estado_nombre = est

        detail_text = detail_container.text or ""

        # Modalidad desde sección Resumen o tarjeta
        modalidad = None
        resumen_area = detail_text.split("Descripción de la oferta")[0]
        combined_mod = f"{resumen_area}\n{card_text}"
        if re.search(r'\bremoto\b|\bhome\s*office\b', combined_mod, re.IGNORECASE):
            modalidad = "Remoto"
        elif re.search(r'\bh[ií]brido\b', combined_mod, re.IGNORECASE):
            modalidad = "Híbrido"
        elif re.search(r'\bpresencial\b', combined_mod, re.IGNORECASE):
            modalidad = "Presencial"

        salary_parsed = self._parse_salary_text(resumen_area)
        if salary_parsed["minimo"] is None:
            salary_parsed = self._parse_salary_text(card_text)

        fecha_publicacion = self._convert_relative_date(card_text)

        desc_text = detail_text
        if "Descripción de la oferta" in detail_text:
            desc_text = detail_text.split("Descripción de la oferta", 1)[1].strip()
        for stop_marker in ("Postularme", "Imprimir", "Denunciar empleo", "Acerca de"):
            idx = desc_text.find(stop_marker)
            if idx != -1:
                desc_text = desc_text[:idx].strip()
                break

        return {
            "job_id": job_id,
            "job_url": f"{self.BASE_URL}/empleos-en-{estado}#{job_id}",
            "fecha_publicacion": fecha_publicacion,
            "puesto": puesto,
            "empresa": empresa,
            "salario_min": salary_parsed["minimo"],
            "salario_max": salary_parsed["maximo"],
            "salario_moneda": "MXN",
            "salario_periodicidad": salary_parsed["periodicidad"],
            "pais": "México",
            "estado": estado_nombre,
            "ciudad": ciudad,
            "modalidad_trabajo": modalidad,
            "descripcion_cruda": desc_text or detail_text,
        }

    # --- CICLO DE VIDA DEL AGENTE ---
    def _setup_hook(self):
        if not hasattr(self.driver, 'add_cdp_listener'):
            raise RuntimeError("El WebDriver actual no soporta listeners CDP requeridos por ComputrabajoAgent.")
        logger.info("Registrando listener de eventos CDP para Computrabajo...")
        self.driver.add_cdp_listener("Network.responseReceived", self._network_event_handler)

    def build_search_url(self, estado_slug: str) -> str:
        keywords = (self.search_config.get('keywords') or '').strip()
        days_ago = max(1, int(self.search_config.get('days_ago') or 3))
        if keywords:
            kw_slug = slugify_es(keywords)
            return f"{self.BASE_URL}/trabajo-de-{kw_slug}-en-{estado_slug}?pubdate={days_ago}"
        return f"{self.BASE_URL}/trabajo-de-desarrollador-en-{estado_slug}?pubdate={days_ago}"

    def scrape(self):
        """Método principal de scraping con extractor local, CDP + fallback DOM e integración BBDD."""
        self.emit_log("Iniciando el scraper de Computrabajo...")
        page_wait = WebDriverWait(self.driver, 10)

        custom_states = self.search_config.get('states') or []
        if custom_states:
            state_targets = []
            for st in custom_states:
                slug = slugify_es(st)
                state_targets.append((st, COMPUTRABAJO_STATE_SLUGS.get(slug, slug)))
        else:
            state_targets = [(e.replace('-', ' ').title(), e) for e in self.ESTADOS]

        max_pages = int(self.search_config.get('max_pages') or 0)

        for estado_legible, estado in state_targets:
            if not self._is_running:
                break

            self.stats["current_state"] = estado_legible
            self.stats["current_page"] = 0
            url = self.build_search_url(estado)
            self.emit_log(f"Explorando estado: {estado_legible} ({url})")

            self.browser_manager.get_url(url)
            self.browser_manager.wait_for_page_load(timeout=15)

            page_count = 1
            while self._is_running:
                if max_pages > 0 and page_count > max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas alcanzado en {estado_legible}.")
                    break

                self.request_id_cache.clear()
                self.stats["current_page"] = page_count
                self.emit_log(f"[{estado_legible}] Procesando página {page_count}...")

                job_list_selector = "article.box_offer"
                try:
                    job_elements = page_wait.until(EC.presence_of_all_elements_located((By.CSS_SELECTOR, job_list_selector)))
                    self.stats["found"] += len(job_elements)
                    self.emit_log(f"[{estado_legible}] {len(job_elements)} ofertas encontradas en página {page_count}.")
                except TimeoutException:
                    self.emit_log(f"[{estado_legible}] Sin ofertas en página {page_count}.", level="warning")
                    break

                for i in range(len(job_elements)):
                    if not self._is_running:
                        break
                    try:
                        current_job_element = self.driver.find_elements(By.CSS_SELECTOR, job_list_selector)[i]
                        card_text = current_job_element.text or ""
                        card_id = current_job_element.get_attribute("data-id") or ""

                        if card_id and self.db_manager.job_exists(card_id, self.SITIO_WEB):
                            self.stats["skipped"] += 1
                            self.broadcast_progress()
                            continue

                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", current_job_element)
                        try:
                            current_job_element.click()
                        except (ElementClickInterceptedException, ElementNotInteractableException):
                            self.driver.execute_script("arguments[0].click();", current_job_element)

                        time.sleep(0.8)
                        current_url = self.driver.current_url
                        job_id = current_url.split('#')[-1] if '#' in current_url else card_id
                        if not job_id:
                            continue

                        job_url = f"{self.BASE_URL}/empleos-en-{estado}#{job_id}"
                        if self.db_manager.job_exists(job_id, self.SITIO_WEB, job_url=job_url):
                            self.stats["skipped"] += 1
                            self.broadcast_progress()
                            continue

                        response_data = self._get_network_response_body(job_id, timeout=1.5)
                        if response_data:
                            scraped_data = self._parse_job_details_from_network(job_id, estado, response_data)
                        else:
                            scraped_data = self._parse_job_details_from_dom(job_id, estado, card_text=card_text)

                        if scraped_data and scraped_data.get('descripcion_cruda'):
                            self.total_vacantes_procesadas += 1
                            final_data = self.extract_and_merge(scraped_data, self.SITIO_WEB)
                            if self.db_manager.insert_vacancy(final_data):
                                self.stats["saved"] += 1
                                self.emit_log(f"Guardada: {final_data.get('puesto')} — {final_data.get('empresa') or 'N/A'}")

                    except (TimeoutException, IndexError):
                        logger.error(f"Timeout o error de índice procesando la vacante #{i+1}. Saltando.")
                    except Exception as e:
                        logger.error(f"Error inesperado procesando la vacante #{i+1}: {e}")
                        traceback.print_exc()

                if max_pages > 0 and page_count >= max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas completado en {estado_legible}.")
                    break

                try:
                    next_button = self.driver.find_element(By.CSS_SELECTOR, "a.b_primary.pag_sig")
                    if "disabled" in (next_button.get_attribute("class") or ""):
                        break
                    next_button.click()
                    page_count += 1
                except NoSuchElementException:
                    break

        self.emit_log(f"Scraping de Computrabajo finalizado. Nuevas procesadas: {self.total_vacantes_procesadas}.")
