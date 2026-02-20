#!/usr/bin/env python3
"""
Punto de arranque del servidor. Carga .env y lee PORT antes de iniciar uvicorn.
En local puedes definir PORT en .env; en Cloud Run se usa el PORT inyectado por la plataforma.
"""
import os
from dotenv import load_dotenv
import uvicorn

load_dotenv()
port = int(os.getenv("PORT", "8080"))

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=port,
        workers=1,
    )
