#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para los endpoints de consulta
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Optional
import logging

from app.services.scraper_service import ScraperService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["consulta"])


@router.get("/medellin")
async def consultar_medellin(placa: str = Query(..., description="Placa del vehículo")):
    """
    Consulta multas en el Portal de Movilidad de Medellín
    
    - **placa**: Placa del vehículo a consultar
    """
    try:
        logger.info(f"📥 Petición recibida - Medellín - Placa: {placa}")
        resultado = ScraperService.ejecutar_medellin(placa)
        logger.info(f"✅ Respuesta exitosa - Medellín - Placa: {placa}")
        return JSONResponse(content=resultado)
    except Exception as e:
        logger.error(f"❌ Error consultando Medellín: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Medellín: {str(e)}"
        )


@router.get("/barranquilla")
async def consultar_barranquilla(
    placa: str = Query(..., description="Placa o cédula a consultar"),
    tipo: str = Query("placa", description="Tipo de consulta: 'placa' o 'cedula'")
):
    """
    Consulta infracciones en el Portal de Movilidad de Barranquilla
    
    - **placa**: Placa del vehículo o cédula a consultar
    - **tipo**: Tipo de consulta ('placa' o 'cedula')
    """
    try:
        if tipo not in ['placa', 'cedula']:
            raise HTTPException(status_code=400, detail="Tipo debe ser 'placa' o 'cedula'")
        
        logger.info(f"📥 Petición recibida - Barranquilla - {tipo}: {placa}")
        resultado = ScraperService.ejecutar_barranquilla(placa, tipo)
        logger.info(f"✅ Respuesta exitosa - Barranquilla - {tipo}: {placa}")
        return JSONResponse(content=resultado)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error consultando Barranquilla: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Barranquilla: {str(e)}"
        )


@router.get("/itagui")
async def consultar_itagui(
    placa: str = Query(..., description="Placa o documento a consultar"),
    tipo: str = Query("placa", description="Tipo de consulta: 'placa' o 'documento'")
):
    """
    Consulta multas en el Portal de Tránsito de Itagüí
    
    - **placa**: Placa del vehículo o documento a consultar
    - **tipo**: Tipo de consulta ('placa' o 'documento')
    """
    try:
        if tipo not in ['placa', 'documento']:
            raise HTTPException(status_code=400, detail="Tipo debe ser 'placa' o 'documento'")
        
        logger.info(f"📥 Petición recibida - Itagüí - {tipo}: {placa}")
        resultado = ScraperService.ejecutar_itagui(placa, tipo)
        logger.info(f"✅ Respuesta exitosa - Itagüí - {tipo}: {placa}")
        return JSONResponse(content=resultado)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error consultando Itagüí: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Itagüí: {str(e)}"
        )


@router.get("/envigado")
async def consultar_envigado(
    placa: str = Query(..., description="Placa o documento a consultar"),
    tipo: str = Query("placa", description="Tipo de consulta: 'placa' o 'documento'")
):
    """
    Consulta multas en el Portal de Movilidad de Envigado
    
    - **placa**: Placa del vehículo o documento a consultar
    - **tipo**: Tipo de consulta ('placa' o 'documento')
    """
    try:
        if tipo not in ['placa', 'documento']:
            raise HTTPException(status_code=400, detail="Tipo debe ser 'placa' o 'documento'")
        
        logger.info(f"📥 Petición recibida - Envigado - {tipo}: {placa}")
        resultado = ScraperService.ejecutar_envigado(placa, tipo)
        logger.info(f"✅ Respuesta exitosa - Envigado - {tipo}: {placa}")
        return JSONResponse(content=resultado)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error consultando Envigado: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Envigado: {str(e)}"
        )


@router.get("/simit")
async def consultar_simit(placa: str = Query(..., description="Placa del vehículo")):
    """
    Consulta comparendos y multas en el Portal SIMIT
    
    - **placa**: Placa del vehículo a consultar
    """
    try:
        logger.info(f"📥 Petición recibida - SIMIT - Placa: {placa}")
        resultado = ScraperService.ejecutar_simit(placa)
        logger.info(f"✅ Respuesta exitosa - SIMIT - Placa: {placa}")
        return JSONResponse(content=resultado)
    except Exception as e:
        logger.error(f"❌ Error consultando SIMIT: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en SIMIT: {str(e)}"
        )

