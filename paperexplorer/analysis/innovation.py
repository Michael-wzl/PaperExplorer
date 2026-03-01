"""
Innovation Idea Generator – daily generation of novel research ideas.
"""

from __future__ import annotations

import logging

from paperexplorer.analysis.prompts import INNOVATION_PROMPT, INNOVATION_SYSTEM
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.llm import get_llm

logger = logging.getLogger(__name__)


class InnovationIdeaGenerator:
    """Generate N creative, feasible research paper ideas per day."""

    def __init__(self, language: str | None = None):
        self.llm = get_llm()
        self.language = language or get_settings().output.language

    async def generate(
        self,
        recent_papers: list[FetchResult],
        count: int | None = None,
    ) -> str:
        """Generate `count` innovative paper ideas based on recent trends."""
        count = count or get_settings().daily_push.count

        trends = self._build_trend_summary(recent_papers)

        system = INNOVATION_SYSTEM.format(language=self.language)
        prompt = INNOVATION_PROMPT.format(count=count, recent_trends=trends)

        logger.info("Generating %d innovation ideas...", count)
        return await self.llm.ask(prompt, system=system)

    @staticmethod
    def _build_trend_summary(papers: list[FetchResult]) -> str:
        parts: list[str] = []
        for i, p in enumerate(papers, 1):
            abstract = p.abstract or (p.full_text[:300] + "..." if p.full_text else "No content")
            parts.append(
                f"{i}. **{p.title}**\n"
                f"   {abstract[:300]}\n"
                f"   Tags: {', '.join(p.tags) if p.tags else 'N/A'}"
            )
        return "\n".join(parts)
