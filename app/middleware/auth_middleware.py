#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Middleware y dependencias para autenticación
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, List
import logging

from app.services.auth_service import AuthService
from app.models.user_models import UserRole

logger = logging.getLogger(__name__)

# Esquema de seguridad HTTP Bearer
security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    """
    Dependencia para obtener el usuario actual desde el token JWT.
    
    Args:
        credentials: Credenciales HTTP Bearer
        
    Returns:
        Dict con los datos del usuario
        
    Raises:
        HTTPException: Si el token es inválido o el usuario no existe
    """
    auth_service = AuthService()
    
    token = credentials.credentials
    user = auth_service.get_current_user_from_token(token)
    
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return user


def get_current_active_user(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """
    Dependencia para obtener el usuario actual activo.
    
    Args:
        current_user: Usuario actual obtenido del token
        
    Returns:
        Dict con los datos del usuario activo
        
    Raises:
        HTTPException: Si el usuario no está activo
    """
    if not current_user.get('active', False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuario inactivo"
        )
    
    return current_user


def require_role(allowed_roles: List[UserRole]):
    """
    Factory para crear dependencias que requieren roles específicos.
    
    Args:
        allowed_roles: Lista de roles permitidos
        
    Returns:
        Función de dependencia
    """
    def role_checker(current_user: dict = Depends(get_current_active_user)) -> dict:
        user_role = current_user.get('role')
        
        if user_role not in [role.value for role in allowed_roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Se requiere uno de los siguientes roles: {[r.value for r in allowed_roles]}"
            )
        
        return current_user
    
    return role_checker


# Dependencias predefinidas para roles comunes
require_admin = require_role([UserRole.ADMIN])
require_admin_or_user = require_role([UserRole.ADMIN, UserRole.USER])
