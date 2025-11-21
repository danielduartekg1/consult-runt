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

from fastapi import FastAPI
from datetime import datetime
import logging

from app.controllers import router

# Configurar logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Crear aplicación FastAPI
app = FastAPI(
    title="API de Consulta de Multas y Comparendos",
    description="API para consultar multas y comparendos en diferentes portales de movilidad",
    version="1.0.0"
)

# Incluir routers
app.include_router(router)


@app.get("/")
async def root():
    """Endpoint raíz con información de la API"""
    return {
        "mensaje": "API de Consulta de Multas y Comparendos",
        "version": "1.0.0",
        "endpoints": {
            "medellin": "/api/v1/medellin?placa={placa}",
            "barranquilla": "/api/v1/barranquilla?placa={placa}&tipo=placa",
            "itagui": "/api/v1/itagui?placa={placa}&tipo=placa",
            "envigado": "/api/v1/envigado?placa={placa}&tipo=placa",
            "simit": "/api/v1/simit?placa={placa}"
        }
    }


@app.get("/health")
async def health_check():
    """Endpoint de salud para verificar que la API está funcionando"""
    return {
        "status": "ok",
        "timestamp": datetime.now().isoformat()
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
