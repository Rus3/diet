"""
CORE МОДУЛЬ - ВСЕ СЕРВИСЫ В ОДНОМ ФАЙЛЕ
==================================================
Объединенная версия всех сервисов и утилит

| Реализовано          | Мокировано         |
|----------------------|--------------------|
| Базовые сервисы      | Сложная логика     |
| Утилиты              | Валидация          |
| Административные     | Интеграции         |
"""

import logging
import json
import sqlite3
import threading
import time
import random
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

# Настройка логирования
logger = logging.getLogger(__name__)

# =============================================================================
# УТИЛИТЫ
# =============================================================================

def setup_console_utf8():
    """Настройка консоли для UTF-8"""
    pass

def ensure_utf8_string(text: str) -> str:
    """Обеспечение UTF-8 кодировки"""
    return str(text) if text else ""

def safe_log_message(logger, level: str, message: str):
    """Безопасное логирование"""
    if level == 'info':
        logger.info(message)
    elif level == 'error':
        logger.error(message)
    else:
        logger.debug(message)

# =============================================================================
# АДМИНИСТРАТИВНЫЕ УТИЛИТЫ
# =============================================================================

class BotMonitor:
    """Простой монитор состояния бота"""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.error_count = 0
    
    def get_system_stats(self) -> Dict[str, Any]:
        """Получение базовой статистики"""
        uptime = datetime.now() - self.start_time
        return {
            'uptime': str(uptime),
            'error_count': self.error_count,
            'status': 'running'
        }
    
    def increment_error_count(self):
        """Увеличение счетчика ошибок"""
        self.error_count += 1

class DatabaseChecker:
    """Проверка базы данных"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def check_database(self) -> Dict[str, Any]:
        """Проверка состояния базы данных"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Проверяем основные таблицы
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            stats = {}
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                stats[table] = cursor.fetchone()[0]
            
            conn.close()
            return {'status': 'ok', 'tables': stats}
            
        except Exception as e:
            logger.error(f"Ошибка проверки БД: {e}")
            return {'status': 'error', 'error': str(e)}

# =============================================================================
# СЕРВИСЫ ПИТАНИЯ И ОБРАЗА ЖИЗНИ
# =============================================================================

class NutritionService:
    """Сервис расчета питания"""
    
    def __init__(self):
        self.bmr_cache = {}
    
    def calculate_bmr(self, weight: float, height: float, age: int, gender: str) -> float:
        """Расчет базального метаболизма"""
        if gender.lower() == 'мужской':
            return 88.362 + (13.397 * weight) + (4.799 * height) - (5.677 * age)
        else:
            return 447.593 + (9.247 * weight) + (3.098 * height) - (4.330 * age)
    
    def calculate_daily_calories(self, bmr: float, activity_level: str) -> float:
        """Расчет суточной нормы калорий"""
        multipliers = {
            'низкий': 1.2,
            'средний': 1.375,
            'высокий': 1.55,
            'очень_высокий': 1.725
        }
        return bmr * multipliers.get(activity_level, 1.375)
    
    def get_nutrition_advice(self, user_profile: Dict) -> str:
        """Получение совета по питанию"""
        return "Рекомендуется сбалансированное питание с достаточным количеством белков, жиров и углеводов."

class LifestyleService:
    """Сервис анализа образа жизни"""
    
    def __init__(self):
        self.lifestyle_patterns = {}
    
    def analyze_lifestyle(self, user_id: int, messages: List[Dict]) -> Dict[str, Any]:
        """Анализ образа жизни пользователя"""
        return {
            'activity_level': 'средний',
            'sleep_pattern': 'нормальный',
            'stress_level': 'низкий',
            'recommendations': ['Больше двигаться', 'Пить воду', 'Высыпаться']
        }
    
    def get_lifestyle_recommendations(self, analysis: Dict) -> List[str]:
        """Получение рекомендаций по образу жизни"""
        return analysis.get('recommendations', [])

# =============================================================================
# СЕРВИС АНКЕТИРОВАНИЯ
# =============================================================================

class AISurveyService:
    """Упрощенный сервис анкетирования"""
    
    def __init__(self):
        self.surveys = {}
    
    def start_survey(self, user_id: int, survey_type: str = "basic") -> str:
        """Запуск анкетирования"""
        return "Давайте знакомиться! Как вас зовут?"
    
    def process_survey_response(self, user_id: int, response: str) -> Dict[str, Any]:
        """Обработка ответа анкеты"""
        return {
            'completed': False,
            'next_question': "Сколько вам лет?",
            'progress': 10
        }
    
    def is_survey_complete(self, user_id: int) -> bool:
        """Проверка завершения анкеты"""
        return False

# =============================================================================
# СЕРВИС СЖАТИЯ ПАМЯТИ
# =============================================================================

class MemoryCompressionService:
    """Сервис сжатия памяти"""
    
    def __init__(self):
        self.compression_lock = threading.Lock()
    
    def compress_memory(self, user_id: int, messages: List[Dict]) -> str:
        """Сжатие памяти пользователя"""
        if not messages:
            return ""
        
        # Простое сжатие - берем ключевые факты
        facts = []
        for msg in messages:
            content = msg.get('content', '')
            if any(keyword in content.lower() for keyword in ['зовут', 'возраст', 'вес', 'рост', 'цель']):
                facts.append(content[:100])
        
        return " | ".join(facts[:5])  # Максимум 5 фактов
    
    def should_compress(self, user_id: int, message_count: int) -> bool:
        """Проверка необходимости сжатия"""
        return message_count > 30

# =============================================================================
# СЕРВИС ПРОФИЛЕЙ
# =============================================================================

class ProfileService:
    """Сервис управления профилями пользователей"""
    
    def __init__(self):
        self.profiles = {}
    
    def create_profile(self, user_id: int, profile_data: Dict) -> bool:
        """Создание профиля пользователя"""
        try:
            self.profiles[user_id] = {
                'user_id': user_id,
                'created_at': datetime.now(),
                **profile_data
            }
            return True
        except Exception as e:
            logger.error(f"Ошибка создания профиля: {e}")
            return False
    
    def get_profile(self, user_id: int) -> Optional[Dict]:
        """Получение профиля пользователя"""
        return self.profiles.get(user_id)
    
    def update_profile(self, user_id: int, updates: Dict) -> bool:
        """Обновление профиля пользователя"""
        if user_id in self.profiles:
            self.profiles[user_id].update(updates)
            self.profiles[user_id]['updated_at'] = datetime.now()
            return True
        return False

# =============================================================================
# МЕНЕДЖЕР ТЕМ
# =============================================================================

class ThemeManager:
    """Менеджер тематических промптов"""
    
    def __init__(self, themes_dir: str = "themes"):
        self.themes_dir = Path(themes_dir)
        self.themes_cache = {}
    
    def load_theme(self, theme_name: str) -> str:
        """Загрузка темы"""
        if theme_name in self.themes_cache:
            return self.themes_cache[theme_name]
        
        theme_file = self.themes_dir / f"{theme_name}.txt"
        if theme_file.exists():
            try:
                with open(theme_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    self.themes_cache[theme_name] = content
                    return content
            except Exception as e:
                logger.error(f"Ошибка загрузки темы {theme_name}: {e}")
        
        return f"# Тема {theme_name} не найдена"
    
    def get_personality_prompt(self) -> str:
        """Получение промпта личности диетолога"""
        return self.load_theme("dietician_personality")
    
    def get_proactive_prompt(self) -> str:
        """Получение промпта для проактивных сообщений"""
        return self.load_theme("proactive_prompts")

# =============================================================================
# ФАБРИЧНЫЕ ФУНКЦИИ (для совместимости)
# =============================================================================

_nutrition_service = None
_lifestyle_service = None
_ai_survey_service = None
_memory_compression_service = None
_profile_service = None
_theme_manager = None
_bot_monitor = None

def get_nutrition_service():
    """Получение сервиса питания"""
    global _nutrition_service
    if _nutrition_service is None:
        _nutrition_service = NutritionService()
    return _nutrition_service

def get_lifestyle_service():
    """Получение сервиса образа жизни"""
    global _lifestyle_service
    if _lifestyle_service is None:
        _lifestyle_service = LifestyleService()
    return _lifestyle_service

def get_ai_survey_service():
    """Получение сервиса анкетирования"""
    global _ai_survey_service
    if _ai_survey_service is None:
        _ai_survey_service = AISurveyService()
    return _ai_survey_service

def get_memory_compression_service():
    """Получение сервиса сжатия памяти"""
    global _memory_compression_service
    if _memory_compression_service is None:
        _memory_compression_service = MemoryCompressionService()
    return _memory_compression_service

def get_profile_service():
    """Получение сервиса профилей"""
    global _profile_service
    if _profile_service is None:
        _profile_service = ProfileService()
    return _profile_service

def get_theme_manager():
    """Получение менеджера тем"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager()
    return _theme_manager

def get_bot_monitor():
    """Получение монитора бота"""
    global _bot_monitor
    if _bot_monitor is None:
        _bot_monitor = BotMonitor()
    return _bot_monitor

# =============================================================================
# TELEGRAM REPORTER
# =============================================================================

class TelegramReporter:
    """Отправка отчетов в Telegram"""
    
    def __init__(self, bot_token: str, admin_chat_id: int):
        self.bot_token = bot_token
        self.admin_chat_id = admin_chat_id
    
    def send_report(self, message: str) -> bool:
        """Отправка отчета"""
        try:
            # Здесь была бы реальная отправка через Telegram API
            logger.info(f"Отчет: {message}")
            return True
        except Exception as e:
            logger.error(f"Ошибка отправки отчета: {e}")
            return False
    
    def send_error_report(self, error: Exception, context: str = "") -> bool:
        """Отправка отчета об ошибке"""
        message = f"🚨 Ошибка: {str(error)}\nКонтекст: {context}"
        return self.send_report(message)

# =============================================================================
# LLM LOGGER
# =============================================================================

class LLMLogger:
    """Логгер для запросов к LLM"""
    
    def __init__(self, logs_dir: str = "llm_logs"):
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(exist_ok=True)
    
    def log_request(self, user_id: int, prompt: str, response: str):
        """Логирование запроса к LLM"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_file = self.logs_dir / f"llm_{user_id}_{timestamp}.json"
            
            log_data = {
                'timestamp': datetime.now().isoformat(),
                'user_id': user_id,
                'prompt': prompt[:1000],  # Ограничиваем размер
                'response': response[:2000],
                'prompt_length': len(prompt),
                'response_length': len(response)
            }
            
            with open(log_file, 'w', encoding='utf-8') as f:
                json.dump(log_data, f, ensure_ascii=False, indent=2)
                
        except Exception as e:
            logger.error(f"Ошибка логирования LLM запроса: {e}")
    
    def get_recent_logs(self, user_id: int, limit: int = 10) -> List[Dict]:
        """Получение последних логов"""
        try:
            log_files = list(self.logs_dir.glob(f"llm_{user_id}_*.json"))
            log_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            
            logs = []
            for log_file in log_files[:limit]:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs.append(json.load(f))
            
            return logs
        except Exception as e:
            logger.error(f"Ошибка получения логов: {e}")
            return []

# =============================================================================
# ИНИЦИАЛИЗАЦИЯ
# =============================================================================

def initialize_core_services():
    """Инициализация всех основных сервисов"""
    logger.info("🔧 Инициализация core сервисов")
    
    # Создаем необходимые директории
    for directory in ["llm_logs", "themes", "user_messages"]:
        Path(directory).mkdir(exist_ok=True)
    
    # Инициализируем сервисы
    get_nutrition_service()
    get_lifestyle_service()
    get_ai_survey_service()
    get_memory_compression_service()
    get_profile_service()
    get_theme_manager()
    get_bot_monitor()
    
    logger.info("✅ Core сервисы инициализированы")

# Автоматическая инициализация при импорте
if __name__ != "__main__":
    initialize_core_services()
