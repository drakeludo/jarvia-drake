"""
Wake Word Detection для Jarvis Ludomans V1.
Обнаруживает слово "Джарвис" в потоке аудио через Vosk.
Работает постоянно, в фоне, без нажатия кнопок.
"""

from __future__ import annotations

import json
import logging
import time
from queue import Empty, Queue
from threading import Event, Thread
from typing import Callable

import sounddevice as sd
from vosk import KaldiRecognizer, Model

logger = logging.getLogger("jarvis")

WAKE_WORDS = ["джарвис", "jarvis", "джарвиса", "послушай", "слушай"]
CONFIDENCE_THRESHOLD = 0.3  # Минимальная уверенность для wake word


class WakeWordDetector:
    """
    Постоянно слушает микрофон и обнаруживает wake word.
    При обнаружении вызывает callback.
    """

    def __init__(
        self,
        model: Model,
        sample_rate: int,
        device_index: int | None,
        block_size: int = 3200,
    ):
        self.model = model
        self.sample_rate = sample_rate
        self.device_index = device_index
        self.block_size = block_size

        self._running = False
        self._stop_event = Event()
        self._thread: Thread | None = None

        # Callbacks
        self._on_wake: Callable | None = None
        self._on_speech: Callable[[str], None] | None = None  # распознанная речь после wake word

        # State
        self._post_wake_mode = False  # True после активации wake word
        self._post_wake_timeout = 15  # секунд слушания после wake word
        self._last_wake_time = 0.0

    def set_callbacks(self, on_wake: Callable, on_speech: Callable[[str], None]) -> None:
        self._on_wake = on_wake
        self._on_speech = on_speech

    def start(self) -> None:
        """Запускает непрерывное обнаружение wake word."""
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = Thread(
            target=self._listen_loop,
            name="jarvis-wake-word",
            daemon=True,
        )
        self._thread.start()
        logger.info("Wake Word Detection запущен")

    def stop(self) -> None:
        """Останавливает обнаружение wake word."""
        self._running = False
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)
        logger.info("Wake Word Detection остановлен")

    @property
    def is_running(self) -> bool:
        return self._running

    def _listen_loop(self) -> None:
        """Основной цикл прослушивания."""
        audio_queue: Queue[bytes] = Queue()

        def callback(indata, frames, time_info, status):
            if status:
                logger.debug(f"Audio status: {status}")
            audio_queue.put(bytes(indata))

        consecutive_errors = 0
        max_errors = 10

        while self._running and not self._stop_event.is_set():
            try:
                recognizer = KaldiRecognizer(self.model, float(self.sample_rate))
                recognizer.SetWords(True)
                recognizer.SetPartialWords(True)

                with sd.RawInputStream(
                    device=self.device_index,
                    samplerate=self.sample_rate,
                    blocksize=self.block_size,
                    dtype="int16",
                    channels=1,
                    callback=callback,
                ):
                    consecutive_errors = 0

                    while self._running and not self._stop_event.is_set():
                        try:
                            data = audio_queue.get(timeout=0.5)
                        except Empty:
                            continue

                        if recognizer.AcceptWaveform(data):
                            result = json.loads(recognizer.Result())
                            text = result.get("text", "").strip().lower()
                            self._process_text(text)

                        # Partial result — для быстрой реакции
                        partial = json.loads(recognizer.PartialResult()).get("partial", "").strip().lower()
                        if partial:
                            self._process_text(partial)

                        # Если режим после wake word — проверяем таймаут
                        if self._post_wake_mode:
                            elapsed = time.monotonic() - self._last_wake_time
                            if elapsed > self._post_wake_timeout:
                                self._post_wake_mode = False
                                # Сбрасываем recognizer для нового wake word
                                break

            except Exception as e:
                consecutive_errors += 1
                logger.error(f"WakeWord ошибка #{consecutive_errors}: {e}")
                if consecutive_errors >= max_errors:
                    logger.error("Слишком много ошибок, WakeWord остановлен")
                    self._running = False
                    return
                time.sleep(1)

    def _process_text(self, text: str) -> None:
        """Проверяет текст на wake word."""
        if not text:
            return

        if self._post_wake_mode:
            # Режим прослушивания команды — передаём распознанное
            if len(text) >= 2 and self._on_speech:
                self._on_speech(text)
            return

        # Проверяем wake word
        for word in WAKE_WORDS:
            if word in text:
                logger.info(f"Wake Word обнаружен: '{text}'")
                self._post_wake_mode = True
                self._last_wake_time = time.monotonic()
                if self._on_wake:
                    self._on_wake()
                return
