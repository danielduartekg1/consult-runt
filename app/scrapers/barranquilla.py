#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER PORTAL DE CONSULTA ESTADO DE CUENTA - BARRANQUILLA
==========================================================

Script principal para consultar infracciones de tránsito en el Portal de 
Consulta Estado de Cuenta de la Alcaldía de Barranquilla.
Extrae automáticamente información de infracciones por placa o cédula.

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

class PortalBarranquillaScraper:
    def __init__(self, headless=False):
        """
        Inicializa el scraper del Portal de Barranquilla
        
        Args:
            headless (bool): Si ejecutar el navegador en modo headless
        """
        self.url = "https://portal.barranquilla.gov.co:8181/ConsultaEstadoCuenta/#/"
        self.driver = None
        self.wait = None
        self.headless = headless
        self.infracciones_data = []
        self.consulta_tipo = None  # 'placa' o 'cedula'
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
            chrome_options.add_argument("--ignore-certificate-errors")  # Para el puerto 8181 con certificado
            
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
        Espera optimizada a que la página esté lista (sin esperar AngularJS completo)
        Usa polling rápido para detectar elementos clave
        """
        try:
            logger.info("⏳ Verificando que la página esté lista...")
            
            # Espera rápida con polling cada 0.3 segundos
            start_time = time.time()
            while time.time() - start_time < timeout:
                try:
                    # Verificar elementos clave de la página
                    page_ready = self.driver.execute_script("""
                        return document.readyState === 'complete' &&
                               (document.querySelector('input[type="text"]') !== null ||
                                document.querySelector('button') !== null ||
                                document.body.innerText.includes('Consulta Estado de Cuenta') ||
                                document.body.innerText.includes('Placa') ||
                                document.body.innerText.includes('Cédula'));
                    """)
                    
                    if page_ready:
                        logger.info("✅ Página lista")
                        return True
                    
                    time.sleep(0.3)  # Polling optimizado
                except:
                    time.sleep(0.3)
            
            logger.warning("⚠️ Timeout esperando página, continuando...")
            return True  # Continuar de todas formas
            
        except Exception as e:
            logger.warning(f"⚠️ Error verificando página: {e}")
            return True  # Continuar de todas formas
    
    def select_tab(self, tipo='placa'):
        """
        Selecciona la pestaña de búsqueda (Placa o Cédula)
        
        Args:
            tipo (str): 'placa' o 'cedula'
        """
        try:
            logger.info(f"🔧 Seleccionando pestaña: {tipo}")
            self.consulta_tipo = tipo
            
            # Buscar las pestañas
            tab_selectors = [
                f"//*[contains(text(), '{tipo.capitalize()}')]",
                f"//*[contains(text(), '{tipo.upper()}')]",
                f"//*[contains(@class, 'tab') and contains(text(), '{tipo}')]",
                f"//button[contains(text(), '{tipo.capitalize()}')]",
                f"//a[contains(text(), '{tipo.capitalize()}')]"
            ]
            
            tab_found = False
            for selector in tab_selectors:
                try:
                    if selector.startswith("//"):
                        tab = self.driver.find_element(By.XPATH, selector)
                    else:
                        tab = self.driver.find_element(By.CSS_SELECTOR, selector)
                    
                    if tab.is_displayed():
                        # Hacer clic con JavaScript para evitar problemas de interactividad
                        self.driver.execute_script("arguments[0].click();", tab)
                        time.sleep(0.5)  # Reducido de 2 a 0.5 segundos
                        logger.info(f"✅ Pestaña {tipo} seleccionada")
                        tab_found = True
                        break
                except NoSuchElementException:
                    continue
            
            if not tab_found:
                logger.warning("⚠️ No se encontró la pestaña, continuando...")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error seleccionando pestaña: {e}")
            return False
    
    def perform_search(self, identification_number, tipo='placa'):
        """
        Realiza la búsqueda de infracciones por placa o cédula
        
        Args:
            identification_number (str): Placa o número de cédula a consultar
            tipo (str): 'placa' o 'cedula'
            
        Returns:
            bool: True si la búsqueda fue exitosa
        """
        try:
            logger.info(f"🔍 Realizando búsqueda para: {identification_number} (tipo: {tipo})")
            
            # Seleccionar la pestaña correspondiente
            self.select_tab(tipo)
            time.sleep(0.3)  # Optimizado
            
            # Buscar campo de entrada
            input_selectors = [
                "input[type='text']",
                "input[placeholder*='Placa']",
                "input[placeholder*='Cédula']",
                "input[ng-model]",
                "input.form-control",
                "#placa",
                "#cedula",
                "input"
            ]
            
            search_input = None
            for selector in input_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        if elem.is_displayed() and elem.is_enabled():
                            search_input = elem
                            break
                    if search_input:
                        break
                except:
                    continue
            
            if not search_input:
                # Intentar con JavaScript
                search_input = self.driver.execute_script("""
                    var inputs = document.querySelectorAll('input[type="text"]');
                    for (var i = 0; i < inputs.length; i++) {
                        if (inputs[i].offsetParent !== null) {
                            return inputs[i];
                        }
                    }
                    return null;
                """)
            
            if not search_input:
                raise Exception("No se encontró el campo de búsqueda")
            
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
            
            time.sleep(0.5)
            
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
            time.sleep(0.5)
            
            # Buscar y hacer clic en botón de consulta
            button_selectors = [
                "button[type='submit']",
                "button:contains('CONSULTAR')",
                "button:contains('Consultar')",
                "button.btn-primary",
                "button.btn",
                "//button[contains(text(), 'CONSULTAR')]",
                "//button[contains(text(), 'Consultar')]"
            ]
            
            search_button = None
            for selector in button_selectors:
                try:
                    if selector.startswith("//"):
                        buttons = self.driver.find_elements(By.XPATH, selector)
                    else:
                        buttons = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for btn in buttons:
                        if btn.is_displayed() and ('consultar' in btn.text.lower() or 'consult' in btn.text.lower()):
                            search_button = btn
                            break
                    
                    if search_button:
                        break
                except:
                    continue
            
            if not search_button:
                # Buscar cualquier botón visible
                buttons = self.driver.find_elements(By.TAG_NAME, "button")
                for btn in buttons:
                    if btn.is_displayed() and btn.is_enabled():
                        search_button = btn
                        break
            
            if search_button:
                self.driver.execute_script("""
                    var element = arguments[0];
                    element.style.display = 'block';
                    element.style.visibility = 'visible';
                    element.style.opacity = '1';
                    element.style.zIndex = '99999';
                    element.style.pointerEvents = 'auto';
                """, search_button)
                
                time.sleep(0.3)  # Reducido de 1 a 0.3 segundos
                
                # Hacer clic con JavaScript
                self.driver.execute_script("arguments[0].click();", search_button)
                logger.info("✅ Búsqueda iniciada")
            else:
                # Intentar con Enter
                search_input.send_keys(Keys.RETURN)
                logger.info("✅ Búsqueda iniciada con Enter")
            
            # Espera optimizada para resultados con polling rápido
            logger.info("⏳ Esperando resultados...")
            max_wait = 8  # Máximo 8 segundos para resultados
            start_time = time.time()
            
            while time.time() - start_time < max_wait:
                # Verificar si hay alerta o tabla de resultados
                has_result = self.driver.execute_script("""
                    // Verificar si hay snackbar/alerta
                    var snackbars = document.querySelectorAll('.mat-mdc-snack-bar-label, .mdc-snackbar__label, [class*="snackbar"]');
                    if (snackbars.length > 0) {
                        for (var i = 0; i < snackbars.length; i++) {
                            if (snackbars[i].innerText.trim().length > 0) {
                                return true;
                            }
                        }
                    }
                    
                    // Verificar si hay tabla de resultados
                    var tables = document.querySelectorAll('table tbody tr');
                    if (tables.length > 0) {
                        return true;
                    }
                    
                    return false;
                """)
                
                if has_result:
                    logger.info("✅ Resultados detectados")
                    break
                
                time.sleep(0.3)  # Polling optimizado
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error en búsqueda: {e}")
            return False
    
    def extract_infracciones_data(self):
        """
        Extrae los datos de infracciones de la tabla de resultados
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos de infracciones...")
            
            # Verificar inmediatamente si hay alertas de "no hay infracciones"
            # Sin esperas innecesarias - polling rápido ya se hizo en perform_search
            alert_info = self.driver.execute_script("""
                var alertData = {
                    tiene_alertas: false,
                    mensaje: '',
                    tipo: '',
                    elemento_encontrado: null
                };
                
                // Buscar mensajes de snackbar/alertas de Angular Material (más específico)
                var selectors = [
                    '.mat-mdc-snack-bar-label',
                    '.mdc-snackbar__label',
                    '.mat-snack-bar-label',
                    '[class*="snackbar"]',
                    'simple-snack-bar .mat-mdc-snack-bar-label',
                    '.cdk-overlay-container .mat-mdc-snack-bar-label'
                ];
                
                for (var s = 0; s < selectors.length; s++) {
                    var snackbars = document.querySelectorAll(selectors[s]);
                    for (var i = 0; i < snackbars.length; i++) {
                        var elem = snackbars[i];
                        var text = elem.innerText.trim();
                        if (text && (text.toLowerCase().includes('no tiene infracciones') || 
                            text.toLowerCase().includes('no se encontró') ||
                            text.toLowerCase().includes('sin infracciones') ||
                            text.toLowerCase().includes('no tiene infracciones electronicas'))) {
                            alertData.tiene_alertas = true;
                            alertData.mensaje = text;
                            alertData.tipo = 'snackbar';
                            alertData.elemento_encontrado = selectors[s];
                            break;
                        }
                    }
                    if (alertData.tiene_alertas) break;
                }
                
                // Buscar en divs con mensajes de error o información
                if (!alertData.tiene_alertas) {
                    var mensajes = document.querySelectorAll('[class*="mensaje"], [class*="alert"], [class*="info"], [class*="error"], [class*="warning"]');
                    for (var i = 0; i < mensajes.length; i++) {
                        var text = mensajes[i].innerText.trim();
                        if (text && (text.toLowerCase().includes('no tiene infracciones') || 
                            text.toLowerCase().includes('no se encontró') ||
                            text.toLowerCase().includes('sin infracciones'))) {
                            alertData.tiene_alertas = true;
                            alertData.mensaje = text;
                            alertData.tipo = 'mensaje';
                            break;
                        }
                    }
                }
                
                // Buscar en todo el DOM con XPath-like search
                if (!alertData.tiene_alertas) {
                    var allElements = document.querySelectorAll('*');
                    for (var i = 0; i < allElements.length; i++) {
                        var elem = allElements[i];
                        var text = elem.innerText.trim();
                        if (text && (text.toLowerCase() === 'no tiene infracciones electronicas' ||
                            text.toLowerCase().includes('no se encontró información del vehículo'))) {
                            alertData.tiene_alertas = true;
                            alertData.mensaje = text;
                            alertData.tipo = 'elemento_dom';
                            break;
                        }
                    }
                }
                
                // Buscar en el texto del body como último recurso
                if (!alertData.tiene_alertas) {
                    var bodyText = document.body.innerText;
                    if (bodyText.toLowerCase().includes('no tiene infracciones electronicas') ||
                        bodyText.toLowerCase().includes('no se encontró información del vehículo')) {
                        alertData.tiene_alertas = true;
                        alertData.mensaje = 'No tiene infracciones electronicas';
                        alertData.tipo = 'body_text';
                    }
                }
                
                return alertData;
            """)
            
            # Si hay alerta de "no hay infracciones", dejar array vacío (consistente con otros scrapers)
            if alert_info.get('tiene_alertas'):
                mensaje = alert_info.get('mensaje', 'No tiene infracciones electronicas')
                logger.info(f"ℹ️ Sin infracciones detectado: {mensaje}")
                # Dejar el array vacío cuando no hay infracciones (consistente con otros scrapers)
                self.infracciones_data = []
                return True
            
            # Usar JavaScript para extraer datos de forma precisa
            table_data = self.driver.execute_script("""
                // Buscar tabla de resultados
                var tables = document.querySelectorAll('table');
                var data = [];
                
                for (var t = 0; t < tables.length; t++) {
                    var table = tables[t];
                    var rows = table.querySelectorAll('tbody tr, tr:not(:first-child)');
                    
                    for (var i = 0; i < rows.length; i++) {
                        var row = rows[i];
                        var cells = row.querySelectorAll('td, th');
                        
                        if (cells.length >= 3) {
                            var infraccion = {
                                fila: i + 1,
                                placa: '',
                                cedula: '',
                                infraccion: '',
                                fecha: '',
                                estado: '',
                                valor: '',
                                total: '',
                                comparendo: '',
                                detalles: {}
                            };
                            
                            // Extraer datos de cada columna
                            for (var j = 0; j < cells.length; j++) {
                                var cellText = cells[j].innerText.trim();
                                var cellLower = cellText.toLowerCase();
                                
                                // Detectar tipo de dato por contenido
                                if (cellLower.includes('placa') || /^[A-Z]{3}[0-9]{3}$/i.test(cellText)) {
                                    infraccion.placa = cellText;
                                } else if (cellLower.includes('cédula') || cellLower.includes('cedula') || /^[0-9]{7,10}$/.test(cellText)) {
                                    infraccion.cedula = cellText;
                                } else if (cellLower.includes('fecha') || /\\d{1,2}[\\/\\-]\\d{1,2}[\\/\\-]\\d{2,4}/.test(cellText)) {
                                    infraccion.fecha = cellText;
                                } else if (cellLower.includes('pendiente') || cellLower.includes('pagado') || cellLower.includes('cancelado')) {
                                    infraccion.estado = cellText;
                                } else if (cellLower.includes('cop') || cellLower.includes('$') || /[0-9]{1,3}(\\.[0-9]{3})*/.test(cellText)) {
                                    if (!infraccion.valor) {
                                        infraccion.valor = cellText;
                                    } else {
                                        infraccion.total = cellText;
                                    }
                                } else if (cellText.length > 10) {
                                    infraccion.infraccion = cellText;
                                }
                                
                                // Guardar todos los datos de la celda
                                infraccion.detalles['columna_' + j] = cellText;
                            }
                            
                            // Solo agregar si tiene datos válidos
                            if (infraccion.placa || infraccion.cedula || infraccion.infraccion) {
                                data.push(infraccion);
                            }
                        }
                    }
                    
                    if (data.length > 0) break;
                }
                
                // Si no hay tabla, buscar en divs o listas
                if (data.length === 0) {
                    var containers = document.querySelectorAll('.resultado, .infraccion, [class*="result"], [class*="infraccion"]');
                    for (var c = 0; c < containers.length; c++) {
                        var container = containers[c];
                        var text = container.innerText;
                        if (text.length > 50) {
                            data.push({
                                fila: c + 1,
                                contenido: text,
                                html: container.innerHTML
                            });
                        }
                    }
                }
                
                return data;
            """)
            
            self.infracciones_data = table_data
            
            # Si no se encontraron datos en tablas, verificar si hay mensaje de "sin infracciones"
            if len(self.infracciones_data) == 0:
                # Buscar mensajes de "no hay infracciones" en la página (búsqueda rápida)
                try:
                    # Búsqueda optimizada con múltiples selectores
                    selectors = [
                        (By.XPATH, "//*[contains(text(), 'No tiene infracciones')]"),
                        (By.XPATH, "//*[contains(text(), 'no se encontró información')]"),
                        (By.CSS_SELECTOR, ".mat-mdc-snack-bar-label"),
                        (By.CSS_SELECTOR, ".mdc-snackbar__label")
                    ]
                    
                    for by, selector in selectors:
                        try:
                            elementos = self.driver.find_elements(by, selector)
                            for elem in elementos:
                                texto = elem.text.strip()
                                if texto and ('no tiene infracciones' in texto.lower() or 
                                            'no se encontró' in texto.lower()):
                                    logger.info(f"ℹ️ Sin infracciones detectado: {texto}")
                                    # Dejar el array vacío (consistente con otros scrapers)
                                    self.infracciones_data = []
                                    break
                            if len(self.infracciones_data) == 0:
                                break
                        except:
                            continue
                except:
                    pass
            
            if len(self.infracciones_data) == 0:
                logger.info("ℹ️ No se encontraron infracciones")
            else:
                logger.info(f"✅ Extracción completada: {len(self.infracciones_data)} infracciones encontradas")
                
                # Mostrar resumen de datos extraídos
                for i, infraccion in enumerate(self.infracciones_data, 1):
                    logger.info(f"✅ Infracción {i}: {infraccion.get('placa', infraccion.get('cedula', 'N/A'))} - {infraccion.get('infraccion', infraccion.get('contenido', 'N/A')[:30])}...")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error extrayendo datos: {e}")
            return False
    
    def save_data_to_json(self, identification_number):
        """
        Guarda los datos extraídos en formato JSON
        
        Args:
            identification_number (str): Placa o cédula consultada
            
        Returns:
            str: Ruta del archivo JSON generado
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Guardar como JSON
            json_filename = f"multas_barranquilla_{identification_number}_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'fecha_extraccion': datetime.now().isoformat(),
                    'portal': 'Barranquilla - Consulta Estado de Cuenta',
                    'tipo_consulta': self.consulta_tipo,
                    'identificacion_consultada': identification_number,
                    'total_registros': len(self.infracciones_data),
                    'registros': self.infracciones_data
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
            identification_number (str): Placa o cédula consultada
        """
        try:
            print("\n" + "="*80)
            print(f"📊 RESUMEN DE INFRACCIONES - BARRANQUILLA")
            print(f"🔍 Consulta: {identification_number} ({self.consulta_tipo})")
            print("="*80)
            print(f"📅 Fecha de extracción: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"🔢 Total de infracciones encontradas: {len(self.infracciones_data)}")
            
            # Si no hay registros, mostrar mensaje
            if len(self.infracciones_data) == 0:
                print(f"\nℹ️ RESULTADO DE LA CONSULTA:")
                print(f"   No tiene infracciones electronicas")
                print("\n" + "="*80)
                return
            
            if self.infracciones_data:
                total_pagar = 0
                infracciones_pendientes = 0
                
                for infraccion in self.infracciones_data:
                    # Extraer números del total a pagar
                    valor_texto = str(infraccion.get('total', infraccion.get('valor', '')))
                    if valor_texto and valor_texto != 'No aplica':
                        valor_limpio = re.sub(r'[^\d]', '', valor_texto)
                        try:
                            if valor_limpio:
                                total_pagar += int(valor_limpio)
                        except:
                            pass
                    
                    estado = str(infraccion.get('estado', '')).lower()
                    if 'pendiente' in estado:
                        infracciones_pendientes += 1
                
                print(f"💰 Total a pagar: COP {total_pagar:,}")
                print(f"📋 Infracciones pendientes: {infracciones_pendientes}")
                print("\n📋 DETALLE DE INFRACCIONES:")
                print("-" * 80)
                
                for i, infraccion in enumerate(self.infracciones_data, 1):
                    print(f"\n🚗 INFRACCIÓN #{i}:")
                    if infraccion.get('placa'):
                        print(f"   Placa: {infraccion['placa']}")
                    if infraccion.get('cedula'):
                        print(f"   Cédula: {infraccion['cedula']}")
                    if infraccion.get('infraccion'):
                        print(f"   Infracción: {infraccion['infraccion'][:50]}...")
                    if infraccion.get('fecha'):
                        print(f"   Fecha: {infraccion['fecha']}")
                    if infraccion.get('estado'):
                        print(f"   Estado: {infraccion['estado']}")
                    if infraccion.get('valor'):
                        print(f"   Valor: {infraccion['valor']}")
                    if infraccion.get('total'):
                        print(f"   Total: {infraccion['total']}")
                    if infraccion.get('contenido'):
                        print(f"   Contenido: {infraccion['contenido'][:100]}...")
            
            print("\n" + "="*80)
            
        except Exception as e:
            logger.error(f"❌ Error imprimiendo resumen: {e}")
    
    def run_scraping(self, identification_number, tipo='placa'):
        """
        Ejecuta el proceso completo de scraping
        
        Args:
            identification_number (str): Placa o cédula a consultar
            tipo (str): 'placa' o 'cedula'
            
        Returns:
            bool: True si el proceso fue exitoso
        """
        try:
            logger.info(f"🚀 Iniciando scraping para: {identification_number} (tipo: {tipo})")
            
            # Navegar a la página
            self.driver.get(self.url)
            logger.info(f"🌐 Navegando a: {self.url}")
            
            # Espera optimizada para página lista
            self.wait_for_page_ready(timeout=5)
            
            # Realizar búsqueda
            if not self.perform_search(identification_number, tipo):
                logger.error("❌ Error en la búsqueda")
                return False
            
            # Extraer datos de infracciones
            if not self.extract_infracciones_data():
                logger.warning("⚠️ No se encontraron datos o error extrayendo")
                # Continuar de todas formas para guardar lo que haya
            
            # Guardar datos en JSON
            json_file = self.save_data_to_json(identification_number)
            
            # Imprimir resumen
            self.print_summary(identification_number)
            
            # Capturar screenshot final (solo si está habilitado, puede ser lento)
            # En producción/API, considerar deshabilitar screenshots para mayor velocidad
            try:
                screenshot_path = f"resultado_barranquilla_{identification_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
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
        TIPO_CONSULTA = "placa"  # Valor por defecto
        HEADLESS_MODE = SCRAPER_HEADLESS
        
        logger.info(f"📋 Configuración cargada desde settings.py")
        logger.info(f"   - Tipo: {TIPO_CONSULTA}")
        logger.info(f"   - Consulta: {IDENTIFICATION_NUMBER}")
        logger.info(f"   - Headless: {HEADLESS_MODE}")
        
    except ImportError:
        # Fallback a valores por defecto si no existe el archivo de configuración
        logger.warning("⚠️ No se encontró config_barranquilla.py, usando valores por defecto")
        IDENTIFICATION_NUMBER = "ABC123"
        TIPO_CONSULTA = "placa"
        HEADLESS_MODE = False
    
    scraper = None
    
    try:
        logger.info("🚀 Iniciando Portal de Barranquilla Scraper...")
        
        scraper = PortalBarranquillaScraper(headless=HEADLESS_MODE)
        scraper.setup_driver()
        
        # Ejecutar scraping
        if scraper.run_scraping(IDENTIFICATION_NUMBER, TIPO_CONSULTA):
            logger.info("✅ Proceso de scraping completado exitosamente")
        else:
            logger.error("❌ Error en el proceso de scraping")
            
    except Exception as e:
        logger.error(f"❌ Error en ejecución principal: {e}")
        
    finally:
        if scraper:
            # En modo API, cerrar inmediatamente. Solo esperar en modo debug
            if not HEADLESS_MODE and logger.level == logging.DEBUG:
                logger.info("⏳ Esperando 5 segundos antes de cerrar el navegador...")
                time.sleep(5)
            scraper.close()

if __name__ == "__main__":
    main()

