#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configuración de Firebase/Firestore
"""

import os
from pathlib import Path

# Intentar importar desde settings, si no existe usar None
try:
    from app.config.settings import FIREBASE_CREDENTIALS_PATH
except ImportError:
    FIREBASE_CREDENTIALS_PATH = None

# Ruta al archivo de credenciales
def get_firebase_credentials_path():
    """
    Obtiene la ruta al archivo de credenciales de Firebase.
    
    Busca en este orden:
    1. Variable de entorno GOOGLE_APPLICATION_CREDENTIALS (estándar de Google Cloud)
    2. Variable de entorno FIREBASE_CREDENTIALS_PATH (custom)
    3. Configuración en settings.py
    4. Archivo por defecto en credentials/firebase-service-account.json
    
    Returns:
        str: Ruta al archivo de credenciales o None si no se encuentra
    """
    # 1. Variable de entorno estándar de Google Cloud (recomendado)
    google_app_creds = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if google_app_creds and os.path.exists(google_app_creds):
        return google_app_creds
    
    # 2. Variable de entorno custom
    env_path = os.getenv("FIREBASE_CREDENTIALS_PATH")
    if env_path and os.path.exists(env_path):
        return env_path
    
    # 3. Configuración en settings.py (si existe)
    if FIREBASE_CREDENTIALS_PATH:
        # Resolver ruta relativa desde el directorio del proyecto
        project_root = Path(__file__).parent.parent.parent
        settings_path = project_root / FIREBASE_CREDENTIALS_PATH
        if settings_path.exists():
            return str(settings_path)
        # Si es ruta absoluta, verificar directamente
        if os.path.exists(FIREBASE_CREDENTIALS_PATH):
            return FIREBASE_CREDENTIALS_PATH
    
    # 4. Archivo por defecto en credentials/ (raíz del proyecto)
    project_root = Path(__file__).parent.parent.parent
    default_path = project_root / "credentials" / "firebase-service-account.json"
    if default_path.exists():
        return str(default_path)
    
    # 5. Archivo en app/credentials/ (alternativa)
    app_credentials_path = project_root / "app" / "credentials" / "firebase-service-account.json"
    if app_credentials_path.exists():
        return str(app_credentials_path)
    
    return None

# Configuración de Firestore
FIRESTORE_COLLECTION_PROCESSES = "processes"
FIRESTORE_SUBCOLLECTION_RECORDS = "records"
FIRESTORE_SUBCOLLECTION_ERRORS = "errors"
