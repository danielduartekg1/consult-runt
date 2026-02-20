#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio para llamadas a la API de Zoho CRM (Accounts, Deals, COQL, búsqueda)
"""

import json
import logging
import requests
from typing import Optional, List, Dict, Any

from app.services.zoho_config_service import ZohoConfigService, get_token_url

logger = logging.getLogger(__name__)


def _parse_json_response(resp: requests.Response, context: str = "Zoho CRM") -> dict:
    """Parsea el body como JSON o lanza ValueError con detalle si falla."""
    text = (resp.text or "").strip()
    if not text:
        raise ValueError(
            f"{context}: respuesta vacía (status={resp.status_code}). "
            "Comprueba que el módulo exista en Zoho y que la región/org sean correctos."
        )
    try:
        return resp.json()
    except json.JSONDecodeError as e:
        preview = text[:200] if len(text) > 200 else text
        raise ValueError(
            f"{context}: respuesta no es JSON válido (status={resp.status_code}). "
            f"Detalle: {e}. Body: {preview!r}"
        )

# Caché simple de access_token por org para evitar refrescar en cada request
_token_cache: Dict[str, str] = {}


def _get_crm_base_url(region: str) -> str:
    """URL base del API CRM (www.zohoapis.{region})."""
    r = (region or "com").lower()
    return f"https://www.zohoapis.{r}"


class ZohoCrmService:
    def __init__(self):
        self.config_service = ZohoConfigService()

    def _get_access_token(self, org: str, region: Optional[str] = None) -> Optional[str]:
        """Obtiene access_token (con caché en memoria por org)."""
        cache_key = org
        if cache_key in _token_cache:
            return _token_cache[cache_key]
        token = self.config_service.get_access_token(org, "crm")
        if token:
            _token_cache[cache_key] = token
        return token

    def _invalidate_token(self, org: str) -> None:
        _token_cache.pop(org, None)

    def _headers(self, org: str, region: Optional[str] = None) -> Dict[str, str]:
        token = self._get_access_token(org, region)
        if not token:
            raise ValueError(f"No hay token Zoho para org={org}. Autoriza en Configuración → Zoho CRM.")
        return {"Authorization": f"Zoho-oauthtoken {token}"}

    def _get_region(self, org: str) -> str:
        config = self.config_service.get_by_org_and_service(org, "crm")
        return (config and config.get("region")) or "com"

    # --- Accounts ---
    def get_accounts(self, org: str, limit: int = 200, offset: int = 0) -> List[Dict[str, Any]]:
        """Lista Accounts desde Zoho CRM."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/Accounts"
        params = {"page": offset // 200 + 1, "per_page": min(limit, 200)}
        resp = requests.get(url, headers=self._headers(org, region), params=params, timeout=30)
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado. Vuelve a autorizar en Configuración → Zoho CRM.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM Accounts")
        return data.get("data", [])

    def get_account_by_id(self, org: str, account_id: str) -> Optional[Dict[str, Any]]:
        """Obtiene un Account por ID."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/Accounts/{account_id}"
        resp = requests.get(url, headers=self._headers(org, region), timeout=30)
        if resp.status_code == 404:
            return None
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM Account by ID")
        return data.get("data", [{}])[0] if data.get("data") else None

    def create_account(self, org: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Crea un Account en Zoho. payload debe tener estructura { "data": [ { "Account_Name": "...", ... } ] }."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/Accounts"
        if "data" not in payload:
            payload = {"data": [payload]}
        resp = requests.post(url, headers=self._headers(org, region), json=payload, timeout=30)
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM create Account")
        # Zoho devuelve {"data": [{"code": "SUCCESS", "details": {"id": "..."}, ...}]}
        details = data.get("data", [])
        return details[0] if details else None

    def update_account(self, org: str, account_id: str, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Actualiza un Account."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/Accounts/{account_id}"
        if "data" not in payload:
            payload = {"data": [payload]}
        resp = requests.put(url, headers=self._headers(org, region), json=payload, timeout=30)
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM update Account")
        details = data.get("data", [{}])
        return details[0] if details else None

    # --- Deals ---
    def get_deals(self, org: str, limit: int = 200) -> List[Dict[str, Any]]:
        """Lista Deals desde Zoho CRM."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/Deals"
        params = {"per_page": min(limit, 200)}
        resp = requests.get(url, headers=self._headers(org, region), params=params, timeout=30)
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM Deals")
        return data.get("data", [])

    # --- COQL (consulta) ---
    def coql_query(self, org: str, query: str) -> List[Dict[str, Any]]:
        """Ejecuta una consulta COQL."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/coql"
        resp = requests.post(
            url,
            headers=self._headers(org, region),
            json={"select_query": query},
            timeout=30,
        )
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM COQL")
        return data.get("data", [])

    # --- Búsqueda y actualización por módulo (ej. Activos, RTM, SOAT, Comparendos) ---
    def search_records(
        self, org: str, module_api_name: str, criteria: str
    ) -> List[Dict[str, Any]]:
        """
        Busca registros en un módulo por criterio.
        criteria: ej. "(Name:equals:LUZ291)"
        """
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/{module_api_name}/search"
        params = {"criteria": criteria}
        full_url = f"{url}?criteria={criteria}"
        logger.info("Zoho API GET %s", full_url)
        resp = requests.get(
            url, headers=self._headers(org, region), params=params, timeout=30
        )
        logger.info("Zoho API response status=%s body_len=%s preview=%s",
                    resp.status_code, len(resp.text or ""), (resp.text or "")[:300])
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        # Zoho devuelve 204 No Content cuando la búsqueda no encuentra resultados (cuerpo vacío)
        if resp.status_code == 204:
            return []
        resp.raise_for_status()
        data = _parse_json_response(resp, f"Zoho CRM search {module_api_name}")
        return data.get("data", [])

    def update_record(
        self,
        org: str,
        module_api_name: str,
        record_id: str,
        data: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Actualiza un registro en un módulo (Activos, RTM, SOAT, etc.)."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/{module_api_name}/{record_id}"
        payload = {"data": [data]}
        logger.info("Zoho API PUT %s payload_keys=%s", url, list(data.keys()) if data else [])
        resp = requests.put(
            url, headers=self._headers(org, region), json=payload, timeout=30
        )
        logger.info("Zoho API response status=%s body_preview=%s", resp.status_code, (resp.text or "")[:200])
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM update record")
        details = data.get("data", [])
        return details[0] if details else None

    def create_record(
        self, org: str, module_api_name: str, data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Crea un registro en un módulo (RTM, SOAT, Comparendos, etc.)."""
        region = self._get_region(org)
        base = _get_crm_base_url(region)
        url = f"{base}/crm/v2/{module_api_name}"
        payload = {"data": [data]}
        logger.info("Zoho API POST %s payload_keys=%s", url, list(data.keys()) if data else [])
        resp = requests.post(
            url, headers=self._headers(org, region), json=payload, timeout=30
        )
        logger.info("Zoho API response status=%s body_preview=%s", resp.status_code, (resp.text or "")[:200])
        if resp.status_code == 401:
            self._invalidate_token(org)
            raise ValueError("Token Zoho expirado.")
        resp.raise_for_status()
        data = _parse_json_response(resp, "Zoho CRM create record")
        details = data.get("data", [{}])
        return details[0] if details else None
