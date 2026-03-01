"""
CLI channel – interactive terminal interface using Rich.
"""

from __future__ import annotations

from rich.console import Console
from rich.markdown import Markdown
from rich.prompt import Prompt

from paperexplorer.channels.base import BaseChannel, ChannelMessage


class CLIChannel(BaseChannel):
    """Rich terminal interface."""

    name = "cli"

    def __init__(self):
        self.console = Console()

    async def send(self, message: str, **kwargs) -> None:
        """Print markdown-formatted message to terminal."""
        self.console.print()
        self.console.print(Markdown(message))
        self.console.print()

    async def receive(self) -> ChannelMessage:
        """Read user input from terminal."""
        text = Prompt.ask("[bold cyan]🔬 PaperExplorer[/bold cyan]")
        return ChannelMessage(text=text, channel="cli")

    async def send_file(self, path: str, caption: str = "", **kwargs) -> None:
        self.console.print(f"\n📎 [link=file://{path}]{path}[/link]")
        if caption:
            self.console.print(f"   {caption}")
