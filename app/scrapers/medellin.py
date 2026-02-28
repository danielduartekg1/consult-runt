#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SCRAPER PORTAL DE MOVILIDAD MEDELLÍN
====================================

Script principal para consultar multas de tránsito en el Portal de Movilidad de Medellín.
Extrae automáticamente información de multas por placa o documento de identidad.

Autor: Benjamin Montes
Fecha: Octubre 2025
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

class PortalMovilidadScraper:
    def __init__(self, headless=False):
        """
        Inicializa el scraper del Portal de Movilidad
        
        Args:
            headless (bool): Si ejecutar el navegador en modo headless
        """
        self.url = "https://www.medellin.gov.co/portal-movilidad/#/public"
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
        """Espera optimizada a que AngularJS/Angular cargue completamente"""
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
                            if (typeof angular !== 'undefined') {
                                try {
                                    var injector = angular.element(document).injector();
                                    if (injector && injector.get('$http').pendingRequests.length === 0) {
                                        var mainView = document.getElementById('mainView');
                                        if (mainView && mainView.innerHTML.trim()) {
                                            return true;
                                        }
                                    }
                                } catch(e) {}
                            }
                            return false;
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
    
    def close_modal_and_remove_overlays(self):
        """Cierra el modal inicial y remueve overlays interferentes"""
        try:
            logger.info("🔧 Cerrando modal y removiendo overlays...")
            
            # Buscar y cerrar modal
            modal_selectors = [".modal.show", ".modal.fade.show", ".modal[style*='display: block']"]
            
            for selector in modal_selectors:
                try:
                    modal = self.driver.find_element(By.CSS_SELECTOR, selector)
                    if modal.is_displayed():
                        logger.info(f"✅ Modal detectado: {selector}")
                        
                        # Cerrar con tecla Escape
                        body = self.driver.find_element(By.TAG_NAME, "body")
                        body.send_keys(Keys.ESCAPE)
                        time.sleep(0.5)
                        break
                except NoSuchElementException:
                    continue
            
            # Remover overlays interferentes
            self.driver.execute_script("""
                var elementsToRemove = ['.overlay', '.loading-overlay', '.spinner-overlay', '.modal-backdrop', '.backdrop'];
                elementsToRemove.forEach(function(selector) {
                    var elements = document.querySelectorAll(selector);
                    elements.forEach(function(element) {
                        element.remove();
                    });
                });
                
                document.body.classList.remove('modal-open');
                document.body.style.overflow = '';
                document.body.style.paddingRight = '';
            """)
            
            logger.info("✅ Modal cerrado y overlays removidos")
            time.sleep(0.5)
            return True
            
        except Exception as e:
            logger.error(f"❌ Error cerrando modal: {e}")
            return False
    
    def perform_search(self, identification_number):
        """
        Realiza la búsqueda de multas por placa o documento
        
        Args:
            identification_number (str): Placa o número de documento a consultar
            
        Returns:
            bool: True si la búsqueda fue exitosa
        """
        try:
            logger.info(f"🔍 Realizando búsqueda para: {identification_number}")
            
            # Buscar campo de búsqueda
            search_input = self.wait.until(EC.presence_of_element_located((By.ID, "busqueda")))
            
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
            
            # Buscar y hacer clic en botón de búsqueda
            search_button = self.wait.until(EC.presence_of_element_located((By.ID, "btnBuscar")))
            
            self.driver.execute_script("""
                var element = arguments[0];
                element.style.display = 'block';
                element.style.visibility = 'visible';
                element.style.opacity = '1';
                element.style.zIndex = '99999';
                element.style.pointerEvents = 'auto';
            """, search_button)
            
            time.sleep(0.3)
            
            # Hacer clic con JavaScript
            self.driver.execute_script("arguments[0].click();", search_button)
            
            logger.info("✅ Búsqueda iniciada")
            
            # Espera optimizada para resultados con polling rápido
            logger.info("⏳ Esperando resultados...")
            max_wait = 8
            start_time = time.time()
            
            while time.time() - start_time < max_wait:
                has_result = self.driver.execute_script("""
                    // Verificar si hay tabla de resultados
                    var table = document.querySelector('table');
                    if (table) {
                        var rows = table.querySelectorAll('tbody tr, tr:not(:first-child)');
                        if (rows.length > 0) {
                            return true;
                        }
                    }
                    
                    // Verificar si hay mensaje de "sin resultados"
                    var bodyText = document.body.innerText;
                    if (bodyText.includes('no tiene multas') || 
                        bodyText.includes('no se encontraron')) {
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
        Extrae los datos de multas de la tabla de resultados
        
        Returns:
            bool: True si la extracción fue exitosa
        """
        try:
            logger.info("📊 Extrayendo datos de multas...")
            
            # Usar JavaScript para extraer datos de forma precisa, manejando columnas ocultas
            table_data = self.driver.execute_script("""
                var table = document.querySelector('table#misMultasDos, table');
                if (!table) return [];
                
                // Obtener SOLO las filas del tbody (excluir thead y tfoot)
                var tbody = table.querySelector('tbody');
                if (!tbody) return [];
                
                var rows = tbody.querySelectorAll('tr');
                var data = [];
                
                for (var i = 0; i < rows.length; i++) {
                    var row = rows[i];
                    // Obtener solo las celdas td que estén visibles (no ocultas)
                    var allCells = row.querySelectorAll('td');
                    var cells = [];
                    
                    // Filtrar solo celdas visibles (no tienen display: none)
                    for (var c = 0; c < allCells.length; c++) {
                        var cell = allCells[c];
                        var style = window.getComputedStyle(cell);
                        if (style.display !== 'none' && style.visibility !== 'hidden') {
                            cells.push(cell);
                        }
                    }
                    
                    // Verificar que tenga al menos las columnas principales (sin contar columnas ocultas)
                    if (cells.length >= 5) {
                        // Extraer datos de cada columna específica
                        var placa = '';
                        var infraccion = '';
                        var fecha = '';
                        var estado = '';
                        var valor = '';
                        var total = '';
                        
                        // Columna 0: Placa o documento
                        // Buscar el span con la placa (no el label-small-table)
                        if (cells[0]) {
                            var placaSpan = cells[0].querySelector('span.ng-binding:not(.label-small-table)');
                            if (placaSpan) {
                                var placaText = placaSpan.textContent || placaSpan.innerText || '';
                                placa = placaText.trim();
                                // Si la placa tiene múltiples líneas, tomar solo la primera que tenga formato válido
                                if (placa.includes('\\n')) {
                                    var lines = placa.split('\\n');
                                    for (var l = 0; l < lines.length; l++) {
                                        var line = lines[l].trim();
                                        if (/^[A-Z]{3}[0-9]{3}$/i.test(line) || /^[0-9]{7,10}$/.test(line)) {
                                            placa = line;
                                            break;
                                        }
                                    }
                                }
                            } else {
                                // Fallback: tomar todo el texto y excluir el label
                                var cellText = cells[0].textContent || cells[0].innerText || '';
                                cellText = cellText.trim();
                                var lines = cellText.split(/[\\n\\r]+/);
                                for (var l = 0; l < lines.length; l++) {
                                    var line = lines[l].trim();
                                    // Buscar formato de placa (3 letras + 3 números) o documento (solo números)
                                    if (/^[A-Z]{3}[0-9]{3}$/i.test(line) || /^[0-9]{7,10}$/.test(line)) {
                                        placa = line;
                                        break;
                                    }
                                }
                            }
                        }
                        
                        // Columna 1: Infracción (puede contener fecha)
                        if (cells[1]) {
                            // Buscar el span con la infracción que tiene el popover (el que está visible)
                            var infraccionSpans = cells[1].querySelectorAll('span.popover-dismiss.ng-binding');
                            for (var is = 0; is < infraccionSpans.length; is++) {
                                var span = infraccionSpans[is];
                                // Verificar que esté visible (no tenga ng-hide, display none, y tenga dimensiones)
                                var style = window.getComputedStyle(span);
                                var hasNgHide = span.classList.contains('ng-hide');
                                var isVisible = !hasNgHide && 
                                               style.display !== 'none' && 
                                               style.visibility !== 'hidden' &&
                                               span.offsetHeight > 0 &&
                                               span.offsetWidth > 0;
                                
                                if (isVisible) {
                                    // Usar textContent para capturar TODO el texto, incluyendo el que está en elementos hijos
                                    // textContent captura todo el texto incluso si está en múltiples líneas
                                    var textContent = span.textContent || span.innerText || '';
                                    infraccion = textContent.trim();
                                    // Normalizar espacios múltiples y saltos de línea a un solo espacio
                                    infraccion = infraccion.replace(/[\\s\\n\\r]+/g, ' ').trim();
                                    // Si tenemos contenido válido, usarlo
                                    if (infraccion && infraccion.length > 0) {
                                        break;
                                    }
                                }
                            }
                            
                            // Si no se encontró o es muy corto, buscar cualquier span.ng-binding visible
                            if (!infraccion || infraccion.trim().length <= 1) {
                                var allSpans = cells[1].querySelectorAll('span.ng-binding');
                                for (var as = 0; as < allSpans.length; as++) {
                                    var span = allSpans[as];
                                    if (span.classList.contains('label-small-table')) continue;
                                    var style = window.getComputedStyle(span);
                                    var hasNgHide = span.classList.contains('ng-hide');
                                    var isVisible = !hasNgHide && 
                                                   style.display !== 'none' && 
                                                   style.visibility !== 'hidden' &&
                                                   span.offsetHeight > 0 &&
                                                   span.offsetWidth > 0;
                                    
                                    if (isVisible) {
                                        // Usar textContent para capturar TODO el texto
                                        var text = (span.textContent || span.innerText || '').trim();
                                        // Normalizar espacios y saltos de línea
                                        text = text.replace(/[\\s\\n\\r]+/g, ' ').trim();
                                        // Verificar que no sea solo "Infracción" y tenga contenido real
                                        if (text && text.toLowerCase() !== 'infracción' && text.length > 1) {
                                            infraccion = text;
                                            break;
                                        }
                                    }
                                }
                            }
                            
                            // Si aún no tenemos infracción, intentar extraer directamente del texto de la celda
                            if (!infraccion || infraccion.trim().length <= 1) {
                                var cellText = (cells[1].textContent || cells[1].innerText || '').trim();
                                // Remover el label "Infracción" y la fecha
                                cellText = cellText.replace(/^Infracción\\s*/i, '').trim();
                                // Remover la fecha si está al final
                                cellText = cellText.replace(/\\s*(lunes|martes|miércoles|jueves|viernes|sábado|domingo).*$/i, '').trim();
                                // Normalizar espacios
                                cellText = cellText.replace(/[\\s\\n\\r]+/g, ' ').trim();
                                if (cellText && cellText.toLowerCase() !== 'infracción' && cellText.length > 1) {
                                    infraccion = cellText;
                                }
                            }
                            
                            // Buscar fecha en el small (siempre está visible)
                            var fechaSmall = cells[1].querySelector('small');
                            if (fechaSmall) {
                                fecha = fechaSmall.innerText.trim();
                            } else {
                                // Buscar fecha en el texto de infracción
                                var patronesFecha = [
                                    /(lunes|martes|miércoles|jueves|viernes|sábado|domingo)\\s+\\d+\\s+de\\s+\\w+\\s+\\d{4}/,
                                    /\\d{1,2}\\s+de\\s+\\w+\\s+\\d{4}/,
                                    /\\d{1,2}\\/\\d{1,2}\\/\\d{4}/
                                ];
                                
                                for (var k = 0; k < patronesFecha.length; k++) {
                                    var fechaMatch = infraccion.match(patronesFecha[k]);
                                    if (fechaMatch) {
                                        fecha = fechaMatch[0];
                                        break;
                                    }
                                }
                            }
                            
                            // Limpiar infracción (remover fecha pero mantener todo el texto de la infracción)
                            if (infraccion) {
                                // Normalizar espacios múltiples a uno solo
                                infraccion = infraccion.replace(/\\s+/g, ' ').trim();
                                // Remover la fecha si está al final (pero no remover el texto de la infracción)
                                infraccion = infraccion.replace(/\\s*(lunes|martes|miércoles|jueves|viernes|sábado|domingo)\\s+\\d+\\s+de\\s+\\w+\\s+\\d{4}.*$/i, '').trim();
                            }
                        }
                        
                        // Columna 2: Estado - Solo extraer el que está visible
                        if (cells[2]) {
                            // Buscar todos los spans con estado y encontrar el que está visible
                            var estadoSpans = cells[2].querySelectorAll('span.ng-binding:not(.label-small-table)');
                            var estadosVisibles = [];
                            
                            for (var es = 0; es < estadoSpans.length; es++) {
                                var span = estadoSpans[es];
                                // Verificar que esté visible (no tenga ng-hide, display none, y tenga offsetHeight)
                                var style = window.getComputedStyle(span);
                                var hasNgHide = span.classList.contains('ng-hide');
                                var isVisible = !hasNgHide && 
                                               style.display !== 'none' && 
                                               style.visibility !== 'hidden' &&
                                               span.offsetHeight > 0 &&
                                               span.offsetWidth > 0;
                                
                                if (isVisible) {
                                    var estadoText = span.textContent.trim() || span.innerText.trim();
                                    // Excluir textos de botones, elementos adicionales y estados ocultos
                                    if (estadoText && 
                                        !estadoText.includes('Agendar') && 
                                        !estadoText.includes('Descargar') &&
                                        !estadoText.includes('Acceder') &&
                                        !estadoText.includes('Pendiente de confirmación') &&
                                        !estadoText.includes('Pendiente de pago') && // Excluir este también
                                        !estadoText.includes('Pendiente de notificación') &&
                                        estadoText.length < 50 &&
                                        estadoText.length > 0) {
                                        estadosVisibles.push(estadoText.split('\\n')[0].trim());
                                    }
                                }
                            }
                            
                            // Tomar el primer estado visible encontrado
                            if (estadosVisibles.length > 0) {
                                estado = estadosVisibles[0];
                            } else {
                                // Si no se encontró, intentar extraer del texto de la celda
                                var cellText = cells[2].innerText.trim();
                                // Remover el label "Estado"
                                cellText = cellText.replace(/^Estado\\s*/i, '').trim();
                                // Tomar la primera línea que no sea un botón o texto oculto
                                var lines = cellText.split('\\n');
                                for (var l = 0; l < lines.length; l++) {
                                    var line = lines[l].trim();
                                    if (line && 
                                        !line.includes('Agendar') && 
                                        !line.includes('Descargar') &&
                                        !line.includes('Acceder') &&
                                        !line.includes('Pendiente de confirmación') &&
                                        line.length < 50 &&
                                        line.length > 0) {
                                        estado = line;
                                        break;
                                    }
                                }
                            }
                        }
                        
                        // Columna 3: Valor multa (puede ser la 4ta si hay columna oculta)
                        var valorCellIndex = 3;
                        // Verificar si la columna 3 tiene "Valor multa" como label
                        if (cells.length > 4 && cells[3] && cells[3].innerText.includes('Valor multa')) {
                            valorCellIndex = 3;
                        }
                        
                        if (cells[valorCellIndex]) {
                            // Buscar el span con el valor (no el label-small-table)
                            var valorSpan = cells[valorCellIndex].querySelector('span.ng-binding:not(.label-small-table)');
                            if (valorSpan) {
                                valor = valorSpan.innerText.trim();
                            } else {
                                valor = cells[valorCellIndex].innerText.trim();
                                // Remover el label si está presente
                                valor = valor.replace(/^Valor multa\\s*/i, '').trim();
                            }
                        }
                        
                        // Columna 4 o 5: Total a pagar (depende de si hay columna oculta)
                        var totalCellIndex = cells.length - 2; // Penúltima columna (antes de "Seleccionar")
                        if (cells[totalCellIndex]) {
                            // Buscar el div o span con el total
                            var totalDiv = cells[totalCellIndex].querySelector('div.ng-binding, span.ng-binding:not(.label-small-table)');
                            if (totalDiv) {
                                total = totalDiv.innerText.trim();
                            } else {
                                total = cells[totalCellIndex].innerText.trim();
                                // Remover el label si está presente
                                total = total.replace(/^Total a pagar\\s*/i, '').trim();
                            }
                            
                            // Si el total está vacío o es "Valor multa", usar el valor de la multa
                            if (!total || total === 'Valor multa' || total === 'Descuento amnistía' || total === 'No aplica') {
                                if (valor && valor !== 'No aplica') {
                                    total = valor; // Usar el valor de la multa como total
                                } else {
                                    total = 'No aplica';
                                }
                            }
                        }
                        
                        // Solo agregar si tenemos datos válidos (placa debe ser formato válido)
                        // Validar que la placa tenga formato válido y no sea un header
                        var placaValida = placa && 
                                         placa.trim().length > 0 &&
                                         placa.toLowerCase() !== 'placa' && 
                                         placa.toLowerCase() !== 'documento' &&
                                         placa.toLowerCase() !== 'placa o documento' &&
                                         (placa.match(/^[A-Z]{3}[0-9]{3}$/i) || placa.match(/^[0-9]{7,10}$/));
                        
                        // Validar que la infracción tenga contenido (mínimo 1 carácter, no solo espacios)
                        var infraccionValida = infraccion && infraccion.trim().length > 0;
                        
                        // Si tenemos placa válida, agregar el registro (aunque la infracción pueda estar vacía)
                        if (placaValida) {
                            data.push({
                                fila: data.length + 1,
                                placa: placa.trim(),
                                infraccion: infraccionValida ? infraccion.trim() : '',
                                fecha: fecha ? fecha.trim() : '',
                                estado: estado ? estado.trim() : '',
                                valor: valor ? valor.trim() : '',
                                total: total ? total.trim() : ''
                            });
                        }
                    }
                }
                
                return data;
            """)
            
            self.multas_data = table_data
            
            # Si no se encontraron datos, verificar mensajes
            if len(self.multas_data) == 0:
                try:
                    mensajes = self.driver.find_elements(By.XPATH, 
                        "//*[contains(text(), 'no tiene multas') or " +
                        "contains(text(), 'no se encontraron') or " +
                        "contains(text(), 'sin resultados')]")
                    
                    if mensajes:
                        logger.info("ℹ️ Sin multas detectado")
                        # Dejar el array vacío (consistente con otros scrapers)
                        self.multas_data = []
                except:
                    pass
            
            if len(self.multas_data) == 0:
                logger.info("ℹ️ No se encontraron multas")
            else:
                logger.info(f"✅ Extracción completada: {len(self.multas_data)} multas encontradas")
                
                # Mostrar resumen de datos extraídos
                for i, multa in enumerate(self.multas_data, 1):
                    logger.info(f"✅ Multa {i}: {multa['placa']} - {multa['infraccion'][:30]}... - {multa['valor']}")
            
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
            
            # Guardar como JSON
            json_filename = f"multas_medellin_{identification_number}_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'fecha_extraccion': datetime.now().isoformat(),
                    'portal': 'Medellín - Portal de Movilidad',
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
            print(f"📊 RESUMEN DE MULTAS - PLACA: {identification_number}")
            print("="*80)
            print(f"📅 Fecha de extracción: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"🔢 Total de multas encontradas: {len(self.multas_data)}")
            
            # Si no hay registros, mostrar mensaje
            if len(self.multas_data) == 0:
                print(f"\nℹ️ RESULTADO DE LA CONSULTA:")
                print(f"   No se encontraron multas")
                print("\n" + "="*80)
                return
            
            if self.multas_data:
                total_pagar = 0
                multas_pendientes = 0
                
                for multa in self.multas_data:
                    # Extraer números del total a pagar
                    import re
                    if multa['total'] and multa['total'] != 'No aplica':
                        valor_texto = multa['total'].replace('COP', '').replace('.', '').replace(',', '').strip()
                        try:
                            valor_numero = int(re.findall(r'\d+', valor_texto)[0]) if re.findall(r'\d+', valor_texto) else 0
                            total_pagar += valor_numero
                        except:
                            pass
                    
                    if 'Pendiente' in multa['estado']:
                        multas_pendientes += 1
                
                print(f"💰 Total a pagar: COP {total_pagar:,}")
                print(f"📋 Multas pendientes: {multas_pendientes}")
                print("\n📋 DETALLE DE MULTAS:")
                print("-" * 80)
                
                for i, multa in enumerate(self.multas_data, 1):
                    print(f"\n🚗 MULTA #{i}:")
                    print(f"   Placa: {multa['placa']}")
                    print(f"   Infracción: {multa['infraccion'][:50]}...")
                    print(f"   Fecha: {multa['fecha']}")
                    print(f"   Estado: {multa['estado']}")
                    print(f"   Valor: {multa['valor']}")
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
            
            # Navegar a la página
            self.driver.get(self.url)
            logger.info(f"🌐 Navegando a: {self.url}")
            
            # Esperar a que la página esté lista
            self.wait_for_page_ready(timeout=5)
            
            # Esperar AngularJS (optimizado)
            self.wait_for_angular_to_load(timeout=8)
            
            # Cerrar modal y overlays
            self.close_modal_and_remove_overlays()
            
            # Realizar búsqueda
            if not self.perform_search(identification_number):
                logger.error("❌ Error en la búsqueda")
                return False
            
            # Extraer datos de multas
            if not self.extract_multas_data():
                logger.warning("⚠️ No se encontraron datos o error extrayendo")
                # Continuar de todas formas para guardar lo que haya
            
            # Guardar datos en JSON
            json_file = self.save_data_to_json(identification_number)
            
            # Imprimir resumen
            self.print_summary(identification_number)
            
            # Capturar screenshot final (opcional)
            try:
                screenshot_path = f"resultado_medellin_{identification_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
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
        # Fallback a valores por defecto si no existe el archivo de configuración
        logger.warning("⚠️ No se encontró settings.py, usando valores por defecto")
        IDENTIFICATION_NUMBER = "NFQ469"
        HEADLESS_MODE = False
    
    scraper = None
    
    try:
        logger.info("🚀 Iniciando Portal de Movilidad Scraper...")
        
        scraper = PortalMovilidadScraper(headless=HEADLESS_MODE)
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
