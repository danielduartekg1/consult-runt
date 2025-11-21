#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script para ejecutar la API
"""

import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)

