#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modelos Pydantic para integración Zoho CRM
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime


class ZohoConfigBase(BaseModel):
    """Base para configuración Zoho"""
    org: str = Field(..., min_length=1, description="Nombre de organización")
    service: str = Field(default="crm", description="Servicio: crm, workdrive, etc.")
    region: str = Field(default="com", description="Región: com, eu, in, au, com.cn")
    scopes: str = Field(..., description="Scopes OAuth (ej: ZohoCRM.modules.ALL)")
    client_id: str = Field(..., description="Client ID de la app Zoho")
    client_secret: str = Field(..., description="Client Secret")


class ZohoConfigCreate(ZohoConfigBase):
    """Crear configuración Zoho (sin refresh_token)"""
    pass


class ZohoConfigUpdate(BaseModel):
    """Actualizar configuración Zoho (campos opcionales)"""
    org: Optional[str] = None
    service: Optional[str] = None
    region: Optional[str] = None
    scopes: Optional[str] = None
    client_id: Optional[str] = None
    client_secret: Optional[str] = None


class ZohoConfigResponse(BaseModel):
    """Respuesta de configuración Zoho (no exponer client_secret completo)"""
    id: str
    org: str
    service: str
    region: str
    scopes: str
    client_id: str
    has_refresh_token: bool = Field(description="Si tiene refresh_token autorizado")
    createdAt: Optional[datetime] = None
    updatedAt: Optional[datetime] = None

    class Config:
        from_attributes = True


class ZohoRedirectResponse(BaseModel):
    """URL para abrir el flujo OAuth"""
    url: str


# --- Zoho Sync DTOs ---

class SyncRequestBody(BaseModel):
    """Body para sincronizar una solicitud a Zoho"""
    requestId: str = Field(..., description="ID de la solicitud/proceso")
    org: Optional[str] = Field(None, description="Organización Zoho (opcional)")


class SyncMultipleRequestsBody(BaseModel):
    """Body para sincronizar varias solicitudes"""
    requestIds: List[str] = Field(..., description="IDs de solicitudes")
    org: Optional[str] = None


class FullSyncBody(BaseModel):
    """Body para sincronización completa"""
    org: Optional[str] = None
    accountsLimit: Optional[int] = Field(100, alias="accountsLimit")
    dealsLimit: Optional[int] = Field(100, alias="dealsLimit")

    class Config:
        populate_by_name = True
