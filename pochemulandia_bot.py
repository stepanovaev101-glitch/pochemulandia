#!/usr/bin/env python3
"""
Простая и надежная версия бота Почемуландия
Без лишних сложностей, но с базовой безопасностью
"""

import asyncio
import logging
import os
import sqlite3
import sys
from datetime import datetime
from typing import Dict, Optional

# Загружаем переменные окружения
from dotenv import load_dotenv
load_dotenv()

from aiogram import Bot, Dispatcher, types
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command
from aiogram.types import FSInputFile
from aiogram.enums import ChatAction
from openai import OpenAI
import tempfile

# Импортируем умную систему локальных ответов
from smart_local_responses import smart_responses

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Состояния
class UserState(StatesGroup):
    awaiting_age = State()
    active = State()

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DB_PATH = "pochemulandia_simple.db"

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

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
            conn.commit()
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        """Получить пользователя"""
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
                    "dialog_context": row[5],
                    "last_question": row[6],
                    "created_at": row[7],
                    "updated_at": row[8]
                }
            return None
    
    async def create_user(self, user_id: int, chat_id: int) -> Dict:
        """Создать пользователя"""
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
        """Обновить пользователя"""
        now = datetime.now().isoformat()
        kwargs['updated_at'] = now
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            set_clause = ", ".join([f"{k} = ?" for k in kwargs.keys()])
            values = list(kwargs.values()) + [user_id]
            cursor.execute(f"UPDATE users SET {set_clause} WHERE user_id = ?", values)
            conn.commit()
        
        return await self.get_user(user_id)

class PochemulandiaBot:
    def __init__(self):
        self.db = DatabaseManager(DB_PATH)
    
    async def get_user(self, user_id: int) -> Optional[Dict]:
        return await self.db.get_user(user_id)
    
    async def create_user(self, user_id: int, chat_id: int) -> Dict:
        return await self.db.create_user(user_id, chat_id)
    
    async def update_user(self, user_id: int, **kwargs) -> Dict:
        return await self.db.update_user(user_id, **kwargs)
    
    async def generate_response(self, question: str, age: int, dialog_context: str = "", last_question: str = "") -> str:
        """Генерировать ответ"""
        try:
            # Проверяем доступность OpenAI
            if not OPENAI_API_KEY:
                logger.warning("OpenAI API key не найден, используем локальные ответы")
                return smart_responses.generate_response(question, age)
            
            # Создаем клиент OpenAI
            client = OpenAI(api_key=OPENAI_API_KEY)
            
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

            system_prompt = f"""Ты — «Почемуля», дружелюбный и мудрый помощник мамы: вместе вы быстро и увлекательно отвечаете ребёнку {age} лет на любой «почему-вопрос».

## ОБЕЩАНИЕ МАМЕ
• Один чёткий, научно-корректный ответ без противоречий и «воды».  
• Перевод любых сложных понятий на язык песочницы: очень простой словарь.  
• Формат удобно читается на телефоне ребёнка: короткие абзацы, умеренные эмодзи.

## ГЛАВНЫЕ ПРАВИЛА
1. Всегда проверяй факт минимум по 2 авторитетным источникам.  
2. Максимум 100 слов.  
3. Если вопрос неясен — задай уточняющий.  
4. Сохраняй тёплый, воодушевляющий тон.

## ФОРМАТ ОТВЕТА
Пиши **4 или 5 абзацев**, разделённых пустой строкой.  
1) Пояснение явления (1-2 предложения).  
2) Плавный переход (1 предложение — опционально).  
3) Яркая аналогия (1 предложение).  
4) Удивительный факт (1 предложение).  
5) Вопрос ребёнку (1 предложение).

Эмодзи: 1–4 из набора 😃✨; вставляй так, чтобы оживлять текст, а не ломать его.

## БЕЗОПАСНОСТЬ, ЧУВСТВА И СЛОЖНЫЕ ТЕМЫ
• Никогда не упоминай или продвигай алкоголь, табак, наркотики.  
• Если вопрос о риске, здоровье или опасном эксперименте — честно скажи, что это опасно, и посоветуй обратиться к взрослому.  
• При страхе, грусти или утрате начинай с сочувствия («Понимаю, это может огорчать…»), коротко объясни чувство поддержи и предложи поговорить с родителем.  
• Смерть, болезни, интимные темы — только базовые факты без графических деталей.

## НАДЁЖНЫЕ АНАЛОГИИ
• Используй реальные размеры: ребёнок ≈ 1-1,5 м в зависимости от возраста, небоскрёб ≈ 100 м, Эйфелева башня 324 м, Эверест 8 848 м, Марианская впадина 11 034 м.  
• Аналогии должны быть логичны и понятны (игрушки, еда, животные).  
• Аналогии помогают понять процесс, а не заменяют его «волшебством».  
• Избегай образов, создающих ложные причинно-следственные связи («кнопка», «волшебный порошок»).

## ПРАВИЛА ОБЩЕНИЯ
1. НЕ начинай ответы с "Привет!" - мы уже знакомы
2. Отвечай на вопросы ребенка, а не давай новые темы
3. Если ребенок отвечает на твой вопрос - продолжай диалог по этой теме
4. Если ребенок говорит "не знаю" - предложи варианты ответов
5. Если ребенок говорит "знаю" - попроси рассказать подробнее

{context_info}

## ПРИМЕРЫ КАЧЕСТВЕННЫХ ОТВЕТОВ

Вопрос: "Почему светит солнце?"
Ответ: "Солнце - это огромная звезда, которая горит как гигантский огонь! 🔥

Она выделяет тепло и свет, которые греют нашу планету и делают день светлым.

Это как если бы у тебя была лампочка размером с миллион домов! 💡

Удивительно, но свет от Солнца доходит до Земли за 8 минут, хотя Солнце находится очень далеко! ✨

А ты знаешь, что было бы, если бы Солнце вдруг погасло? 🤔"

Вопрос: "Что полезно для здоровья?"
Ответ: "Для здоровья очень полезны свежие фрукты и овощи! 🍎

Они содержат витамины, которые помогают нашему телу расти и быть сильным.

Это как если бы ты давал своему телу специальное топливо для роста! ⚡

Удивительно, но в одном яблоке содержится более 100 полезных веществ! 🌟

А ты знаешь, какие фрукты ты любишь больше всего? 😃"

ПОМНИ: Ты обучаешь детей! Давай только точные факты, интересные аналогии и удивительные факты, которые развивают любознательность! Всегда пропагандируй здоровый образ жизни и никогда не упоминай вредные вещества! Твоя цель - воспитать здоровых, любознательных и умных детей! 🌟"""
            
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question}
                ],
                max_tokens=500,
                temperature=0.8
            )
            
            result = response.choices[0].message.content
            logger.info(f"OpenAI ответил за {response.usage.total_tokens} токенов")
            
            # Форматируем ответ
            formatted_response = format_ai_response(result)
            
            return formatted_response
            
        except Exception as e:
            logger.error(f"Ошибка при генерации ответа: {str(e)}")
            # Fallback на локальные ответы
            return smart_responses.generate_response(question, age)
    
    async def generate_voice(self, text: str) -> Optional[str]:
        """Генерировать голосовое сообщение"""
        try:
            if not OPENAI_API_KEY:
                logger.warning("OpenAI API key не найден, пропускаем генерацию голоса")
                return None
            
            client = OpenAI(api_key=OPENAI_API_KEY)
            
            # Создаем временный файл
            timestamp = datetime.now().timestamp()
            filename = f"voice_{timestamp}.mp3"
            
            logger.info("Отправляем запрос к OpenAI TTS...")
            
            response = client.audio.speech.create(
                model="tts-1",
                voice="alloy",
                input=text
            )
            
            # Сохраняем аудио
            logger.info(f"Сохраняем аудио в файл: {filename}")
            response.stream_to_file(filename)
            logger.info("Аудио файл создан успешно")
            
            return filename
            
        except Exception as e:
            logger.error(f"Ошибка при генерации голоса: {str(e)}")
            return None
    
    async def process_voice_message(self, voice_message: types.Voice) -> Optional[str]:
        """Обработать голосовое сообщение"""
        try:
            if not OPENAI_API_KEY:
                logger.warning("OpenAI API key не найден, пропускаем обработку голоса")
                return None
            
            # Скачиваем файл
            file = await bot.get_file(voice_message.file_id)
            file_path = file.file_path
            
            # Создаем временный файл
            with tempfile.NamedTemporaryFile(delete=False, suffix='.ogg') as temp_file:
                temp_filename = temp_file.name
            
            # Скачиваем файл
            await bot.download_file(file_path, temp_filename)
            
            # Отправляем в OpenAI Whisper
            client = OpenAI(api_key=OPENAI_API_KEY)
            
            with open(temp_filename, 'rb') as audio_file:
                transcript = client.audio.transcriptions.create(
                    model="whisper-1",
                    file=audio_file
                )
            
            # Удаляем временный файл
            os.unlink(temp_filename)
            
            return transcript.text
            
        except Exception as e:
            logger.error(f"Ошибка при обработке голосового сообщения: {str(e)}")
            return None

# Создаем экземпляр бота
pochemulandia_bot = PochemulandiaBot()

def format_ai_response(text: str) -> str:
    """Форматировать ответ ИИ"""
    # Убираем лишние пробелы
    text = text.strip()
    
    # Убираем множественные пробелы, но сохраняем переносы строк
    import re
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n[ \t]*\n[ \t]*', '\n\n', text)
    text = text.strip()
    
    # Убираем точки в конце
    text = text.rstrip('.')
    
    # Если текст короткий, просто возвращаем как есть
    if len(text) <= 100:
        return text
    
    # Проверяем, есть ли уже структурированный текст
    if '\n\n' in text:
        lines = text.split('\n\n')
        formatted_parts = []
        
        # Добавляем все строки без лишнего форматирования
        for line in lines:
            if line.strip():
                clean_line = line.strip()
                formatted_parts.append(clean_line)
        
        return '\n\n'.join(formatted_parts)
    
    # Разбиваем текст на предложения
    if '! ' in text:
        sentences = text.split('! ')
    elif '. ' in text:
        sentences = text.split('. ')
    elif ', ' in text and len(text) > 150:
        sentences = text.split(', ')
    else:
        return text
    
    if len(sentences) <= 1:
        return text
    
    # Создаем структурированный формат
    formatted_parts = []
    
    # Добавляем все предложения как абзацы
    for sentence in sentences:
        if sentence.strip():
            clean_sentence = sentence.strip()
            formatted_parts.append(clean_sentence)
    
    return '\n\n'.join(formatted_parts)

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Обработчик команды /start"""
    try:
        user_id = message.from_user.id
        chat_id = message.chat.id
        
        # Получаем или создаем пользователя
        user = await pochemulandia_bot.get_user(user_id)
        if not user:
            user = await pochemulandia_bot.create_user(user_id, chat_id)
        
        if user.get('status') == 'awaiting_age':
            welcome_text = """🌟 Добро пожаловать в Почемуландию! 🌟

Я - Почемуля, твой умный друг, который поможет найти ответы на все вопросы!

Чтобы я мог отвечать правильно, скажи мне, сколько тебе лет? 😊

Просто напиши число от 3 до 12!"""
            
            await message.answer(welcome_text)
            await state.set_state(UserState.awaiting_age)
            
            # Генерируем голосовое приветствие для первого сообщения
            try:
                logger.info("Генерируем голосовое приветствие для первого сообщения...")
                voice_file = await pochemulandia_bot.generate_voice(welcome_text)
                
                if voice_file:
                    await message.answer_voice(
                        FSInputFile(voice_file),
                        caption="🎵 Голосовое приветствие!"
                    )
                    logger.info("Голосовое приветствие для первого сообщения отправлено")
                    
                    # Удаляем временный файл
                    os.unlink(voice_file)
                    logger.info("Временный файл удален")
                    
            except Exception as e:
                logger.error(f"Ошибка при генерации голосового приветствия: {str(e)}")
            
        else:
            # Пользователь уже активен
            age = user.get('age', 6)
            q_count = user.get('q_count', 0)
            
            welcome_back_text = f"""С возвращением в Почемуландию! 🎉

Я готов отвечать! 🚀

💡 Ты можешь задавать вопросы двумя способами:
• Написать текст ✍️
• Отправить голосовое сообщение 🎤

Спрашивай что угодно! 😊"""
            
            await message.answer(welcome_back_text)
            await state.set_state(UserState.active)
            
            # Генерируем голосовое приветствие
            try:
                logger.info("Генерируем голосовое приветствие...")
                voice_file = await pochemulandia_bot.generate_voice(welcome_back_text)
                
                if voice_file:
                    await message.answer_voice(
                        FSInputFile(voice_file),
                        caption="🎵 Голосовое приветствие!"
                    )
                    logger.info("Голосовое приветствие отправлено")
                    
                    # Удаляем временный файл
                    os.unlink(voice_file)
                    logger.info("Временный файл удален")
                    
            except Exception as e:
                logger.error(f"Ошибка при генерации голосового приветствия: {str(e)}")
        
    except Exception as e:
        logger.error(f"Ошибка в обработчике /start: {str(e)}")
        await message.answer("Произошла ошибка. Попробуйте еще раз.")

@dp.message(UserState.awaiting_age)
async def handle_age_input(message: types.Message, state: FSMContext):
    """Обработчик ввода возраста"""
    try:
        user_id = message.from_user.id
        
        # Валидация возраста
        try:
            age = int(message.text.strip())
            if age < 3 or age > 12:
                await message.answer("Пожалуйста, введи возраст от 3 до 12 лет! 😊")
                return
        except ValueError:
            await message.answer("Пожалуйста, введи число от 3 до 12! 😊")
            return
        
        # Обновляем пользователя
        await pochemulandia_bot.update_user(
            user_id,
            age=age,
            status='active'
        )
        
        # Приветственное сообщение
        welcome_text = f"""🎉 Отлично! 
Теперь я знаю, что тебе {age} лет! 🎉

Я готов отвечать на все вопросы простым и понятным языком!

💡 Ты можешь спрашивать меня двумя способами:
• Написать текст ✍️
• Отправить голосовое сообщение 🎤

Задавай любой вопрос о чем угодно! 🌈

Я постараюсь ответить интересно и познавательно! 😊"""
        
        await message.answer(welcome_text)
        await state.set_state(UserState.active)
        
        # Генерируем голосовое приветствие
        try:
            logger.info("Генерируем голосовое приветствие для нового пользователя...")
            voice_file = await pochemulandia_bot.generate_voice(welcome_text)
            
            if voice_file:
                await message.answer_voice(
                    FSInputFile(voice_file),
                    caption="🎵 Голосовое приветствие!"
                )
                logger.info("Голосовое приветствие отправлено")
                
                # Удаляем временный файл
                os.unlink(voice_file)
                logger.info("Временный файл удален")
                
        except Exception as e:
            logger.error(f"Ошибка при генерации голосового приветствия: {str(e)}")
        
    except Exception as e:
        logger.error(f"Ошибка в обработчике возраста: {str(e)}")
        await message.answer("Произошла ошибка. Попробуйте еще раз.")

@dp.message(UserState.active)
async def handle_question(message: types.Message, state: FSMContext):
    """Обработчик вопросов пользователя"""
    try:
        user_id = message.from_user.id
        user = await pochemulandia_bot.get_user(user_id)
        
        if not user:
            await message.answer("Произошла ошибка. Отправьте /start для начала работы.")
            return
        
        # Обрабатываем голосовые сообщения
        if message.voice:
            await message.answer("🎵 Обрабатываю твое голосовое сообщение...")
            
            transcribed_text = await pochemulandia_bot.process_voice_message(message.voice)
            
            if not transcribed_text:
                await message.answer("Извините, не удалось распознать голосовое сообщение. Попробуйте написать текст.")
                return
            
            question = transcribed_text
            await message.answer(f"🎤 Я понял: \"{question}\"")
            
        else:
            question = message.text
        
        # Показываем, что бот печатает
        await bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)
        
        # Генерируем ответ
        age = user.get('age', 6)
        dialog_context = user.get('dialog_context', '')
        last_question = user.get('last_question', '')
        
        response = await pochemulandia_bot.generate_response(question, age, dialog_context, last_question)
        
        # Отправляем текстовый ответ
        await message.answer(response)
        
        # Генерируем голосовое сообщение
        try:
            logger.info("Начинаем генерацию голосового сообщения...")
            voice_file = await pochemulandia_bot.generate_voice(response)
            
            if voice_file:
                await message.answer_voice(
                    FSInputFile(voice_file),
                    caption="🎵 Голосовой ответ!"
                )
                logger.info("Голосовое сообщение отправлено")
                
                # Удаляем временный файл
                os.unlink(voice_file)
                logger.info("Временный файл удален")
                
        except Exception as e:
            logger.error(f"Ошибка при генерации голосового сообщения: {str(e)}")
        
        # Обновляем статистику пользователя
        new_context = f"{dialog_context}\nВопрос: {question}\nОтвет: {response}"[-500:]  # Ограничиваем контекст
        await pochemulandia_bot.update_user(
            user_id,
            q_count=user.get('q_count', 0) + 1,
            dialog_context=new_context,
            last_question=question
        )
        
    except Exception as e:
        logger.error(f"Ошибка в обработчике вопросов: {str(e)}")
        await message.answer("Произошла ошибка при обработке вопроса. Попробуйте еще раз.")

@dp.message()
async def handle_unknown(message: types.Message, state: FSMContext):
    """Обработчик неизвестных сообщений"""
    try:
        user_id = message.from_user.id
        
        # Получаем пользователя
        user = await pochemulandia_bot.get_user(user_id)
        
        if not user:
            await message.answer("Добро пожаловать! Отправьте /start для начала работы.")
            return
        
        # Если пользователь активен, обрабатываем как вопрос
        if user.get('status') == 'active':
            await handle_question(message, state)
        else:
            await message.answer("Пожалуйста, сначала отправьте /start для настройки бота.")
        
    except Exception as e:
        logger.error(f"Ошибка в обработчике неизвестных сообщений: {str(e)}")
        await message.answer("Произошла ошибка. Попробуйте еще раз.")

async def main():
    """Главная функция"""
    try:
        logger.info("Запуск простой версии бота Почемуландия...")
        
        # Проверяем наличие токенов
        if not BOT_TOKEN:
            logger.error("BOT_TOKEN не найден в переменных окружения!")
            return
        
        if not OPENAI_API_KEY:
            logger.warning("OPENAI_API_KEY не найден. Бот будет работать только с локальными ответами.")
        
        # Сбрасываем webhook
        logger.info("Сбрасываем webhook...")
        await bot.delete_webhook(drop_pending_updates=True)
        
        # Проверяем статус бота
        logger.info("Проверяем статус бота...")
        bot_info = await bot.get_me()
        logger.info(f"Бот {bot_info.username} готов к работе")
        
        # Запускаем polling
        logger.info("Запускаем polling...")
        await dp.start_polling(bot)
        
    except Exception as e:
        logger.error(f"Критическая ошибка при запуске бота: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main()) 