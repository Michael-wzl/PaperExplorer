"""
Local document parser – PDF, DOCX, PPTX, plain text, markdown.
"""

from __future__ import annotations

import logging
from pathlib import Path

from paperexplorer.fetchers.base import BaseFetcher, FetchResult, SourceType

logger = logging.getLogger(__name__)


class DocumentParser(BaseFetcher):
    """Parse local files into FetchResult."""

    SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".txt", ".md"}

    async def fetch(self, source: str) -> list[FetchResult]:
        path = Path(source).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"File not found: {path}")
        ext = path.suffix.lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {ext}")

        text = await self._extract_text(path, ext)
        return [
            FetchResult(
                title=path.stem,
                full_text=text,
                source=str(path),
                source_type=SourceType.FILE,
                local_path=path,
            )
        ]

    async def _extract_text(self, path: Path, ext: str) -> str:
        if ext == ".pdf":
            return self._parse_pdf(path)
        elif ext in (".docx", ".doc"):
            return self._parse_docx(path)
        elif ext in (".pptx", ".ppt"):
            return self._parse_pptx(path)
        else:
            return path.read_text(encoding="utf-8", errors="replace")

    # ── PDF ──────────────────────────────────────────────────

    @staticmethod
    def _parse_pdf(path: Path) -> str:
        try:
            import pdfplumber

            texts: list[str] = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        texts.append(t)
            return "\n\n".join(texts)
        except Exception:
            logger.warning("pdfplumber failed, falling back to PyPDF2")
            from PyPDF2 import PdfReader

            reader = PdfReader(str(path))
            return "\n\n".join(p.extract_text() or "" for p in reader.pages)

    # ── DOCX ─────────────────────────────────────────────────

    @staticmethod
    def _parse_docx(path: Path) -> str:
        from docx import Document

        doc = Document(str(path))
        return "\n\n".join(para.text for para in doc.paragraphs if para.text.strip())

    # ── PPTX ─────────────────────────────────────────────────

    @staticmethod
    def _parse_pptx(path: Path) -> str:
        from pptx import Presentation

        prs = Presentation(str(path))
        texts: list[str] = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text.strip():
                    texts.append(shape.text)
        return "\n\n".join(texts)
