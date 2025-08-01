#!/bin/bash

echo "🚀 Установка бота Почемуландия..."

# Проверяем наличие Python
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 не найден. Установите Python 3.8+ и попробуйте снова."
    exit 1
fi

echo "✅ Python найден: $(python3 --version)"

# Создаем виртуальное окружение
echo "📦 Создание виртуального окружения..."
python3 -m venv venv

# Активируем виртуальное окружение
echo "🔧 Активация виртуального окружения..."
source venv/bin/activate

# Обновляем pip
echo "⬆️ Обновление pip..."
pip install --upgrade pip

# Устанавливаем зависимости
echo "📚 Установка зависимостей..."
pip install -r requirements.txt

# Проверяем наличие .env файла
if [ ! -f .env ]; then
    echo "📝 Создание файла конфигурации..."
    cp config.env.example .env
    echo "⚠️  ВНИМАНИЕ: Отредактируйте файл .env и добавьте ваши токены!"
    echo "   - BOT_TOKEN: получите у @BotFather в Telegram"
    echo "   - OPENAI_API_KEY: получите на https://platform.openai.com/api-keys"
else
    echo "✅ Файл .env уже существует"
fi

echo ""
echo "🎉 Установка завершена!"
echo ""
echo "📋 Следующие шаги:"
echo "1. Отредактируйте файл .env и добавьте ваши токены"
echo "2. Запустите бота командой:"
echo "   source venv/bin/activate && python pochemulandia_bot_with_db.py"
echo ""
echo "📖 Подробная документация в файле README.md" 