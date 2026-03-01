"""
Scheduler – periodic tasks (daily innovation ideas, etc.)

Migrated from paperexplorer.scheduler and updated to import from paperexplorer.*
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime

from paperexplorer.config import get_settings

logger = logging.getLogger(__name__)


class Scheduler:
    """APScheduler-based task scheduler."""

    def __init__(self):
        self._scheduler = None

    def _get_scheduler(self):
        if self._scheduler is None:
            from apscheduler.schedulers.asyncio import AsyncIOScheduler

            self._scheduler = AsyncIOScheduler()
        return self._scheduler

    def setup(self):
        """Register all scheduled tasks."""
        settings = get_settings()

        if settings.daily_push.enabled:
            hour, minute = map(int, settings.daily_push.time.split(":"))
            scheduler = self._get_scheduler()

            scheduler.add_job(
                self._daily_innovation_job,
                "cron",
                hour=hour,
                minute=minute,
                id="daily_innovation",
                replace_existing=True,
            )
            logger.info("Scheduled daily innovation push at %02d:%02d", hour, minute)

    async def _daily_innovation_job(self):
        """Daily job: generate innovation ideas."""
        from paperexplorer.pipeline import generate_daily_ideas

        logger.info("Running daily innovation job...")
        try:
            await generate_daily_ideas()
            logger.info("Daily innovation ideas generated successfully.")
        except Exception as e:
            logger.error("Daily innovation job failed: %s", e)

    def start(self):
        """Start the scheduler (non-blocking)."""
        scheduler = self._get_scheduler()
        self.setup()
        scheduler.start()
        logger.info("Scheduler started.")

    def stop(self):
        """Stop the scheduler."""
        if self._scheduler and self._scheduler.running:
            self._scheduler.shutdown()
            logger.info("Scheduler stopped.")
