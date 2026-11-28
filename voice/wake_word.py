"""Opt-in, local wake-word listening using openWakeWord.

The wake-word model is user supplied. Audio is held in a short in-memory queue;
after detection, Mia records a command locally and hands it to faster-whisper.
"""

from __future__ import annotations

import os
import queue
import tempfile
import threading
import time

import numpy as np
import requests
import sounddevice as sd
from PySide6.QtCore import QObject, Signal

from config import WAKEWORD_ASSET_DIR, WAKEWORD_NAME, WAKEWORD_THRESHOLD
from voice.speech_to_text import SpeechToTextService


SAMPLE_RATE = 16000
FRAME_SAMPLES = 1280  # openWakeWord's 80 ms inference frame
MAX_COMMAND_SECONDS = 12
SILENCE_SECONDS = 1.0
START_GRACE_SECONDS = 1.5
RMS_THRESHOLD = 0.01


def _download_asset(url: str, target_path: str) -> None:
    """Download one openWakeWord asset atomically."""
    if os.path.isfile(target_path):
        return
    os.makedirs(os.path.dirname(target_path), exist_ok=True)
    temporary_path = None
    try:
        with requests.get(url, stream=True, timeout=(5, 60)) as response:
            response.raise_for_status()
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=os.path.dirname(target_path), delete=False,
            ) as temporary_file:
                temporary_path = temporary_file.name
                for chunk in response.iter_content(chunk_size=1024 * 64):
                    if chunk:
                        temporary_file.write(chunk)
        if os.path.getsize(temporary_path) == 0:
            raise RuntimeError("The wake-word model download was empty.")
        os.replace(temporary_path, target_path)
    finally:
        if temporary_path and os.path.exists(temporary_path):
            os.unlink(temporary_path)


class WakeWordWorker(QObject):
    """Listen for Hey Jarvis, then transcribe one command."""

    status = Signal(str)
    microphone_state = Signal(str)
    transcript = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(
        self,
        speech_service: SpeechToTextService,
        stop_event: threading.Event | None = None,
    ):
        super().__init__()
        self.speech_service = speech_service
        self.stop_event = stop_event or threading.Event()
        self.pause_event = threading.Event()
        self._audio_queue: queue.Queue[np.ndarray] = queue.Queue(maxsize=20)

    def stop(self) -> None:
        self.stop_event.set()

    def pause_listening(self) -> None:
        self.pause_event.set()

    def resume_listening(self) -> None:
        self.pause_event.clear()

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        frame = indata[:, 0].copy()
        try:
            self._audio_queue.put_nowait(frame)
        except queue.Full:
            # Keep the stream close to real time if inference briefly falls behind.
            try:
                self._audio_queue.get_nowait()
                self._audio_queue.put_nowait(frame)
            except (queue.Empty, queue.Full):
                pass

    def _wait_while_paused(self) -> bool:
        while self.pause_event.is_set() and not self.stop_event.wait(0.1):
            self.status.emit("Microphone paused while Mia handles the request.")
        return not self.stop_event.is_set()

    def _listen_for_wake_word(self, model) -> bool:
        while not self.stop_event.is_set() and not self.pause_event.is_set():
            try:
                frame = self._audio_queue.get(timeout=0.1)
            except queue.Empty:
                continue
            scores = model.predict(frame)
            if scores and max(float(score) for score in scores.values()) >= WAKEWORD_THRESHOLD:
                return True
        return False

    def _record_command(self) -> list[np.ndarray]:
        self.status.emit("Wake phrase detected · listening for your command…")
        frames: list[np.ndarray] = []
        started = time.monotonic()
        speech_seen = False
        silent_frames = 0
        max_frames = int(MAX_COMMAND_SECONDS * SAMPLE_RATE / FRAME_SAMPLES)
        grace_frames = int(START_GRACE_SECONDS * SAMPLE_RATE / FRAME_SAMPLES)
        required_silence_frames = int(SILENCE_SECONDS * SAMPLE_RATE / FRAME_SAMPLES)

        for frame_index in range(max_frames):
            if self.stop_event.is_set() or self.pause_event.is_set():
                break
            try:
                frame = self._audio_queue.get(timeout=0.15)
            except queue.Empty:
                if time.monotonic() - started >= MAX_COMMAND_SECONDS:
                    break
                continue

            frames.append(frame)
            rms = float(np.sqrt(np.mean(np.square(frame.astype(np.float32) / 32768.0))))
            if rms >= RMS_THRESHOLD:
                speech_seen = True
                silent_frames = 0
            elif speech_seen and frame_index >= grace_frames:
                silent_frames += 1
                if silent_frames >= required_silence_frames:
                    break

        return frames if speech_seen else []

    def run(self) -> None:
        try:
            try:
                import openwakeword
                from openwakeword.model import Model
            except ImportError as exc:
                raise RuntimeError(
                    "Wake-word support is not installed. Install the dependencies from requirements.txt."
                ) from exc

            self.status.emit("Preparing local wake-word assets on first use…")
            wakeword_url = openwakeword.MODELS[WAKEWORD_NAME]["download_url"].replace(
                ".tflite", ".onnx",
            )
            wakeword_path = os.path.join(WAKEWORD_ASSET_DIR, os.path.basename(wakeword_url))
            melspectrogram_url = openwakeword.FEATURE_MODELS["melspectrogram"]["download_url"].replace(
                ".tflite", ".onnx",
            )
            embedding_url = openwakeword.FEATURE_MODELS["embedding"]["download_url"].replace(
                ".tflite", ".onnx",
            )
            melspectrogram_path = os.path.join(
                WAKEWORD_ASSET_DIR, os.path.basename(melspectrogram_url),
            )
            embedding_path = os.path.join(
                WAKEWORD_ASSET_DIR, os.path.basename(embedding_url),
            )
            _download_asset(wakeword_url, wakeword_path)
            _download_asset(melspectrogram_url, melspectrogram_path)
            _download_asset(embedding_url, embedding_path)

            self.status.emit("Loading the local Hey Jarvis wake-word model…")
            model = Model(
                wakeword_models=[wakeword_path],
                inference_framework="onnx",
                melspec_model_path=melspectrogram_path,
                embedding_model_path=embedding_path,
            )
            self.status.emit("Wake-word listening active · microphone on · say ‘Hey Jarvis’.")

            while not self.stop_event.is_set():
                if not self._wait_while_paused():
                    break
                while not self._audio_queue.empty():
                    try:
                        self._audio_queue.get_nowait()
                    except queue.Empty:
                        break

                command_frames = []
                try:
                    self.microphone_state.emit("active")
                    with sd.InputStream(
                        samplerate=SAMPLE_RATE,
                        channels=1,
                        dtype="int16",
                        blocksize=FRAME_SAMPLES,
                        callback=self._audio_callback,
                    ):
                        while not self.stop_event.is_set() and not self.pause_event.is_set():
                            if self._listen_for_wake_word(model):
                                command_frames = self._record_command()
                                break
                except Exception as exc:
                    raise RuntimeError(
                        "Couldn't access the microphone for wake-word listening. "
                        f"Check Fedora's microphone permissions and input device: {exc}"
                    ) from exc
                if self.pause_event.is_set() or command_frames:
                    self.microphone_state.emit("paused")

                if command_frames and not self.stop_event.is_set():
                    audio = np.concatenate(command_frames).astype(np.float32) / 32768.0
                    self.status.emit("Transcribing your command locally…")
                    transcript = self.speech_service.transcribe(audio)
                    if transcript:
                        # Stop capture before forwarding the request; resume only after Mia replies.
                        self.pause_event.set()
                        self.transcript.emit(transcript)
                    else:
                        self.status.emit("No speech detected after the wake phrase · still listening.")
                elif self.pause_event.is_set():
                    self.status.emit("Microphone paused while Mia handles the request.")

        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.microphone_state.emit("off")
            self.finished.emit()
