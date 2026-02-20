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

from contextlib import asynccontextmanager
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
import logging

from app.startup import ensure_default_admin_if_no_users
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
    """Ejecuta tareas al arrancar y al cerrar la aplicación."""
    # Arranque: crear usuario admin por defecto si no existe ningún usuario
    ensure_default_admin_if_no_users()
    yield
    # Cierre (opcional): limpieza si hiciera falta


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

# Incluir routers
app.include_router(auth_router)      # Endpoints de autenticación
app.include_router(user_router)       # Endpoints de usuarios
app.include_router(consulta_router)   # Endpoints de consulta individual
app.include_router(process_router)    # Endpoints de procesos masivos
app.include_router(batch_router)     # Endpoints de procesamiento batch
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
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
