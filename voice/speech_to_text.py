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


class PushToTalkWorker(QObject):
    status = Signal(str)
    transcript = Signal(str)
    error = Signal(str)
    finished = Signal()

    def __init__(self, stop_event: Optional[threading.Event] = None):
        super().__init__()
        self.stop_event = stop_event or threading.Event()
        self.audio_chunks: list[np.ndarray] = []
        self._stream_error: Optional[str] = None

    def stop_recording(self) -> None:
        """Safe to call from the GUI thread."""
        self.stop_event.set()

    def _audio_callback(self, indata, frames, time_info, status) -> None:
        if status:
            # PortAudio can report recoverable over/underflows. Keep recording.
            pass
        self.audio_chunks.append(indata[:, 0].copy())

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
            except Exception as exc:
                raise RuntimeError(
                    "Couldn't access your microphone. Check Fedora's microphone "
                    "permissions and input device, then try again. "
                    f"Audio error: {exc}"
                ) from exc

            if not self.audio_chunks:
                raise RuntimeError("I didn't receive any microphone audio. Check your input device.")

            audio = np.concatenate(self.audio_chunks).astype(np.float32, copy=False)
            duration = len(audio) / 16000
            if duration < 0.35:
                raise RuntimeError("That recording was too short. Hold the button a little longer.")

            model_name = os.getenv("NOVA_WHISPER_MODEL", "base.en")
            self.status.emit(f"Loading speech model ({model_name}) if needed, then transcribing locally…")
            model = WhisperModel(model_name, device="cpu", compute_type="int8")
            segments, _info = model.transcribe(
                audio,
                language="en",
                beam_size=5,
                vad_filter=True,
            )
            text = " ".join(segment.text.strip() for segment in segments).strip()
            if not text:
                raise RuntimeError("I couldn't make out any speech. Try speaking a little closer to the microphone.")
            self.transcript.emit(text)

        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()
