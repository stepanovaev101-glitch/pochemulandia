FROM python:3.11-slim
WORKDIR /app

# 1.1 Системные зависимости (mp3-кодеки и т.п.)
RUN apt-get update && \
    apt-get install -y --no-install-recommends ffmpeg && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

# 1.2 Копируем requirements и ставим
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 1.3 Копируем исходники
COPY . .

# 1.4 Запуск
CMD ["python", "pochemulandia_bot_with_db.py"] 