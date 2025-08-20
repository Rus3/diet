#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ОБЪЕДИНЕННЫЕ ТЕСТЫ ДЛЯ ДИЕТ-БОТА v8.0
==================================================
Все тесты в одном файле для упрощения структуры

| Реализовано          | Мокировано         |
|----------------------|--------------------|
| Базовые тесты        | Сложная логика     |
| Интеграционные       | Внешние API        |
| Функциональные       | Реальная БД        |
"""

import unittest
import sys
import os
from unittest.mock import Mock, patch, MagicMock
import tempfile
import sqlite3
import json
from datetime import datetime, timedelta

# Добавляем корневую директорию в путь
sys.path.insert(0, os.path.dirname(__file__))

# Импорты основных модулей
try:
    import main
    from core import (
        NutritionService, LifestyleService, AISurveyService,
        MemoryCompressionService, ProfileService, ThemeManager,
        BotMonitor, DatabaseChecker, LLMLogger
    )
except ImportError as e:
    print(f"Ошибка импорта: {e}")
    print("Некоторые тесты могут быть пропущены")


class TestNutritionService(unittest.TestCase):
    """Тесты сервиса питания"""
    
    def setUp(self):
        """Настройка тестов"""
        self.nutrition_service = NutritionService()
    
    def test_calculate_bmr_male(self):
        """Тест расчета BMR для мужчины"""
        bmr = self.nutrition_service.calculate_bmr(80, 180, 30, 'мужской')
        self.assertIsInstance(bmr, float)
        self.assertGreater(bmr, 1000)  # Разумное значение
        self.assertLess(bmr, 3000)
    
    def test_calculate_bmr_female(self):
        """Тест расчета BMR для женщины"""
        bmr = self.nutrition_service.calculate_bmr(65, 165, 25, 'женский')
        self.assertIsInstance(bmr, float)
        self.assertGreater(bmr, 1000)
        self.assertLess(bmr, 3000)
    
    def test_calculate_daily_calories(self):
        """Тест расчета суточных калорий"""
        bmr = 1500.0
        calories = self.nutrition_service.calculate_daily_calories(bmr, 'средний')
        expected = bmr * 1.375
        self.assertAlmostEqual(calories, expected, places=2)
    
    def test_calculate_daily_calories_unknown_activity(self):
        """Тест расчета калорий с неизвестным уровнем активности"""
        bmr = 1500.0
        calories = self.nutrition_service.calculate_daily_calories(bmr, 'неизвестный')
        expected = bmr * 1.375  # Должен использовать средний уровень
        self.assertAlmostEqual(calories, expected, places=2)
    
    def test_get_nutrition_advice(self):
        """Тест получения совета по питанию"""
        profile = {'age': 30, 'weight': 70}
        advice = self.nutrition_service.get_nutrition_advice(profile)
        self.assertIsInstance(advice, str)
        self.assertGreater(len(advice), 10)


class TestLifestyleService(unittest.TestCase):
    """Тесты сервиса образа жизни"""
    
    def setUp(self):
        """Настройка тестов"""
        self.lifestyle_service = LifestyleService()
    
    def test_analyze_lifestyle(self):
        """Тест анализа образа жизни"""
        user_id = 12345
        messages = [
            {'content': 'Я мало сплю'},
            {'content': 'Много работаю'},
            {'content': 'Стрессую часто'}
        ]
        
        analysis = self.lifestyle_service.analyze_lifestyle(user_id, messages)
        
        self.assertIsInstance(analysis, dict)
        self.assertIn('activity_level', analysis)
        self.assertIn('sleep_pattern', analysis)
        self.assertIn('stress_level', analysis)
        self.assertIn('recommendations', analysis)
    
    def test_get_lifestyle_recommendations(self):
        """Тест получения рекомендаций"""
        analysis = {
            'activity_level': 'низкий',
            'recommendations': ['Больше двигаться', 'Пить воду']
        }
        
        recommendations = self.lifestyle_service.get_lifestyle_recommendations(analysis)
        
        self.assertIsInstance(recommendations, list)
        self.assertEqual(len(recommendations), 2)


class TestMemoryCompressionService(unittest.TestCase):
    """Тесты сервиса сжатия памяти"""
    
    def setUp(self):
        """Настройка тестов"""
        self.memory_service = MemoryCompressionService()
    
    def test_compress_memory_empty(self):
        """Тест сжатия пустой памяти"""
        result = self.memory_service.compress_memory(12345, [])
        self.assertEqual(result, "")
    
    def test_compress_memory_with_facts(self):
        """Тест сжатия памяти с фактами"""
        messages = [
            {'content': 'Меня зовут Иван'},
            {'content': 'Мне 30 лет'},
            {'content': 'Мой вес 80 кг'},
            {'content': 'Просто болтовня'},
            {'content': 'Мой рост 180 см'}
        ]
        
        result = self.memory_service.compress_memory(12345, messages)
        
        self.assertIsInstance(result, str)
        self.assertIn('зовут', result)
        self.assertIn('лет', result)
        # Не должно включать просто болтовню
        self.assertNotIn('болтовня', result)
    
    def test_should_compress(self):
        """Тест проверки необходимости сжатия"""
        # Не должно сжимать при малом количестве сообщений
        self.assertFalse(self.memory_service.should_compress(12345, 20))
        
        # Должно сжимать при большом количестве
        self.assertTrue(self.memory_service.should_compress(12345, 40))


class TestProfileService(unittest.TestCase):
    """Тесты сервиса профилей"""
    
    def setUp(self):
        """Настройка тестов"""
        self.profile_service = ProfileService()
    
    def test_create_profile(self):
        """Тест создания профиля"""
        user_id = 12345
        profile_data = {
            'name': 'Тест',
            'age': 30,
            'weight': 70
        }
        
        result = self.profile_service.create_profile(user_id, profile_data)
        
        self.assertTrue(result)
        self.assertIn(user_id, self.profile_service.profiles)
        
        profile = self.profile_service.profiles[user_id]
        self.assertEqual(profile['name'], 'Тест')
        self.assertEqual(profile['age'], 30)
        self.assertIn('created_at', profile)
    
    def test_get_profile_existing(self):
        """Тест получения существующего профиля"""
        user_id = 12345
        profile_data = {'name': 'Тест'}
        
        self.profile_service.create_profile(user_id, profile_data)
        profile = self.profile_service.get_profile(user_id)
        
        self.assertIsNotNone(profile)
        self.assertEqual(profile['name'], 'Тест')
    
    def test_get_profile_nonexistent(self):
        """Тест получения несуществующего профиля"""
        profile = self.profile_service.get_profile(99999)
        self.assertIsNone(profile)
    
    def test_update_profile(self):
        """Тест обновления профиля"""
        user_id = 12345
        self.profile_service.create_profile(user_id, {'name': 'Старое'})
        
        result = self.profile_service.update_profile(user_id, {'name': 'Новое', 'age': 25})
        
        self.assertTrue(result)
        profile = self.profile_service.get_profile(user_id)
        self.assertEqual(profile['name'], 'Новое')
        self.assertEqual(profile['age'], 25)
        self.assertIn('updated_at', profile)


class TestThemeManager(unittest.TestCase):
    """Тесты менеджера тем"""
    
    def setUp(self):
        """Настройка тестов"""
        self.theme_manager = ThemeManager()
    
    def test_load_theme_nonexistent(self):
        """Тест загрузки несуществующей темы"""
        theme = self.theme_manager.load_theme('несуществующая_тема')
        self.assertIn('не найдена', theme)
    
    def test_get_personality_prompt(self):
        """Тест получения промпта личности"""
        prompt = self.theme_manager.get_personality_prompt()
        self.assertIsInstance(prompt, str)
    
    def test_get_proactive_prompt(self):
        """Тест получения промпта для проактивных сообщений"""
        prompt = self.theme_manager.get_proactive_prompt()
        self.assertIsInstance(prompt, str)


class TestBotMonitor(unittest.TestCase):
    """Тесты монитора бота"""
    
    def setUp(self):
        """Настройка тестов"""
        self.monitor = BotMonitor()
    
    def test_get_system_stats(self):
        """Тест получения статистики системы"""
        stats = self.monitor.get_system_stats()
        
        self.assertIsInstance(stats, dict)
        self.assertIn('uptime', stats)
        self.assertIn('error_count', stats)
        self.assertIn('status', stats)
        self.assertEqual(stats['status'], 'running')
    
    def test_increment_error_count(self):
        """Тест увеличения счетчика ошибок"""
        initial_count = self.monitor.error_count
        self.monitor.increment_error_count()
        self.assertEqual(self.monitor.error_count, initial_count + 1)


class TestDatabaseChecker(unittest.TestCase):
    """Тесты проверки базы данных"""
    
    def setUp(self):
        """Настройка тестов"""
        # Создаем временную БД для тестов
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
        
        # Создаем тестовую БД
        conn = sqlite3.connect(self.temp_db.name)
        conn.execute('CREATE TABLE test_table (id INTEGER PRIMARY KEY, name TEXT)')
        conn.execute('INSERT INTO test_table (name) VALUES (?)', ('test',))
        conn.commit()
        conn.close()
        
        self.db_checker = DatabaseChecker(self.temp_db.name)
    
    def tearDown(self):
        """Очистка после тестов"""
        os.unlink(self.temp_db.name)
    
    def test_check_database_success(self):
        """Тест успешной проверки БД"""
        result = self.db_checker.check_database()
        
        self.assertIsInstance(result, dict)
        self.assertEqual(result['status'], 'ok')
        self.assertIn('tables', result)
        self.assertIn('test_table', result['tables'])
        self.assertEqual(result['tables']['test_table'], 1)
    
    def test_check_database_nonexistent(self):
        """Тест проверки несуществующей БД"""
        bad_checker = DatabaseChecker('несуществующая_бд.db')
        result = bad_checker.check_database()
        
        self.assertEqual(result['status'], 'error')
        self.assertIn('error', result)


class TestLLMLogger(unittest.TestCase):
    """Тесты логгера LLM"""
    
    def setUp(self):
        """Настройка тестов"""
        self.temp_dir = tempfile.mkdtemp()
        self.llm_logger = LLMLogger(self.temp_dir)
    
    def tearDown(self):
        """Очистка после тестов"""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_log_request(self):
        """Тест логирования запроса"""
        user_id = 12345
        prompt = "Тестовый промпт"
        response = "Тестовый ответ"
        
        self.llm_logger.log_request(user_id, prompt, response)
        
        # Проверяем, что файл создался
        log_files = list(self.llm_logger.logs_dir.glob(f"llm_{user_id}_*.json"))
        self.assertEqual(len(log_files), 1)
        
        # Проверяем содержимое
        with open(log_files[0], 'r', encoding='utf-8') as f:
            log_data = json.load(f)
        
        self.assertEqual(log_data['user_id'], user_id)
        self.assertEqual(log_data['prompt'], prompt)
        self.assertEqual(log_data['response'], response)
    
    def test_get_recent_logs_empty(self):
        """Тест получения логов когда их нет"""
        logs = self.llm_logger.get_recent_logs(12345)
        self.assertEqual(logs, [])


class TestMainModule(unittest.TestCase):
    """Тесты основного модуля"""
    
    @patch('main.TeleBot')
    def test_diet_bot_initialization(self, mock_telebot):
        """Тест инициализации DietBot"""
        mock_bot_instance = Mock()
        mock_telebot.return_value = mock_bot_instance
        
        bot = main.DietBot('fake_token')
        
        self.assertIsNotNone(bot.ai_dietician)
        self.assertIsNotNone(bot.proactive_service)
        self.assertIsInstance(bot.message_accumulators, dict)
    
    def test_message_processor_sanitize_markdown(self):
        """Тест обработки markdown"""
        processor = main.MessageProcessor()
        
        test_cases = [
            ("**жирный**", "<b>жирный</b>"),
            ("*курсив*", "<i>курсив</i>"),
            ("### Заголовок", "<b>Заголовок</b>"),
            ("## Заголовок 2", "<b>Заголовок 2</b>"),
            ("# Заголовок 1", "<b>Заголовок 1</b>")
        ]
        
        for input_text, expected in test_cases:
            with self.subTest(input=input_text):
                result = processor.sanitize_markdown(input_text)
                self.assertIn(expected, result)
    
    def test_patient_profile_creation(self):
        """Тест создания профиля пациента"""
        profile = main.PatientProfile(
            user_id=12345,
            имя="Тест",
            возраст=30,
            вес=70.0,
            рост=175.0,
            пол="мужской"
        )
        
        self.assertEqual(profile.user_id, 12345)
        self.assertEqual(profile.имя, "Тест")
        self.assertEqual(profile.возраст, 30)
        self.assertIsInstance(profile.дата_создания, datetime)
    
    def test_accumulated_message_creation(self):
        """Тест создания накопленного сообщения"""
        message = main.AccumulatedMessage(
            message_text="Тест",
            timestamp=datetime.now(),
            message_id=123,
            chat_id=456
        )
        
        self.assertEqual(message.message_text, "Тест")
        self.assertEqual(message.message_id, 123)
        self.assertEqual(message.chat_id, 456)


class TestIntegration(unittest.TestCase):
    """Интеграционные тесты"""
    
    def setUp(self):
        """Настройка интеграционных тестов"""
        self.temp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.temp_db.close()
    
    def tearDown(self):
        """Очистка после тестов"""
        os.unlink(self.temp_db.name)
    
    def test_dialog_storage_service_integration(self):
        """Тест интеграции с сервисом хранения диалогов"""
        storage = main.DialogStorageService(self.temp_db.name)
        
        user_id = 12345
        message_type = "user"
        content = "Тестовое сообщение"
        
        # Сохраняем сообщение
        storage.save_message(user_id, message_type, content)
        
        # Получаем сообщения
        messages = storage.get_recent_messages(user_id, 10)
        
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0][0], message_type)
        self.assertEqual(messages[0][1], content)
    
    def test_ai_dietician_integration(self):
        """Тест интеграции ИИ-диетолога"""
        # Создаем временную БД
        storage = main.DialogStorageService(self.temp_db.name)
        
        # Мокируем LLM адаптер
        with patch('main.LLMAdapter') as mock_llm:
            mock_llm.return_value.call_llm.return_value = "Тестовый ответ от ИИ"
            
            dietician = main.AIDietician()
            dietician.dialog_storage = storage
            
            user_id = 12345
            message = "Привет, как дела?"
            
            response = dietician.process_message(user_id, message)
            
            self.assertIsInstance(response, str)
            self.assertGreater(len(response), 0)
            
            # Проверяем, что сообщения сохранились
            messages = storage.get_recent_messages(user_id, 10)
            self.assertEqual(len(messages), 2)  # user + assistant


class TestErrorHandling(unittest.TestCase):
    """Тесты обработки ошибок"""
    
    def test_nutrition_service_error_handling(self):
        """Тест обработки ошибок в сервисе питания"""
        service = NutritionService()
        
        # Тест с некорректными данными
        try:
            bmr = service.calculate_bmr(-10, 0, -5, "неизвестный")
            # Должен вернуть какое-то значение, не упасть
            self.assertIsInstance(bmr, float)
        except Exception as e:
            self.fail(f"Сервис питания упал при некорректных данных: {e}")
    
    def test_database_error_handling(self):
        """Тест обработки ошибок БД"""
        # Создаем checker с несуществующей БД
        checker = DatabaseChecker("несуществующая_база.db")
        result = checker.check_database()
        
        # Должен вернуть ошибку, а не упасть
        self.assertEqual(result['status'], 'error')
        self.assertIn('error', result)


def run_tests():
    """Запуск всех тестов"""
    # Создаем test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Добавляем все тестовые классы
    test_classes = [
        TestNutritionService,
        TestLifestyleService,
        TestMemoryCompressionService,
        TestProfileService,
        TestThemeManager,
        TestBotMonitor,
        TestDatabaseChecker,
        TestLLMLogger,
        TestMainModule,
        TestIntegration,
        TestErrorHandling
    ]
    
    for test_class in test_classes:
        tests = loader.loadTestsFromTestCase(test_class)
        suite.addTests(tests)
    
    # Запускаем тесты
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Возвращаем результат
    return result.wasSuccessful()


if __name__ == '__main__':
    print("🧪 Запуск объединенных тестов диет-бота v8.0")
    print("=" * 50)
    
    success = run_tests()
    
    if success:
        print("\n✅ Все тесты прошли успешно!")
        exit(0)
    else:
        print("\n❌ Некоторые тесты провалились!")
        exit(1)
