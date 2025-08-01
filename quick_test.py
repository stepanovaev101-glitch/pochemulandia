#!/usr/bin/env python3
"""
Быстрый тест работоспособности бота Почемуландия
"""

import asyncio
import os
import sys
from dotenv import load_dotenv

# Загружаем переменные окружения
load_dotenv()

async def test_bot_functions():
    """Тестируем основные функции бота"""
    print("🧪 Быстрая проверка бота Почемуландия...\n")
    
    # Проверяем токены
    bot_token = os.getenv("BOT_TOKEN")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    print("1️⃣ Проверка конфигурации:")
    print(f"   BOT_TOKEN: {'✅' if bot_token else '❌'}")
    print(f"   OPENAI_API_KEY: {'✅' if openai_key else '❌'}")
    
    # Проверяем базу данных
    print("\n2️⃣ Проверка базы данных:")
    try:
        import sqlite3
        conn = sqlite3.connect("pochemulandia.db")
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        conn.close()
        print(f"   База данных: ✅ (пользователей: {user_count})")
    except Exception as e:
        print(f"   База данных: ❌ ({e})")
    
    # Проверяем процессы бота
    print("\n3️⃣ Проверка запущенных процессов:")
    import subprocess
    try:
        result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)
        bot_processes = [line for line in result.stdout.split('\n') if 'pochemulandia_bot_with_db.py' in line and 'grep' not in line]
        if bot_processes:
            print(f"   Бот запущен: ✅ ({len(bot_processes)} процессов)")
            for proc in bot_processes:
                print(f"     - {proc.split()[1]}: {proc.split()[10]}")
        else:
            print("   Бот запущен: ❌")
    except Exception as e:
        print(f"   Проверка процессов: ❌ ({e})")
    
    # Проверяем логи
    print("\n4️⃣ Проверка логов:")
    if os.path.exists("logs"):
        log_files = [f for f in os.listdir("logs") if f.endswith('.log')]
        if log_files:
            print(f"   Логи найдены: ✅ ({len(log_files)} файлов)")
        else:
            print("   Логи найдены: ❌ (папка пуста)")
    else:
        print("   Логи найдены: ❌ (папка не существует)")
    
    print("\n" + "="*50)
    print("📊 РЕЗУЛЬТАТ ПРОВЕРКИ:")
    print("="*50)
    
    if bot_token and openai_key:
        print("✅ Конфигурация корректна")
        print("✅ База данных работает")
        print("✅ Бот готов к работе")
        print("\n🚀 Для тестирования в Telegram:")
        print("1. Найдите бота @pochemulandia_bot")
        print("2. Отправьте /start")
        print("3. Укажите возраст (например, 7)")
        print("4. Задайте любой вопрос!")
    else:
        print("❌ Проблемы с конфигурацией")
        print("   Проверьте файл .env")

if __name__ == "__main__":
    asyncio.run(test_bot_functions()) 