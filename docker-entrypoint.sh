#!/bin/sh
set -e

# Crear usuario admin por defecto solo si no existe ningún usuario (validación en el script).
# Si falla (por ejemplo, por un problema de credenciales de Firestore), lo registramos pero
# NO detenemos el contenedor, para que Cloud Run pueda arrancar la API.
if ! python scripts/init_admin_user.py; then
  echo "❌ Error ejecutando scripts/init_admin_user.py, continuando con el arranque de la API" >&2
fi

# Arrancar la API (run.py lee PORT desde .env o Cloud Run)
exec python run.py
