# agents/occ_agent.py
import csv
import logging
import os
import re
import time
import traceback
from datetime import datetime, timedelta, timezone
from glob import glob
from typing import Dict, Optional
from urllib.parse import parse_qs, urlparse

from selenium.common.exceptions import (
    ElementClickInterceptedException,
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from .base_agent import BaseAgent, slugify_es

logger = logging.getLogger(__name__)
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ESTADOS_MEXICO = [
    "aguascalientes", "baja california", "baja california sur", "campeche",
    "chiapas", "chihuahua", "ciudad de méxico", "coahuila", "colima",
    "durango", "estado de méxico", "guanajuato", "guerrero", "hidalgo",
    "jalisco", "méxico", "michoacán", "morelos", "nayarit", "nuevo león",
    "oaxaca", "puebla", "querétaro", "quintana roo", "san luis potosí",
    "sinaloa", "sonora", "tabasco", "tamaulipas", "tlaxcala", "veracruz",
    "yucatán", "zacatecas"
]


class OccAgent(BaseAgent):
    AGENT_NAME = 'occ_mundial'
    REQUIRES_COOKIES = False

    SITIO_WEB = 'occ.com.mx'
    BASE_DOMAIN = 'www.occ.com.mx'
    BASE_URL = f'https://{BASE_DOMAIN}'
    JOBS_URL = f'{BASE_URL}/empleos/trabajo-en-tecnologias-de-la-informacion-sistemas?tm=3'

    def _convert_relative_date(self, relative_date_text: str) -> Optional[int]:
        relative_date_text = relative_date_text.strip().lower()
        now = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        delta = timedelta(0)

        if relative_date_text in ("hoy", "recién publicado"):
            delta = timedelta(0)
        elif relative_date_text == "ayer":
            delta = timedelta(days=1)
        elif 'minuto' in relative_date_text or 'hora' in relative_date_text:
            delta = timedelta(0)
        else:
            match = re.search(r'hace\s+(\d+)\s+(día|días|semana|semanas|mes|meses)', relative_date_text)
            if match:
                value = int(match.group(1))
                unit = match.group(2)
                if 'día' in unit:
                    delta = timedelta(days=value)
                elif 'semana' in unit:
                    delta = timedelta(weeks=value)
                elif 'mes' in unit:
                    delta = timedelta(days=value * 30)
            else:
                return None
        publication_date = now - delta
        return int(publication_date.timestamp())

    def _inject_cookies(self):
        logger.info("Buscando archivo de cookies...")
        cookie_path_pattern = os.path.join(BACKEND_DIR, 'cookies', f'{self.AGENT_NAME}_*.csv')
        cookie_files = glob(cookie_path_pattern)

        if not cookie_files:
            logger.warning(f"No se encontraron archivos de cookies para el agente '{self.AGENT_NAME}'. Continuando sin cookies.")
            return

        latest_cookie_file = max(cookie_files, key=os.path.getctime)
        logger.info(f"Inyectando cookies desde: {latest_cookie_file}")

        self.browser_manager.get_url(self.BASE_URL)

        try:
            with open(latest_cookie_file, 'r', encoding='utf-8') as f:
                csv_reader = csv.DictReader(f)
                target_domain = self.BASE_DOMAIN.lstrip('www.')

                for row in csv_reader:
                    cookie = {
                        'name': row.get('name'),
                        'value': row.get('value'),
                        'path': row.get('path', '/'),
                        'secure': row.get('secure', 'false').lower() == 'true',
                        'httpOnly': row.get('httpOnly', 'false').lower() == 'true'
                    }
                    if row.get('expiry'):
                        try:
                            cookie['expiry'] = int(float(row['expiry']))
                        except (ValueError, TypeError):
                            pass

                    clean_cookie = {k: v for k, v in cookie.items() if v is not None}

                    try:
                        if row.get('domain'):
                            clean_cookie['domain'] = target_domain
                        self.driver.add_cookie(clean_cookie)
                    except WebDriverException:
                        if 'domain' in clean_cookie:
                            del clean_cookie['domain']
                        try:
                            self.driver.add_cookie(clean_cookie)
                        except Exception as final_e:
                            logger.error(f"Fallo al inyectar cookie '{row.get('name')}' incluso sin dominio: {final_e}")
                            continue

            logger.info("Cookies inyectadas correctamente.")
        except Exception as e:
            logger.error(f"Error al leer o inyectar cookies desde {latest_cookie_file}: {e}")

    def _parse_salary(self, salary_text: str) -> Dict:
        salary_data = {"minimo": None, "maximo": None, "moneda": "MXN", "periodicidad": None}
        if not salary_text or "no mostrado" in salary_text.lower() or "conocer el sueldo" in salary_text.lower():
            return salary_data
        cleaned_text = salary_text.replace('$', '').replace(',', '').strip()
        match = re.search(r'(\d+)\s*-\s*(\d+)\s*([a-zA-ZáéíóúÁÉÍÓÚ\s]+)', cleaned_text)
        if match:
            salary_data["minimo"] = int(match.group(1))
            salary_data["maximo"] = int(match.group(2))
            salary_data["periodicidad"] = match.group(3).strip().lower()
        else:
            match_single = re.search(r'(\d+)\s*([a-zA-ZáéíóúÁÉÍÓÚ\s]+)', cleaned_text)
            if match_single:
                salary_data["minimo"] = int(match_single.group(1))
                salary_data["maximo"] = int(match_single.group(1))
                salary_data["periodicidad"] = match_single.group(2).strip().lower()
        return salary_data

    def _parse_location(self, location_text: str) -> Dict:
        location_data = {"estado": None, "ciudad": None}
        if not location_text:
            return location_data
        parts = [part.strip() for part in location_text.split(',')]
        if len(parts) > 1:
            location_data["ciudad"] = parts[0]
            estado_candidate = parts[-1].lower()
            if estado_candidate in ESTADOS_MEXICO or 'ciudad de méxico' in estado_candidate:
                location_data["estado"] = parts[-1]
        else:
            candidate = parts[0].lower()
            if candidate in ESTADOS_MEXICO:
                location_data["estado"] = parts[0]
                location_data["ciudad"] = parts[0]
        return location_data

    def _wait_for_detail_container(self, expected_job_id: Optional[str] = None, timeout: int = 5):
        detail_selectors = [
            "div.jobDescription div[data-offers-grid-detail-container]",
            "div.jobDescription div.box_detail",
        ]
        end_time = time.time() + timeout
        last_box = None
        while time.time() < end_time:
            for sel in detail_selectors:
                boxes = self.driver.find_elements(By.CSS_SELECTOR, sel)
                for box in boxes:
                    if box.is_displayed():
                        last_box = box
                        if not expected_job_id:
                            return box
                        current_url = self.driver.current_url or ""
                        if f"jobid={expected_job_id}" in current_url or f"ID: {expected_job_id}" in (box.text or ""):
                            return box
            time.sleep(0.25)
        return last_box

    def _parse_job_detail(self, expected_job_id: Optional[str] = None) -> Optional[Dict]:
        """Extrae la información detallada del panel derecho de OCC Mundial (estructura DOM 2026)."""
        detail_box = self._wait_for_detail_container(expected_job_id=expected_job_id, timeout=5)
        if not detail_box:
            logger.warning("No se pudo encontrar el contenedor de detalles de la oferta en OCC.")
            return None

        detail_text = detail_box.text or ""
        lines = [ln.strip() for ln in detail_text.splitlines() if ln.strip()]

        # 1. Job ID y URL
        job_id = expected_job_id
        if not job_id:
            qs = parse_qs(urlparse(self.driver.current_url or "").query)
            job_id = (qs.get("jobid") or [None])[0]
        if not job_id:
            m_id = re.search(r"ID:\s*(\d+)", detail_text)
            if m_id:
                job_id = m_id.group(1)

        job_url = None
        try:
            share_el = detail_box.find_element(By.CSS_SELECTOR, "div[job-share-container]")
            job_url = share_el.get_attribute("data-url")
        except NoSuchElementException:
            pass
        if not job_url and job_id:
            job_url = f"{self.BASE_URL}/empleo/oferta/{job_id}"

        # 2. Fecha de publicación
        fecha_publicacion = None
        try:
            date_text = detail_box.find_element(By.CSS_SELECTOR, "p.flex.font-light").text
            fecha_publicacion = self._convert_relative_date(date_text)
        except NoSuchElementException:
            if lines:
                fecha_publicacion = self._convert_relative_date(lines[0])

        try:
            # 3. Puesto
            puesto = ""
            try:
                puesto = detail_box.find_element(By.CSS_SELECTOR, "[data-offers-grid-detail-title]").text.strip()
            except NoSuchElementException:
                for ln in lines:
                    if not re.match(r"^(hoy|ayer|hace\s+|recomendada|destacada)", ln, re.IGNORECASE):
                        puesto = ln
                        break

            # 4. Cabecera: Salario, Empresa y Ubicación (líneas antes de 'Postularme' / 'Sobre el empleo')
            header_lines = []
            for ln in lines:
                if ln in ("Postularme", "Sobre el empleo"):
                    break
                header_lines.append(ln)

            salary_text = next((ln for ln in header_lines if "$" in ln), "No mostrado")
            salario_ofrecido = self._parse_salary(salary_text)

            empresa = None
            location_text = ""
            for ln in header_lines:
                if ln == puesto or "$" in ln or ln in ("Recomendada", "Destacada", "Empresa verificada"):
                    continue
                if re.match(r"^(hoy|ayer|hace\s+|si el reclutador)", ln, re.IGNORECASE):
                    continue
                m_emp_loc = re.match(r"^(.+?)\s+en\s+(.+)$", ln)
                if m_emp_loc:
                    empresa = m_emp_loc.group(1).strip()
                    location_text = m_emp_loc.group(2).strip()
                    break

            location_data = self._parse_location(location_text)

            # 5. Modalidad
            modalidad = None
            m_mod = re.search(r"Espacio de trabajo:\s*\n*\s*(Presencial|Remoto|Híbrido)", detail_text, re.IGNORECASE)
            if m_mod:
                mod_raw = m_mod.group(1).lower()
                if "remoto" in mod_raw:
                    modalidad = "Remoto"
                elif "híbrido" in mod_raw or "hibrido" in mod_raw:
                    modalidad = "Híbrido"
                else:
                    modalidad = "Presencial"
            else:
                for element in detail_box.find_elements(By.CSS_SELECTOR, "a.font-light"):
                    txt = element.text or ""
                    for keyword in ("Presencial", "Remoto", "Híbrido"):
                        if keyword.lower() in txt.lower():
                            modalidad = keyword
                            break
                    if modalidad:
                        break

            # 6. Descripción cruda recortada
            full_text = detail_text
            start_idx = detail_text.find("Descripción")
            if start_idx == -1:
                start_idx = detail_text.find("Sobre el empleo")
            if start_idx != -1:
                full_text = detail_text[start_idx:].strip()

            for stop_marker in ("Recuerda que ningún reclutador", "Reportar vacante", "Otros candidatos también se postularon"):
                end_idx = full_text.find(stop_marker)
                if end_idx != -1:
                    full_text = full_text[:end_idx].strip()
                    break

            return {
                "job_id": job_id,
                "job_url": job_url,
                "fecha_publicacion": fecha_publicacion,
                "puesto": puesto,
                "empresa": empresa,
                "salario_min": salario_ofrecido["minimo"],
                "salario_max": salario_ofrecido["maximo"],
                "salario_moneda": salario_ofrecido["moneda"],
                "salario_periodicidad": salario_ofrecido["periodicidad"],
                "pais": "México",
                "estado": location_data["estado"],
                "ciudad": location_data["ciudad"],
                "modalidad_trabajo": modalidad,
                "descripcion_cruda": full_text,
            }
        except Exception as e:
            logger.error(f"Error al parsear detalles de una oferta (ID: {job_id}): {e}")
            traceback.print_exc()
            return None

    # --- MÉTODO PRINCIPAL DE SCRAPING ---
    def build_jobs_urls(self):
        keywords = (self.search_config.get('keywords') or '').strip()
        states = self.search_config.get('states') or []
        days_ago = max(1, int(self.search_config.get('days_ago') or 3))

        if days_ago <= 1:
            tm_val = 1
        elif days_ago <= 3:
            tm_val = 3
        elif days_ago <= 7:
            tm_val = 7
        elif days_ago <= 15:
            tm_val = 15
        else:
            tm_val = 30

        urls = []
        if keywords:
            kw_slug = slugify_es(keywords)
            if states:
                for state in states:
                    urls.append((state, f"{self.BASE_URL}/empleos/de-{kw_slug}/en-{slugify_es(state)}?tm={tm_val}"))
            else:
                urls.append(("Nacional", f"{self.BASE_URL}/empleos/de-{kw_slug}?tm={tm_val}"))
        elif states:
            for state in states:
                urls.append((state, f"{self.BASE_URL}/empleos/en-{slugify_es(state)}?tm={tm_val}"))
        else:
            urls.append(("TI / Sistemas (Nacional)", f"{self.BASE_URL}/empleos/trabajo-en-tecnologias-de-la-informacion-sistemas?tm={tm_val}"))
        return urls

    def scrape(self):
        self._inject_cookies()

        max_pages = int(self.search_config.get('max_pages') or 0)
        targets = self.build_jobs_urls()
        job_list_selector = '[id^="jobcard-"]'

        for state_label, target_url in targets:
            if not self._is_running:
                break

            self.stats["current_state"] = state_label
            self.stats["current_page"] = 0
            self.emit_log(f"Explorando {state_label}: {target_url}")
            self.browser_manager.get_url(target_url)
            self.browser_manager.wait_for_page_load(timeout=15)

            page_count = 1
            while self._is_running:
                if max_pages > 0 and page_count > max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas alcanzado en {state_label}.")
                    break

                self.stats["current_page"] = page_count
                self.emit_log(f"[{state_label}] Procesando página {page_count}...")

                try:
                    job_elements = WebDriverWait(self.driver, 8).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, job_list_selector))
                    )
                    self.stats["found"] += len(job_elements)
                    self.emit_log(f"[{state_label}] {len(job_elements)} vacantes visibles en página {page_count}.")
                except TimeoutException:
                    self.emit_log(f"[{state_label}] Sin más resultados en página {page_count}.", level="warning")
                    break

                for i in range(len(job_elements)):
                    if not self._is_running:
                        break
                    try:
                        current_job_element = self.driver.find_elements(By.CSS_SELECTOR, job_list_selector)[i]
                        card_id = current_job_element.get_attribute("id") or ""
                        expected_job_id = card_id.replace("jobcard-", "").strip() if card_id.startswith("jobcard-") else None

                        if expected_job_id and self.db_manager.job_exists(expected_job_id, self.SITIO_WEB):
                            self.stats["skipped"] += 1
                            self.broadcast_progress()
                            continue

                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", current_job_element)
                        time.sleep(0.35)

                        click_target = current_job_element
                        try:
                            click_target = current_job_element.find_element(By.CSS_SELECTOR, "div.vacancy-card__body, h2")
                        except NoSuchElementException:
                            pass

                        try:
                            click_target.click()
                        except ElementClickInterceptedException:
                            self.driver.execute_script("arguments[0].click();", click_target)

                        scraped_data = self._parse_job_detail(expected_job_id=expected_job_id)
                        if not scraped_data or not scraped_data.get('job_id') or not scraped_data.get('puesto') or not scraped_data.get('descripcion_cruda'):
                            continue

                        if self.db_manager.job_exists(scraped_data['job_id'], self.SITIO_WEB, job_url=scraped_data.get('job_url')):
                            self.stats["skipped"] += 1
                            self.broadcast_progress()
                            continue

                        final_data = self.extract_and_merge(scraped_data, self.SITIO_WEB)
                        if self.db_manager.insert_vacancy(final_data):
                            self.stats["saved"] += 1
                            self.emit_log(f"Guardada: {final_data.get('puesto')} — {final_data.get('empresa') or 'N/A'}")

                    except Exception as e:
                        logger.error(f"Error desconocido al procesar la oferta #{i+1} en la página {page_count}: {e}")
                        traceback.print_exc()
                        continue

                if not self._is_running:
                    break
                if max_pages > 0 and page_count >= max_pages:
                    self.emit_log(f"Límite de {max_pages} páginas completado en {state_label}.")
                    break

                try:
                    next_button = self.driver.find_element(By.ID, "btn-next-offer")
                    if 'opacity-40' in (next_button.get_attribute('class') or ''):
                        self.emit_log(f"[{state_label}] Fin de resultados disponibles.")
                        break
                    self.driver.execute_script("arguments[0].click();", next_button)
                    page_count += 1
                    time.sleep(4)
                except NoSuchElementException:
                    self.emit_log(f"[{state_label}] No hay botón siguiente.")
                    break
