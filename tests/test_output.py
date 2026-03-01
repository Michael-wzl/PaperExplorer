"""
Tests for output manager.
"""

import json
import pytest
from datetime import datetime
from pathlib import Path

from paperexplorer.fetchers.base import FetchResult, SourceType
from paperexplorer.output.manager import OutputManager


class TestOutputManager:
    def test_directory_creation(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        assert (tmp_path / "papers").exists()
        assert (tmp_path / "daily").exists()
        assert (tmp_path / "graphs").exists()

    def test_paper_dir(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        paper = FetchResult(title="Test Paper")
        d = mgr.paper_dir(paper)
        assert d.exists()
        assert "Test_Paper" in d.name

    def test_save_summary(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        paper = FetchResult(title="Test Paper", authors=["Alice"])
        path = mgr.save_summary(paper, "# Summary\nThis is a test.")
        assert path.exists()
        content = path.read_text()
        assert "Test Paper" in content
        assert "Summary" in content

    def test_save_metadata(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        paper = FetchResult(
            title="Test Paper",
            authors=["Alice", "Bob"],
            source="https://example.com",
            source_type=SourceType.URL,
        )
        path = mgr.save_metadata(paper)
        meta = json.loads(path.read_text())
        assert meta["title"] == "Test Paper"
        assert meta["authors"] == ["Alice", "Bob"]

    def test_save_daily_ideas(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        path = mgr.save_daily_ideas("## Idea 1\nSomething cool")
        assert path.exists()
        assert "Innovation Ideas" in path.read_text()

    def test_update_index(self, tmp_path):
        mgr = OutputManager(base_dir=tmp_path)
        mgr.save_daily_ideas("test ideas")
        path = mgr.update_index()
        assert path.exists()
        content = path.read_text()
        assert "PaperExplorer Output Index" in content
