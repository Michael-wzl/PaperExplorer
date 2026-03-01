"""
Web fetcher – download a paper from any URL and extract text.
"""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import httpx

from paperexplorer.fetchers.base import BaseFetcher, FetchResult, SourceType

logger = logging.getLogger(__name__)


class WebFetcher(BaseFetcher):
    """Fetch a paper by URL – supports direct PDF links and HTML pages."""

    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    async def fetch(self, source: str) -> list[FetchResult]:
        url = source.strip()
        parsed = urlparse(url)

        # ArXiv abstract page → redirect to PDF
        if "arxiv.org" in parsed.netloc and "/abs/" in parsed.path:
            url = url.replace("/abs/", "/pdf/") + ".pdf"

        async with httpx.AsyncClient(timeout=60, follow_redirects=True, headers=self.HEADERS) as client:
            resp = await client.get(url)
            resp.raise_for_status()

        content_type = resp.headers.get("content-type", "")

        if "pdf" in content_type or url.endswith(".pdf"):
            return await self._handle_pdf(resp.content, url)
        else:
            return await self._handle_html(resp.text, url)

    async def _handle_pdf(self, data: bytes, url: str) -> list[FetchResult]:
        """Save PDF to tmp, then delegate to DocumentParser."""
        from paperexplorer.fetchers.document import DocumentParser

        tmp = Path(tempfile.mkdtemp()) / "paper.pdf"
        tmp.write_bytes(data)
        parser = DocumentParser()
        results = await parser.fetch(str(tmp))
        for r in results:
            r.source = url
            r.source_type = SourceType.URL
        return results

    async def _handle_html(self, html: str, url: str) -> list[FetchResult]:
        """Extract main text from HTML page."""
        from bs4 import BeautifulSoup
        from markdownify import markdownify

        soup = BeautifulSoup(html, "lxml")

        # Remove scripts, styles
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        title = soup.title.string if soup.title else url
        body = soup.find("article") or soup.find("main") or soup.body
        text = markdownify(str(body)) if body else soup.get_text(separator="\n")

        return [
            FetchResult(
                title=title or url,
                full_text=text,
                source=url,
                source_type=SourceType.URL,
            )
        ]
