"""Push-to-talk capture and local transcription for Mia.

Audio is captured from the default PipeWire/PulseAudio input through PortAudio
(sounddevice), then transcribed locally with faster-whisper.
"""

from __future__ import annotations

import os
import threading
from typing import Optional

import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel
from PySide6.QtCore import QObject, Signal
from config import MAX_RECORDING_SECONDS


class SpeechToTextService:
    """Lazily load one local Whisper model and reuse it across recordings."""

    def __init__(self):
        self._model = None
        self._model_name = None
        self._lock = threading.Lock()

    def transcribe(self, audio: np.ndarray) -> str:
        model_name = os.getenv("NOVA_WHISPER_MODEL", "base.en")
        with self._lock:
            if self._model is None or self._model_name != model_name:
                self._model = WhisperModel(model_name, device="cpu", compute_type="int8")
                self._model_name = model_name
            segments, _info = self._model.transcribe(
                audio, language="en", beam_size=5, vad_filter=True,
            )
            return " ".join(segment.text.strip() for segment in segments).strip()


class PushToTalkWorker(QObject):
    status = Signal(str)
    transcript = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, service: SpeechToTextService, stop_event: Optional[threading.Event] = None):
        super().__init__()
        self.stop_event = stop_event or threading.Event()
        self.service = service
        self.audio_chunks: list[np.ndarray] = []
        self._sample_count = 0
        self._limit_reached = False
        self._audio_warning: Optional[str] = None
        self._audio_received = threading.Event()

    def stop_recording(self) -> None:
        """Safe to call from the GUI thread."""
        self.stop_event.set()

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        if status:
            self._audio_warning = str(status)
        available = MAX_RECORDING_SECONDS * 16000 - self._sample_count
        if available <= 0:
            self._limit_reached = True
            self.stop_event.set()
            return
        samples = indata[:available, 0].copy()
        self.audio_chunks.append(samples)
        self._sample_count += len(samples)
        self._audio_received.set()
        if len(samples) < len(indata):
            self._limit_reached = True
            self.stop_event.set()

    def run(self) -> None:
        try:
            self.status.emit("Listening… release the button when you're done")
            try:
                with sd.InputStream(
                    samplerate=16000,
                    channels=1,
                    dtype="float32",
                    blocksize=1600,
                    callback=self._audio_callback,
                ):
                    while not self.stop_event.wait(0.05):
                        pass
                    # A very quick press/release can precede the first callback.
                    if self._sample_count == 0:
                        self._audio_received.wait(timeout=1)
            except Exception as exc:
                raise RuntimeError(
                    "Couldn't access your microphone. Check Fedora's microphone "
                    "permissions and input device, then try again. "
                    f"Audio error: {exc}"
                ) from exc

            if not self.audio_chunks:
                raise RuntimeError("I didn't receive any microphone audio. Check your input device.")

            if self._limit_reached:
                raise RuntimeError(f"Recordings are limited to {MAX_RECORDING_SECONDS} seconds.")

            audio = np.concatenate(self.audio_chunks).astype(np.float32, copy=False)
            duration = len(audio) / 16000
            if duration < 0.35:
                raise RuntimeError("That recording was too short. Hold the button a little longer.")

            model_name = os.getenv("NOVA_WHISPER_MODEL", "base.en")
            message = f"Loading speech model ({model_name}) if needed, then transcribing locally…"
            if self._audio_warning:
                message = f"Audio warning: {self._audio_warning}. {message}"
            self.status.emit(message)
            text = self.service.transcribe(audio)
            if not text:
                raise RuntimeError("I couldn't make out any speech. Try speaking a little closer to the microphone.")
            self.transcript.emit(text)

        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()
