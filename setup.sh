#!/bin/bash
# Script para configurar el entorno virtual del proyecto

echo "🚀 Configurando entorno virtual para Portal de Movilidad Scraper..."

# Verificar si Python está instalado
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 no está instalado. Por favor instala Python3 primero."
    exit 1
fi

# Crear el entorno virtual si no existe
if [ ! -d "venv" ]; then
    echo "📦 Creando entorno virtual..."
    python3 -m venv venv
    echo "✅ Entorno virtual creado exitosamente"
else
    echo "✅ El entorno virtual ya existe"
fi

# Activar el entorno virtual
echo "🔧 Activando entorno virtual..."
source venv/bin/activate

# Actualizar pip
echo "⬆️ Actualizando pip..."
pip install --upgrade pip

# Instalar dependencias
echo "📚 Instalando dependencias..."
pip install -r requirements.txt

echo ""
echo "🎉 ¡Configuración completada!"
echo ""
echo "Para usar el proyecto:"
echo "1. Activa el entorno virtual: source venv/bin/activate"
echo "2. Ejecuta el scraper: python scraper_portal_movilidad.py"
echo "3. Desactiva el entorno: deactivate"
echo ""
echo "💡 Tip: Puedes usar './setup.sh' para ejecutar este script automáticamente"
