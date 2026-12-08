import json
import logging
import time
import traceback
import urllib.parse
from typing import Dict, Optional
from urllib.parse import parse_qs, urlparse

from selenium.common.exceptions import (ElementClickInterceptedException,
                                        ElementNotInteractableException,
                                        NoSuchElementException,
                                        TimeoutException, WebDriverException)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .base_agent import BaseAgent

logger = logging.getLogger(__name__)

class IndeedAgent(BaseAgent):
    AGENT_NAME = 'indeed'
    REQUIRES_COOKIES = False

    SITIO_WEB = 'mx.indeed.com'
    BASE_URL = "https://mx.indeed.com"
    
    ESTADOS = [
        "aguascalientes", "Baja+California", "Baja+California+Sur", "Campeche", 
        "Chiapas", "Chihuahua", "Ciudad+de+México", "Coahuila", "Colima", "Durango", 
        "Estado+de+México%2C+Méx.", "Guanajuato", "Guerrero", "Hidalgo", "Jalisco", 
        "Michoacán", "Morelos", "Nayarit", "Nuevo+León", "Oaxaca", "Puebla", 
        "Querétaro+de+Arteaga", "Quintana+Roo", "San+Luis+Potosí", "Sinaloa", 
        "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán", "Zacatecas"
    ]

    # ESTADOS = [
    #     "Querétaro+de+Arteaga"
    # ]

    def __init__(self, *args, **kwargs):
        # El `__init__` de BaseAgent se llama primero, pero NO inicializa el driver.
        super().__init__(*args, **kwargs)
        self.total_vacantes_procesadas = 0
        self.request_id_cache: Dict[str, str] = {}
        # El listener se añadirá en `run()` después de que el driver exista.

    # --- MÉTODOS DE CAPTURA DE RED (CDP) ---
    def _network_event_handler(self, data: dict):
        # ... (código 100% idéntico a tu original)
        try:
            params = data.get("params", {})
            response = params.get("response", {})
            url = response.get("url", "")
            if "viewjob?jk=" in url:
                parsed_url = urlparse(url)
                query_params = parse_qs(parsed_url.query)
                job_id = query_params.get('jk', [None])[0]
                if job_id:
                    self.request_id_cache[job_id] = params["requestId"]
        except Exception:
            pass

    def _get_network_response_body(self, job_id: str, timeout: int = 10) -> Optional[Dict]:
        # ... (código 100% idéntico a tu original)
        end_time = time.time() + timeout
        while time.time() < end_time:
            if job_id in self.request_id_cache:
                request_id = self.request_id_cache[job_id]
                try:
                    body_data = self.driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": request_id})
                    return json.loads(body_data['body'])
                except (WebDriverException, json.JSONDecodeError):
                    pass
            time.sleep(0.1)
        logger.warning(f"Timeout (CDP): No se pudo obtener el cuerpo de la respuesta para job_id '{job_id}'.")
        return None

    # --- MÉTODOS DE PARSEO Y TRADUCCIÓN ---
    def _translate_salary_period(self, period: Optional[str]) -> Optional[str]:
        # ... (código 100% idéntico a tu original)
        if not period: return None
        translations = {"YEARLY": "anual", "MONTHLY": "mensual", "WEEKLY": "semanal", "DAILY": "diario", "HOURLY": "por hora"}
        return translations.get(period.upper(), period.lower())

    def _translate_country_code(self, code: Optional[str]) -> Optional[str]:
        # ... (código 100% idéntico a tu original)
        if not code: return None
        return "México" if code.upper() == "MX" else code

    def _parse_job_details_from_network(self, job_id: str) -> Optional[Dict]:
        # ... (código 100% idéntico a tu original, con un pequeño ajuste en la clave 'text')
        response_data = self._get_network_response_body(job_id)
        if not response_data: return None
        try:
            body = response_data.get('body', {})
            job_data_results = body.get('hostQueryExecutionResult', {}).get('data', {}).get('jobData', {}).get('results', [])
            job_info = job_data_results[0].get('job', {}) if job_data_results else {}
            salary_info = body.get('salaryInfoModel')
            
            salario_ofrecido = {
                "minimo": salary_info.get('salaryMin') if salary_info else None,
                "maximo": salary_info.get('salaryMax') if salary_info else None,
                "moneda": salary_info.get('salaryCurrency', 'MXN') if salary_info else 'MXN',
                "periodicidad": self._translate_salary_period(salary_info.get('salaryType')) if salary_info else None
            }

            # ======================================================
            # === CORRECCIÓN: Validar salarios negativos o -1 ===
            # ======================================================
            salario_min_valor = salario_ofrecido["minimo"]
            salario_max_valor = salario_ofrecido["maximo"]

            modalidad_trabajo = "Presencial"  # Valor por defecto
            try:
                # Acceso seguro a la estructura anidada.
                remote_type = body.get('jobInfoWrapperModel', {}).get('jobInfoModel', {}).get('jobInfoHeaderModel', {}).get('remoteWorkModel', {}).get('type')
                if remote_type == "REMOTE_HYBRID":
                    modalidad_trabajo = "Híbrido"
                elif remote_type == "REMOTE_ALWAYS":
                    modalidad_trabajo = "Remoto"
            except (AttributeError, KeyError):
                # Si alguna clave intermedia no existe o no es un diccionario, se mantiene el valor por defecto.
                pass

            job_details = {
                "job_id": job_id,
                "job_url": f"{self.BASE_URL}/viewjob?jk={job_id}",
                "fecha_publicacion": job_info.get('datePublished') // 1000 if job_info.get('datePublished') else None,
                "puesto": body.get('jobTitle'),
                "empresa": job_info.get('sourceEmployerName'),
                "salario_min": salario_min_valor if salario_min_valor and salario_min_valor > 0 else None,
                "salario_max": salario_max_valor if salario_max_valor and salario_max_valor > 0 else None,
                "salario_moneda": salario_ofrecido["moneda"],
                "salario_periodicidad": salario_ofrecido["periodicidad"],
                "pais": self._translate_country_code(job_info.get('location', {}).get('countryCode')),
                "estado": job_info.get('location', {}).get('admin1Name'),
                "ciudad": job_info.get('location', {}).get('city'),
                "modalidad_trabajo": modalidad_trabajo,
                "descripcion_cruda": job_info.get('description', {}).get('text')
            }
            return job_details
        except (KeyError, IndexError, TypeError) as e:
            logger.error(f"Error de estructura en el JSON de red para job_id {job_id}: {e}")
            logger.debug(f"JSON problemático: {json.dumps(response_data, indent=2)}")
            return None
    
    def _setup_hook(self):
        """Se ejecuta automáticamente después de que el driver se ha creado."""
        if not hasattr(self.driver, 'add_cdp_listener'):
            raise RuntimeError("El WebDriver actual no soporta listeners CDP requeridos por IndeedAgent.")
        logger.info("Registrando listener de eventos CDP para Indeed...")
        self.driver.add_cdp_listener("Network.responseReceived", self._network_event_handler)

    def build_search_url(self, estado_query: str) -> str:
        keywords = (self.search_config.get('keywords') or '').strip()
        days_ago = max(1, int(self.search_config.get('days_ago') or 2))
        if keywords:
            q_param = urllib.parse.quote_plus(keywords)
            return f"{self.BASE_URL}/jobs?q={q_param}&l={estado_query}&radius=25&fromage={days_ago}"
        return f"{self.BASE_URL}/jobs?q=&l={estado_query}&sc=0kf%3Acmpsec%284DGEF%7C92AZY%7CB23RH%7CJGU5R%7CN322U%7CNKR5F%7CRFWNN%252COR%29%3B&radius=25&fromage={days_ago}"

    def scrape(self):
        """Método principal de scraping con integración de extractor local y BBDD."""
        self.emit_log("Iniciando el scraper de Indeed con listener de eventos CDP...")
        page_wait = WebDriverWait(self.driver, 15)

        custom_states = self.search_config.get('states') or []
        if custom_states:
            state_targets = [(st, urllib.parse.quote_plus(st)) for st in custom_states]
        else:
            state_targets = [(urllib.parse.unquote(e).replace('+', ' '), e) for e in self.ESTADOS]

        max_pages = int(self.search_config.get('max_pages') or 0)

        for estado_legible, estado_param in state_targets:
            if not self._is_running:
                break

            self.stats["current_state"] = estado_legible
            self.stats["current_page"] = 0
            url = self.build_search_url(estado_param)
            self.emit_log(f"Explorando estado: {estado_legible}")

            self.browser_manager.get_url(url)
            self.browser_manager.wait_for_page_load(timeout=15)

            page_count = 1
            while self._is_running:
                if max_pages > 0 and page_count > max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas alcanzado en {estado_legible}.")
                    break

                self.request_id_cache = {}
                self.stats["current_page"] = page_count
                self.emit_log(f"[{estado_legible}] Procesando página {page_count}...")

                job_list_selector = 'div[data-testid="fade-in-wrapper"] > div.job_seen_beacon'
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

                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", current_job_element)
                        try:
                            current_job_element.click()
                        except (ElementClickInterceptedException, ElementNotInteractableException) as e:
                            logger.warning(f"Clic estándar falló ({type(e).__name__}) en la oferta #{i+1}. Usando clic de JavaScript.")
                            self.driver.execute_script("arguments[0].click();", current_job_element)

                        time.sleep(1)

                        current_url = self.driver.current_url
                        query_params = parse_qs(urlparse(current_url).query)
                        job_id = query_params.get('vjk', [None])[0]

                        if not job_id:
                            continue

                        job_url = f"{self.BASE_URL}/viewjob?jk={job_id}"
                        if self.db_manager.job_exists(job_id, self.SITIO_WEB, job_url=job_url):
                            self.stats["skipped"] += 1
                            self.broadcast_progress()
                            continue

                        scraped_data = self._parse_job_details_from_network(job_id)

                        if scraped_data and scraped_data.get('descripcion_cruda'):
                            self.total_vacantes_procesadas += 1
                            final_data = self.extract_and_merge(scraped_data, self.SITIO_WEB)
                            if self.db_manager.insert_vacancy(final_data):
                                self.stats["saved"] += 1
                                self.emit_log(f"Guardada: {final_data.get('puesto')} — {final_data.get('empresa') or 'N/A'}")

                    except Exception as e:
                        logger.error(f"Error inesperado procesando la vacante #{i+1}: {e}")
                        traceback.print_exc()

                if max_pages > 0 and page_count >= max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas completado en {estado_legible}.")
                    break

                try:
                    next_button_selector = '[data-testid="pagination-page-next"]'
                    next_button = self.driver.find_element(By.CSS_SELECTOR, next_button_selector)
                    if next_button.get_attribute("aria-disabled") == "true":
                        break
                    self.driver.execute_script("arguments[0].click();", next_button)
                    page_count += 1
                except (NoSuchElementException, ElementNotInteractableException):
                    break

        self.emit_log(f"Scraping de Indeed finalizado. Nuevas procesadas: {self.total_vacantes_procesadas}.")