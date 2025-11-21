# 🚗 Scrapers de Portales de Movilidad - Colombia

Scripts automatizados para consultar multas e infracciones de tránsito en portales gubernamentales de diferentes ciudades de Colombia.

## 📋 Descripción

Este proyecto contiene scrapers automatizados para consultar multas e infracciones de tránsito en:

- **Medellín**: Portal de Movilidad de la Alcaldía de Medellín
- **Barranquilla**: Portal de Consulta Estado de Cuenta de la Alcaldía de Barranquilla

Cada scraper permite consultar automáticamente las multas/infracciones asociadas a una placa de vehículo o número de documento de identidad.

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

### 4. ChromeDriver
**Nota:** El scraper de Barranquilla usa `webdriver-manager` que instala ChromeDriver automáticamente. El scraper de Medellín requiere ChromeDriver instalado manualmente.

**Si necesitas instalarlo manualmente:**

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

### Scraper de Medellín

#### Uso básico
```bash
python scraper_portal_movilidad.py
```

#### Personalizar la consulta
Edita el archivo `scraper_portal_movilidad.py` y cambia las variables:

```python
IDENTIFICATION_NUMBER = "TU_PLACA_AQUI"  # Ejemplo: "NFQ469" o "12345678"
HEADLESS_MODE = False  # True para ejecutar sin interfaz gráfica
```

### Scraper de Barranquilla

#### Uso básico
```bash
python scraper_portal_barranquilla.py
```

#### Personalizar la consulta
Edita el archivo `scraper_portal_barranquilla.py` y cambia las variables:

```python
IDENTIFICATION_NUMBER = "TU_PLACA_AQUI"  # Ejemplo: "ABC123" o "1234567890"
TIPO_CONSULTA = "placa"  # 'placa' o 'cedula'
HEADLESS_MODE = False  # True para ejecutar sin interfaz gráfica
```

#### Usar archivo de configuración
También puedes editar `config_barranquilla.py`:

```python
PLACA_CONSULTAR = "ABC123"
CEDULA_CONSULTAR = "1234567890"
TIPO_CONSULTA = "placa"  # o "cedula"
MODO_HEADLESS = False
```

## 📊 Archivos generados

### Scraper de Medellín
- `multas_[PLACA]_[TIMESTAMP].json` - Datos estructurados en JSON
- `resultado_multas_[PLACA]_[TIMESTAMP].png` - Screenshot de los resultados

### Scraper de Barranquilla
- `infracciones_barranquilla_[PLACA]_[TIMESTAMP].json` - Datos estructurados en JSON
- `resultado_barranquilla_[PLACA]_[TIMESTAMP].png` - Screenshot de los resultados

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
api-rentandes-comparendos/
├── scraper_portal_movilidad.py       # Scraper de Medellín
├── scraper_portal_barranquilla.py    # Scraper de Barranquilla
├── config.py                         # Configuración Medellín
├── config_barranquilla.py            # Configuración Barranquilla
├── requirements.txt                   # Dependencias Python
├── README.md                         # Este archivo
├── .gitignore                        # Archivos a ignorar en Git
└── venv/                             # Entorno virtual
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

Estos scripts son para fines educativos y de automatización personal. Úsalos responsablemente y respeta los términos de servicio de los portales gubernamentales correspondientes.

## 📞 Soporte

Si encuentras algún problema o tienes sugerencias, por favor abre un issue en el repositorio.

---

**Desarrollado por:** Benjamin Montes  
**Fecha:** Enero 2025  
**Versión:** 1.1.0

## 🆕 Changelog

### v1.1.0 (Enero 2025)
- ✅ Agregado scraper para Portal de Barranquilla
- ✅ Integración de `webdriver-manager` para manejo automático de ChromeDriver
- ✅ Soporte para consulta por placa y cédula en Barranquilla
- ✅ Archivos de configuración separados por ciudad

### v1.0.0 (Octubre 2025)
- ✅ Scraper inicial para Portal de Medellín