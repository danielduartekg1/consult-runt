#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Utilidades para Firestore - Conversión de tipos, helpers
"""

from datetime import datetime
from typing import Any, Dict, Optional

# Intentar importar Timestamp de Firestore
try:
    from google.cloud.firestore_v1 import Timestamp
except ImportError:
    try:
        from google.cloud.firestore import Timestamp
    except ImportError:
        # Si no se puede importar, usar una clase dummy para verificación
        Timestamp = type('Timestamp', (), {})


def datetime_to_firestore(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Convierte datetime de Python para Firestore.
    Firestore acepta datetime directamente, así que solo retornamos el datetime.
    
    Args:
        dt: datetime de Python o None
        
    Returns:
        datetime de Python o None (Firestore lo convierte automáticamente)
    """
    return dt


def firestore_to_datetime(timestamp: Optional[Any]) -> Optional[datetime]:
    """
    Convierte Timestamp de Firestore a datetime de Python.
    Firestore convierte automáticamente Timestamps a datetime al leer.
    
    Args:
        timestamp: Timestamp de Firestore (ya convertido a datetime) o datetime o None
        
    Returns:
        datetime de Python o None
    """
    if timestamp is None:
        return None
    
    # Firestore ya convierte Timestamps a datetime automáticamente
    if isinstance(timestamp, datetime):
        return timestamp
    
    # Si es un objeto Timestamp (caso raro), intentar convertir
    if hasattr(timestamp, 'to_datetime'):
        return timestamp.to_datetime()
    
    return None


def prepare_document_for_firestore(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepara un diccionario para guardarlo en Firestore.
    Convierte datetime a Timestamp y maneja otros tipos especiales.
    
    Args:
        data: Diccionario con datos a preparar
        
    Returns:
        Diccionario preparado para Firestore
    """
    prepared = {}
    
    for key, value in data.items():
        if isinstance(value, datetime):
            prepared[key] = datetime_to_firestore(value)
        elif isinstance(value, dict):
            prepared[key] = prepare_document_for_firestore(value)
        elif isinstance(value, list):
            prepared[key] = [
                prepare_document_for_firestore(item) if isinstance(item, dict)
                else datetime_to_firestore(item) if isinstance(item, datetime)
                else item
                for item in value
            ]
        else:
            prepared[key] = value
    
    return prepared


def convert_firestore_document(doc_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convierte un documento de Firestore a formato Python estándar.
    Convierte Timestamp a datetime.
    
    Args:
        doc_data: Diccionario con datos de Firestore
        
    Returns:
        Diccionario con tipos convertidos a Python
    """
    converted = {}
    
    for key, value in doc_data.items():
        # Firestore normalmente convierte Timestamps a datetime automáticamente
        # Pero verificamos si es datetime o Timestamp
        if isinstance(value, datetime):
            converted[key] = value
        elif hasattr(value, 'to_datetime') or (hasattr(value, '__class__') and 'Timestamp' in str(type(value))):
            # Es un objeto Timestamp de Firestore
            converted[key] = firestore_to_datetime(value)
        elif isinstance(value, dict):
            converted[key] = convert_firestore_document(value)
        elif isinstance(value, list):
            converted[key] = [
                convert_firestore_document(item) if isinstance(item, dict)
                else firestore_to_datetime(item) if (hasattr(item, 'to_datetime') or (hasattr(item, '__class__') and 'Timestamp' in str(type(item))))
                else item
                for item in value
            ]
        else:
            converted[key] = value
    
    return converted
