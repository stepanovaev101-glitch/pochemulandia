#!/usr/bin/env python3
"""
Тестовый скрипт для проверки функциональности бота
"""

import asyncio
import os
from dotenv import load_dotenv
from openai import OpenAI

# Загружаем переменные окружения
load_dotenv()

# Проверяем наличие токенов
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

async def test_openai_connection():
    """Тестируем подключение к OpenAI"""
    print("🔍 Тестирование подключения к OpenAI...")
    
    if not OPENAI_API_KEY:
        print("❌ OPENAI_API_KEY не найден в .env файле")
        return False
    
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        
        # Тестируем простой запрос
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "user", "content": "Привет! Как дела?"}
            ],
            max_tokens=50
        )
        
        print("✅ Подключение к OpenAI успешно!")
        print(f"📝 Ответ: {response.choices[0].message.content}")
        return True
        
    except Exception as e:
        print(f"❌ Ошибка подключения к OpenAI: {e}")
        return False

async def test_voice_generation():
    """Тестируем генерацию голоса"""
    print("\n🔊 Тестирование генерации голоса...")
    
    try:
        client = OpenAI(api_key=OPENAI_API_KEY)
        
        response = client.audio.speech.create(
            model="tts-1-hd",
            voice="alloy",
            input="Привет! Это тестовое голосовое сообщение."
        )
        
        # Сохраняем тестовый файл
        filename = "test_voice.mp3"
        with open(filename, 'wb') as f:
            f.write(response.content)
        
        print(f"✅ Голосовое сообщение создано: {filename}")
        print(f"📏 Размер файла: {len(response.content)} байт")
        
        # Удаляем тестовый файл
        os.remove(filename)
        print("🗑️ Тестовый файл удален")
        
        return True
        
    except Exception as e:
        print(f"❌ Ошибка генерации голоса: {e}")
        return False

def test_configuration():
    """Проверяем конфигурацию"""
    print("⚙️ Проверка конфигурации...")
    
    issues = []
    
    if not BOT_TOKEN:
        issues.append("BOT_TOKEN не найден")
    else:
        print("✅ BOT_TOKEN найден")
    
    if not OPENAI_API_KEY:
        issues.append("OPENAI_API_KEY не найден")
    else:
        print("✅ OPENAI_API_KEY найден")
    
    if issues:
        print(f"❌ Проблемы с конфигурацией: {', '.join(issues)}")
        return False
    
    print("✅ Конфигурация корректна")
    return True

async def main():
    """Главная функция тестирования"""
    print("🧪 Запуск тестов бота Почемуландия...\n")
    
    # Проверяем конфигурацию
    if not test_configuration():
        print("\n❌ Исправьте проблемы с конфигурацией и попробуйте снова")
        return
    
    # Тестируем OpenAI
    openai_ok = await test_openai_connection()
    
    # Тестируем генерацию голоса
    voice_ok = await test_voice_generation()
    
    print("\n" + "="*50)
    print("📊 РЕЗУЛЬТАТЫ ТЕСТИРОВАНИЯ:")
    print("="*50)
    print(f"🔧 Конфигурация: ✅")
    print(f"🧠 OpenAI API: {'✅' if openai_ok else '❌'}")
    print(f"🔊 Генерация голоса: {'✅' if voice_ok else '❌'}")
    
    if openai_ok and voice_ok:
        print("\n🎉 Все тесты пройдены! Бот готов к запуску.")
        print("🚀 Запустите бота командой: python pochemulandia_bot_with_db.py")
    else:
        print("\n⚠️ Некоторые тесты не пройдены. Проверьте настройки.")

if __name__ == "__main__":
    asyncio.run(main()) 