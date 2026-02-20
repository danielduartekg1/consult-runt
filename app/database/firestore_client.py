#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Cliente de Firestore - Singleton pattern
"""

import os
import firebase_admin
from firebase_admin import credentials, firestore
import logging
from app.config.firebase_config import get_firebase_credentials_path

logger = logging.getLogger(__name__)

# Variable global para almacenar la instancia del cliente
_db = None


def get_firestore_client():
    """
    Obtiene o crea la instancia del cliente de Firestore (singleton).
    
    Returns:
        firestore.Client: Cliente de Firestore
    """
    global _db
    
    if _db is not None:
        return _db
    
    try:
        # Verificar si Firebase Admin ya está inicializado
        try:
            _db = firestore.client()
            logger.info("✅ Cliente Firestore obtenido (ya inicializado)")
            return _db
        except ValueError:
            # Firebase Admin no está inicializado, inicializarlo
            pass
        
        # Obtener ruta de credenciales
        cred_path = get_firebase_credentials_path()
        
        if cred_path and os.path.exists(cred_path):
            # Verificar el tipo de credenciales
            import json
            try:
                with open(cred_path, 'r') as f:
                    cred_data = json.load(f)
                
                # Si es Service Account (type: "service_account")
                if cred_data.get('type') == 'service_account':
                    cred = credentials.Certificate(cred_path)
                    firebase_admin.initialize_app(cred)
                    logger.info(f"✅ Firebase Admin inicializado con Service Account: {cred_path}")
                # Si es Authorized User (type: "authorized_user" - de gcloud)
                # ⚠️ ADVERTENCIA: Las credenciales de usuario final pueden no tener los scopes necesarios para Firestore
                elif cred_data.get('type') == 'authorized_user':
                    logger.warning("⚠️ Detectadas credenciales de tipo 'authorized_user' (gcloud)")
                    logger.warning("   Estas credenciales pueden no tener los scopes necesarios para Firestore.")
                    logger.warning("   Si encuentras errores de 'invalid_scope', usa Service Account JSON en su lugar.")
                    logger.warning("   Ver: FIREBASE_SETUP.md para obtener credenciales de Service Account")
                    
                    cred = credentials.RefreshToken(cred_path)
                    # Obtener project_id del archivo o de variable de entorno
                    project_id = (
                        cred_data.get('quota_project_id') or
                        os.getenv('GOOGLE_CLOUD_PROJECT') or
                        os.getenv('GCLOUD_PROJECT') or
                        'go2cloud-rentandes'  # Fallback al proyecto conocido
                    )
                    firebase_admin.initialize_app(cred, options={'projectId': project_id})
                    logger.info(f"✅ Firebase Admin inicializado con RefreshToken (gcloud): {cred_path}")
                    logger.info(f"   Project ID: {project_id}")
                else:
                    # Intentar como Service Account por defecto
                    cred = credentials.Certificate(cred_path)
                    firebase_admin.initialize_app(cred)
                    logger.info(f"✅ Firebase Admin inicializado con credenciales: {cred_path}")
            except json.JSONDecodeError:
                # Si no es JSON válido, intentar como Service Account
                cred = credentials.Certificate(cred_path)
                firebase_admin.initialize_app(cred)
                logger.info(f"✅ Firebase Admin inicializado con credenciales: {cred_path}")
        else:
            # Intentar inicializar con Application Default Credentials (ADC)
            # Esto funciona con:
            # - gcloud auth application-default login (desarrollo local)
            # - Cloud Run, App Engine, Cloud Functions (producción)
            # - GOOGLE_APPLICATION_CREDENTIALS apuntando a un archivo
            try:
                # Si GOOGLE_APPLICATION_CREDENTIALS está configurado, Firebase lo usará automáticamente
                # Si no, intentará usar las credenciales de gcloud auth application-default login
                firebase_admin.initialize_app()
                
                # Detectar el tipo de credenciales usadas
                if os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
                    logger.info("✅ Firebase Admin inicializado con Application Default Credentials (archivo)")
                else:
                    logger.info("✅ Firebase Admin inicializado con Application Default Credentials (gcloud)")
                    logger.info("   Usando: gcloud auth application-default login")
                    
            except Exception as e:
                logger.error(f"❌ No se encontraron credenciales de Firebase")
                logger.error(f"   Buscado en:")
                logger.error(f"   - GOOGLE_APPLICATION_CREDENTIALS: {os.getenv('GOOGLE_APPLICATION_CREDENTIALS', 'No configurado')}")
                logger.error(f"   - FIREBASE_CREDENTIALS_PATH: {os.getenv('FIREBASE_CREDENTIALS_PATH', 'No configurado')}")
                logger.error(f"   - credentials/firebase-service-account.json: No encontrado")
                logger.error(f"   - Application Default Credentials (gcloud): No disponibles")
                raise ValueError(
                    "No se encontraron credenciales de Firebase.\n\n"
                    "Opciones para configurar:\n"
                    "1. Service Account JSON (recomendado para producción):\n"
                    "   export GOOGLE_APPLICATION_CREDENTIALS=\"/ruta/al/archivo.json\"\n"
                    "   o colocar en: credentials/firebase-service-account.json\n\n"
                    "2. Application Default Credentials (desarrollo local):\n"
                    "   gcloud auth application-default login\n\n"
                    "3. Variable de entorno custom:\n"
                    "   export FIREBASE_CREDENTIALS_PATH=\"/ruta/al/archivo.json\"\n\n"
                    "Ver: FIREBASE_SETUP_STEPS.md para más información"
                ) from e
        
        _db = firestore.client()
        logger.info("✅ Cliente Firestore creado exitosamente")
        return _db
        
    except Exception as e:
        logger.error(f"❌ Error inicializando Firestore: {e}")
        raise
