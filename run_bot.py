#!/usr/bin/env python3
"""
Скрипт для запуска бота с автоматическим завершением при конфликте
"""

import subprocess
import sys
import time
import signal
import os

def run_bot_with_timeout():
    """Запускает бот с таймаутом для обнаружения конфликтов"""
    
    # Запускаем бот
    process = subprocess.Popen(
        [sys.executable, "pochemulandia_bot_with_db.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        universal_newlines=True,
        bufsize=1
    )
    
    print("Запуск бота...")
    
    # Читаем вывод процесса
    for line in process.stdout:
        print(line.rstrip())
        
        # Если видим ошибку конфликта, завершаем процесс
        if "TelegramConflictError" in line and "Conflict" in line:
            print("⚠️  Обнаружен конфликт - завершаем процесс...")
            process.terminate()
            process.wait()
            sys.exit(1)
        
        # Если бот успешно запустился, продолжаем
        if "Run polling for bot" in line:
            print("✅ Бот успешно запущен!")
            break
    
    # Ждем завершения процесса
    try:
        process.wait()
    except KeyboardInterrupt:
        print("\nПолучен сигнал завершения...")
        process.terminate()
        process.wait()

if __name__ == "__main__":
    run_bot_with_timeout() 