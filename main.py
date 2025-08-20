"""
TELEGRAM BOT "ЛИЧНЫЙ ДИЕТОЛОГ ЭЛЛИ" v8.0
==================================================
Максимально сжатая версия - все в одном файле

| Реализовано          | Мокировано         |
|----------------------|--------------------|
| Telegram API         | Валидация данных   |
| LLM интеграция       | Медицинские расчеты|
| Система памяти       | Бизнес-логика      |
| Проактивные сообщения| Интеграции         |
"""

import os
import logging
import asyncio
import time
import random
import threading
import sys
import json
import sqlite3
import httpx
from datetime import datetime, timedelta, date
from typing import Dict, Any, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import telebot
from telebot import types, TeleBot, apihelper

# =============================================================================
# КОНФИГУРАЦИЯ
# =============================================================================

APP_VERSION = "8.0"
ADMIN_CHAT_ID = 418231393

# Токены
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '8062170387:AAFh_dfowe1hWHF1YRvGIhBoavsE5Q5k1_I')
DEEPSEEK_API_KEY = os.getenv('DEEPSEEK_API_KEY', 'sk-d1d4f7d9e0544fa099c6564bbef79d38')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY', 'AIzaSyDqz8pFBi_ngDkhkS294OL-VSxAca6uLWE')

# LLM настройки
DEEPSEEK_MODEL = "deepseek-chat"
GEMINI_MODEL = "gemini-pro"
LLM_TIMEOUT = 200
LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 1500

# База данных
DB_PATH = "dialog_storage.sqlite3"

# Диетолог
DIETICIAN_CONFIG = {
    "name": "Элли",
    "bot_link": "https://t.me/NewDietBot",
}

# Проактивные сообщения
PROACTIVE_THEMES = [
    "Утренний энерджайзер", "Обед без тяжести", "Вечерний детокс",
    "Суперфуд недели", "Гормоны и еда", "Сахар vs Мозг",
    "Вода с пользой", "Кишечник = Иммунитет", "Жиры для мозга",
    "Антистресс-перекус", "Быстрый завтрак за 5 минут",
    "Низкокалорийные десерты", "Смузи для энергии"
]

PROACTIVE_STYLES = [
    {"name": "Научный лайт", "example": "🔬 Научный факт + практический совет"},
    {"name": "Лайфхак", "example": "💡 Простой трюк для здоровья"},
    {"name": "Мотивация", "example": "⚡ Вдохновляющее сообщение"}
]

# =============================================================================
# ДОМЕННЫЕ СУЩНОСТИ
# =============================================================================

class ЦельЛечения(Enum):
    ПОХУДЕНИЕ = "похудение"
    НАБОР_ВЕСА = "набор_веса"
    ПОДДЕРЖАНИЕ_ВЕСА = "поддержание_веса"
    УЛУЧШЕНИЕ_ЗДОРОВЬЯ = "улучшение_здоровья"

class УровеньАктивности(Enum):
    НИЗКИЙ = "низкий"
    СРЕДНИЙ = "средний"
    ВЫСОКИЙ = "высокий"
    ОЧЕНЬ_ВЫСОКИЙ = "очень_высокий"

@dataclass
class PatientProfile:
    user_id: int
    имя: str = ""
    возраст: int = 0
    вес: float = 0.0
    рост: float = 0.0
    пол: str = ""
    уровень_активности: УровеньАктивности = УровеньАктивности.СРЕДНИЙ
    цель: ЦельЛечения = ЦельЛечения.УЛУЧШЕНИЕ_ЗДОРОВЬЯ
    дата_создания: datetime = field(default_factory=datetime.now)

@dataclass
class AccumulatedMessage:
    message_text: str
    timestamp: datetime
    message_id: int
    chat_id: int

@dataclass
class UserMessageAccumulator:
    user_id: int
    messages: List[AccumulatedMessage] = field(default_factory=list)
    is_processing: bool = False

# =============================================================================
# LLM ПРОВАЙДЕРЫ
# =============================================================================

class BaseLLMProvider:
    def __init__(self):
        self.timeout = 200
        self.temperature = LLM_TEMPERATURE
        self.max_tokens = LLM_MAX_TOKENS

    def call_llm(self, messages: List[Dict], **kwargs) -> str:
        raise NotImplementedError

class DeepSeekProvider(BaseLLMProvider):
    def __init__(self):
        super().__init__()
        self.api_key = DEEPSEEK_API_KEY
        self.base_url = "https://api.deepseek.com/v1"
        self.model = DEEPSEEK_MODEL

    def call_llm(self, messages: List[Dict], **kwargs) -> str:
        try:
            timeout = httpx.Timeout(read=self.timeout, connect=30.0)
            
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": kwargs.get('temperature', self.temperature),
                        "max_tokens": kwargs.get('max_tokens', self.max_tokens)
                    }
                )
                response.raise_for_status()
                return response.json()["choices"][0]["message"]["content"]
        except Exception as e:
            return f"ОШИБКА LLM: {str(e)}"

class LLMAdapter:
    def __init__(self):
        self.provider = DeepSeekProvider()
        
    def call_llm(self, messages: List[Dict], **kwargs) -> str:
        return self.provider.call_llm(messages, **kwargs)

# =============================================================================
# БАЗА ДАННЫХ
# =============================================================================

class DialogStorageService:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = None
        self._init_database()

    def _init_database(self):
        try:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.execute('PRAGMA foreign_keys = ON')
            
            # Создаем таблицы
            self.conn.executescript('''
                CREATE TABLE IF NOT EXISTS all_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    message_type TEXT NOT NULL,
                    content TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    metadata TEXT DEFAULT '{}',
                    is_proactive INTEGER DEFAULT 0
                );
                
                CREATE TABLE IF NOT EXISTS long_term_memory (
                    user_id INTEGER PRIMARY KEY,
                    compressed_memory TEXT NOT NULL,
                    last_updated TEXT NOT NULL
                );
                
                CREATE TABLE IF NOT EXISTS user_profiles (
                    user_id INTEGER PRIMARY KEY,
                    profile_data TEXT NOT NULL,
                    last_updated TEXT NOT NULL
                );
            ''')
            self.conn.commit()
        except Exception as e:
            logging.error(f"Ошибка инициализации БД: {e}")

    def save_message(self, user_id: int, message_type: str, content: str, is_proactive: bool = False):
        try:
            self.conn.execute('''
                INSERT INTO all_messages (user_id, message_type, content, timestamp, is_proactive)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, message_type, content, datetime.now().isoformat(), int(is_proactive)))
            self.conn.commit()
        except Exception as e:
            logging.error(f"Ошибка сохранения сообщения: {e}")

    def get_recent_messages(self, user_id: int, limit: int = 10) -> List[Tuple[str, str, str, str]]:
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT message_type, content, timestamp, metadata FROM all_messages
                WHERE user_id = ? ORDER BY timestamp DESC LIMIT ?
            ''', (user_id, limit))
            results = cursor.fetchall()
            return [(row[0], row[1], row[2], row[3] or '{}') for row in reversed(results)]
        except Exception as e:
            logging.error(f"Ошибка получения сообщений: {e}")
            return []

    def get_recent_dialog_messages(self, user_id: int, limit: int = 10) -> List[Tuple[str, str, str, str]]:
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT message_type, content, timestamp, metadata FROM all_messages
                WHERE user_id = ? AND is_proactive = 0
                ORDER BY timestamp DESC LIMIT ?
            ''', (user_id, limit))
            results = cursor.fetchall()
            return [(row[0], row[1], row[2], row[3] or '{}') for row in reversed(results)]
        except Exception as e:
            logging.error(f"Ошибка получения диалоговых сообщений: {e}")
            return []

    def get_proactive_messages_history(self, user_id: int, limit: int = 5) -> List[Tuple[str, str, str]]:
        try:
            cursor = self.conn.cursor()
            cursor.execute('''
                SELECT content, timestamp, metadata FROM all_messages
                WHERE user_id = ? AND is_proactive = 1
                ORDER BY timestamp DESC LIMIT ?
            ''', (user_id, limit))
            results = cursor.fetchall()
            return [(row[0], row[1], row[2] or '{}') for row in reversed(results)]
        except Exception as e:
            logging.error(f"Ошибка получения проактивных сообщений: {e}")
            return []

    def save_long_term_memory(self, user_id: int, memory: str):
        try:
            self.conn.execute('''
                INSERT OR REPLACE INTO long_term_memory (user_id, compressed_memory, last_updated)
                VALUES (?, ?, ?)
            ''', (user_id, memory, datetime.now().isoformat()))
            self.conn.commit()
        except Exception as e:
            logging.error(f"Ошибка сохранения долгосрочной памяти: {e}")

    def get_long_term_memory(self, user_id: int) -> str:
        try:
            cursor = self.conn.cursor()
            cursor.execute('SELECT compressed_memory FROM long_term_memory WHERE user_id = ?', (user_id,))
            result = cursor.fetchone()
            return result[0] if result else ""
        except Exception as e:
            logging.error(f"Ошибка получения долгосрочной памяти: {e}")
            return ""

    def save_user_profile(self, user_id: int, profile_data: str):
        try:
            self.conn.execute('''
                INSERT OR REPLACE INTO user_profiles (user_id, profile_data, last_updated)
                VALUES (?, ?, ?)
            ''', (user_id, profile_data, datetime.now().isoformat()))
            self.conn.commit()
        except Exception as e:
            logging.error(f"Ошибка сохранения профиля: {e}")

    def get_user_profile(self, user_id: int) -> str:
        try:
            cursor = self.conn.cursor()
            cursor.execute('SELECT profile_data FROM user_profiles WHERE user_id = ?', (user_id,))
            result = cursor.fetchone()
            return result[0] if result else ""
        except Exception as e:
            logging.error(f"Ошибка получения профиля: {e}")
            return ""

# =============================================================================
# ОСНОВНЫЕ СЕРВИСЫ
# =============================================================================

class MessageProcessor:
    def sanitize_markdown(self, text: str) -> str:
        """Конвертация Markdown в HTML для Telegram"""
        if not text:
            return ""
            
        # Базовые замены
        text = text.replace('**', '<b>').replace('**', '</b>')
        text = text.replace('*', '<i>').replace('*', '</i>')
        
        # Заголовки
        lines = text.split('\n')
        processed_lines = []
        
        for line in lines:
            if line.startswith('### '):
                line = f"<b>{line[4:]}</b>"
            elif line.startswith('## '):
                line = f"<b>{line[3:]}</b>"
            elif line.startswith('# '):
                line = f"<b>{line[2:]}</b>"
            processed_lines.append(line)
        
        return '\n'.join(processed_lines)

class AIDietician:
    def __init__(self):
        self.llm_adapter = LLMAdapter()
        self.dialog_storage = DialogStorageService()
        self.message_processor = MessageProcessor()

    def process_message(self, user_id: int, message: str) -> str:
        """Обработка сообщения пользователя"""
        try:
            # Сохраняем сообщение пользователя
            self.dialog_storage.save_message(user_id, "user", message)
            
            # Строим контекст
            context_messages = self._build_context_messages(user_id, message)
            
            # Получаем ответ от LLM
            response = self.llm_adapter.call_llm(context_messages)
            
            # Сохраняем ответ
            self.dialog_storage.save_message(user_id, "assistant", response)
            
            # Форматируем ответ
            return self._format_response(response)
            
        except Exception as e:
            logging.error(f"Ошибка обработки сообщения: {e}")
            return "Извините, произошла ошибка. Попробуйте позже."

    def _build_context_messages(self, user_id: int, current_message: str) -> List[Dict]:
        """Построение контекста для LLM"""
        messages = []
        
        # Системный промпт
        system_prompt = self._get_system_prompt(user_id)
        messages.append({"role": "system", "content": system_prompt})
        
        # Последние сообщения
        recent_messages = self.dialog_storage.get_recent_messages(user_id, 10)
        for msg_type, content, timestamp, metadata in recent_messages:
            role = "user" if msg_type == "user" else "assistant"
            messages.append({"role": role, "content": content})
        
        # Текущее сообщение
        messages.append({"role": "user", "content": current_message})
        
        return messages

    def _get_system_prompt(self, user_id: int) -> str:
        """Получение системного промпта"""
        base_prompt = f"""Ты - {DIETICIAN_CONFIG['name']}, профессиональный диетолог с 10+ летним опытом.

ТВОЯ ЛИЧНОСТЬ:
- Теплая, понимающая и мотивирующая
- Используешь научный подход с человеческим пониманием
- Даешь практические советы, адаптированные под конкретного человека
- Всегда поддерживаешь и вдохновляешь

ПРАВИЛА ОБЩЕНИЯ:
1. Обращайся к пользователю по имени (если знаешь)
2. Давай конкретные, практичные советы
3. Используй эмодзи для теплоты общения
4. Будь краткой, но информативной
5. Всегда завершай сообщения подписью

ПОДПИСЬ: Твой персональный диетолог {DIETICIAN_CONFIG['name']} ({DIETICIAN_CONFIG['bot_link']})! 🤖"""

        # Добавляем долгосрочную память
        long_term_memory = self.dialog_storage.get_long_term_memory(user_id)
        if long_term_memory:
            base_prompt += f"\n\nДОЛГОСРОЧНАЯ ПАМЯТЬ О ПОЛЬЗОВАТЕЛЕ:\n{long_term_memory}"

        # Добавляем профиль
        profile_data = self.dialog_storage.get_user_profile(user_id)
        if profile_data:
            base_prompt += f"\n\nПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ:\n{profile_data}"

        return base_prompt

    def _format_response(self, response: str) -> str:
        """Форматирование ответа"""
        # Очищаем от лишних пробелов
        response = response.strip()
        
        # Конвертируем markdown в HTML
        response = self.message_processor.sanitize_markdown(response)
        
        return response

class ProactiveService:
    def __init__(self):
        self.llm_adapter = LLMAdapter()
        self.dialog_storage = DialogStorageService()
        self.message_processor = MessageProcessor()
        self.active_users = set()

    def register_user(self, user_id: int):
        """Регистрация пользователя для проактивных сообщений"""
        self.active_users.add(user_id)

    def generate_proactive_message(self, user_id: int) -> str:
        """Генерация проактивного сообщения"""
        try:
            # Выбираем случайную тему и стиль
            theme = random.choice(PROACTIVE_THEMES)
            style = random.choice(PROACTIVE_STYLES)
            
            # Строим контекст
            context_messages = self._build_proactive_context(user_id, theme, style)
            
            # Генерируем сообщение
            response = self.llm_adapter.call_llm(context_messages, temperature=0.8, max_tokens=300)
            
            # Форматируем
            formatted_response = self.message_processor.sanitize_markdown(response)
            
            # Добавляем подпись
            signature = f"Твой умный диетолог {DIETICIAN_CONFIG['name']} ({DIETICIAN_CONFIG['bot_link']})! 🤖"
            formatted_response += f"\n\n{signature}"
            
            # Сохраняем как проактивное сообщение
            self.dialog_storage.save_message(user_id, "assistant", formatted_response, is_proactive=True)
            
            return formatted_response
            
        except Exception as e:
            logging.error(f"Ошибка генерации проактивного сообщения: {e}")
            return ""

    def _build_proactive_context(self, user_id: int, theme: str, style: Dict) -> List[Dict]:
        """Построение контекста для проактивного сообщения"""
        messages = []
        
        # Системный промпт для проактивных сообщений
        system_prompt = f"""Ты создаешь проактивное сообщение для пользователя в роли диетолога {DIETICIAN_CONFIG['name']}.

ТЕМА: {theme}
СТИЛЬ: {style['name']} - {style['example']}

ТРЕБОВАНИЯ:
1. Сообщение должно быть интересным и полезным
2. Используй выбранный стиль общения
3. Добавь практический совет или рецепт
4. Будь краткой (2-3 абзаца максимум)
5. Используй эмодзи для привлекательности
6. НЕ добавляй подпись - она будет добавлена автоматически

Создай проактивное сообщение БЕЗ обращения к конкретному пользователю."""

        messages.append({"role": "system", "content": system_prompt})
        
        # Добавляем контекст последних диалогов
        recent_dialogs = self.dialog_storage.get_recent_dialog_messages(user_id, 5)
        if recent_dialogs:
            context_info = "ПОСЛЕДНИЕ ОБЫЧНЫЕ ДИАЛОГИ (БЕЗ ПРОАКТИВНЫХ):\n"
            for msg_type, content, timestamp, metadata in recent_dialogs:
                context_info += f"- {msg_type}: {content[:100]}...\n"
            messages.append({"role": "system", "content": context_info})
        
        return messages

# =============================================================================
# TELEGRAM BOT
# =============================================================================

class DietBot:
    def __init__(self, token: str):
        # Настройка таймаутов Telegram
        apihelper.CONNECT_TIMEOUT = 60
        apihelper.READ_TIMEOUT = 120
        
        self.bot = TeleBot(token)
        self._running = False
        
        # Инициализация сервисов
        self.ai_dietician = AIDietician()
        self.proactive_service = ProactiveService()
        
        # Система накопления сообщений
        self.message_accumulators: Dict[int, UserMessageAccumulator] = {}
        self.accumulation_lock = threading.Lock()
        
        # Настройка обработчиков
        self._setup_handlers()
        
        logging.info("🚀 DietBot инициализирован")

    def _setup_handlers(self):
        @self.bot.message_handler(func=lambda message: True)
        def handle_all_messages(message):
            try:
                user_id = message.from_user.id
                
                # Регистрируем пользователя для проактивных сообщений
                self.proactive_service.register_user(user_id)
                
                # Проверяем нужно ли накапливать сообщения
                if self._should_accumulate_message(user_id):
                    self._accumulate_message(user_id, message)
                    return
                
                # Обрабатываем сообщения
                with self.accumulation_lock:
                    if user_id in self.message_accumulators:
                        self.message_accumulators[user_id].is_processing = True
                
                try:
                    # Получаем все накопленные сообщения
                    all_messages = self._get_and_clear_accumulated_messages(user_id)
                    all_messages.append(AccumulatedMessage(
                        message_text=message.text,
                        timestamp=datetime.now(),
                        message_id=message.message_id,
                        chat_id=message.chat.id
                    ))
                    
                    # Отправляем индикатор "печатает"
                    self._send_typing_status(message.chat.id)
                    
                    # Запускаем анимированный плейсхолдер
                    stop_thinking = threading.Event()
                    animation_thread = threading.Thread(
                        target=self._send_thinking_indicator_sync,
                        args=(message.chat.id, user_id, stop_thinking, message.message_id)
                    )
                    animation_thread.start()
                    
                    try:
                        # Объединяем сообщения для AI
                        combined_message = self._combine_messages_for_ai(all_messages)
                        
                        # Получаем ответ от AI
                        ai_response = self.ai_dietician.process_message(user_id, combined_message)
                        
                    finally:
                        # Останавливаем плейсхолдер
                        stop_thinking.set()
                        if animation_thread.is_alive():
                            animation_thread.join(timeout=1)
                    
                    # Отправляем ответ
                    if ai_response and ai_response.strip():
                        self._send_message_safe(message.chat.id, ai_response, parse_mode='HTML')
                    
                finally:
                    # Освобождаем блокировку
                    with self.accumulation_lock:
                        if user_id in self.message_accumulators:
                            self.message_accumulators[user_id].is_processing = False
                            
            except Exception as e:
                logging.error(f"Ошибка обработки сообщения: {e}")
                self._send_error_message(message.chat.id, str(e))

    def _should_accumulate_message(self, user_id: int) -> bool:
        """Проверяем нужно ли накапливать сообщение"""
        with self.accumulation_lock:
            if user_id not in self.message_accumulators:
                self.message_accumulators[user_id] = UserMessageAccumulator(user_id=user_id)
            
            accumulator = self.message_accumulators[user_id]
            return accumulator.is_processing

    def _accumulate_message(self, user_id: int, message):
        """Накапливаем сообщение"""
        with self.accumulation_lock:
            accumulator = self.message_accumulators[user_id]
            accumulator.messages.append(AccumulatedMessage(
                message_text=message.text,
                timestamp=datetime.now(),
                message_id=message.message_id,
                chat_id=message.chat.id
            ))

    def _get_and_clear_accumulated_messages(self, user_id: int) -> List[AccumulatedMessage]:
        """Получаем и очищаем накопленные сообщения"""
        with self.accumulation_lock:
            if user_id not in self.message_accumulators:
                return []
            
            accumulator = self.message_accumulators[user_id]
            messages = accumulator.messages.copy()
            accumulator.messages.clear()
            return messages

    def _combine_messages_for_ai(self, messages: List[AccumulatedMessage]) -> str:
        """Объединяем сообщения для отправки в AI"""
        if not messages:
            return ""
        
        if len(messages) == 1:
            return messages[0].message_text
        
        combined = "НАКОПЛЕННЫЕ СООБЩЕНИЯ:\n"
        for i, msg in enumerate(messages, 1):
            combined += f"{i}. {msg.message_text}\n"
        
        return combined

    def _send_typing_status(self, chat_id: int):
        """Отправка статуса 'печатает'"""
        try:
            self.bot.send_chat_action(chat_id, 'typing')
        except Exception as e:
            logging.warning(f"Ошибка отправки typing статуса: {e}")

    def _send_thinking_indicator_sync(self, chat_id: int, user_id: int, stop_event: threading.Event, reply_to_message_id: int = None):
        """Анимированный индикатор обдумывания"""
        thinking_messages = ["🤔 Думаю...", "💭 Анализирую...", "🧠 Обрабатываю..."]
        message_id = None
        
        try:
            # Отправляем первое сообщение
            msg = self.bot.send_message(
                chat_id, 
                thinking_messages[0], 
                reply_to_message_id=reply_to_message_id
            )
            message_id = msg.message_id
            
            # Анимируем
            counter = 0
            while not stop_event.is_set():
                if stop_event.wait(2):
                    break
                
                counter += 1
                new_text = thinking_messages[counter % len(thinking_messages)]
                
                try:
                    self.bot.edit_message_text(
                        new_text,
                        chat_id=chat_id,
                        message_id=message_id
                    )
                except:
                    pass
            
        except Exception as e:
            logging.warning(f"Ошибка в анимации плейсхолдера: {e}")
        
        finally:
            # Удаляем плейсхолдер
            if message_id:
                try:
                    self.bot.delete_message(chat_id, message_id)
                    logging.info(f"✅ Плейсхолдер удален для пользователя {user_id}")
                except:
                    pass

    def _send_message_safe(self, chat_id: int, text: str, **kwargs):
        """Безопасная отправка сообщения"""
        try:
            # Ограничиваем длину сообщения
            if len(text) > 4000:
                text = text[:4000] + "..."
            
            self.bot.send_message(chat_id, text, **kwargs)
        except Exception as e:
            logging.error(f"Ошибка отправки сообщения: {e}")
            try:
                self.bot.send_message(chat_id, "Произошла ошибка при отправке ответа.")
            except:
                pass

    def _send_error_message(self, chat_id: int, error: str):
        """Отправка сообщения об ошибке"""
        try:
            error_text = f"⚠️ Произошла ошибка. Мы уже работаем над исправлением.\n\nТехническая информация:\n{error}"
            self.bot.send_message(chat_id, error_text)
        except:
            pass

    def _generate_restart_continuation_message(self) -> str:
        """Генерация сообщения о перезапуске"""
        try:
            # Получаем последние сообщения из диалога
            recent_messages = []
            for user_id in list(self.message_accumulators.keys())[:1]:  # Берем одного пользователя
                messages = self.ai_dietician.dialog_storage.get_recent_messages(user_id, 3)
                recent_messages.extend(messages)
            
            if not recent_messages:
                return "Привет! Я снова с вами и готова продолжить наше общение о здоровом питании! 😊"
            
            # Создаем контекст для LLM
            context = "ПОСЛЕДНИЕ СООБЩЕНИЯ ИЗ ДИАЛОГА:\n"
            for msg_type, content, timestamp, metadata in recent_messages:
                context += f"- {msg_type}: {content[:100]}...\n"
            
            system_prompt = f"""Ты - диетолог {DIETICIAN_CONFIG['name']}. Бот был перезапущен.
            
Создай короткое сообщение (1-2 предложения), которое:
1. Естественно продолжает разговор
2. Не упоминает перезапуск напрямую  
3. Показывает, что ты помнишь контекст
4. Звучит тепло и по-человечески

В конце добавь: "Служебное сообщение: бот был перезапущен."

Ответь как диетолог {DIETICIAN_CONFIG['name']} без лишних объяснений."""

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": context}
            ]
            
            response = self.ai_dietician.llm_adapter.call_llm(messages, temperature=0.7, max_tokens=200)
            return self.ai_dietician.message_processor.sanitize_markdown(response)
            
        except Exception as e:
            logging.error(f"Ошибка генерации сообщения о перезапуске: {e}")
            return "Привет! Я снова с вами! 😊\n\nСлужебное сообщение: бот был перезапущен."

    def _send_crash_notification(self, error_type: str, error_details: str):
        """Отправка уведомления админу о падении"""
        try:
            crash_message = f"""🚨 <b>БОТ УПАЛ!</b>

<b>Тип ошибки:</b> {error_type}
<b>Время:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

<b>Детали:</b>
{error_details[:1000]}

🔄 Попытка автоматического перезапуска..."""

            emergency_bot = TeleBot(TELEGRAM_BOT_TOKEN)
            emergency_bot.send_message(ADMIN_CHAT_ID, crash_message, parse_mode='HTML')
        except Exception as e:
            logging.error(f"Не удалось отправить уведомление о падении: {e}")

    def _send_recovery_notification(self, attempts_count: int = 1):
        """Отправка уведомления админу о восстановлении"""
        try:
            recovery_message = f"""✅ <b>БОТ ВОССТАНОВЛЕН!</b>

<b>Время:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
<b>Попыток потребовалось:</b> {attempts_count}

🚀 Поллинг успешно перезапущен
💚 Бот снова работает нормально"""

            emergency_bot = TeleBot(TELEGRAM_BOT_TOKEN)
            emergency_bot.send_message(ADMIN_CHAT_ID, recovery_message, parse_mode='HTML')
        except Exception as e:
            logging.error(f"Не удалось отправить уведомление о восстановлении: {e}")

    def start_polling(self):
        """Запуск поллинга с обработкой ошибок"""
        self._running = True
        attempt = 1
        max_attempts = 10
        
        # Отправляем сообщение о запуске
        try:
            restart_message = self._generate_restart_continuation_message()
            self.bot.send_message(ADMIN_CHAT_ID, restart_message, parse_mode='HTML')
        except Exception as e:
            logging.error(f"Ошибка отправки сообщения о запуске: {e}")
        
        while self._running and attempt <= max_attempts:
            try:
                logging.info(f"📡 Запуск поллинга (попытка {attempt}/{max_attempts})")
                
                self.bot.polling(
                    none_stop=True,
                    interval=1,
                    timeout=60,
                    long_polling_timeout=60
                )
                
                # Если дошли сюда, значит поллинг остановился без ошибки
                if self._running:
                    logging.warning("Поллинг остановился без ошибки")
                    break
                    
            except Exception as e:
                error_str = str(e)
                logging.error(f"Ошибка поллинга (попытка {attempt}): {error_str}")
                
                # Классификация ошибок
                if "Read timed out" in error_str or "timeout" in error_str.lower():
                    error_type = "TELEGRAM_TIMEOUT"
                elif "Connection" in error_str:
                    error_type = "CONNECTION_ERROR"
                else:
                    error_type = "UNKNOWN_POLLING_ERROR"
                
                # Отправляем уведомление о падении
                self._send_crash_notification(error_type, error_str)
                
                if attempt < max_attempts:
                    delay = min(60 * attempt, 300)  # Максимум 5 минут
                    logging.info(f"⏳ Пауза {delay} секунд перед следующей попыткой")
                    time.sleep(delay)
                
                attempt += 1
        
        if attempt > max_attempts:
            logging.critical("Достигнуто максимальное количество попыток перезапуска")
        else:
            # Успешное восстановление
            if attempt > 1:
                self._send_recovery_notification(attempt - 1)

    def stop(self):
        """Остановка бота"""
        self._running = False
        self.bot.stop_polling()

# =============================================================================
# ПРОАКТИВНЫЕ СООБЩЕНИЯ (ФОНОВЫЙ СЕРВИС)
# =============================================================================

class ProactiveMessageScheduler:
    def __init__(self, bot: DietBot):
        self.bot = bot
        self.running = False
        self.thread = None

    def start(self):
        """Запуск планировщика проактивных сообщений"""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.thread.start()
        logging.info("📅 Планировщик проактивных сообщений запущен")

    def stop(self):
        """Остановка планировщика"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)

    def _run_scheduler(self):
        """Основной цикл планировщика"""
        while self.running:
            try:
                # Спим случайное время от 30 минут до 2 часов
                sleep_time = random.randint(1800, 7200)  # 30 мин - 2 часа
                
                for _ in range(sleep_time):
                    if not self.running:
                        return
                    time.sleep(1)
                
                # Отправляем проактивное сообщение случайному пользователю
                self._send_random_proactive_message()
                
            except Exception as e:
                logging.error(f"Ошибка в планировщике проактивных сообщений: {e}")
                time.sleep(300)  # 5 минут паузы при ошибке

    def _send_random_proactive_message(self):
        """Отправка проактивного сообщения случайному пользователю"""
        try:
            if not self.bot.proactive_service.active_users:
                return
            
            # Выбираем случайного пользователя
            user_id = random.choice(list(self.bot.proactive_service.active_users))
            
            # Генерируем сообщение
            proactive_message = self.bot.proactive_service.generate_proactive_message(user_id)
            
            if proactive_message:
                # Отправляем сообщение
                self.bot._send_message_safe(user_id, proactive_message, parse_mode='HTML')
                logging.info(f"📤 Проактивное сообщение отправлено пользователю {user_id}")
            
        except Exception as e:
            logging.error(f"Ошибка отправки проактивного сообщения: {e}")

# =============================================================================
# ГЛАВНАЯ ФУНКЦИЯ
# =============================================================================

def main():
    """Главная функция запуска бота"""
    # Настройка логирования
    logging.basicConfig(
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        level=logging.INFO,
        handlers=[
            logging.FileHandler('dietolog_bot.log', encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger(__name__)
    
    try:
        # Проверка токена
        if not TELEGRAM_BOT_TOKEN:
            logger.error("TELEGRAM_BOT_TOKEN не установлен!")
            return
        
        if not DEEPSEEK_API_KEY:
            logger.error("DEEPSEEK_API_KEY не установлен!")
            return
        
        logger.info(f"🚀 Запуск бота версии {APP_VERSION}")
        
        # Создание и запуск бота
        bot = DietBot(TELEGRAM_BOT_TOKEN)
        
        # Запуск планировщика проактивных сообщений
        scheduler = ProactiveMessageScheduler(bot)
        scheduler.start()
        
        try:
            # Запуск поллинга
            bot.start_polling()
        finally:
            # Остановка планировщика
            scheduler.stop()
            bot.stop()
            
    except KeyboardInterrupt:
        logger.info("👋 Бот остановлен пользователем")
    except Exception as e:
        logger.error(f"💥 Критическая ошибка: {e}")
        # Отправляем уведомление о критической ошибке
        try:
            emergency_bot = TeleBot(TELEGRAM_BOT_TOKEN)
            emergency_bot.send_message(
                ADMIN_CHAT_ID,
                f"💥 <b>КРИТИЧЕСКАЯ ОШИБКА БОТА!</b>\n\nВремя: {datetime.now()}\n\n❌ Бот не может запуститься!\n🔧 Требуется ручное вмешательство\n\nОшибка: {str(e)[:500]}",
                parse_mode='HTML'
            )
        except:
            pass

if __name__ == "__main__":
    main()
