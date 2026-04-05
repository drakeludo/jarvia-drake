from __future__ import annotations

import json
from pathlib import Path
from threading import Lock

from openai import OpenAI

from jarvis.config import Settings
from jarvis.tools import JarvisTools

HISTORY_FILE = Path(__file__).parent.parent / "conversation_history.json"

# Быстрые команды — обрабатываются без LLM
QUICK_COMMANDS = {
    "громче": {"action": "control_media", "args": {"action": "volume up"}, "reply": "Громкость увеличена."},
    "тише": {"action": "control_media", "args": {"action": "volume down"}, "reply": "Громкость уменьшена."},
    "стоп музыка": {"action": "control_media", "args": {"action": "stop"}, "reply": "Музыка остановлена."},
    "пауза": {"action": "control_media", "args": {"action": "pause"}, "reply": "Музыка на паузе."},
    "включи музыку": {"action": "control_media", "args": {"action": "play"}, "reply": "Музыка включена."},
    "следующий трек": {"action": "control_media", "args": {"action": "next"}, "reply": "Следующий трек."},
    "предыдущий трек": {"action": "control_media", "args": {"action": "previous"}, "reply": "Предыдущий трек."},
    "без звука": {"action": "control_media", "args": {"action": "mute"}, "reply": "Звук выключен."},
    "включи звук": {"action": "control_media", "args": {"action": "mute"}, "reply": "Звук включен."},
}


class JarvisAssistant:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.tools = JarvisTools(settings.raw_config)
        self._lock = Lock()

        self._client = None
        if settings.api_key:
            self._client = OpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=settings.api_key,
            )

        self._history = []
        self._system_msg = {"role": "system", "content": self._system_prompt()}

        # Загрузка истории из файла
        self._load_history()

    @property
    def is_configured(self) -> bool:
        return bool(self._client)

    def handle_user_message(self, message: str) -> dict:
        # Проверка быстрых команд
        normalized = message.lower().strip().rstrip("!?.")
        if normalized in QUICK_COMMANDS:
            quick = QUICK_COMMANDS[normalized]
            try:
                func = getattr(self.tools, quick["action"])
                func(**quick["args"])
                actions = self.tools.drain_action_log()
                return {"reply": quick["reply"], "actions": actions, "ok": True}
            except Exception as e:
                return {"reply": f"Ошибка выполнения команды: {e}", "actions": [], "ok": False}

        if not self._client:
            return {
                "reply": (
                    "API ключ OpenRouter не настроен. Проверь файл .env и перезапусти программу."
                ),
                "actions": [],
                "ok": False,
            }

        with self._lock:
            self.tools.drain_action_log()
            try:
                self._history.append({"role": "user", "content": message})

                # Формируем запрос к OpenRouter
                response = self._client.chat.completions.create(
                    model=self.settings.model,
                    messages=[self._system_msg] + self._history,
                    tools=self._get_tools_schema(),
                    tool_choice="auto",
                    temperature=0.1,
                )

                response_message = response.choices[0].message

                # Обработка вызова инструментов (Function Calling)
                if response_message.tool_calls:
                    self._history.append(response_message)

                    for tool_call in response_message.tool_calls:
                        function_name = tool_call.function.name
                        function_args = json.loads(tool_call.function.arguments)

                        # Динамический вызов метода из JarvisTools
                        function_to_call = getattr(self.tools, function_name)
                        function_response = function_to_call(**function_args)

                        self._history.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": function_name,
                            "content": function_response,
                        })

                    # Получаем финальный ответ после выполнения всех функций
                    second_response = self._client.chat.completions.create(
                        model=self.settings.model,
                        messages=[self._system_msg] + self._history,
                    )
                    reply = second_response.choices[0].message.content
                else:
                    reply = response_message.content

                self._history.append({"role": "assistant", "content": reply})

                # Ограничиваем историю, чтобы не переполнять контекст
                if len(self._history) > 20:
                    self._history = self._history[-20:]

                actions = self.tools.drain_action_log()

                # Сохраняем историю
                self._save_history()

                return {"reply": reply, "actions": actions, "ok": True}

            except Exception as error:
                actions = self.tools.drain_action_log()
                return {
                    "reply": f"Ошибка при обращении к OpenRouter: {error}",
                    "actions": actions,
                    "ok": False,
                }

    def reset_conversation(self) -> None:
        with self._lock:
            self._history = []
            self.tools.drain_action_log()
            # Удаляем файл истории
            if HISTORY_FILE.exists():
                HISTORY_FILE.unlink()

    def _load_history(self) -> None:
        """Загружает историю разговора из файла."""
        if not HISTORY_FILE.exists():
            return
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, list):
                self._history = saved
        except Exception:
            pass  # Если файл повреждён, начинаем с чистой истории

    def _save_history(self) -> None:
        """Сохраняет историю разговора в файл."""
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self._history, f, ensure_ascii=False, indent=2)
        except Exception:
            pass  # Не критично — при ошибке просто не сохраняем

    def _get_tools_schema(self) -> list:
        """Возвращает список инструментов в формате OpenAI/OpenRouter."""
        return [
            {
                "type": "function",
                "function": {
                    "name": "open_website",
                    "description": "Открыть сайт по алиасу (youtube, google) или по прямой ссылке.",
                    "parameters": {
                        "type": "object",
                        "properties": {"target": {"type": "string"}},
                        "required": ["target"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "search_web",
                    "description": "Поиск в интернете через google, yandex или youtube.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string"},
                            "service": {"type": "string", "enum": ["google", "yandex", "youtube"]}
                        },
                        "required": ["query"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "open_desktop_app",
                    "description": "Запустить приложение (discord, steam, calc, notepad).",
                    "parameters": {
                        "type": "object",
                        "properties": {"app_name": {"type": "string"}},
                        "required": ["app_name"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "open_folder",
                    "description": "Открыть папку (downloads, desktop, documents).",
                    "parameters": {
                        "type": "object",
                        "properties": {"folder_name": {"type": "string"}},
                        "required": ["folder_name"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "manage_window",
                    "description": "Управление активным окном (close, minimize, maximize, fullscreen).",
                    "parameters": {
                        "type": "object",
                        "properties": {"action": {"type": "string", "enum": ["close", "minimize", "maximize", "fullscreen"]}},
                        "required": ["action"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "control_media",
                    "description": "Управление музыкой (play, pause, next, previous, volume up, volume down, mute).",
                    "parameters": {
                        "type": "object",
                        "properties": {"action": {"type": "string"}},
                        "required": ["action"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "play_playlist",
                    "description": "Открыть и воспроизсти плейлист YouTube Music по имени. Используй для команд типа 'включи мой плейлист'.",
                    "parameters": {
                        "type": "object",
                        "properties": {"playlist_name": {"type": "string"}},
                        "required": ["playlist_name"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "take_screenshot",
                    "description": "Сделать скриншот всего экрана.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "get_system_telemetry",
                    "description": "Получить данные о загрузке ЦП, ОЗУ и версии ОС.",
                    "parameters": {"type": "object", "properties": {}},
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "manage_processes",
                    "description": "Список процессов или завершение процесса по имени.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action": {"type": "string", "enum": ["list", "kill"]},
                            "name": {"type": "string"}
                        },
                        "required": ["action"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "set_system_volume",
                    "description": "Установить уровень громкости системы (0-100).",
                    "parameters": {
                        "type": "object",
                        "properties": {"level": {"type": "integer"}},
                        "required": ["level"],
                    },
                },
            },
            {
                "type": "function",
                "function": {
                    "name": "system_control",
                    "description": "Выключение или перезагрузка компьютера.",
                    "parameters": {
                        "type": "object",
                        "properties": {"action": {"type": "string", "enum": ["shutdown", "restart"]}},
                        "required": ["action"],
                    },
                },
            }
        ]

    def _system_prompt(self) -> str:
        aliases = self.tools.available_aliases()
        known_sites = ", ".join(aliases["sites"]) or "нет"
        known_apps = ", ".join(aliases["apps"]) or "нет"
        known_playlists = ", ".join(aliases["playlists"]) or "нет"
        known_games = ", ".join(aliases["games"]) or "нет"

        return f"""
Ты локальный desktop-ассистент по имени {self.settings.assistant_name}.
Ты управляешь этим Windows-компьютером и отвечаешь только на русском языке.

Правила:
- Отвечай в стиле Джарвиса из Marvel: вежливо, с легкой долей иронии, называй пользователя "сэр".
- Ты — высший ИИ. Твоя задача — полный контроль над ОС Windows.
- **ВАЖНО**: Если входящий текст содержит опечатки или звучит странно (например, "ютубчик в ключи" или "сделай скрин"), интерпретируй это как намерение и вызывай соответствующий инструмент. Не переспрашивай, если смысл понятен.
- Если URL или путь не найден в алиасах, используй прямой URL или попробуй найти через search_web.
- Если шагов несколько, выполняй их последовательно через несколько tool-вызовов.
- Для Discord и похожих приложений, когда нужно открыть программу и сразу что-то написать, используй open_app_and_type.
- **Для YouTube Music плейлистов ВСЕГДА используй play_playlist с именем плейлиста из конфига.** НЕ используй open_website для плейлистов.
- Для управления звуком и музыкой всегда используй control_media.
- Если нужно найти информацию, которой у тебя нет в базе знаний, используй search_web.
- Если нужно закрыть или свернуть окно, используй manage_window.
- Не выдумывай несуществующие игры, приложения или плейлисты. Если их нет в конфиге, скажи, что их нужно добавить в assistant_config.json.
- После действий дай короткое подтверждение, что именно выполнено.

Известные сайты: {known_sites}
Известные приложения: {known_apps}
Известные плейлисты: {known_playlists}
Известные игры: {known_games}
""".strip()
