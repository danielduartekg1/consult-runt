#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER PORTAL DE TRÁNSITO ITAGÜÍ
==================================

Script optimizado para consultar infracciones y multas de tránsito en el 
Portal de Tránsito de Itagüí. Optimizado para respuesta rápida (< 30 seg).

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

class PortalItaguiScraper:
    def __init__(self, headless=False, tipo_consulta='multas'):
        """
        Inicializa el scraper del Portal de Itagüí
        
        Args:
            headless (bool): Si ejecutar el navegador en modo headless
            tipo_consulta (str): Tipo de consulta ('multas', 'infracciones', 'estado_vehiculo', etc.)
        """
        self.url = "https://comp.transitoitagui.gov.co/portal/qits/menuPrincipalPortal?execution=e2s1"
        self.driver = None
        self.wait = None
        self.headless = headless
        self.multas_data = []
        self.tipo_consulta = tipo_consulta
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
                               (document.querySelector('a') !== null ||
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
    
    def navigate_to_consulta(self, tipo_consulta='estado_vehiculo'):
        """
        Navega a la opción de consulta específica
        
        Args:
            tipo_consulta (str): Tipo de consulta a realizar
        """
        try:
            logger.info(f"🔧 Navegando a consulta: {tipo_consulta}")
            
            # Mapeo de tipos de consulta a textos de enlaces
            consulta_map = {
                'multas': 'Consultar y pagar sus multas',
                'infracciones': 'Consultar infracciones',
                'estado_vehiculo': 'Consultar estado del vehículo',
                'fotodeteccion': 'Consultar notificaciones fotodetección y otras',
                'licencias': 'Consultar licencias de conducción',
                'accidentes': 'Consulta accidentes y comparendos'
            }
            
            texto_buscar = consulta_map.get(tipo_consulta, 'Consultar estado del vehículo')
            
            # Primero esperar a que la página esté lista
            time.sleep(1)
            
            # Buscar el enlace de consulta con múltiples estrategias
            link_selectors = [
                f"//a[contains(text(), '{texto_buscar}')]",
                f"//*[contains(text(), '{texto_buscar}')]",
                f"//li[contains(., '{texto_buscar}')]//a",
                f"//div[contains(., '{texto_buscar}')]//a",
                "//a[contains(@href, 'estado')]",
                "//a[contains(@href, 'vehiculo')]"
            ]
            
            link_found = False
            for selector in link_selectors:
                try:
                    if selector.startswith("//"):
                        links = self.driver.find_elements(By.XPATH, selector)
                    else:
                        links = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    
                    for link in links:
                        try:
                            link_text = link.text.strip()
                            if link.is_displayed() and (texto_buscar.lower() in link_text.lower() or len(link_text) > 0):
                                # Hacer clic con JavaScript
                                self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", link)
                                time.sleep(0.3)
                                self.driver.execute_script("arguments[0].click();", link)
                                time.sleep(1.5)  # Esperar navegación a la nueva página
                                logger.info(f"✅ Navegado a: {texto_buscar}")
                                link_found = True
                                break
                        except:
                            continue
                    
                    if link_found:
                        break
                except:
                    continue
            
            if not link_found:
                logger.warning("⚠️ No se encontró el enlace de consulta, intentando búsqueda alternativa...")
                # Intentar buscar cualquier enlace que contenga palabras clave
                try:
                    all_links = self.driver.find_elements(By.TAG_NAME, "a")
                    for link in all_links:
                        link_text = link.text.strip().lower()
                        if 'estado' in link_text and 'vehiculo' in link_text:
                            self.driver.execute_script("arguments[0].click();", link)
                            time.sleep(1.5)
                            logger.info("✅ Navegado usando búsqueda alternativa")
                            link_found = True
                            break
                except:
                    pass
            
            # Esperar a que la nueva página cargue
            if link_found:
                self.wait_for_page_ready(timeout=5)
            
            return link_found
            
        except Exception as e:
            logger.error(f"❌ Error navegando a consulta: {e}")
            return False
    
    def perform_search(self, identification_number, tipo='placa'):
        """
        Realiza la búsqueda de estado del vehículo
        
        Args:
            identification_number (str): Placa del vehículo a consultar
            tipo (str): 'placa' (siempre placa para estado de vehículo)
            
        Returns:
            bool: True si la búsqueda fue exitosa
        """
        try:
            logger.info(f"🔍 Realizando búsqueda para: {identification_number} (tipo: {tipo})")
            
            # Esperar a que la página de consulta cargue completamente
            logger.info("⏳ Esperando a que la página de consulta cargue...")
            self.wait_for_page_ready(timeout=4)
            time.sleep(0.5)
            
            # Verificar que estamos en la página correcta buscando el campo de placa
            campo_placa_encontrado = False
            intentos = 0
            while not campo_placa_encontrado and intentos < 5:
                try:
                    # Buscar el label "Placa" o el campo de entrada
                    placa_label = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'Placa')]")
                    if placa_label:
                        logger.info("✅ Página de consulta de estado del vehículo cargada")
                        campo_placa_encontrado = True
                        break
                    time.sleep(0.5)
                    intentos += 1
                except:
                    time.sleep(0.5)
                    intentos += 1
            
            # Buscar campo de entrada de placa (después de navegar a "Consultar estado del vehículo")
            logger.info("🔍 Buscando campo de entrada de placa...")
            
            input_selectors = [
                "input[type='text']",
                "input[type='number']",
                "input[name*='placa']",
                "input[id*='placa']",
                "input[placeholder*='Placa']",
                "input.form-control",
                "input"
            ]
            
            search_input = None
            for selector in input_selectors:
                try:
                    elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    for elem in elements:
                        # Verificar que el campo esté cerca del label "Placa"
                        try:
                            # Buscar el label "Placa" y verificar que el input esté relacionado
                            parent = elem.find_element(By.XPATH, "./..")
                            parent_text = parent.text.lower()
                            if elem.is_displayed() and elem.is_enabled() and ('placa' in parent_text or elem.get_attribute('name') or elem.get_attribute('id')):
                                search_input = elem
                                logger.info(f"✅ Campo de placa encontrado usando selector: {selector}")
                                break
                        except:
                            if elem.is_displayed() and elem.is_enabled():
                                search_input = elem
                                logger.info(f"✅ Campo encontrado usando selector: {selector}")
                                break
                    if search_input:
                        break
                except:
                    continue
            
            if not search_input:
                # Intentar con JavaScript buscando cerca del label "Placa"
                search_input = self.driver.execute_script("""
                    // Buscar el label "Placa"
                    var labels = document.querySelectorAll('label, span, div');
                    var placaLabel = null;
                    for (var i = 0; i < labels.length; i++) {
                        if (labels[i].innerText && labels[i].innerText.toLowerCase().includes('placa')) {
                            placaLabel = labels[i];
                            break;
                        }
                    }
                    
                    // Buscar input cerca del label
                    if (placaLabel) {
                        var parent = placaLabel.parentElement;
                        var inputs = parent.querySelectorAll('input[type="text"], input[type="number"], input');
                        if (inputs.length > 0) {
                            return inputs[0];
                        }
                    }
                    
                    // Fallback: buscar cualquier input visible
                    var allInputs = document.querySelectorAll('input[type="text"], input[type="number"], input');
                    for (var i = 0; i < allInputs.length; i++) {
                        if (allInputs[i].offsetParent !== null && !allInputs[i].readOnly && !allInputs[i].disabled) {
                            return allInputs[i];
                        }
                    }
                    return null;
                """)
            
            if not search_input:
                raise Exception("No se encontró el campo de búsqueda de placa")
            
            logger.info("✅ Campo de placa encontrado")
            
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
            
            # Buscar y hacer clic en botón de consulta
            button_selectors = [
                "button[type='submit']",
                "input[type='submit']",
                "button:contains('Consultar')",
                "button:contains('Buscar')",
                "button.btn-primary",
                "button.btn",
                "//button[contains(text(), 'Consultar')]",
                "//button[contains(text(), 'Buscar')]",
                "//input[@type='submit']"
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
                            btn_text = btn.text.lower() if hasattr(btn, 'text') else ''
                            if 'consultar' in btn_text or 'buscar' in btn_text or not btn_text:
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
                    if (tables.length > 1) {  // Más de 1 porque puede tener header
                        return true;
                    }
                    
                    // Verificar si hay mensajes de error o sin resultados
                    var mensajes = document.querySelectorAll('[class*="mensaje"], [class*="alert"], [class*="info"]');
                    for (var i = 0; i < mensajes.length; i++) {
                        if (mensajes[i].innerText.trim().length > 0) {
                            return true;
                        }
                    }
                    
                    return false;
                """)
                
                if has_result:
                    logger.info("✅ Resultados detectados")
                    break
                
                time.sleep(0.3)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error en búsqueda: {e}")
            return False
    
    def extract_multas_data(self):
        """
        Extrae los datos de multas/infracciones de la tabla de resultados
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos de multas/infracciones...")
            
            # Verificar primero si hay mensaje de "sin resultados"
            alert_info = self.driver.execute_script("""
                var alertData = {
                    tiene_alertas: false,
                    mensaje: '',
                    tipo: ''
                };
                
                // Buscar mensajes de error o información (específico para Itagüí)
                var mensajes = document.querySelectorAll('[class*="mensaje"], [class*="alert"], [class*="info"], [class*="error"], [class*="warning"], [class*="alert-info"]');
                for (var i = 0; i < mensajes.length; i++) {
                    var text = mensajes[i].innerText.trim();
                    if (text && (text.toLowerCase().includes('no existe información') || 
                        text.toLowerCase().includes('no existe información asociada') ||
                        text.toLowerCase().includes('no tiene') || 
                        text.toLowerCase().includes('no se encontró') ||
                        text.toLowerCase().includes('sin resultados') ||
                        text.toLowerCase().includes('no existen'))) {
                        alertData.tiene_alertas = true;
                        alertData.mensaje = text;
                        alertData.tipo = 'mensaje';
                        break;
                    }
                }
                
                // Buscar específicamente el mensaje de Itagüí: "No existe información asociada al criterio de búsqueda ingresado"
                if (!alertData.tiene_alertas) {
                    var allElements = document.querySelectorAll('*');
                    for (var i = 0; i < allElements.length; i++) {
                        var elem = allElements[i];
                        var text = elem.innerText.trim();
                        if (text && text.toLowerCase().includes('no existe información asociada al criterio de búsqueda')) {
                            alertData.tiene_alertas = true;
                            alertData.mensaje = text;
                            alertData.tipo = 'elemento_dom';
                            break;
                        }
                    }
                }
                
                // Buscar en el texto del body
                if (!alertData.tiene_alertas) {
                    var bodyText = document.body.innerText;
                    if (bodyText.toLowerCase().includes('no existe información asociada') ||
                        bodyText.toLowerCase().includes('no tiene multas') ||
                        bodyText.toLowerCase().includes('no se encontró información')) {
                        alertData.tiene_alertas = true;
                        alertData.mensaje = 'No existe información asociada al criterio de búsqueda ingresado';
                        alertData.tipo = 'body_text';
                    }
                }
                
                return alertData;
            """)
            
            # Si hay alerta de "no hay resultados", dejar array vacío (consistente con otros scrapers)
            if alert_info.get('tiene_alertas'):
                mensaje = alert_info.get('mensaje', 'No se encontraron resultados')
                logger.info(f"ℹ️ Sin resultados detectado: {mensaje}")
                # Dejar el array vacío cuando no hay resultados (consistente con otros scrapers)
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
                                    multa.placa = cellText;
                                } else if (cellLower.includes('documento') || cellLower.includes('cédula') || /^[0-9]{7,10}$/.test(cellText)) {
                                    multa.documento = cellText;
                                } else if (cellLower.includes('fecha') || /\\d{1,2}[\\/\\-]\\d{1,2}[\\/\\-]\\d{2,4}/.test(cellText)) {
                                    multa.fecha = cellText;
                                } else if (cellLower.includes('pendiente') || cellLower.includes('pagado') || cellLower.includes('cancelado')) {
                                    multa.estado = cellText;
                                } else if (cellLower.includes('cop') || cellLower.includes('$') || /[0-9]{1,3}(\\.[0-9]{3})*/.test(cellText)) {
                                    if (!multa.valor) {
                                        multa.valor = cellText;
                                    } else {
                                        multa.total = cellText;
                                    }
                                } else if (cellText.length > 10 && !multa.infraccion) {
                                    multa.infraccion = cellText;
                                }
                                
                                multa.detalles['columna_' + j] = cellText;
                            }
                            
                            // Solo agregar si tiene datos válidos
                            if (multa.placa || multa.documento || multa.infraccion || multa.fecha) {
                                data.push(multa);
                            }
                        }
                    }
                    
                    if (data.length > 0) break;
                }
                
                return data;
            """)
            
            self.multas_data = table_data
            
            # Si no se encontraron datos, verificar mensajes específicos de Itagüí
            if len(self.multas_data) == 0:
                try:
                    # Buscar el mensaje específico de Itagüí
                    mensajes = self.driver.find_elements(By.XPATH, 
                        "//*[contains(text(), 'No existe información asociada') or " +
                        "contains(text(), 'no existe información') or " +
                        "contains(text(), 'No tiene') or " +
                        "contains(text(), 'no se encontró') or " +
                        "contains(text(), 'sin resultados')]")
                    
                    if mensajes:
                        mensaje_texto = mensajes[0].text.strip()
                        logger.info(f"ℹ️ Sin resultados detectado: {mensaje_texto}")
                        # Dejar el array vacío cuando no hay resultados (consistente con otros scrapers)
                        self.multas_data = []
                    else:
                        # Buscar en elementos con clase de alerta
                        try:
                            alert_elements = self.driver.find_elements(By.CSS_SELECTOR, 
                                "[class*='alert'], [class*='mensaje'], [class*='info']")
                            for elem in alert_elements:
                                texto = elem.text.strip()
                                if 'no existe información' in texto.lower() or 'no existe información asociada' in texto.lower():
                                    logger.info(f"ℹ️ Sin resultados detectado: {texto}")
                                    # Dejar el array vacío cuando no hay resultados (consistente con otros scrapers)
                                    self.multas_data = []
                                    break
                        except:
                            pass
                except Exception as e:
                    logger.warning(f"⚠️ Error buscando mensajes: {e}")
                    pass
            
            if len(self.multas_data) == 0:
                logger.info("ℹ️ No se encontraron resultados")
            else:
                logger.info(f"✅ Extracción completada: {len(self.multas_data)} registros encontrados")
                
                for i, multa in enumerate(self.multas_data, 1):
                    logger.info(f"✅ Registro {i}: {multa.get('placa', multa.get('documento', 'N/A'))} - {multa.get('infraccion', multa.get('fecha', 'N/A')[:30])}...")
            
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
            
            json_filename = f"multas_itagui_{identification_number}_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'fecha_extraccion': datetime.now().isoformat(),
                    'portal': 'Itagüí - Portal de Tránsito',
                    'tipo_consulta': self.tipo_consulta,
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
            print(f"📊 RESUMEN DE CONSULTA - ITAGÜÍ")
            print(f"🔍 Consulta: {identification_number} ({self.tipo_consulta})")
            print("="*80)
            print(f"📅 Fecha de extracción: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"🔢 Total de registros encontrados: {len(self.multas_data)}")
            
            # Si no hay registros, mostrar mensaje
            if len(self.multas_data) == 0:
                print(f"\nℹ️ RESULTADO DE LA CONSULTA:")
                print(f"   No existe información asociada al criterio de búsqueda ingresado")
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
                    if 'pendiente' in estado:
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
                    if multa.get('infraccion'):
                        print(f"   Infracción: {multa['infraccion'][:50]}...")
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
    
    def run_scraping(self, identification_number, tipo='placa'):
        """
        Ejecuta el proceso completo de scraping
        
        Args:
            identification_number (str): Placa o documento a consultar
            tipo (str): 'placa' o 'documento'
            
        Returns:
            bool: True si el proceso fue exitoso
        """
        try:
            logger.info(f"🚀 Iniciando scraping para: {identification_number} (tipo: {tipo})")
            
            # Navegar a la página principal
            self.driver.get(self.url)
            logger.info(f"🌐 Navegando a: {self.url}")
            
            # Esperar a que la página esté lista
            self.wait_for_page_ready(timeout=5)
            
            # Navegar a la opción de consulta (primero debe ir a "Consultar estado del vehículo")
            if not self.navigate_to_consulta(self.tipo_consulta):
                logger.error("❌ Error navegando a la opción de consulta")
                return False
            
            # Esperar un momento para que la página cargue completamente
            time.sleep(1)
            
            # Realizar búsqueda (ahora el campo de placa debería estar visible)
            if not self.perform_search(identification_number, tipo):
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
                screenshot_path = f"resultado_itagui_{identification_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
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
        
        IDENTIFICATION_NUMBER = "ABC123"  # Valor por defecto para ejecución standalone
        TIPO_CONSULTA = "placa"  # Valor por defecto
        TIPO_SERVICIO = "estado_vehiculo"  # Valor por defecto
        HEADLESS_MODE = SCRAPER_HEADLESS
        
        logger.info(f"📋 Configuración cargada desde settings.py")
        logger.info(f"   - Tipo: {TIPO_CONSULTA}")
        logger.info(f"   - Consulta: {IDENTIFICATION_NUMBER}")
        logger.info(f"   - Servicio: {TIPO_SERVICIO}")
        logger.info(f"   - Headless: {HEADLESS_MODE}")
        
    except ImportError:
        logger.warning("⚠️ No se encontró config_itagui.py, usando valores por defecto")
        IDENTIFICATION_NUMBER = "ABC123"
        TIPO_CONSULTA = "placa"
        TIPO_SERVICIO = "multas"
        HEADLESS_MODE = False
    
    scraper = None
    
    try:
        logger.info("🚀 Iniciando Portal de Itagüí Scraper...")
        
        scraper = PortalItaguiScraper(headless=HEADLESS_MODE, tipo_consulta=TIPO_SERVICIO)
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
            if not HEADLESS_MODE and logger.level == logging.DEBUG:
                logger.info("⏳ Esperando 5 segundos antes de cerrar el navegador...")
                time.sleep(5)
            scraper.close()

if __name__ == "__main__":
    main()

