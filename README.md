# Jarvis Desktop Assistant

Локальная desktop-программа под Windows на Python. Интерфейс работает офлайн в отдельном окне, озвучка идёт локально через системные голоса Windows, офлайн-распознавание речи через Vosk, а LLM через OpenRouter используется для понимания команд и выбора нужных действий.

## Возможности

- Локальное окно в стиле JARVIS с центральным реактором и журналом команд.
- Офлайн озвучка через `pyttsx3`.
- Офлайн распознавание речи через `vosk` и `sounddevice`.
- Поддержка действий Windows: браузер, YouTube, YouTube Music, Discord, ввод текста, игры, media keys.
- Управление окнами, процессами, скриншоты, системная телеметрия.
- Function Calling через OpenRouter API для автоматического выбора инструментов.

## Быстрый запуск

1. Установи Python 3.14:

```powershell
winget install --source winget --id Python.Python.3.14 -e --accept-source-agreements --accept-package-agreements
```

2. Создай виртуальное окружение и установи зависимости:

```powershell
.\Jarvis.cmd
```

Или вручную:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

3. Скопируй `.env.example` в `.env` и вставь свой API-ключ:

```powershell
copy .env.example .env
```

Открой `.env` и замени `sk-or-v1-your-api-key-here` на реальный ключ с [OpenRouter](https://openrouter.ai/keys).

4. Проверь `assistant_config.json` и замени:
- `PUT_YOUR_PLAYLIST_ID_HERE`
- `PUT_YOUR_STEAM_GAME_ID_HERE`
- пути к своим `.exe`, если хочешь запускать не-Steam игры

5. Запусти программу:

```powershell
.\Jarvis.cmd
```

## Голос

- Озвучка локальная, без браузера и без облачного TTS.
- Характер голоса задаётся через `speech.voice_hint` в `assistant_config.json`.
- По умолчанию `david` — один из самых подходящих голосов под Windows.
- Скорость и громкость регулируются через `speech.tts_rate` и `speech.tts_volume`.

## Офлайн распознавание

- Программа ищет русскую Vosk-модель в нескольких локациях автоматически.
- Если путь другой, поправь `speech.vosk_model_path` в `assistant_config.json`.
- Если голосовой ввод не ловит нужный микрофон, укажи `speech.microphone_device_index`.

## Примеры команд

- `Открой YouTube Music и включи мой плейлист`
- `Открой браузер и YouTube`
- `Открой Discord и напиши в чат я уже на месте`
- `Открой мою игру`
- `Выключи музыку`
- `Включи музыку`
- `Какая загрузка процессора?`
- `Сделай скриншот`

## Горячие клавиши

- `Ctrl+Enter` — отправить текстовую команду
- `F6` — начать локальное прослушивание микрофона
- `Esc` — остановить текущую озвучку

## Файлы

| Файл | Описание |
|------|----------|
| `Jarvis.cmd` | Основной launcher. Сам создаёт `.venv`, ставит зависимости, запускает JARVIS |
| `Jarvis.pyw` | GUI entrypoint (без консольного окна) |
| `main.py` | Альтернативная точка входа с обработкой ошибок |
| `app.py` | Основная точка входа (вызывается из `Jarvis.pyw`) |
| `jarvis/gui.py` | Окно, управление, анимация и логи |
| `jarvis/audio.py` | Локальные TTS/STT |
| `jarvis/assistant.py` | LLM orchestration через OpenRouter |
| `jarvis/tools.py` | Windows actions (25+ методов) |
| `jarvis/config.py` | Загрузка настрое из `.env` + JSON |
| `assistant_config.json` | Приложения, плейлисты, игры и аудио-настройки |

## Ограничения

- Голос "как у Джарвиса" реализуется приближённо через системные голоса Windows (SAPI5).
- Для Discord ассистент печатает в текущее активное поле ввода.
- `play` и `pause` используют системную кнопку play/pause, поэтому итог зависит от активного плеера.
- Для shutdown/restart требуется подтверждение пользователя (10-секундный таймер Windows).

## Ссылки

- OpenRouter: https://openrouter.ai
- OpenRouter API keys: https://openrouter.ai/keys
- Доступные модели: https://openrouter.ai/models
