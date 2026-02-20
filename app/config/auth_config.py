#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Configuración de autenticación JWT
"""

import os
from datetime import timedelta

# Secret key para JWT (en producción debe ser una variable de entorno segura)
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production-rentandes-2025")

# Algoritmo de encriptación
ALGORITHM = "HS256"

# Tiempo de expiración del token
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24  # 24 horas

# Configuración de seguridad de contraseñas
PASSWORD_MIN_LENGTH = 6
PASSWORD_HASH_ALGORITHM = "bcrypt"

# Google OAuth (Client ID del proyecto en Google Cloud Console)
# Necesario para verificar el id_token en el backend
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")

# Restricción de login con Google (opcional).
# Si está vacío, se permite cualquier correo. Si se define, solo se aceptan los que cumplan.
# Dominios permitidos (separados por coma, sin @): ej. miempresa.com,gmail.com
ALLOWED_GOOGLE_DOMAINS = os.getenv("ALLOWED_GOOGLE_DOMAINS", "").strip()
# Correos permitidos (separados por coma): ej. admin@miempresa.com,user@otro.com
ALLOWED_GOOGLE_EMAILS = os.getenv("ALLOWED_GOOGLE_EMAILS", "").strip()
