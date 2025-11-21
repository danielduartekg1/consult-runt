# Configuración del Portal de Itagüí Scraper

# Configuración principal
PLACA_CONSULTAR = "NFQ469"  # Cambiar por la placa que desees consultar
DOCUMENTO_CONSULTAR = "1234567890"  # Cambiar por el documento que desees consultar
TIPO_CONSULTA = "placa"  # 'placa' o 'documento'
TIPO_SERVICIO = "estado_vehiculo"  # 'multas', 'infracciones', 'estado_vehiculo', 'fotodeteccion', 'licencias', 'accidentes'
MODO_HEADLESS = False  # True para ejecutar sin interfaz gráfica

# Configuración de timeouts (segundos)
TIMEOUT_PAGINA = 5  # Tiempo de espera para carga de página
TIMEOUT_ELEMENTOS = 10  # Tiempo de espera para elementos
TIMEOUT_BUSQUEDA = 8  # Tiempo máximo de espera para resultados

# Configuración de archivos
GUARDAR_JSON = True  # Guardar datos en formato JSON
GUARDAR_SCREENSHOT = True  # Guardar screenshot de resultados

# Configuración de logging
NIVEL_LOG = "INFO"  # DEBUG, INFO, WARNING, ERROR

# URL del portal
URL_PORTAL = "https://comp.transitoitagui.gov.co/portal/qits/menuPrincipalPortal?execution=e2s1"

