"""Validation checks for OpenEvalLab benchmark tasks."""

from __future__ import annotations

import os
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .schema import is_kebab_case


_BANNED_TERM_CODES = (
    (112, 97, 114, 115, 101, 119, 97, 118, 101),
    (104, 97, 110, 100, 115, 104, 97, 107, 101),
    (97, 112, 111, 108, 108, 111),
    (112, 114, 111, 110, 116, 111),
    (105, 110, 116, 101, 114, 110, 97, 108),
    (99, 111, 110, 102, 105, 100, 101, 110, 116, 105, 97, 108),
    (99, 117, 115, 116, 111, 109, 101, 114),
)
BANNED_TERMS = tuple("".join(chr(code) for code in codes) for codes in _BANNED_TERM_CODES)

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


@dataclass(frozen=True)
class CheckResult:
    """A single validation check."""

    name: str
    passed: bool
    message: str
    path: Path | None = None


@dataclass(frozen=True)
class ValidationReport:
    """Validation output for a task directory."""

    task_path: Path
    checks: list[CheckResult]

    @property
    def ok(self) -> bool:
        return all(check.passed for check in self.checks)

    @property
    def failed(self) -> list[CheckResult]:
        return [check for check in self.checks if not check.passed]


class TaskValidator:
    """Run structural and hygiene checks for a benchmark task."""

    def validate(self, task_path: Path) -> ValidationReport:
        task_path = task_path.resolve()
        checks: list[CheckResult] = []

        checks.append(self._check_directory(task_path))
        checks.extend(self._check_required_files(task_path))
        checks.append(self._check_instruction_deliverable(task_path))
        checks.append(self._check_task_name(task_path))
        checks.extend(self._check_toml(task_path))
        checks.extend(self._check_artifacts(task_path))
        checks.extend(self._check_banned_terms(task_path))

        return ValidationReport(task_path=task_path, checks=checks)

    def _check_directory(self, task_path: Path) -> CheckResult:
        return CheckResult(
            "task directory exists",
            task_path.is_dir(),
            "found task directory" if task_path.is_dir() else f"missing task directory: {task_path}",
            task_path,
        )

    def _check_required_files(self, task_path: Path) -> list[CheckResult]:
        required = [
            ("instruction.md", task_path / "instruction.md", False),
            ("task.toml", task_path / "task.toml", False),
            ("solve.sh", task_path / "solve.sh", False),
            ("test.sh", task_path / "test.sh", True),
            ("tests/test_outputs.py", task_path / "tests" / "test_outputs.py", False),
        ]
        checks = [
            CheckResult(
                f"required file {label}",
                path.exists(),
                "present" if path.exists() else f"missing {label}",
                path,
            )
            for label, path, _ in required
        ]

        docker_candidates = [
            task_path / "Dockerfile",
            task_path / "environment" / "Dockerfile",
            task_path / "environment" / "main.Dockerfile",
        ]
        docker = next((path for path in docker_candidates if path.exists()), None)
        checks.append(
            CheckResult(
                "Dockerfile exists",
                docker is not None,
                f"found {docker.relative_to(task_path)}" if docker else "missing Dockerfile",
                docker,
            )
        )

        test_sh = task_path / "test.sh"
        checks.append(
            CheckResult(
                "test.sh is executable",
                test_sh.exists() and os.access(test_sh, os.X_OK),
                "executable" if test_sh.exists() and os.access(test_sh, os.X_OK) else "test.sh must be executable",
                test_sh,
            )
        )
        return checks

    def _check_instruction_deliverable(self, task_path: Path) -> CheckResult:
        instruction = task_path / "instruction.md"
        if not instruction.exists():
            return CheckResult("instruction includes deliverable section", False, "instruction.md missing", instruction)
        text = instruction.read_text(encoding="utf-8", errors="ignore").lower()
        has_deliverable = "deliverable" in text
        return CheckResult(
            "instruction includes deliverable section",
            has_deliverable,
            "deliverable section found" if has_deliverable else "instruction.md must describe the deliverable",
            instruction,
        )

    def _check_task_name(self, task_path: Path) -> CheckResult:
        passed = is_kebab_case(task_path.name)
        return CheckResult(
            "task folder name is kebab-case",
            passed,
            "valid kebab-case name" if passed else f"invalid task folder name: {task_path.name}",
            task_path,
        )

    def _check_toml(self, task_path: Path) -> list[CheckResult]:
        task_toml = task_path / "task.toml"
        if not task_toml.exists():
            return [CheckResult("task.toml parses", False, "task.toml missing", task_toml)]
        try:
            data = tomllib.loads(task_toml.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            return [CheckResult("task.toml parses", False, f"invalid TOML: {exc}", task_toml)]

        checks = [CheckResult("task.toml parses", True, "valid TOML", task_toml)]
        namespace = self._extract_namespace(data)
        expected = f"openevallab/{task_path.name}"
        checks.append(
            CheckResult(
                "task namespace is neutral",
                namespace.startswith("openevallab/"),
                f"name = {namespace!r}" if namespace else "missing name field",
                task_toml,
            )
        )
        checks.append(
            CheckResult(
                "task namespace matches folder",
                namespace == expected,
                f"expected {expected!r}, found {namespace!r}",
                task_toml,
            )
        )
        return checks

    def _extract_namespace(self, data: dict) -> str:
        namespace = data.get("name")
        if namespace is None and isinstance(data.get("task"), dict):
            namespace = data["task"].get("name")
        return str(namespace or "")

    def _check_artifacts(self, task_path: Path) -> list[CheckResult]:
        macos = []
        git_artifacts = []
        for path in task_path.rglob("*"):
            parts = set(path.parts)
            if "__MACOSX" in parts or path.name == ".DS_Store":
                macos.append(path)
            if path.name == ".git" or ".git" in parts:
                git_artifacts.append(path)
            if path.name == ".gitmodules":
                git_artifacts.append(path)

        return [
            CheckResult(
                "no macOS archive artifacts",
                not macos,
                "none found" if not macos else f"found {len(macos)} artifact(s)",
                macos[0] if macos else task_path,
            ),
            CheckResult(
                "no git repository artifacts",
                not git_artifacts,
                "none found" if not git_artifacts else f"found {len(git_artifacts)} artifact(s)",
                git_artifacts[0] if git_artifacts else task_path,
            ),
        ]

    def _check_banned_terms(self, task_path: Path) -> list[CheckResult]:
        hits: list[tuple[Path, str]] = []
        pattern = re.compile("|".join(re.escape(term) for term in BANNED_TERMS), re.IGNORECASE)
        for path in self._iter_text_files(task_path):
            text = path.read_text(encoding="utf-8", errors="ignore")
            match = pattern.search(text)
            if match:
                hits.append((path, match.group(0)))

        return [
            CheckResult(
                "no protected strings",
                not hits,
                "none found" if not hits else f"found protected string in {hits[0][0].relative_to(task_path)}",
                hits[0][0] if hits else task_path,
            )
        ]

    def _iter_text_files(self, task_path: Path):
        for path in task_path.rglob("*"):
            if not path.is_file():
                continue
            if any(part in {"__MACOSX", ".git", "__pycache__", ".pytest_cache"} for part in path.parts):
                continue
            if path.stat().st_size > 5_000_000:
                continue
            if path.suffix.lower() in TEXT_EXTENSIONS or path.name in {"Dockerfile", "test.sh", "solve.sh"}:
                yield path
