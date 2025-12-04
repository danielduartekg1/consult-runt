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
from app.scrapers import CaptchaError, NitPlacaMismatchError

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
async def consultar_barranquilla(placa: str = Query(..., description="Placa del vehículo")):
    """
    Consulta infracciones en el Portal de Movilidad de Barranquilla
    
    - **placa**: Placa del vehículo a consultar
    """
    try:
        logger.info(f"📥 Petición recibida - Barranquilla - Placa: {placa}")
        resultado = ScraperService.ejecutar_barranquilla(placa)
        logger.info(f"✅ Respuesta exitosa - Barranquilla - Placa: {placa}")
        return JSONResponse(content=resultado)
    except Exception as e:
        logger.error(f"❌ Error consultando Barranquilla: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Barranquilla: {str(e)}"
        )


@router.get("/itagui")
async def consultar_itagui(placa: str = Query(..., description="Placa del vehículo")):
    """
    Consulta multas en el Portal de Tránsito de Itagüí
    
    - **placa**: Placa del vehículo a consultar
    """
    try:
        logger.info(f"📥 Petición recibida - Itagüí - Placa: {placa}")
        resultado = ScraperService.ejecutar_itagui(placa)
        logger.info(f"✅ Respuesta exitosa - Itagüí - Placa: {placa}")
        return JSONResponse(content=resultado)
    except Exception as e:
        logger.error(f"❌ Error consultando Itagüí: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en Itagüí: {str(e)}"
        )


@router.get("/envigado")
async def consultar_envigado(placa: str = Query(..., description="Placa del vehículo")):
    """
    Consulta multas en el Portal de Movilidad de Envigado
    
    - **placa**: Placa del vehículo a consultar
    """
    try:
        logger.info(f"📥 Petición recibida - Envigado - Placa: {placa}")
        resultado = ScraperService.ejecutar_envigado(placa)
        logger.info(f"✅ Respuesta exitosa - Envigado - Placa: {placa}")
        return JSONResponse(content=resultado)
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


@router.get("/runt")
async def consultar_runt(
    placa: str = Query(..., description="Placa del vehículo"),
    nit: str = Query(..., description="NIT del propietario")
):
    """
    Consulta información del vehículo en el Portal RUNT
    
    - **placa**: Placa del vehículo a consultar
    - **nit**: NIT del propietario del vehículo
    """
    try:
        logger.info(f"📥 Petición recibida - RUNT - Placa: {placa}, NIT: {nit}")
        resultado = ScraperService.ejecutar_runt(placa, nit)
        logger.info(f"✅ Respuesta exitosa - RUNT - Placa: {placa}, NIT: {nit}")
        return JSONResponse(content=resultado)
    except CaptchaError as e:
        logger.error(f"❌ Error de captcha en RUNT: {e}")
        raise HTTPException(
            status_code=422,
            detail={
                "error": "captcha_error",
                "message": str(e),
                "description": "No se pudo resolver el captcha después de múltiples intentos. Por favor, intente nuevamente."
            }
        )
    except NitPlacaMismatchError as e:
        logger.error(f"❌ Error de NIT/placa no coincidente en RUNT: {e}")
        raise HTTPException(
            status_code=422,
            detail={
                "error": "nit_placa_mismatch",
                "message": str(e),
                "description": "Los datos registrados no corresponden con los propietarios activos para el vehículo consultado. Verifique que el NIT y la placa sean correctos."
            }
        )
    except Exception as e:
        logger.error(f"❌ Error consultando RUNT: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al consultar en RUNT: {str(e)}"
        )

