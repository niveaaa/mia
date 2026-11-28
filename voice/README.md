# Mia voice input (v0.3)

This milestone adds local English push-to-talk transcription.

- Hold **Hold to talk** while speaking.
- Release to stop recording and transcribe.
- Transcription runs locally through faster-whisper (`base.en` by default).
- The recognised text is passed to the same Mia agent used by typed messages.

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

## Troubleshooting

- Check the selected microphone in KDE System Settings → Audio → Recording.
- Check input devices with `python -c "import sounddevice as sd; print(sd.query_devices())"`.
- If PortAudio headers are missing during installation, install `portaudio-devel` and retry pip.
- Keep the button held while speaking; releasing ends capture and starts transcription.

## Current limitations

This is window-level push-to-talk, not yet a global KDE shortcut. Global activation is a separate Wayland-aware integration task. Wake-word detection and speech output are also not included yet.
