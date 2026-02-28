#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Repositorio para registros individuales en Firestore (subcolección)
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
import logging

from app.database import get_firestore_client
from app.database.firestore_utils import prepare_document_for_firestore, convert_firestore_document
from app.config.firebase_config import FIRESTORE_COLLECTION_PROCESSES, FIRESTORE_SUBCOLLECTION_RECORDS
from app.models.process_models import ProcessStatus, ProcessType

logger = logging.getLogger(__name__)


class RecordRepository:
    """Repositorio para operaciones CRUD de registros en Firestore. Firestore se conecta de forma perezosa al primer uso."""

    def __init__(self):
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_firestore_client()
        return self._db

    def _get_records_collection(self, process_id: str):
        """Obtiene la referencia a la subcolección de registros"""
        return (
            self.db.collection(FIRESTORE_COLLECTION_PROCESSES)
            .document(process_id)
            .collection(FIRESTORE_SUBCOLLECTION_RECORDS)
        )
    
    def create_records(self, process_id: str, records: List[Dict[str, Any]]) -> List[str]:
        """
        Crea múltiples registros en la subcolección.
        
        Args:
            process_id: ID del proceso padre
            records: Lista de diccionarios con los datos de los registros
            
        Returns:
            Lista de IDs de los registros creados
        """
        try:
            records_collection = self._get_records_collection(process_id)
            record_ids = []
            
            batch = self.db.batch()
            batch_count = 0
            max_batch_size = 500  # Límite de Firestore
            
            for record_data in records:
                # Preparar datos para Firestore
                prepared_data = prepare_document_for_firestore(record_data)
                
                # Crear referencia al documento
                doc_ref = records_collection.document(record_data.get('id', ''))
                batch.set(doc_ref, prepared_data)
                batch_count += 1
                record_ids.append(doc_ref.id)
                
                # Firestore limita los batches a 500 operaciones
                if batch_count >= max_batch_size:
                    batch.commit()
                    batch = self.db.batch()
                    batch_count = 0
            
            # Commit del batch restante
            if batch_count > 0:
                batch.commit()
            
            logger.info(f"✅ Creados {len(record_ids)} registros para proceso {process_id}")
            return record_ids
            
        except Exception as e:
            logger.error(f"❌ Error creando registros para proceso {process_id}: {e}")
            raise
    
    def get_record(self, process_id: str, record_id: str) -> Optional[Dict[str, Any]]:
        """
        Obtiene un registro por su ID.
        
        Args:
            process_id: ID del proceso padre
            record_id: ID del registro
            
        Returns:
            Dict con los datos del registro o None si no existe
        """
        try:
            records_collection = self._get_records_collection(process_id)
            doc_ref = records_collection.document(record_id)
            doc = doc_ref.get()
            
            if not doc.exists:
                return None
            
            data = doc.to_dict()
            data['id'] = doc.id
            return convert_firestore_document(data)
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo registro {record_id}: {e}")
            raise
    
    def update_record(
        self,
        process_id: str,
        record_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        """
        Actualiza un registro existente.
        
        Args:
            process_id: ID del proceso padre
            record_id: ID del registro
            updates: Diccionario con los campos a actualizar
            
        Returns:
            bool: True si se actualizó correctamente
        """
        try:
            records_collection = self._get_records_collection(process_id)
            doc_ref = records_collection.document(record_id)
            
            # Preparar datos para Firestore
            prepared_updates = prepare_document_for_firestore(updates)
            
            doc_ref.update(prepared_updates)
            logger.info(f"✅ Registro actualizado en Firestore: proceso={process_id} registro={record_id} campos={list(prepared_updates.keys())}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error actualizando registro {record_id}: {e}")
            raise
    
    def get_records(
        self,
        process_id: str,
        status: Optional[ProcessStatus] = None,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Obtiene registros de un proceso con filtros opcionales.
        
        Args:
            process_id: ID del proceso padre
            status: Filtrar por estado
            limit: Límite de resultados
            offset: Offset para paginación
            
        Returns:
            Lista de registros ordenados por número de fila
        """
        try:
            records_collection = self._get_records_collection(process_id)
            
            # Obtener todos los registros sin ordenamiento (para evitar índice compuesto)
            # Si hay filtro de status, aplicarlo
            if status:
                query = records_collection.where('status', '==', status.value)
            else:
                query = records_collection
            
            docs = query.stream()
            records = []
            
            # Convertir documentos a diccionarios
            for doc in docs:
                data = doc.to_dict()
                data['id'] = doc.id
                records.append(convert_firestore_document(data))
            
            # Ordenar en memoria por número de fila
            records.sort(key=lambda r: r.get('row', 0))
            
            # Aplicar offset
            if offset > 0:
                records = records[offset:]
            
            # Aplicar límite
            if limit:
                records = records[:limit]
            
            logger.debug(f"✅ Obtenidos {len(records)} registros para proceso {process_id}")
            return records
            
        except Exception as e:
            logger.error(f"❌ Error obteniendo registros para proceso {process_id}: {e}")
            raise
    
    def count_records_by_status(self, process_id: str) -> Dict[str, int]:
        """
        Cuenta registros por estado.
        
        Args:
            process_id: ID del proceso padre
            
        Returns:
            Dict con conteos por estado
        """
        try:
            records_collection = self._get_records_collection(process_id)
            
            counts = {
                ProcessStatus.PENDIENTE.value: 0,
                ProcessStatus.PROCESANDO.value: 0,
                ProcessStatus.OK.value: 0,
                ProcessStatus.ERROR.value: 0
            }
            
            # Obtener todos los registros y contar
            docs = records_collection.stream()
            for doc in docs:
                data = doc.to_dict()
                status = data.get('status', ProcessStatus.PENDIENTE.value)
                if status in counts:
                    counts[status] += 1
            
            return counts
            
        except Exception as e:
            logger.error(f"❌ Error contando registros para proceso {process_id}: {e}")
            raise
    
    def get_pending_records(self, process_id: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Obtiene registros pendientes de un proceso.
        
        Args:
            process_id: ID del proceso padre
            limit: Límite de resultados (None = todos). Útil para procesar por lotes.
            
        Returns:
            Lista de registros pendientes
        """
        return self.get_records(process_id, status=ProcessStatus.PENDIENTE, limit=limit)

    def list_runt_records(
        self,
        status: Optional[ProcessStatus] = None,
        limit: int = 500,
        max_processes: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Lista registros RUNT a través de todos los procesos, opcionalmente filtrados por estado.

        Nota: Para evitar requerir índices de collection_group, iteramos sobre procesos tipo RUNT
        y consultamos su subcolección de records (filtro opcional por status).
        """
        try:
            # Traer procesos tipo RUNT (sin order_by para evitar índices compuestos)
            processes_query = self.db.collection(FIRESTORE_COLLECTION_PROCESSES).where(
                'type', '==', ProcessType.RUNT.value
            )
            process_docs = list(processes_query.stream())

            # Ordenar en memoria por fecha de inicio descendente (para priorizar recientes)
            def _proc_sort_key(d):
                dd = d.to_dict() or {}
                return dd.get('startDate') or datetime.min

            process_docs.sort(key=_proc_sort_key, reverse=True)
            process_docs = process_docs[:max_processes]

            records: List[Dict[str, Any]] = []

            for proc_doc in process_docs:
                process_id = proc_doc.id
                # Subcolección records del proceso: filtrar status si aplica
                rec_collection = self._get_records_collection(process_id)
                rec_query = (
                    rec_collection.where('status', '==', status.value)
                    if status else rec_collection
                )

                for rec_doc in rec_query.stream():
                    data = rec_doc.to_dict() or {}
                    data['id'] = rec_doc.id
                    data.setdefault('processId', process_id)
                    data.setdefault('processType', ProcessType.RUNT.value)
                    data.setdefault('module', 'runt')
                    records.append(convert_firestore_document(data))

            # Ordenar en memoria por processedAt desc, luego createdAt desc
            def _sort_key(r: Dict[str, Any]):
                return r.get('processedAt') or r.get('createdAt') or datetime.min

            records.sort(key=_sort_key, reverse=True)

            return records[:limit]

        except Exception as e:
            logger.error(f"❌ Error listando registros RUNT: {e}")
            raise

    def list_processed_runt_records(
        self,
        limit: int = 500,
        max_processes: int = 200
    ) -> List[Dict[str, Any]]:
        """Compat: lista solo OK."""
        return self.list_runt_records(status=ProcessStatus.OK, limit=limit, max_processes=max_processes)

    def list_comparendo_records(
        self,
        status: Optional[ProcessStatus] = None,
        limit: int = 500,
        max_processes: int = 200
    ) -> List[Dict[str, Any]]:
        """
        Lista registros de Comparendos a través de todos los procesos, opcionalmente filtrados por estado.

        Nota: Para evitar requerir índices de collection_group, iteramos sobre procesos tipo COMPARENDOS
        y consultamos su subcolección de records (filtro opcional por status).
        """
        try:
            # Traer procesos tipo COMPARENDOS (sin order_by para evitar índices compuestos)
            processes_query = self.db.collection(FIRESTORE_COLLECTION_PROCESSES).where(
                'type', '==', ProcessType.COMPARENDOS.value
            )
            process_docs = list(processes_query.stream())

            # Ordenar en memoria por fecha de inicio descendente (para priorizar recientes)
            def _proc_sort_key(d):
                dd = d.to_dict() or {}
                return dd.get('startDate') or datetime.min

            process_docs.sort(key=_proc_sort_key, reverse=True)
            process_docs = process_docs[:max_processes]

            records: List[Dict[str, Any]] = []

            for proc_doc in process_docs:
                process_id = proc_doc.id
                # Subcolección records del proceso: filtrar status si aplica
                rec_collection = self._get_records_collection(process_id)
                rec_query = (
                    rec_collection.where('status', '==', status.value)
                    if status else rec_collection
                )

                for rec_doc in rec_query.stream():
                    data = rec_doc.to_dict() or {}
                    data['id'] = rec_doc.id
                    data.setdefault('processId', process_id)
                    data.setdefault('processType', ProcessType.COMPARENDOS.value)
                    data.setdefault('module', 'comparendos')
                    records.append(convert_firestore_document(data))

            # Ordenar en memoria por processedAt desc, luego createdAt desc
            def _sort_key(r: Dict[str, Any]):
                return r.get('processedAt') or r.get('createdAt') or datetime.min

            records.sort(key=_sort_key, reverse=True)

            return records[:limit]

        except Exception as e:
            logger.error(f"❌ Error listando registros de Comparendos: {e}")
            raise

    def list_processed_comparendo_records(
        self,
        limit: int = 500,
        max_processes: int = 200
    ) -> List[Dict[str, Any]]:
        """Compat: lista solo OK."""
        return self.list_comparendo_records(status=ProcessStatus.OK, limit=limit, max_processes=max_processes)
