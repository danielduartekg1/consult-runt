#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para sincronización con Zoho CRM (RUNT → Activos, Comparendos → Comparendos).
"""

from fastapi import APIRouter, HTTPException, Query, Depends
import logging

from app.services.zoho_sync_service import ZohoSyncService
from app.middleware.auth_middleware import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/zoho-sync", tags=["zoho-sync"])


@router.post("/sync-runt-process/{process_id}")
async def sync_runt_process(
    process_id: str,
    org: str = Query(None),
    placa: str = Query(None, description="Si se envía, solo se sincroniza este registro (por placa); si no, todo el proceso."),
    current_user: dict = Depends(require_admin),
):
    """Sincroniza un proceso RUNT a Zoho: busca Activo por Name=placa, actualiza Activos con datos RUNT. (Admin)."""
    try:
        return ZohoSyncService().sync_runt_process(process_id, org, placa=placa)
    except ValueError as e:
        msg = str(e)
        logger.warning("sync_runt_process %s: %s", process_id, msg)
        if "no encontrado" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)


@router.post("/sync-comparendos-process/{process_id}")
async def sync_comparendos_process(
    process_id: str,
    org: str = Query(None),
    current_user: dict = Depends(require_admin),
):
    """Sincroniza un proceso Comparendos a Zoho: busca Activo por Name=placa, crea registros en Comparendos. (Admin)."""
    try:
        return ZohoSyncService().sync_comparendos_process(process_id, org)
    except ValueError as e:
        msg = str(e)
        logger.warning("sync_comparendos_process %s: %s", process_id, msg)
        if "no encontrado" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
