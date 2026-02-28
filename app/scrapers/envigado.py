#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER PORTAL DE MOVILIDAD ENVIGADO
====================================

Script optimizado para consultar multas y acuerdos de pago en el Portal de 
Movilidad de Envigado. Optimizado para respuesta rápida (< 30 seg).

Autor: Benjamin Montes
Fecha: Enero 2025
"""

import time
import logging
import json
import re
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PortalEnvigadoScraper:
    def __init__(self, headless=False):
        """
        Inicializa el scraper del Portal de Envigado
        
        Args:
            headless (bool): Si ejecutar el navegador en modo headless
        """
        self.url = "https://movilidad.envigado.gov.co/portal-servicios/#/public"
        self.driver = None
        self.wait = None
        self.headless = headless
        self.multas_data = []
        self.angular_checked = False
        self.angular_present = False
        self.angular_js = False
        self.angular_modern = False
        
    def setup_driver(self):
        """Configura el driver de Chrome con opciones optimizadas"""
        try:
            chrome_options = Options()
            
            if self.headless:
                chrome_options.add_argument("--headless")
            
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
            chrome_options.add_argument("--ignore-certificate-errors")
            
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            import os
            in_container = os.getenv("K_SERVICE") or os.path.exists("/.dockerenv")
            container_chrome = "/opt/chrome/chrome"
            container_chromedriver = "/usr/local/bin/chromedriver"
            if in_container and os.path.isfile(container_chrome) and os.path.isfile(container_chromedriver):
                chrome_options.binary_location = container_chrome
                logger.info(f"ℹ️ Usando Chrome en contenedor: {container_chrome}")
                service = Service(container_chromedriver)
                self.driver = webdriver.Chrome(service=service, options=chrome_options)
            else:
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
            
            # Timeout reducido para respuesta rápida (API < 30 seg)
            self.wait = WebDriverWait(self.driver, 10)
            
            logger.info("✅ Driver configurado correctamente")
            
        except Exception as e:
            logger.error(f"❌ Error configurando driver: {e}")
            raise
    
    def wait_for_page_ready(self, timeout=5):
        """
        Espera optimizada a que la página esté lista
        Usa polling rápido para detectar elementos clave
        """
        try:
            logger.info("⏳ Verificando que la página esté lista...")
            
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    page_ready = self.driver.execute_script("""
                        return document.readyState === 'complete' &&
                               (document.querySelector('input') !== null ||
                                document.body.innerText.length > 100);
                    """)
                    
                    if page_ready:
                        logger.info("✅ Página lista")
                        return True
                    
                    time.sleep(0.5)
                except:
                    time.sleep(0.5)
            
            logger.warning("⚠️ Timeout esperando página, continuando...")
            return True
            
        except Exception as e:
            logger.warning(f"⚠️ Error verificando página: {e}")
            return True
    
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
    
    def perform_search(self, identification_number):
        """
        Realiza la búsqueda de multas/acuerdos de pago
        
        Args:
            identification_number (str): Placa o número de identificación a consultar
            
        Returns:
            bool: True si la búsqueda fue exitosa
        """
        try:
            logger.info(f"🔍 Realizando búsqueda para: {identification_number}")
            
            # Esperar a que Angular cargue (si está presente)
            self.wait_for_angular_to_load(timeout=5)
            if self.angular_present:
                time.sleep(0.5)
            
            # Buscar campo de entrada (placeholder: "Ingrese número de identificación o número de placa")
            logger.info("🔍 Buscando campo de entrada...")
            
            input_selectors = [
                "input[placeholder*='identificación']",
                "input[placeholder*='placa']",
                "input[type='text']",
                "input[type='number']",
                "input.form-control",
                "input"
            ]
            
            search_input = None
            for selector in input_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        if elem.is_displayed() and elem.is_enabled():
                            placeholder = elem.get_attribute('placeholder') or ''
                            if 'identificación' in placeholder.lower() or 'placa' in placeholder.lower() or not search_input:
                                search_input = elem
                                logger.info(f"✅ Campo encontrado usando selector: {selector}")
                                break
                    if search_input:
                        break
                except:
                    continue
            
            if not search_input:
                # Intentar con JavaScript
                search_input = self.driver.execute_script("""
                    var inputs = document.querySelectorAll('input[type="text"], input[type="number"], input');
                    for (var i = 0; i < inputs.length; i++) {
                        var input = inputs[i];
                        var placeholder = input.placeholder || '';
                        if (input.offsetParent !== null && 
                            !input.readOnly && 
                            !input.disabled &&
                            (placeholder.toLowerCase().includes('identificación') || 
                             placeholder.toLowerCase().includes('placa') ||
                             inputs.length === 1)) {
                            return input;
                        }
                    }
                    return null;
                """)
            
            if not search_input:
                raise Exception("No se encontró el campo de búsqueda")
            
            logger.info("✅ Campo de búsqueda encontrado")
            
            # Forzar interactuabilidad del campo
            self.driver.execute_script("""
                var element = arguments[0];
                element.removeAttribute('readonly');
                element.removeAttribute('disabled');
                element.style.display = 'block';
                element.style.visibility = 'visible';
                element.style.opacity = '1';
                element.style.zIndex = '99999';
                element.style.pointerEvents = 'auto';
                element.focus();
                element.scrollIntoView({behavior: 'smooth', block: 'center'});
            """, search_input)
            
            time.sleep(0.3)
            
            # Limpiar campo y escribir valor
            search_input.clear()
            time.sleep(0.3)
            
            # Escribir valor con JavaScript
            self.driver.execute_script("""
                var element = arguments[0];
                var value = arguments[1];
                element.value = value;
                element.dispatchEvent(new Event('input', { bubbles: true }));
                element.dispatchEvent(new Event('change', { bubbles: true }));
                element.dispatchEvent(new Event('keyup', { bubbles: true }));
            """, search_input, identification_number)
            
            logger.info(f"✅ Valor ingresado: {identification_number}")
            time.sleep(0.3)
            
            # Buscar botón de búsqueda (icono de lupa)
            button_selectors = [
                "button[type='submit']",
                "button:has(svg)",
                "button:has(.fa-search)",
                "button[class*='search']",
                "button[class*='buscar']",
                "//button[contains(@class, 'search')]",
                "//button[.//svg]",
                "//button[.//*[contains(@class, 'fa-search')]]"
            ]
            
            search_button = None
            for selector in button_selectors:
                try:
                    if selector.startswith("//"):
                        buttons = self.driver.find_elements(By.XPATH, selector)
                    else:
                        buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for btn in buttons:
                        if btn.is_displayed() and btn.is_enabled():
                            # Verificar si tiene icono de lupa
                            try:
                                has_search_icon = btn.find_elements(By.CSS_SELECTOR, "svg, .fa-search, [class*='search']")
                                if has_search_icon or not search_button:
                                    search_button = btn
                                    break
                            except:
                                if not search_button:
                                    search_button = btn
                                    break
                    
                    if search_button:
                        break
                except:
                    continue
            
            if not search_button:
                # Buscar cualquier botón visible cerca del input
                try:
                    parent = search_input.find_element(By.XPATH, "./..")
                    buttons = parent.find_elements(By.TAG_NAME, "button")
                    for btn in buttons:
                        if btn.is_displayed() and btn.is_enabled():
                            search_button = btn
                            break
                except:
                    pass
            
            if search_button:
                self.driver.execute_script("""
                    var element = arguments[0];
                    element.style.display = 'block';
                    element.style.visibility = 'visible';
                    element.style.opacity = '1';
                    element.style.zIndex = '99999';
                    element.style.pointerEvents = 'auto';
                """, search_button)
                
                time.sleep(0.3)
                self.driver.execute_script("arguments[0].click();", search_button)
                logger.info("✅ Búsqueda iniciada")
            else:
                # Intentar con Enter
                search_input.send_keys(Keys.RETURN)
                logger.info("✅ Búsqueda iniciada con Enter")
            
            # Espera optimizada para resultados con polling rápido
            logger.info("⏳ Esperando resultados...")
            max_wait = 8
            start_time = time.time()
            
            while time.time() - start_time < max_wait:
                has_result = self.driver.execute_script("""
                    // Verificar si hay tabla de resultados
                    var tables = document.querySelectorAll('table tbody tr, table tr');
                    if (tables.length > 1) {
                        return true;
                    }
                    
                    // Verificar si hay mensaje de "no presenta multas"
                    var bodyText = document.body.innerText;
                    if (bodyText.includes('no presenta ninguna multa') ||
                        bodyText.includes('no presenta') ||
                        bodyText.includes('acuerdos de pago vigentes')) {
                        return true;
                    }
                    
                    // Verificar si hay elementos de resultado
                    var resultados = document.querySelectorAll('[class*="resultado"], [class*="multa"], [class*="acuerdo"]');
                    if (resultados.length > 0) {
                        return true;
                    }
                    
                    return false;
                """)
                
                if has_result:
                    logger.info("✅ Resultados detectados")
                    break
                
                time.sleep(0.3)
            
            # Esperar un poco más solo si Angular está presente
            if self.angular_present:
                time.sleep(0.5)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error en búsqueda: {e}")
            return False
    
    def extract_multas_data(self):
        """
        Extrae los datos de multas/acuerdos de pago
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos de multas/acuerdos...")
            
            # Verificar primero si hay mensaje de "no presenta multas"
            alert_info = self.driver.execute_script("""
                var alertData = {
                    tiene_alertas: false,
                    mensaje: '',
                    tipo: ''
                };
                
                // Buscar el mensaje específico de Envigado en elementos específicos (no en todo el body)
                var elementos = document.querySelectorAll('p, div, span, h1, h2, h3, h4, h5, h6');
                for (var i = 0; i < elementos.length; i++) {
                    var elem = elementos[i];
                    var text = elem.innerText.trim();
                    
                    // Buscar el mensaje exacto sin incluir todo el contenido del body
                    if (text && text.includes('no presenta ninguna multa o acuerdos de pago vigentes')) {
                        // Extraer solo la parte relevante del mensaje
                        var mensajeCompleto = 'En este momento no presenta ninguna multa o acuerdos de pago vigentes en la Secretaría de Movilidad de Envigado.';
                        
                        // Verificar que el elemento no sea demasiado grande (para evitar capturar todo el body)
                        var childCount = elem.children.length;
                        var textLength = text.length;
                        
                        // Si el texto es razonablemente corto o contiene el mensaje específico
                        if (textLength < 500 || text.includes(mensajeCompleto)) {
                            alertData.tiene_alertas = true;
                            alertData.mensaje = mensajeCompleto;  // Usar mensaje limpio
                            alertData.tipo = 'elemento_dom';
                            break;
                        }
                    }
                }
                
                // Si no se encontró en elementos específicos, buscar en el body pero extraer solo el mensaje
                if (!alertData.tiene_alertas) {
                    var bodyText = document.body.innerText;
                    if (bodyText.includes('no presenta ninguna multa o acuerdos de pago vigentes')) {
                        alertData.tiene_alertas = true;
                        alertData.mensaje = 'En este momento no presenta ninguna multa o acuerdos de pago vigentes en la Secretaría de Movilidad de Envigado.';
                        alertData.tipo = 'body_text';
                    }
                }
                
                return alertData;
            """)
            
            # Si hay alerta de "no hay multas", dejar el array vacío (como en Itagüí)
            if alert_info.get('tiene_alertas'):
                mensaje = alert_info.get('mensaje', 'En este momento no presenta ninguna multa o acuerdos de pago vigentes en la Secretaría de Movilidad de Envigado.')
                logger.info(f"ℹ️ Sin multas detectado: {mensaje}")
                # Dejar el array vacío cuando no hay multas (consistente con Itagüí)
                self.multas_data = []
                return True
            
            # Extraer datos de tabla
            table_data = self.driver.execute_script("""
                var tables = document.querySelectorAll('table');
                var data = [];
                
                for (var t = 0; t < tables.length; t++) {
                    var table = tables[t];
                    var rows = table.querySelectorAll('tbody tr, tr:not(:first-child)');
                    
                    for (var i = 0; i < rows.length; i++) {
                        var row = rows[i];
                        var cells = row.querySelectorAll('td, th');
                        
                        if (cells.length >= 3) {
                            var multa = {
                                fila: i + 1,
                                placa: '',
                                documento: '',
                                multa: '',
                                acuerdo_pago: '',
                                fecha: '',
                                estado: '',
                                valor: '',
                                total: '',
                                detalles: {}
                            };
                            
                            // Extraer datos de cada columna
                            for (var j = 0; j < cells.length; j++) {
                                var cellText = cells[j].innerText.trim();
                                var cellLower = cellText.toLowerCase();
                                
                                // Detectar tipo de dato por contenido
                                if (cellLower.includes('placa') || /^[A-Z]{3}[0-9]{3}$/i.test(cellText)) {
                                    multa.placa = cellText;
                                } else if (cellLower.includes('documento') || cellLower.includes('identificación') || /^[0-9]{7,10}$/.test(cellText)) {
                                    multa.documento = cellText;
                                } else if (cellLower.includes('fecha') || /\\d{1,2}[\\/\\-]\\d{1,2}[\\/\\-]\\d{2,4}/.test(cellText)) {
                                    multa.fecha = cellText;
                                } else if (cellLower.includes('pendiente') || cellLower.includes('pagado') || cellLower.includes('vigente')) {
                                    multa.estado = cellText;
                                } else if (cellLower.includes('acuerdo') || cellLower.includes('cuota')) {
                                    multa.acuerdo_pago = cellText;
                                } else if (cellLower.includes('cop') || cellLower.includes('$') || /[0-9]{1,3}(\\.[0-9]{3})*/.test(cellText)) {
                                    if (!multa.valor) {
                                        multa.valor = cellText;
                                    } else {
                                        multa.total = cellText;
                                    }
                                } else if (cellText.length > 10 && !multa.multa) {
                                    multa.multa = cellText;
                                }
                                
                                multa.detalles['columna_' + j] = cellText;
                            }
                            
                            // Solo agregar si tiene datos válidos
                            if (multa.placa || multa.documento || multa.multa || multa.acuerdo_pago || multa.fecha) {
                                data.push(multa);
                            }
                        }
                    }
                    
                    if (data.length > 0) break;
                }
                
                return data;
            """)
            
            self.multas_data = table_data
            
            # Si no se encontraron datos, verificar mensajes (pero dejar array vacío)
            if len(self.multas_data) == 0:
                try:
                    mensajes = self.driver.find_elements(By.XPATH, 
                        "//*[contains(text(), 'no presenta ninguna multa o acuerdos de pago vigentes')]")
                    
                    if mensajes:
                        logger.info("ℹ️ Sin multas detectado: No presenta ninguna multa o acuerdos de pago vigentes")
                        # Dejar el array vacío (consistente con otros scrapers)
                        self.multas_data = []
                except:
                    pass
            
            if len(self.multas_data) == 0:
                logger.info("ℹ️ No se encontraron multas o acuerdos de pago")
            else:
                logger.info(f"✅ Extracción completada: {len(self.multas_data)} registros encontrados")
                
                for i, multa in enumerate(self.multas_data, 1):
                    logger.info(f"✅ Registro {i}: {multa.get('placa', multa.get('documento', 'N/A'))} - {multa.get('multa', multa.get('acuerdo_pago', 'N/A')[:30])}...")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error extrayendo datos: {e}")
            return False
    
    def save_data_to_json(self, identification_number):
        """
        Guarda los datos extraídos en formato JSON
        
        Args:
            identification_number (str): Placa o documento consultado
            
        Returns:
            str: Ruta del archivo JSON generado
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            json_filename = f"multas_envigado_{identification_number}_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'fecha_extraccion': datetime.now().isoformat(),
                    'portal': 'Envigado - Portal de Movilidad',
                    'identificacion_consultada': identification_number,
                    'total_registros': len(self.multas_data),
                    'registros': self.multas_data
                }, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ Datos guardados en JSON: {json_filename}")
            return json_filename
            
        except Exception as e:
            logger.error(f"❌ Error guardando datos: {e}")
            return None
    
    def print_summary(self, identification_number):
        """
        Imprime un resumen detallado de los datos extraídos
        
        Args:
            identification_number (str): Placa o documento consultado
        """
        try:
            print("\n" + "="*80)
            print(f"📊 RESUMEN DE CONSULTA - ENVIGADO")
            print(f"🔍 Consulta: {identification_number}")
            print("="*80)
            print(f"📅 Fecha de extracción: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"🔢 Total de registros encontrados: {len(self.multas_data)}")
            
            # Si no hay registros, mostrar mensaje
            if len(self.multas_data) == 0:
                print(f"\nℹ️ RESULTADO DE LA CONSULTA:")
                print(f"   En este momento no presenta ninguna multa o acuerdos de pago vigentes en la Secretaría de Movilidad de Envigado.")
                print("\n" + "="*80)
                return
            
            if self.multas_data:
                total_pagar = 0
                registros_pendientes = 0
                
                for multa in self.multas_data:
                    valor_texto = str(multa.get('total', multa.get('valor', '')))
                    if valor_texto and valor_texto != 'No aplica':
                        valor_limpio = re.sub(r'[^\d]', '', valor_texto)
                        try:
                            if valor_limpio:
                                total_pagar += int(valor_limpio)
                        except:
                            pass
                    
                    estado = str(multa.get('estado', '')).lower()
                    if 'pendiente' in estado or 'vigente' in estado:
                        registros_pendientes += 1
                
                print(f"💰 Total a pagar: COP {total_pagar:,}")
                print(f"📋 Registros pendientes: {registros_pendientes}")
                print("\n📋 DETALLE DE REGISTROS:")
                print("-" * 80)
                
                for i, multa in enumerate(self.multas_data, 1):
                    print(f"\n🚗 REGISTRO #{i}:")
                    if multa.get('placa'):
                        print(f"   Placa: {multa['placa']}")
                    if multa.get('documento'):
                        print(f"   Documento: {multa['documento']}")
                    if multa.get('multa'):
                        print(f"   Multa: {multa['multa'][:50]}...")
                    if multa.get('acuerdo_pago'):
                        print(f"   Acuerdo de pago: {multa['acuerdo_pago']}")
                    if multa.get('fecha'):
                        print(f"   Fecha: {multa['fecha']}")
                    if multa.get('estado'):
                        print(f"   Estado: {multa['estado']}")
                    if multa.get('valor'):
                        print(f"   Valor: {multa['valor']}")
                    if multa.get('total'):
                        print(f"   Total: {multa['total']}")
            
            print("\n" + "="*80)
            
        except Exception as e:
            logger.error(f"❌ Error imprimiendo resumen: {e}")
    
    def run_scraping(self, identification_number):
        """
        Ejecuta el proceso completo de scraping
        
        Args:
            identification_number (str): Placa o documento a consultar
            
        Returns:
            bool: True si el proceso fue exitoso
        """
        try:
            logger.info(f"🚀 Iniciando scraping para: {identification_number}")
            
            # Navegar a la página principal
            self.driver.get(self.url)
            logger.info(f"🌐 Navegando a: {self.url}")
            
            # Esperar a que la página esté lista
            self.wait_for_page_ready(timeout=5)
            
            # Realizar búsqueda (el campo está en la página principal)
            if not self.perform_search(identification_number):
                logger.error("❌ Error en la búsqueda")
                return False
            
            # Extraer datos
            if not self.extract_multas_data():
                logger.warning("⚠️ No se encontraron datos o error extrayendo")
            
            # Guardar datos en JSON
            json_file = self.save_data_to_json(identification_number)
            
            # Imprimir resumen
            self.print_summary(identification_number)
            
            # Capturar screenshot final (opcional)
            try:
                screenshot_path = f"resultado_envigado_{identification_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
                self.driver.save_screenshot(screenshot_path)
                logger.info(f"📸 Screenshot guardado: {screenshot_path}")
            except Exception as e:
                logger.warning(f"⚠️ No se pudo guardar screenshot: {e}")
            
            logger.info("✅ Scraping completado exitosamente")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error en scraping: {e}")
            return False
    
    def close(self):
        """Cierra el driver del navegador"""
        if self.driver:
            self.driver.quit()
            logger.info("✅ Driver cerrado")

def main():
    """Función principal del script"""
    # Importar configuración general
    try:
        from app.config.settings import SCRAPER_HEADLESS
        
        IDENTIFICATION_NUMBER = "NFQ469"  # Valor por defecto para ejecución standalone
        HEADLESS_MODE = SCRAPER_HEADLESS
        
        logger.info(f"📋 Configuración cargada desde settings.py")
        logger.info(f"   - Consulta: {IDENTIFICATION_NUMBER}")
        logger.info(f"   - Headless: {HEADLESS_MODE}")
        
    except ImportError:
        logger.warning("⚠️ No se encontró settings.py, usando valores por defecto")
        IDENTIFICATION_NUMBER = "NFQ469"
        HEADLESS_MODE = False
    
    scraper = None
    
    try:
        logger.info("🚀 Iniciando Portal de Envigado Scraper...")
        
        scraper = PortalEnvigadoScraper(headless=HEADLESS_MODE)
        scraper.setup_driver()
        
        # Ejecutar scraping
        if scraper.run_scraping(IDENTIFICATION_NUMBER):
            logger.info("✅ Proceso de scraping completado exitosamente")
        else:
            logger.error("❌ Error en el proceso de scraping")
            
    except Exception as e:
        logger.error(f"❌ Error en ejecución principal: {e}")
        
    finally:
        if scraper:
            if not HEADLESS_MODE and logger.level == logging.DEBUG:
                logger.info("⏳ Esperando 5 segundos antes de cerrar el navegador...")
                time.sleep(5)
            scraper.close()

if __name__ == "__main__":
    main()

