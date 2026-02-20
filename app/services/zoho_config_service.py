#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio de configuración Zoho: OAuth (redirect, callback, refresh) y CRUD
"""

import os
import logging
import urllib.parse
import requests
from typing import Optional, List, Dict, Any

from app.repositories.zoho_config_repository import ZohoConfigRepository
from app.models.zoho_models import ZohoConfigCreate, ZohoConfigUpdate

logger = logging.getLogger(__name__)

# Regiones Zoho: base de accounts
ZOHO_REGIONS = {"com", "eu", "in", "au", "com.cn"}


def get_token_url(region: str) -> str:
    """URL base para OAuth (accounts.zoho.{region})."""
    r = region.lower() if region else "com"
    if r not in ZOHO_REGIONS:
        r = "com"
    return f"https://accounts.zoho.{r}"


def get_redirect_uri() -> str:
    """Redirect URI para OAuth. Debe coincidir con la configurada en Zoho."""
    uri = os.getenv("ZOHO_REDIRECT_URI") or os.getenv("REDIRECT_URI")
    if not uri:
        # Fallback para desarrollo: la API + /orgTk/callback
        base = os.getenv("API_BASE_URL", "http://localhost:8000")
        uri = f"{base.rstrip('/')}/orgTk/callback"
    return uri


class ZohoConfigService:
    def __init__(self):
        self.repo = ZohoConfigRepository()

    def get_authorization_url(
        self,
        org: str,
        service: str,
        region: str,
        client_id: str,
        client_secret: str,
        scopes: str,
    ) -> tuple[str, str]:
        """
        Crea o actualiza la config (sin refresh_token), genera la URL de autorización
        y devuelve (url, config_id) para que el callback use state=config_id.
        """
        redirect_uri = get_redirect_uri()
        data = {
            "org": org,
            "service": service,
            "region": region,
            "scopes": scopes,
            "client_id": client_id,
            "client_secret": client_secret,
            "refresh_token": None,
        }
        existing = self.repo.get_by_org_and_service(org, service)
        if existing:
            self.repo.update(existing["id"], {k: v for k, v in data.items() if v is not None})
            config_id = existing["id"]
        else:
            config_id = self.repo.create(data)

        base = get_token_url(region)
        params = {
            "scope": scopes,
            "client_id": client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "state": config_id,
            "access_type": "offline",
            "prompt": "consent",
        }
        url = f"{base}/oauth/v2/auth?" + urllib.parse.urlencode(params)
        return url, config_id

    def oauth_callback(self, code: str, state: str) -> bool:
        """
        Intercambia code por tokens y guarda refresh_token en el documento con id=state.
        """
        config = self.repo.get_by_id(state)
        if not config:
            logger.error(f"Zoho callback: config no encontrada state={state}")
            return False
        region = config.get("region") or "com"
        base = get_token_url(region)
        token_url = f"{base}/oauth/v2/token"
        redirect_uri = get_redirect_uri()
        payload = {
            "grant_type": "authorization_code",
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "redirect_uri": redirect_uri,
            "code": code,
        }
        try:
            resp = requests.post(token_url, data=payload, timeout=30)
            resp.raise_for_status()
            data = resp.json()
            refresh = data.get("refresh_token")
            if not refresh:
                logger.warning("Zoho no devolvió refresh_token en callback")
                return False
            self.repo.set_refresh_token(state, refresh)
            logger.info(f"Zoho refresh_token guardado para config id={state}")
            return True
        except Exception as e:
            logger.exception(f"Zoho callback error: {e}")
            return False

    def get_access_token(self, org: str, service: str = "crm") -> Optional[str]:
        """
        Obtiene un access_token válido usando refresh_token.
        Usado por ZohoCrmService.
        """
        config = self.repo.get_by_org_and_service(org, service)
        if not config or not config.get("refresh_token"):
            return None
        region = config.get("region") or "com"
        base = get_token_url(region)
        token_url = f"{base}/oauth/v2/token"
        payload = {
            "grant_type": "refresh_token",
            "client_id": config["client_id"],
            "client_secret": config["client_secret"],
            "refresh_token": config["refresh_token"],
        }
        try:
            resp = requests.post(token_url, data=payload, timeout=30)
            resp.raise_for_status()
            return resp.json().get("access_token")
        except Exception as e:
            logger.exception(f"Zoho refresh token error: {e}")
            return None

    def list_configs(self) -> List[Dict[str, Any]]:
        """Lista todas las configuraciones (para respuesta no exponer client_secret)."""
        configs = self.repo.list_all()
        return [
            {
                "id": c["id"],
                "org": c["org"],
                "service": c["service"],
                "region": c["region"],
                "scopes": c.get("scopes", ""),
                "client_id": c.get("client_id", ""),
                "has_refresh_token": bool(c.get("refresh_token")),
                "createdAt": c.get("createdAt"),
                "updatedAt": c.get("updatedAt"),
            }
            for c in configs
        ]

    def get_by_id(self, config_id: str) -> Optional[Dict[str, Any]]:
        c = self.repo.get_by_id(config_id)
        if not c:
            return None
        return {
            "id": c["id"],
            "org": c["org"],
            "service": c["service"],
            "region": c["region"],
            "scopes": c.get("scopes", ""),
            "client_id": c.get("client_id", ""),
            "has_refresh_token": bool(c.get("refresh_token")),
            "createdAt": c.get("createdAt"),
            "updatedAt": c.get("updatedAt"),
        }

    def get_by_org_and_service(self, org: str, service: str) -> Optional[Dict[str, Any]]:
        c = self.repo.get_by_org_and_service(org, service)
        if not c:
            return None
        return self.get_by_id(c["id"])

    def create_config(self, data: ZohoConfigCreate) -> Dict[str, Any]:
        payload = data.model_dump()
        payload["refresh_token"] = None
        config_id = self.repo.create(payload)
        return self.get_by_id(config_id)

    def update_config(self, config_id: str, data: ZohoConfigUpdate) -> Optional[Dict[str, Any]]:
        updates = data.model_dump(exclude_unset=True)
        if not updates:
            return self.get_by_id(config_id)
        self.repo.update(config_id, updates)
        return self.get_by_id(config_id)

    def delete_config(self, config_id: str) -> bool:
        return self.repo.delete(config_id)
