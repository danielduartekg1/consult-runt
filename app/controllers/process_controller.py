#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para endpoints de procesos masivos
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional, List
import logging

from app.services.process_service import ProcessService
from app.models.request_models import (
    UploadRuntProcessRequest,
    UploadComparendoProcessRequest,
    ProcessResponse
)
from app.models.process_models import ProcessType, ProcessStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/processes", tags=["procesos"])

process_service = ProcessService()


@router.post("/runt/upload", response_model=ProcessResponse)
async def upload_runt_process(request: UploadRuntProcessRequest):
    """
    Sube un archivo RUNT y crea un proceso masivo.
    
    - **fileName**: Nombre del archivo subido
    - **records**: Lista de registros RUNT (placa, nit, activo)
    """
    try:
        logger.info(f"📥 Subiendo proceso RUNT - Archivo: {request.fileName}, Registros: {len(request.records)}")
        
        # Validar que haya registros
        if not request.records:
            raise HTTPException(
                status_code=400,
                detail="El archivo debe contener al menos un registro"
            )
        
        # Crear proceso
        process_id = process_service.create_runt_process(
            request.fileName,
            request.records
        )
        
        # Obtener proceso creado
        process = process_service.get_process(process_id)
        
        logger.info(f"✅ Proceso RUNT creado exitosamente: {process_id}")
        
        return ProcessResponse(
            id=process['id'],
            type=ProcessType.RUNT,
            fileName=process['fileName'],
            totalRecords=process['totalRecords'],
            processedRecords=process['processedRecords'],
            pendingRecords=process['pendingRecords'],
            errorRecords=process['errorRecords'],
            status=ProcessStatus(process['status']),
            startDate=process['startDate'],
            endDate=process.get('endDate')
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error subiendo proceso RUNT: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al crear proceso RUNT: {str(e)}"
        )


@router.post("/comparendos/upload", response_model=ProcessResponse)
async def upload_comparendo_process(request: UploadComparendoProcessRequest):
    """
    Sube un archivo Comparendos y crea un proceso masivo.
    
    - **fileName**: Nombre del archivo subido
    - **records**: Lista de registros Comparendos (placa, municipalidad, activo)
    """
    try:
        logger.info(f"📥 Subiendo proceso Comparendos - Archivo: {request.fileName}, Registros: {len(request.records)}")
        
        # Validar que haya registros
        if not request.records:
            raise HTTPException(
                status_code=400,
                detail="El archivo debe contener al menos un registro"
            )
        
        # Crear proceso
        process_id = process_service.create_comparendo_process(
            request.fileName,
            request.records
        )
        
        # Obtener proceso creado
        process = process_service.get_process(process_id)
        
        logger.info(f"✅ Proceso Comparendos creado exitosamente: {process_id}")
        
        return ProcessResponse(
            id=process['id'],
            type=ProcessType.COMPARENDOS,
            fileName=process['fileName'],
            totalRecords=process['totalRecords'],
            processedRecords=process['processedRecords'],
            pendingRecords=process['pendingRecords'],
            errorRecords=process['errorRecords'],
            status=ProcessStatus(process['status']),
            startDate=process['startDate'],
            endDate=process.get('endDate')
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error subiendo proceso Comparendos: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al crear proceso Comparendos: {str(e)}"
        )


@router.get("/{process_id}", response_model=ProcessResponse)
async def get_process(process_id: str):
    """
    Obtiene un proceso por su ID.
    
    - **process_id**: ID del proceso
    """
    try:
        process = process_service.get_process(process_id)
        
        return ProcessResponse(
            id=process['id'],
            type=ProcessType(process['type']),
            fileName=process['fileName'],
            totalRecords=process['totalRecords'],
            processedRecords=process['processedRecords'],
            pendingRecords=process['pendingRecords'],
            errorRecords=process['errorRecords'],
            status=ProcessStatus(process['status']),
            startDate=process['startDate'],
            endDate=process.get('endDate'),
            zohoAccountId=process.get('zohoAccountId')
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"❌ Error obteniendo proceso {process_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al obtener proceso: {str(e)}"
        )


@router.get("", response_model=List[ProcessResponse])
async def list_processes(
    type: Optional[ProcessType] = Query(None, description="Filtrar por tipo de proceso"),
    status: Optional[ProcessStatus] = Query(None, description="Filtrar por estado")
):
    """
    Lista procesos con filtros opcionales.
    
    - **type**: Tipo de proceso (RUNT o COMPARENDOS)
    - **status**: Estado del proceso (PENDIENTE, PROCESANDO, OK, ERROR)
    """
    try:
        processes = process_service.list_processes(
            process_type=type,
            status=status
        )
        
        return [
            ProcessResponse(
                id=p['id'],
                type=ProcessType(p['type']),
                fileName=p['fileName'],
                totalRecords=p['totalRecords'],
                processedRecords=p['processedRecords'],
                pendingRecords=p['pendingRecords'],
                errorRecords=p['errorRecords'],
                status=ProcessStatus(p['status']),
                startDate=p['startDate'],
                endDate=p.get('endDate'),
                zohoAccountId=p.get('zohoAccountId')
            )
            for p in processes
        ]
        
    except Exception as e:
        logger.error(f"❌ Error listando procesos: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al listar procesos: {str(e)}"
        )
