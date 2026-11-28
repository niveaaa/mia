# Mia — Fedora KDE AI Desktop Assistant

A local-first Python desktop agent prototype. Current milestone: v0.3 reliability, safety, and opt-in local wake-word activation, built on the system tray UI, Ollama tool calling, SQLite conversation history, desktop tools, and local speech recognition.

## Requirements
- Fedora KDE (Wayland or X11)
- Python 3.13 (use the project's existing Python 3.13 virtual environment)
- Ollama installed and running
- A pulled Ollama model (default: `qwen3.5:4b`)
- Microphone input for voice mode
- An internet connection the first time you enable hands-free listening (to download the Hey Jarvis model)

## Install

```bash
sudo dnf install -y python3 python3-pip python3-virtualenv portaudio portaudio-devel
cd nova
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen3.5:4b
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

The first voice use downloads the `base.en` faster-whisper model. Speech recognition then runs locally and Mia reuses the loaded model until exit. Set `NOVA_WHISPER_MODEL=small.en` before launch to use a larger English model. Push-to-talk recordings are limited to 90 seconds.

## Voice input
- Window-level push-to-talk using the microphone button.
- Local speech recognition with faster-whisper.
- English-only model (`base.en`) for this milestone.
- The recognised transcript is sent through the existing agent and tool registry.
- Optional **Start hands-free listening** keeps the microphone active for local “Hey Jarvis” detection, then captures and transcribes one command.

Hands-free listening is opt-in and the microphone pauses while Mia handles a command. On first activation, Mia downloads the openWakeWord Hey Jarvis model and shared feature assets into `data/wakeword/assets`; no custom training is needed. Global KDE hotkeys and speech output remain future work.

## Safety
- No arbitrary shell execution is exposed to the model.
- Application launching is allowlisted.
- Opening an application, changing volume, and opening a website require confirmation in Mia.
- Website opening accepts HTTP(S) URLs; localhost, `.local` domains, private IP literals, and URLs with embedded credentials are rejected.
- Volume is range-checked.
- File deletion, package installation, sudo, and arbitrary command execution are intentionally not implemented.

## Conversation history
- Conversation text is stored locally in `data/nova.db`.
- Mia keeps at most the latest 500 turns and includes up to 12 recent turns in a request to the local Ollama service.
- Use **Clear saved history…** in the chat window to delete stored turns; Mia asks for confirmation and clears the visible chat too.

## Roadmap
1. v0.3 reliability and safety: bounded voice capture, reusable transcription model, tool validation and approvals, bounded/clearable history, and opt-in wake-word activation (current).
2. Global KDE shortcut using a Wayland-compatible desktop integration.
3. Speech output with interruptible playback.
4. KDE integration through D-Bus/KWin capabilities where available, with Wayland-aware fallbacks.
5. User-approved persistent preferences and task context.
