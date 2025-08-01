#!/usr/bin/env python3
"""
Тест умной системы локальных ответов
"""

from smart_local_responses import smart_responses

def test_smart_responses():
    """Тестируем умную систему ответов"""
    print("🧪 Тестирование умной системы локальных ответов...\n")
    
    # Тестовые вопросы
    test_questions = [
        "Почему светит солнце?",
        "Какие животные живут в лесу?",
        "Сколько планет в Солнечной системе?",
        "Почему идёт дождь?",
        "Как работают машины?",
        "Почему небо голубое?",
        "Что такое радуга?"
    ]
    
    # Тестируем для разных возрастов
    ages = [4, 7, 10]
    
    for age in ages:
        print(f"📚 Возраст {age} лет:")
        print("-" * 40)
        
        for question in test_questions[:3]:  # Тестируем первые 3 вопроса
            response = smart_responses.generate_response(question, age)
            print(f"❓ {question}")
            print(f"💬 {response}")
            print()
        
        print()

if __name__ == "__main__":
    test_smart_responses() 