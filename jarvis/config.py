from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json
import os
import shutil

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parent.parent
WORKSPACE_DIR = ROOT_DIR.parent
ENV_PATH = ROOT_DIR / ".env"
CONFIG_PATH = ROOT_DIR / "assistant_config.json"
EXAMPLE_CONFIG_PATH = ROOT_DIR / "assistant_config.example.json"


@dataclass(slots=True)
class Settings:
    assistant_name: str
    api_key: str
    model: str
    config_path: Path
    raw_config: dict
    tts_rate: int
    tts_volume: float
    tts_voice_hint: str
    auto_speak: bool
    vosk_model_path: Path | None
    listen_timeout_seconds: int
    microphone_device_index: int | None
    microphone_sample_rate: int | None


def ensure_local_config() -> None:
    if EXAMPLE_CONFIG_PATH.exists() and not CONFIG_PATH.exists():
        shutil.copyfile(EXAMPLE_CONFIG_PATH, CONFIG_PATH)


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def resolve_existing_path(value: str | None) -> Path | None:
    if not value:
        return None

    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = (ROOT_DIR / candidate).resolve()

    return candidate if candidate.exists() else None


def resolve_vosk_model_path(raw_config: dict) -> Path | None:
    speech = raw_config.get("speech", {})
    configured_path = resolve_existing_path(speech.get("vosk_model_path"))
    if configured_path:
        return configured_path

    candidates = [
        ROOT_DIR / "models" / "vosk-ru",
        ROOT_DIR / "models" / "vosk-model-small-ru-0.22",
        ROOT_DIR / "JarvisAssistant" / "_internal" / "models" / "small" / "vosk-ru",
        ROOT_DIR / "JarvisAssistant" / "models" / "vosk-ru",
        WORKSPACE_DIR / "JarvisAssistant" / "_internal" / "models" / "small" / "vosk-ru",
        WORKSPACE_DIR / "models" / "vosk-model-small-ru-0.22",
        WORKSPACE_DIR / "vosk-ru",
        Path(r"C:\rage mps\JarvisAssistant\_internal\models\small\vosk-ru"),
        Path(r"C:\rage mps\ai-waifu\JarvisAssistant\_internal\models\small\vosk-ru"),
        Path("C:/vosk-model-small-ru-0.22"),
        Path("C:/vosk-ru"),
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return None


def load_settings() -> Settings:
    load_dotenv(ENV_PATH)
    ensure_local_config()

    raw_config = load_json(CONFIG_PATH)
    speech = raw_config.get("speech", {})

    assistant_name = raw_config.get("assistant_name") or os.getenv(
        "ASSISTANT_NAME", "Jarvis"
    )
    model = os.getenv("MODEL") or raw_config.get(
        "model", raw_config.get("gemini_model", "qwen/qwen3.6-plus:free")
    )

    return Settings(
        assistant_name=assistant_name,
        api_key=os.getenv("OPENROUTER_API_KEY") or os.getenv("GEMINI_API_KEY", "").strip(),
        model=model,
        config_path=CONFIG_PATH,
        raw_config=raw_config,
        tts_rate=int(speech.get("tts_rate", 165)),
        tts_volume=float(speech.get("tts_volume", 1.0)),
        tts_voice_hint=str(speech.get("voice_hint", "david")),
        auto_speak=bool(speech.get("auto_speak", True)),
        vosk_model_path=resolve_vosk_model_path(raw_config),
        listen_timeout_seconds=int(speech.get("listen_timeout_seconds", 8)),
        microphone_device_index=(
            int(speech["microphone_device_index"])
            if speech.get("microphone_device_index") is not None
            else None
        ),
        microphone_sample_rate=(
            int(speech["microphone_sample_rate"])
            if speech.get("microphone_sample_rate") is not None
            else None
        ),
    )
