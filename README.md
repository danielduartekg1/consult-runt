# API de Consulta de Multas y Comparendos

API REST desarrollada con FastAPI para consultar multas y comparendos en diferentes portales de movilidad de Colombia.

## 📁 Estructura del Proyecto

```
api-rentandes-comparendos/
├── app/
│   ├── __init__.py
│   ├── main.py                 # API FastAPI principal (configuración)
│   ├── controllers/            # Controladores (endpoints)
│   │   ├── __init__.py
│   │   └── consulta_controller.py
│   ├── services/               # Servicios (lógica de negocio)
│   │   ├── __init__.py
│   │   └── scraper_service.py
│   ├── config/                 # Configuración general
│   │   ├── __init__.py
│   │   └── settings.py         # Configuración centralizada
│   └── scrapers/               # Scrapers de cada portal
│       ├── __init__.py
│       ├── medellin.py
│       ├── barranquilla.py
│       ├── itagui.py
│       ├── envigado.py
│       └── simit.py
├── venv/                       # Entorno virtual
├── requirements.txt            # Dependencias del proyecto
├── run.py                      # Script para ejecutar la API
├── README.md                   # Este archivo
├── README_API.md              # Documentación de la API
└── .gitignore                  # Archivos a ignorar en Git
```

### Arquitectura

El proyecto sigue una arquitectura en capas:

- **Controllers** (`app/controllers/`): Manejan las peticiones HTTP, validan parámetros y devuelven respuestas
- **Services** (`app/services/`): Contienen la lógica de negocio y orquestan las llamadas a los scrapers
- **Scrapers** (`app/scrapers/`): Implementan la lógica específica de cada portal
- **Config** (`app/config/`): Archivos de configuración para cada scraper
- **Main** (`app/main.py`): Configura FastAPI e incluye los routers

## 🚀 Instalación

1. **Clonar o navegar al proyecto:**
```bash
cd api-rentandes-comparendos
```

2. **Crear y activar entorno virtual (si no existe):**
```bash
python3.12 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate
```

3. **Instalar dependencias:**
```bash
pip install -r requirements.txt
```

## 🏃 Ejecutar la API

### Desarrollo
```bash
python run.py
```

O con uvicorn directamente:
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Producción
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

La API estará disponible en: `http://localhost:8000`

## 📋 Endpoints Disponibles

- **Medellín**: `GET /api/v1/medellin?placa={placa}`
- **Barranquilla**: `GET /api/v1/barranquilla?placa={placa}&tipo=placa`
- **Itagüí**: `GET /api/v1/itagui?placa={placa}&tipo=placa`
- **Envigado**: `GET /api/v1/envigado?placa={placa}&tipo=placa`
- **SIMIT**: `GET /api/v1/simit?placa={placa}`
- **Health Check**: `GET /health`
- **Documentación**: `GET /docs` (Swagger UI)

Para más detalles, consulta [README_API.md](README_API.md)

## 🧪 Ejemplos de Uso

### Consultar en Medellín
```bash
curl "http://localhost:8000/api/v1/medellin?placa=NFQ469"
```

### Consultar en SIMIT
```bash
curl "http://localhost:8000/api/v1/simit?placa=HKY961"
```

### Consultar en Barranquilla por cédula
```bash
curl "http://localhost:8000/api/v1/barranquilla?placa=1234567890&tipo=cedula"
```

## 📊 Formato de Respuesta

Todos los endpoints devuelven un JSON con la siguiente estructura:

```json
{
  "fecha_extraccion": "2025-01-20T10:30:00.123456",
  "portal": "Nombre del Portal",
  "identificacion_consultada": "ABC123",
  "total_registros": 2,
  "registros": [
    {
      "fila": 1,
      "placa": "ABC123",
      "infraccion": "C29 Fotodetección",
      "fecha": "05/10/2025",
      "estado": "Pendiente",
      "valor": "$ 377.700",
      "total": "$ 377.700"
    }
  ],
  "exito": true
}
```

Cuando no hay resultados, `registros` será un array vacío `[]` y `total_registros` será `0`.

## 🔧 Configuración

La configuración general está centralizada en `app/config/settings.py`:
- Timeouts de los scrapers
- URLs de los portales
- Configuración de logging
- Configuración de la API

Puedes modificar estos valores según tus necesidades.

## 📚 Documentación Interactiva

Una vez que la API esté corriendo, puedes acceder a:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 🛠️ Tecnologías Utilizadas

- **FastAPI**: Framework web moderno y rápido
- **Selenium**: Automatización de navegador
- **WebDriver Manager**: Gestión automática de ChromeDriver
- **Uvicorn**: Servidor ASGI de alto rendimiento
- **Pydantic**: Validación de datos

## 📝 Notas

- Los scrapers están optimizados para responder en menos de 30 segundos
- Todos los scrapers ejecutan en modo headless (sin interfaz gráfica) en la API
- Los errores se manejan apropiadamente y devuelven códigos HTTP adecuados
- La estructura del proyecto está organizada para facilitar el mantenimiento y escalabilidad

## 📄 Licencia

Este proyecto es de uso interno.
