#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API REST para consulta de multas y comparendos
==============================================

API FastAPI que expone endpoints para consultar multas y comparendos
en diferentes portales de movilidad de Colombia.

Autor: Benjamin Montes
Fecha: Enero 2025
"""

from dotenv import load_dotenv
load_dotenv()

import asyncio
import threading
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import logging

from app.controllers import (
    consulta_router,
    process_router,
    batch_router,
    auth_router,
    user_router,
    runt_records_router,
    comparendo_records_router,
    zoho_config_router,
    zoho_sync_router,
)

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Arranca solo el relay de eventos WebSocket (no el worker).
    El worker se inicia en el primer POST /start o POST .../restart (lazy)
    para que Cloud Run marque la revisión como ready antes y no falle por timeout.
    """
    from app.worker import get_event_queue
    from app.websocket.connection_manager import ws_manager
    from app.websocket.event_relay import run_event_relay_thread

    loop = asyncio.get_running_loop()
    pending_queue = asyncio.Queue()
    relay_thread = threading.Thread(
        target=run_event_relay_thread,
        args=(get_event_queue, loop, pending_queue),
        daemon=True,
    )
    relay_thread.start()
    logger.info("Event relay thread started (worker will start on first use)")

    async def consume_pending_and_broadcast():
        while True:
            try:
                process_id, payload = await pending_queue.get()
                await ws_manager.broadcast(process_id, payload)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.exception("Error en broadcast WebSocket: %s", e)

    asyncio.create_task(consume_pending_and_broadcast())
    yield


# Crear aplicación FastAPI
app = FastAPI(
    title="API de Consulta de Multas y Comparendos",
    description="API para consultar multas y comparendos en diferentes portales de movilidad",
    version="1.0.0",
    lifespan=lifespan,
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:4200",
        "http://127.0.0.1:4200",
        "https://front-cosult-api-809652950291.us-central1.run.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir routers (batch antes que process para que /processes/{id}/cancel, etc. matcheen antes que /processes/{id})
app.include_router(auth_router)      # Endpoints de autenticación
app.include_router(user_router)       # Endpoints de usuarios
app.include_router(consulta_router)   # Endpoints de consulta individual
app.include_router(batch_router)      # Procesamiento batch: /processes/{id}/cancel, /start, /status, etc.
app.include_router(process_router)    # Procesos masivos: upload, list, get
app.include_router(runt_records_router)  # Endpoints de registros RUNT procesados
app.include_router(comparendo_records_router)  # Endpoints de registros de Comparendos procesados
app.include_router(zoho_config_router)         # Configuración Zoho OAuth (/orgTk)
app.include_router(zoho_sync_router)           # Sync RUNT/Comparendos → Zoho (/zoho-sync)


@app.get("/")
async def root():
    """Endpoint raíz con información de la API"""
    return {
        "mensaje": "API de Consulta de Multas y Comparendos",
        "version": "1.0.0",
        "endpoints": {
            "documentacion": "/docs",
            "autenticacion": "/api/v1/auth",
            "usuarios": "/api/v1/users",
            "consultas": "/api/v1/runt, /api/v1/simit, etc.",
            "procesos": "/api/v1/processes"
        }
    }


@app.get("/health")
async def health_check():
    """Endpoint de health check para monitoreo"""
    try:
        # Verificar conexión a Firestore
        from app.database import get_firestore_client
        db = get_firestore_client()
        
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


if __name__ == "__main__":
    import os
    import uvicorn

    port = int(os.getenv("PORT", "8080"))

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        reload=False,
    )
