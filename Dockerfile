FROM python:3.11-slim

# Устанавливаем системные зависимости
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    wget \
    && rm -rf /var/lib/apt/lists/*

# Создаем рабочую директорию
WORKDIR /app

# Копируем файлы зависимостей
COPY requirements.txt .

# Устанавливаем Python зависимости
RUN pip install --no-cache-dir -r requirements.txt

# Копируем код приложения
COPY pochemulandia_bot.py .
COPY smart_local_responses.py .

# Создаем пользователя для безопасности
RUN useradd --create-home --shell /bin/bash botuser
RUN chown -R botuser:botuser /app
USER botuser

# Создаем директорию для логов
RUN mkdir -p /app/logs

# Открываем порт для веб-интерфейса
EXPOSE 8080

# Команда запуска
CMD ["python", "pochemulandia_bot.py"] 