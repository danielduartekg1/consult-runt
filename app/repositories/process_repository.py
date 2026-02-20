#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Repositorio para procesos masivos en Firestore
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import logging
from google.cloud.firestore import Query

from app.database import get_firestore_client
from app.database.firestore_utils import prepare_document_for_firestore, convert_firestore_document
from app.config.firebase_config import FIRESTORE_COLLECTION_PROCESSES
from app.models.process_models import ProcessStatus, ProcessType

logger = logging.getLogger(__name__)


class ProcessRepository:
    """Repositorio para operaciones CRUD de procesos en Firestore. Firestore se conecta de forma perezosa al primer uso."""

    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    @property
    def collection(self):
        return self.db.collection(FIRESTORE_COLLECTION_PROCESSES)
    
    def create_process(self, process_data: Dict[str, Any]) -> str:
        """
        Crea un nuevo proceso en Firestore.
        
        Args:
            process_data: Diccionario con los datos del proceso
            
        Returns:
            str: ID del proceso creado
        """
        try:
            # Obtener ID del proceso (debe venir en process_data['id'])
            process_id = process_data.get('id')
            if not process_id:
                raise ValueError("El process_data debe contener un campo 'id'")
            
            # Preparar datos para Firestore
            prepared_data = prepare_document_for_firestore(process_data)
            
            # Crear documento con ID específico
            doc_ref = self.collection.document(process_id)
            doc_ref.set(prepared_data)
            
            logger.info(f"✅ Proceso creado: {process_id}")
            return process_id
            
        except Exception as e:
            logger.error(f"❌ Error creando proceso: {e}")
            raise
    
    def get_process(self, process_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un proceso por su ID.
        
        Args:
            process_id: ID del proceso
            
        Returns:
            Dict con los datos del proceso o None si no existe
        """
        try:
            doc_ref = self.collection.document(process_id)
            doc = doc_ref.get()
            
            if not doc.exists:
                return None
            
            data = doc.to_dict()
            data['id'] = doc.id
            return convert_firestore_document(data)
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo proceso {process_id}: {e}")
            raise
    
    def update_process(self, process_id: str, updates: Dict[str, Any]) -> bool:
        """
        Actualiza un proceso existente.
        
        Args:
            process_id: ID del proceso
            updates: Diccionario con los campos a actualizar
            
        Returns:
            bool: True si se actualizó correctamente
        """
        try:
            doc_ref = self.collection.document(process_id)
            
            # Preparar datos para Firestore
            prepared_updates = prepare_document_for_firestore(updates)
            
            doc_ref.update(prepared_updates)
            logger.info(f"✅ Proceso actualizado: {process_id}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error actualizando proceso {process_id}: {e}")
            raise
    
    def list_processes(
        self,
        process_type: Optional[ProcessType] = None,
        status: Optional[ProcessStatus] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Lista procesos con filtros opcionales.
        
        Args:
            process_type: Filtrar por tipo de proceso
            status: Filtrar por estado
            limit: Límite de resultados
            
        Returns:
            Lista de procesos ordenados por fecha de inicio descendente
        """
        try:
            query = self.collection
            
            # Aplicar filtros
            # Nota: Si filtramos por type y luego ordenamos por startDate,
            # Firestore requiere un índice compuesto. Para evitar esto,
            # aplicamos los filtros y ordenamos en memoria.
            if process_type:
                query = query.where('type', '==', process_type.value)
            
            if status:
                query = query.where('status', '==', status.value)
            
            # Ejecutar consulta sin ordenamiento (para evitar necesidad de índice compuesto)
            docs = query.stream()
            
            processes = []
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                processes.append(convert_firestore_document(data))
            
            # Ordenar en memoria por fecha de inicio descendente
            processes.sort(
                key=lambda p: p.get('startDate', datetime.min),
                reverse=True
            )
            
            # Aplicar límite después de ordenar
            processes = processes[:limit]
            
            logger.info(f"✅ Obtenidos {len(processes)} procesos")
            return processes
            
        except Exception as e:
            logger.error(f"❌ Error listando procesos: {e}")
            raise
    
    def update_process_counters(
        self,
        process_id: str,
        processed_records: Optional[int] = None,
        pending_records: Optional[int] = None,
        error_records: Optional[int] = None
    ) -> bool:
        """
        Actualiza los contadores de un proceso.
        
        Args:
            process_id: ID del proceso
            processed_records: Cantidad de registros procesados
            pending_records: Cantidad de registros pendientes
            error_records: Cantidad de registros con error
            
        Returns:
            bool: True si se actualizó correctamente
        """
        updates = {}
        
        if processed_records is not None:
            updates['processedRecords'] = processed_records
        
        if pending_records is not None:
            updates['pendingRecords'] = pending_records
        
        if error_records is not None:
            updates['errorRecords'] = error_records
        
        # Actualizar estado basado en contadores
        if processed_records is not None and pending_records is not None:
            if pending_records == 0:
                # Todos los registros fueron procesados
                process = self.get_process(process_id)
                if process:
                    if error_records and error_records > 0:
                        updates['status'] = ProcessStatus.ERROR.value
                    else:
                        updates['status'] = ProcessStatus.OK.value
                    updates['endDate'] = datetime.now()
        
        return self.update_process(process_id, updates)
