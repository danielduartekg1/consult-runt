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

# Configuración de Firebase/Firestore
# Ruta al archivo de credenciales (relativa desde la raíz del proyecto)
# 
# El sistema buscará las credenciales en este orden de prioridad:
# 1. Variable de entorno GOOGLE_APPLICATION_CREDENTIALS (estándar de Google Cloud)
# 2. Variable de entorno FIREBASE_CREDENTIALS_PATH (custom)
# 3. Esta configuración (FIREBASE_CREDENTIALS_PATH) - se resuelve desde la raíz del proyecto
# 4. Archivo por defecto: credentials/firebase-service-account.json
#
# Recomendación: Dejar el archivo en credentials/firebase-service-account.json (ubicación por defecto)
# No es necesario configurar nada adicional si el archivo está en esa ubicación.
FIREBASE_CREDENTIALS_PATH = "credentials/firebase-service-account.json"