#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER PORTAL RUNT (Registro Único Nacional de Tránsito)
==========================================================

Script para consultar información de vehículos en el Portal Público RUNT.
Requiere placa y NIT del propietario, y resuelve captcha automáticamente.

Autor: Benjamin Montes
Fecha: Noviembre 2025
"""

import time
import logging
import json
import re
import base64
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

# Intentar importar PIL y pytesseract para OCR del captcha
try:
    from PIL import Image, ImageEnhance, ImageFilter
    import io
    import numpy as np
    PIL_AVAILABLE = True
    NUMPY_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    NUMPY_AVAILABLE = False
    Image = None
    ImageEnhance = None
    ImageFilter = None
    io = None
    np = None
    logging.warning("⚠️ PIL/Pillow o numpy no disponible. El captcha no se puede resolver automáticamente.")

try:
    import pytesseract
    OCR_AVAILABLE = True and PIL_AVAILABLE
except ImportError:
    OCR_AVAILABLE = False
    logging.warning("⚠️ pytesseract no disponible. El captcha deberá resolverse manualmente.")

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class CaptchaError(Exception):
    """Excepción personalizada para errores de captcha"""
    pass


class NitPlacaMismatchError(Exception):
    """Excepción personalizada para cuando el NIT no coincide con la placa"""
    pass


class PortalRuntScraper:
    def __init__(self, headless=False):
        """
        Inicializa el scraper del Portal RUNT
        
        Args:
            headless (bool): Si ejecutar el navegador en modo headless
        """
        self.url = "https://portalpublico.runt.gov.co/#/consulta-vehiculo/consulta/consulta-ciudadana"
        self.driver = None
        self.wait = None
        self.headless = headless
        self.vehiculo_data = {}
        self.angular_checked = False
        self.angular_present = False
        self.angular_js = False
        self.angular_modern = False
        
    def setup_driver(self):
        """Configura el driver de Chrome con opciones optimizadas (incl. Cloud Run)"""
        try:
            import os
            
            chrome_options = Options()
            
            # Headless: en Chrome 109+ usar --headless=new para evitar "session not created / unable to connect to renderer"
            if self.headless:
                chrome_options.add_argument("--headless=new")
            
            # Opciones esenciales para Cloud Run y contenedores
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--disable-setuid-sandbox")
            chrome_options.add_argument("--disable-software-rasterizer")
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            chrome_options.add_argument("--ignore-certificate-errors")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            # Estabilidad en contenedores (Cloud Run)
            chrome_options.add_argument("--no-zygote")
            chrome_options.add_argument("--disable-backgrounding-occluded-windows")
            chrome_options.add_argument("--disable-renderer-backgrounding")
            # Evitar "DevToolsActivePort file doesn't exist" en 2º+ arranque del mismo proceso
            chrome_options.add_argument("--remote-debugging-port=0")
            
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # En Cloud Run/contenedor: Chrome + ChromeDriver fijos (Dockerfile Chrome for Testing)
            in_container = os.getenv("K_SERVICE") or os.path.exists("/.dockerenv")
            container_chrome = "/opt/chrome/chrome"
            container_chromedriver = "/usr/local/bin/chromedriver"
            if in_container and os.path.isfile(container_chrome) and os.path.isfile(container_chromedriver):
                chrome_options.binary_location = container_chrome
                # Perfil único por sesión para no chocar con restos del arranque anterior (reinicios en el mismo worker)
                import tempfile
                chrome_options.add_argument("--user-data-dir=" + tempfile.mkdtemp(prefix="chrome-scraper-"))
                logger.info(f"ℹ️ Usando Chrome en contenedor: {container_chrome}")
                service = Service(container_chromedriver)
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            else:
                # Local o contenedor sin binarios fijos: Chrome del sistema + webdriver-manager
                if in_container:
                    for binary in ["/usr/bin/google-chrome-stable", "/usr/bin/google-chrome", "/usr/bin/chromium"]:
                        if os.path.isfile(binary) and os.access(binary, os.X_OK):
                            chrome_options.binary_location = binary
                            logger.info(f"ℹ️ Usando Chrome en contenedor: {binary}")
                            break
                try:
                    driver_path = ChromeDriverManager().install()
                    if 'THIRD_PARTY' in driver_path or 'NOTICES' in driver_path or not os.access(driver_path, os.X_OK):
                        driver_dir = os.path.dirname(driver_path)
                        if os.path.exists(driver_dir):
                            for file in os.listdir(driver_dir):
                                file_path = os.path.join(driver_dir, file)
                                if (file.startswith('chromedriver') or file == 'chromedriver') and os.path.isfile(file_path):
                                    try:
                                        os.chmod(file_path, 0o755)
                                    except OSError:
                                        pass
                                    if os.access(file_path, os.X_OK):
                                        driver_path = file_path
                                        logger.info(f"✅ ChromeDriver encontrado: {driver_path}")
                                        break
                    if not os.path.exists(driver_path) or not os.access(driver_path, os.X_OK):
                        raise Exception(f"ChromeDriver no es ejecutable: {driver_path}")
                    service = Service(driver_path)
                    self.driver = webdriver.Chrome(service=service, options=chrome_options)
                except Exception as e:
                    logger.warning(f"⚠️ Error con webdriver-manager: {e}")
                    logger.info("🔄 Intentando con ChromeDriver del sistema...")
                    try:
                        self.driver = webdriver.Chrome(options=chrome_options)
                    except Exception as e2:
                        logger.error(f"❌ Error con ChromeDriver del sistema: {e2}")
                        raise
            
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            # Timeout base; los elementos pesados tienen waits específicos
            self.wait = WebDriverWait(self.driver, 15)
            
            logger.info("✅ Driver configurado correctamente")
            
        except Exception as e:
            logger.error(f"❌ Error configurando driver: {e}")
            raise
    
    def wait_for_element(self, locator, timeout=15, clickable=False):
        """
        Espera un elemento con la posibilidad de validar si es clickable.
        """
        wait = WebDriverWait(self.driver, timeout)
        condition = EC.element_to_be_clickable if clickable else EC.presence_of_element_located
        return wait.until(condition(locator))

    def fill_input(self, locator, value, description, timeout=15):
        """
        Intenta escribir en un input, con fallback a JavaScript cuando send_keys falla.
        """
        try:
            element = self.wait_for_element(locator, timeout=timeout, clickable=True)
            element.clear()
            element.send_keys(value)
            return True
        except Exception as e:
            logger.warning(f"⚠️ No se pudo interactuar con {description} vía send_keys: {e}")
            try:
                element = self.wait_for_element(locator, timeout=timeout, clickable=False)
                self.driver.execute_script("arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input'))", element, value)
                return True
            except Exception as js_e:
                logger.error(f"❌ Error escribiendo en {description}: {js_e}")
                return False

    def check_access_denied(self):
        """
        Detecta si la página devolvió un 403 o error similar en vez del aplicativo Angular.
        """
        try:
            source = self.driver.page_source or ""
            if "403 Forbidden" in source or "Error 403" in source:
                logger.error("❌ El portal RUNT devolvió 403 Forbidden. Verifique restricciones de red o IP.")
                return True
        except Exception:
            pass
        return False
    
    def wait_for_page_ready(self, timeout=5):
        """Espera a que la página esté completamente cargada"""
        try:
            start_time = time.time()
            while time.time() - start_time < timeout:
                ready_state = self.driver.execute_script("return document.readyState")
                if ready_state == "complete":
                    # Esperar un poco más para que Angular cargue
                    time.sleep(0.5)
                    return True
                time.sleep(0.2)
            logger.warning("⚠️ Timeout esperando página lista")
            return False
        except Exception as e:
            logger.warning(f"⚠️ Error verificando estado de página: {e}")
            return False

    def detect_angular_framework(self):
        """Detecta si la página usa AngularJS o Angular moderno"""
        if self.angular_checked:
            return
        try:
            detection = self.driver.execute_script("""
                var hasAngularJS = false;
                try {
                    hasAngularJS = !!(window.angular && angular.element && angular.element(document.body).injector());
                } catch (err) {}
                
                var hasAngularModern = false;
                try {
                    hasAngularModern = !!(
                        (window.getAllAngularRootElements && window.getAllAngularRootElements().length > 0) ||
                        document.querySelector('[ng-version]')
                    );
                } catch (err2) {}
                
                return {
                    angularJS: hasAngularJS,
                    angularModern: hasAngularModern
                };
            """)
            self.angular_js = bool(detection.get('angularJS'))
            self.angular_modern = bool(detection.get('angularModern'))
            self.angular_present = self.angular_js or self.angular_modern
            self.angular_checked = True
            if self.angular_present:
                flavor = "AngularJS" if self.angular_js else "Angular moderno"
                logger.info(f"ℹ️ Framework detectado: {flavor}")
            else:
                logger.info("ℹ️ No se detectó Angular; se omitirán esperas específicas.")
        except Exception as e:
            self.angular_checked = True
            self.angular_present = False
            logger.debug(f"⚠️ No se pudo detectar framework Angular: {e}")
    
    def wait_for_angular_to_load(self, timeout=5):
        """Espera a que AngularJS/Angular cargue completamente"""
        try:
            if not self.angular_checked:
                self.detect_angular_framework()
            if not self.angular_present:
                return True
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    if self.angular_js:
                        angular_ready = self.driver.execute_script("""
                            return typeof angular !== 'undefined' && 
                                   angular.element(document).injector() !== undefined;
                        """)
                    else:
                        angular_ready = self.driver.execute_script("""
                            if (window.getAllAngularRootElements && window.getAllAngularRootElements().length > 0) {
                                var root = window.getAllAngularRootElements()[0];
                                if (root && root.__ngContext__) { return true; }
                            }
                            return !!document.querySelector('[ng-version]');
                        """)
                    if angular_ready:
                        # Esperar un poco más para que los componentes carguen
                        time.sleep(0.3)
                        return True
                except:
                    pass
                time.sleep(0.25)
            logger.warning("⚠️ Timeout esperando Angular")
            return False
        except Exception as e:
            logger.warning(f"⚠️ Error verificando Angular: {e}")
            return False

    def wait_for_results_panel(self, timeout=15):
        """
        Espera a que la sección de resultados esté disponible o detecta errores
        
        Returns:
            str: 'success', 'captcha_error', 'nit_placa_mismatch' o 'timeout'
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            if self.check_captcha_error():
                return "captcha_error"
            if self.check_nit_placa_mismatch_error():
                return "nit_placa_mismatch"
            try:
                resultados = self.driver.find_elements(By.CSS_SELECTOR, ".show-grande b")
                if resultados:
                    return "success"
            except Exception:
                pass
            time.sleep(0.5)
        return "timeout"
    
    def solve_captcha(self):
        """
        Intenta resolver el captcha usando OCR con mejor preprocesamiento
        
        Returns:
            str: Texto del captcha resuelto, o None si no se pudo resolver
        """
        if not OCR_AVAILABLE or not PIL_AVAILABLE:
            logger.warning("⚠️ OCR no disponible. No se puede resolver captcha automáticamente.")
            return None
            
        try:
            # Buscar la imagen del captcha (en RUNT viene como data:image/png;base64)
            captcha_img = self.wait.until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "img[src*='base64'], img[src*='data:image']"))
            )
            
            # Obtener la imagen como base64
            img_src = captcha_img.get_attribute("src")
            
            if img_src.startswith("data:image"):
                # Es una imagen en base64
                img_data = img_src.split(",")[1]
                img_bytes = base64.b64decode(img_data)
            else:
                # Es una URL, tomar screenshot del elemento
                img_bytes = captcha_img.screenshot_as_png
            
            # Convertir a PIL Image
            img = Image.open(io.BytesIO(img_bytes))
            
            # Preprocesar imagen para mejor OCR (basado en recomendaciones mejoradas)
            # 1. Convertir a escala de grises
            if img.mode != 'L':
                img = img.convert('L')
            
            # 2. Aumentar tamaño de la imagen (mejora la precisión del OCR)
            width, height = img.size
            img = img.resize((width * 3, height * 3), Image.LANCZOS)
            
            # 3. Aumentar contraste (usando el valor recomendado de 2.5)
            enhanced = ImageEnhance.Contrast(img).enhance(2.5)
            
            # 4. Aplicar filtro de nitidez (más efectivo que ImageEnhance.Sharpness)
            if ImageFilter:
                sharpened = enhanced.filter(ImageFilter.SHARPEN)
            else:
                # Fallback si ImageFilter no está disponible
                enhancer = ImageEnhance.Sharpness(enhanced)
                sharpened = enhancer.enhance(2.0)
            
            # 5. Binarización opcional (convertir a blanco y negro puro) - solo si numpy está disponible
            if NUMPY_AVAILABLE:
                img_array = np.array(sharpened)
                # Usar umbral adaptativo (media de los valores de píxeles)
                threshold = np.mean(img_array)
                # Ajustar umbral para mejor reconocimiento
                threshold = threshold * 0.9
                img_array = np.where(img_array > threshold, 255, 0).astype(np.uint8)
                sharpened = Image.fromarray(img_array)
            
            # Intentar OCR con múltiples configuraciones (priorizando PSM 7 como recomendado)
            if OCR_AVAILABLE:
                # Configuraciones ordenadas por prioridad (PSM 7 primero como recomendado)
                configs = [
                    '--psm 7 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',  # Línea única (minúsculas primero)
                    '--psm 8 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',  # Palabra única
                    '--psm 13 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',  # Raw line
                    '--psm 6 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',  # Bloque único uniforme
                ]
                
                best_result = None
                best_length = 0
                
                for config in configs:
                    try:
                        captcha_text = pytesseract.image_to_string(sharpened, config=config).strip()
                        captcha_text = re.sub(r'[^A-Za-z0-9]', '', captcha_text)
                        
                        # Preferir resultados de longitud razonable (4-8 caracteres típicamente)
                        if len(captcha_text) >= 4 and len(captcha_text) <= 8:
                            if len(captcha_text) > best_length or best_result is None:
                                best_result = captcha_text
                                best_length = len(captcha_text)
                                # Si PSM 7 da un resultado válido, usarlo directamente
                                if '--psm 7' in config and best_result:
                                    logger.info(f"🔍 Captcha detectado (PSM 7): {best_result}")
                                    return best_result
                    except Exception as e:
                        logger.debug(f"Error con configuración {config}: {e}")
                        continue
                
                if best_result:
                    logger.info(f"🔍 Captcha detectado: {best_result}")
                    return best_result
                else:
                    # Si ninguna configuración funcionó, intentar sin whitelist
                    try:
                        captcha_text = pytesseract.image_to_string(sharpened, config='--psm 7').strip()
                        captcha_text = re.sub(r'[^A-Za-z0-9]', '', captcha_text)
                        if len(captcha_text) >= 4:
                            logger.info(f"🔍 Captcha detectado (sin whitelist): {captcha_text}")
                            return captcha_text
                    except:
                        pass
                    
                    logger.warning("⚠️ No se pudo reconocer el captcha con ninguna configuración")
                    return None
            else:
                logger.warning("⚠️ OCR no disponible. No se puede resolver captcha automáticamente.")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error resolviendo captcha: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return None
    
    def check_captcha_error(self):
        """
        Verifica si hay un error de captcha (modal de SweetAlert2)
        
        Returns:
            bool: True si hay error de captcha, False si no hay error
        """
        try:
            # Buscar el modal de SweetAlert2 con el mensaje de error
            error_modal = self.driver.find_elements(By.CSS_SELECTOR, ".swal2-popup.swal2-icon-error")
            if error_modal:
                error_text = error_modal[0].find_elements(By.CSS_SELECTOR, "#swal2-html-container")
                if error_text:
                    text = error_text[0].text
                    if "captcha" in text.lower() or "no es valido" in text.lower():
                        logger.warning(f"⚠️ Error de captcha detectado: {text}")
                        # Cerrar el modal
                        try:
                            close_btn = error_modal[0].find_element(By.CSS_SELECTOR, ".swal2-confirm")
                            close_btn.click()
                            time.sleep(1)
                        except:
                            # Intentar cerrar con JavaScript
                            self.driver.execute_script("""
                                var modal = document.querySelector('.swal2-popup');
                                if (modal) {
                                    var closeBtn = modal.querySelector('.swal2-confirm');
                                    if (closeBtn) closeBtn.click();
                                }
                            """)
                            time.sleep(1)
                        return True
            return False
        except:
            return False
    
    def check_nit_placa_mismatch_error(self):
        """
        Verifica si hay un error de NIT/placa no coincidente (modal de SweetAlert2)
        
        Returns:
            bool: True si hay error de NIT/placa no coincidente, False si no hay error
        """
        try:
            # Buscar el modal de SweetAlert2 con el mensaje de error
            error_modal = self.driver.find_elements(By.CSS_SELECTOR, ".swal2-popup.swal2-icon-error")
            if error_modal:
                error_text = error_modal[0].find_elements(By.CSS_SELECTOR, "#swal2-html-container")
                if error_text:
                    text = error_text[0].text
                    # Verificar si el mensaje indica que los datos no corresponden con los propietarios activos
                    if "no corresponden" in text.lower() and "propietarios activos" in text.lower():
                        logger.warning(f"⚠️ Error de NIT/placa no coincidente detectado: {text}")
                        # Cerrar el modal
                        try:
                            close_btn = error_modal[0].find_element(By.CSS_SELECTOR, ".swal2-confirm")
                            close_btn.click()
                            time.sleep(1)
                        except:
                            # Intentar cerrar con JavaScript
                            self.driver.execute_script("""
                                var modal = document.querySelector('.swal2-popup.swal2-icon-error');
                                if (modal) {
                                    var closeBtn = modal.querySelector('.swal2-confirm');
                                    if (closeBtn) closeBtn.click();
                                }
                            """)
                            time.sleep(1)
                        return True
            return False
        except:
            return False
    
    def perform_search(self, placa: str, nit: str):
        """
        Realiza la búsqueda en el portal RUNT con reintentos de captcha
        
        Args:
            placa: Placa del vehículo
            nit: NIT del propietario
            
        Returns:
            bool: True si la búsqueda fue exitosa
        """
        try:
            logger.info(f"🔍 Realizando búsqueda - Placa: {placa}, NIT: {nit}")
            
            # Esperar a que la página cargue
            self.wait_for_page_ready(timeout=4)
            self.wait_for_angular_to_load(timeout=5)
            time.sleep(0.5)

            if self.check_access_denied():
                raise Exception("Acceso denegado por el portal RUNT (403 Forbidden)")
            
            # Los campos de Procedencia y Consultar Por ya vienen con valores por defecto (NACIONAL y Placa y Propietario)
            # Solo necesitamos verificar que estén correctos, pero no es necesario cambiarlos
            
            # Ingresar placa (usando el formcontrolname o el ID específico)
            placa_locator = (By.CSS_SELECTOR, "input[formcontrolname='placa'], input#placaField, input#mat-input-3, input[formcontrolname='placaPropietario']")
            if self.fill_input(placa_locator, placa.upper(), "el campo de placa", timeout=20):
                logger.info(f"✅ Placa ingresada: {placa}")
                time.sleep(0.3)
            else:
                return False
            
            # Seleccionar Tipo de Documento: NIT (Angular Material mat-select)
            try:
                # Hacer clic en el mat-select para abrir el dropdown
                tipo_doc_select = self.wait.until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "mat-select[formcontrolname='tipoDocumento'], mat-select#mat-select-10"))
                )
                tipo_doc_select.click()
                time.sleep(0.5)
                
                # Esperar a que aparezca el panel de opciones y seleccionar NIT
                nit_option = self.wait.until(
                    EC.element_to_be_clickable((By.XPATH, "//mat-option//span[contains(text(), 'NIT')]"))
                )
                nit_option.click()
                logger.info("✅ Tipo de documento seleccionado: NIT")
                time.sleep(0.5)
            except Exception as e:
                logger.warning(f"⚠️ No se pudo seleccionar tipo de documento: {e}")
                # Intentar con JavaScript como fallback
                try:
                    self.driver.execute_script("""
                        var select = document.querySelector('mat-select[formcontrolname="tipoDocumento"]');
                        if (select) {
                            select.click();
                            setTimeout(function() {
                                var option = Array.from(document.querySelectorAll('mat-option')).find(function(opt) {
                                    return opt.textContent.includes('NIT');
                                });
                                if (option) option.click();
                            }, 500);
                        }
                    """)
                    time.sleep(1)
                    logger.info("✅ Tipo de documento seleccionado: NIT (vía JavaScript)")
                except:
                    logger.error("❌ No se pudo seleccionar NIT")
            
            # Ingresar NIT (usando el formcontrolname o el ID específico)
            nit_locator = (By.CSS_SELECTOR, "input[formcontrolname='documento'], input#documentoField, input#mat-input-4")
            if self.fill_input(nit_locator, nit, "el campo de NIT", timeout=20):
                logger.info(f"✅ NIT ingresado: {nit}")
                time.sleep(0.3)
            else:
                return False
            
            # Intentar resolver captcha con reintentos (máximo 3 intentos)
            max_captcha_attempts = 3
            captcha_success = False
            
            for attempt in range(1, max_captcha_attempts + 1):
                logger.info(f"🔄 Intento {attempt}/{max_captcha_attempts} de captcha")
                
                # Resolver captcha
                captcha_text = self.solve_captcha()
                if not captcha_text:
                    logger.warning("⚠️ No se pudo resolver el captcha automáticamente")
                    if attempt < max_captcha_attempts:
                        # Esperar un poco antes de reintentar
                        time.sleep(2)
                        continue
                    else:
                        logger.error("❌ No se pudo resolver el captcha después de 3 intentos")
                        raise CaptchaError("No se pudo resolver el captcha después de 3 intentos")
                
                # Ingresar captcha
                try:
                    captcha_input = self.wait.until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "input[formcontrolname='captcha'], input#mat-input-5"))
                    )
                    captcha_input.clear()
                    captcha_input.send_keys(captcha_text)
                    logger.info(f"✅ Captcha ingresado (intento {attempt}): {captcha_text}")
                    time.sleep(0.5)
                except Exception as e:
                    logger.error(f"❌ Error ingresando captcha: {e}")
                    if attempt < max_captcha_attempts:
                        time.sleep(2)
                        continue
                    else:
                        return False
                
                # Hacer clic en el botón de consultar
                try:
                    consultar_btn = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, "//button[@type='submit']//span[contains(text(), 'Consultar Información')] | //button[@type='submit']"))
                    )
                    consultar_btn.click()
                    logger.info("✅ Botón de consultar presionado")
                    
                    resultado_busqueda = self.wait_for_results_panel(timeout=15)
                    if resultado_busqueda == "captcha_error":
                        logger.warning(f"⚠️ Captcha incorrecto en intento {attempt}")
                        if attempt < max_captcha_attempts:
                            try:
                                captcha_input = self.driver.find_element(By.CSS_SELECTOR, "input[formcontrolname='captcha'], input#mat-input-5")
                                captcha_input.clear()
                            except:
                                pass
                            time.sleep(1)
                            continue
                        else:
                            logger.error("❌ Captcha incorrecto después de 3 intentos")
                            raise CaptchaError("Captcha incorrecto después de 3 intentos")
                    elif resultado_busqueda == "nit_placa_mismatch":
                        logger.error("❌ El NIT no coincide con la placa consultada")
                        raise NitPlacaMismatchError("Los datos registrados no corresponden con los propietarios activos para el vehículo consultado.")
                    elif resultado_busqueda == "success":
                        captcha_success = True
                        break
                    else:
                        logger.warning(f"⚠️ Timeout esperando resultados (intento {attempt})")
                        if attempt < max_captcha_attempts:
                            time.sleep(1)
                            continue
                        else:
                            raise CaptchaError("No se recibieron resultados después de enviar el formulario")
                        
                except NitPlacaMismatchError:
                    # Re-lanzar inmediatamente sin reintentar
                    raise
                except Exception as e:
                    logger.error(f"❌ Error al hacer clic en consultar: {e}")
                    # Intentar con JavaScript como fallback
                    try:
                        self.driver.execute_script("""
                            var btn = document.querySelector('button[type="submit"]');
                            if (btn) btn.click();
                        """)
                        resultado_busqueda = self.wait_for_results_panel(timeout=12)
                        if resultado_busqueda == "captcha_error":
                            if attempt < max_captcha_attempts:
                                time.sleep(1)
                                continue
                            else:
                                raise CaptchaError("Captcha incorrecto después de 3 intentos")
                        elif resultado_busqueda == "nit_placa_mismatch":
                            logger.error("❌ El NIT no coincide con la placa consultada")
                            raise NitPlacaMismatchError("Los datos registrados no corresponden con los propietarios activos para el vehículo consultado.")
                        elif resultado_busqueda == "success":
                            captcha_success = True
                            break
                        else:
                            if attempt < max_captcha_attempts:
                                time.sleep(1)
                                continue
                            else:
                                raise CaptchaError("No se recibieron resultados después de enviar el formulario")
                    except NitPlacaMismatchError:
                        # Re-lanzar inmediatamente sin reintentar
                        raise
                    except:
                        if attempt < max_captcha_attempts:
                            time.sleep(2)
                            continue
                        else:
                            return False
            
            if not captcha_success:
                logger.error("❌ No se pudo completar la búsqueda después de 3 intentos de captcha")
                raise CaptchaError("No se pudo completar la búsqueda después de 3 intentos de captcha")
            
            # Ajustar esperas finales (solo para asegurar que el DOM esté estable)
            self.wait_for_page_ready(timeout=3)
            self.wait_for_angular_to_load(timeout=4)
            
            return True
                
        except (NitPlacaMismatchError, CaptchaError):
            # Re-lanzar excepciones específicas para que se manejen en niveles superiores
            raise
        except Exception as e:
            logger.error(f"❌ Error en búsqueda: {e}")
            return False
    
    def extract_vehiculo_data(self):
        """
        Extrae los datos del vehículo de la página de resultados, incluyendo SOAT y RTM
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos del vehículo...")
            
            # Expandir paneles de SOAT, RTM y Datos Técnicos si no están expandidos
            try:
                # Buscar y expandir panel SOAT
                soat_panels = self.driver.find_elements(By.XPATH, "//mat-expansion-panel[.//mat-panel-title[contains(text(), 'Póliza SOAT')]]")
                for panel in soat_panels:
                    if 'mat-expanded' not in panel.get_attribute('class'):
                        header = panel.find_element(By.CSS_SELECTOR, "mat-expansion-panel-header")
                        self.driver.execute_script("arguments[0].click();", header)
                        time.sleep(0.5)  # Esperar a que se expanda
                
                # Buscar y expandir panel RTM
                rtm_panels = self.driver.find_elements(By.XPATH, "//mat-expansion-panel[.//mat-panel-title[contains(text(), 'revisión técnico mecánica')]]")
                for panel in rtm_panels:
                    if 'mat-expanded' not in panel.get_attribute('class'):
                        header = panel.find_element(By.CSS_SELECTOR, "mat-expansion-panel-header")
                        self.driver.execute_script("arguments[0].click();", header)
                        time.sleep(0.5)  # Esperar a que se expanda
                
                # Buscar y expandir panel "Datos Técnicos de la maquinaria"
                datos_tecnicos_panels = self.driver.find_elements(By.XPATH, "//mat-expansion-panel[.//mat-panel-title[contains(text(), 'Datos Técnicos')]]")
                for panel in datos_tecnicos_panels:
                    if 'mat-expanded' not in panel.get_attribute('class'):
                        header = panel.find_element(By.CSS_SELECTOR, "mat-expansion-panel-header")
                        self.driver.execute_script("arguments[0].click();", header)
                        time.sleep(0.5)  # Esperar a que se expanda
                
                # Esperar un poco más para que Angular renderice el contenido de las tablas
                if soat_panels or rtm_panels or datos_tecnicos_panels:
                    time.sleep(0.5)
            except Exception as e:
                logger.warning(f"⚠️ No se pudieron expandir los paneles: {e}")
            
            # Obtener la placa primero para determinar si es MC
            placa = self.driver.execute_script("""
                var labels = document.querySelectorAll('label');
                for (var i = 0; i < labels.length; i++) {
                    var label = labels[i];
                    var text = (label.textContent || label.innerText || '').trim().toUpperCase();
                    if (text.includes('PLACA DEL VEHÍCULO') || text.includes('PLACA')) {
                        var row = label.closest('.row');
                        if (row) {
                            var labelDiv = label.closest('.col-xs-12, .col-md-3, .col-sm-3');
                            var valueDivs = row.querySelectorAll('.show-grande');
                            for (var j = 0; j < valueDivs.length; j++) {
                                if (labelDiv && !labelDiv.contains(valueDivs[j])) {
                                    var b = valueDivs[j].querySelector('b');
                                    if (b) {
                                        return (b.textContent || b.innerText || '').trim();
                                    }
                                }
                            }
                        }
                    }
                }
                return '';
            """)
            
            es_mc = placa and placa.upper().startswith('MC')
            
            # Usar JavaScript para extraer todos los datos
            vehiculo_data = self.driver.execute_script("""
                var data = {};
                var esMC = arguments[0];
                
                // Función mejorada para obtener valor por label
                // Busca el label exacto y extrae solo el valor del <b> en el div siguiente
                function getValueByLabel(labelText) {
                    var labels = document.querySelectorAll('label');
                    for (var i = 0; i < labels.length; i++) {
                        var label = labels[i];
                        var labelTextContent = (label.textContent || label.innerText || '').trim();
                        
                        // Normalizar para comparación (sin dos puntos, sin espacios finales)
                        var normalizedLabel = labelTextContent.replace(/[:\\s]+$/, '').toUpperCase();
                        var normalizedSearch = labelText.replace(/[:\\s]+$/, '').toUpperCase();
                        
                        // Comparación: debe coincidir exactamente o el label debe contener el texto buscado
                        var matches = false;
                        if (normalizedLabel === normalizedSearch) {
                            matches = true;
                        } else if (normalizedSearch.length > 3 && normalizedLabel.includes(normalizedSearch)) {
                            // Solo usar includes si el texto buscado es suficientemente largo
                            matches = true;
                        }
                        
                        if (matches) {
                            var row = label.closest('.row');
                            if (row) {
                                var labelDiv = label.closest('.col-xs-12, .col-md-3, .col-sm-3');
                                
                                // Obtener todos los divs de la fila en orden
                                var allCols = Array.from(row.querySelectorAll('.col-xs-12, .col-md-3, .col-sm-3'));
                                
                                // Encontrar el índice del div que contiene el label
                                var labelIndex = -1;
                                for (var j = 0; j < allCols.length; j++) {
                                    if (allCols[j] === labelDiv || allCols[j].contains(label)) {
                                        labelIndex = j;
                                        break;
                                    }
                                }
                                
                                if (labelIndex >= 0) {
                                    // Buscar el siguiente div con 'show-grande' después del label
                                    for (var k = labelIndex + 1; k < allCols.length; k++) {
                                        var nextCol = allCols[k];
                                        if (nextCol.classList.contains('show-grande')) {
                                            var b = nextCol.querySelector('b');
                                            if (b) {
                                                var value = (b.textContent || b.innerText || '').trim();
                                                // El <b> ya contiene solo el valor, sin iconos
                                                if (value && value.length > 0) {
                                                    return value;
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                    return '';
                }
                
                // Extraer solo los campos requeridos (nombres según especificación)
                data.placa = getValueByLabel('PLACA DEL VEHÍCULO') || getValueByLabel('PLACA') || '';
                data.licencia_transito = getValueByLabel('Nro. de licencia de tránsito') || getValueByLabel('NRO. DE LICENCIA DE TRÁNSITO') || '';
                data.marca = getValueByLabel('Marca') || getValueByLabel('MARCA') || '';
                data.linea_referencia = getValueByLabel('Línea') || getValueByLabel('LÍNEA') || '';
                data.modelo = getValueByLabel('Modelo') || getValueByLabel('MODELO') || '';
                data.color = getValueByLabel('Color') || getValueByLabel('COLOR') || '';
                data.cilindraje = getValueByLabel('Cilindraje') || getValueByLabel('CILINDRAJE') || '';
                data.clase = getValueByLabel('Clase de vehículo') || getValueByLabel('CLASE DE VEHÍCULO') || '';
                data.tipo_carroceria = getValueByLabel('Tipo de carrocería') || getValueByLabel('TIPO DE CARROCERÍA') || '';
                data.tipo_combustible = getValueByLabel('Tipo Combustible') || getValueByLabel('TIPO COMBUSTIBLE') || '';
                data.tipo_servicio = getValueByLabel('Tipo de servicio') || getValueByLabel('TIPO DE SERVICIO') || '';
                data.fecha_matricula_inicial = getValueByLabel('Fecha de Matricula Inicial') || getValueByLabel('FECHA DE MATRICULA INICIAL') || '';
                data.numero_chasis = getValueByLabel('Número de chasis') || getValueByLabel('NÚMERO DE CHASIS') || '';
                data.numero_motor = getValueByLabel('Número de motor') || getValueByLabel('NÚMERO DE MOTOR') || '';
                
                // Extraer número de serie de forma específica - NO usar número de motor como fallback
                // Buscar directamente el label "Número de serie" y extraer solo su valor asociado
                var numeroSerie = '';
                var serieLabels = document.querySelectorAll('label');
                for (var s = 0; s < serieLabels.length; s++) {
                    var serieLabel = serieLabels[s];
                    var serieLabelText = (serieLabel.textContent || serieLabel.innerText || '').trim().toUpperCase();
                    if (serieLabelText.includes('NÚMERO DE SERIE') && !serieLabelText.includes('MOTOR')) {
                        var serieRow = serieLabel.closest('.row');
                        if (serieRow) {
                            var serieLabelDiv = serieLabel.closest('.col-xs-12, .col-md-3, .col-sm-3');
                            var serieAllCols = Array.from(serieRow.querySelectorAll('.col-xs-12, .col-md-3, .col-sm-3'));
                            var serieLabelIndex = -1;
                            for (var si = 0; si < serieAllCols.length; si++) {
                                if (serieAllCols[si] === serieLabelDiv || serieAllCols[si].contains(serieLabel)) {
                                    serieLabelIndex = si;
                                    break;
                                }
                            }
                            if (serieLabelIndex >= 0) {
                                // Buscar SOLO el siguiente div show-grande inmediatamente después del label de serie
                                for (var sk = serieLabelIndex + 1; sk < serieAllCols.length; sk++) {
                                    var serieNextCol = serieAllCols[sk];
                                    if (serieNextCol.classList.contains('show-grande')) {
                                        var serieB = serieNextCol.querySelector('b');
                                        if (serieB) {
                                            var serieValue = (serieB.textContent || serieB.innerText || '').trim();
                                            // Si encontramos el div correcto, usar su valor (aunque esté vacío)
                                            numeroSerie = serieValue;
                                            break;
                                        }
                                    }
                                    // Si encontramos otro label antes del siguiente show-grande, detener la búsqueda
                                    if (serieNextCol.querySelector('label')) {
                                        break;
                                    }
                                }
                            }
                        }
                        break; // Solo procesar el primer label que coincida
                    }
                }
                // Asignar número de serie solo si tiene valor, nunca usar número de motor
                data.numero_serie = (numeroSerie && numeroSerie.trim().length > 0) ? numeroSerie : '';
                
                data.numero_vin = getValueByLabel('Número de VIN') || getValueByLabel('NÚMERO DE VIN') || '';
                
                // Extraer Estado del vehículo
                data.estado_vehiculo = getValueByLabel('Estado del vehículo') || getValueByLabel('ESTADO DEL VEHÍCULO') || '';
                data.numero_puertas = getValueByLabel('Puertas') || getValueByLabel('PUERTAS') || '';
                
                // Ciudad matrícula (Autoridad de tránsito)
                data.ciudad_matricula = getValueByLabel('Autoridad de tránsito') || getValueByLabel('AUTORIDAD DE TRANSITO') || '';
                
                // Campos adicionales que pueden no estar disponibles (inicializar vacíos)
                data.categoria_producto = '';
                data.tipo_transmision = '';
                data.tipo_operacion = '';
                data.tipo_traccion = '';
                data.numero_unico_identificacion = '';
                
                // Extraer Tarjeta de Registro
                data.tarjeta_registro = getValueByLabel('Tarjeta de Registro') || getValueByLabel('TARJETA DE REGISTRO') || '';
                
                // Extraer Tipo Maquinaria
                data.tipo_maquinaria = getValueByLabel('Tipo Maquinaria') || getValueByLabel('TIPO MAQUINARIA') || '';
                
                // Extraer Rodaje y Peso del panel "Datos Técnicos de la maquinaria"
                data.rodaje = getValueByLabel('Rodaje') || getValueByLabel('RODAJE') || '';
                data.peso = getValueByLabel('Peso') || getValueByLabel('PESO') || '';
                
                // Extraer Alto, Ancho, Largo siempre que estén disponibles (no solo para placas MC)
                // Estos campos pueden estar en el panel "Datos Técnicos de la maquinaria"
                data.alto = getValueByLabel('Alto') || getValueByLabel('ALTO') || '';
                data.ancho = getValueByLabel('Ancho') || getValueByLabel('ANCHO') || '';
                data.largo = getValueByLabel('Largo') || getValueByLabel('LARGO') || '';
                
                // Extraer datos SOAT (solo registros con Estado = VIGENTE)
                data.soat = null;
                try {
                    // Buscar el panel de SOAT
                    var soatPanels = Array.from(document.querySelectorAll('mat-expansion-panel'));
                    var soatPanel = null;
                    for (var i = 0; i < soatPanels.length; i++) {
                        var panelTitle = soatPanels[i].querySelector('mat-panel-title');
                        if (panelTitle && (panelTitle.textContent || panelTitle.innerText || '').includes('Póliza SOAT')) {
                            soatPanel = soatPanels[i];
                            break;
                        }
                    }
                    
                    if (soatPanel) {
                        // Asegurar que el panel esté expandido
                        if (!soatPanel.classList.contains('mat-expanded')) {
                            var header = soatPanel.querySelector('mat-expansion-panel-header');
                            if (header) header.click();
                        }
                        
                        // Buscar la tabla dentro del panel
                        var soatTable = soatPanel.querySelector('mat-table');
                        if (soatTable) {
                            var soatRows = soatTable.querySelectorAll('mat-row');
                            var soatVigentes = [];
                            
                            for (var r = 0; r < soatRows.length; r++) {
                                var row = soatRows[r];
                                // Buscar la celda de Estado
                                var estadoCell = row.querySelector('.cdk-column-estado');
                                if (estadoCell) {
                                    var estadoText = (estadoCell.textContent || estadoCell.innerText || '').trim().toUpperCase();
                                    if (estadoText.includes('VIGENTE')) {
                                        // Extraer datos de la fila
                                        var numSoat = row.querySelector('.cdk-column-numSoat');
                                        var fechaIniVigencia = row.querySelector('.cdk-column-fechaIniVigencia');
                                        var fechaFinVigencia = row.querySelector('.cdk-column-fechaFinVigencia');
                                        var razonSocial = row.querySelector('.cdk-column-razonSocialAsegur');
                                        var tipoTarifa = row.querySelector('.cdk-column-tipoTarifa');
                                        
                                        soatVigentes.push({
                                            numero_poliza: (numSoat ? (numSoat.textContent || numSoat.innerText || '').trim() : ''),
                                            fecha_inicio_vigencia: (fechaIniVigencia ? (fechaIniVigencia.textContent || fechaIniVigencia.innerText || '').trim() : ''),
                                            fecha_fin_vigencia: (fechaFinVigencia ? (fechaFinVigencia.textContent || fechaFinVigencia.innerText || '').trim() : ''),
                                            entidad_expide_soat: (razonSocial ? (razonSocial.textContent || razonSocial.innerText || '').trim() : ''),
                                            codigo_tarifa: (tipoTarifa ? (tipoTarifa.textContent || tipoTarifa.innerText || '').trim() : '')
                                        });
                                    }
                                }
                            }
                            
                            if (soatVigentes.length > 0) {
                                // Tomar el primer registro vigente (el más reciente)
                                data.soat = soatVigentes[0];
                            }
                        }
                    }
                } catch (e) {
                    console.log('Error extrayendo SOAT:', e);
                }
                
                // Extraer datos RTM (solo registros con Vigente = SI)
                data.rtm = null;
                try {
                    // Buscar el panel de RTM
                    var rtmPanels = Array.from(document.querySelectorAll('mat-expansion-panel'));
                    var rtmPanel = null;
                    for (var i = 0; i < rtmPanels.length; i++) {
                        var panelTitle = rtmPanels[i].querySelector('mat-panel-title');
                        if (panelTitle && (panelTitle.textContent || panelTitle.innerText || '').includes('revisión técnico mecánica')) {
                            rtmPanel = rtmPanels[i];
                            break;
                        }
                    }
                    
                    if (rtmPanel) {
                        // Asegurar que el panel esté expandido
                        if (!rtmPanel.classList.contains('mat-expanded')) {
                            var header = rtmPanel.querySelector('mat-expansion-panel-header');
                            if (header) header.click();
                        }
                        
                        // Buscar la tabla dentro del panel
                        var rtmTable = rtmPanel.querySelector('mat-table');
                        if (rtmTable) {
                            var rtmRows = rtmTable.querySelectorAll('mat-row');
                            var rtmVigentes = [];
                            
                            for (var r = 0; r < rtmRows.length; r++) {
                                var row = rtmRows[r];
                                // Buscar la celda de Vigente
                                var vigenteCell = row.querySelector('.cdk-column-vigente');
                                if (vigenteCell) {
                                    var vigenteText = (vigenteCell.textContent || vigenteCell.innerText || '').trim().toUpperCase();
                                    if (vigenteText === 'SI' || vigenteText.includes('SI')) {
                                        // Extraer datos de la fila
                                        var tipoRevision = row.querySelector('.cdk-column-tipoRevision');
                                        var fechaExpedicion = row.querySelector('.cdk-column-fechaExpedicion');
                                        var fechaVigencia = row.querySelector('.cdk-column-fechaVigencia');
                                        var nombreCda = row.querySelector('.cdk-column-nombreCda');
                                        var numeCerti = row.querySelector('.cdk-column-numeCerti');
                                        
                                        rtmVigentes.push({
                                            tipo_revision: (tipoRevision ? (tipoRevision.textContent || tipoRevision.innerText || '').trim() : ''),
                                            fecha_expedicion: (fechaExpedicion ? (fechaExpedicion.textContent || fechaExpedicion.innerText || '').trim() : ''),
                                            fecha_vigencia: (fechaVigencia ? (fechaVigencia.textContent || fechaVigencia.innerText || '').trim() : ''),
                                            cda_expide_rtm: (nombreCda ? (nombreCda.textContent || nombreCda.innerText || '').trim() : ''),
                                            nro_certificado: (numeCerti ? (numeCerti.textContent || numeCerti.innerText || '').trim() : '')
                                        });
                                    }
                                }
                            }
                            
                            if (rtmVigentes.length > 0) {
                                // Tomar el primer registro vigente (el más reciente)
                                data.rtm = rtmVigentes[0];
                            }
                        }
                    }
                } catch (e) {
                    console.log('Error extrayendo RTM:', e);
                }
                
                // Limpiar valores vacíos y normalizar
                for (var key in data) {
                    if (key === 'soat' || key === 'rtm') {
                        // Mantener null si no hay datos
                        continue;
                    }
                    if (data[key] === '' || data[key] === null || data[key] === undefined) {
                        data[key] = '';
                    } else {
                        data[key] = data[key].toString().trim();
                    }
                }
                
                return data;
            """, es_mc)
            
            self.vehiculo_data = vehiculo_data
            
            logger.info(f"✅ Datos extraídos: {len(vehiculo_data)} campos")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error extrayendo datos: {e}")
            return False
    
    def close(self):
        """Cierra el driver"""
        if self.driver:
            try:
                self.driver.quit()
                logger.info("✅ Driver cerrado")
            except:
                pass


def main():
    """Función principal para ejecutar el scraper desde línea de comandos"""
    import sys
    from app.config import settings
    
    if len(sys.argv) < 3:
        print("Uso: python runt.py <placa> <nit>")
        sys.exit(1)
    
    placa = sys.argv[1]
    nit = sys.argv[2]
    
    scraper = PortalRuntScraper(headless=settings.SCRAPER_HEADLESS)
    
    try:
        scraper.setup_driver()
        scraper.driver.get(scraper.url)
        
        if scraper.perform_search(placa, nit):
            if scraper.extract_vehiculo_data():
                # Guardar datos en JSON
                output_data = {
                    'fecha_extraccion': datetime.now().isoformat(),
                    'portal': 'RUNT - Portal Público',
                    'placa_consultada': placa,
                    'nit_consultado': nit,
                    'datos_vehiculo': scraper.vehiculo_data
                }
                
                filename = f"runt_{placa}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(filename, 'w', encoding='utf-8') as f:
                    json.dump(output_data, f, ensure_ascii=False, indent=2)
                
                print(f"✅ Datos guardados en {filename}")
                print(json.dumps(output_data, ensure_ascii=False, indent=2))
            else:
                print("❌ Error extrayendo datos")
        else:
            print("❌ Error en la búsqueda")
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        print(f"❌ Error: {e}")
    finally:
        scraper.close()


if __name__ == "__main__":
    main()

