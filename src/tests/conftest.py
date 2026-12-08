"""Ensure src/ and repo root are importable when running pytest on src/tests."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = SRC_DIR.parent
for entry in (str(SRC_DIR), str(REPO_ROOT)):
    if entry not in sys.path:
        sys.path.insert(0, entry)
