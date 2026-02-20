#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tareas de arranque de la API (ejecutadas al iniciar la aplicación).
"""

import logging
from app.services.user_service import UserService
from app.models.user_models import UserCreate, UserRole

logger = logging.getLogger(__name__)


def ensure_default_admin_if_no_users() -> None:
    """
    Si no existe ningún usuario en la base de datos, crea el usuario
    administrador por defecto (admin / admin123).
    """
    try:
        user_service = UserService()
        users = user_service.list_users()
        if users:
            logger.info("Usuarios existentes detectados; no se crea usuario admin por defecto.")
            return

        admin_data = UserCreate(
            username="admin.rentandes",
            email="admin@rentandes.com",
            fullName="Administrador Principal",
            password="18hRzCPK$p@K",
            role=UserRole.ADMIN,
            active=True
        )

        admin_user = user_service.create_user(admin_data)
        logger.info(
            "Usuario administrador por defecto creado (admin.rentandes). "
        )
        logger.info("   Username: %s | Email: %s", admin_user["username"], admin_user["email"])
    except Exception as e:
        logger.exception("Error creando usuario administrador por defecto: %s", e)
        # No re-lanzar: permitir que la API arranque aunque falle Firestore/credenciales
        # (el health check y los endpoints mostrarán el error)
