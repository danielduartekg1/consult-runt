#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Gestión de conexiones WebSocket por process_id para enviar actualizaciones en tiempo real.
"""

import logging
from typing import Dict, Set, Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


def _serialize_for_json(obj: Any) -> Any:
    """Convierte datetime y otros tipos no JSON-serializables para enviar por WebSocket."""
    from datetime import datetime
    if obj is None:
        return None
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _serialize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize_for_json(v) for v in obj]
    return obj


class ProcessWebSocketManager:
    """Mantiene conexiones WebSocket agrupadas por process_id y hace broadcast."""

    def __init__(self):
        # process_id -> set of WebSocket
        self._connections: Dict[str, Set[WebSocket]] = {}

    async def connect(self, process_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        if process_id not in self._connections:
            self._connections[process_id] = set()
        self._connections[process_id].add(websocket)
        logger.info("WebSocket conectado para proceso %s (total: %d)", process_id, len(self._connections[process_id]))

    def disconnect(self, process_id: str, websocket: WebSocket) -> None:
        if process_id in self._connections:
            self._connections[process_id].discard(websocket)
            if not self._connections[process_id]:
                del self._connections[process_id]
        logger.info("WebSocket desconectado para proceso %s", process_id)

    async def broadcast(self, process_id: str, message: Dict[str, Any]) -> None:
        """Envía un mensaje a todos los clientes suscritos al process_id. message debe ser JSON-serializable."""
        if process_id not in self._connections:
            return
        payload = _serialize_for_json(message)
        dead = set()
        for ws in self._connections[process_id]:
            try:
                await ws.send_json(payload)
            except Exception as e:
                logger.warning("Error enviando por WebSocket a proceso %s: %s", process_id, e)
                dead.add(ws)
        for ws in dead:
            self._connections[process_id].discard(ws)
        if process_id in self._connections and not self._connections[process_id]:
            del self._connections[process_id]


# Singleton accesible desde el endpoint y desde el relay de eventos
ws_manager = ProcessWebSocketManager()
