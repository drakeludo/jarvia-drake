from __future__ import annotations

from pathlib import Path
from threading import Thread
import math
import tkinter as tk
from tkinter import scrolledtext, messagebox

from jarvis.assistant import JarvisAssistant
from jarvis.audio import JarvisVoice, OfflineSpeechRecognizer, SpeechResult
from jarvis.config import Settings
from jarvis.license import LicenseManager


APP_NAME = "Jarvis Ludomans V1"
APP_VERSION = "1.0.0"


EXAMPLE_COMMANDS = [
    "Открой YouTube Music и включи мой плейлист",
    "Открой браузер и YouTube",
    "Открой Discord и напиши в чат я уже на месте",
    "Открой мою игру",
    "Выключи музыку",
    "Включи музыку",
]

COLORS = {
    "bg_primary": "#0a0e17",
    "bg_panel": "#0d1320",
    "bg_card": "#111a2b",
    "bg_input": "#0f1724",
    "border": "#1a2740",
    "border_active": "#2dd4bf",
    "accent_teal": "#2dd4bf",
    "accent_cyan": "#06b6d4",
    "accent_blue": "#3b82f6",
    "accent_amber": "#f59e0b",
    "accent_red": "#ef4444",
    "accent_green": "#10b981",
    "accent_purple": "#8b5cf6",
    "text_primary": "#e2e8f0",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    "text_user": "#38bdf8",
    "text_assistant": "#34d399",
    "text_system": "#fbbf24",
    "text_voice": "#fb923c",
}


class JarvisDesktopApp:
    def __init__(
        self,
        settings: Settings,
        assistant: JarvisAssistant,
        voice: JarvisVoice,
        listener: OfflineSpeechRecognizer,
        license_manager: LicenseManager | None = None,
    ):
        self.settings = settings
        self.assistant = assistant
        self.voice = voice
        self.listener = listener
        self.license_manager = license_manager
        self.wake_word_detector = None

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME}")
        self.root.geometry("1520x960")
        self.root.minsize(1280, 800)
        self.root.configure(bg=COLORS["bg_primary"])

        self.auto_speak = tk.BooleanVar(value=settings.auto_speak)
        self.mode_var = tk.StringVar(value="SYSTEM READY")
        self.status_var = tk.StringVar(value=self._build_status_line())
        self.connection_var = tk.StringVar(value=self._connection_line())
        self.orb_phase = 0.0
        self.is_busy = False
        self.is_listening = False
        self.is_continuous = False  # непрерывный режим

        # Energy bar для VAD визуализации
        self.energy_level = 0.0

        self._build_layout()
        self._refresh_controls()
        self._append_action(f"speech: {self.listener.status_message}")

        license_text = ""
        if self.license_manager:
            li = self.license_manager.check_license()
            license_text = f" | {li.status_text}"

        self._append_dialog("SYSTEM", f"{APP_NAME} v{APP_VERSION} — Контур готов к работе.{license_text}")

        if settings.auto_speak:
            self.voice.speak("Система готова.")

        # Горячие клавиши
        self.root.bind("<Control-Return>", self._submit_event)
        self.root.bind("<F6>", self._listen_event)
        self.root.bind("<Escape>", self._stop_voice_event)
        # Push-to-talk: удержание Space (когда фокус не на текстовом поле)
        self._ptt_held = False
        self.root.bind("<space>", self._ptt_press)
        self.root.bind("<KeyRelease-space>", self._ptt_release)
        # Правый Ctrl как push-to-talk
        self.root.bind("<Control_R>", self._ptt_press)
        self.root.bind("<KeyRelease-Control_R>", self._ptt_release)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(55, self._animate_orb)

    def run(self) -> None:
        self.root.mainloop()

    # ─── LAYOUT ──────────────────────────────────────────────

    def _build_layout(self) -> None:
        self.root.grid_columnconfigure(0, weight=0, minsize=340)
        self.root.grid_columnconfigure(1, weight=1, minsize=640)
        self.root.grid_columnconfigure(2, weight=0, minsize=380)
        self.root.grid_rowconfigure(1, weight=1)

        header = self._header()
        header.grid(row=0, column=0, columnspan=3, sticky="nsew")

        left = self._panel(self.root, "⚡ БЫСТРЫЕ КОМАНДЫ", "Сценарии")
        left.grid(row=1, column=0, sticky="nsew", padx=(20, 10), pady=(0, 20))

        center = self._panel(self.root, "◉ CORE REACTOR", "Голос и выполнение")
        center.grid(row=1, column=1, sticky="nsew", padx=0, pady=(0, 20))

        right = self._panel(self.root, "◈ СИСТЕМНЫЙ ЛОГ", "Действия и конфиг")
        right.grid(row=1, column=2, sticky="nsew", padx=(10, 20), pady=(0, 20))

        self._build_left_panel(left)
        self._build_center_panel(center)
        self._build_right_panel(right)

    def _header(self) -> tk.Frame:
        header = tk.Frame(self.root, bg=COLORS["bg_panel"], padx=28, pady=18)
        header.grid_columnconfigure(0, weight=1)
        header.grid_columnconfigure(1, weight=0)

        title_wrap = tk.Frame(header, bg=COLORS["bg_panel"])
        title_wrap.grid(row=0, column=0, sticky="w")

        tk.Label(
            title_wrap,
            text=f"{APP_NAME} // DESKTOP COMMAND CORE",
            font=("Bahnschrift SemiCondensed", 11, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w")
        tk.Label(
            title_wrap,
            text=self.settings.assistant_name.upper(),
            font=("Bahnschrift SemiBold", 34, "bold"),
            fg=COLORS["text_primary"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(2, 0))
        tk.Label(
            title_wrap,
            textvariable=self.status_var,
            font=("Consolas", 10),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(6, 0))

        status_card = tk.Frame(
            header,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=20,
            pady=14,
        )
        status_card.grid(row=0, column=1, sticky="e")

        tk.Label(
            status_card,
            text="LINK STATUS",
            font=("Bahnschrift SemiCondensed", 10, "bold"),
            fg=COLORS["accent_amber"],
            bg=COLORS["bg_card"],
        ).pack(anchor="w")
        tk.Label(
            status_card,
            textvariable=self.connection_var,
            justify="left",
            font=("Consolas", 10),
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_card"],
        ).pack(anchor="w", pady=(4, 0))

        return header

    def _panel(self, root: tk.Misc, title: str, subtitle: str) -> tk.Frame:
        panel = tk.Frame(
            root,
            bg=COLORS["bg_panel"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=18,
            pady=18,
        )
        tk.Label(
            panel,
            text=title,
            font=("Bahnschrift SemiCondensed", 11, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w")
        tk.Label(
            panel,
            text=subtitle,
            font=("Segoe UI", 9),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(2, 14))
        return panel

    # ─── LEFT PANEL ──────────────────────────────────────────

    def _build_left_panel(self, parent: tk.Frame) -> None:
        quick_wrap = tk.Frame(parent, bg=COLORS["bg_panel"])
        quick_wrap.pack(fill="x")

        for prompt in EXAMPLE_COMMANDS:
            btn = self._action_button(
                quick_wrap,
                prompt,
                lambda value=prompt: self._fill_prompt(value),
                fill=COLORS["bg_card"],
                accent=COLORS["border_active"],
                fg=COLORS["text_primary"],
            )
            btn.pack(fill="x", pady=5, ipady=4)

        info = tk.Frame(parent, bg=COLORS["bg_panel"], pady=16)
        info.pack(fill="both", expand=True)

        tk.Label(
            info,
            text="Офлайн голос",
            font=("Bahnschrift SemiCondensed", 12, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w")
        tk.Label(
            info,
            text=(
                "Озвучка локально через Windows SAPI. "
                "Распознавание через Vosk с VAD."
            ),
            wraplength=280,
            justify="left",
            font=("Segoe UI", 9),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(6, 14))

        self.voice_toggle = tk.Checkbutton(
            info,
            text="Автоозвучка ответа",
            variable=self.auto_speak,
            onvalue=True,
            offvalue=False,
            font=("Segoe UI Semibold", 10),
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_panel"],
            activebackground=COLORS["bg_panel"],
            activeforeground=COLORS["text_secondary"],
            selectcolor=COLORS["bg_card"],
        )
        self.voice_toggle.pack(anchor="w")

        settings_btn = self._action_button(
            info,
            "⚙ Настройки / Алиасы",
            self._open_settings,
            fill=COLORS["bg_card"],
            accent=COLORS["accent_purple"],
            fg=COLORS["text_secondary"],
        )
        settings_btn.pack(fill="x", pady=(14, 0), ipady=4)

        tk.Label(
            info,
            text="ПРОБЕЛ / Правый Ctrl — слушать\n"
                 "F6 — однократное слушание\n"
                 "Ctrl+Enter — отправка\n"
                 "Esc — стоп голос",
            font=("Consolas", 9),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(14, 0))

    # ─── CENTER PANEL ────────────────────────────────────────

    def _build_center_panel(self, parent: tk.Frame) -> None:
        top = tk.Frame(parent, bg=COLORS["bg_panel"])
        top.pack(fill="x")

        self.orb_canvas = tk.Canvas(
            top,
            width=580,
            height=340,
            bg=COLORS["bg_panel"],
            highlightthickness=0,
        )
        self.orb_canvas.pack(fill="x", pady=(2, 8))

        # Energy bar — визуализация уровня звука
        energy_frame = tk.Frame(top, bg=COLORS["bg_panel"])
        energy_frame.pack(fill="x", padx=40)
        tk.Label(
            energy_frame,
            text="AUDIO LEVEL",
            font=("Bahnschrift SemiCondensed", 9, "bold"),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w")
        self.energy_canvas = tk.Canvas(
            energy_frame,
            height=8,
            bg=COLORS["bg_input"],
            highlightthickness=0,
        )
        self.energy_canvas.pack(fill="x", pady=(2, 0))
        self._draw_energy_bar()

        # Статус
        status_strip = tk.Frame(top, bg=COLORS["bg_panel"])
        status_strip.pack(fill="x", pady=(6, 0))
        tk.Label(
            status_strip,
            text="CURRENT MODE",
            font=("Bahnschrift SemiCondensed", 10, "bold"),
            fg=COLORS["accent_amber"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w")
        tk.Label(
            status_strip,
            textvariable=self.mode_var,
            font=("Bahnschrift SemiBold", 18, "bold"),
            fg=COLORS["text_primary"],
            bg=COLORS["bg_panel"],
        ).pack(anchor="w", pady=(2, 0))

        # Диалог
        self.dialog = scrolledtext.ScrolledText(
            parent,
            height=14,
            font=("Consolas", 10),
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            wrap="word",
            padx=16,
            pady=14,
            borderwidth=0,
        )
        self.dialog.pack(fill="both", expand=True, pady=(12, 12))
        self.dialog.configure(state="disabled")

        # Ввод
        composer = tk.Frame(parent, bg=COLORS["bg_panel"])
        composer.pack(fill="x")

        self.prompt_box = tk.Text(
            composer,
            height=4,
            font=("Segoe UI", 12),
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["accent_teal"],
            relief="flat",
            wrap="word",
            padx=14,
            pady=12,
            borderwidth=0,
        )
        self.prompt_box.pack(fill="x")

        controls = tk.Frame(composer, bg=COLORS["bg_panel"], pady=12)
        controls.pack(fill="x")

        # Кнопка слушать (однократная)
        self.listen_button = self._action_button(
            controls, "🎤 Слушать", self._start_listening,
            fill=COLORS["bg_card"], accent=COLORS["accent_green"], fg=COLORS["text_primary"],
        )
        self.listen_button.pack(side="left")

        # Кнопка непрерывного слушания
        self.continuous_button = self._action_button(
            controls, "🔄 Пост. слушание", self._toggle_continuous,
            fill=COLORS["bg_card"], accent=COLORS["accent_blue"], fg=COLORS["text_secondary"],
        )
        self.continuous_button.pack(side="left", padx=6)

        self.send_button = self._action_button(
            controls, "▶ Выполнить", self._submit_prompt,
            fill=COLORS["accent_teal"], accent=COLORS["accent_cyan"], fg="#0a0e17",
        )
        self.send_button.pack(side="left", padx=6)

        self.stop_voice_button = self._action_button(
            controls, "⏹ Стоп", self._stop_voice,
            fill=COLORS["bg_card"], accent=COLORS["accent_red"], fg=COLORS["text_secondary"],
        )
        self.stop_voice_button.pack(side="left", padx=6)

        self.reset_button = self._action_button(
            controls, "✕ Сброс", self._reset_dialog,
            fill=COLORS["bg_card"], accent=COLORS["accent_amber"], fg=COLORS["text_secondary"],
        )
        self.reset_button.pack(side="right")

    # ─── RIGHT PANEL ─────────────────────────────────────────

    def _build_right_panel(self, parent: tk.Frame) -> None:
        self.action_log = scrolledtext.ScrolledText(
            parent,
            height=18,
            font=("Consolas", 9),
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"],
            relief="flat",
            wrap="word",
            padx=14,
            pady=14,
            borderwidth=0,
        )
        self.action_log.pack(fill="both", expand=True)
        self.action_log.configure(state="disabled")

        aliases = self.assistant.tools.available_aliases()
        config_text = (
            f"API: {'готов' if self.assistant.is_configured else 'нет ключа'}\n"
            f"Модель: {self.settings.model}\n"
            f"Vosk: {self.listener.status_message}\n"
            f"Микрофон: {self.listener.device_summary}\n"
            f"Конфиг: {self.settings.config_path}\n\n"
            f"Сайты: {', '.join(aliases['sites']) or 'нет'}\n\n"
            f"Приложения: {', '.join(aliases['apps']) or 'нет'}\n\n"
            f"Плейлисты: {', '.join(aliases['playlists']) or 'нет'}\n\n"
            f"Игры: {', '.join(aliases['games']) or 'нет'}"
        )

        self.system_info = scrolledtext.ScrolledText(
            parent,
            height=13,
            font=("Consolas", 9),
            bg=COLORS["bg_input"],
            fg=COLORS["text_muted"],
            relief="flat",
            wrap="word",
            padx=14,
            pady=14,
            borderwidth=0,
        )
        self.system_info.pack(fill="both", expand=True, pady=(12, 0))
        self.system_info.insert("1.0", config_text)
        self.system_info.configure(state="disabled")

    # ─── BUTTON FACTORY ──────────────────────────────────────

    def _action_button(
        self,
        parent: tk.Misc,
        text: str,
        command,
        *,
        fill: str,
        accent: str,
        fg: str,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("Bahnschrift SemiCondensed", 11, "bold"),
            bg=fill,
            fg=fg,
            activebackground=accent,
            activeforeground=fg,
            relief="flat",
            bd=0,
            padx=14,
            pady=10,
            cursor="hand2",
        )

    # ─── ENERGY BAR ──────────────────────────────────────────

    def _draw_energy_bar(self) -> None:
        self.energy_canvas.delete("all")
        width = int(self.energy_canvas.winfo_width()) or 500
        fill_width = int(width * max(0.0, min(1.0, self.energy_level)))

        if fill_width > 0:
            if self.energy_level > 0.6:
                color = COLORS["accent_green"]
            elif self.energy_level > 0.3:
                color = COLORS["accent_amber"]
            else:
                color = COLORS["text_muted"]
            self.energy_canvas.create_rectangle(
                0, 0, fill_width, 8,
                fill=color, outline=""
            )
        self.root.after(50, self._draw_energy_bar)

    # ─── PUSH-TO-TALK ────────────────────────────────────────

    def _ptt_press(self, event) -> str:
        if self._ptt_held or self.is_busy:
            return ""
        # Проверяем что фокус не на текстовом поле
        focused = self.root.focus_get()
        if focused in (self.prompt_box, self.dialog):
            return ""
        self._ptt_held = True
        self._start_listening()
        return "break"

    def _ptt_release(self, event) -> str:
        if self._ptt_held:
            self._ptt_held = False
            # Не останавливаем — пусть распознавание завершится само
        return "break"

    # ─── EVENTS ──────────────────────────────────────────────

    def _fill_prompt(self, text: str) -> None:
        self.prompt_box.delete("1.0", "end")
        self.prompt_box.insert("1.0", text)
        self.prompt_box.focus_set()

    def _submit_event(self, event) -> str:
        del event
        self._submit_prompt()
        return "break"

    def _listen_event(self, event) -> str:
        del event
        self._start_listening()
        return "break"

    def _stop_voice_event(self, event) -> str:
        del event
        self._stop_voice()
        return "break"

    def _submit_prompt(self) -> None:
        if self.is_busy:
            return

        message = self.prompt_box.get("1.0", "end-1c").strip()
        if not message:
            return

        self.prompt_box.delete("1.0", "end")
        self._append_dialog("USER", message)
        self._set_mode("PROCESSING")
        self.is_busy = True
        self._refresh_controls()

        Thread(
            target=self._process_message,
            args=(message,),
            name="jarvis-request",
            daemon=True,
        ).start()

    def _process_message(self, message: str) -> None:
        result = self.assistant.handle_user_message(message)
        self.root.after(0, lambda: self._apply_result(result))

    def _apply_result(self, result: dict) -> None:
        self.is_busy = False
        self._refresh_controls()

        actions = result.get("actions", [])
        for item in actions:
            details = f"{item['action']}: {item['details']}"
            self._append_action(details)

        reply = result.get("reply", "Ответ не получен.")
        self._append_dialog("ASSISTANT", reply)

        for item in actions:
            action = item.get("action", "")
            if action in ("system_control",):
                details = item.get("details", "").lower()
                if "выключен" in details or "перезагружен" in details:
                    self.root.after(100, lambda d=details: self._confirm_system_action(d))

        if self.auto_speak.get():
            self.voice.speak(reply)

        self._set_mode("READY" if result.get("ok") else "ERROR")

    def _confirm_system_action(self, details: str) -> None:
        if messagebox.askyesno("Подтверждение", f"{details}\n\nОтменить выполнение?"):
            import os
            os.system("shutdown /a")
            self._append_dialog("SYSTEM", "⚠️ Действие отменено пользователем.")

    # ─── VOICE: SINGLE ───────────────────────────────────────

    def _start_listening(self) -> None:
        if self.is_busy or self.is_listening or self.is_continuous:
            return

        if not self.listener.available:
            self._append_action(f"microphone: {self.listener.status_message}")
            self._set_mode("ERROR")
            return

        try:
            self.assistant.tools.control_media("pause")
        except Exception:
            pass

        self.voice.stop()
        self.is_listening = True
        self._set_mode("LISTENING")
        self._refresh_controls()
        self._append_action("🎤 Локальное распознавание Vosk...")

        Thread(
            target=self._listen_once,
            name="jarvis-listen",
            daemon=True,
        ).start()

    def _listen_once(self) -> None:
        result = self.listener.listen_once(self.settings.listen_timeout_seconds)
        self.root.after(0, lambda: self._apply_speech_result(result))

    def _apply_speech_result(self, result: SpeechResult) -> None:
        self.is_listening = False
        self._refresh_controls()

        if not result.ok:
            self._append_action(f"microphone: {result.details}")
            self._set_mode("READY")
            return

        self._append_action(f"🎤 Распознано: {result.details}")
        self._fill_prompt(result.text)
        self._append_dialog("VOICE", result.text)
        self._submit_prompt()

    # ─── VOICE: CONTINUOUS ───────────────────────────────────

    def _toggle_continuous(self) -> None:
        if self.is_busy:
            return

        if self.is_continuous:
            self._stop_continuous()
        else:
            self._start_continuous()

    def _start_continuous(self) -> None:
        if not self.listener.available:
            self._append_action("microphone: VAD недоступен")
            self._set_mode("ERROR")
            return

        self.is_continuous = True
        self._set_mode("CONTINUOUS LISTENING")
        self._refresh_controls()
        self._append_action("🔄 Непрерывное слушание включено. Говорите когда угодно.")

        if self.auto_speak.get():
            self.voice.speak("Непрерывное слушание включено.")

        self.listener.start_continuous_listening(self._on_continuous_speech)

    def _stop_continuous(self) -> None:
        self.is_continuous = False
        self.listener.stop_continuous_listening()
        self._refresh_controls()
        self._append_action("🔄 Непрерывное слушание выключено.")
        self._set_mode("READY")

    def _on_continuous_speech(self, result: SpeechResult) -> None:
        if result.ok and result.text.strip():
            self.root.after(0, lambda: self._apply_continuous_result(result))

    def _apply_continuous_result(self, result: SpeechResult) -> None:
        self._append_action(f"🎤 '{result.text}'")
        self._fill_prompt(result.text)
        self._append_dialog("VOICE", result.text)
        self._submit_prompt()

    def _stop_voice(self) -> None:
        self.voice.stop()
        if self.is_continuous:
            self._stop_continuous()
        elif not self.is_busy and not self.is_listening:
            self._set_mode("READY")

    def _reset_dialog(self) -> None:
        if self.is_busy:
            return

        self.assistant.reset_conversation()
        self.dialog.configure(state="normal")
        self.dialog.delete("1.0", "end")
        self.dialog.configure(state="disabled")
        self.action_log.configure(state="normal")
        self.action_log.delete("1.0", "end")
        self.action_log.configure(state="disabled")
        self._append_dialog("SYSTEM", "История диалога очищена.")
        self._set_mode("READY")

    # ─── LOG DISPLAY ─────────────────────────────────────────

    def _append_dialog(self, role: str, text: str) -> None:
        self.dialog.configure(state="normal")
        self.dialog.insert("end", f"[{role}]\n", role)
        self.dialog.insert("end", f"{text}\n\n", "body")
        self.dialog.tag_config("USER", foreground=COLORS["text_user"])
        self.dialog.tag_config("ASSISTANT", foreground=COLORS["text_assistant"])
        self.dialog.tag_config("SYSTEM", foreground=COLORS["text_system"])
        self.dialog.tag_config("VOICE", foreground=COLORS["text_voice"])
        self.dialog.tag_config("body", foreground=COLORS["text_primary"])
        self.dialog.see("end")
        self.dialog.configure(state="disabled")

    def _append_action(self, text: str) -> None:
        self.action_log.configure(state="normal")
        self.action_log.insert("end", f"{text}\n\n")
        self.action_log.see("end")
        self.action_log.configure(state="disabled")

    # ─── CONTROLS STATE ──────────────────────────────────────

    def _refresh_controls(self) -> None:
        state = "disabled" if self.is_busy else "normal"
        listen_disabled = self.is_busy or self.is_listening or self.is_continuous
        continuous_disabled = self.is_busy or self.is_listening

        self.send_button.configure(state=state)
        self.reset_button.configure(state=state)
        self.listen_button.configure(state="disabled" if listen_disabled else "normal")
        self.continuous_button.configure(state="disabled" if continuous_disabled else "normal")

        if self.is_continuous:
            self.continuous_button.configure(
                text="⏹ Стоп пост.",
                bg=COLORS["accent_blue"],
                fg=COLORS["text_primary"],
            )
            self.listen_button.configure(state="disabled")
        else:
            self.continuous_button.configure(
                text="🔄 Пост. слушание",
                bg=COLORS["bg_card"],
                fg=COLORS["text_secondary"],
            )
            self.listen_button.configure(
                text="🎤 Слушаю..." if self.is_listening else "🎤 Слушать"
            )

    def _build_status_line(self) -> str:
        license_info = ""
        if self.license_manager:
            li = self.license_manager.check_license()
            license_info = f" | Лицензия: {li.status_text}"
        return (
            f"{APP_NAME} v{APP_VERSION} | "
            f"Model: {self.settings.model} | "
            f"Vosk: {'READY' if self.listener.available else 'MISSING'}"
            f"{license_info}"
        )

    def _connection_line(self) -> str:
        api_state = "CONNECTED" if self.assistant.is_configured else "API KEY MISSING"
        license_line = ""
        if self.license_manager:
            li = self.license_manager.check_license()
            license_line = f"Лицензия: {li.status_text}\n"
        return (
            f"{license_line}"
            f"API: {api_state}\n"
            f"TTS RATE {self.settings.tts_rate}\n"
            f"OFFLINE STT {'ON' if self.listener.available else 'OFF'}"
        )

    def _set_mode(self, mode: str) -> None:
        labels = {
            "READY": "SYSTEM READY",
            "PROCESSING": "ANALYZING COMMAND",
            "LISTENING": "OFFLINE LISTENING",
            "CONTINUOUS LISTENING": "CONTINUOUS LISTENING",
            "WAKE WORD ACTIVE": "WAKE WORD ACTIVE — ГОЛОСИТЕ",
            "ERROR": "ERROR STATE",
        }

        if self.voice.is_speaking and mode == "READY":
            self.mode_var.set("VOICE RESPONSE")
            return

        self.mode_var.set(labels.get(mode, mode))

    # ─── ORB ANIMATION ──────────────────────────────────────

    def _animate_orb(self) -> None:
        self.orb_phase += 0.09
        self.orb_canvas.delete("dynamic")

        width = int(self.orb_canvas.winfo_width() or 580)
        height = int(self.orb_canvas.winfo_height() or 340)
        cx = width / 2
        cy = height / 2

        if self.mode_var.get() == "WAKE WORD ACTIVE — ГОЛОСИТЕ":
            outer = "#f59e0b"
            inner = "#fef3c7"
        elif self.is_continuous:
            outer = "#3b82f6"
            inner = "#dbeafe"
        elif self.is_listening:
            outer = "#10b981"
            inner = "#d1fae5"
        elif self.is_busy:
            outer = "#f59e0b"
            inner = "#fef3c7"
        elif self.voice.is_speaking:
            outer = "#8b5cf6"
            inner = "#ede9fe"
        else:
            outer = "#2dd4bf"
            inner = "#ccfbf1"

        display_mode = self.mode_var.get()
        if self.voice.is_speaking and not self.is_busy and not self.is_listening and not self.is_continuous and "WAKE WORD" not in display_mode:
            display_mode = "VOICE RESPONSE"

        for index, radius in enumerate((122, 96, 74)):
            pulse = math.sin(self.orb_phase * (1.2 + index * 0.25)) * 6
            box = (
                cx - radius - pulse,
                cy - radius - pulse,
                cx + radius + pulse,
                cy + radius + pulse,
            )
            self.orb_canvas.create_oval(
                *box,
                outline=outer,
                width=2 if index == 0 else 1,
                stipple="gray50",
                tags="dynamic",
            )

        self.orb_canvas.create_oval(
            cx - 48, cy - 48, cx + 48, cy + 48,
            fill="#0d2733", outline=inner, width=2,
            tags="dynamic",
        )

        sweep_angle = (self.orb_phase * 38) % 360
        self.orb_canvas.create_arc(
            cx - 140, cy - 140, cx + 140, cy + 140,
            start=sweep_angle, extent=52, style="arc",
            outline=outer, width=4, tags="dynamic",
        )

        self.orb_canvas.create_arc(
            cx - 84, cy - 84, cx + 84, cy + 84,
            start=360 - sweep_angle * 1.2, extent=96, style="arc",
            outline=inner, width=3, tags="dynamic",
        )

        for index in range(14):
            angle = self.orb_phase + index * (math.pi / 7)
            dot_x = cx + math.cos(angle) * 145
            dot_y = cy + math.sin(angle) * 145
            size = 2 + (index % 3)
            self.orb_canvas.create_oval(
                dot_x - size, dot_y - size, dot_x + size, dot_y + size,
                fill=outer, outline="", tags="dynamic",
            )

        self.orb_canvas.create_text(
            cx, cy,
            text=display_mode,
            fill=inner,
            font=("Bahnschrift SemiBold", 18, "bold"),
            tags="dynamic",
        )

        self.root.after(55, self._animate_orb)

    # ─── WAKE WORD ─────────────────────────────────────────

    def on_wake_word_detected(self) -> None:
        """Вызывается когда обнаружено слово 'Джарвис'."""
        self._append_dialog("SYSTEM", "🔔 Джарвис активирован! Говорите команду...")
        self._set_mode("WAKE WORD ACTIVE")
        if self.auto_speak.get():
            self.voice.speak("Слушаю, сэр.")

    def process_wake_word_speech(self, text: str) -> None:
        """Вызывается когда распознана речь после wake word."""
        if text and len(text.strip()) >= 2:
            self._fill_prompt(text.strip())
            self._submit_prompt()

    # ─── SETTINGS DIALOG ─────────────────────────────────────

    def _open_settings(self) -> None:
        settings_win = tk.Toplevel(self.root)
        settings_win.title(f"{APP_NAME} — Настройки")
        settings_win.geometry("750x700")
        settings_win.configure(bg=COLORS["bg_primary"])
        settings_win.transient(self.root)

        # Вкладки
        tab_frame = tk.Frame(settings_win, bg=COLORS["bg_panel"])
        tab_frame.pack(fill="x", padx=16, pady=(16, 0))

        def show_tab(tab_name):
            for frame in tab_frames.values():
                frame.pack_forget()
            tab_frames[tab_name].pack(fill="both", expand=True, padx=16, pady=12)
            for btn in tab_buttons.values():
                btn.configure(fg=COLORS["text_muted"], bg=COLORS["bg_card"])
            tab_buttons[tab_name].configure(fg=COLORS["text_primary"], bg=COLORS["accent_teal"])

        tab_frames = {}
        tab_buttons = {}

        for name, label in [("api", "🔑 API"), ("license", "📄 Лицензия"), ("aliases", "💬 Алиасы")]:
            btn = tk.Button(
                tab_frame,
                text=label,
                command=lambda n=name: show_tab(n),
                font=("Bahnschrift SemiCondensed", 11, "bold"),
                bg=COLORS["bg_card"],
                fg=COLORS["text_muted"],
                relief="flat",
                bd=0,
                padx=16,
                pady=8,
                cursor="hand2",
            )
            btn.pack(side="left", padx=4)
            tab_buttons[name] = btn

        # ─── Tab: API Key ──────────────────────
        api_frame = tk.Frame(settings_win, bg=COLORS["bg_primary"])
        tab_frames["api"] = api_frame

        tk.Label(
            api_frame,
            text="OpenRouter API Key",
            font=("Bahnschrift SemiCondensed", 14, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_primary"],
        ).pack(anchor="w")
        tk.Label(
            api_frame,
            text="Получить ключ: https://openrouter.ai/keys",
            font=("Segoe UI", 10),
            fg=COLORS["text_muted"],
            bg=COLORS["bg_primary"],
        ).pack(anchor="w", pady=(4, 12))

        api_var = tk.StringVar(value=self.settings.api_key)
        api_entry = tk.Entry(
            api_frame,
            textvariable=api_var,
            font=("Consolas", 12),
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            insertbackground=COLORS["accent_teal"],
            relief="flat",
        )
        api_entry.pack(fill="x", ipady=8)

        model_var = tk.StringVar(value=self.settings.model)
        tk.Label(
            api_frame,
            text="Модель:",
            font=("Segoe UI", 10),
            fg=COLORS["text_secondary"],
            bg=COLORS["bg_primary"],
        ).pack(anchor="w", pady=(16, 4))
        tk.Entry(
            api_frame,
            textvariable=model_var,
            font=("Consolas", 11),
            bg=COLORS["bg_input"],
            fg=COLORS["text_primary"],
            relief="flat",
        ).pack(fill="x", ipady=6)

        def save_api():
            import os
            env_path = (Path(__file__).parent.parent / ".env")
            lines = []
            if env_path.exists():
                with open(env_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()

            new_key = api_var.get().strip()
            new_model = model_var.get().strip()
            found_key = False
            found_model = False
            for i, line in enumerate(lines):
                if line.startswith("OPENROUTER_API_KEY="):
                    lines[i] = f"OPENROUTER_API_KEY={new_key}\n"
                    found_key = True
                if line.startswith("MODEL="):
                    lines[i] = f"MODEL={new_model}\n"
                    found_model = True

            if not found_key:
                lines.append(f"OPENROUTER_API_KEY={new_key}\n")
            if not found_model:
                lines.append(f"MODEL={new_model}\n")

            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(lines)

            self.settings.api_key = new_key
            self.settings.model = new_model
            messagebox.showinfo("Сохранено", "API ключ и модель сохранены в .env. Перезапустите Jarvis.")

        tk.Button(
            api_frame,
            text="Сохранить",
            command=save_api,
            font=("Bahnschrift SemiCondensed", 12, "bold"),
            bg=COLORS["accent_teal"],
            fg="#0a0e17",
            relief="flat",
            bd=0,
            padx=24,
            pady=10,
            cursor="hand2",
        ).pack(pady=20)

        # ─── Tab: License ──────────────────────
        lic_frame = tk.Frame(settings_win, bg=COLORS["bg_primary"])
        tab_frames["license"] = lic_frame

        tk.Label(
            lic_frame,
            text="Лицензия",
            font=("Bahnschrift SemiCondensed", 14, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_primary"],
        ).pack(anchor="w")

        if self.license_manager:
            li = self.license_manager.check_license()
            info_text = (
                f"HWID: {self.license_manager.hw_id}\n"
                f"Статус: {'Активна' if li.is_valid else 'Не активна'}\n"
                f"Тип: {li.subscription_type}\n"
                f"Действует до: {li.expires_at or '—'}\n"
                f"Осталось дней: {li.days_remaining}"
            )
            tk.Label(
                lic_frame,
                text=info_text,
                font=("Consolas", 10),
                fg=COLORS["text_secondary"],
                bg=COLORS["bg_panel"],
                justify="left",
            ).pack(fill="x", pady=(12, 0), ipadx=12, ipady=12)

            # Активация нового ключа
            tk.Label(
                lic_frame,
                text="Активировать новый ключ:",
                font=("Segoe UI", 10),
                fg=COLORS["text_muted"],
                bg=COLORS["bg_primary"],
            ).pack(anchor="w", pady=(16, 4))

            new_key_var = tk.StringVar()
            tk.Entry(
                lic_frame,
                textvariable=new_key_var,
                font=("Consolas", 11),
                bg=COLORS["bg_input"],
                fg=COLORS["text_primary"],
                relief="flat",
            ).pack(fill="x", ipady=6)

            def activate_new():
                key = new_key_var.get().strip()
                if not key:
                    return
                success, msg = self.license_manager.activate_license(key)
                color = "#10b981" if success else "#ef4444"
                messagebox.showinfo("Лицензия", msg)
                if success:
                    self.license_manager = None  # перезагрузим

            tk.Button(
                lic_frame,
                text="Активировать",
                command=activate_new,
                font=("Bahnschrift SemiCondensed", 11, "bold"),
                bg=COLORS["accent_green"],
                fg="#0a0e17",
                relief="flat",
                bd=0,
                padx=20,
                pady=8,
                cursor="hand2",
            ).pack(pady=12)

        # ─── Tab: Aliases ──────────────────────
        alias_frame = tk.Frame(settings_win, bg=COLORS["bg_primary"])
        tab_frames["aliases"] = alias_frame

        tk.Label(
            alias_frame,
            text="Текущие алиасы",
            font=("Bahnschrift SemiCondensed", 14, "bold"),
            fg=COLORS["accent_teal"],
            bg=COLORS["bg_primary"],
        ).pack(anchor="w")

        aliases = self.assistant.tools.available_aliases()
        for section in ["sites", "apps", "playlists", "games"]:
            frame = tk.Frame(alias_frame, bg=COLORS["bg_panel"], padx=12, pady=8)
            frame.pack(fill="x", pady=4)
            label_map = {"sites": "🌐 Сайты", "apps": "💻 Приложения", "playlists": "🎵 Плейлисты", "games": "🎮 Игры"}
            tk.Label(
                frame,
                text=label_map[section],
                font=("Bahnschrift SemiCondensed", 11, "bold"),
                fg=COLORS["accent_cyan"],
                bg=COLORS["bg_panel"],
            ).pack(anchor="w")
            items = ", ".join(aliases[section]) or "нет"
            tk.Label(
                frame,
                text=items,
                wraplength=650,
                justify="left",
                font=("Consolas", 9),
                fg=COLORS["text_secondary"],
                bg=COLORS["bg_panel"],
            ).pack(anchor="w", pady=(4, 0))

        def open_config():
            import os
            os.startfile(str(self.settings.config_path))

        tk.Button(
            alias_frame,
            text="Открыть assistant_config.json",
            command=open_config,
            font=("Bahnschrift SemiCondensed", 11, "bold"),
            bg=COLORS["accent_teal"],
            fg="#0a0e17",
            relief="flat",
            bd=0,
            padx=20,
            pady=10,
            cursor="hand2",
        ).pack(pady=16)

        # Показываем первую вкладку
        show_tab("api")

    # ─── CLEANUP ─────────────────────────────────────────────

    def _on_close(self) -> None:
        if self.is_continuous:
            self._stop_continuous()
        if self.wake_word_detector:
            self.wake_word_detector.stop()
        self.voice.shutdown()
        self.root.destroy()
