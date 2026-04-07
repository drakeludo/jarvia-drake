import sys
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox

# Импорт компонентов системы
from jarvis.config import load_settings
from jarvis.assistant import JarvisAssistant
from jarvis.audio import JarvisVoice, OfflineSpeechRecognizer
from jarvis.gui import JarvisDesktopApp

def main():
    try:
        # 1. Загрузка настроек
        settings = load_settings()

        # 2. Инициализация подсистем
        voice = JarvisVoice(settings)
        recognizer = OfflineSpeechRecognizer(settings)
        assistant = JarvisAssistant(settings)

        # 3. Создание и запуск GUI
        app = JarvisDesktopApp(
            settings=settings,
            assistant=assistant,
            voice=voice,
            listener=recognizer
        )

        print(f"--- {settings.assistant_name} Core Activated ---")
        app.run()

    except Exception as e:
        # Если что-то упало при запуске, покажем окно, а не молча закроемся
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Jarvis Boot Error", f"Критическая ошибка при запуске системы:\n{e}")
        sys.exit(1)

if __name__ == "__main__":
    main()