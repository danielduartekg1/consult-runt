#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Thread que lee eventos del worker (event_queue) y los pone en una cola asyncio
para que el loop principal haga broadcast por WebSocket.
Acepta un getter de event_queue para arranque lazy del worker (event_queue puede ser None al inicio).
"""

import logging
import time
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


def run_event_relay_thread(get_event_queue: Callable[[], Any], loop, pending_queue) -> None:
    """
    Bucle que corre en un hilo: espera a que event_queue exista (worker arranque lazy),
    luego lee de event_queue, obtiene datos de Firestore y pone (process_id, payload)
    en pending_queue. El loop principal consume pending_queue y hace broadcast.
    """
    from app.repositories import ProcessRepository, RecordRepository
    process_repo = ProcessRepository()
    record_repo = RecordRepository()
    while True:
        try:
            event_queue = get_event_queue()
            if event_queue is None:
                time.sleep(1)
                continue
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
