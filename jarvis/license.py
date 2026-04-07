"""
Система лицензий для Jarvis Ludomans V1.
- Привязка к HWID
- Подписки: 1 день, 7 дней, 30 дней
- Проверка при запуске
- Локальное хранение в license.json
"""

from __future__ import annotations

import hashlib
import json
import platform
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
import logging

logger = logging.getLogger("jarvis")

LICENSE_FILE = Path(__file__).parent.parent / "license.json"
LICENSE_SERVER_URL = "https://jarvis-ludomans.example.com/api"  # Заменить на реальный сервер


def get_hwid() -> str:
    """Генерирует уникальный HWID на основе железа."""
    components = []

    # CPU
    try:
        import subprocess
        cpu = subprocess.check_output(
            "wmic cpu get processorid", shell=True, encoding="cp866", errors="ignore"
        ).strip().split("\n")[-1].strip()
        components.append(cpu)
    except Exception:
        components.append(platform.processor())

    # Motherboard
    try:
        import subprocess
        mb = subprocess.check_output(
            "wmic baseboard get serialnumber", shell=True, encoding="cp866", errors="ignore"
        ).strip().split("\n")[-1].strip()
        components.append(mb)
    except Exception:
        pass

    # MAC address
    mac = hex(uuid.getnode())
    components.append(mac)

    # Disk
    try:
        import subprocess
        disk = subprocess.check_output(
            "wmic diskdrive get serialnumber", shell=True, encoding="cp866", errors="ignore"
        ).strip().split("\n")[-1].strip()
        components.append(disk)
    except Exception:
        pass

    raw = "|".join(components)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


class LicenseInfo:
    def __init__(self, data: dict):
        self.hw_id: str = data.get("hwid", "")
        self.subscription_type: str = data.get("subscription_type", "none")  # 1d, 7d, 30d
        self.issued_at: str = data.get("issued_at", "")
        self.expires_at: str = data.get("expires_at", "")
        self.license_key: str = data.get("license_key", "")
        self.is_active: bool = data.get("is_active", False)

    @property
    def is_valid(self) -> bool:
        if not self.is_active:
            return False
        if not self.expires_at:
            return False
        try:
            expiry = datetime.fromisoformat(self.expires_at)
            return datetime.now() < expiry
        except Exception:
            return False

    @property
    def days_remaining(self) -> int:
        if not self.expires_at:
            return 0
        try:
            expiry = datetime.fromisoformat(self.expires_at)
            delta = expiry - datetime.now()
            return max(0, delta.days)
        except Exception:
            return 0

    @property
    def status_text(self) -> str:
        if not self.is_valid:
            return "Подписка не активна"
        days = self.days_remaining
        if days == 0:
            return "Подписка истекает сегодня"
        elif days == 1:
            return "Остался 1 день"
        elif days < 5:
            return f"Осталось {days} дня"
        else:
            return f"Осталось {days} дней"

    def to_dict(self) -> dict:
        return {
            "hwid": self.hw_id,
            "subscription_type": self.subscription_type,
            "issued_at": self.issued_at,
            "expires_at": self.expires_at,
            "license_key": self.license_key,
            "is_active": self.is_active,
        }


class LicenseManager:
    """Управление лицензиями."""

    def __init__(self):
        self.hw_id = get_hwid()
        self._license: LicenseInfo | None = None
        self._load_license()

    def _load_license(self) -> None:
        if not LICENSE_FILE.exists():
            return
        try:
            with open(LICENSE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._license = LicenseInfo(data)

            # Проверяем HWID
            if self._license.hw_id != self.hw_id:
                logger.warning("HWID не совпадает! Возможное копирование лицензии.")
                self._license.is_active = False
                self._save_license()
        except Exception as e:
            logger.error(f"Ошибка загрузки лицензии: {e}")
            self._license = None

    def _save_license(self) -> None:
        if self._license is None:
            return
        try:
            with open(LICENSE_FILE, "w", encoding="utf-8") as f:
                json.dump(self._license.to_dict(), f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Ошибка сохранения лицензии: {e}")

    def check_license(self) -> LicenseInfo:
        """Проверяет лицензию. Возвращает информацию о подписке."""
        if self._license is None:
            return LicenseInfo({"hwid": self.hw_id})

        if self._license.hw_id != self.hw_id:
            logger.warning("HWID mismatch!")
            self._license.is_active = False
            self._save_license()

        return self._license

    def activate_license(self, license_key: str) -> tuple[bool, str]:
        """
        Активирует лицензию по ключу.
        В продакшене: запрос к серверу для валидации.
        Сейчас: локальная активация (для демо).
        """
        # В продакшене здесь будет запрос к серверу:
        # response = requests.post(f"{LICENSE_SERVER_URL}/activate", json={"key": license_key, "hwid": self.hw_id})

        # Демо-активация (ключи для теста):
        demo_keys = {
            "JARVIS-1DAY-DEMO": 1,
            "JARVIS-7DAY-DEMO": 7,
            "JARVIS-30DAY-DEMO": 30,
        }

        if license_key in demo_keys:
            days = demo_keys[license_key]
            now = datetime.now()
            self._license = LicenseInfo({
                "hwid": self.hw_id,
                "subscription_type": f"{days}d",
                "issued_at": now.isoformat(),
                "expires_at": (now + timedelta(days=days)).isoformat(),
                "license_key": license_key,
                "is_active": True,
            })
            self._save_license()
            return True, f"Подписка активирована на {days} дней!"

        return False, "Неверный ключ активации."

    def remove_license(self) -> None:
        """Удаляет лицензию."""
        self._license = None
        if LICENSE_FILE.exists():
            LICENSE_FILE.unlink()

    @property
    def is_licensed(self) -> bool:
        return self.check_license().is_valid


# Глобальный экземпляр
_license_manager: LicenseManager | None = None


def get_license_manager() -> LicenseManager:
    global _license_manager
    if _license_manager is None:
        _license_manager = LicenseManager()
    return _license_manager
