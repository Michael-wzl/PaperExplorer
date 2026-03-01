"""
Tests for fetcher router and document parser.
"""

import pytest
from pathlib import Path

from paperexplorer.fetchers.base import FetchResult, SourceType
from paperexplorer.fetchers.router import _URL_RE


class TestURLPattern:
    def test_http_url(self):
        assert _URL_RE.match("http://example.com")

    def test_https_url(self):
        assert _URL_RE.match("https://arxiv.org/abs/2301.07041")

    def test_not_url(self):
        assert not _URL_RE.match("paper.pdf")
        assert not _URL_RE.match("2301.07041")
        assert not _URL_RE.match("new")


class TestFetchResult:
    def test_short_id(self):
        r = FetchResult(title="Attention Is All You Need")
        assert r.short_id == "Attention_Is_All_You_Need"

    def test_short_id_special_chars(self):
        r = FetchResult(title="LLM-based: A Survey (2024)")
        sid = r.short_id
        assert "/" not in sid
        assert ":" not in sid

    def test_short_id_truncation(self):
        r = FetchResult(title="A" * 200)
        assert len(r.short_id) <= 80


class TestDocumentParser:
    def test_supported_extensions(self):
        from paperexplorer.fetchers.document import DocumentParser

        parser = DocumentParser()
        assert ".pdf" in parser.SUPPORTED_EXTENSIONS
        assert ".docx" in parser.SUPPORTED_EXTENSIONS
        assert ".pptx" in parser.SUPPORTED_EXTENSIONS
        assert ".txt" in parser.SUPPORTED_EXTENSIONS
        assert ".md" in parser.SUPPORTED_EXTENSIONS

    @pytest.mark.asyncio
    async def test_parse_txt_file(self, tmp_path):
        # Create a temporary text file
        test_file = tmp_path / "test_paper.txt"
        test_file.write_text("This is a test paper content.")

        from paperexplorer.fetchers.document import DocumentParser

        parser = DocumentParser()
        results = await parser.fetch(str(test_file))

        assert len(results) == 1
        assert results[0].title == "test_paper"
        assert "test paper content" in results[0].full_text
        assert results[0].source_type == SourceType.FILE

    @pytest.mark.asyncio
    async def test_file_not_found(self):
        from paperexplorer.fetchers.document import DocumentParser

        parser = DocumentParser()
        with pytest.raises(FileNotFoundError):
            await parser.fetch("/nonexistent/file.pdf")

    @pytest.mark.asyncio
    async def test_unsupported_extension(self, tmp_path):
        test_file = tmp_path / "test.xyz"
        test_file.write_text("content")

        from paperexplorer.fetchers.document import DocumentParser

        parser = DocumentParser()
        with pytest.raises(ValueError, match="Unsupported"):
            await parser.fetch(str(test_file))


def test_arxiv_categories_string_handling():
    """Ensure arXiv fetcher handles categories as plain strings or objects with .term."""
    from types import SimpleNamespace
    from datetime import datetime
    from paperexplorer.fetchers.arxiv_fetcher import ArxivFetcher

    fake_paper = SimpleNamespace(
        title="Test Paper",
        authors=[SimpleNamespace(name="Alice")],
        summary="Abstract",
        entry_id="http://arxiv.org/abs/1234.5678v1",
        published=datetime.utcnow(),
        categories=["cs.AI", "cs.LG"],
        pdf_url="https://arxiv.org/pdf/1234.5678v1",
        comment=None,
    )

    res = ArxivFetcher._to_result(fake_paper)
    assert "cs.AI" in res.tags and "cs.LG" in res.tags
