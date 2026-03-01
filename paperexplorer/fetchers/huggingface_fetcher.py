"""
HuggingFace Daily Papers fetcher.
"""

from __future__ import annotations

import logging
from datetime import datetime

import httpx

from paperexplorer.fetchers.base import BaseFetcher, FetchResult, SourceType

logger = logging.getLogger(__name__)

HF_DAILY_PAPERS_API = "https://huggingface.co/api/daily_papers"
HF_PAPERS_URL = "https://huggingface.co/papers"


class HuggingFaceFetcher(BaseFetcher):
    """Fetch trending / daily papers from Hugging Face."""

    async def fetch(self, source: str) -> list[FetchResult]:
        """
        *source* can be:
          - "new" / "latest" / "" → daily papers
          - A search query
        """
        if not source or source.lower() in ("new", "latest"):
            return await self.fetch_daily()
        return await self.search(source)

    async def fetch_daily(self, limit: int = 20) -> list[FetchResult]:
        """Get today's daily papers from HuggingFace."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(HF_DAILY_PAPERS_API)
            resp.raise_for_status()
            data = resp.json()

        results: list[FetchResult] = []
        for item in data[:limit]:
            paper = item.get("paper", item)
            results.append(
                FetchResult(
                    title=paper.get("title", "Untitled"),
                    authors=[a.get("name", "") for a in paper.get("authors", [])],
                    abstract=paper.get("summary", ""),
                    source=f"{HF_PAPERS_URL}/{paper.get('id', '')}",
                    source_type=SourceType.HUGGINGFACE,
                    published=self._parse_date(paper.get("publishedAt")),
                    tags=paper.get("tags", []),
                    metadata={
                        "hf_id": paper.get("id", ""),
                        "upvotes": item.get("paper", {}).get("upvotes", 0),
                    },
                )
            )
        return results

    async def search(self, query: str, limit: int = 10) -> list[FetchResult]:
        """Search HuggingFace papers API."""
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(
                "https://huggingface.co/api/papers",
                params={"query": query, "limit": limit},
            )
            if resp.status_code != 200:
                logger.warning("HF search returned %s, falling back to daily", resp.status_code)
                return await self.fetch_daily(limit)
            data = resp.json()

        results: list[FetchResult] = []
        for paper in data[:limit]:
            results.append(
                FetchResult(
                    title=paper.get("title", "Untitled"),
                    authors=[a.get("name", "") for a in paper.get("authors", [])],
                    abstract=paper.get("summary", ""),
                    source=f"{HF_PAPERS_URL}/{paper.get('id', '')}",
                    source_type=SourceType.HUGGINGFACE,
                    published=self._parse_date(paper.get("publishedAt")),
                    metadata={"hf_id": paper.get("id", "")},
                )
            )
        return results

    @staticmethod
    def _parse_date(date_str: str | None) -> datetime | None:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        except Exception:
            return None
