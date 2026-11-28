# NOVA — Fedora KDE AI Desktop Assistant

A local-first Python desktop agent prototype. Current milestone: system-tray UI, Ollama tool calling, SQLite conversation history, and a small safe set of desktop tools.

## Requirements
- Fedora KDE (Wayland or X11)
- Python 3.10+
- Ollama installed and running
- A pulled Ollama model (default: `qwen2.5:3b`)

## Install

```bash
sudo dnf install -y python3 python3-pip python3-virtualenv pipewire-utils
cd nova
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
ollama pull qwen2.5:3b
ollama serve
```

In another terminal, activate the venv and run:

```bash
python main.py
```

If Ollama is already running as a service, don't start a second `ollama serve` instance.

## Try
- `Open Dolphin`
- `Open Konsole`
- `Check my RAM and CPU usage`
- `Set my volume to 30 percent`
- `Open https://www.youtube.com`

## Safety
- No arbitrary shell execution is exposed to the model.
- Application launching is allowlisted.
- Website opening accepts only HTTP(S) URLs.
- Volume is range-checked.
- File deletion, package installation, sudo, and arbitrary command execution are intentionally not implemented.

## Roadmap
1. Voice input: push-to-talk + faster-whisper + VAD.
2. Wake word: openWakeWord, with a clear microphone-active indicator.
3. Speech output: Piper, interruptible playback.
4. KDE integration: D-Bus/KWin capabilities where available, with Wayland-aware fallbacks.
5. Permissions UI and confirmation workflow for consequential actions.
6. Better memory: user-approved persistent preferences and task context.

## Notes
The tray icon uses the current desktop icon theme. If the tray icon is missing, install/enable the KDE system tray widget and check that the app is allowed to show tray icons.
