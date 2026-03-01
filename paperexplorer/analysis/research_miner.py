"""
Research Opportunity Miner – find gaps, cross-disciplinary breakthroughs.
"""

from __future__ import annotations

import logging

from paperexplorer.analysis.prompts import RESEARCH_MINING_PROMPT, RESEARCH_MINING_SYSTEM
from paperexplorer.config import get_settings
from paperexplorer.fetchers.base import FetchResult
from paperexplorer.llm import get_llm

logger = logging.getLogger(__name__)


class ResearchOpportunityMiner:
    """Identify research gaps and potential breakthrough directions."""

    def __init__(self, language: str | None = None):
        self.llm = get_llm()
        self.language = language or get_settings().output.language

    async def mine(self, papers: list[FetchResult]) -> str:
        """Analyze papers and produce a research opportunity report."""
        papers_summary = self._build_papers_summary(papers)

        system = RESEARCH_MINING_SYSTEM.format(language=self.language)
        prompt = RESEARCH_MINING_PROMPT.format(papers_summary=papers_summary)

        logger.info("Mining research opportunities from %d papers...", len(papers))
        return await self.llm.ask(prompt, system=system)

    @staticmethod
    def _build_papers_summary(papers: list[FetchResult]) -> str:
        """Build a concise multi-paper summary for the prompt."""
        parts: list[str] = []
        for i, p in enumerate(papers, 1):
            abstract = p.abstract or (p.full_text[:500] + "..." if p.full_text else "No content")
            parts.append(
                f"### Paper {i}: {p.title}\n"
                f"- **Authors**: {', '.join(p.authors) if p.authors else 'Unknown'}\n"
                f"- **Abstract**: {abstract}\n"
                f"- **Tags**: {', '.join(p.tags) if p.tags else 'N/A'}\n"
            )
        return "\n".join(parts)
