#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para endpoints de procesamiento batch
"""

from fastapi import APIRouter, HTTPException, Query, BackgroundTasks, Body, WebSocket, WebSocketDisconnect  # Body para PUT body
from fastapi.responses import JSONResponse
from typing import Optional, List, Dict, Any
import logging

from app.services.batch_processor_service import BatchProcessorService
from app.services.process_service import ProcessService
from app.repositories import RecordRepository
from app.models.request_models import ProcessResponse, RecordResponse
from app.models.process_models import ProcessStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/processes", tags=["batch"])

batch_processor = BatchProcessorService()
process_service = ProcessService()
record_repo = RecordRepository()


@router.post("/{process_id}/start", response_model=ProcessResponse)
async def start_process(
    process_id: str,
    background_tasks: BackgroundTasks
):
    """
    Inicia el procesamiento de un proceso masivo en segundo plano.
    
    El procesamiento se ejecuta de forma asíncrona y no bloquea la respuesta.
    Puedes consultar el estado del proceso usando el endpoint /status.
    
    - **process_id**: ID del proceso a procesar
    """
    logger.info(f"📥 POST /api/v1/processes/{process_id}/start recibido")
    try:
        logger.info(f"🚀 Iniciando procesamiento para proceso: {process_id}")
        
        # Validar y preparar el proceso
        process = await batch_processor.start_process(process_id)
        
        # Encolar en worker (arranque lazy en primer uso) o fallback a BackgroundTasks
        from app.worker import start_scraper_worker, enqueue_full_process
        start_scraper_worker()
        if enqueue_full_process(process_id):
            logger.info(f"✅ Procesamiento encolado en worker para proceso: {process_id}")
        else:
            background_tasks.add_task(
                batch_processor.process_records_background,
                process_id
            )
            logger.info(f"✅ Procesamiento iniciado en segundo plano (fallback) para proceso: {process_id}")
        
        return ProcessResponse(
            id=process['id'],
            type=process['type'],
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
            status_code=400,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"❌ Error iniciando proceso {process_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al iniciar procesamiento: {str(e)}"
        )


@router.post("/{process_id}/cancel", response_model=ProcessResponse)
async def cancel_process(process_id: str):
    """
    Cancela un proceso masivo marcándolo con estado CANCELADO.
    
    El procesamiento en segundo plano dejará de avanzar en cuanto detecte
    el nuevo estado.
    """
    try:
        logger.info(f"🛑 Solicitando cancelación para proceso: {process_id}")
        process = batch_processor.cancel_process(process_id)
        
        return ProcessResponse(
            id=process['id'],
            type=process['type'],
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
        msg = str(e)
        # "Proceso X no encontrado" -> 404; resto (estado no cancelable, etc.) -> 400
        if "no encontrado" in msg.lower():
            raise HTTPException(status_code=404, detail=msg)
        raise HTTPException(status_code=400, detail=msg)
    except Exception as e:
        logger.error(f"❌ Error cancelando proceso {process_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al cancelar proceso: {str(e)}"
        )


@router.websocket("/{process_id}/ws")
async def process_websocket(websocket: WebSocket, process_id: str):
    """
    WebSocket para recibir actualizaciones en tiempo real del proceso y sus registros.
    Conectar cuando se está viendo un proceso en curso; evita polling.
    """
    from app.websocket.connection_manager import ws_manager
    await ws_manager.connect(process_id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(process_id, websocket)


@router.get("/{process_id}/status", response_model=ProcessResponse)
async def get_process_status(process_id: str):
    """
    Obtiene el estado actual de un proceso.
    
    - **process_id**: ID del proceso
    """
    try:
        process = process_service.get_process(process_id)
        
        return ProcessResponse(
            id=process['id'],
            type=process['type'],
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
        logger.error(f"❌ Error obteniendo estado del proceso {process_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al obtener estado: {str(e)}"
        )


@router.get("/{process_id}/records", response_model=List[RecordResponse])
async def get_process_records(
    process_id: str,
    status: Optional[ProcessStatus] = Query(None, description="Filtrar por estado"),
    limit: Optional[int] = Query(50, description="Límite de resultados"),
    offset: int = Query(0, description="Offset para paginación")
):
    """
    Obtiene los registros de un proceso con paginación.
    
    - **process_id**: ID del proceso
    - **status**: Filtrar por estado (opcional)
    - **limit**: Límite de resultados (default: 50)
    - **offset**: Offset para paginación (default: 0)
    """
    try:
        # Verificar que el proceso existe
        process = process_service.get_process(process_id)
        
        # Obtener registros
        records = record_repo.get_records(
            process_id,
            status=status,
            limit=limit,
            offset=offset
        )
        
        return [
            RecordResponse(
                id=r['id'],
                row=r['row'],
                placa=r['placa'],
                nit=r.get('nit'),
                municipalidad=r.get('municipalidad'),
                activo=r['activo'],
                status=ProcessStatus(r['status']),
                errorMessage=r.get('errorMessage'),
                processedAt=r.get('processedAt'),
                rawResponse=r.get('rawResponse')
            )
            for r in records
        ]
        
    except ValueError as e:
        raise HTTPException(
            status_code=404,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"❌ Error obteniendo registros del proceso {process_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al obtener registros: {str(e)}"
        )


@router.put("/{process_id}/records/{record_id}", response_model=Dict[str, Any])
async def update_record(
    process_id: str,
    record_id: str,
    updates: Dict[str, Any] = Body(..., description="Campos a actualizar: placa, nit, municipalidad")
):
    """
    Actualiza un registro individual de un proceso (persiste en Firestore).
    
    - **process_id**: ID del proceso
    - **record_id**: ID del registro
    - **updates**: Body JSON con campos a actualizar (placa, nit, municipalidad)
    """
    try:
        if not updates:
            raise HTTPException(status_code=400, detail="El body no puede estar vacío")
        # Verificar que el proceso existe
        process = process_service.get_process(process_id)
        if not process:
            raise HTTPException(status_code=404, detail="Proceso no encontrado")
        
        # Verificar que el registro existe
        record = record_repo.get_record(process_id, record_id)
        if not record:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        
        # Normalizar NIT si está presente
        if 'nit' in updates and updates['nit'] is not None:
            updates['nit'] = ''.join(filter(str.isdigit, str(updates['nit'])))
        
        # Normalizar placa si está presente
        if 'placa' in updates and updates['placa']:
            updates['placa'] = str(updates['placa']).upper().strip()
        
        # Persistir en Firestore
        record_repo.update_record(process_id, record_id, updates)
        logger.info("✅ Registro actualizado en Firestore: proceso=%s registro=%s campos=%s", process_id, record_id, list(updates.keys()))
        
        # Obtener el registro actualizado
        updated_record = record_repo.get_record(process_id, record_id)
        
        return {
            "success": True,
            "record": updated_record
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error actualizando registro {record_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al actualizar registro: {str(e)}"
        )


@router.post("/{process_id}/records/{record_id}/restart", response_model=Dict[str, Any])
async def restart_record(
    process_id: str,
    record_id: str,
    background_tasks: BackgroundTasks
):
    """
    Reinicia el procesamiento de un registro individual.
    Cambia el estado del registro a PENDIENTE y lo marca para reprocesamiento.
    
    - **process_id**: ID del proceso
    - **record_id**: ID del registro
    """
    logger.info(f"📥 POST reinicio de registro recibido: proceso={process_id}, registro={record_id}")
    try:
        # Verificar que el proceso existe
        process = process_service.get_process(process_id)
        if not process:
            raise HTTPException(status_code=404, detail="Proceso no encontrado")
        
        # Verificar que el registro existe
        record = record_repo.get_record(process_id, record_id)
        if not record:
            raise HTTPException(status_code=404, detail="Registro no encontrado")
        
        # Resetear el registro a PENDIENTE
        record_repo.update_record(
            process_id,
            record_id,
            {
                'status': ProcessStatus.PENDIENTE.value,
                'errorMessage': None,
                'processedAt': None
            }
        )
        logger.info(f"✅ Registro {record_id} reseteado a PENDIENTE (proceso {process_id})")
        
        # Flujo independiente: cola de 1 registro (worker arranque lazy o fallback BackgroundTasks)
        if process.get('status') in [ProcessStatus.OK.value, ProcessStatus.ERROR.value, ProcessStatus.CANCELADO.value, ProcessStatus.PENDIENTE.value]:
            batch_processor.enqueue_process_pending_only(process_id)
            from app.worker import start_scraper_worker, enqueue_single_record
            start_scraper_worker()
            if enqueue_single_record(process_id, record_id):
                logger.info(f"🔄 Registro {record_id} encolado en worker (proceso {process_id})")
            else:
                background_tasks.add_task(batch_processor.process_single_record_background, process_id, record_id)
                logger.info(f"🔄 Registro {record_id} en segundo plano (fallback) para proceso {process_id}")
        else:
            logger.info(f"ℹ️ Proceso {process_id} en estado {process.get('status')}; no se encola ejecución (ya en curso)")
        
        return {
            "success": True,
            "message": "Registro reiniciado correctamente"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error reiniciando registro {record_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al reiniciar registro: {str(e)}"
        )
