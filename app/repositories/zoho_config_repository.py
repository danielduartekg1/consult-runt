#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Repositorio para configuración Zoho en Firestore
"""

from typing import Optional, List, Dict, Any
import logging

from app.database import get_firestore_client
from app.database.firestore_utils import prepare_document_for_firestore, convert_firestore_document

logger = logging.getLogger(__name__)

FIRESTORE_COLLECTION_ZOHO_CONFIG = "zoho_config"


class ZohoConfigRepository:
    """Repositorio para CRUD de configuración Zoho en Firestore. Firestore se conecta de forma perezosa al primer uso."""

    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    @property
    def collection(self):
        return self.db.collection(FIRESTORE_COLLECTION_ZOHO_CONFIG)

    def create(self, data: Dict[str, Any], doc_id: Optional[str] = None) -> str:
        """Crea un documento. Si se pasa doc_id se usa como ID."""
        prepared = prepare_document_for_firestore(data)
        if doc_id:
            self.collection.document(doc_id).set(prepared)
            return doc_id
        ref = self.collection.add(prepared)
        return ref[1].id

    def get_by_id(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene una configuración por ID."""
        doc = self.collection.document(doc_id).get()
        if not doc.exists:
            return None
        data = doc.to_dict()
        data["id"] = doc.id
        return convert_firestore_document(data)

    def get_by_org_and_service(self, org: str, service: str) -> Optional[Dict[str, Any]]:
        """Obtiene la configuración por org y service (índice único lógico)."""
        query = self.collection.where("org", "==", org).where("service", "==", service).limit(1)
        for doc in query.stream():
            data = doc.to_dict()
            data["id"] = doc.id
            return convert_firestore_document(data)
        return None

    def list_all(self) -> List[Dict[str, Any]]:
        """Lista todas las configuraciones."""
        out = []
        for doc in self.collection.stream():
            data = doc.to_dict()
            data["id"] = doc.id
            out.append(convert_firestore_document(data))
        return out

    def update(self, doc_id: str, updates: Dict[str, Any]) -> bool:
        """Actualiza un documento."""
        prepared = prepare_document_for_firestore(updates)
        self.collection.document(doc_id).update(prepared)
        return True

    def set_refresh_token(self, doc_id: str, refresh_token: str) -> bool:
        """Guarda el refresh_token en el documento (para callback OAuth)."""
        return self.update(doc_id, {"refresh_token": refresh_token})

    def delete(self, doc_id: str) -> bool:
        """Elimina un documento."""
        self.collection.document(doc_id).delete()
        return True
