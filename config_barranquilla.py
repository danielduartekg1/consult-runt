# Configuración del Portal de Barranquilla Scraper

# Configuración principal
PLACA_CONSULTAR = "NFQ469"  # Cambiar por la placa que desees consultar
CEDULA_CONSULTAR = "1234567890"  # Cambiar por la cédula que desees consultar
TIPO_CONSULTA = "placa"  # 'placa' o 'cedula'
MODO_HEADLESS = False  # True para ejecutar sin interfaz gráfica

# Configuración de timeouts (segundos)
TIMEOUT_ANGULARJS = 30  # Tiempo de espera para AngularJS
TIMEOUT_ELEMENTOS = 30  # Tiempo de espera para elementos
TIMEOUT_BUSQUEDA = 5  # Tiempo de espera después de búsqueda

# Configuración de archivos
GUARDAR_JSON = True  # Guardar datos en formato JSON
GUARDAR_SCREENSHOT = True  # Guardar screenshot de resultados

# Configuración de logging
NIVEL_LOG = "INFO"  # DEBUG, INFO, WARNING, ERROR

# URL del portal
URL_PORTAL = "https://portal.barranquilla.gov.co:8181/ConsultaEstadoCuenta/#/"

