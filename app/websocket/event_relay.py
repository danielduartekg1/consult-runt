#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Thread que lee eventos del worker (event_queue) y los pone en una cola asyncio
para que el loop principal haga broadcast por WebSocket.
"""

import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)


def run_event_relay_thread(event_queue, loop, pending_queue) -> None:
    """
    Bucle que corre en un hilo: lee de event_queue (worker), obtiene datos de Firestore
    y pone (process_id, payload) en pending_queue vía call_soon_threadsafe.
    El loop principal consume pending_queue y hace broadcast.
    """
    from app.repositories import ProcessRepository, RecordRepository
    process_repo = ProcessRepository()
    record_repo = RecordRepository()
    while True:
        try:
            ev = event_queue.get()
            if ev is None:
                break
            kind = ev.get("type")
            process_id = ev.get("process_id")
            if not process_id:
                continue
            payload = None
            if kind == "process_updated":
                process = process_repo.get_process(process_id)
                if process:
                    payload = {"type": "process_updated", "process": process}
            elif kind == "record_updated":
                record_id = ev.get("record_id")
                process = process_repo.get_process(process_id)
                record = record_repo.get_record(process_id, record_id) if record_id else None
                if process and record is not None:
                    payload = {"type": "record_updated", "process": process, "record": record}
            if payload:
                try:
                    loop.call_soon_threadsafe(pending_queue.put_nowait, (process_id, payload))
                except Exception as e:
                    logger.warning("Relay: no se pudo encolar mensaje: %s", e)
        except Exception as e:
            logger.exception("Relay: error leyendo evento: %s", e)
