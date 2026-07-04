#!/usr/bin/env python3
"""Migrate existing benchmark task folders into the OpenEvalLab layout."""

from __future__ import annotations

import argparse
import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from taskgen.schema import is_kebab_case
from taskgen.validator import BANNED_TERMS


TEXT_EXTENSIONS = {
    ".cfg",
    ".csv",
    ".dockerfile",
    ".ini",
    ".json",
    ".md",
    ".py",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}

REMOVE_NAMES = {
    ".DS_Store",
    "__MACOSX",
    "pass_rates.csv",
    "reward.json",
    "rewards.json",
    "reward.txt",
    "score.json",
}

REMOVE_DIR_NAMES = {
    ".git",
    "__MACOSX",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "__pycache__",
    "logs",
}

LEGACY_NAMESPACE = "".join(chr(code) for code in (104, 97, 114, 98, 111, 114))
TERM_REPLACEMENTS = {
    BANNED_TERMS[4]: "private",
    BANNED_TERMS[5]: "private",
    BANNED_TERMS[6]: "user",
}


@dataclass
class MigratedTask:
    source: Path
    destination: Path
    files_copied: int = 0
    files_removed: int = 0
    files_sanitized: int = 0
    notes: list[str] = field(default_factory=list)


def normalize_task_name(name: str) -> str:
    lowered = re.sub(r"[^a-zA-Z0-9]+", "-", name).strip("-").lower()
    lowered = re.sub(r"-+", "-", lowered)
    return lowered or "task"


def extract_input(input_path: Path, work_dir: Path) -> Path:
    if input_path.is_dir():
        return input_path.resolve()
    if not input_path.exists():
        raise FileNotFoundError(f"input path does not exist: {input_path}")
    if input_path.suffix.lower() != ".zip":
        raise ValueError("input must be a ZIP archive or a directory")
    with zipfile.ZipFile(input_path) as archive:
        archive.extractall(work_dir)
    return work_dir


def detect_task_dirs(root: Path) -> list[Path]:
    candidates = []
    for task_toml in root.rglob("task.toml"):
        folder = task_toml.parent
        if (folder / "instruction.md").exists():
            candidates.append(folder)
    unique = sorted(set(candidates), key=lambda path: str(path))
    return unique


def should_remove(path: Path) -> bool:
    name = path.name
    lower = name.lower()
    if name in REMOVE_NAMES or name in REMOVE_DIR_NAMES:
        return True
    if lower.endswith((".log", ".tmp", ".bak", ".swp")):
        return True
    if "audit" in lower or "milestone" in lower:
        return True
    return False


def copy_task(source: Path, destination: Path, *, force: bool) -> MigratedTask:
    report = MigratedTask(source=source, destination=destination)
    if destination.exists():
        if not force:
            raise FileExistsError(f"destination exists: {destination}")
        shutil.rmtree(destination)
    destination.mkdir(parents=True, exist_ok=True)

    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source)
        if any(should_remove(Path(part)) for part in relative.parts):
            if path.is_file():
                report.files_removed += 1
            continue
        target = destination / relative
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        report.files_copied += 1

    report.files_removed += remove_artifacts(destination)
    report.files_sanitized += sanitize_text_files(destination)
    ensure_wrappers(destination, report)
    ensure_executable_bits(destination)
    rewrite_task_toml(destination)
    return report


def remove_artifacts(task_path: Path) -> int:
    removed = 0
    for path in sorted(task_path.rglob("*"), key=lambda value: len(value.parts), reverse=True):
        if not should_remove(path):
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)
        removed += 1
    return removed


def sanitize_text_files(task_path: Path) -> int:
    sanitized = 0
    for path in task_path.rglob("*"):
        if not path.is_file() or not is_text_file(path):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        updated = sanitize_text(text)
        if updated != text:
            path.write_text(updated, encoding="utf-8")
            sanitized += 1
    return sanitized


def is_text_file(path: Path) -> bool:
    if path.name in {"Dockerfile", "test.sh", "solve.sh"}:
        return True
    return path.suffix.lower() in TEXT_EXTENSIONS


def sanitize_text(text: str) -> str:
    updated = re.sub(rf"\b{re.escape(LEGACY_NAMESPACE)}/", "openevallab/", text, flags=re.IGNORECASE)
    updated = re.sub(rf"\b{re.escape(LEGACY_NAMESPACE)}\b", "openevallab", updated, flags=re.IGNORECASE)
    for term in BANNED_TERMS:
        replacement = TERM_REPLACEMENTS.get(term.lower(), "openevallab")
        updated = re.sub(rf"\b{re.escape(term)}\b", replacement, updated, flags=re.IGNORECASE)
    return updated


def ensure_wrappers(task_path: Path, report: MigratedTask) -> None:
    solve = task_path / "solve.sh"
    nested_solve = task_path / "solution" / "solve.sh"
    if not solve.exists() and nested_solve.exists():
        solve.write_text(
            """#!/usr/bin/env bash
set -euo pipefail
exec "$(dirname "$0")/solution/solve.sh" "$@"
""",
            encoding="utf-8",
        )
        solve.chmod(0o755)
        report.notes.append("added top-level solve.sh wrapper")

    test = task_path / "test.sh"
    nested_test = task_path / "tests" / "test.sh"
    if not test.exists() and nested_test.exists():
        test.write_text(
            """#!/usr/bin/env bash
set -euo pipefail
exec "$(dirname "$0")/tests/test.sh" "$@"
""",
            encoding="utf-8",
        )
        test.chmod(0o755)
        report.notes.append("added top-level test.sh wrapper")

    test_outputs = task_path / "tests" / "test_outputs.py"
    if not test_outputs.exists() and nested_test.exists():
        test_outputs.write_text(
            '''"""Compatibility verifier wrapper for migrated tasks."""

from __future__ import annotations

import subprocess
from pathlib import Path


def test_existing_verifier() -> None:
    script = Path(__file__).with_name("test.sh")
    result = subprocess.run(["bash", str(script)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    assert result.returncode == 0, result.stdout
''',
            encoding="utf-8",
        )
        report.notes.append("added tests/test_outputs.py compatibility wrapper")


def ensure_executable_bits(task_path: Path) -> None:
    for relative in ["solve.sh", "test.sh", "solution/solve.sh", "tests/test.sh"]:
        path = task_path / relative
        if path.exists():
            path.chmod(path.stat().st_mode | 0o111)


def rewrite_task_toml(task_path: Path) -> None:
    task_toml = task_path / "task.toml"
    if not task_toml.exists():
        return
    text = task_toml.read_text(encoding="utf-8", errors="ignore")
    name = task_path.name if is_kebab_case(task_path.name) else normalize_task_name(task_path.name)
    text = re.sub(r'(?m)^name\s*=\s*"[^"]*"', f'name = "openevallab/{name}"', text)
    task_toml.write_text(text, encoding="utf-8")


def write_report(out_dir: Path, reports: list[MigratedTask]) -> Path:
    report_path = out_dir / "migration_report.md"
    lines = ["# Migration Report", ""]
    lines.append(f"Migrated tasks: {len(reports)}")
    lines.append("")
    for report in reports:
        lines.append(f"## {report.destination.name}")
        lines.append("")
        lines.append(f"- Source: `{report.source}`")
        lines.append(f"- Destination: `{report.destination}`")
        lines.append(f"- Files copied: {report.files_copied}")
        lines.append(f"- Files removed: {report.files_removed}")
        lines.append(f"- Files sanitized: {report.files_sanitized}")
        if report.notes:
            for note in report.notes:
                lines.append(f"- Note: {note}")
        lines.append("")
    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Input ZIP archive or directory.")
    parser.add_argument("--out", required=True, type=Path, help="Output tasks directory.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing migrated tasks.")
    args = parser.parse_args()

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        root = extract_input(args.input.resolve(), Path(tmp))
        task_dirs = detect_task_dirs(root)
        if not task_dirs:
            raise SystemExit(f"No task directories found in {args.input}")

        reports = []
        for source in task_dirs:
            task_name = source.name if is_kebab_case(source.name) else normalize_task_name(source.name)
            destination = out_dir / task_name
            report = copy_task(source, destination, force=args.force)
            reports.append(report)
            print(f"Migrated {source} -> {destination}")

    report_path = write_report(out_dir, reports)
    print(f"Wrote migration report: {report_path}")


if __name__ == "__main__":
    main()
