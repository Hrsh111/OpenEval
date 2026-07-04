"""Task scaffolding from OpenEvalLab templates."""

from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .schema import TaskSpec


TEMPLATE_FILES = {
    "instruction.md.j2": "instruction.md",
    "task.toml.j2": "task.toml",
    "Dockerfile.j2": "Dockerfile",
    "test.sh.j2": "test.sh",
    "test_outputs.py.j2": "tests/test_outputs.py",
    "solve.sh.j2": "solution/solve.sh",
}


@dataclass(frozen=True)
class ScaffoldResult:
    """Details about a generated task."""

    task_path: Path
    files: list[Path]


def _json_quote(value: Any) -> str:
    return json.dumps(value)


def _toml_key(value: str) -> str:
    if all(char.isalnum() or char in {"_", "-"} for char in value):
        return value
    return json.dumps(value)


def _toml_array(values: list[str]) -> str:
    return "[" + ", ".join(json.dumps(str(value)) for value in values) + "]"


def _shell_quote(value: str) -> str:
    return "'" + value.replace("'", "'\"'\"'") + "'"


def _py_repr(value: Any) -> str:
    return repr(value)


class TaskScaffolder:
    """Render a complete benchmark task directory from a ``TaskSpec``."""

    def __init__(self) -> None:
        template_root = resources.files("taskgen").joinpath("templates")
        self.template_root = Path(str(template_root))

    def scaffold(self, spec: TaskSpec, out_dir: Path, *, force: bool = False) -> ScaffoldResult:
        """Create a task under ``out_dir``.

        Args:
            spec: Validated task specification.
            out_dir: Parent directory where the task folder will be created.
            force: Remove an existing generated task folder first.
        """

        task_path = out_dir / spec.name
        if task_path.exists():
            if not force:
                raise FileExistsError(f"task already exists: {task_path}")
            shutil.rmtree(task_path)

        task_path.mkdir(parents=True, exist_ok=True)
        (task_path / "tests").mkdir(parents=True, exist_ok=True)
        (task_path / "solution").mkdir(parents=True, exist_ok=True)
        (task_path / "reference").mkdir(parents=True, exist_ok=True)
        (task_path / "environment" / "resources").mkdir(parents=True, exist_ok=True)

        env = self._environment(spec.template)
        context = spec.template_context()
        generated: list[Path] = []

        for template_name, relative_output in TEMPLATE_FILES.items():
            template = env.get_template(template_name)
            output_path = task_path / relative_output
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(template.render(**context), encoding="utf-8")
            generated.append(output_path)

        extra_files = self._write_support_files(spec, task_path)
        generated.extend(extra_files)

        for executable in [
            task_path / "solve.sh",
            task_path / "test.sh",
            task_path / "solution" / "solve.sh",
        ]:
            executable.chmod(executable.stat().st_mode | 0o111)

        return ScaffoldResult(task_path=task_path, files=generated)

    def _environment(self, template: str) -> Environment:
        search_paths = [
            str(self.template_root / template),
            str(self.template_root / "generic"),
        ]
        env = Environment(
            loader=FileSystemLoader(search_paths),
            undefined=StrictUndefined,
            autoescape=False,
            keep_trailing_newline=True,
        )
        env.filters["json_quote"] = _json_quote
        env.filters["toml_key"] = _toml_key
        env.filters["toml_array"] = _toml_array
        env.filters["shell_quote"] = _shell_quote
        env.filters["py_repr"] = _py_repr
        return env

    def _write_support_files(self, spec: TaskSpec, task_path: Path) -> list[Path]:
        files: list[Path] = []

        root_solve = task_path / "solve.sh"
        root_solve.write_text(
            """#!/usr/bin/env bash
set -euo pipefail

if [[ -x /app/solution/solve.sh ]]; then
  exec /app/solution/solve.sh "$@"
fi

exec "$(dirname "$0")/solution/solve.sh" "$@"
""",
            encoding="utf-8",
        )
        files.append(root_solve)

        expected = task_path / "reference" / "expected_output.json"
        expected.write_text(
            json.dumps(self._default_expected_output(spec), indent=2) + "\n",
            encoding="utf-8",
        )
        files.append(expected)

        readme = task_path / "README.md"
        readme.write_text(self._task_readme(spec), encoding="utf-8")
        files.append(readme)

        sources = task_path / "SOURCES.md"
        sources.write_text(self._sources_markdown(spec), encoding="utf-8")
        files.append(sources)

        keep = task_path / "environment" / "resources" / ".keep"
        keep.write_text("Place solver-visible task assets here.\n", encoding="utf-8")
        files.append(keep)

        return files

    def _default_expected_output(self, spec: TaskSpec) -> dict[str, Any]:
        return {
            "task": spec.name,
            "status": "ok",
            "answer": {
                "summary": f"Reference answer placeholder for {spec.name}.",
                "confidence": 1.0,
            },
        }

    def _task_readme(self, spec: TaskSpec) -> str:
        return f"""# {spec.title}

Namespace: `{spec.namespace()}`

This generated task scaffold includes solver instructions, a Docker runtime,
a reference answer, and a deterministic pytest verifier. Replace the placeholder
assets and reference output with the task-specific data before release.

## Files

- `instruction.md`: solver-visible task statement and deliverable contract.
- `task.toml`: task metadata, scoring hints, and runtime limits.
- `Dockerfile`: reproducible task container.
- `solution/solve.sh`: reference solution entry point.
- `tests/test_outputs.py`: deterministic verifier.
- `reference/expected_output.json`: hidden reference output for local grading.
- `SOURCES.md`: source and license notes.
"""

    def _sources_markdown(self, spec: TaskSpec) -> str:
        return f"""# Sources

This scaffold does not include third-party assets.

Before publishing `{spec.name}`, document every dataset, media asset, generated
asset, code fragment, and license required to reproduce the task.
"""

