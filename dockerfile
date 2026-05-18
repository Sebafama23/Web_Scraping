FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

WORKDIR /app

# Evita archivos .pyc y permite ver logs en tiempo real
ENV PYTHONDONTWRITEBYTECODE 1
ENV PYTHONUNBUFFERED 1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Instalamos el binario de Chromium (es más ligero que bajar todos los navegadores)
RUN playwright install chromium

COPY . .

CMD ["python", "src/bot_orquestador.py"]