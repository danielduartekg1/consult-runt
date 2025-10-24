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
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import TimeoutException, NoSuchElementException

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
            
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            self.wait = WebDriverWait(self.driver, 30)
            
            logger.info("✅ Driver configurado correctamente")
            
        except Exception as e:
            logger.error(f"❌ Error configurando driver: {e}")
            raise
    
    def wait_for_angular_to_load(self):
        """Espera a que AngularJS cargue completamente"""
        try:
            logger.info("⏳ Esperando a que AngularJS cargue...")
            
            self.wait.until(lambda driver: driver.execute_script("""
                return typeof angular !== 'undefined' && 
                       angular.element(document).injector() !== undefined &&
                       angular.element(document).injector().get('$http').pendingRequests.length === 0;
            """))
            
            logger.info("✅ AngularJS cargado completamente")
            time.sleep(3)
            
            try:
                main_view = self.driver.find_element(By.ID, "mainView")
                if main_view.get_attribute("innerHTML").strip():
                    logger.info("✅ Contenido dinámico cargado")
                    return True
                else:
                    logger.warning("⚠️ Contenido aún vacío")
                    return False
            except NoSuchElementException:
                logger.warning("⚠️ Elemento mainView no encontrado")
                return False
                
        except TimeoutException:
            logger.warning("⚠️ Timeout esperando AngularJS")
            return False
        except Exception as e:
            logger.error(f"❌ Error esperando AngularJS: {e}")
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
                        time.sleep(2)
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
            time.sleep(2)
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
            """, search_input)
            
            time.sleep(1)
            
            # Escribir valor con JavaScript
            self.driver.execute_script("""
                var element = arguments[0];
                var value = arguments[1];
                element.value = value;
                element.dispatchEvent(new Event('input', { bubbles: true }));
                element.dispatchEvent(new Event('change', { bubbles: true }));
            """, search_input, identification_number)
            
            logger.info(f"✅ Valor ingresado: {identification_number}")
            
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
            
            time.sleep(1)
            
            # Hacer clic con JavaScript
            self.driver.execute_script("arguments[0].click();", search_button)
            
            logger.info("✅ Búsqueda iniciada")
            
            # Esperar a que carguen los resultados
            time.sleep(5)
            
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
                var table = document.querySelector('table');
                if (!table) return [];
                
                // Obtener todas las filas de datos (excluyendo header)
                var rows = table.querySelectorAll('tbody tr, tr:not(:first-child)');
                var data = [];
                
                for (var i = 0; i < rows.length; i++) {
                    var row = rows[i];
                    var cells = row.querySelectorAll('td');
                    
                    // Verificar que tenga al menos las columnas principales
                    if (cells.length >= 5) {
                        // Extraer datos de cada columna específica
                        var placa = '';
                        var infraccion = '';
                        var fecha = '';
                        var estado = '';
                        var valor = '';
                        var total = '';
                        
                        // Columna 0: Placa o documento
                        if (cells[0]) {
                            placa = cells[0].innerText.trim().split('\\n')[0];
                        }
                        
                        // Columna 1: Infracción (puede contener fecha)
                        if (cells[1]) {
                            infraccion = cells[1].innerText.trim();
                            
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
                            
                            // Limpiar infracción (remover fecha y saltos de línea)
                            infraccion = infraccion.replace(/\\n.*$/, '').trim();
                        }
                        
                        // Columna 2: Estado
                        if (cells[2]) {
                            estado = cells[2].innerText.trim().split('\\n')[0];
                        }
                        
                        // Columna 3: Valor multa
                        if (cells[3]) {
                            valor = cells[3].innerText.trim().split('\\n')[0];
                        }
                        
                        // Columna 4: Total a pagar
                        if (cells[4]) {
                            total = cells[4].innerText.trim().split('\\n')[0];
                            
                            // Si el total está vacío o es "Valor multa", usar el valor de la multa
                            if (!total || total === 'Valor multa' || total === 'Descuento amnistía') {
                                total = valor; // Usar el valor de la multa como total
                            }
                        }
                        
                        // Solo agregar si tenemos datos válidos
                        if (placa && infraccion) {
                            data.push({
                                fila: i + 1,
                                placa: placa,
                                infraccion: infraccion,
                                fecha: fecha,
                                estado: estado,
                                valor: valor,
                                total: total
                            });
                        }
                    }
                }
                
                return data;
            """)
            
            self.multas_data = table_data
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
            json_filename = f"multas_{identification_number}_{timestamp}.json"
            with open(json_filename, 'w', encoding='utf-8') as f:
                json.dump({
                    'fecha_extraccion': datetime.now().isoformat(),
                    'placa_consultada': identification_number,
                    'total_multas': len(self.multas_data),
                    'multas': self.multas_data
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
            
            # Esperar AngularJS
            self.wait_for_angular_to_load()
            
            # Cerrar modal y overlays
            self.close_modal_and_remove_overlays()
            
            # Realizar búsqueda
            if not self.perform_search(identification_number):
                logger.error("❌ Error en la búsqueda")
                return False
            
            # Extraer datos de multas
            if not self.extract_multas_data():
                logger.error("❌ Error extrayendo datos")
                return False
            
            # Guardar datos en JSON
            json_file = self.save_data_to_json(identification_number)
            
            # Imprimir resumen
            self.print_summary(identification_number)
            
            # Capturar screenshot final
            screenshot_path = f"resultado_multas_{identification_number}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
            self.driver.save_screenshot(screenshot_path)
            logger.info(f"📸 Screenshot guardado: {screenshot_path}")
            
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
    # Configuración
    IDENTIFICATION_NUMBER = "NFQ469"  # Cambiar por la placa que desees consultar
    HEADLESS_MODE = False  # Cambiar a True para ejecutar sin interfaz gráfica
    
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
            scraper.close()

if __name__ == "__main__":
    main()
