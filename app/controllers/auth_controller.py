#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para endpoints de autenticación
"""

from fastapi import APIRouter, HTTPException, Depends, status
from fastapi.responses import JSONResponse
import logging
from datetime import timedelta

from app.services.auth_service import AuthService
from app.services.user_service import UserService
from app.models.user_models import LoginRequest, LoginResponse, UserResponse, GoogleLoginRequest
from app.config.auth_config import ACCESS_TOKEN_EXPIRE_MINUTES
from app.middleware.auth_middleware import get_current_active_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["autenticación"])

auth_service = AuthService()
user_service = UserService()


@router.post("/login", response_model=LoginResponse)
async def login(login_data: LoginRequest):
    """
    Inicia sesión con username y password.
    
    - **username**: Username del usuario
    - **password**: Contraseña del usuario
    """
    try:
        logger.info(f"📥 Intento de login: {login_data.username}")
        
        # Autenticar usuario
        user = auth_service.authenticate_user(
            login_data.username,
            login_data.password
        )
        
        if not user:
            logger.warning(f"⚠️ Login fallido: {login_data.username}")
            return LoginResponse(
                success=False,
                message="Usuario o contraseña incorrectos"
            )
        
        # Crear token de acceso
        access_token = auth_service.create_access_token(
            data={"sub": user['username'], "user_id": user['id']},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        logger.info(f"✅ Login exitoso: {login_data.username}")
        
        return LoginResponse(
            success=True,
            access_token=access_token,
            token_type="bearer",
            user=UserResponse(
                id=user['id'],
                username=user['username'],
                email=user['email'],
                fullName=user['fullName'],
                role=user['role'],
                active=user['active'],
                createdAt=user['createdAt']
            )
        )
        
    except Exception as e:
        logger.error(f"❌ Error en login: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al iniciar sesión: {str(e)}"
        )


@router.post("/google", response_model=LoginResponse)
async def login_google(login_data: GoogleLoginRequest):
    """
    Inicia sesión con Google usando el id_token devuelto por Google Identity Services.
    Si el usuario no existe, se crea automáticamente con su email y nombre.
    """
    try:
        user = auth_service.authenticate_google_user(login_data.id_token)
        
        if not user:
            logger.warning("⚠️ Login con Google fallido (token inválido o usuario inactivo)")
            return LoginResponse(
                success=False,
                message="No se pudo verificar la cuenta de Google o el usuario está inactivo"
            )
        
        access_token = auth_service.create_access_token(
            data={"sub": user["username"], "user_id": user["id"]},
            expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        )
        
        logger.info(f"✅ Login con Google exitoso: {user.get('email')}")
        
        return LoginResponse(
            success=True,
            access_token=access_token,
            token_type="bearer",
            user=UserResponse(
                id=user["id"],
                username=user["username"],
                email=user["email"],
                fullName=user["fullName"],
                role=user["role"],
                active=user["active"],
                createdAt=user["createdAt"]
            )
        )
        
    except Exception as e:
        logger.error(f"❌ Error en login con Google: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al iniciar sesión con Google: {str(e)}"
        )


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: dict = Depends(get_current_active_user)
):
    """
    Obtiene la información del usuario actual autenticado.
    
    Requiere autenticación mediante token JWT.
    """
    try:
        return UserResponse(
            id=current_user['id'],
            username=current_user['username'],
            email=current_user['email'],
            fullName=current_user['fullName'],
            role=current_user['role'],
            active=current_user['active'],
            createdAt=current_user['createdAt']
        )
        
    except Exception as e:
        logger.error(f"❌ Error obteniendo usuario actual: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al obtener información del usuario: {str(e)}"
        )


@router.post("/logout")
async def logout():
    """
    Cierra sesión (el token debe invalidarse en el cliente).
    
    Nota: En una implementación completa, se podría mantener una lista
    de tokens revocados en Firestore o Redis.
    """
    return {"message": "Sesión cerrada exitosamente"}
