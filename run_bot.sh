#!/bin/bash

echo "🤖 Запуск бота Почемуландия..."

# Проверяем, есть ли уже запущенный процесс
if pgrep -f "pochemulandia_bot.py" > /dev/null; then
    echo "⚠️  Бот уже запущен! Останавливаем..."
    pkill -f "pochemulandia_bot.py"
    sleep 2
fi

# Активируем виртуальное окружение и запускаем бота
echo "🚀 Запускаем бота..."
source venv/bin/activate && python3 pochemulandia_bot.py 