"""
ArXiv fetcher – search / fetch latest papers from arXiv.
"""

from __future__ import annotations

import logging
from datetime import datetime

import arxiv

from paperexplorer.fetchers.base import BaseFetcher, FetchResult, SourceType

logger = logging.getLogger(__name__)

# Default categories for "new" papers
DEFAULT_CATEGORIES = [
    "cs.AI",
    "cs.LG",
    "cs.CL",
    "cs.CV",
    "cs.CR",
    "cs.SE",
]


class ArxivFetcher(BaseFetcher):
    """Fetch papers from arXiv via the official API."""

    async def fetch(self, source: str) -> list[FetchResult]:
        """
        *source* can be:
          - An arXiv ID (e.g. "2301.07041")
          - A search query (e.g. "large language model safety")
          - Empty string → latest papers in default categories
        """
        if not source or source.lower() in ("new", "latest"):
            return await self.fetch_latest()
        return await self.search(source)

    async def search(self, query: str, max_results: int = 10) -> list[FetchResult]:
        """Search arXiv by keyword / query."""
        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_results,
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
        results: list[FetchResult] = []
        for paper in client.results(search):
            results.append(self._to_result(paper))
        return results

    async def fetch_latest(
        self,
        categories: list[str] | None = None,
        max_per_category: int = 5,
    ) -> list[FetchResult]:
        """Fetch the newest papers across CS/AI categories."""
        cats = categories or DEFAULT_CATEGORIES
        query = " OR ".join(f"cat:{c}" for c in cats)
        client = arxiv.Client()
        search = arxiv.Search(
            query=query,
            max_results=max_per_category * len(cats),
            sort_by=arxiv.SortCriterion.SubmittedDate,
            sort_order=arxiv.SortOrder.Descending,
        )
        results: list[FetchResult] = []
        seen_ids: set[str] = set()
        for paper in client.results(search):
            if paper.entry_id not in seen_ids:
                seen_ids.add(paper.entry_id)
                results.append(self._to_result(paper))
        return results

    @staticmethod
    def _to_result(paper) -> FetchResult:
        # categories returned by various arxiv library versions may be
        # either objects with a `.term` attribute or plain strings. Be robust.
        raw_cats = getattr(paper, "categories", []) or []
        tags: list[str] = []
        for t in raw_cats:
            if isinstance(t, str):
                tags.append(t)
            else:
                tags.append(getattr(t, "term", str(t)))

        return FetchResult(
            title=paper.title,
            authors=[a.name for a in paper.authors],
            abstract=paper.summary,
            source=paper.entry_id,
            source_type=SourceType.ARXIV,
            published=paper.published,
            tags=tags,
            metadata={
                "arxiv_id": paper.entry_id,
                "pdf_url": paper.pdf_url,
                "comment": getattr(paper, "comment", ""),
            },
        )
