#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para inicializar el usuario administrador por defecto
"""

import sys
import os
from datetime import datetime

# Agregar el directorio raíz al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.user_service import UserService
from app.models.user_models import UserCreate, UserRole
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_admin_user():
    """Crea el usuario administrador por defecto si no existe"""
    try:
        user_service = UserService()
        
        # Verificar si ya existe el usuario admin
        existing_admin = user_service.get_user_by_username("admin")
        
        if existing_admin:
            logger.info("✅ El usuario administrador ya existe")
            return
        
        # Crear usuario administrador
        admin_data = UserCreate(
            username="admin",
            email="admin@rentandes.com",
            fullName="Administrador Principal",
            password="admin123",
            role=UserRole.ADMIN,
            active=True
        )
        
        admin_user = user_service.create_user(admin_data)
        
        logger.info(f"✅ Usuario administrador creado exitosamente:")
        logger.info(f"   Username: {admin_user['username']}")
        logger.info(f"   Email: {admin_user['email']}")
        logger.info(f"   Password: admin123 (cambiar después del primer login)")
        
    except Exception as e:
        logger.error(f"❌ Error creando usuario administrador: {e}")
        raise


if __name__ == "__main__":
    init_admin_user()
