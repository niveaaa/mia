# Mia voice input (v0.3)

This milestone adds local English push-to-talk and opt-in wake-word transcription.

- Hold **Hold to talk** while speaking.
- Release to stop recording and transcribe.
- Transcription runs locally through faster-whisper (`base.en` by default).
- The recognised text is passed to the same Mia agent used by typed messages.
- **Start hands-free listening** activates the microphone and listens locally for “Hey Jarvis”.
- After detection, speak a command. Mia transcribes it locally, sends it to the agent, and pauses the microphone while replying.
- Listening remains active until you press **Stop hands-free listening**. The window can be hidden while the listener runs.

## Fedora audio dependencies

```bash
sudo dnf install -y portaudio portaudio-devel
```

Then update the existing virtual environment:

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

The first voice use downloads the Whisper model from Hugging Face. Mia keeps the loaded model for later recordings; inference is local afterward. Recordings are limited to 90 seconds.

Optional model selection:

```bash
NOVA_WHISPER_MODEL=small.en python main.py
```

`base.en` is the default to keep CPU/RAM usage modest. `small.en` can improve recognition at a higher compute cost.

## Hey Jarvis model

No custom wake-word training is needed. When you first opt in, Mia downloads openWakeWord's existing Hey Jarvis ONNX model and two shared feature models into `data/wakeword/assets`. This first activation needs an internet connection; later detection runs locally. Microphone audio is not uploaded or saved, and listening stays off until you explicitly start it in the window. The tray tooltip reports whether the microphone is active or paused.

Wake-word detection needs `openwakeword`, installed by `pip install -r requirements.txt`. Microphone audio is held in memory for detection and command capture and is not saved as a recording.

## Troubleshooting

- Check the selected microphone in KDE System Settings → Audio → Recording.
- Check input devices with `python -c "import sounddevice as sd; print(sd.query_devices())"`.
- If PortAudio headers are missing during installation, install `portaudio-devel` and retry pip.
- Keep the button held while speaking; releasing ends capture and starts transcription.

## Current limitations

Push-to-talk and wake-word activation are window-level controls, not global KDE shortcuts. Global activation is a separate Wayland-aware integration task. Speech output is not included yet.
