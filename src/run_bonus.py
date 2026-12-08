"""Convenience CLI entrypoint for the Day 22 OMS bonus toolkit."""

from __future__ import annotations

import sys
from pathlib import Path


def _bootstrap_paths() -> None:
    src_dir = Path(__file__).resolve().parent
    repo_root = src_dir.parent
    for entry in (str(src_dir), str(repo_root)):
        if entry not in sys.path:
            sys.path.insert(0, entry)


def main() -> int:
    _bootstrap_paths()
    from oms_bonus.__main__ import main as bonus_main

    return bonus_main()


if __name__ == "__main__":
    raise SystemExit(main())
