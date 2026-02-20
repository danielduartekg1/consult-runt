#!/bin/sh
set -e
# Crear usuario admin por defecto solo si no existe ningún usuario (validación en el script)
python scripts/init_admin_user.py
# Arrancar la API (run.py lee PORT desde .env o Cloud Run)
exec python run.py
