from __future__ import annotations

from dataclasses import dataclass
from queue import Empty, Queue
from threading import Event, Lock, Thread
from typing import Any, Callable
import array
import json
import logging
import time

import pyttsx3
import sounddevice as sd
from vosk import KaldiRecognizer, Model

from jarvis.config import Settings

logger = logging.getLogger("jarvis")


@dataclass(slots=True)
class SpeechResult:
    ok: bool
    text: str
    details: str


# ─── VOICE ACTIVITY DETECTION ───────────────────────────────

class VoiceActivityDetector:
    """Адаптивный детектор голосовой активности."""

    def __init__(self, sample_rate: int, block_size: int):
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.block_duration = block_size / sample_rate  # секунды на блок

        # Адаптивный порог шума
        self.noise_floor = 50.0  # начальный уровень шума
        self.noise_alpha = 0.02  # скорость адаптации шума
        self.speech_threshold_multiplier = 3.5  # порог речи = noise_floor * multiplier

        # Минимальный абсолютный порог (чтобы не было слишком чувствительно)
        self.min_threshold = 80.0

        # Статистика
        self._energy_history: list[float] = []
        self._max_energy = 1.0  # для нормализации

    def get_threshold(self) -> float:
        return max(self.min_threshold, self.noise_floor * self.speech_threshold_multiplier)

    def process_block(self, data: bytes) -> tuple[bool, float]:
        """
        Обрабатывает блок аудио.
        Возвращает: (is_speech, energy)
        """
        samples = array.array("h", data)
        if not samples:
            return False, 0.0

        # RMS энергия
        energy = (sum(s * s for s in samples) / len(samples)) ** 0.5

        # Обновляем максимум для нормализации
        if energy > self._max_energy:
            self._max_energy = energy

        # Обновляем noise floor (только если это тишина)
        threshold = self.get_threshold()
        if energy < threshold:
            self.noise_floor = (1 - self.noise_alpha) * self.noise_floor + self.noise_alpha * energy

        # Определяем речь
        is_speech = energy > threshold

        return is_speech, energy

    def calibrate(self, data_blocks: list[bytes]) -> None:
        """Калибровка на основе начальных блоков тишины."""
        energies = []
        for data in data_blocks:
            samples = array.array("h", data)
            if samples:
                energy = (sum(s * s for s in samples) / len(samples)) ** 0.5
                energies.append(energy)

        if energies:
            # Берем 75-й перцентиль как noise floor
            energies.sort()
            idx = int(len(energies) * 0.75)
            self.noise_floor = max(energies[idx], 30.0)
            logger.info(f"VAD калибровка: noise_floor={self.noise_floor:.1f}, "
                        f"threshold={self.get_threshold():.1f}")


# ─── TTS ────────────────────────────────────────────────────

class JarvisVoice:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._queue: Queue[str | None] = Queue()
        self._stop_event = Event()
        self._speaking = Event()
        self._engine_ready = Event()
        self._engine: pyttsx3.Engine | None = None
        self._worker = Thread(target=self._run, name="jarvis-tts", daemon=True)
        self._worker.start()
        self._engine_ready.wait(timeout=5)

    @property
    def is_speaking(self) -> bool:
        return self._speaking.is_set()

    def speak(self, text: str) -> None:
        if not text:
            return
        self._queue.put(text)

    def stop(self) -> None:
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except Empty:
                break

        if self._engine is not None:
            try:
                self._engine.stop()
            except Exception:
                pass

    def shutdown(self) -> None:
        self._stop_event.set()
        self._queue.put(None)
        self.stop()

    def _run(self) -> None:
        engine = pyttsx3.init()
        self._engine = engine
        self._configure_engine(engine)
        self._engine_ready.set()

        while not self._stop_event.is_set():
            try:
                text = self._queue.get(timeout=0.2)
            except Empty:
                continue

            if text is None:
                break

            self._speaking.set()
            try:
                engine.say(text)
                engine.runAndWait()
            except Exception:
                pass
            finally:
                self._speaking.clear()

    def _configure_engine(self, engine: pyttsx3.Engine) -> None:
        engine.setProperty("rate", self.settings.tts_rate)
        engine.setProperty("volume", self.settings.tts_volume)

        hint = self.settings.tts_voice_hint.lower()
        voices = engine.getProperty("voices")
        if not voices:
            return

        prioritized = [
            hint,
            "david",
            "mark",
            "pavel",
            "male",
            "zira",
        ]

        chosen = None
        for token in prioritized:
            for voice in voices:
                voice_name = f"{getattr(voice, 'name', '')} {getattr(voice, 'id', '')}".lower()
                if token and token in voice_name:
                    chosen = voice.id
                    break
            if chosen:
                break

        if chosen:
            engine.setProperty("voice", chosen)
            logger.info(f"TTS голос выбран: {chosen}")
        else:
            logger.info("TTS голос не выбран, используется по умолчанию")


# ─── STT ────────────────────────────────────────────────────

class OfflineSpeechRecognizer:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.block_size = 3200  # Меньше = быстрее реакция
        self.model: Model | None = None
        self.available = False
        self.status_message = "Офлайн-распознавание не готово."
        self.input_device_index: int | None = None
        self.input_device_info: dict[str, Any] | None = None
        self.sample_rate = 16000

        # Непрерывный режим
        self._continuous_listening = False
        self._stop_listening = Event()
        self._speech_callback: Callable | None = None  # callback при распознавании речи
        self._listen_lock = Lock()

        if settings.vosk_model_path is None:
            self.status_message = "Не найдена Vosk модель."
            return

        try:
            self.model = Model(str(settings.vosk_model_path))
            logger.info(f"Vosk модель загружена: {settings.vosk_model_path}")
        except Exception as error:
            self.status_message = f"Не удалось загрузить Vosk: {error}"
            logger.error(f"Vosk ошибка: {error}")
            return

        try:
            self.input_device_index, self.input_device_info = self._resolve_input_device()
            self.sample_rate = self._resolve_sample_rate(self.input_device_info)
            self.available = True
            self.status_message = (
                f"Vosk готов. Микрофон: {self.device_summary}. "
                f"Частота: {self.sample_rate} Hz."
            )
            logger.info(f"STT готов: {self.device_summary}, {self.sample_rate} Hz")
        except Exception as error:
            self.status_message = f"Микрофон не готов: {error}"
            logger.error(f"Микрофон ошибка: {error}")

    @property
    def device_summary(self) -> str:
        if not self.input_device_info:
            return "не выбран"

        name = str(self.input_device_info.get("name", "unknown"))
        index = self.input_device_info.get("index", self.input_device_index)
        return f"{name} (#{index})"

    # ─── SINGLE LISTEN ─────────────────────────────────────────

    def listen_once(self, timeout_seconds: int | None = None) -> SpeechResult:
        if not self.available or self.model is None:
            return SpeechResult(False, "", self.status_message)

        timeout = timeout_seconds or self.settings.listen_timeout_seconds
        # Приоритет частот: родная → 16000 → 44100
        sample_rates = [self.sample_rate]
        if 16000 not in sample_rates:
            sample_rates.append(16000)
        if 44100 not in sample_rates:
            sample_rates.append(44100)

        stream_errors: list[str] = []
        for sample_rate in sample_rates:
            logger.debug(f"Попытка распознавания на {sample_rate} Hz")
            result = self._listen_with_sample_rate(sample_rate, timeout)
            if result.ok:
                logger.info(f"Распознано: '{result.text}' ({sample_rate} Hz)")
                return result

            if not result.details.startswith("MIC_ERROR::"):
                return result

            stream_errors.append(result.details.removeprefix("MIC_ERROR::"))

        details = " ; ".join(stream_errors) if stream_errors else "Не удалось открыть микрофон."
        return SpeechResult(False, "", f"Ошибка микрофона: {details}")

    def _listen_with_sample_rate(self, sample_rate: int, timeout: int) -> SpeechResult:
        assert self.model is not None

        audio_queue: Queue[bytes] = Queue()
        recognizer = KaldiRecognizer(self.model, float(sample_rate))
        recognizer.SetWords(True)
        callback_status = {"value": ""}
        last_partial = ""
        best_partial = ""  # лучший partial с longest text
        vad = VoiceActivityDetector(sample_rate, self.block_size)

        def callback(indata, frames, time_info, status) -> None:
            del frames, time_info
            if status and not callback_status["value"]:
                callback_status["value"] = str(status)
            audio_queue.put(bytes(indata))

        try:
            with sd.RawInputStream(
                device=self.input_device_index,
                samplerate=sample_rate,
                blocksize=self.block_size,
                dtype="int16",
                channels=1,
                callback=callback,
            ):
                # Калибровка VAD — первые 0.5 секунды тишины
                calibration_blocks = []
                cal_timeout = 0.5
                cal_start = time.monotonic()
                while time.monotonic() - cal_start < cal_timeout:
                    try:
                        data = audio_queue.get(timeout=0.1)
                        calibration_blocks.append(data)
                    except Empty:
                        continue
                vad.calibrate(calibration_blocks)

                start_time = time.monotonic()
                silence_duration = 0.0
                speech_detected = False
                speech_ended = False
                min_speech_duration = 0.3  # минимальная длительность речи
                speech_start_time = 0.0

                while time.monotonic() - start_time < timeout:
                    try:
                        data = audio_queue.get(timeout=0.4)
                    except Empty:
                        continue

                    is_speech, energy = vad.process_block(data)

                    if is_speech:
                        silence_duration = 0.0
                        if not speech_detected:
                            speech_start_time = time.monotonic()
                        speech_detected = True
                        speech_ended = False
                    else:
                        if speech_detected and not speech_ended:
                            silence_duration += vad.block_duration
                            # Речь закончилась если тишина после речи
                            if silence_duration > 0.8:  # 0.8 сек тишины = конец фразы
                                speech_ended = True
                                time_since_speech = time.monotonic() - speech_start_time
                                if time_since_speech >= min_speech_duration:
                                    # Проверяем final result
                                    final_result = json.loads(recognizer.FinalResult())
                                    text = final_result.get("text", "").strip()
                                    if text:
                                        return SpeechResult(
                                            True, text,
                                            f"VAD: речь {time_since_speech:.1f}с ({sample_rate} Hz)"
                                        )
                                    # Fallback на partial
                                    if last_partial and len(last_partial) >= 2:
                                        return SpeechResult(
                                            True, last_partial,
                                            f"VAD partial: {time_since_speech:.1f}с ({sample_rate} Hz)"
                                        )
                                    # Сбрасываем для следующей фразы
                                    speech_detected = False
                                    speech_ended = False
                                    last_partial = ""
                                    recognizer = KaldiRecognizer(self.model, float(sample_rate))
                                    recognizer.SetWords(True)
                                    vad = VoiceActivityDetector(sample_rate, self.block_size)

                    if recognizer.AcceptWaveform(data):
                        result = json.loads(recognizer.Result())
                        text = result.get("text", "").strip()
                        if text:
                            return SpeechResult(
                                True, text,
                                f"Речь распознана ({sample_rate} Hz)"
                            )

                    partial = json.loads(recognizer.PartialResult()).get("partial", "").strip()
                    if partial and len(partial) > len(last_partial):
                        last_partial = partial
                        best_partial = partial

                # Таймаут — возвращаем лучшее что есть
                final_result = json.loads(recognizer.FinalResult())
                text = final_result.get("text", "").strip()
                if text:
                    return SpeechResult(True, text, f"Распознано по таймауту ({sample_rate} Hz)")

                # Возвращаем partial только если он достаточно длинный
                result_text = best_partial if len(best_partial) >= 2 else last_partial
                if result_text:
                    return SpeechResult(
                        True, result_text,
                        f"Частично распознано ({sample_rate} Hz)"
                    )

                details = "Не удалось распознать речь."
                if callback_status["value"]:
                    details += f" Статус: {callback_status['value']}."
                return SpeechResult(False, "", details)

        except Exception as error:
            return SpeechResult(
                False, "",
                f"MIC_ERROR::{sample_rate} Hz / {self.device_summary}: {error}"
            )

    # ─── CONTINUOUS LISTENING ────────────────────────────────────

    def start_continuous_listening(self, callback: Callable[[SpeechResult], None]) -> None:
        """Запускает непрерывное слушание. callback вызывается при каждом распознавании."""
        if not self.available or self.model is None:
            callback(SpeechResult(False, "", "Vosk модель недоступна"))
            return

        with self._listen_lock:
            self._continuous_listening = True
            self._stop_listening.clear()
            self._speech_callback = callback

        Thread(
            target=self._continuous_loop,
            name="jarvis-continuous",
            daemon=True,
        ).start()

    def stop_continuous_listening(self) -> None:
        """Останавливает непрерывное слушание."""
        self._continuous_listening = False
        self._stop_listening.set()

    @property
    def is_continuous_listening(self) -> bool:
        return self._continuous_listening

    def _continuous_loop(self) -> None:
        """Непрерывный цикл слушания с авто-перезапуском."""
        consecutive_errors = 0
        max_errors = 5

        while self._continuous_listening and not self._stop_listening.is_set():
            try:
                result = self.listen_once(timeout_seconds=15)
                consecutive_errors = 0

                if result.ok and result.text.strip():
                    logger.info(f"[CONTINUOUS] Распознано: '{result.text}'")
                    if self._speech_callback:
                        self._speech_callback(result)
                elif result.ok and not result.text.strip():
                    # Распознано но пусто — игнорируем
                    pass
                else:
                    logger.debug(f"[CONTINUOUS] Не распознано: {result.details}")

            except Exception as e:
                consecutive_errors += 1
                logger.error(f"[CONTINUOUS] Ошибка #{consecutive_errors}: {e}")
                if consecutive_errors >= max_errors:
                    if self._speech_callback:
                        self._speech_callback(
                            SpeechResult(False, "", f"Ошибка микрофона ({consecutive_errors} попыток)")
                        )
                    break
                time.sleep(0.5)

            time.sleep(0.2)  # Пауза между циклами

    # ─── DEVICE RESOLUTION ─────────────────────────────────────

    def _resolve_input_device(self) -> tuple[int, dict[str, Any]]:
        if self.settings.microphone_device_index is not None:
            device_index = self.settings.microphone_device_index
        else:
            default_device = sd.default.device
            if hasattr(default_device, "__getitem__"):
                device_index = int(default_device[0])
            else:
                device_index = int(default_device)

        if device_index < 0:
            return self._find_first_input_device()

        try:
            device_info = dict(sd.query_devices(device_index, "input"))
        except Exception:
            return self._find_first_input_device()

        if int(device_info.get("max_input_channels", 0)) < 1:
            return self._find_first_input_device()

        return device_index, device_info

    def _find_first_input_device(self) -> tuple[int, dict[str, Any]]:
        for index, device in enumerate(sd.query_devices()):
            device_info = dict(device)
            if int(device_info.get("max_input_channels", 0)) < 1:
                continue

            device_info.setdefault("index", index)
            return index, device_info

        raise RuntimeError("не найдено ни одного устройства записи")

    def _resolve_sample_rate(self, device_info: dict[str, Any]) -> int:
        if self.settings.microphone_sample_rate is not None:
            return self.settings.microphone_sample_rate

        device_rate = int(float(device_info.get("default_samplerate", 16000)))
        return device_rate if device_rate > 0 else 16000
