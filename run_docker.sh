#!/bin/bash

# Скрипт для запуска бота Почемуландия в Docker

echo "🐳 Запуск бота Почемуландия в Docker..."

# Проверяем, установлен ли Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker не установлен!"
    echo "📥 Установите Docker Desktop: https://www.docker.com/products/docker-desktop/"
    exit 1
fi

# Проверяем, запущен ли Docker
if ! docker info &> /dev/null; then
    echo "❌ Docker не запущен!"
    echo "🚀 Запустите Docker Desktop и попробуйте снова"
    exit 1
fi

# Проверяем наличие .env файла
if [ ! -f ".env" ]; then
    echo "❌ Файл .env не найден!"
    echo "📝 Создайте .env файл с вашими токенами"
    exit 1
fi

echo "✅ Docker готов к работе"
echo "🔨 Собираем образ..."

# Собираем образ
docker compose build

if [ $? -eq 0 ]; then
    echo "✅ Образ собран успешно"
    echo "🚀 Запускаем бота..."
    
    # Запускаем бота
    docker compose up -d
    
    if [ $? -eq 0 ]; then
        echo "✅ Бот запущен!"
        echo "📋 Для просмотра логов выполните: docker compose logs -f bot"
        echo "🛑 Для остановки выполните: docker compose down"
    else
        echo "❌ Ошибка при запуске бота"
        exit 1
    fi
else
    echo "❌ Ошибка при сборке образа"
    exit 1
fi 