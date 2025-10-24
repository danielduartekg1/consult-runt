# Configuración del Portal de Movilidad Scraper

# Configuración principal
PLACA_CONSULTAR = "NFQ469"  # Cambiar por la placa que desees consultar
MODO_HEADLESS = False       # True para ejecutar sin interfaz gráfica

# Configuración de timeouts (segundos)
TIMEOUT_ANGULARJS = 30      # Tiempo de espera para AngularJS
TIMEOUT_ELEMENTOS = 30       # Tiempo de espera para elementos
TIMEOUT_BUSQUEDA = 5         # Tiempo de espera después de búsqueda

# Configuración de archivos
GUARDAR_JSON = True          # Guardar datos en formato JSON
GUARDAR_CSV = True           # Guardar datos en formato CSV
GUARDAR_TXT = True           # Guardar datos en formato TXT
GUARDAR_SCREENSHOT = True    # Guardar screenshot de resultados

# Configuración de logging
NIVEL_LOG = "INFO"           # DEBUG, INFO, WARNING, ERROR
