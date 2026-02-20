#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio para gestión de procesos masivos
"""

from datetime import datetime
import logging
from typing import List, Dict, Any
import uuid

from app.repositories import ProcessRepository, RecordRepository
from app.models.process_models import ProcessStatus, ProcessType
from app.models.record_models import RuntRecordInput, ComparendoRecordInput

logger = logging.getLogger(__name__)


class ProcessService:
    """Servicio para gestión de procesos masivos"""
    
    def __init__(self):
        self.process_repo = ProcessRepository()
        self.record_repo = RecordRepository()
    
    def create_runt_process(
        self,
        file_name: str,
        records: List[RuntRecordInput]
    ) -> str:
        """
        Crea un nuevo proceso RUNT.
        
        Args:
            file_name: Nombre del archivo subido
            records: Lista de registros RUNT
            
        Returns:
            str: ID del proceso creado
        """
        try:
            # Generar ID único
            process_id = str(int(datetime.now().timestamp() * 1000))
            
            # Preparar datos del proceso
            process_data = {
                'id': process_id,
                'type': ProcessType.RUNT.value,
                'module': 'runt',
                'fileName': file_name,
                'totalRecords': len(records),
                'processedRecords': 0,
                'pendingRecords': len(records),
                'errorRecords': 0,
                'status': ProcessStatus.PENDIENTE.value,
                'startDate': datetime.now(),
                'source': 'frontend-upload'
            }
            
            # Crear proceso en Firestore
            created_id = self.process_repo.create_process(process_data)
            
            # Preparar registros
            process_records = []
            for index, record in enumerate(records):
                record_data = {
                    'id': f"{process_id}_{index}",
                    'processId': process_id,
                    'processType': ProcessType.RUNT.value,
                    'module': 'runt',
                    'row': index + 1,
                    'placa': record.placa,
                    'nit': record.nit,
                    'activo': record.activo,
                    'status': ProcessStatus.PENDIENTE.value,
                    'createdAt': datetime.now()
                }
                process_records.append(record_data)
            
            # Crear registros en subcolección
            self.record_repo.create_records(created_id, process_records)
            
            logger.info(f"✅ Proceso RUNT creado: {created_id} con {len(records)} registros")
            return created_id
            
        except Exception as e:
            logger.error(f"❌ Error creando proceso RUNT: {e}")
            raise
    
    def create_comparendo_process(
        self,
        file_name: str,
        records: List[ComparendoRecordInput]
    ) -> str:
        """
        Crea un nuevo proceso Comparendos.
        
        Args:
            file_name: Nombre del archivo subido
            records: Lista de registros Comparendos
            
        Returns:
            str: ID del proceso creado
        """
        try:
            # Generar ID único
            process_id = str(int(datetime.now().timestamp() * 1000))
            
            # Preparar datos del proceso
            process_data = {
                'id': process_id,
                'type': ProcessType.COMPARENDOS.value,
                'module': 'comparendos',
                'fileName': file_name,
                'totalRecords': len(records),
                'processedRecords': 0,
                'pendingRecords': len(records),
                'errorRecords': 0,
                'status': ProcessStatus.PENDIENTE.value,
                'startDate': datetime.now(),
                'source': 'frontend-upload'
            }
            
            # Crear proceso en Firestore
            created_id = self.process_repo.create_process(process_data)
            
            # Preparar registros
            process_records = []
            for index, record in enumerate(records):
                record_data = {
                    'id': f"{process_id}_{index}",
                    'processId': process_id,
                    'processType': ProcessType.COMPARENDOS.value,
                    'module': 'comparendos',
                    'row': index + 1,
                    'placa': record.placa,
                    'municipalidad': record.municipalidad,
                    'activo': record.activo,
                    'status': ProcessStatus.PENDIENTE.value,
                    'createdAt': datetime.now()
                }
                process_records.append(record_data)
            
            # Crear registros en subcolección
            self.record_repo.create_records(created_id, process_records)
            
            logger.info(f"✅ Proceso Comparendos creado: {created_id} con {len(records)} registros")
            return created_id
            
        except Exception as e:
            logger.error(f"❌ Error creando proceso Comparendos: {e}")
            raise
    
    def get_process(self, process_id: str) -> Dict[str, Any]:
        """
        Obtiene un proceso por su ID.
        
        Args:
            process_id: ID del proceso
            
        Returns:
            Dict con los datos del proceso
        """
        process = self.process_repo.get_process(process_id)
        if not process:
            raise ValueError(f"Proceso {process_id} no encontrado")
        return process
    
    def list_processes(
        self,
        process_type: ProcessType = None,
        status: ProcessStatus = None
    ) -> List[Dict[str, Any]]:
        """
        Lista procesos con filtros opcionales.
        
        Args:
            process_type: Filtrar por tipo
            status: Filtrar por estado
            
        Returns:
            Lista de procesos
        """
        return self.process_repo.list_processes(
            process_type=process_type,
            status=status
        )
