# Mia — Fedora KDE AI Desktop Assistant

A local-first Python desktop agent prototype. Current milestone: system-tray UI, Ollama tool calling, SQLite conversation history, basic desktop tools, and local English push-to-talk speech recognition.

## Requirements
- Fedora KDE (Wayland or X11)
- Python 3.10+
- Ollama installed and running
- A pulled Ollama model (default: `qwen2.5:3b`)
- Microphone input for voice mode

## Install

```bash
sudo dnf install -y python3 python3-pip python3-virtualenv portaudio portaudio-devel
cd nova
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama pull qwen2.5:3b
```

If Ollama is already running as a service, don't start a second `ollama serve` instance.

Run Mia:

```bash
python main.py
```

## Try
- Type: `Open Dolphin`
- Type: `Check my RAM and CPU usage`
- Hold **Hold to talk**, say: `Open Konsole`, then release.
- Hold **Hold to talk**, say: `Open YouTube`, then release.

The first voice use downloads the `base.en` faster-whisper model. Speech recognition then runs locally. Set `NOVA_WHISPER_MODEL=small.en` to use a larger English model.

## Voice input
- Window-level push-to-talk using the microphone button.
- Local speech recognition with faster-whisper.
- English-only model (`base.en`) for this milestone.
- The recognised transcript is sent through the existing agent and tool registry.

This version does not yet include a global KDE hotkey, wake-word detection, or speech output. Those are subsequent milestones.

## Safety
- No arbitrary shell execution is exposed to the model.
- Application launching is allowlisted.
- Website opening accepts only HTTP(S) URLs.
- Volume is range-checked.
- File deletion, package installation, sudo, and arbitrary command execution are intentionally not implemented.

## Roadmap
1. Window-level push-to-talk + faster-whisper (current).
2. Global KDE shortcut using a Wayland-compatible desktop integration.
3. Wake word: openWakeWord, with a clear microphone-active indicator.
4. Speech output: Piper, interruptible playback.
5. KDE integration: D-Bus/KWin capabilities where available, with Wayland-aware fallbacks.
6. Permission UI and confirmation workflow for consequential actions.
7. Better memory: user-approved persistent preferences and task context.
