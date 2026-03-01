"""
Abstract channel interface – all messaging platforms implement this.

This module migrated from paperexplorer.channels.base and provides a common
ChannelMessage dataclass and BaseChannel ABC for CLI/Webhook/etc.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class ChannelMessage:
    """Unified message representation across all channels."""

    text: str
    sender: str = "user"
    channel: str = "cli"
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: dict = field(default_factory=dict)
    attachments: list[str] = field(default_factory=list)  # file paths or URLs


class BaseChannel(abc.ABC):
    """
    Abstract channel interface.

    To add a new platform (WhatsApp, QQ, X, etc.), subclass this and implement:
      - send()
      - receive()  (or run a webhook listener)
    """

    name: str = "base"

    @abc.abstractmethod
    async def send(self, message: str, **kwargs) -> None:
        """Send a message through this channel."""
        ...

    @abc.abstractmethod
    async def receive(self) -> ChannelMessage:
        """Block until a user message arrives and return it."""
        ...

    async def send_file(self, path: str, caption: str = "", **kwargs) -> None:
        """Send a file through this channel (optional override)."""
        await self.send(f"📎 File: {path}\n{caption}", **kwargs)
