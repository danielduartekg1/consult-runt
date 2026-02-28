#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Worker en proceso separado para ejecutar scraping en el main thread.
Evita "chrome not reachable" en Cloud Run cuando el scraping se dispara desde el front.
"""

import logging
import time
from datetime import datetime
from typing import Dict, Any

from app.repositories import ProcessRepository, RecordRepository
from app.services.scraper_service import ScraperService
from app.models.process_models import ProcessStatus, ProcessType
from app.scrapers import CaptchaError, NitPlacaMismatchError, PortalRuntScraper, PortalSimitScraper

logger = logging.getLogger(__name__)

COMPARENDOS_MAX_RETRIES = 3
COMPARENDOS_RETRY_DELAY_SECONDS = 3
# Tamaño de lote: un solo Chrome por BATCH_SIZE registros (menos fallos DevToolsActivePort, menos memoria)
BATCH_SIZE = 150
# Pausa entre cada llamada al portal (proceso con múltiples registros). No aplica en reinicio de un solo registro.
DELAY_BETWEEN_RECORDS_SECONDS = 2
# Pausa entre lotes (antes de abrir un nuevo Chrome)
DELAY_BETWEEN_BATCHES_SECONDS = 1
# Pausa tras reinicio de un registro antes de aceptar otra tarea (libera puertos/DevTools para el siguiente Chrome)
DELAY_AFTER_SINGLE_RECORD_SECONDS = 2


def _update_process_counters_sync(process_repo: ProcessRepository, record_repo: RecordRepository, process_id: str) -> None:
    """Actualiza contadores del proceso desde los registros (versión síncrona)."""
    try:
        counts = record_repo.count_records_by_status(process_id)
        processed = counts.get(ProcessStatus.OK.value, 0) + counts.get(ProcessStatus.ERROR.value, 0)
        pending = counts.get(ProcessStatus.PENDIENTE.value, 0) + counts.get(ProcessStatus.PROCESANDO.value, 0)
        errors = counts.get(ProcessStatus.ERROR.value, 0)
        process_repo.update_process_counters(
            process_id,
            processed_records=processed,
            pending_records=pending,
            error_records=errors,
        )
    except Exception as e:
        logger.error("Error actualizando contadores para proceso %s: %s", process_id, e)


def _process_one_record_sync(
    process_id: str,
    record: Dict[str, Any],
    process_type: str,
    process_repo: ProcessRepository,
    record_repo: RecordRepository,
    scraper_service: ScraperService,
) -> bool:
    """
    Procesa un registro (RUNT o COMPARENDOS) de forma síncrona en el main thread del worker.
    Devuelve True si OK, False si error.
    """
    if process_type == ProcessType.RUNT.value:
        placa = (record.get("placa") or "").strip()
        nit = (record.get("nit") or "").strip()
        if not placa:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": "La placa es obligatoria", "processedAt": datetime.now()},
            )
            return False
        if not nit:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": "El NIT es obligatorio", "processedAt": datetime.now()},
            )
            return False
        try:
            resultado = scraper_service.ejecutar_runt(placa, nit)
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.OK.value, "processedAt": datetime.now(), "rawResponse": resultado},
            )
            return True
        except CaptchaError as e:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": f"Error de captcha: {e}", "processedAt": datetime.now()},
            )
            return False
        except NitPlacaMismatchError as e:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": f"NIT y placa no coinciden: {e}", "processedAt": datetime.now()},
            )
            return False
        except Exception as e:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
            )
            return False

    elif process_type == ProcessType.COMPARENDOS.value:
        placa = (record.get("placa") or "").strip()
        municipalidad = (record.get("municipalidad") or "").strip().lower()
        if not placa:
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.ERROR.value, "errorMessage": "La placa es obligatoria", "processedAt": datetime.now()},
            )
            return False
        try:
            from app.services.zoho_sync_service import MUNICIPALIDADES_VALIDAS
            if municipalidad and municipalidad not in MUNICIPALIDADES_VALIDAS:
                record_repo.update_record(
                    process_id,
                    record["id"],
                    {
                        "status": ProcessStatus.ERROR.value,
                        "errorMessage": f'Municipalidad "{municipalidad}" no soportada. Use: medellin, barranquilla, itagui, envigado.',
                        "processedAt": datetime.now(),
                    },
                )
                return False
        except ImportError:
            pass
        last_error = None
        for intento in range(1, COMPARENDOS_MAX_RETRIES + 1):
            try:
                resultado = scraper_service.ejecutar_simit(placa)
                record_repo.update_record(
                    process_id,
                    record["id"],
                    {"status": ProcessStatus.OK.value, "processedAt": datetime.now(), "rawResponse": resultado},
                )
                if intento > 1:
                    logger.info("Comparendos placa %s: éxito en reintento %d", placa, intento)
                return True
            except Exception as e:
                last_error = e
                logger.warning("Comparendos placa %s intento %d/%d falló: %s", placa, intento, COMPARENDOS_MAX_RETRIES, e)
                if intento < COMPARENDOS_MAX_RETRIES:
                    time.sleep(COMPARENDOS_RETRY_DELAY_SECONDS)
        error_msg = f"Error al consultar API (reintentos agotados): {last_error}"
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": error_msg, "processedAt": datetime.now()},
        )
        return False
    else:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": f"Tipo de proceso desconocido: {process_type}", "processedAt": datetime.now()},
        )
        return False


def _process_one_record_runt_with_scraper(
    process_id: str,
    record: Dict[str, Any],
    scraper,
    process_repo: ProcessRepository,
    record_repo: RecordRepository,
    scraper_service: ScraperService,
) -> bool:
    """Procesa un registro RUNT usando un scraper ya creado (mismo driver)."""
    placa = (record.get("placa") or "").strip()
    nit = (record.get("nit") or "").strip()
    if not placa:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": "La placa es obligatoria", "processedAt": datetime.now()},
        )
        return False
    if not nit:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": "El NIT es obligatorio", "processedAt": datetime.now()},
        )
        return False
    try:
        resultado = scraper_service.ejecutar_runt_con_scraper(scraper, placa, nit)
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.OK.value, "processedAt": datetime.now(), "rawResponse": resultado},
        )
        return True
    except CaptchaError as e:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": f"Error de captcha: {e}", "processedAt": datetime.now()},
        )
        return False
    except NitPlacaMismatchError as e:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": f"NIT y placa no coinciden: {e}", "processedAt": datetime.now()},
        )
        return False
    except Exception as e:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
        )
        return False


def _process_one_record_comparendos_with_scraper(
    process_id: str,
    record: Dict[str, Any],
    scraper,
    process_repo: ProcessRepository,
    record_repo: RecordRepository,
    scraper_service: ScraperService,
) -> bool:
    """Procesa un registro comparendos (SIMIT) usando un scraper ya creado (mismo driver)."""
    placa = (record.get("placa") or "").strip()
    municipalidad = (record.get("municipalidad") or "").strip().lower()
    if not placa:
        record_repo.update_record(
            process_id,
            record["id"],
            {"status": ProcessStatus.ERROR.value, "errorMessage": "La placa es obligatoria", "processedAt": datetime.now()},
        )
        return False
    try:
        from app.services.zoho_sync_service import MUNICIPALIDADES_VALIDAS
        if municipalidad and municipalidad not in MUNICIPALIDADES_VALIDAS:
            record_repo.update_record(
                process_id,
                record["id"],
                {
                    "status": ProcessStatus.ERROR.value,
                    "errorMessage": f'Municipalidad "{municipalidad}" no soportada. Use: medellin, barranquilla, itagui, envigado.',
                    "processedAt": datetime.now(),
                },
            )
            return False
    except ImportError:
        pass
    last_error = None
    for intento in range(1, COMPARENDOS_MAX_RETRIES + 1):
        try:
            resultado = scraper_service.ejecutar_simit_con_scraper(scraper, placa)
            record_repo.update_record(
                process_id,
                record["id"],
                {"status": ProcessStatus.OK.value, "processedAt": datetime.now(), "rawResponse": resultado},
            )
            if intento > 1:
                logger.info("Comparendos placa %s: éxito en reintento %d", placa, intento)
            return True
        except Exception as e:
            last_error = e
            logger.warning("Comparendos placa %s intento %d/%d falló: %s", placa, intento, COMPARENDOS_MAX_RETRIES, e)
            if intento < COMPARENDOS_MAX_RETRIES:
                time.sleep(COMPARENDOS_RETRY_DELAY_SECONDS)
    error_msg = f"Error al consultar API (reintentos agotados): {last_error}"
    record_repo.update_record(
        process_id,
        record["id"],
        {"status": ProcessStatus.ERROR.value, "errorMessage": error_msg, "processedAt": datetime.now()},
    )
    return False


def _emit_event(event_queue, event: dict) -> None:
    """Envía un evento a la cola para que el proceso principal lo reenvíe por WebSocket."""
    if event_queue is None:
        return
    try:
        event_queue.put(event)
    except Exception as e:
        logger.warning("No se pudo enviar evento a la cola: %s", e)


def process_all_records_sync(process_id: str, event_queue=None) -> None:
    """
    Procesa todos los registros pendientes por lotes, reutilizando un solo Chrome por lote.
    Reduce fallos DevToolsActivePort y uso de memoria en procesos con muchos registros (1K+).
    Respeta el portal: pausa DELAY_BETWEEN_RECORDS_SECONDS entre cada consulta y
    DELAY_BETWEEN_BATCHES_SECONDS entre lotes (inicio de proceso con múltiples registros).
    """
    process_repo = ProcessRepository()
    record_repo = RecordRepository()
    scraper_service = ScraperService()
    process = process_repo.get_process(process_id)
    if not process:
        logger.error("Proceso %s no encontrado en worker", process_id)
        return
    process_type = process.get("type")
    total_processed = 0
    while True:
        current = process_repo.get_process(process_id)
        if current and current.get("status") == ProcessStatus.CANCELADO.value:
            logger.info("[Worker] Proceso %s cancelado por el usuario", process_id)
            break
        batch = record_repo.get_pending_records(process_id, limit=BATCH_SIZE)
        if not batch:
            break
        logger.info("[Worker] Proceso %s: lote de %d registros pendientes", process_id, len(batch))
        if process_type == ProcessType.RUNT.value:
            scraper = PortalRuntScraper(headless=True)
            try:
                scraper.setup_driver()
                for index, record in enumerate(batch, 1):
                    if process_repo.get_process(process_id) and process_repo.get_process(process_id).get("status") == ProcessStatus.CANCELADO.value:
                        break
                    record_repo.update_record(process_id, record["id"], {"status": ProcessStatus.PROCESANDO.value})
                    try:
                        _process_one_record_runt_with_scraper(process_id, record, scraper, process_repo, record_repo, scraper_service)
                    except Exception as e:
                        logger.exception("Error procesando registro %s: %s", record.get("id"), e)
                        record_repo.update_record(
                            process_id,
                            record["id"],
                            {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
                        )
                    _update_process_counters_sync(process_repo, record_repo, process_id)
                    _emit_event(event_queue, {"type": "record_updated", "process_id": process_id, "record_id": record["id"]})
                    total_processed += 1
                    if (total_processed % 10) == 0:
                        logger.info("[Worker] Proceso %s: %d registros procesados", process_id, total_processed)
                    time.sleep(DELAY_BETWEEN_RECORDS_SECONDS)
            finally:
                try:
                    scraper.close()
                except Exception as e:
                    logger.warning("Error cerrando driver RUNT: %s", e)
            time.sleep(DELAY_BETWEEN_BATCHES_SECONDS)
        elif process_type == ProcessType.COMPARENDOS.value:
            scraper = PortalSimitScraper(headless=True)
            try:
                scraper.setup_driver()
                for index, record in enumerate(batch, 1):
                    if process_repo.get_process(process_id) and process_repo.get_process(process_id).get("status") == ProcessStatus.CANCELADO.value:
                        break
                    record_repo.update_record(process_id, record["id"], {"status": ProcessStatus.PROCESANDO.value})
                    try:
                        _process_one_record_comparendos_with_scraper(process_id, record, scraper, process_repo, record_repo, scraper_service)
                    except Exception as e:
                        logger.exception("Error procesando registro %s: %s", record.get("id"), e)
                        record_repo.update_record(
                            process_id,
                            record["id"],
                            {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
                        )
                    _update_process_counters_sync(process_repo, record_repo, process_id)
                    _emit_event(event_queue, {"type": "record_updated", "process_id": process_id, "record_id": record["id"]})
                    total_processed += 1
                    if (total_processed % 10) == 0:
                        logger.info("[Worker] Proceso %s: %d registros procesados", process_id, total_processed)
                    time.sleep(DELAY_BETWEEN_RECORDS_SECONDS)
            finally:
                try:
                    scraper.close()
                except Exception as e:
                    logger.warning("Error cerrando driver SIMIT: %s", e)
            time.sleep(DELAY_BETWEEN_BATCHES_SECONDS)
        else:
            # Tipo desconocido: fallback a un registro por driver (comportamiento anterior)
            for record in batch:
                if process_repo.get_process(process_id) and process_repo.get_process(process_id).get("status") == ProcessStatus.CANCELADO.value:
                    break
                record_repo.update_record(process_id, record["id"], {"status": ProcessStatus.PROCESANDO.value})
                try:
                    _process_one_record_sync(process_id, record, process_type, process_repo, record_repo, scraper_service)
                except Exception as e:
                    logger.exception("Error procesando registro %s: %s", record.get("id"), e)
                    record_repo.update_record(
                        process_id,
                        record["id"],
                        {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
                    )
                _update_process_counters_sync(process_repo, record_repo, process_id)
                _emit_event(event_queue, {"type": "record_updated", "process_id": process_id, "record_id": record["id"]})
                total_processed += 1
                time.sleep(DELAY_BETWEEN_RECORDS_SECONDS)
            time.sleep(DELAY_BETWEEN_BATCHES_SECONDS)
    _update_process_counters_sync(process_repo, record_repo, process_id)
    final = process_repo.get_process(process_id)
    if final and final.get("status") != ProcessStatus.CANCELADO.value:
        pending = final.get("pendingRecords", 0)
        if pending == 0:
            err_count = final.get("errorRecords", 0)
            ok_count = final.get("processedRecords", 0)
            status = ProcessStatus.ERROR.value if (err_count > 0 and ok_count == 0) else ProcessStatus.OK.value
            process_repo.update_process(process_id, {"status": status, "endDate": datetime.now()})
    _emit_event(event_queue, {"type": "process_updated", "process_id": process_id})
    logger.info("[Worker] Proceso %s completado (%d registros procesados)", process_id, total_processed)


def process_single_record_sync(process_id: str, record_id: str, event_queue=None) -> None:
    """
    Procesa un solo registro (reinicio de registro). Una sola llamada al portal, sin pausa extra.
    """
    process_repo = ProcessRepository()
    record_repo = RecordRepository()
    scraper_service = ScraperService()
    process = process_repo.get_process(process_id)
    if not process:
        logger.error("Proceso %s no encontrado en worker", process_id)
        return
    record = record_repo.get_record(process_id, record_id)
    if not record:
        logger.error("Registro %s no encontrado en worker", record_id)
        return
    if record.get("status") != ProcessStatus.PENDIENTE.value:
        logger.info("Registro %s no está PENDIENTE (estado: %s), se omite", record_id, record.get("status"))
        return
    process_type = process.get("type")
    record_repo.update_record(process_id, record_id, {"status": ProcessStatus.PROCESANDO.value})
    try:
        _process_one_record_sync(process_id, record, process_type, process_repo, record_repo, scraper_service)
    except Exception as e:
        logger.exception("Error en registro %s: %s", record_id, e)
        record_repo.update_record(
            process_id,
            record_id,
            {"status": ProcessStatus.ERROR.value, "errorMessage": str(e), "processedAt": datetime.now()},
        )
    _update_process_counters_sync(process_repo, record_repo, process_id)
    _emit_event(event_queue, {"type": "record_updated", "process_id": process_id, "record_id": record_id})
    final = process_repo.get_process(process_id)
    if final and final.get("status") != ProcessStatus.CANCELADO.value and final.get("pendingRecords", 0) == 0:
        err_count = final.get("errorRecords", 0)
        ok_count = final.get("processedRecords", 0)
        status = ProcessStatus.ERROR.value if (err_count > 0 and ok_count == 0) else ProcessStatus.OK.value
        process_repo.update_process(process_id, {"status": status, "endDate": datetime.now()})
    _emit_event(event_queue, {"type": "process_updated", "process_id": process_id})
    logger.info("[Worker] Registro %s (proceso %s) completado", record_id, process_id)


def run_worker_loop(task_queue, event_queue=None) -> None:
    """
    Bucle principal del proceso worker. Lee tareas de la cola y las ejecuta
    en el main thread de este proceso (Chrome se crea aquí de forma estable).
    """
    logger.info("[Worker] Proceso worker iniciado (Chrome en main thread)")
    while True:
        try:
            task = task_queue.get()
            if task is None:
                logger.info("[Worker] Señal de parada recibida")
                break
            kind = task[0]
            if kind == "full":
                process_id = task[1]
                logger.info("[Worker] Tarea proceso completo: %s", process_id)
                process_all_records_sync(process_id, event_queue)
            elif kind == "single":
                process_id, record_id = task[1], task[2]
                logger.info("[Worker] Tarea un registro: proceso=%s registro=%s", process_id, record_id)
                process_single_record_sync(process_id, record_id, event_queue)
                time.sleep(DELAY_AFTER_SINGLE_RECORD_SECONDS)
                logger.info("[Worker] Reinicio completado; saliendo para que el siguiente use un proceso nuevo (Chrome limpio)")
                break
            else:
                logger.warning("[Worker] Tipo de tarea desconocido: %s", kind)
        except Exception as e:
            logger.exception("[Worker] Error procesando tarea: %s", e)
