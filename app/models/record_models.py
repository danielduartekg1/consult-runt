#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modelos para registros de entrada (upload)
"""

from pydantic import BaseModel


class RuntRecordInput(BaseModel):
    """Registro RUNT de entrada (desde CSV/XLS)"""
    placa: str
    nit: str
    activo: bool = True


class ComparendoRecordInput(BaseModel):
    """Registro Comparendos de entrada (desde CSV/XLS)"""
    placa: str
    municipalidad: str
    activo: bool = True
