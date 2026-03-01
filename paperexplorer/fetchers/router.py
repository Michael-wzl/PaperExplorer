"""
Smart router – determine the right fetcher(s) based on user input.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

from paperexplorer.fetchers.base import FetchResult
from paperexplorer.fetchers.document import DocumentParser
from paperexplorer.fetchers.web import WebFetcher
from paperexplorer.fetchers.arxiv_fetcher import ArxivFetcher
from paperexplorer.fetchers.huggingface_fetcher import HuggingFaceFetcher

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"^https?://", re.IGNORECASE)


async def fetch(source: str) -> list[FetchResult]:
    """
    Smart dispatch – detect what the user gave us and call the right fetcher.

    Accepts:
      - A local file path (.pdf, .docx, …)
      - A URL
      - An arXiv ID (e.g. "2301.07041")
      - "new" / "latest" → latest papers from arXiv + HuggingFace
    """
    source = source.strip()

    # 1) "new" keyword
    if source.lower() in ("new", "latest"):
        return await fetch_new()

    # 2) URL
    if _URL_RE.match(source):
        if "arxiv.org" in source:
            fetcher = ArxivFetcher()
            # Try to extract arXiv ID
            match = re.search(r"(\d{4}\.\d{4,5})", source)
            if match:
                return await fetcher.search(match.group(1), max_results=1)
        return await WebFetcher().fetch(source)

    # 3) arXiv ID pattern
    if re.match(r"^\d{4}\.\d{4,5}(v\d+)?$", source):
        return await ArxivFetcher().search(source, max_results=1)

    # 4) Local file
    path = Path(source).expanduser()
    if path.exists() and path.is_file():
        return await DocumentParser().fetch(str(path))

    # 5) Directory – parse all supported files
    if path.exists() and path.is_dir():
        parser = DocumentParser()
        results: list[FetchResult] = []
        for ext in DocumentParser.SUPPORTED_EXTENSIONS:
            for f in path.glob(f"*{ext}"):
                try:
                    results.extend(await parser.fetch(str(f)))
                except Exception as e:
                    logger.warning("Failed to parse %s: %s", f, e)
        return results

    # 6) Treat as search query
    logger.info("Treating input as search query: %s", source)
    arxiv_results = await ArxivFetcher().search(source)
    return arxiv_results


async def fetch_new(max_results: int = 20) -> list[FetchResult]:
    """Fetch the latest papers from multiple sources."""
    results: list[FetchResult] = []

    try:
        arxiv_papers = await ArxivFetcher().fetch_latest(max_per_category=3)
        results.extend(arxiv_papers)
    except Exception as e:
        logger.error("ArXiv fetch failed: %s", e)

    try:
        hf_papers = await HuggingFaceFetcher().fetch_daily(limit=10)
        results.extend(hf_papers)
    except Exception as e:
        logger.error("HuggingFace fetch failed: %s", e)

    # De-duplicate by title similarity
    seen_titles: set[str] = set()
    unique: list[FetchResult] = []
    for r in results:
        key = r.title.lower().strip()[:60]
        if key not in seen_titles:
            seen_titles.add(key)
            unique.append(r)
    return unique[:max_results]
