"""
Base types shared across all fetchers (migrated from paperexplorer.fetchers.base).
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path


class SourceType(str, Enum):
    FILE = "file"
    URL = "url"
    ARXIV = "arxiv"
    HUGGINGFACE = "huggingface"


@dataclass
class FetchResult:
    """Unified container for a fetched paper."""

    title: str
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    full_text: str = ""
    source: str = ""                   # original URL or file path
    source_type: SourceType = SourceType.FILE
    published: datetime | None = None
    tags: list[str] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
    local_path: Path | None = None     # cached local file

    @property
    def short_id(self) -> str:
        """Filesystem-safe short identifier."""
        safe = "".join(c if c.isalnum() or c in "-_ " else "" for c in self.title)
        return safe.strip().replace(" ", "_")[:80]


class BaseFetcher(abc.ABC):
    """Abstract fetcher interface."""

    @abc.abstractmethod
    async def fetch(self, source: str) -> list[FetchResult]:
        """Given a source string (URL, path, keyword …), return parsed papers."""
        ...
