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
        
    def setup_driver(self):
        """Configura el driver de Chrome con opciones optimizadas"""
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument("--headless")
            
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
            
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # Usar webdriver-manager para manejar ChromeDriver automáticamente
            try:
                import os
                driver_path = ChromeDriverManager().install()
                
                if 'THIRD_PARTY' in driver_path or 'NOTICES' in driver_path or not os.access(driver_path, os.X_OK):
                    driver_dir = os.path.dirname(driver_path)
                    if os.path.exists(driver_dir):
                        for file in os.listdir(driver_dir):
                            file_path = os.path.join(driver_dir, file)
                            if (file.startswith('chromedriver') or file == 'chromedriver') and os.access(file_path, os.X_OK):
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
            
            # Timeout reducido para respuesta rápida
            self.wait = WebDriverWait(self.driver, 10)
            
            logger.info("✅ Driver configurado correctamente")
            
        except Exception as e:
            logger.error(f"❌ Error configurando driver: {e}")
            raise
    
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
    
    def wait_for_angular_to_load(self, timeout=8):
        """Espera a que AngularJS/Angular cargue completamente"""
        try:
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    # Verificar que Angular esté listo
                    angular_ready = self.driver.execute_script("""
                        return typeof angular !== 'undefined' && 
                               angular.element(document).injector() !== undefined;
                    """)
                    if angular_ready:
                        # Esperar un poco más para que los componentes carguen
                        time.sleep(0.5)
                        return True
                except:
                    pass
                time.sleep(0.3)
            logger.warning("⚠️ Timeout esperando Angular")
            return False
        except Exception as e:
            logger.warning(f"⚠️ Error verificando Angular: {e}")
            return False
    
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
            self.wait_for_page_ready(timeout=5)
            self.wait_for_angular_to_load(timeout=8)
            time.sleep(1)
            
            # Los campos de Procedencia y Consultar Por ya vienen con valores por defecto (NACIONAL y Placa y Propietario)
            # Solo necesitamos verificar que estén correctos, pero no es necesario cambiarlos
            
            # Ingresar placa (usando el formcontrolname o el ID específico)
            try:
                placa_input = self.wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "input[formcontrolname='placa'], input#placaField, input#mat-input-3"))
                )
                placa_input.clear()
                placa_input.send_keys(placa.upper())
                logger.info(f"✅ Placa ingresada: {placa}")
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"❌ Error ingresando placa: {e}")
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
            try:
                nit_input = self.wait.until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "input[formcontrolname='documento'], input#mat-input-4"))
                )
                nit_input.clear()
                nit_input.send_keys(nit)
                logger.info(f"✅ NIT ingresado: {nit}")
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"❌ Error ingresando NIT: {e}")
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
                    time.sleep(2)
                    
                    # Verificar si hay error de captcha
                    if self.check_captcha_error():
                        logger.warning(f"⚠️ Captcha incorrecto en intento {attempt}")
                        if attempt < max_captcha_attempts:
                            # Limpiar el campo de captcha y esperar un poco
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
                    else:
                        # No hay error, la búsqueda fue exitosa
                        captcha_success = True
                        break
                        
                except Exception as e:
                    logger.error(f"❌ Error al hacer clic en consultar: {e}")
                    # Intentar con JavaScript como fallback
                    try:
                        self.driver.execute_script("""
                            var btn = document.querySelector('button[type="submit"]');
                            if (btn) btn.click();
                        """)
                        time.sleep(2)
                        
                        # Verificar error de captcha
                        if self.check_captcha_error():
                            if attempt < max_captcha_attempts:
                                time.sleep(1)
                                continue
                            else:
                                raise CaptchaError("Captcha incorrecto después de 3 intentos")
                        else:
                            captcha_success = True
                            break
                    except:
                        if attempt < max_captcha_attempts:
                            time.sleep(2)
                            continue
                        else:
                            return False
            
            if not captcha_success:
                logger.error("❌ No se pudo completar la búsqueda después de 3 intentos de captcha")
                raise CaptchaError("No se pudo completar la búsqueda después de 3 intentos de captcha")
            
            # Esperar a que cargue la página de resultados
            logger.info("⏳ Esperando resultados...")
            time.sleep(3)
            self.wait_for_page_ready(timeout=5)
            self.wait_for_angular_to_load(timeout=8)
            
            return True
                
        except Exception as e:
            logger.error(f"❌ Error en búsqueda: {e}")
            return False
    
    def extract_vehiculo_data(self):
        """
        Extrae los datos del vehículo de la página de resultados
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos del vehículo...")
            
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
                data.numero_serie = getValueByLabel('Número de serie') || getValueByLabel('NÚMERO DE SERIE') || '';
                data.numero_vin = getValueByLabel('Número de VIN') || getValueByLabel('NÚMERO DE VIN') || '';
                data.numero_puertas = getValueByLabel('Puertas') || getValueByLabel('PUERTAS') || '';
                
                // Ciudad matrícula (Autoridad de tránsito)
                data.ciudad_matricula = getValueByLabel('Autoridad de tránsito') || getValueByLabel('AUTORIDAD DE TRANSITO') || '';
                
                // Campos adicionales que pueden no estar disponibles (inicializar vacíos)
                data.categoria_producto = '';
                data.tipo_transmision = '';
                data.tipo_maquinaria = '';
                data.tipo_operacion = '';
                data.tipo_traccion = '';
                data.numero_unico_identificacion = '';
                data.tarjeta_registro = '';
                data.largo = '';
                
                // Campos específicos para placas MC (Alto, Ancho, Largo)
                if (esMC) {
                    data.alto = getValueByLabel('Alto') || getValueByLabel('ALTO') || '';
                    data.ancho = getValueByLabel('Ancho') || getValueByLabel('ANCHO') || '';
                    data.largo = getValueByLabel('Largo') || getValueByLabel('LARGO') || '';
                } else {
                    data.alto = '';
                    data.ancho = '';
                }
                
                // Extraer datos del panel "Datos Técnicos del Vehículo" si existe
                var tecnicosPanel = document.querySelector('mat-expansion-panel');
                if (tecnicosPanel) {
                    var panelContent = tecnicosPanel.querySelector('.mat-expansion-panel-body');
                    if (panelContent) {
                        // Buscar campos adicionales en este panel
                        var capacidadCarga = getValueByLabel('Capacidad de Carga');
                        var pesoBruto = getValueByLabel('Peso Bruto Vehicular');
                        var capacidadPasajeros = getValueByLabel('Capacidad de Pasajeros');
                        var capacidadPasajerosSentados = getValueByLabel('Capacidad Pasajeros Sentados');
                        var numeroEjes = getValueByLabel('Número de ejes');
                        
                        // Estos campos pueden ser útiles pero no están en la lista requerida
                        // Se pueden agregar si es necesario
                    }
                }
                
                // Limpiar valores vacíos y normalizar
                for (var key in data) {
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

