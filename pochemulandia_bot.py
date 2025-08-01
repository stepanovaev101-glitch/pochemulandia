import asyncio
import logging
import json
import os
import sys
from datetime import datetime
from typing import Dict, Optional

from aiogram import Bot, Dispatcher, types
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.types import FSInputFile
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramConflictError, TelegramAPIError
from openai import OpenAI
import aiofiles
import aiohttp

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Состояния для FSM
class UserState(StatesGroup):
    awaiting_age = State()
    active = State()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Хранилище пользователей (в продакшене лучше использовать базу данных)
users_db: Dict[int, Dict] = {}

# Инициализация OpenAI
client = OpenAI(api_key=OPENAI_API_KEY)

class PochemulandiaBot:
    def __init__(self):
        self.users_db = users_db
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        """Получить пользователя из базы"""
        return self.users_db.get(user_id)
    
    async def create_user(self, user_id: int, chat_id: int) -> Dict:
        """Создать нового пользователя"""
        user_data = {
            "user_id": user_id,
            "chat_id": chat_id,
            "status": "awaiting_age",
            "age": None,
            "q_count": 0,
            "created_at": datetime.now().isoformat()
        }
        self.users_db[user_id] = user_data
        return user_data
    
    async def update_user(self, user_id: int, **kwargs) -> Dict:
        """Обновить данные пользователя"""
        if user_id in self.users_db:
            self.users_db[user_id].update(kwargs)
        return self.users_db[user_id]
    
    async def generate_response(self, question: str, age: int) -> str:
        """Генерировать ответ с помощью OpenAI"""
        try:
            system_prompt = f"""Ты — «Почемуля», дружелюбный и мудрый научный гид для детей. 
            Твоя задача — отвечать на вопросы просто и увлекательно. 
            Используй аналогии из мира, понятного ребёнку {age} лет (животные, игрушки, еда). 
            Объясняй сложные вещи через простые примеры. 
            Твой ответ должен быть не длиннее 100-120 слов. 
            Говори, как добрый наставник. 
            Всегда завершай свой ответ интригующей фразой «А знаешь ли ты, что…» и задавай короткий встречный вопрос по теме, чтобы вовлечь ребёнка в диалог."""
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question}
                ],
                max_tokens=300,
                temperature=0.7
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Ошибка при генерации ответа: {e}")
            return "Извини, у меня сейчас технические проблемы. Попробуй задать вопрос чуть позже! 😊"
    
    async def generate_voice(self, text: str) -> Optional[str]:
        """Генерировать голосовое сообщение"""
        try:
            response = client.audio.speech.create(
                model="tts-1-hd",
                voice="alloy",
                input=text
            )
            
            # Сохраняем аудио во временный файл
            filename = f"voice_{datetime.now().timestamp()}.mp3"
            async with aiofiles.open(filename, 'wb') as f:
                await f.write(response.content)
            
            return filename
            
        except Exception as e:
            logger.error(f"Ошибка при генерации голоса: {e}")
            return None

# Создаем экземпляр бота
pochemulandia = PochemulandiaBot()

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Обработка команды /start"""
    user_id = message.from_user.id
    chat_id = message.chat.id
    
    # Проверяем, существует ли пользователь
    user = await pochemulandia.get_user(user_id)
    
    if not user:
        # Создаем нового пользователя
        await pochemulandia.create_user(user_id, chat_id)
        await state.set_state(UserState.awaiting_age)
        
        await message.answer(
            "Привет! Я Почемуля, твой научный гид. 🤖✨\n\n"
            "Чтобы я мог объяснять всё понятно, скажи, пожалуйста, сколько тебе лет?"
        )
    else:
        # Пользователь уже существует
        if user["status"] == "awaiting_age":
            await state.set_state(UserState.awaiting_age)
            await message.answer("Пожалуйста, укажи свой возраст числом (например, 7)")
        else:
            await state.set_state(UserState.active)
            await message.answer(
                f"С возвращением! Я готов отвечать на твои вопросы. Спрашивай что угодно! 🚀"
            )

@dp.message(UserState.awaiting_age)
async def handle_age_input(message: types.Message, state: FSMContext):
    """Обработка ввода возраста"""
    user_id = message.from_user.id
    
    try:
        age = int(message.text)
        if age < 1 or age > 18:
            await message.answer("Пожалуйста, укажи возраст от 1 до 18 лет 😊")
            return
        
        # Обновляем пользователя
        await pochemulandia.update_user(
            user_id, 
            age=age, 
            status="active"
        )
        await state.set_state(UserState.active)
        
        await message.answer(
            f"Отлично, спасибо! Теперь я знаю, что тебе {age} лет. "
            "Я готов отвечать на твои вопросы. Спрашивай что угодно! 🌟"
        )
        
    except ValueError:
        await message.answer("Пожалуйста, напиши свой возраст числом (например, 7)")

@dp.message(UserState.active)
async def handle_question(message: types.Message, state: FSMContext):
    """Обработка вопросов пользователя"""
    user_id = message.from_user.id
    user = await pochemulandia.get_user(user_id)
    
    if not user:
        await message.answer("Что-то пошло не так. Напиши /start для начала работы.")
        return
    
    # Увеличиваем счетчик вопросов
    await pochemulandia.update_user(user_id, q_count=user["q_count"] + 1)
    
    # Отправляем "печатает" статус (исправлено для aiogram 3.x)
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    
    try:
        # Генерируем ответ
        response = await pochemulandia.generate_response(message.text, user["age"])
        
        # Отправляем текстовый ответ
        await message.answer(response, parse_mode="Markdown")
        
        # Генерируем и отправляем голосовое сообщение
        voice_file = await pochemulandia.generate_voice(response)
        if voice_file:
            try:
                voice = FSInputFile(voice_file)
                await message.answer_voice(voice)
                # Удаляем временный файл
                os.remove(voice_file)
            except Exception as e:
                logger.error(f"Ошибка при отправке голосового сообщения: {e}")
        
    except Exception as e:
        logger.error(f"Ошибка при обработке вопроса: {e}")
        await message.answer(
            "Извини, у меня сейчас технические проблемы. Попробуй задать вопрос чуть позже! 😊"
        )

@dp.message()
async def handle_unknown(message: types.Message, state: FSMContext):
    """Обработка неизвестных сообщений"""
    current_state = await state.get_state()
    
    if current_state is None:
        await message.answer(
            "Привет! Напиши /start, чтобы начать общение со мной! 🤖"
        )
    else:
        await message.answer(
            "Я не понимаю это сообщение. Задай мне вопрос, и я постараюсь на него ответить! 😊"
        )

# ------------------------------------------------------------------
# Безопасный запуск polling: при 409 Conflict (вторая копия бота)
# завершаем программу, чтобы не висеть в бесконечном цикле.
async def run_polling_once(dp, bot):
    try:
        await dp.start_polling(bot)
    except TelegramConflictError:
        logger.critical("⚠️  Second bot instance detected — exiting.")
        sys.exit(1)
    except TelegramAPIError:
        logger.exception("Telegram API error — exiting.")
        sys.exit(2)

async def main():
    """Главная функция"""
    logger.info("Запуск бота Почемуландия...")
    
    # Проверяем наличие токенов
    if not BOT_TOKEN:
        logger.error("Не установлен BOT_TOKEN")
        return
    
    if not OPENAI_API_KEY:
        logger.error("Не установлен OPENAI_API_KEY")
        return
    
    try:
        # Запускаем бота
        await run_polling_once(dp, bot)
    except TelegramConflictError as e:
        logger.error(f"🔴 КОНФЛИКТ: Где-то еще запущен бот с этим токеном!")
        logger.error(f"Ошибка: {e}")
        logger.error("Проверьте:")
        logger.error("1. n8n workflow - остановите его")
        logger.error("2. Другие процессы Python с этим ботом")
        logger.error("3. Веб-хуки")
        logger.error("4. Другие экземпляры бота")
        logger.error("Программа завершается...")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main()) 