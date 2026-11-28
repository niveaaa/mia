"""Interactive Rich and Prompt Toolkit terminal interface."""

from __future__ import annotations

import shlex

from prompt_toolkit import PromptSession
from rich import box
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm
from rich.table import Table

from config import (
    ALLOWED_FILESYSTEM_ROOTS, CLOUD_INCLUDE_HISTORY, CONFIG_PATH, GEMINI_API_KEY,
    GEMINI_MODEL, HISTORY_CONTEXT_TURNS, LLM_PROVIDER, MODEL, OPENAI_API_KEY,
    OPENAI_MODEL,
)
from core.agent import Agent
from providers.manager import PROVIDERS


class TerminalApp:
    def __init__(self, console: Console | None = None, agent: Agent | None = None):
        self.console = console or Console()
        self.agent = agent or Agent()
        self.provider = LLM_PROVIDER
        self.model_override: str | None = None
        self.session = PromptSession()

    @property
    def model(self) -> str:
        if self.model_override:
            return self.model_override
        return {"ollama": MODEL, "gemini": GEMINI_MODEL, "openai": OPENAI_MODEL}[self.provider]

    def print_banner(self) -> None:
        self.console.print(Panel.fit(
            "[bold cyan]MIA[/bold cyan]\nNatural-language assistant for Fedora Linux",
            border_style="cyan",
        ))
        self.console.print(f"Provider: [bold]{self.provider}[/bold] · Model: [bold]{self.model}[/bold]")
        self.console.print("Type /help for commands, /exit to quit. No shell commands are exposed to the model.\n")

    def run(self) -> int:
        self.print_banner()
        while True:
            try:
                user_text = self.session.prompt("You > ").strip()
            except (EOFError, KeyboardInterrupt):
                self.console.print("\nMIA > Session ended.")
                return 0
            if not user_text:
                continue
            if user_text.startswith("/"):
                if not self.handle_command(user_text):
                    return 0
                continue
            self.respond(user_text)

    def run_once(self, prompt: str) -> int:
        self.respond(prompt)
        return 0

    def respond(self, prompt: str) -> None:
        self.console.print(f"\n[bold green]You >[/bold green] {prompt}")
        try:
            with self.console.status("MIA is thinking…", spinner="dots"):
                answer = self.agent.ask(
                    prompt,
                    confirm_tool=self.confirm_tool,
                    provider=self.provider,
                    model=self.model_override,
                )
            self.console.print(Panel(Markdown(answer), title="MIA", border_style="cyan"))
        except KeyboardInterrupt:
            self.console.print("\n[yellow]Request interrupted. Any action awaiting approval was cancelled.[/yellow]")
        except Exception as exc:
            self.console.print(f"[bold red]MIA could not complete that request:[/bold red] {exc}")
        self.console.print()

    def confirm_tool(self, name: str, arguments: dict, level) -> bool:
        level_name = getattr(level, "value", str(level)).upper()
        self.console.print(Panel(
            self._action_summary(name, arguments),
            title=f"{level_name} permission required",
            border_style="red" if level_name == "SENSITIVE" else "yellow",
        ))
        return Confirm.ask("Proceed with this action?", default=False, console=self.console)

    @staticmethod
    def _action_summary(name: str, arguments: dict) -> str:
        lines = [f"Action: {name}"]
        for key, value in arguments.items():
            if key == "content":
                lines.extend([f"{key}: ({len(value)} characters)", "```", value, "```"])
            elif key in {"old_text", "new_text"}:
                lines.extend([f"{key}:", "```", str(value), "```"])
            else:
                lines.append(f"{key}: {value}")
        if name == "delete_file":
            lines.append("[bold red]This permanently deletes the file; it cannot be undone.[/bold red]")
        return "\n".join(lines)

    def handle_command(self, line: str) -> bool:
        try:
            parts = shlex.split(line)
        except ValueError as exc:
            self.console.print(f"[red]Invalid command syntax: {exc}[/red]")
            return True
        command, args = parts[0].lower(), parts[1:]
        if command in {"/exit", "/quit"}:
            return False
        if command == "/help":
            self.show_help()
        elif command == "/provider":
            self.set_provider(args)
        elif command == "/model":
            self.set_model(args)
        elif command == "/config":
            self.show_config()
        elif command == "/history":
            self.show_history()
        elif command == "/memory":
            self.show_memory()
        elif command == "/clear":
            self.clear_history()
        else:
            self.console.print(f"Unknown command '{command}'. Type /help for available commands.")
        return True

    def show_help(self) -> None:
        table = Table(box=box.SIMPLE, title="MIA commands")
        table.add_column("Command", style="cyan")
        table.add_column("Description")
        for command, description in (
            ("/help", "Show commands"),
            ("/exit", "Quit MIA"),
            ("/clear", "Clear saved conversation and tool history"),
            ("/history", "Show recent conversation turns"),
            ("/memory", "Show recent tool actions"),
            ("/model [name]", "Show or change the model for this session"),
            ("/provider [name]", "Show or change provider: ollama, gemini, openai"),
            ("/config", "Show configuration path and non-secret settings"),
        ):
            table.add_row(command, description)
        self.console.print(table)

    def set_provider(self, args: list[str]) -> None:
        if not args:
            self.console.print(f"Provider: {self.provider} · Model: {self.model}")
            return
        candidate = args[0].lower()
        if candidate not in PROVIDERS or len(args) != 1:
            self.console.print(f"Choose one provider: {', '.join(PROVIDERS)}")
            return
        self.provider = candidate
        self.model_override = None
        self.console.print(f"Using {self.provider} · {self.model} for this session.")

    def set_model(self, args: list[str]) -> None:
        if not args:
            self.console.print(f"Model: {self.model}")
            return
        if len(args) != 1:
            self.console.print("Usage: /model [model-name]")
            return
        self.model_override = args[0]
        self.console.print(f"Using {self.model} for this session.")

    def show_config(self) -> None:
        self.console.print(f"Configuration: {CONFIG_PATH}")
        self.console.print(f"Provider: {self.provider} · Model: {self.model}")
        self.console.print(f"Context turns: {HISTORY_CONTEXT_TURNS}")
        self.console.print("Filesystem roots:")
        for root in ALLOWED_FILESYSTEM_ROOTS:
            self.console.print(f"  • {root}")
        self.console.print("Cloud conversation history: " + ("enabled" if CLOUD_INCLUDE_HISTORY else "disabled"))
        self.console.print("API keys: GEMINI_API_KEY=" + ("configured" if GEMINI_API_KEY else "not set"))
        self.console.print("          OPENAI_API_KEY=" + ("configured" if OPENAI_API_KEY else "not set"))

    def show_history(self) -> None:
        rows = self.agent.memory.history(20)
        if not rows:
            self.console.print("No conversation history yet.")
            return
        table = Table(box=box.SIMPLE, title="Recent conversation")
        table.add_column("Time", style="dim", no_wrap=True)
        table.add_column("You")
        table.add_column("MIA")
        for user_text, assistant_text, created_at in rows:
            table.add_row(created_at, user_text, assistant_text)
        self.console.print(table)

    def show_memory(self) -> None:
        rows = self.agent.memory.recent_tool_events(20)
        if not rows:
            self.console.print("No tool actions recorded yet.")
            return
        table = Table(box=box.SIMPLE, title="Recent tool actions")
        table.add_column("Time", style="dim", no_wrap=True)
        table.add_column("Tool")
        table.add_column("Result")
        table.add_column("Summary")
        for name, ok, summary, created_at in rows:
            table.add_row(created_at, name, "ok" if ok else "failed", summary)
        self.console.print(table)

    def clear_history(self) -> None:
        if Confirm.ask("Delete saved conversation and tool history?", default=False, console=self.console):
            self.agent.memory.clear()
            self.console.clear()
            self.console.print("Saved history cleared.")
