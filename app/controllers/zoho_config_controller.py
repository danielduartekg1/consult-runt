#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Controlador para configuración Zoho (OAuth y CRUD) - prefijo /orgTk
"""

from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import HTMLResponse
import logging

from app.services.zoho_config_service import ZohoConfigService
from app.models.zoho_models import ZohoConfigCreate, ZohoConfigUpdate, ZohoConfigResponse, ZohoRedirectResponse
from app.middleware.auth_middleware import get_current_active_user, require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/orgTk", tags=["zoho-config"])

@router.get("", response_model=list)
async def list_configs(current_user: dict = Depends(require_admin)):
    """Lista todas las configuraciones Zoho (admin)."""
    return ZohoConfigService().list_configs()


@router.get("/search")
async def search_config(
    org: str = Query(...),
    service: str = Query("crm"),
    current_user: dict = Depends(require_admin),
):
    """Busca por org y service (admin)."""
    svc = ZohoConfigService()
    config = svc.get_by_org_and_service(org, service)
    if not config:
        raise HTTPException(status_code=404, detail="Configuración no encontrada")
    return config


@router.get("/redirect", response_model=ZohoRedirectResponse)
async def get_redirect_url(
    org: str = Query(...),
    service: str = Query("crm"),
    region: str = Query("com"),
    client_id: str = Query(...),
    client_secret: str = Query(...),
    scopes: str = Query(...),
    current_user: dict = Depends(require_admin),
):
    """Devuelve la URL para abrir el flujo OAuth en popup (admin)."""
    url, _ = ZohoConfigService().get_authorization_url(
        org=org, service=service, region=region,
        client_id=client_id, client_secret=client_secret, scopes=scopes,
    )
    return ZohoRedirectResponse(url=url)


@router.get("/callback", response_class=HTMLResponse)
async def oauth_callback(
    code: str = Query(...),
    state: str = Query(...),
):
    """
    Callback OAuth (público). Zoho redirige aquí. Intercambia code por tokens,
    guarda refresh_token y devuelve HTML que hace postMessage al opener y cierra el popup.
    """
    ok = ZohoConfigService().oauth_callback(code=code, state=state)
    if not ok:
        html = """
        <!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
        <p>Error al autorizar con Zoho. Cierra esta ventana.</p>
        <script>
          if (window.opener) window.opener.postMessage({ type: 'zoho-callback', success: false }, '*');
          setTimeout(function(){ window.close(); }, 2000);
        </script></body></html>
        """
        return HTMLResponse(content=html, status_code=400)
    html = """
    <!DOCTYPE html><html><head><meta charset="utf-8"></head><body>
    <p>Autorización correcta. Cerrando...</p>
    <script>
      if (window.opener) window.opener.postMessage({ type: 'zoho-callback', success: true }, '*');
      window.close();
    </script></body></html>
    """
    return HTMLResponse(content=html)


@router.get("/{config_id}")
async def get_config(config_id: str, current_user: dict = Depends(require_admin)):
    """Obtiene una configuración por ID (admin)."""
    config = ZohoConfigService().get_by_id(config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Configuración no encontrada")
    return config


@router.post("", status_code=201)
async def create_config(
    data: ZohoConfigCreate,
    current_user: dict = Depends(require_admin),
):
    """Crea una configuración Zoho (admin)."""
    return ZohoConfigService().create_config(data)


@router.put("/{config_id}")
async def update_config(
    config_id: str,
    data: ZohoConfigUpdate,
    current_user: dict = Depends(require_admin),
):
    """Actualiza una configuración (admin)."""
    config = ZohoConfigService().update_config(config_id, data)
    if not config:
        raise HTTPException(status_code=404, detail="Configuración no encontrada")
    return config


@router.delete("/{config_id}", status_code=204)
async def delete_config(config_id: str, current_user: dict = Depends(require_admin)):
    """Elimina una configuración (admin)."""
    ZohoConfigService().delete_config(config_id)
    return None
