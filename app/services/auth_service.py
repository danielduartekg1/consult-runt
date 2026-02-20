#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio de autenticación con JWT, hash de contraseñas y Google OAuth
"""

from datetime import datetime, timedelta
from typing import Optional
import logging
import re
from jose import JWTError, jwt
from passlib.context import CryptContext
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests

from app.repositories import UserRepository
from app.config.auth_config import (
    SECRET_KEY,
    ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    GOOGLE_CLIENT_ID,
    ALLOWED_GOOGLE_DOMAINS,
    ALLOWED_GOOGLE_EMAILS,
)
from app.models.user_models import User, TokenData

logger = logging.getLogger(__name__)

# Contexto para hash de contraseñas
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


class AuthService:
    """Servicio para autenticación y gestión de tokens JWT"""
    
    def __init__(self):
        self.user_repo = UserRepository()
    
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verifica una contraseña contra su hash.
        
        Args:
            plain_password: Contraseña en texto plano
            hashed_password: Contraseña hasheada
            
        Returns:
            bool: True si la contraseña coincide
        """
        return pwd_context.verify(plain_password, hashed_password)
    
    def get_password_hash(self, password: str) -> str:
        """
        Genera el hash de una contraseña.
        
        Args:
            password: Contraseña en texto plano
            
        Returns:
            str: Contraseña hasheada
        """
        return pwd_context.hash(password)
    
    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """
        Crea un token JWT de acceso.
        
        Args:
            data: Datos a incluir en el token
            expires_delta: Tiempo de expiración personalizado
            
        Returns:
            str: Token JWT
        """
        to_encode = data.copy()
        
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        
        return encoded_jwt
    
    def decode_token(self, token: str) -> Optional[TokenData]:
        """
        Decodifica y valida un token JWT.
        
        Args:
            token: Token JWT
            
        Returns:
            TokenData si el token es válido, None en caso contrario
        """
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            username: str = payload.get("sub")
            user_id: str = payload.get("user_id")
            
            if username is None:
                return None
            
            return TokenData(username=username, user_id=user_id)
            
        except JWTError:
            return None
    
    def authenticate_user(self, username: str, password: str) -> Optional[dict]:
        """
        Autentica un usuario con username y password.
        
        Args:
            username: Username del usuario
            password: Contraseña en texto plano
            
        Returns:
            Dict con datos del usuario si la autenticación es exitosa, None en caso contrario
        """
        try:
            # Buscar usuario por username
            user = self.user_repo.get_user_by_username(username)
            
            if not user:
                logger.warning(f"⚠️ Usuario no encontrado: {username}")
                return None
            
            # Verificar que el usuario esté activo
            if not user.get('active', False):
                logger.warning(f"⚠️ Usuario inactivo: {username}")
                return None
            
            # Verificar contraseña
            hashed_password = user.get('hashedPassword')
            if not hashed_password:
                logger.error(f"❌ Usuario sin contraseña hasheada: {username}")
                return None
            
            if not self.verify_password(password, hashed_password):
                logger.warning(f"⚠️ Contraseña incorrecta para usuario: {username}")
                return None
            
            # Retornar usuario sin la contraseña hasheada
            user_data = {k: v for k, v in user.items() if k != 'hashedPassword'}
            return user_data
            
        except Exception as e:
            logger.error(f"❌ Error autenticando usuario {username}: {e}")
            return None
    
    def get_current_user_from_token(self, token: str) -> Optional[dict]:
        """
        Obtiene el usuario actual desde un token JWT.
        
        Args:
            token: Token JWT
            
        Returns:
            Dict con datos del usuario si el token es válido, None en caso contrario
        """
        try:
            token_data = self.decode_token(token)
            
            if token_data is None or token_data.username is None:
                return None
            
            user = self.user_repo.get_user_by_username(token_data.username)
            
            if not user or not user.get('active', False):
                return None
            
            # Retornar usuario sin la contraseña hasheada
            user_data = {k: v for k, v in user.items() if k != 'hashedPassword'}
            return user_data
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo usuario desde token: {e}")
            return None

    def authenticate_google_user(self, id_token_str: str) -> Optional[dict]:
        """
        Autentica un usuario con el id_token de Google (Google Identity Services).
        Si el usuario no existe, lo crea con los datos del perfil de Google.
        
        Args:
            id_token_str: id_token devuelto por Google al hacer Sign-In
            
        Returns:
            Dict con datos del usuario si la autenticación es exitosa, None en caso contrario
        """
        if not GOOGLE_CLIENT_ID:
            logger.error("❌ GOOGLE_CLIENT_ID no configurado. No se puede verificar el token de Google.")
            return None
        
        try:
            request = google_requests.Request()
            id_info = id_token.verify_oauth2_token(
                id_token_str, request, GOOGLE_CLIENT_ID
            )
            
            email = id_info.get("email")
            if not email:
                logger.warning("⚠️ Token de Google sin email")
                return None

            if not self._is_email_allowed_for_google(email):
                logger.warning(f"⚠️ Correo no permitido para login con Google: {email}")
                return None

            name = id_info.get("name") or email.split("@")[0]
            google_sub = id_info.get("sub", "")

            # Buscar usuario existente por email
            user = self.user_repo.get_user_by_email(email)
            
            if user:
                if not user.get("active", False):
                    logger.warning(f"⚠️ Usuario inactivo (Google): {email}")
                    return None
                user_data = {k: v for k, v in user.items() if k != "hashedPassword"}
                return user_data
            
            # Crear nuevo usuario (solo Google, sin contraseña)
            username = self._unique_username_from_email(email)
            user_id = f"google_{google_sub}"
            now = datetime.utcnow()
            user_dict = {
                "id": user_id,
                "username": username,
                "email": email,
                "fullName": name,
                "role": "user",
                "active": True,
                "createdAt": now,
            }
            self.user_repo.create_user(user_dict)
            logger.info(f"✅ Usuario creado con Google: {email}")
            return user_dict
            
        except ValueError as e:
            logger.warning(f"⚠️ Token de Google inválido: {e}")
            return None
        except Exception as e:
            logger.error(f"❌ Error autenticando con Google: {e}")
            return None

    def _is_email_allowed_for_google(self, email: str) -> bool:
        """
        Comprueba si el correo está permitido para login con Google.
        Si ALLOWED_GOOGLE_DOMAINS y ALLOWED_GOOGLE_EMAILS están vacíos, se permite todo.
        Si alguno está definido: el email debe estar en la lista de correos O su dominio en la de dominios.
        """
        if not ALLOWED_GOOGLE_DOMAINS and not ALLOWED_GOOGLE_EMAILS:
            return True
        email_lower = email.strip().lower()
        if ALLOWED_GOOGLE_EMAILS:
            allowed_emails = [e.strip().lower() for e in ALLOWED_GOOGLE_EMAILS.split(",") if e.strip()]
            if email_lower in allowed_emails:
                return True
        if ALLOWED_GOOGLE_DOMAINS:
            domain = email_lower.split("@")[-1] if "@" in email_lower else ""
            allowed_domains = [d.strip().lower() for d in ALLOWED_GOOGLE_DOMAINS.split(",") if d.strip()]
            if domain in allowed_domains:
                return True
        return False

    def _unique_username_from_email(self, email: str) -> str:
        """Genera un username único a partir del email (evita colisiones)."""
        base = re.sub(r"[^a-z0-9]", "", email.lower().split("@")[0]) or "user"
        username = base
        n = 0
        while self.user_repo.get_user_by_username(username):
            n += 1
            username = f"{base}{n}"
        return username
