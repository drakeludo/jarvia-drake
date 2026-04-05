from __future__ import annotations

from difflib import get_close_matches
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus
import os
import subprocess
import time
import datetime
import logging
import platform
import psutil
import webbrowser

import pyautogui
import pygetwindow as gw

# Логирование в файл
logger = logging.getLogger("jarvis")
logger.setLevel(logging.DEBUG)
if not logger.handlers:
    _fh = logging.FileHandler(Path(__file__).parent.parent / "jarvis.log", encoding="utf-8")
    _fh.setLevel(logging.DEBUG)
    _fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(_fh)

pyautogui.FAILSAFE = True  # Перемещение мыши в угол экрана остановит автоматизацию
pyautogui.PAUSE = 0.08


HOME_DIR = Path.home()

DEFAULT_SITES = {
    "browser": "https://www.google.com",
    "google": "https://www.google.com",
    "гугл": "https://www.google.com",
    "браузер": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "ютуб": "https://www.youtube.com",
    "youtube music": "https://music.youtube.com",
    "ютуб музыка": "https://music.youtube.com",
    "google docs": "https://docs.google.com",
    "гугл доки": "https://docs.google.com",
    "google drive": "https://drive.google.com",
    "гугл диск": "https://drive.google.com",
    "gmail": "https://mail.google.com",
    "почта": "https://mail.google.com",
    "mail": "https://mail.google.com",
    "google maps": "https://maps.google.com",
    "карты": "https://maps.google.com",
    "yandex": "https://ya.ru",
    "яндекс": "https://ya.ru",
    "yandex music": "https://music.yandex.ru",
    "яндекс музыка": "https://music.yandex.ru",
    "discord web": "https://discord.com/app",
    "дискорд веб": "https://discord.com/app",
    "github": "https://github.com",
    "гитхаб": "https://github.com",
    "chatgpt": "https://chatgpt.com",
    "чат жпт": "https://chatgpt.com",
    "telegram web": "https://web.telegram.org",
    "телеграм веб": "https://web.telegram.org",
    "whatsapp web": "https://web.whatsapp.com",
    "ватсап веб": "https://web.whatsapp.com",
    "vk": "https://vk.com",
    "вк": "https://vk.com",
    "reddit": "https://www.reddit.com",
    "реддит": "https://www.reddit.com",
    "twitch": "https://www.twitch.tv",
    "твич": "https://www.twitch.tv",
    "spotify": "https://open.spotify.com",
    "спотифай": "https://open.spotify.com",
    "netflix": "https://www.netflix.com",
    "нетфликс": "https://www.netflix.com",
    "habr": "https://habr.com",
    "хабр": "https://habr.com",
    "hh": "https://hh.ru",
    "headhunter": "https://hh.ru",
    "хх": "https://hh.ru",
    "ozon": "https://www.ozon.ru",
    "озон": "https://www.ozon.ru",
    "wildberries": "https://www.wildberries.ru",
    "вайлдберриз": "https://www.wildberries.ru",
    "avito": "https://www.avito.ru",
    "авито": "https://www.avito.ru",
}

DEFAULT_APPS = {
    "browser": {"target": "https://www.google.com", "focus_title": ""},
    "браузер": {"target": "https://www.google.com", "focus_title": ""},
    "youtube": {"target": "https://www.youtube.com", "focus_title": "YouTube"},
    "ютуб": {"target": "https://www.youtube.com", "focus_title": "YouTube"},
    "youtube music": {
        "target": "https://music.youtube.com",
        "focus_title": "YouTube Music",
    },
    "ютуб музыка": {
        "target": "https://music.youtube.com",
        "focus_title": "YouTube Music",
    },
    "discord": {"target": "discord:", "focus_title": "Discord", "launch_delay": 3.0},
    "дискорд": {"target": "discord:", "focus_title": "Discord", "launch_delay": 3.0},
    "chrome": {
        "target": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "focus_title": "Chrome",
    },
    "гугл хром": {
        "target": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "focus_title": "Chrome",
    },
    "edge": {
        "target": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "focus_title": "Edge",
    },
    "steam": {"target": "steam://open/main", "focus_title": "Steam", "launch_delay": 3.0},
    "стим": {"target": "steam://open/main", "focus_title": "Steam", "launch_delay": 3.0},
    "explorer": {"target": "explorer.exe", "focus_title": ""},
    "проводник": {"target": "explorer.exe", "focus_title": ""},
    "calculator": {"target": "calc.exe", "focus_title": ""},
    "калькулятор": {"target": "calc.exe", "focus_title": ""},
    "notepad": {"target": "notepad.exe", "focus_title": ""},
    "блокнот": {"target": "notepad.exe", "focus_title": ""},
    "paint": {"target": "mspaint.exe", "focus_title": ""},
    "паинт": {"target": "mspaint.exe", "focus_title": ""},
    "settings": {"target": "ms-settings:", "focus_title": "", "launch_delay": 1.0},
    "настройки": {"target": "ms-settings:", "focus_title": "", "launch_delay": 1.0},
    "task manager": {"target": "taskmgr.exe", "focus_title": ""},
    "диспетчер задач": {"target": "taskmgr.exe", "focus_title": ""},
    "cmd": {"target": "cmd.exe", "focus_title": "cmd"},
    "командная строка": {"target": "cmd.exe", "focus_title": "cmd"},
    "powershell": {"target": "powershell.exe", "focus_title": "PowerShell"},
    "терминал": {"target": "wt.exe", "focus_title": "Terminal"},
}

DEFAULT_FOLDERS = {
    "desktop": str(HOME_DIR / "Desktop"),
    "рабочий стол": str(HOME_DIR / "Desktop"),
    "downloads": str(HOME_DIR / "Downloads"),
    "загрузки": str(HOME_DIR / "Downloads"),
    "documents": str(HOME_DIR / "Documents"),
    "документы": str(HOME_DIR / "Documents"),
    "pictures": str(HOME_DIR / "Pictures"),
    "картинки": str(HOME_DIR / "Pictures"),
    "photos": str(HOME_DIR / "Pictures"),
    "фото": str(HOME_DIR / "Pictures"),
    "videos": str(HOME_DIR / "Videos"),
    "видео": str(HOME_DIR / "Videos"),
    "music": str(HOME_DIR / "Music"),
    "музыка": str(HOME_DIR / "Music"),
    "home": str(HOME_DIR),
    "домашняя папка": str(HOME_DIR),
}

MEDIA_ACTIONS = {
    "play": "playpause",
    "включи музыку": "playpause",
    "pause": "playpause",
    "пауза": "playpause",
    "resume": "playpause",
    "продолжи": "playpause",
    "play pause": "playpause",
    "play_pause": "playpause",
    "stop": "stop",
    "стоп": "stop",
    "next": "nexttrack",
    "следующий": "nexttrack",
    "next track": "nexttrack",
    "previous": "prevtrack",
    "предыдущий": "prevtrack",
    "previous track": "prevtrack",
    "volume up": "volumeup",
    "громче": "volumeup",
    "volume down": "volumedown",
    "тише": "volumedown",
    "mute": "volumemute",
    "без звука": "volumemute",
}

SEARCH_ENGINES = {
    "google": "https://www.google.com/search?q={query}",
    "гугл": "https://www.google.com/search?q={query}",
    "yandex": "https://ya.ru/search/?text={query}",
    "яндекс": "https://ya.ru/search/?text={query}",
    "youtube": "https://www.youtube.com/results?search_query={query}",
    "ютуб": "https://www.youtube.com/results?search_query={query}",
    "youtube music": "https://music.youtube.com/search?q={query}",
    "ютуб музыка": "https://music.youtube.com/search?q={query}",
    "maps": "https://www.google.com/maps/search/{query}",
    "карты": "https://www.google.com/maps/search/{query}",
    "github": "https://github.com/search?q={query}",
    "гитхаб": "https://github.com/search?q={query}",
}

SHORTCUT_ACTIONS = {
    "copy": ("ctrl", "c"),
    "копировать": ("ctrl", "c"),
    "paste": ("ctrl", "v"),
    "вставить": ("ctrl", "v"),
    "cut": ("ctrl", "x"),
    "вырезать": ("ctrl", "x"),
    "undo": ("ctrl", "z"),
    "отменить": ("ctrl", "z"),
    "redo": ("ctrl", "y"),
    "повторить": ("ctrl", "y"),
    "select all": ("ctrl", "a"),
    "выделить все": ("ctrl", "a"),
    "save": ("ctrl", "s"),
    "сохранить": ("ctrl", "s"),
    "find": ("ctrl", "f"),
    "найти на странице": ("ctrl", "f"),
    "refresh": ("ctrl", "r"),
    "обновить": ("ctrl", "r"),
    "new tab": ("ctrl", "t"),
    "новая вкладка": ("ctrl", "t"),
    "close tab": ("ctrl", "w"),
    "закрыть вкладку": ("ctrl", "w"),
    "reopen tab": ("ctrl", "shift", "t"),
    "вернуть вкладку": ("ctrl", "shift", "t"),
    "next tab": ("ctrl", "tab"),
    "следующая вкладка": ("ctrl", "tab"),
    "previous tab": ("ctrl", "shift", "tab"),
    "предыдущая вкладка": ("ctrl", "shift", "tab"),
    "address bar": ("ctrl", "l"),
    "адресная строка": ("ctrl", "l"),
    "switch app": ("alt", "tab"),
    "переключи окно": ("alt", "tab"),
    "new window": ("ctrl", "n"),
    "новое окно": ("ctrl", "n"),
    "zoom in": ("ctrl", "+"),
    "увеличить масштаб": ("ctrl", "+"),
    "zoom out": ("ctrl", "-"),
    "уменьшить масштаб": ("ctrl", "-"),
    "reset zoom": ("ctrl", "0"),
    "сбросить масштаб": ("ctrl", "0"),
}

PRESSABLE_KEYS = {
    "enter": "enter",
    "энтер": "enter",
    "tab": "tab",
    "таб": "tab",
    "space": "space",
    "пробел": "space",
    "escape": "esc",
    "esc": "esc",
    "backspace": "backspace",
    "delete": "delete",
    "up": "up",
    "вверх": "up",
    "down": "down",
    "вниз": "down",
    "left": "left",
    "влево": "left",
    "right": "right",
    "вправо": "right",
    "page up": "pgup",
    "страница вверх": "pgup",
    "page down": "pgdn",
    "страница вниз": "pgdn",
    "home": "home",
    "end": "end",
    "f5": "f5",
    "f11": "f11",
}

WINDOW_ACTIONS = {
    "close": "close",
    "закрыть окно": "close",
    "minimize": "minimize",
    "сверни окно": "minimize",
    "maximize": "maximize",
    "разверни окно": "maximize",
    "restore": "restore",
    "восстанови окно": "restore",
    "fullscreen": "fullscreen",
    "полный экран": "fullscreen",
}


class JarvisTools:
    def __init__(self, raw_config: dict):
        self.raw_config = raw_config
        defaults = raw_config.get("defaults", {})
        self.default_launch_delay = float(defaults.get("app_launch_delay", 2.5))
        self.typing_interval = float(defaults.get("typing_interval", 0.02))
        self._action_log: list[dict[str, str]] = []

    def drain_action_log(self) -> list[dict[str, str]]:
        actions = list(self._action_log)
        self._action_log.clear()
        return actions

    def available_aliases(self) -> dict[str, list[str]]:
        return {
            "sites": sorted(self._merged_section("sites", DEFAULT_SITES).keys()),
            "apps": sorted(self._merged_section("apps", DEFAULT_APPS).keys()),
            "folders": sorted(self._merged_section("folders", DEFAULT_FOLDERS).keys()),
            "playlists": sorted(self.raw_config.get("playlists", {}).keys()),
            "games": sorted(self.raw_config.get("games", {}).keys()),
        }

    def open_website(self, target: str) -> str:
        """
        Opens a website alias or direct URL in the default browser.
        Use for requests like open browser, open YouTube, or open Google Docs.
        """

        url = self._resolve_url(target)
        if not url:
            return self._log(
                "open_website",
                target,
                "Не нашёл сайт. Добавь алиас в assistant_config.json или передай прямой URL.",
            )

        return self._log("open_website", target, self._open_url(url))

    def search_web(self, query: str, service: str = "google") -> str:
        """
        Opens a search page for a query. Supports Google, Yandex, YouTube,
        YouTube Music, Maps, and GitHub.
        """

        alias, template = self._closest_mapping(SEARCH_ENGINES, service)
        if template is None:
            alias, template = "google", SEARCH_ENGINES["google"]

        url = str(template).format(query=quote_plus(query))
        details = self._open_url(url)
        return self._log("search_web", f"{alias}: {query}", f"{details}. Запрос: {query}")

    def open_desktop_app(self, app_name: str) -> str:
        """
        Opens a configured desktop app, URI, website shortcut, or executable path.
        Use for Discord, browser, Steam, calculator, settings, or explorer.
        """

        alias, entry = self._resolve_mapping("apps", app_name, DEFAULT_APPS)
        if entry is None:
            return self._log(
                "open_desktop_app",
                app_name,
                "Приложение не найдено в assistant_config.json.",
            )

        launch_info = self._launch_entry(alias, entry)
        return self._log("open_desktop_app", alias, launch_info)

    def open_folder(self, folder_name: str) -> str:
        """
        Opens a known folder alias or an existing folder path in Explorer.
        Useful for desktop, downloads, documents, music, pictures, or videos.
        """

        folder_path = self._resolve_folder(folder_name)
        if folder_path is None:
            return self._log(
                "open_folder",
                folder_name,
                "Папка не найдена. Укажи существующий путь или добавь алиас в assistant_config.json.",
            )

        try:
            os.startfile(str(folder_path))
        except Exception as error:
            return self._log(
                "open_folder",
                folder_name,
                f"Не удалось открыть папку {folder_path}: {error}",
            )

        return self._log("open_folder", folder_name, f"Открыл папку {folder_path}")

    def open_app_and_type(
        self,
        app_name: str,
        text: str,
        submit: bool = True,
        wait_seconds: float = 0,
    ) -> str:
        """
        Opens an app, focuses its window when possible, types text into the active field,
        and optionally presses Enter. Prefer this for Discord-like requests.
        """

        alias, entry = self._resolve_mapping("apps", app_name, DEFAULT_APPS)
        if entry is None:
            return self._log(
                "open_app_and_type",
                app_name,
                "Приложение не найдено. Добавь его в assistant_config.json.",
            )

        launch_info = self._launch_entry(alias, entry)
        extra_wait = max(0.0, float(wait_seconds or 0))
        if extra_wait:
            time.sleep(min(extra_wait, 10.0))

        focus_title = self._entry_focus_title(alias, entry)
        if focus_title:
            self._focus_window_internal(focus_title, silent=True)

        type_info = self._type_text_internal(text=text, submit=submit)
        return self._log("open_app_and_type", alias, f"{launch_info}. {type_info}")

    def focus_window(self, title_contains: str) -> str:
        """
        Brings the first window containing the given title fragment to the foreground.
        """

        return self._focus_window_internal(title_contains, silent=False)

    def manage_window(self, action: str) -> str:
        """
        Controls the active window. Supported actions:
        close, minimize, maximize, restore, fullscreen.
        """

        normalized = self._normalize(action)
        mapped_action = WINDOW_ACTIONS.get(normalized)
        if not mapped_action:
            supported = ", ".join(sorted(set(WINDOW_ACTIONS)))
            return self._log(
                "manage_window",
                action,
                f"Неизвестное действие окна. Поддерживается: {supported}.",
            )

        try:
            window = gw.getActiveWindow()
        except Exception:
            window = None

        try:
            if mapped_action == "close":
                pyautogui.hotkey("alt", "f4")
            elif mapped_action == "minimize":
                if window is None:
                    pyautogui.hotkey("win", "down")
                else:
                    window.minimize()
            elif mapped_action == "maximize":
                if window is None:
                    pyautogui.hotkey("win", "up")
                else:
                    window.maximize()
            elif mapped_action == "restore":
                if window is not None:
                    window.restore()
            elif mapped_action == "fullscreen":
                pyautogui.press("f11")
        except Exception as error:
            return self._log("manage_window", action, f"Не удалось выполнить действие окна: {error}")

        return self._log("manage_window", action, f"Выполнил действие окна: {mapped_action}")

    def keyboard_shortcut(self, action: str, repeats: int = 1) -> str:
        """
        Sends a common keyboard shortcut. Supported actions include copy, paste,
        undo, redo, save, find, refresh, tab switching, and app switching.
        """

        normalized = self._normalize(action)
        combo = SHORTCUT_ACTIONS.get(normalized)
        if not combo:
            supported = ", ".join(sorted(set(SHORTCUT_ACTIONS)))
            return self._log(
                "keyboard_shortcut",
                action,
                f"Неизвестное сочетание. Поддерживается: {supported}.",
            )

        safe_repeats = max(1, min(int(repeats), 10))
        for _ in range(safe_repeats):
            pyautogui.hotkey(*combo)

        combo_text = "+".join(combo)
        repeat_text = f" x{safe_repeats}" if safe_repeats > 1 else ""
        return self._log(
            "keyboard_shortcut",
            action,
            f"Отправил сочетание {combo_text}{repeat_text}",
        )

    def press_key(self, key: str, repeats: int = 1) -> str:
        """
        Presses a single key one or more times. Useful for Enter, Escape, Tab,
        Space, arrows, Home, End, Page Up, and Page Down.
        """

        normalized = self._normalize(key)
        resolved_key = PRESSABLE_KEYS.get(normalized)
        if not resolved_key:
            supported = ", ".join(sorted(set(PRESSABLE_KEYS)))
            return self._log(
                "press_key",
                key,
                f"Неизвестная клавиша. Поддерживается: {supported}.",
            )

        safe_repeats = max(1, min(int(repeats), 20))
        pyautogui.press(resolved_key, presses=safe_repeats)
        repeat_text = f" x{safe_repeats}" if safe_repeats > 1 else ""
        return self._log("press_key", key, f"Нажал клавишу {resolved_key}{repeat_text}")

    def scroll_page(self, direction: str = "down", amount: int = 700) -> str:
        """
        Scrolls the active window up or down.
        """

        normalized = self._normalize(direction)
        safe_amount = max(100, min(int(amount), 3000))
        multiplier = -1 if normalized in {"down", "вниз", "низ"} else 1
        pyautogui.scroll(multiplier * safe_amount)
        return self._log(
            "scroll_page",
            direction,
            f"Прокрутил {'вниз' if multiplier < 0 else 'вверх'} на {safe_amount}",
        )

    def type_text(self, text: str, submit: bool = False) -> str:
        """
        Types text into the currently focused field and optionally presses Enter.
        """

        return self._type_text_internal(text=text, submit=submit)

    def control_media(self, action: str) -> str:
        """
        Sends a global Windows media key. Supported actions:
        play, pause, resume, stop, next, previous, volume up, volume down, mute.
        """

        normalized = self._normalize(action)
        key = MEDIA_ACTIONS.get(normalized)
        if not key:
            supported = ", ".join(sorted(set(MEDIA_ACTIONS)))
            return self._log(
                "control_media",
                action,
                f"Неизвестное действие. Поддерживается: {supported}.",
            )

        pyautogui.press(key)
        return self._log("control_media", action, f"Отправил медиа-команду {normalized}")

    def play_playlist(self, playlist_name: str) -> str:
        """
        Opens a configured YouTube Music playlist or a direct playlist URL.
        Best for commands like 'включи мой плейлист'.
        """

        alias, entry = self._resolve_mapping("playlists", playlist_name, {})
        if entry is None and self._looks_like_web_url(playlist_name):
            alias = playlist_name
            entry = playlist_name

        if entry is None:
            return self._log(
                "play_playlist",
                playlist_name,
                "Плейлист не найден. Добавь его в assistant_config.json.",
            )

        url = entry.get("url") if isinstance(entry, dict) else str(entry)
        if not url:
            return self._log(
                "play_playlist",
                playlist_name,
                "У плейлиста нет URL в assistant_config.json.",
            )

        open_info = self._open_url(url)
        auto_play = bool(entry.get("auto_play", False)) if isinstance(entry, dict) else False
        launch_delay = (
            float(entry.get("launch_delay", self.default_launch_delay))
            if isinstance(entry, dict)
            else self.default_launch_delay
        )
        time.sleep(min(max(launch_delay, 0.0), 8.0))

        if auto_play:
            pyautogui.press("playpause")
            return self._log(
                "play_playlist",
                alias,
                f"{open_info}. Отправил play/pause.",
            )

        return self._log("play_playlist", alias, open_info)

    def launch_game(self, game_name: str) -> str:
        """
        Launches a configured game by executable path, URI, or Steam target.
        """

        alias, entry = self._resolve_mapping("games", game_name, {})
        if entry is None:
            return self._log(
                "launch_game",
                game_name,
                "Игра не найдена. Добавь её в assistant_config.json.",
            )

        launch_info = self._launch_entry(alias, entry)
        return self._log("launch_game", alias, launch_info)

    def wait_seconds(self, seconds: int) -> str:
        """
        Waits for a short amount of time so the next action can target the correct window.
        """

        safe_seconds = max(0, min(int(seconds), 10))
        time.sleep(safe_seconds)
        return self._log("wait_seconds", str(seconds), f"Подождал {safe_seconds} сек.")

    def system_control(self, action: str) -> str:
        """
        Управление питанием ПК. Поддерживаемые действия: shutdown, restart, logout.
        Используй только по прямому запросу пользователя.
        Внимание: действие выполняется с таймером 60 секунд. Отменить можно через: shutdown /a
        """
        normalized = self._normalize(action)
        if "shutdown" in normalized or "выключ" in normalized:
            logger.info("SHUTDOWN запрошен пользователем")
            os.system("shutdown /s /t 60")
            return self._log(
                "system_control", "shutdown",
                "⚠️ СИСТЕМА БУДЕТ ВЫКЛЮЧЕНА через 60 секунд. Для отмены откройте командную строку и выполните: shutdown /a"
            )
        if "restart" in normalized or "перезагруз" in normalized:
            logger.info("RESTART запрошен пользователем")
            os.system("shutdown /r /t 60")
            return self._log(
                "system_control", "restart",
                "⚠️ СИСТЕМА БУДЕТ ПЕРЕЗАГРУЖЕНА через 60 секунд. Для отмены откройте командную строку и выполните: shutdown /a"
            )

        return self._log("system_control", action, "Действие не распознано.")

    def get_system_telemetry(self) -> str:
        """
        Получает текущие характеристики системы (ЦП, ОЗУ, ОС).
        """
        try:
            cpu_usage = psutil.cpu_percent(interval=0.1)
            ram = psutil.virtual_memory()
            ram_used = round(ram.used / (1024**3), 1)
            ram_total = round(ram.total / (1024**3), 1)
            
            info = (
                f"ОС: {platform.system()} {platform.release()}. "
                f"Загрузка процессора: {cpu_usage}%. "
                f"Оперативная память: {ram_used} ГБ из {ram_total} ГБ занято."
            )
            return self._log("get_system_telemetry", "all", info)
        except Exception as e:
            return self._log("get_system_telemetry", "error", f"Ошибка получения данных: {e}")

    def take_screenshot(self) -> str:
        """Делает скриншот экрана и сохраняет его в папку Pictures."""
        try:
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            path = HOME_DIR / "Pictures" / f"Screenshot_{timestamp}.png"
            pyautogui.screenshot(str(path))
            return self._log("take_screenshot", "save", f"Скриншот сохранен: {path}")
        except Exception as e:
            return self._log("take_screenshot", "error", str(e))

    def manage_processes(self, action: str, name: str = "") -> str:
        """Управление процессами. action: 'list' (список) или 'kill' (завершить)."""
        if action == "list":
            procs = [p.info['name'] for p in psutil.process_iter(['name'])][:15]
            return self._log("manage_processes", "list", f"Топ процессов: {', '.join(procs)}")
        
        if action == "kill" and name:
            count = 0
            for proc in psutil.process_iter(['name']):
                if name.lower() in proc.info['name'].lower():
                    proc.kill()
                    count += 1
            return self._log("manage_processes", "kill", f"Завершено процессов {name}: {count}")
        return "Укажите имя процесса."

    def set_system_volume(self, level: int) -> str:
        """Устанавливает громкость системы от 0 до 100 через Windows Core Audio API."""
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

            safe_level = max(0, min(int(level), 100))
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            # Convert 0-100 to dB: min_dB to max_dB range
            min_db = volume.GetVolumeRange()[0]
            max_db = volume.GetVolumeRange()[1]
            db_level = min_db + (max_db - min_db) * (safe_level / 100.0)
            volume.SetMasterVolumeLevel(db_level, None)
            return self._log("set_system_volume", str(level), f"Громкость установлена на {safe_level}%")
        except ImportError:
            return self._log("set_system_volume", str(level), "Библиотека pycaw не установлена. Выполните: pip install pycaw")
        except Exception as e:
            return self._log("set_system_volume", str(level), f"Ошибка управления громкостью: {e}")

    def _focus_window_internal(self, title_contains: str, silent: bool) -> str:
        windows = [
            window
            for window in gw.getAllWindows()
            if window.title and self._normalize(title_contains) in self._normalize(window.title)
        ]

        if not windows:
            message = f"Не нашёл окно с заголовком '{title_contains}'."
            return message if silent else self._log("focus_window", title_contains, message)

        window = windows[0]
        try:
            if window.isMinimized:
                window.restore()
            window.activate()
            message = f"Сфокусировал окно '{window.title}'."
        except Exception as error:
            message = f"Не удалось сфокусировать окно: {error}"

        return message if silent else self._log("focus_window", title_contains, message)

    def _type_text_internal(self, text: str, submit: bool) -> str:
        pyautogui.write(text, interval=self.typing_interval)
        if submit:
            pyautogui.press("enter")

        submit_info = " и нажал Enter" if submit else ""
        return self._log("type_text", text, f"Напечатал текст{submit_info}")

    def _launch_entry(self, alias: str, entry: Any) -> str:
        target = entry
        arguments: list[str] = []
        focus_title = alias
        launch_delay = self.default_launch_delay

        if isinstance(entry, dict):
            target = str(entry.get("target", "")).strip()
            arguments = [str(arg) for arg in entry.get("arguments", [])]
            focus_title = self._entry_focus_title(alias, entry)
            launch_delay = float(entry.get("launch_delay", self.default_launch_delay))

        if not target:
            return "Нет target в assistant_config.json."

        try:
            start_details = self._start_target(target, arguments)
        except Exception as error:
            return f"Не удалось запустить {alias}: {error}"

        time.sleep(min(max(launch_delay, 0.0), 8.0))
        if focus_title:
            self._focus_window_internal(focus_title, silent=True)

        return f"{start_details} ({alias})"

    def _start_target(self, target: str, arguments: list[str]) -> str:
        if self._looks_like_web_url(target):
            return self._open_url(target)

        if self._looks_like_uri(target):
            os.startfile(target)
            return f"Открыл URI {target}"

        candidate = Path(target)
        if candidate.exists():
            resolved = str(candidate)
            if candidate.is_dir():
                os.startfile(resolved)
                return f"Открыл папку {resolved}"

            if arguments:
                subprocess.Popen([resolved, *arguments], shell=False)
                return f"Запустил {resolved} {' '.join(arguments)}".strip()

            if candidate.suffix.lower() in {".exe", ".com"}:
                subprocess.Popen([resolved], shell=False)
                return f"Запустил {resolved}"

            os.startfile(resolved)
            return f"Открыл {resolved}"

        if arguments:
            subprocess.Popen([target, *arguments], shell=False)
            return f"Запустил {target} {' '.join(arguments)}".strip()
        
        try:
            # Для системных команд (cmd, calc, notepad) используем startfile,
            # это гарантирует открытие нового окна в Windows.
            os.startfile(target)
            return f"Запустил {target}"
        except Exception:
            subprocess.Popen([target], shell=False)
            return f"Запустил {target}"

    def _open_url(self, url: str) -> str:
        try:
            # Пробуем стандартный метод
            webbrowser.open(url, new=2)
        except Exception:
            pass

        # Принудительный запуск через shell (надежнее для Windows)
        try:
            os.system(f'start "" "{url}"')
            return f"Открыл {url}"
        except Exception as error:
            return f"Не удалось открыть {url}: {error}"

    def _resolve_folder(self, folder_name: str) -> Path | None:
        alias, value = self._resolve_mapping("folders", folder_name, DEFAULT_FOLDERS)
        if isinstance(value, str):
            candidate = Path(value).expanduser()
            if candidate.exists():
                return candidate

        direct_candidate = Path(folder_name).expanduser()
        if direct_candidate.exists() and direct_candidate.is_dir():
            return direct_candidate

        workspace_candidate = (Path.cwd() / folder_name).resolve()
        if workspace_candidate.exists() and workspace_candidate.is_dir():
            return workspace_candidate

        return None

    def _merged_section(self, section_name: str, defaults: dict[str, Any]) -> dict[str, Any]:
        merged = dict(defaults)
        merged.update(self.raw_config.get(section_name, {}))
        return merged

    def _resolve_mapping(
        self, section_name: str, alias: str, defaults: dict[str, Any]
    ) -> tuple[str, Any | None]:
        mapping = self._merged_section(section_name, defaults)
        return self._closest_mapping(mapping, alias)

    def _resolve_url(self, target: str) -> str | None:
        if self._looks_like_web_url(target):
            return target if "://" in target else f"https://{target.removeprefix('www.')}"

        alias, value = self._resolve_mapping("sites", target, DEFAULT_SITES)
        if value is None:
            alias, value = self._resolve_mapping("apps", target, DEFAULT_APPS)

        if isinstance(value, dict):
            candidate = str(value.get("target", "")).strip()
            if self._looks_like_web_url(candidate):
                return candidate
            return None

        if isinstance(value, str):
            if self._looks_like_web_url(value):
                return value
            if "." in value and " " not in value and not Path(value).exists():
                return f"https://{value}"

        if "." in target and " " not in target:
            clean_target = (
                target.removeprefix("https://")
                .removeprefix("http://")
                .removeprefix("www.")
            )
            return f"https://{clean_target}"

        return None

    def _closest_mapping(
        self, mapping: dict[str, Any], alias: str
    ) -> tuple[str, Any | None]:
        if not mapping:
            return alias, None

        normalized_alias = self._normalize(alias)
        normalized = {self._normalize(key): key for key in mapping}

        if normalized_alias in normalized:
            key = normalized[normalized_alias]
            return key, mapping[key]

        for key in mapping:
            current = self._normalize(key)
            if normalized_alias in current or current in normalized_alias:
                return key, mapping[key]

        matches = get_close_matches(normalized_alias, list(normalized), n=1, cutoff=0.6)
        if matches:
            key = normalized[matches[0]]
            return key, mapping[key]

        return alias, None

    def _entry_focus_title(self, alias: str, entry: Any) -> str:
        if isinstance(entry, dict):
            return str(entry.get("focus_title", alias))
        return alias

    @staticmethod
    def _looks_like_web_url(value: str) -> bool:
        return str(value).startswith(("https://", "http://", "www."))

    @staticmethod
    def _looks_like_uri(value: str) -> bool:
        raw = str(value).strip()
        if raw.startswith(("discord:", "steam:", "ms-settings:")):
            return True
        return "://" in raw

    @staticmethod
    def _normalize(value: str) -> str:
        return " ".join(str(value).lower().replace("_", " ").split())

    def _log(self, action: str, target: str, details: str) -> str:
        msg = f"[{action}] {target} → {details}"
        logger.info(msg)
        self._action_log.append(
            {
                "action": action,
                "target": target,
                "details": details,
            }
        )
        return details
