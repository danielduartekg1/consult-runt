#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio para gestión de usuarios
"""

from datetime import datetime
from typing import List, Dict, Any, Optional
import logging

from app.repositories import UserRepository
from app.services.auth_service import AuthService
from app.models.user_models import UserCreate, UserUpdate, UserRole

logger = logging.getLogger(__name__)


class UserService:
    """Servicio para gestión de usuarios"""
    
    def __init__(self):
        self.user_repo = UserRepository()
        self.auth_service = AuthService()
    
    def create_user(self, user_data: UserCreate) -> Dict[str, Any]:
        """
        Crea un nuevo usuario.
        
        Args:
            user_data: Datos del usuario a crear
            
        Returns:
            Dict con los datos del usuario creado
        """
        try:
            # Verificar que el username no exista
            existing_user = self.user_repo.get_user_by_username(user_data.username)
            if existing_user:
                raise ValueError(f"El username '{user_data.username}' ya está en uso")
            
            # Verificar que el email no exista
            existing_email = self.user_repo.get_user_by_email(user_data.email)
            if existing_email:
                raise ValueError(f"El email '{user_data.email}' ya está en uso")
            
            # Generar ID único
            user_id = str(int(datetime.now().timestamp() * 1000))
            
            # Hash de la contraseña
            hashed_password = self.auth_service.get_password_hash(user_data.password)
            
            # Preparar datos del usuario
            user_dict = {
                'id': user_id,
                'username': user_data.username,
                'email': user_data.email,
                'fullName': user_data.fullName,
                'role': user_data.role.value if isinstance(user_data.role, UserRole) else user_data.role,
                'active': user_data.active,
                'hashedPassword': hashed_password,
                'createdAt': datetime.now()
            }
            
            # Crear usuario en Firestore
            self.user_repo.create_user(user_dict)
            
            # Retornar usuario sin la contraseña
            user_dict.pop('hashedPassword', None)
            logger.info(f"✅ Usuario creado: {user_id}")
            return user_dict
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"❌ Error creando usuario: {e}")
            raise
    
    def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un usuario por su ID.
        
        Args:
            user_id: ID del usuario
            
        Returns:
            Dict con los datos del usuario o None si no existe
        """
        try:
            user = self.user_repo.get_user(user_id)
            if user:
                # Remover contraseña hasheada
                user.pop('hashedPassword', None)
            return user
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo usuario {user_id}: {e}")
            raise
    
    def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un usuario por su username.
        
        Args:
            username: Username del usuario
            
        Returns:
            Dict con los datos del usuario o None si no existe
        """
        try:
            user = self.user_repo.get_user_by_username(username)
            if user:
                # Remover contraseña hasheada
                user.pop('hashedPassword', None)
            return user
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo usuario por username {username}: {e}")
            raise
    
    def update_user(self, user_id: str, user_data: UserUpdate) -> Dict[str, Any]:
        """
        Actualiza un usuario existente.
        
        Args:
            user_id: ID del usuario
            user_data: Datos a actualizar
            
        Returns:
            Dict con los datos del usuario actualizado
        """
        try:
            # Verificar que el usuario existe
            existing_user = self.user_repo.get_user(user_id)
            if not existing_user:
                raise ValueError(f"Usuario {user_id} no encontrado")
            
            # Preparar actualizaciones
            updates = {}
            
            if user_data.username is not None:
                # Verificar que el nuevo username no esté en uso
                existing_username = self.user_repo.get_user_by_username(user_data.username)
                if existing_username and existing_username.get('id') != user_id:
                    raise ValueError(f"El username '{user_data.username}' ya está en uso")
                updates['username'] = user_data.username
            
            if user_data.email is not None:
                # Verificar que el nuevo email no esté en uso
                existing_email = self.user_repo.get_user_by_email(user_data.email)
                if existing_email and existing_email.get('id') != user_id:
                    raise ValueError(f"El email '{user_data.email}' ya está en uso")
                updates['email'] = user_data.email
            
            if user_data.fullName is not None:
                updates['fullName'] = user_data.fullName
            
            if user_data.role is not None:
                updates['role'] = user_data.role.value if isinstance(user_data.role, UserRole) else user_data.role
            
            if user_data.active is not None:
                updates['active'] = user_data.active
            
            # Actualizar usuario
            if updates:
                self.user_repo.update_user(user_id, updates)
            
            # Obtener usuario actualizado
            updated_user = self.user_repo.get_user(user_id)
            updated_user.pop('hashedPassword', None)
            
            logger.info(f"✅ Usuario actualizado: {user_id}")
            return updated_user
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"❌ Error actualizando usuario {user_id}: {e}")
            raise
    
    def delete_user(self, user_id: str) -> bool:
        """
        Elimina un usuario.
        
        Args:
            user_id: ID del usuario
            
        Returns:
            bool: True si se eliminó correctamente
        """
        try:
            # Verificar que el usuario existe
            existing_user = self.user_repo.get_user(user_id)
            if not existing_user:
                raise ValueError(f"Usuario {user_id} no encontrado")
            
            self.user_repo.delete_user(user_id)
            logger.info(f"✅ Usuario eliminado: {user_id}")
            return True
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"❌ Error eliminando usuario {user_id}: {e}")
            raise
    
    def list_users(self, active_only: bool = False) -> List[Dict[str, Any]]:
        """
        Lista todos los usuarios.
        
        Args:
            active_only: Si True, solo devuelve usuarios activos
            
        Returns:
            Lista de usuarios
        """
        try:
            users = self.user_repo.list_users(active_only=active_only)
            
            # Remover contraseñas hasheadas
            for user in users:
                user.pop('hashedPassword', None)
            
            return users
            
        except Exception as e:
            logger.error(f"❌ Error listando usuarios: {e}")
            raise
