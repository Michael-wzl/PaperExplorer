"""
Paper Summarizer – deep, structured analysis of individual papers.
"""

from __future__ import annotations

import logging

from paperexplorer.analysis.prompts import SUMMARIZE_PAPER, SUMMARIZE_SYSTEM
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.llm import get_llm

logger = logging.getLogger(__name__)


class PaperSummarizer:
    """Generate comprehensive summaries using LLM."""

    def __init__(self, language: str | None = None):
        self.llm = get_llm()
        self.language = language or get_settings().output.language

    async def summarize(self, paper: FetchResult) -> str:
        """Return a structured markdown summary of a single paper."""
        content = paper.full_text or paper.abstract
        if not content:
            return f"⚠️ No content available for: {paper.title}"

        # Truncate if too long (avoid token overflow)
        max_chars = 60_000
        if len(content) > max_chars:
            content = content[:max_chars] + "\n\n[... content truncated ...]"

        system = SUMMARIZE_SYSTEM.format(language=self.language)
        prompt = SUMMARIZE_PAPER.format(
            title=paper.title,
            authors=", ".join(paper.authors) if paper.authors else "Unknown",
            published=paper.published.strftime("%Y-%m-%d") if paper.published else "Unknown",
            content=content,
        )

        logger.info("Summarizing: %s", paper.title)
        return await self.llm.ask(prompt, system=system)

    async def summarize_batch(self, papers: list[FetchResult]) -> list[tuple[FetchResult, str]]:
        """Summarize multiple papers, returning (paper, summary) pairs."""
        results: list[tuple[FetchResult, str]] = []
        for paper in papers:
            try:
                summary = await self.summarize(paper)
                results.append((paper, summary))
            except Exception as e:
                logger.error("Failed to summarize '%s': %s", paper.title, e)
                results.append((paper, f"❌ Error: {e}"))
        return results
