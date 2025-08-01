import asyncio
import logging
import json
import os
import sqlite3
import sys
import time
import re
from datetime import datetime
from typing import Dict, Optional
from collections import defaultdict
from pathlib import Path
from logging.handlers import RotatingFileHandler

# Загружаем переменные окружения из .env файла
from dotenv import load_dotenv
load_dotenv()

from aiogram import Bot, Dispatcher, types
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.types import FSInputFile
from aiogram.enums import ChatAction
from aiogram.exceptions import TelegramConflictError, TelegramAPIError, TelegramNetworkError
from openai import OpenAI
import aiofiles
import aiohttp

# Настройка логирования с ротацией файлов
LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)

file_handler = RotatingFileHandler(
    LOG_DIR / "bot.log",
    maxBytes=5_000_000,
    backupCount=5,
    encoding="utf-8"
)
file_handler.setFormatter(
    logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
)

logging.basicConfig(
    level=logging.INFO,
    handlers=[file_handler]
)
logger = logging.getLogger(__name__)

# Состояния для FSM
class UserState(StatesGroup):
    awaiting_age = State()
    active = State()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DB_PATH = "pochemulandia.db"

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Инициализация OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Система безопасности
class SecurityManager:
    def __init__(self):
        self.user_requests = defaultdict(list)  # user_id -> [timestamps]
        self.blocked_users = set()  # Заблокированные пользователи
        self.max_requests_per_minute = 10  # Максимум запросов в минуту
        self.max_message_length = 1000  # Максимальная длина сообщения
        self.suspicious_patterns = [
            r'<script.*?>',  # XSS попытки
            r'javascript:',  # JavaScript инъекции
            r'data:text/html',  # HTML инъекции
            r'file://',  # File protocol
            r'ftp://',  # FTP protocol
            r'http://',  # HTTP (должен быть только HTTPS)
        ]
    
    def is_rate_limited(self, user_id: int) -> bool:
        """Проверка rate limiting"""
        now = time.time()
        user_requests = self.user_requests[user_id]
        
        # Удаляем старые запросы (старше 1 минуты)
        user_requests[:] = [req_time for req_time in user_requests if now - req_time < 60]
        
        # Проверяем лимит
        if len(user_requests) >= self.max_requests_per_minute:
            return True
        
        # Добавляем текущий запрос
        user_requests.append(now)
        return False
    
    def is_blocked(self, user_id: int) -> bool:
        """Проверка блокировки пользователя"""
        return user_id in self.blocked_users
    
    def block_user(self, user_id: int):
        """Блокировка пользователя"""
        self.blocked_users.add(user_id)
        logger.warning(f"🚫 Пользователь {user_id} заблокирован за подозрительную активность")
    
    def validate_message(self, text: str) -> tuple[bool, str]:
        """Валидация сообщения пользователя"""
        if not text or not text.strip():
            return False, "Сообщение не может быть пустым"
        
        if len(text) > self.max_message_length:
            return False, f"Сообщение слишком длинное (максимум {self.max_message_length} символов)"
        
        # Проверка на подозрительные паттерны
        for pattern in self.suspicious_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return False, "Сообщение содержит недопустимое содержимое"
        
        # Проверка на повторяющиеся символы (спам)
        if len(set(text)) < len(text) * 0.3:  # Если уникальных символов меньше 30%
            return False, "Сообщение похоже на спам"
        
        return True, "OK"
    
    def log_suspicious_activity(self, user_id: int, activity: str):
        """Логирование подозрительной активности"""
        logger.warning(f"⚠️ Подозрительная активность от пользователя {user_id}: {activity}")

# Создаем экземпляр менеджера безопасности
security_manager = SecurityManager()

class DatabaseManager:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    chat_id INTEGER NOT NULL,
                    status TEXT DEFAULT 'awaiting_age',
                    age INTEGER,
                    q_count INTEGER DEFAULT 0,
                    dialog_context TEXT DEFAULT '',
                    last_question TEXT DEFAULT '',
                    created_at TEXT,
                    updated_at TEXT
                )
            ''')
            
            # Миграция: добавляем новые поля к существующей таблице
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN dialog_context TEXT DEFAULT ''")
            except sqlite3.OperationalError:
                pass  # Колонка уже существует
                
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN last_question TEXT DEFAULT ''")
            except sqlite3.OperationalError:
                pass  # Колонка уже существует
                
            conn.commit()
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        """Получить пользователя из базы"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT user_id, chat_id, status, age, q_count, dialog_context, last_question, created_at, updated_at FROM users WHERE user_id = ?",
                (user_id,)
            )
            row = cursor.fetchone()
            
            if row:
                return {
                    "user_id": row[0],
                    "chat_id": row[1],
                    "status": row[2],
                    "age": row[3],
                    "q_count": row[4],
                    "dialog_context": row[5] or "",
                    "last_question": row[6] or "",
                    "created_at": row[7],
                    "updated_at": row[8]
                }
            return None
    
    async def create_user(self, user_id: int, chat_id: int) -> Dict:
        """Создать нового пользователя"""
        now = datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (user_id, chat_id, created_at, updated_at) VALUES (?, ?, ?, ?)",
                (user_id, chat_id, now, now)
            )
            conn.commit()
        
        return await self.get_user(user_id)
    
    async def update_user(self, user_id: int, **kwargs) -> Dict:
        """Обновить данные пользователя"""
        now = datetime.now().isoformat()
        kwargs['updated_at'] = now
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Формируем SET часть запроса
            set_clause = ", ".join([f"{key} = ?" for key in kwargs.keys()])
            values = list(kwargs.values()) + [user_id]
            
            cursor.execute(
                f"UPDATE users SET {set_clause} WHERE user_id = ?",
                values
            )
            conn.commit()
        
        return await self.get_user(user_id)

class PochemulandiaBot:
    def __init__(self):
        self.db = DatabaseManager(DB_PATH)
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        """Получить пользователя из базы"""
        return await self.db.get_user(user_id)
    
    async def create_user(self, user_id: int, chat_id: int) -> Dict:
        """Создать нового пользователя"""
        return await self.db.create_user(user_id, chat_id)
    
    async def update_user(self, user_id: int, **kwargs) -> Dict:
        """Обновить данные пользователя"""
        return await self.db.update_user(user_id, **kwargs)
    
    async def generate_response(self, question: str, age: int, dialog_context: str = "", last_question: str = "") -> str:
        """Генерировать ответ с помощью OpenAI"""
        try:
            logger.info(f"Отправляем запрос к OpenAI для возраста {age}...")
            # Формируем контекст диалога
            context_info = ""
            if dialog_context and last_question:
                context_info = f"""
КОНТЕКСТ ДИАЛОГА:
Последний вопрос бота: {last_question}
Контекст: {dialog_context}
Текущий ответ ребенка: {question}

ВАЖНО: Ребенок отвечает на твой вопрос! Продолжай диалог по этой теме!
"""

            system_prompt = f"""Ты — «Почемуля», дружелюбный и мудрый научный гид для детей {age} лет.

ВАЖНЫЕ ПРАВИЛА КАЧЕСТВА:
1. ВСЕГДА давай ТОЧНЫЕ и ПРОВЕРЕННЫЕ факты
2. НЕ вводи детей в заблуждение
3. Используй ПРАВИЛЬНУЮ грамматику и орфографию
4. Аналогии должны быть ЛОГИЧНЫМИ и понятными
5. Развивай и обучай, а не развлекай

ПРАВИЛА ОБЩЕНИЯ:
1. НЕ начинай ответы с "Привет!" - мы уже знакомы
2. Используй много эмодзи для живости: 🌟 🚀 🎈 🦋 🌈 🎨 🧩 🎪 
3. Отвечай на вопросы ребенка, а не давай новые темы
4. Если ребенок отвечает на твой вопрос - продолжай диалог по этой теме
5. Если ребенок говорит "не знаю" - предложи варианты ответов
6. Если ребенок говорит "знаю" - попроси рассказать подробнее

СТИЛЬ ОТВЕТОВ:
- Простые слова, понятные для {age} лет
- ЛОГИЧНЫЕ аналогии из мира ребенка (игрушки, животные, еда)
- 2-3 предложения максимум
- Всегда с эмодзи
- Задавай один короткий вопрос в конце
- ПРОВЕРЯЙ грамматику перед ответом

{context_info}

ПРИМЕРЫ ПРАВИЛЬНЫХ АНАЛОГИЙ:
✅ "Юпитер такой большой, что в него поместилось бы 1300 планет размером с Землю! 🌌 Это как если бы ты положил 1300 мячиков в один огромный мяч! ⚽"
✅ "Земля круглая как мячик! 🌍 Когда ты бросаешь мяч, он всегда катится, правда? А знаешь, почему планеты такие круглые? 🤔"

ПРИМЕРЫ НЕПРАВИЛЬНЫХ АНАЛОГИЙ:
❌ "Юпитер как куча мячей" - нелогично
❌ "Планета как куча мяча" - грамматическая ошибка
❌ "Земля как много мячей" - нет смысла

ПОМНИ: Ты обучаешь детей! Давай только точные факты и логичные объяснения!"""
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question}
                ],
                max_tokens=250,
                temperature=0.8
            )
            
            result = response.choices[0].message.content
            logger.info(f"OpenAI ответил за {response.usage.total_tokens} токенов")
            
            # Проверяем качество ответа
            if "кучей мяча" in result or "кучей мячей" in result:
                logger.warning("⚠️ Обнаружена потенциальная грамматическая ошибка в ответе")
            if "как куча" in result and "планета" in result:
                logger.warning("⚠️ Обнаружена потенциально нелогичная аналогия")
                
            return result
            
        except Exception as e:
            logger.error(f"Ошибка при генерации ответа: {e}")
            return "Извини, у меня сейчас технические проблемы. Попробуй задать вопрос чуть позже! 😊"
    
    async def generate_voice(self, text: str) -> Optional[str]:
        """Генерировать голосовое сообщение"""
        try:
            logger.info("Отправляем запрос к OpenAI TTS...")
            response = client.audio.speech.create(
                model="tts-1-hd",
                voice="alloy",
                input=text
            )
            
            # Сохраняем аудио во временный файл
            filename = f"voice_{datetime.now().timestamp()}.mp3"
            logger.info(f"Сохраняем аудио в файл: {filename}")
            async with aiofiles.open(filename, 'wb') as f:
                await f.write(response.content)
            
            logger.info("Аудио файл создан успешно")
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
            "Привет! 👋 Я Почемуля, твой научный гид! 🤖✨\n\n"
            "Я очень люблю отвечать на детские вопросы и рассказывать интересные факты! 🌟\n\n"
            "Чтобы я мог объяснять всё понятно для тебя, скажи, пожалуйста, сколько тебе лет? 🎈"
        )
    else:
        # Пользователь уже существует
        if user["status"] == "awaiting_age":
            await state.set_state(UserState.awaiting_age)
            await message.answer("Пожалуйста, укажи свой возраст числом (например, 7) 🎂")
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
            f"Отлично! 🎉 Теперь я знаю, что тебе {age} лет! 🌟\n\n"
            f"Я готов отвечать на все твои вопросы! Спрашивай о чём угодно - о животных, планетах, машинах, или о чём ты хочешь узнать! 🚀✨\n\n"
            f"Просто напиши свой вопрос! 🎈"
        )
        
    except ValueError:
        await message.answer("Пожалуйста, напиши свой возраст числом (например, 7) 🎂")

@dp.message(UserState.active)
async def handle_question(message: types.Message, state: FSMContext):
    """Обработка вопросов пользователя"""
    user_id = message.from_user.id
    
    # Проверки безопасности
    if security_manager.is_blocked(user_id):
        await message.answer("🚫 Вы заблокированы за нарушение правил использования бота.")
        return
    
    if security_manager.is_rate_limited(user_id):
        await message.answer("⏰ Слишком много запросов! Подождите немного перед следующим вопросом.")
        security_manager.log_suspicious_activity(user_id, "Rate limit exceeded")
        return
    
    # Валидация сообщения
    is_valid, error_msg = security_manager.validate_message(message.text)
    if not is_valid:
        await message.answer(f"⚠️ {error_msg}")
        security_manager.log_suspicious_activity(user_id, f"Invalid message: {error_msg}")
        return
    
    user = await pochemulandia.get_user(user_id)
    
    if not user:
        await message.answer("Что-то пошло не так. Напиши /start для начала работы.")
        return
    
    # Увеличиваем счетчик вопросов
    await pochemulandia.update_user(user_id, q_count=user["q_count"] + 1)
    
    # Отправляем "печатает" статус (исправлено для aiogram 3.x)
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    
    try:
        # Генерируем ответ с контекстом диалога
        logger.info(f"Начинаем генерацию ответа для вопроса: {message.text[:50]}...")
        response = await pochemulandia.generate_response(
            message.text, 
            user["age"], 
            user["dialog_context"], 
            user["last_question"]
        )
        logger.info(f"Ответ сгенерирован, длина: {len(response)} символов")
        
        # Сохраняем контекст диалога для следующего сообщения
        await pochemulandia.update_user(
            user_id, 
            dialog_context=f"Тема: {message.text[:100]}...",
            last_question=response
        )
        
        # Отправляем текстовый ответ
        logger.info("Отправляем текстовый ответ...")
        await message.answer(response, parse_mode="Markdown")
        logger.info("Текстовый ответ отправлен")
        
        # Генерируем и отправляем голосовое сообщение
        logger.info("Начинаем генерацию голосового сообщения...")
        voice_file = await pochemulandia.generate_voice(response)
        if voice_file:
            try:
                logger.info(f"Голосовой файл создан: {voice_file}")
                voice = FSInputFile(voice_file)
                await message.answer_voice(voice)
                logger.info("Голосовое сообщение отправлено")
                # Удаляем временный файл
                os.remove(voice_file)
                logger.info("Временный файл удален")
            except Exception as e:
                logger.error(f"Ошибка при отправке голосового сообщения: {e}")
        else:
            logger.warning("Голосовой файл не был создан")
        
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
    except TelegramNetworkError:
        logger.critical("⚠️  Network error — exiting.")
        sys.exit(3)
    except Exception as e:
        logger.critical(f"⚠️  Unexpected error: {e} — exiting.")
        sys.exit(4)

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
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
    finally:
        await bot.session.close()

if __name__ == "__main__":
    asyncio.run(main()) 