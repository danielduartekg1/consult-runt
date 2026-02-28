# Dockerfile para Cloud Run
FROM python:3.12-slim

# Variables de entorno
ENV PYTHONUNBUFFERED=1 \
    DEBIAN_FRONTEND=noninteractive \
    DISPLAY=:99 \
    PORT=8080

# Instalar dependencias del sistema necesarias para Chrome y Tesseract
RUN apt-get update && apt-get install -y \
    wget \
    gnupg \
    unzip \
    curl \
    ca-certificates \
    fonts-liberation \
    libasound2 \
    libglib2.0-0 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libatspi2.0-0 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libgtk-3-0 \
    libxi6 \
    libxss1 \
    libx11-xcb1 \
    libnspr4 \
    libnss3 \
    libwayland-client0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    xdg-utils \
    libu2f-udev \
    libvulkan1 \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-spa \
    libtesseract-dev \
    && rm -rf /var/lib/apt/lists/*

# Chrome + ChromeDriver desde Chrome for Testing (misma versión = sin fallos de compatibilidad)
# Actualizar CHROME_CFT_VERSION cuando haga falta: https://googlechromelabs.github.io/chrome-for-testing/
ENV CHROME_CFT_VERSION=146.0.7680.31
RUN wget -q "https://storage.googleapis.com/chrome-for-testing-public/${CHROME_CFT_VERSION}/linux64/chrome-linux64.zip" -O /tmp/chrome.zip \
    && unzip -o /tmp/chrome.zip -d /opt \
    && mv /opt/chrome-linux64 /opt/chrome \
    && chmod +x /opt/chrome/chrome \
    && wget -q "https://storage.googleapis.com/chrome-for-testing-public/${CHROME_CFT_VERSION}/linux64/chromedriver-linux64.zip" -O /tmp/chromedriver.zip \
    && unzip -o /tmp/chromedriver.zip -d /tmp \
    && mv /tmp/chromedriver-linux64/chromedriver /usr/local/bin/chromedriver \
    && chmod +x /usr/local/bin/chromedriver \
    && rm -rf /tmp/chrome.zip /tmp/chromedriver.zip /tmp/chromedriver-linux64

# Crear directorio de trabajo
WORKDIR /app

# Copiar requirements y instalar dependencias de Python
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

# Copiar el código de la aplicación
COPY . .

# Entrypoint: ejecuta init_admin_user (solo crea admin si no hay usuarios) y luego la API
RUN chmod +x /app/docker-entrypoint.sh

# Exponer el puerto (Cloud Run inyecta PORT=8080; en local se puede definir en .env)
EXPOSE 8080

ENTRYPOINT ["/app/docker-entrypoint.sh"]

