#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para endpoints de gestión de usuarios
"""

from fastapi import APIRouter, HTTPException, Depends, Query, status
from fastapi.responses import JSONResponse
from typing import List, Optional
import logging

from app.services.user_service import UserService
from app.models.user_models import (
    UserCreate,
    UserUpdate,
    UserResponse,
    UserRole
)
from app.middleware.auth_middleware import (
    get_current_active_user,
    require_admin
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/users", tags=["usuarios"])

user_service = UserService()


@router.get("", response_model=List[UserResponse])
async def list_users(
    active_only: bool = Query(False, description="Solo usuarios activos"),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Lista todos los usuarios.
    
    Requiere autenticación.
    - **active_only**: Si True, solo devuelve usuarios activos
    """
    try:
        users = user_service.list_users(active_only=active_only)
        
        return [
            UserResponse(
                id=u['id'],
                username=u['username'],
                email=u['email'],
                fullName=u['fullName'],
                role=u['role'],
                active=u['active'],
                createdAt=u['createdAt']
            )
            for u in users
        ]
        
    except Exception as e:
        logger.error(f"❌ Error listando usuarios: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al listar usuarios: {str(e)}"
        )


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Obtiene un usuario por su ID.
    
    Requiere autenticación.
    - **user_id**: ID del usuario
    """
    try:
        user = user_service.get_user(user_id)
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Usuario {user_id} no encontrado"
            )
        
        return UserResponse(
            id=user['id'],
            username=user['username'],
            email=user['email'],
            fullName=user['fullName'],
            role=user['role'],
            active=user['active'],
            createdAt=user['createdAt']
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error obteniendo usuario {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al obtener usuario: {str(e)}"
        )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_data: UserCreate,
    current_user: dict = Depends(require_admin)
):
    """
    Crea un nuevo usuario.
    
    Requiere rol de administrador.
    - **username**: Username del usuario (mínimo 3 caracteres)
    - **email**: Email del usuario
    - **fullName**: Nombre completo
    - **password**: Contraseña (mínimo 6 caracteres)
    - **role**: Rol del usuario (admin, user, viewer)
    - **active**: Si el usuario está activo
    """
    try:
        user = user_service.create_user(user_data)
        
        logger.info(f"✅ Usuario creado: {user['id']}")
        
        return UserResponse(
            id=user['id'],
            username=user['username'],
            email=user['email'],
            fullName=user['fullName'],
            role=user['role'],
            active=user['active'],
            createdAt=user['createdAt']
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"❌ Error creando usuario: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al crear usuario: {str(e)}"
        )


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: str,
    user_data: UserUpdate,
    current_user: dict = Depends(get_current_active_user)
):
    """
    Actualiza un usuario existente.
    - Si eres admin: puedes actualizar cualquier usuario y cualquier campo.
    - Si no eres admin: solo puedes actualizar tu propio usuario (user_id == tu id),
      y solo los campos fullName, email y username (no role ni active).
    """
    try:
        is_admin = current_user.get("role") == "admin"
        is_self = user_id == current_user.get("id")

        if not is_admin and not is_self:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo un administrador puede actualizar otros usuarios"
            )

        if is_self and not is_admin:
            # Auto-edición: solo permitir fullName, email, username
            update_payload = UserUpdate(
                username=user_data.username,
                email=user_data.email,
                fullName=user_data.fullName,
                role=None,
                active=None
            )
        else:
            update_payload = user_data

        user = user_service.update_user(user_id, update_payload)

        logger.info(f"✅ Usuario actualizado: {user_id}")

        return UserResponse(
            id=user["id"],
            username=user["username"],
            email=user["email"],
            fullName=user["fullName"],
            role=user["role"],
            active=user["active"],
            createdAt=user["createdAt"]
        )

    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"❌ Error actualizando usuario {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al actualizar usuario: {str(e)}"
        )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: str,
    current_user: dict = Depends(require_admin)
):
    """
    Elimina un usuario.
    
    Requiere rol de administrador.
    - **user_id**: ID del usuario a eliminar
    """
    try:
        # No permitir eliminar el propio usuario
        if user_id == current_user['id']:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No puedes eliminar tu propio usuario"
            )
        
        user_service.delete_user(user_id)
        
        logger.info(f"✅ Usuario eliminado: {user_id}")
        
        return None
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error eliminando usuario {user_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al eliminar usuario: {str(e)}"
        )
