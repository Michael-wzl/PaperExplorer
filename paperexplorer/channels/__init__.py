"""Channels package for PaperExplorer.

Re-implements messaging channels (CLI, webhook) migrated from paperexplorer.channels.
"""
from .base import BaseChannel, ChannelMessage
from .cli_channel import CLIChannel
from .webhook import WebhookChannel

__all__ = ["BaseChannel", "ChannelMessage", "CLIChannel", "WebhookChannel"]
