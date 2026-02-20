#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modelos para requests y responses de la API
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Any, Dict
from datetime import datetime
from .process_models import ProcessStatus, ProcessType
from .record_models import RuntRecordInput, ComparendoRecordInput


class UploadRuntProcessRequest(BaseModel):
    """Request para subir proceso RUNT"""
    fileName: str
    records: List[RuntRecordInput]


class UploadComparendoProcessRequest(BaseModel):
    """Request para subir proceso Comparendos"""
    fileName: str
    records: List[ComparendoRecordInput]


class RecordResponse(BaseModel):
    """Response de un registro individual"""
    id: str
    row: int
    placa: str
    nit: Optional[str] = None
    municipalidad: Optional[str] = None
    activo: bool
    status: ProcessStatus
    errorMessage: Optional[str] = None
    processedAt: Optional[datetime] = None
    rawResponse: Optional[Dict[str, Any]] = None

    class Config:
        use_enum_values = True


class ProcessResponse(BaseModel):
    """Response de un proceso completo"""
    id: str
    type: ProcessType
    fileName: str
    totalRecords: int
    processedRecords: int
    pendingRecords: int
    errorRecords: int
    status: ProcessStatus
    startDate: datetime
    endDate: Optional[datetime] = None
    zohoAccountId: Optional[str] = None

    class Config:
        use_enum_values = True
