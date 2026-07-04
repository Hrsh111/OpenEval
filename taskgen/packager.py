"""Clean ZIP packaging for OpenEvalLab tasks."""

from __future__ import annotations

import zipfile
from dataclasses import dataclass
from pathlib import Path


EXCLUDED_PARTS = {
    ".git",
    "__MACOSX",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "logs",
    "tmp",
    "temp",
}

EXCLUDED_NAMES = {
    ".DS_Store",
    ".env",
    "pass_rates.csv",
    "reward.json",
    "rewards.json",
    "reward.txt",
    "score.json",
    "run.log",
}


@dataclass(frozen=True)
class PackageResult:
    """Result of packaging a task."""

    zip_path: Path
    included_files: int
    excluded_files: int


def should_exclude(path: Path) -> bool:
    """Return true when a relative task path should be omitted from packages."""

    lower_parts = {part.lower() for part in path.parts}
    lower_name = path.name.lower()
    if lower_parts & {part.lower() for part in EXCLUDED_PARTS}:
        return True
    if lower_name in EXCLUDED_NAMES:
        return True
    if lower_name.endswith((".log", ".tmp", ".bak", ".swp")):
        return True
    if "audit" in lower_name or "milestone" in lower_name:
        return True
    if path.parts and path.parts[0] == "solution" and lower_name.startswith("output"):
        return True
    return False


def package_task(task_path: Path, out_dir: Path) -> PackageResult:
    """Create a clean ZIP archive for ``task_path``."""

    task_path = task_path.resolve()
    if not task_path.is_dir():
        raise FileNotFoundError(f"task directory does not exist: {task_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{task_path.name}.zip"
    included = 0
    excluded = 0

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(path for path in task_path.rglob("*") if path.is_file()):
            relative = file_path.relative_to(task_path)
            if should_exclude(relative):
                excluded += 1
                continue
            archive.write(file_path, arcname=str(Path(task_path.name) / relative))
            included += 1

    return PackageResult(zip_path=zip_path, included_files=included, excluded_files=excluded)

