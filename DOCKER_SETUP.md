# 🐳 Docker Setup для бота Почемуландия

## Установка Docker

### Для macOS:
1. Скачайте и установите [Docker Desktop](https://www.docker.com/products/docker-desktop/)
2. Запустите Docker Desktop
3. Дождитесь, когда Docker Engine запустится (значок в трее станет зеленым)

### Для Linux (Ubuntu/Debian):
```bash
sudo apt-get update
sudo apt-get install docker.io docker-compose
sudo usermod -aG docker $USER
# Перезапустите терминал или выполните: newgrp docker
```

## Запуск бота в Docker

### 1. Сборка образа
```bash
docker compose build
```

### 2. Запуск бота
```bash
docker compose up -d
```

### 3. Просмотр логов
```bash
docker compose logs -f bot
```

### 4. Остановка бота
```bash
docker compose down
```

## Структура файлов

- `Dockerfile` - инструкции для сборки образа
- `docker-compose.yml` - конфигурация контейнера
- `.dockerignore` - файлы, исключаемые из образа
- `.env` - переменные окружения (не попадает в образ)

## Особенности

✅ **Безопасность**: `.env` файл монтируется, но не входит в образ  
✅ **Логи**: Все логи сохраняются в папку `./logs` на хосте  
✅ **Автоперезапуск**: Контейнер автоматически перезапускается при сбоях  
✅ **FFmpeg**: Установлен для работы с аудио файлами  

## Проверка работы

После запуска в логах должно появиться:
```
INFO | aiogram.dispatcher | Start polling for bot @pochemulandia_bot
```

Отправьте `/start` в Telegram боту для проверки функциональности. 