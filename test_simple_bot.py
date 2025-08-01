#!/usr/bin/env python3
"""
Простой тестовый бот для диагностики проблем
"""

import asyncio
import logging
import os
import sys
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.exceptions import TelegramConflictError, TelegramNetworkError

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Загружаем переменные окружения
load_dotenv()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Простая команда start"""
    await message.answer("Привет! Я тестовый бот. Работаю! ✅")

@dp.message()
async def echo(message: types.Message):
    """Эхо-ответ"""
    await message.answer(f"Получил: {message.text}")

async def main():
    """Главная функция"""
    logger.info("Запуск тестового бота...")
    
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не найден!")
        return
    
    try:
        # Проверяем подключение к боту
        bot_info = await bot.get_me()
        logger.info(f"Бот подключен: @{bot_info.username} (ID: {bot_info.id})")
        
        # Запускаем бота
        await dp.start_polling(bot)
        
    except TelegramConflictError as e:
        logger.error("🔴 КОНФЛИКТ: Где-то еще запущен бот с этим токеном!")
        logger.error(f"Ошибка: {e}")
        logger.error("Проверьте:")
        logger.error("1. n8n workflow - остановите его")
        logger.error("2. Другие процессы Python с этим ботом")
        logger.error("3. Веб-хуки")
        logger.error("4. Другие экземпляры бота")
        logger.error("Программа завершается...")
        sys.exit(1)
    except TelegramNetworkError as e:
        logger.error("🔴 СЕТЕВАЯ ОШИБКА: Проблемы с подключением к Telegram!")
        logger.error(f"Ошибка: {e}")
        logger.error("Проверьте интернет-соединение")
        sys.exit(1)
    except Exception as e:
        logger.error(f"🔴 НЕИЗВЕСТНАЯ ОШИБКА: {e}")
        logger.error(f"Тип ошибки: {type(e).__name__}")
        sys.exit(1)
    
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main()) 