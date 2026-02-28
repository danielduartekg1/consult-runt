#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio para ejecutar scrapers
"""

from datetime import datetime
import logging
import traceback

from app.scrapers import (
    PortalMovilidadScraper,
    PortalBarranquillaScraper,
    PortalItaguiScraper,
    PortalEnvigadoScraper,
    PortalSimitScraper,
    PortalRuntScraper,
    CaptchaError,
    NitPlacaMismatchError
)

logger = logging.getLogger(__name__)


class ScraperService:
    """Servicio para ejecutar scrapers y obtener datos"""
    
    @staticmethod
    def ejecutar_medellin(placa: str) -> dict:
        """
        Ejecuta el scraper de Medellín y devuelve los datos
        
        Args:
            placa: Placa del vehículo a consultar
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper Medellín - Placa: {placa}")
            scraper = PortalMovilidadScraper(headless=True)
            scraper.setup_driver()
            
            # Ejecutar scraping sin guardar archivos
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            scraper.wait_for_angular_to_load(timeout=8)
            scraper.close_modal_and_remove_overlays()
            
            if not scraper.perform_search(placa):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_multas_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'Medellín - Portal de Movilidad',
                'identificacion_consultada': placa,
                'total_registros': len(scraper.multas_data),
                'registros': scraper.multas_data,
                'exito': True
            }
        except Exception as e:
            logger.error(f"❌ Error en scraper Medellín: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()
    
    @staticmethod
    def ejecutar_barranquilla(placa: str) -> dict:
        """
        Ejecuta el scraper de Barranquilla y devuelve los datos
        
        Args:
            placa: Placa del vehículo a consultar
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper Barranquilla - Placa: {placa}")
            scraper = PortalBarranquillaScraper(headless=True)
            scraper.setup_driver()
            
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            # Barranquilla no tiene wait_for_angular_to_load, solo wait_for_page_ready
            
            if not scraper.perform_search(placa, "placa"):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_infracciones_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'Barranquilla - Portal de Movilidad',
                'identificacion_consultada': placa,
                'total_registros': len(scraper.infracciones_data),
                'registros': scraper.infracciones_data,
                'exito': True
            }
        except Exception as e:
            logger.error(f"❌ Error en scraper Barranquilla: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()
    
    @staticmethod
    def ejecutar_itagui(placa: str) -> dict:
        """
        Ejecuta el scraper de Itagüí y devuelve los datos
        
        Args:
            placa: Placa del vehículo a consultar
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper Itagüí - Placa: {placa}")
            scraper = PortalItaguiScraper(headless=True, tipo_consulta="estado_vehiculo")
            scraper.setup_driver()
            
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            
            if not scraper.navigate_to_consulta(scraper.tipo_consulta):
                raise Exception("Error navegando a la opción de consulta")
            
            if not scraper.perform_search(placa, "placa"):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_multas_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'Itagüí - Portal de Tránsito',
                'identificacion_consultada': placa,
                'total_registros': len(scraper.multas_data),
                'registros': scraper.multas_data,
                'exito': True
            }
        except Exception as e:
            logger.error(f"❌ Error en scraper Itagüí: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()
    
    @staticmethod
    def ejecutar_envigado(placa: str) -> dict:
        """
        Ejecuta el scraper de Envigado y devuelve los datos
        
        Args:
            placa: Placa del vehículo a consultar
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper Envigado - Placa: {placa}")
            scraper = PortalEnvigadoScraper(headless=True)
            scraper.setup_driver()
            
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            scraper.wait_for_angular_to_load(timeout=8)
            
            # Envigado perform_search solo acepta 1 argumento (placa)
            if not scraper.perform_search(placa):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_multas_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'Envigado - Portal de Movilidad',
                'identificacion_consultada': placa,
                'total_registros': len(scraper.multas_data),
                'registros': scraper.multas_data,
                'exito': True
            }
        except Exception as e:
            logger.error(f"❌ Error en scraper Envigado: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()
    
    @staticmethod
    def ejecutar_simit(placa: str) -> dict:
        """
        Ejecuta el scraper de SIMIT y devuelve los datos
        
        Args:
            placa: Placa del vehículo a consultar
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper SIMIT - Placa: {placa}")
            scraper = PortalSimitScraper(headless=True)
            scraper.setup_driver()
            
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            scraper.wait_for_angular_to_load(timeout=8)
            
            if not scraper.perform_search(placa):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_multas_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'SIMIT - Federación Colombiana de Municipios',
                'identificacion_consultada': placa,
                'total_registros': len(scraper.multas_data),
                'registros': scraper.multas_data,
                'exito': True
            }
        except Exception as e:
            logger.error(f"❌ Error en scraper SIMIT: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()
    
    @staticmethod
    def ejecutar_runt(placa: str, nit: str) -> dict:
        """
        Ejecuta el scraper de RUNT y devuelve los datos del vehículo
        
        Args:
            placa: Placa del vehículo a consultar
            nit: NIT del propietario
            
        Returns:
            dict: Datos extraídos en formato JSON
            
        Raises:
            Exception: Si hay error al ejecutar el scraper
        """
        scraper = None
        try:
            logger.info(f"🔍 Ejecutando scraper RUNT - Placa: {placa}, NIT: {nit}")
            # Ejecutar sin headless para poder ver el navegador
            scraper = PortalRuntScraper(headless=True)
            scraper.setup_driver()
            
            scraper.driver.get(scraper.url)
            scraper.wait_for_page_ready(timeout=5)
            scraper.wait_for_angular_to_load(timeout=8)
            
            if not scraper.perform_search(placa, nit):
                raise Exception("Error en la búsqueda")
            
            scraper.extract_vehiculo_data()
            
            return {
                'fecha_extraccion': datetime.now().isoformat(),
                'portal': 'RUNT - Portal Público',
                'placa_consultada': placa,
                'nit_consultado': nit,
                'datos_vehiculo': scraper.vehiculo_data,
                'exito': True
            }
        except CaptchaError as e:
            logger.error(f"❌ Error de captcha en scraper RUNT: {e}")
            # Re-lanzar la excepción para que el controlador la maneje
            raise
        except NitPlacaMismatchError as e:
            logger.error(f"❌ Error de NIT/placa no coincidente en scraper RUNT: {e}")
            # Re-lanzar la excepción para que el controlador la maneje
            raise
        except Exception as e:
            logger.error(f"❌ Error en scraper RUNT: {e}")
            logger.error(traceback.format_exc())
            raise
        finally:
            if scraper:
                scraper.close()

    @staticmethod
    def ejecutar_runt_con_scraper(scraper, placa: str, nit: str) -> dict:
        """
        Una búsqueda RUNT usando un scraper ya creado y con driver listo.
        Para procesamiento por lotes: crear un scraper, setup_driver una vez, llamar N veces, luego close.
        """
        scraper.driver.get(scraper.url)
        scraper.wait_for_page_ready(timeout=5)
        scraper.wait_for_angular_to_load(timeout=8)
        if not scraper.perform_search(placa, nit):
            raise Exception("Error en la búsqueda")
        scraper.extract_vehiculo_data()
        return {
            'fecha_extraccion': datetime.now().isoformat(),
            'portal': 'RUNT - Portal Público',
            'placa_consultada': placa,
            'nit_consultado': nit,
            'datos_vehiculo': scraper.vehiculo_data,
            'exito': True
        }

    @staticmethod
    def ejecutar_simit_con_scraper(scraper, placa: str) -> dict:
        """
        Una búsqueda SIMIT usando un scraper ya creado y con driver listo.
        Para procesamiento por lotes (comparendos).
        """
        scraper.driver.get(scraper.url)
        scraper.wait_for_page_ready(timeout=5)
        scraper.wait_for_angular_to_load(timeout=8)
        if not scraper.perform_search(placa):
            raise Exception("Error en la búsqueda")
        scraper.extract_multas_data()
        return {
            'fecha_extraccion': datetime.now().isoformat(),
            'portal': 'SIMIT - Federación Colombiana de Municipios',
            'identificacion_consultada': placa,
            'total_registros': len(scraper.multas_data),
            'registros': scraper.multas_data,
            'exito': True
        }

