"""
Webhook / API channel – exposes a FastAPI server for external integrations.

This module migrated from paperexplorer.channels.webhook and was updated to import
from `paperexplorer.channels.base` and `paperexplorer.pipeline`.
"""

from __future__ import annotations

import logging

from paperexplorer.channels.base import BaseChannel, ChannelMessage

logger = logging.getLogger(__name__)


class WebhookChannel(BaseChannel):
    """
    REST API channel powered by FastAPI.
    """

    name = "webhook"

    def __init__(self):
        self._incoming_queue: list[ChannelMessage] = []
        self._app = None

    def get_app(self):
        """Lazily create the FastAPI app."""
        if self._app is None:
            self._app = self._create_app()
        return self._app

    def _create_app(self):
        from fastapi import FastAPI
        from pydantic import BaseModel

        app = FastAPI(title="PaperExplorer API", version="0.1.0")

        class MessageRequest(BaseModel):
            text: str
            sender: str = "api_user"
            channel: str = "webhook"
            attachments: list[str] = []

        class MessageResponse(BaseModel):
            status: str = "ok"
            reply: str = ""

        @app.post("/api/v1/message", response_model=MessageResponse)
        async def handle_message(req: MessageRequest):
            """Receive a message from any external platform."""
            msg = ChannelMessage(
                text=req.text,
                sender=req.sender,
                channel=req.channel,
                attachments=req.attachments,
            )
            self._incoming_queue.append(msg)
            # Process inline (simple mode) – in production, use a task queue
            from paperexplorer.pipeline import process_input

            result = await process_input(msg.text)
            return MessageResponse(reply=result)

        @app.get("/api/v1/health")
        async def health():
            return {"status": "healthy", "service": "paperexplorer"}

        return app

    async def send(self, message: str, **kwargs) -> None:
        """In webhook mode, responses are sent via HTTP response."""
        logger.info("[Webhook] Response: %s...", message[:100])

    async def receive(self) -> ChannelMessage:
        """Not used in webhook mode – messages come via HTTP POST."""
        raise NotImplementedError("WebhookChannel uses HTTP, not polling.")

    def run_server(self, host: str = "0.0.0.0", port: int = 8000):
        """Start the FastAPI server."""
        import uvicorn

        uvicorn.run(self.get_app(), host=host, port=port)
