# core/browser_manager.py
import os
import logging
import threading
import time
import urllib.parse
from typing import Optional

from selenium import webdriver
from selenium.common.exceptions import WebDriverException, TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

logger = logging.getLogger(__name__)
_DRIVER_INIT_LOCK = threading.Lock()


class BrowserManager:
    def __init__(self, headless: bool = True):
        self.driver: Optional[webdriver.Chrome] = None
        self.headless = headless

    def setup_driver(self):
        """Configura e inicializa el WebDriver de SeleniumBase UC Mode (import diferido)."""
        logger.info("Configurando el WebDriver de Selenium...")
        try:
            from seleniumbase import Driver
            with _DRIVER_INIT_LOCK:
                self.driver = Driver(
                    uc=True,
                    headless=self.headless,
                    block_images=True,
                    uc_cdp_events=True
                )
            self.driver.set_window_size(1920, 1080)
            self.driver.set_page_load_timeout(30)
            logger.info("WebDriver (SeleniumBase UC Mode) inicializado correctamente.")
        except Exception as e:
            logger.error(f"No se pudo inicializar el WebDriver con SeleniumBase: {e}")
            logger.info("Intentando con WebDriver estándar de Selenium...")
            self._setup_standard_driver()
            
    def _setup_standard_driver(self):
        chrome_options = Options()
        if self.headless:
            chrome_options.add_argument("--headless")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--window-size=1920,1080")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--log-level=3")
        chrome_options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})
        os.environ['WDM_LOG_LEVEL'] = '0'

        try:
            # service = Service(log_output=os.devnull) # Deprecated
            self.driver = webdriver.Chrome(options=chrome_options)
            logger.info("WebDriver (estándar) inicializado correctamente.")
        except WebDriverException as e:
            logger.critical(f"No se pudo inicializar el WebDriver estándar: {e}")
            raise

    def get_url(self, url: str):
        try:
            self.driver.get(url)
        except (TimeoutException, WebDriverException) as e:
            logger.warning(f"Error al cargar {url}: {e}. Reintentando...")
            time.sleep(3)
            self.driver.get(url)


    def _has_verification_challenge(self) -> bool:
        """Detecta si el portal mostró una pantalla de verificación humana o anti-bot."""
        challenge_indicators = [
            (By.ID, "challenge-form"),
            (By.ID, "cf-chl-widget"),
            (By.XPATH, "//*[contains(text(), 'Verifying you are human')]"),
            (By.XPATH, "//*[contains(text(), 'Verifique que usted es un ser humano')]"),
            (By.XPATH, "//*[contains(text(), 'Additional Verification Required')]"),
            (By.XPATH, "//*[contains(text(), 'Verificación adicional requerida')]"),
            (By.XPATH, "//title[contains(text(), 'Just a moment')]"),
            (By.XPATH, "//title[contains(text(), 'Un momento…')]"),
        ]
        for locator in challenge_indicators:
            try:
                WebDriverWait(self.driver, 0.25).until(EC.presence_of_element_located(locator))
                return True
            except TimeoutException:
                continue
        return False

    def wait_for_page_load(self, timeout: int = 15) -> bool:
        try:
            if self._has_verification_challenge():
                logger.warning(
                    "El portal solicitó verificación manual (Cloudflare/anti-bot). "
                    "Si ocurre repetidamente, inicia el agente en modo visible (no oculto) para revisar la ventana."
                )
                return False

            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
            logger.info("La página se cargó correctamente (sin desafío detectado).")
            return True

        except TimeoutException:
            logger.error(f"Timeout ({timeout}s) esperando a que la página cargara.")
            return False
        except WebDriverException as e:
            logger.error(f"Error del WebDriver mientras se esperaba la carga de la página: {e}")
            return False

    def check_page(self, timeout: int = 15) -> bool:
        """Espera a que la página se cargue y advierte si el portal pide verificación."""
        return self.wait_for_page_load(timeout=timeout)

    def _recreate_driver_with_session(self, user_agent: str, url: str, cookies: list):
        """
        Recrea un driver de SeleniumBase y le inyecta cookies y User-Agent.
        """
        logger.info("Recreando sesión con SeleniumBase Driver...")
        from seleniumbase import Driver

        self.driver = Driver(
            uc=True,
            agent=user_agent,
            headless=self.headless,
            uc_cdp_events=True,
            block_images=True
        )
        self.driver.set_window_size(1920, 1080)

        parsed_uri = urllib.parse.urlparse(url)
        base_url = f"{parsed_uri.scheme}://{parsed_uri.netloc}"
        self.driver.get(base_url)

        for cookie in cookies:
            if 'expiry' in cookie and cookie['expiry'] is not None:
                try:
                    cookie['expiry'] = int(cookie['expiry'])
                except (ValueError, TypeError):
                    logger.warning(f"No se pudo convertir 'expiry' a int para la cookie: {cookie.get('name')}")
                    del cookie['expiry']

            self.driver.add_cookie(cookie)

        logger.info("Cookies inyectadas. Navegando a la URL final.")
        self.driver.get(url)

    def quit(self):
        if self.driver:
            try:
                self.driver.quit()
                logger.info("Navegador cerrado correctamente.")
            except Exception as e:
                logger.error(f"Error al cerrar el navegador: {e}")
            finally:
                self.driver = None