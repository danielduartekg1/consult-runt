#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para listar registros de Comparendos a través de todos los procesos.
"""

from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional, Dict, Any
import logging

from app.repositories import RecordRepository
from app.models.process_models import ProcessStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/comparendos", tags=["comparendo-records"])

record_repo = RecordRepository()


@router.get("/records/processed", response_model=List[Dict[str, Any]])
async def list_processed_comparendo_records(
    limit: int = Query(500, ge=1, le=5000, description="Límite de registros a retornar")
):
    """
    Retorna todos los registros de Comparendos procesados correctamente (status OK) en todos los procesos.
    """
    try:
        records = record_repo.list_processed_comparendo_records(limit=limit)
        return records
    except Exception as e:
        logger.error(f"❌ Error listando registros de Comparendos procesados: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al listar registros de Comparendos procesados: {str(e)}"
        )


@router.get("/records", response_model=List[Dict[str, Any]])
async def list_comparendo_records(
    status: Optional[ProcessStatus] = Query(None, description="Filtrar por estado (opcional)"),
    limit: int = Query(500, ge=1, le=5000, description="Límite de registros a retornar"),
    max_processes: int = Query(200, ge=1, le=2000, description="Máximo de procesos de Comparendos a inspeccionar")
):
    """
    Retorna registros de Comparendos de todos los procesos, opcionalmente filtrados por estado.
    """
    try:
        records = record_repo.list_comparendo_records(status=status, limit=limit, max_processes=max_processes)
        return records
    except Exception as e:
        logger.error(f"❌ Error listando registros de Comparendos: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al listar registros de Comparendos: {str(e)}"
        )
