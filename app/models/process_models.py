#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modelos Pydantic para procesos masivos
Coinciden con los modelos TypeScript del frontend
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Literal
from datetime import datetime
from enum import Enum


class ProcessStatus(str, Enum):
    """Estados de un proceso"""
    PENDIENTE = "PENDIENTE"
    PROCESANDO = "PROCESANDO"
    OK = "OK"
    ERROR = "ERROR"
    CANCELADO = "CANCELADO"


class ProcessType(str, Enum):
    """Tipos de proceso"""
    RUNT = "RUNT"
    COMPARENDOS = "COMPARENDOS"


class RuntProcessError(BaseModel):
    """Error en un registro RUNT"""
    row: int
    placa: str
    nit: str
    message: str


class ComparendoProcessError(BaseModel):
    """Error en un registro Comparendos"""
    row: int
    placa: str
    municipalidad: str
    message: str


class RuntProcessRecord(BaseModel):
    """Registro individual de un proceso RUNT"""
    id: str
    placa: str
    nit: str
    activo: bool
    status: ProcessStatus = ProcessStatus.PENDIENTE
    errorMessage: Optional[str] = None
    processedAt: Optional[datetime] = None
    row: int
    
    class Config:
        use_enum_values = True


class ComparendoProcessRecord(BaseModel):
    """Registro individual de un proceso Comparendos"""
    id: str
    placa: str
    municipalidad: str
    activo: bool
    status: ProcessStatus = ProcessStatus.PENDIENTE
    errorMessage: Optional[str] = None
    processedAt: Optional[datetime] = None
    row: int
    
    class Config:
        use_enum_values = True


class RuntProcess(BaseModel):
    """Proceso masivo de RUNT"""
    id: str
    fileName: str
    totalRecords: int
    processedRecords: int = 0
    pendingRecords: int
    errorRecords: int = 0
    status: ProcessStatus = ProcessStatus.PENDIENTE
    startDate: datetime
    endDate: Optional[datetime] = None
    records: List[RuntProcessRecord] = []
    errors: Optional[List[RuntProcessError]] = None
    
    class Config:
        use_enum_values = True


class ComparendoProcess(BaseModel):
    """Proceso masivo de Comparendos"""
    id: str
    fileName: str
    totalRecords: int
    processedRecords: int = 0
    pendingRecords: int
    errorRecords: int = 0
    status: ProcessStatus = ProcessStatus.PENDIENTE
    startDate: datetime
    endDate: Optional[datetime] = None
    records: List[ComparendoProcessRecord] = []
    errors: Optional[List[ComparendoProcessError]] = None
    
    class Config:
        use_enum_values = True
