# MIA — Fedora Linux terminal assistant

MIA is a natural-language terminal assistant for Fedora Linux. It uses Ollama by default, supports optional Gemini and OpenAI APIs, and can run validated local tools with explicit permission checks.

## Requirements

- Fedora Linux and Python 3.13
- Ollama installed and running for the default local provider
- A pulled Ollama model (default `qwen3.5:4b`)
- API key in `.env` only if you select Gemini or OpenAI

## Install

```bash
# Ensure Python 3.13 and venv support are installed.
cd mia
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
ollama pull qwen3.5:4b
python main.py
```

MIA never asks the model to run arbitrary shell commands. Commands such as `dnf`, `sudo`, and package installation are not exposed as tools in this milestone.

## Providers and configuration

`config.toml` controls provider/model defaults, context length, tool-round limits, and permitted filesystem roots. `/provider` and `/model` switch the current terminal session; edit `config.toml` to change defaults between launches.

Ollama is local and is the default. Gemini and OpenAI are optional cloud providers. Put keys in the root `.env` file, which Git ignores:

```dotenv
GEMINI_API_KEY=your_gemini_key
OPENAI_API_KEY=your_openai_key
```

Cloud providers receive the current request, system instructions, tool schemas, and tool results needed for that request. Prior conversation history is excluded from cloud requests by default. Set `include_history_for_cloud = true` under `[llm]` in `config.toml` only if you want to send up to the configured context turns. Files read by an explicitly requested tool are sent to the selected provider so it can answer that request.

## Commands

- `/help` — list commands
- `/provider [ollama|gemini|openai]` — show or switch provider for this session
- `/model [name]` — show or switch model for this session
- `/config` — show active settings and configured filesystem roots (never prints keys)
- `/history` — show recent conversation turns
- `/memory` — show recent tool execution results
- `/clear` — confirm and clear saved conversation and tool history
- `/exit` — quit

Natural-language requests are the primary input. For example:

```text
Find all PDFs in my Downloads folder
Create a folder called invoices under ~/Documents
Check what's consuming memory
Open Firefox
```

One-shot mode is available for scripts:

```bash
python main.py --prompt "Check my memory usage"
```

## Tools and permissions

Read-only tools can run without confirmation. File creation, edits, moves, copies, renames, app launching, volume changes, and website opening require confirmation. File deletion always requires explicit confirmation and only deletes an individual file. The CLI shows the requested operation before asking.

Filesystem tools are restricted to `allowed_filesystem_roots` in `config.toml`, which defaults to Documents, Downloads, Desktop, and Projects under the user's home directory. Paths are resolved before use; paths escaping those roots are rejected. File creation does not overwrite. Text reads and edits are limited to 1 MiB by default, file copies are limited to 1 GiB, and file edits require the selected old text to occur exactly once. You can adjust roots and limits in `config.toml`.

MIA does not expose arbitrary command execution, `sudo`, DNF, package installation, process killing, or recursive directory deletion. Those are outside this first CLI milestone.

## Data

Conversation history remains in the existing `data/nova.db` SQLite database. The migration keeps the existing conversation table and adds a tool-action table; tool logs omit file contents and full tool output. `/clear` removes both. Keep `.env`, the database, virtual environments, and model files out of Git.

## Legacy voice prototype

The previous PySide6 voice prototype remains in `interface/` and `voice/`, but is not loaded by the CLI and is not installed by the base requirements. Its optional dependencies are listed in `requirements-voice.txt`.
