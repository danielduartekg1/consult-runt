#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Servicio de sincronización con Zoho CRM: RUNT → Activos/RTM/SOAT, Comparendos → módulo Comparendos.
El Activo se busca en Zoho por el campo Name (placa).
"""

import logging
import re
from datetime import datetime
from typing import Optional, List, Dict, Any

from app.services.zoho_crm_service import ZohoCrmService
from app.services.zoho_config_service import ZohoConfigService
from app.repositories.process_repository import ProcessRepository
from app.repositories.record_repository import RecordRepository
from app.models.process_models import ProcessType

logger = logging.getLogger(__name__)

# Módulos Zoho CRM (nombres API en tu org)
MODULO_ACTIVOS = "Activos"
MODULO_RTM = "RTM"
MODULO_SOAT = "SOAT"
MODULO_COMPARENDOS = "Comparendos"

# Municipalidades válidas para comparendos (minúsculas). Se consultan portales específicos + SIMIT.
MUNICIPALIDADES_VALIDAS = {"medellin", "barranquilla", "itagui", "envigado"}


def _to_number(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        if isinstance(val, (int, float)):
            return float(val)
        s = str(val).strip().replace(",", ".")
        return float(re.sub(r"[^\d.-]", "", s)) if s else None
    except (ValueError, TypeError):
        return None


def _to_zoho_date(val: Any) -> Optional[str]:
    """Convierte valor a fecha en formato yyyy-MM-dd para campos date de Zoho. Devuelve None si no es válido."""
    if val is None or (isinstance(val, str) and not val.strip()):
        return None
    s = str(val).strip()
    if not s:
        return None
    # Intentar parsear formatos comunes (dd/MM/yyyy, yyyy-MM-dd, etc.)
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y"):
        try:
            dt = datetime.strptime(s[:10], fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue
    # Solo dígitos y guiones/slash: extraer año-mes-día
    parts = re.split(r"[/\-.]", s)
    if len(parts) >= 3:
        try:
            y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
            if len(parts[0]) == 2:
                y, m, d = int(parts[2]), int(parts[1]), int(parts[0])
                if y < 100:
                    y += 2000 if y < 50 else 1900
            if 1 <= m <= 12 and 1 <= d <= 31 and 1900 <= y <= 2100:
                return f"{y:04d}-{m:02d}-{d:02d}"
        except (ValueError, IndexError):
            pass
    return None


def _map_runt_datos_to_activos(d: Dict[str, Any]) -> Dict[str, Any]:
    """Mapea datos_vehiculo (RUNT) a campos del módulo Activos en Zoho (según Deluge)."""
    campos = {}
    if d.get("cilindraje") is not None and str(d.get("cilindraje", "")).strip():
        n = _to_number(d.get("cilindraje"))
        if n is not None and n == int(n):
            campos["Cilindraje"] = int(n)
    if d.get("ciudad_matricula") is not None:
        campos["Autoridad_de_transito"] = str(d["ciudad_matricula"]).strip()
    if d.get("clase") is not None:
        campos["Clase"] = str(d["clase"]).strip()
    if d.get("color") is not None:
        campos["Color"] = str(d["color"]).strip()
    fecha_mat = _to_zoho_date(d.get("fecha_matricula_inicial"))
    if fecha_mat:
        campos["Fecha_matricula_inicial"] = fecha_mat
    if d.get("licencia_transito") is not None:
        campos["Licencia_de_Transito"] = str(d["licencia_transito"]).strip()
    if d.get("linea_referencia") is not None:
        campos["Referencia_Linea"] = str(d["linea_referencia"]).strip()
    if d.get("marca") is not None:
        campos["Marca"] = str(d["marca"]).strip()
    n_modelo = _to_number(d.get("modelo"))
    if n_modelo is not None:
        campos["Modelo_a_o"] = int(n_modelo)
    if d.get("numero_chasis") is not None:
        campos["No_Chasis"] = str(d["numero_chasis"]).strip()
    if d.get("numero_motor") is not None:
        campos["No_Motor"] = str(d["numero_motor"]).strip()
    n_puertas = _to_number(d.get("numero_puertas"))
    if n_puertas is not None:
        campos["No_Puertas"] = int(n_puertas)
    if d.get("numero_serie") is not None:
        campos["No_Serie"] = str(d["numero_serie"]).strip()
    if d.get("numero_unico_identificacion") is not None:
        campos["Numero_unico_de_identificacion"] = str(d["numero_unico_identificacion"]).strip()
    if d.get("numero_vin") is not None:
        campos["No_VIN"] = str(d["numero_vin"]).strip()
    if d.get("placa") is not None:
        campos["Placa_RUNT"] = str(d["placa"]).strip()
    if d.get("tarjeta_registro") is not None:
        campos["Tarjeta_de_registro"] = str(d["tarjeta_registro"]).strip()
    if d.get("tipo_carroceria") is not None:
        campos["Tipo_Carrocer_a"] = str(d["tipo_carroceria"]).strip()
    if d.get("tipo_combustible") is not None:
        campos["Tipo_de_Combustible"] = str(d["tipo_combustible"]).strip()
    if d.get("tipo_maquinaria") is not None:
        campos["Tipo_Maquinaria"] = str(d["tipo_maquinaria"]).strip()
    if d.get("tipo_servicio") is not None:
        campos["Tipo_de_Servicio"] = str(d["tipo_servicio"]).strip()
    if d.get("tipo_traccion") is not None:
        campos["Tipo_Tracci_n"] = str(d["tipo_traccion"]).strip()
    if d.get("tipo_transmision") is not None:
        campos["Tipo_de_transmisi_n"] = str(d["tipo_transmision"]).strip()
    if d.get("estado_vehiculo") is not None:
        campos["Estado_Veh_RUNT"] = str(d["estado_vehiculo"]).strip()
    return campos


def _map_soat_to_zoho(s: Dict[str, Any], activo_id: str) -> Dict[str, Any]:
    """Mapea datos SOAT del RUNT a campos del módulo SOAT en Zoho. Lookup: Activo_asociado. Name = N. Póliza SOAT."""
    name = (s.get("numero_poliza") or "").strip() or f"SOAT-{activo_id}"
    payload = {"Activo_asociado": {"id": activo_id}, "Name": name}
    fecha_ini = _to_zoho_date(s.get("fecha_inicio_vigencia"))
    if fecha_ini:
        payload["Fecha_inicio_de_vigencia_Soat"] = fecha_ini
    fecha_fin = _to_zoho_date(s.get("fecha_fin_vigencia"))
    if fecha_fin:
        payload["Fecha_fin_de_vigencia_Soat"] = fecha_fin
    if s.get("entidad_expide_soat") is not None:
        payload["Entidad_Expide_SOAT"] = str(s["entidad_expide_soat"]).strip()
    if s.get("codigo_tarifa") is not None:
        payload["C_digo_tarifa"] = str(s["codigo_tarifa"]).strip()
    return payload


def _map_rtm_to_zoho(r: Dict[str, Any], activo_id: str) -> Dict[str, Any]:
    """Mapea datos RTM del RUNT a campos del módulo RTM en Zoho. Lookup: Activo_asociado. Name = No. certificado RTM."""
    name = (r.get("nro_certificado") or "").strip() or f"RTM-{activo_id}"
    payload = {"Activo_asociado": {"id": activo_id}, "Name": name}
    if r.get("tipo_revision") is not None:
        payload["Tipo_de_servicio"] = str(r["tipo_revision"]).strip()
    fecha_ini_rtm = _to_zoho_date(r.get("fecha_expedicion"))
    if fecha_ini_rtm:
        payload["Fecha_inicio_RTM"] = fecha_ini_rtm
    fecha_venc_rtm = _to_zoho_date(r.get("fecha_vigencia"))
    if fecha_venc_rtm:
        payload["Fecha_vencimiento_RTM"] = fecha_venc_rtm
    if r.get("cda_expide_rtm") is not None:
        payload["CDA_proveedor"] = str(r["cda_expide_rtm"]).strip()
    return payload


class ZohoSyncService:
    def __init__(self):
        self.crm = ZohoCrmService()
        self.process_repo = ProcessRepository()
        self.record_repo = RecordRepository()

    def _default_org(self, org: Optional[str]) -> str:
        if org:
            return org
        configs = ZohoConfigService().list_configs()
        crm_configs = [c for c in configs if c.get("service") == "crm" and c.get("has_refresh_token")]
        if not crm_configs:
            raise ValueError("No hay configuración Zoho CRM autorizada. Configura en Configuración → Zoho CRM.")
        return crm_configs[0]["org"]

    def _find_activo_id_by_name(self, org: str, placa: str) -> Optional[str]:
        """Busca en Zoho módulo Activos por Name = placa y devuelve el id del primer registro."""
        criteria = f"(Name:equals:{placa.strip()})"
        records = self.crm.search_records(org, MODULO_ACTIVOS, criteria)
        if not records:
            return None
        return records[0].get("id")

    def _find_record_by_activo(
        self, org: str, module_api_name: str, activo_id: str, lookup_field: str = "Activo_asociado"
    ) -> Optional[str]:
        """Busca en Zoho un registro del módulo vinculado al Activo por lookup; devuelve el id del primero o None.
        SOAT y RTM usan Activo_asociado como nombre de API del lookup."""
        try:
            criteria = f"({lookup_field}:equals:{activo_id})"
            records = self.crm.search_records(org, module_api_name, criteria)
            if not records:
                return None
            return records[0].get("id")
        except Exception as e:
            logger.warning("Búsqueda por %s en %s falló (se creará registro nuevo): %s", lookup_field, module_api_name, e)
            return None

    def sync_runt_process(
        self, process_id: str, org: Optional[str] = None, placa: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Sincroniza un proceso RUNT a Zoho usando solo los datos del registro guardado.
        Por cada registro OK: busca Activo por Name=placa, toma datos_vehiculo de rawResponse
        del registro y actualiza el módulo Activos en Zoho.
        Si se pasa placa, solo se procesa ese registro; si no, todo el proceso.
        """
        org = self._default_org(org)
        process = self.process_repo.get_process(process_id)
        if not process:
            raise ValueError(f"Proceso {process_id} no encontrado")
        if process.get("type") != ProcessType.RUNT.value:
            raise ValueError("El proceso no es de tipo RUNT")

        records = self.record_repo.get_records(process_id)
        ok_records = [r for r in records if r.get("status") == "OK"]
        if placa and placa.strip():
            placa_ok = placa.strip().upper()
            ok_records = [r for r in ok_records if (r.get("placa") or "").strip().upper() == placa_ok]
        results = []
        errors = []

        for rec in ok_records:
            placa = (rec.get("placa") or "").strip()
            nit = (rec.get("nit") or "").strip()
            if not placa:
                errors.append({"row": rec.get("row"), "placa": placa, "error": "La placa es obligatoria"})
                continue
            if not nit:
                errors.append({"row": rec.get("row"), "placa": placa, "error": "El NIT es obligatorio"})
                continue

            activo_id = self._find_activo_id_by_name(org, placa)
            if not activo_id:
                errors.append({"row": rec.get("row"), "placa": placa, "error": f"No se encontró Activo en Zoho con Name={placa}"})
                continue

            # Usar solo los datos del registro (rawResponse con misma estructura que la API)
            raw = rec.get("rawResponse") or {}
            datos = raw.get("datos_vehiculo") if isinstance(raw.get("datos_vehiculo"), dict) else None
            if not datos:
                errors.append({
                    "row": rec.get("row"),
                    "placa": placa,
                    "error": "No hay datos RUNT en el registro. Procese el registro primero (estado OK) para poder sincronizar."
                })
                continue

            campos = _map_runt_datos_to_activos(datos)
            if not campos:
                errors.append({"row": rec.get("row"), "placa": placa, "error": "No hay datos para actualizar"})
                continue
            try:
                self.crm.update_record(org, MODULO_ACTIVOS, activo_id, campos)
                results.append({"row": rec.get("row"), "placa": placa, "activo_id": activo_id})
            except Exception as e:
                errors.append({"row": rec.get("row"), "placa": placa, "error": str(e)})
                continue

            # SOAT: crear o actualizar registro en módulo SOAT (lookup Activo)
            soat = datos.get("soat") if isinstance(datos.get("soat"), dict) else None
            if soat:
                try:
                    soat_payload = _map_soat_to_zoho(soat, activo_id)
                    if len(soat_payload) > 1:
                        existing_soat_id = self._find_record_by_activo(org, MODULO_SOAT, activo_id)
                        if existing_soat_id:
                            self.crm.update_record(org, MODULO_SOAT, existing_soat_id, soat_payload)
                        else:
                            created = self.crm.create_record(org, MODULO_SOAT, soat_payload)
                            if created and created.get("code") == "DUPLICATE_DATA":
                                dup_id = (created.get("details") or {}).get("id")
                                if dup_id:
                                    self.crm.update_record(org, MODULO_SOAT, str(dup_id), soat_payload)
                except Exception as e:
                    errors.append({"row": rec.get("row"), "placa": placa, "module": "SOAT", "error": str(e)})

            # RTM: crear o actualizar registro en módulo RTM (lookup Activo)
            rtm = datos.get("rtm") if isinstance(datos.get("rtm"), dict) else None
            if rtm:
                try:
                    rtm_payload = _map_rtm_to_zoho(rtm, activo_id)
                    if len(rtm_payload) > 1:
                        existing_rtm_id = self._find_record_by_activo(org, MODULO_RTM, activo_id)
                        if existing_rtm_id:
                            self.crm.update_record(org, MODULO_RTM, existing_rtm_id, rtm_payload)
                        else:
                            created = self.crm.create_record(org, MODULO_RTM, rtm_payload)
                            if created and created.get("code") == "DUPLICATE_DATA":
                                dup_id = (created.get("details") or {}).get("id")
                                if dup_id:
                                    self.crm.update_record(org, MODULO_RTM, str(dup_id), rtm_payload)
                except Exception as e:
                    errors.append({"row": rec.get("row"), "placa": placa, "module": "RTM", "error": str(e)})

        return {"synced": len(results), "errors": errors, "results": results}

    def sync_comparendos_process(self, process_id: str, org: Optional[str] = None) -> Dict[str, Any]:
        """
        Sincroniza un proceso Comparendos a Zoho usando solo los datos del registro guardado.
        Por cada registro OK: busca Activo por Name=placa, toma rawResponse.registros del registro
        y crea registros en el módulo Comparendos en Zoho. No se llama a la API.
        """
        org = self._default_org(org)
        process = self.process_repo.get_process(process_id)
        if not process:
            raise ValueError(f"Proceso {process_id} no encontrado")
        if process.get("type") != ProcessType.COMPARENDOS.value:
            raise ValueError("El proceso no es de tipo COMPARENDOS")

        records = self.record_repo.get_records(process_id)
        ok_records = [r for r in records if r.get("status") == "OK"]
        created_count = 0
        errors = []

        for rec in ok_records:
            placa = (rec.get("placa") or "").strip()
            if not placa:
                errors.append({"row": rec.get("row"), "placa": placa, "error": "La placa es obligatoria"})
                continue

            activo_id = self._find_activo_id_by_name(org, placa)
            if not activo_id:
                errors.append({"row": rec.get("row"), "placa": placa, "error": f"No se encontró Activo en Zoho con Name={placa}"})
                continue

            # Usar solo los datos del registro (rawResponse con misma estructura que la API)
            raw = rec.get("rawResponse") or {}
            registros = raw.get("registros") if isinstance(raw.get("registros"), list) else []
            if not registros:
                errors.append({
                    "row": rec.get("row"),
                    "placa": placa,
                    "error": "No hay comparendos en el registro. Procese el registro primero (estado OK) para poder sincronizar."
                })
                continue
            origen = raw.get("portal") or "SIMIT"
            if "medellin" in (raw.get("portal") or "").lower():
                origen = "MEDELLIN"
            elif "barranquilla" in (raw.get("portal") or "").lower():
                origen = "BARRANQUILLA"
            elif "itagui" in (raw.get("portal") or "").lower():
                origen = "ITAGUI"
            elif "envigado" in (raw.get("portal") or "").lower():
                origen = "ENVIGADO"

            for reg in registros:
                try:
                    payload = {
                        "Activo": activo_id,
                        "Origen": origen,
                        "Estado": str(reg.get("estado", "")).strip(),
                        "Fecha": str(reg.get("fecha", "")).strip(),
                        "Infraccion": str(reg.get("infraccion", "")).strip(),
                        "Placa": str(reg.get("placa", placa)).strip(),
                        "Valor_Total": str(reg.get("total", "")).strip(),
                        "Valor_Sin_Descuento": str(reg.get("valor", "")).strip(),
                    }
                    self.crm.create_record(org, MODULO_COMPARENDOS, payload)
                    created_count += 1
                except Exception as e:
                    errors.append({"row": rec.get("row"), "placa": placa, "registro": reg, "error": str(e)})

        return {"created": created_count, "errors": errors}
