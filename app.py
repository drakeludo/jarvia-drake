from __future__ import annotations

import tkinter as tk
from pathlib import Path

from jarvis.assistant import JarvisAssistant
from jarvis.audio import JarvisVoice, OfflineSpeechRecognizer
from jarvis.config import load_settings
from jarvis.gui import JarvisDesktopApp, APP_NAME
from jarvis.license import get_license_manager


def main() -> None:
    settings = load_settings()

    # ─── Лицензия (неблокирующая) ─────────────
    lm = get_license_manager()
    li = lm.check_license()

    if not li.is_valid:
        # Показываем окно активации ПЕРЕД основным приложением
        root_act = tk.Tk()
        root_act.title(f"{APP_NAME} — Активация")
        root_act.geometry("460x340")
        root_act.configure(bg="#0a0e17")
        root_act.resizable(False, False)

        tk.Label(root_act, text=APP_NAME, font=("Bahnschrift SemiBold", 22, "bold"),
                 fg="#2dd4bf", bg="#0a0e17").pack(pady=(30, 8))
        tk.Label(root_act, text="Подписка не активна. Введите ключ.",
                 font=("Segoe UI", 11), fg="#94a3b8", bg="#0a0e17").pack(pady=(0, 12))
        tk.Label(root_act, text=f"HWID: {lm.hw_id[:16]}...",
                 font=("Consolas", 9), fg="#64748b", bg="#0a0e17").pack()

        key_var = tk.StringVar()
        entry = tk.Entry(root_act, textvariable=key_var, font=("Consolas", 12),
                         bg="#0d1320", fg="#e2e8f0", insertbackground="#2dd4bf",
                         relief="flat", justify="center")
        entry.pack(fill="x", padx=40, pady=14, ipady=8)

        result_lbl = tk.Label(root_act, text="", font=("Segoe UI", 10),
                              fg="#ef4444", bg="#0a0e17", wraplength=400)
        result_lbl.pack()

        def do_activate():
            key = key_var.get().strip()
            if not key:
                result_lbl.configure(text="Введите ключ.", fg="#ef4444")
                return
            ok, msg = lm.activate_license(key)
            if ok:
                result_lbl.configure(text=f"OK: {msg}", fg="#10b981")
                root_act.after(600, root_act.destroy)
            else:
                result_lbl.configure(text=msg, fg="#ef4444")

        tk.Button(root_act, text="Активировать", command=do_activate,
                  font=("Bahnschrift SemiCondensed", 13, "bold"), bg="#2dd4bf",
                  fg="#0a0e17", relief="flat", bd=0, padx=30, pady=10,
                  cursor="hand2").pack(pady=10)
        tk.Label(root_act, text="Нет ключа? Обратитесь к администратору.",
                 font=("Segoe UI", 9), fg="#475569", bg="#0a0e17").pack(pady=(6, 0))

        root_act.mainloop()

        # Проверяем снова
        if not lm.check_license().is_valid:
            return  # Пользователь закрыл окно без активации

    # ─── Запуск GUI ────────────────────────────
    assistant = JarvisAssistant(settings)
    voice = JarvisVoice(settings)
    listener = OfflineSpeechRecognizer(settings)
    app = JarvisDesktopApp(settings, assistant, voice, listener, lm)

    # ─── Запуск веб-сервера в фоне ─────────────
    try:
        from server import start_web_server
        start_web_server()
    except Exception:
        pass  # Сервер опционален

    # ─── Wake Word Detection ───────────────────
    if listener.available and listener.model:
        from jarvis.wake_word import WakeWordDetector
        detector = WakeWordDetector(
            model=listener.model,
            sample_rate=listener.sample_rate,
            device_index=listener.input_device_index,
        )
        def on_wake():
            app.root.after(0, app.on_wake_word_detected)
        def on_speech(text):
            app.root.after(0, lambda t=text: app.process_wake_word_speech(t))
        detector.set_callbacks(on_wake, on_speech)
        detector.start()
        app.wake_word_detector = detector

    app.run()


if __name__ == "__main__":
    main()
