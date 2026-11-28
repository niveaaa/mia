# Voice subsystem (next milestone)

Planned modules:
- `microphone.py`: capture microphone audio with sounddevice or PipeWire.
- `speech_to_text.py`: faster-whisper transcription.
- `wake_word.py`: openWakeWord listener, running as a low-resource background worker.
- `vad.py`: Silero VAD to detect speech start/end and avoid sending silence to Whisper.
- `text_to_speech.py`: Piper subprocess or local HTTP integration.

Push-to-talk and wake-word detection will feed the same `Agent.ask(text)` entry point.
