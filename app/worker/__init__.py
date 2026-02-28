#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Worker en proceso hijo para scraping en segundo plano (Chrome en main thread, estable en Cloud Run).
El worker se inicia en el primer uso (lazy) para que Cloud Run marque la revisión como ready antes.
"""

import logging
import multiprocessing

logger = logging.getLogger(__name__)

_task_queue = None
_event_queue = None
_worker_process = None


def start_scraper_worker() -> None:
    """
    Inicia el proceso worker (lazy: solo al primer uso).
    Si el worker anterior terminó (p. ej. tras un reinicio de registro), arranca uno nuevo
    con la misma cola para que el siguiente reinicio use Chrome en proceso limpio.
    """
    global _task_queue, _event_queue, _worker_process
    if _worker_process is not None and _worker_process.is_alive():
        return
    if _worker_process is not None:
        _worker_process = None
    if _task_queue is None:
        _task_queue = multiprocessing.Queue()
        _event_queue = multiprocessing.Queue()
    from app.worker.scraper_worker import run_worker_loop
    _worker_process = multiprocessing.Process(target=run_worker_loop, args=(_task_queue, _event_queue), daemon=True)
    _worker_process.start()
    logger.info("Scraper worker process started (PID=%s)", _worker_process.pid)


def get_event_queue():
    """Devuelve la cola de eventos worker → main (None si el worker no está iniciado)."""
    return _event_queue


def get_task_queue():
    """Devuelve la cola de tareas (None si el worker no está iniciado)."""
    return _task_queue


def enqueue_full_process(process_id: str) -> bool:
    """Encola procesamiento completo de un proceso. Devuelve True si se encoló."""
    q = get_task_queue()
    if q is None:
        return False
    try:
        q.put(("full", process_id))
        return True
    except Exception:
        return False


def enqueue_single_record(process_id: str, record_id: str) -> bool:
    """Encola procesamiento de un solo registro. Devuelve True si se encoló."""
    q = get_task_queue()
    if q is None:
        return False
    try:
        q.put(("single", process_id, record_id))
        return True
    except Exception:
        return False
