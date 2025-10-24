# 🚗 Portal de Movilidad Medellín - Scraper

Script automatizado para consultar multas de tránsito en el Portal de Movilidad de Medellín.

## 📋 Descripción

Este proyecto permite consultar automáticamente las multas de tránsito asociadas a una placa de vehículo o número de documento de identidad en el Portal de Movilidad de la Alcaldía de Medellín.

## ✨ Características

- ✅ **Completamente automático** - No requiere intervención manual
- ✅ **Manejo de modales** - Cierra automáticamente el modal inicial
- ✅ **Espera inteligente** - Espera a que AngularJS cargue completamente
- ✅ **Extracción precisa** - Usa JavaScript para extraer datos limpios
- ✅ **Múltiples formatos** - Genera archivos JSON, CSV y TXT
- ✅ **Screenshots** - Captura evidencia visual de los resultados
- ✅ **Logging detallado** - Registra todo el proceso paso a paso

## 🚀 Instalación

### 1. Clonar el repositorio
```bash
git clone <url-del-repositorio>
cd rentandes-comparendos
```

### 2. Crear entorno virtual
```bash
python -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Instalar ChromeDriver
El script requiere ChromeDriver. Si no lo tienes instalado:

**macOS (con Homebrew):**
```bash
brew install chromedriver
```

**Ubuntu/Debian:**
```bash
sudo apt-get install chromium-chromedriver
```

**Windows:**
Descargar desde [ChromeDriver Downloads](https://chromedriver.chromium.org/)

## 📖 Uso

### Uso básico
```bash
python scraper_portal_movilidad_final.py
```

### Personalizar la consulta
Edita el archivo `scraper_portal_movilidad_final.py` y cambia la variable:

```python
IDENTIFICATION_NUMBER = "TU_PLACA_AQUI"  # Ejemplo: "ABC123" o "12345678"
```

### Modo headless (sin interfaz gráfica)
```python
HEADLESS_MODE = True  # Cambiar a True para ejecutar en segundo plano
```

## 📊 Archivos generados

El script genera los siguientes archivos:

### Archivos de datos:
- `multas_[PLACA]_[TIMESTAMP].json` - Datos estructurados en JSON
- `multas_[PLACA]_[TIMESTAMP].csv` - Datos en formato CSV para Excel
- `multas_[PLACA]_[TIMESTAMP].txt` - Reporte legible en texto plano

### Archivos de evidencia:
- `resultado_multas_[PLACA]_[TIMESTAMP].png` - Screenshot de los resultados

### Ejemplo de estructura JSON:
```json
{
  "fecha_extraccion": "2025-10-24T09:53:44.685359",
  "placa_consultada": "NFQ469",
  "total_multas": 3,
  "multas": [
    {
      "fila": 1,
      "placa": "NFQ469",
      "infraccion": "C29 Conducir un vehículo a velocidad superior a la máx...",
      "fecha": "martes 15 de julio 2025",
      "estado": "Pendiente de pago",
      "valor": "COP 604.054",
      "total": "COP 604.054",
      "boton": "Detalle fotodetección"
    }
  ]
}
```

## 🔧 Configuración avanzada

### Variables de configuración:
```python
# En scraper_portal_movilidad_final.py
IDENTIFICATION_NUMBER = "NFQ469"  # Placa o documento a consultar
HEADLESS_MODE = False             # True para ejecutar sin interfaz gráfica
```

### Timeouts:
```python
self.wait = WebDriverWait(self.driver, 30)  # 30 segundos de timeout
```

## 📁 Estructura del proyecto

```
rentandes-comparendos/
├── scraper_portal_movilidad_final.py  # Script principal
├── requirements.txt                   # Dependencias Python
├── setup.sh                          # Script de configuración
├── README.md                         # Este archivo
├── .gitignore                        # Archivos a ignorar en Git
├── archivos_finales/                  # Archivos de datos generados
└── archivos_temporales/               # Archivos de prueba y desarrollo
```

## 🛠️ Solución de problemas

### Error: "ChromeDriver not found"
```bash
# Instalar ChromeDriver
brew install chromedriver  # macOS
sudo apt-get install chromium-chromedriver  # Ubuntu
```

### Error: "Element not interactable"
El script maneja automáticamente este error usando JavaScript para forzar la interactuabilidad de los elementos.

### Error: "Modal not closed"
El script detecta y cierra automáticamente el modal inicial usando la tecla Escape.

### Timeout errors
Aumenta el timeout en el código:
```python
self.wait = WebDriverWait(self.driver, 60)  # 60 segundos
```

## 📝 Logs

El script genera logs detallados que incluyen:
- ✅ Estado de carga de AngularJS
- ✅ Detección y cierre de modales
- ✅ Proceso de búsqueda
- ✅ Extracción de datos
- ✅ Guardado de archivos
- ❌ Errores y advertencias

## 🤝 Contribuciones

1. Fork el proyecto
2. Crea una rama para tu feature (`git checkout -b feature/nueva-funcionalidad`)
3. Commit tus cambios (`git commit -am 'Agregar nueva funcionalidad'`)
4. Push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Abre un Pull Request

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo `LICENSE` para más detalles.

## ⚠️ Disclaimer

Este script es para fines educativos y de automatización personal. Úsalo responsablemente y respeta los términos de servicio del Portal de Movilidad de Medellín.

## 📞 Soporte

Si encuentras algún problema o tienes sugerencias, por favor abre un issue en el repositorio.

---

**Desarrollado por:** Benjamin Montes  
**Fecha:** Octubre 2025  
**Versión:** 1.0.0