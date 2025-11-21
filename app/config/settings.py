#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configuración general de la API
"""

# Configuración de Scrapers
SCRAPER_HEADLESS = True  # Siempre en modo headless para la API
SCRAPER_TIMEOUT_PAGINA = 5  # Tiempo de espera para carga de página (segundos)
SCRAPER_TIMEOUT_ANGULAR = 8  # Tiempo de espera para Angular (segundos)
SCRAPER_TIMEOUT_ELEMENTOS = 10  # Tiempo de espera para elementos (segundos)
SCRAPER_TIMEOUT_BUSQUEDA = 8  # Tiempo máximo de espera para resultados (segundos)

# URLs de los portales
URL_MEDELLIN = "https://www.medellin.gov.co/portal-movilidad/#/public"
URL_BARRANQUILLA = "https://portal.barranquilla.gov.co:8181/ConsultaEstadoCuenta/#/"
URL_ITAGUI = "https://comp.transitoitagui.gov.co/portal/qits/menuPrincipalPortal?execution=e2s1"
URL_ENVIGADO = "https://movilidad.envigado.gov.co/portal-servicios/#/public"
URL_SIMIT = "https://www.fcm.org.co/simit/#/home-public"

# Configuración de logging
LOG_LEVEL = "INFO"  # DEBUG, INFO, WARNING, ERROR
LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"

# Configuración de la API
API_TITLE = "API de Consulta de Multas y Comparendos"
API_DESCRIPTION = "API para consultar multas y comparendos en diferentes portales de movilidad"
API_VERSION = "1.0.0"

