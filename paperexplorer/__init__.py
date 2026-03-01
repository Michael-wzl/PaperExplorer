"""PaperExplorer package entrypoint.

This module exposes the implementation under the canonical
package name ``paperexplorer``. The project was previously
published under the name ``openpaper``; the implementation has
been migrated into the ``paperexplorer`` package and the legacy
import name removed from the source tree.

We intentionally keep this file small and import-light to avoid
startup side-effects during packaging and tests.
"""
import os
from pathlib import Path
import re

    # Canonical package: don't rewrite __path__ (we now store the implementation
    # under `paperexplorer/` directly). Read version from pyproject.toml so the
    # package exposes a stable __version__ without importing heavy modules.
__version__ = "0.0.0"
try:
    _py = Path(__file__).resolve().parent.parent / "pyproject.toml"
    text = _py.read_text(encoding="utf8")
    m = re.search(r"^version\s*=\s*[\'\"]([^\'\"]+)[\'\"]", text, re.MULTILINE)
    if m:
        __version__ = m.group(1)
except Exception:
    # keep default if reading fails
    pass
