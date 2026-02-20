#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Repositorio para usuarios en Firestore
"""

from typing import Optional, List, Dict, Any
import logging

from app.database import get_firestore_client
from app.database.firestore_utils import prepare_document_for_firestore, convert_firestore_document

logger = logging.getLogger(__name__)

FIRESTORE_COLLECTION_USERS = "users"


class UserRepository:
    """Repositorio para operaciones CRUD de usuarios en Firestore. Firestore se conecta de forma perezosa al primer uso."""

    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    @property
    def collection(self):
        return self.db.collection(FIRESTORE_COLLECTION_USERS)
    
    def create_user(self, user_data: Dict[str, Any]) -> str:
        """
        Crea un nuevo usuario en Firestore.
        
        Args:
            user_data: Diccionario con los datos del usuario (debe incluir 'id')
            
        Returns:
            str: ID del usuario creado
        """
        try:
            user_id = user_data.get('id')
            if not user_id:
                raise ValueError("El user_data debe contener un campo 'id'")
            
            # Preparar datos para Firestore
            prepared_data = prepare_document_for_firestore(user_data)
            
            # Crear documento con ID específico
            doc_ref = self.collection.document(user_id)
            doc_ref.set(prepared_data)
            
            logger.info(f"✅ Usuario creado: {user_id}")
            return user_id
            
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
            doc_ref = self.collection.document(user_id)
            doc = doc_ref.get()
            
            if not doc.exists:
                return None
            
            data = doc.to_dict()
            data['id'] = doc.id
            return convert_firestore_document(data)
            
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
            query = self.collection.where('username', '==', username).limit(1)
            docs = query.stream()
            
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                return convert_firestore_document(data)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo usuario por username {username}: {e}")
            raise
    
    def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un usuario por su email.
        
        Args:
            email: Email del usuario
            
        Returns:
            Dict con los datos del usuario o None si no existe
        """
        try:
            query = self.collection.where('email', '==', email).limit(1)
            docs = query.stream()
            
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                return convert_firestore_document(data)
            
            return None
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo usuario por email {email}: {e}")
            raise
    
    def update_user(self, user_id: str, updates: Dict[str, Any]) -> bool:
        """
        Actualiza un usuario existente.
        
        Args:
            user_id: ID del usuario
            updates: Diccionario con los campos a actualizar
            
        Returns:
            bool: True si se actualizó correctamente
        """
        try:
            doc_ref = self.collection.document(user_id)
            
            # Preparar datos para Firestore
            prepared_updates = prepare_document_for_firestore(updates)
            
            doc_ref.update(prepared_updates)
            logger.info(f"✅ Usuario actualizado: {user_id}")
            return True
            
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
            doc_ref = self.collection.document(user_id)
            doc_ref.delete()
            
            logger.info(f"✅ Usuario eliminado: {user_id}")
            return True
            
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
            query = self.collection
            
            if active_only:
                query = query.where('active', '==', True)
            
            # Ordenar por fecha de creación descendente
            query = query.order_by('createdAt', direction='DESCENDING')
            
            docs = query.stream()
            
            users = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                users.append(convert_firestore_document(data))
            
            logger.debug(f"✅ Obtenidos {len(users)} usuarios")
            return users
            
        except Exception as e:
            logger.error(f"❌ Error listando usuarios: {e}")
            raise
