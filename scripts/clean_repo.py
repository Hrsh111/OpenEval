#!/usr/bin/env python3
"""Remove common generated artifacts from an OpenEvalLab repository."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


REMOVE_NAMES = {
    ".DS_Store",
    "__MACOSX",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "__pycache__",
    "logs",
}


def should_remove(path: Path) -> bool:
    name = path.name
    lower = name.lower()
    if name in REMOVE_NAMES:
        return True
    if lower.endswith(".egg-info"):
        return True
    if lower.endswith((".log", ".tmp", ".bak", ".swp")):
        return True
    if lower in {"pass_rates.csv", "reward.json", "rewards.json", "reward.txt", "score.json"}:
        return True
    if "audit" in lower or "milestone" in lower:
        return True
    return False


def clean(root: Path, *, dry_run: bool) -> list[Path]:
    removed: list[Path] = []
    for path in sorted(root.rglob("*"), key=lambda value: len(value.parts), reverse=True):
        if not should_remove(path):
            continue
        removed.append(path)
        if dry_run:
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", nargs="?", default=".", type=Path, help="Repository root to clean.")
    parser.add_argument("--dry-run", action="store_true", help="Print removals without deleting files.")
    args = parser.parse_args()

    removed = clean(args.root.resolve(), dry_run=args.dry_run)
    action = "Would remove" if args.dry_run else "Removed"
    for path in removed:
        print(f"{action}: {path}")
    print(f"{action} {len(removed)} artifact(s).")


if __name__ == "__main__":
    main()
