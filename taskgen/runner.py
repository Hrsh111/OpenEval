"""Local Docker runner for OpenEvalLab tasks."""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class RunResult:
    """Result of a local task run."""

    task_name: str
    image: str
    log_dir: Path
    build_returncode: int
    run_returncode: int | None
    reward: str | None

    @property
    def ok(self) -> bool:
        return self.build_returncode == 0 and self.run_returncode == 0


class TaskRunner:
    """Build a task image and execute its reference solution plus verifier."""

    def __init__(self, *, logs_root: Path = Path("logs")) -> None:
        self.logs_root = logs_root

    def run(self, task_path: Path) -> RunResult:
        task_path = task_path.resolve()
        if not task_path.is_dir():
            raise FileNotFoundError(f"task directory does not exist: {task_path}")

        dockerfile = self._find_dockerfile(task_path)
        if dockerfile is None:
            raise FileNotFoundError(f"no Dockerfile found under {task_path}")

        task_name = task_path.name
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        log_dir = (self.logs_root / task_name / timestamp).resolve()
        log_dir.mkdir(parents=True, exist_ok=True)

        image = f"openevallab/{task_name}:local"
        context = task_path if dockerfile.parent == task_path else dockerfile.parent
        build_cmd = ["docker", "build", "-f", str(dockerfile), "-t", image, str(context)]
        build = self._run_command(build_cmd, log_dir / "build.log")
        if build.returncode != 0:
            return RunResult(task_name, image, log_dir, build.returncode, None, None)

        run_script = r"""
set -euo pipefail
mkdir -p /app/output
if [[ -x /app/solution/solve.sh ]]; then
  /app/solution/solve.sh
elif [[ -x /task/solution/solve.sh ]]; then
  /task/solution/solve.sh
elif [[ -x /app/solve.sh ]]; then
  /app/solve.sh
elif [[ -x /task/solve.sh ]]; then
  /task/solve.sh
else
  echo "No solution entry point found" >&2
  exit 2
fi

if [[ -x /app/test.sh ]]; then
  /app/test.sh
elif [[ -x /task/test.sh ]]; then
  /task/test.sh
elif [[ -x /task/tests/test.sh ]]; then
  /task/tests/test.sh
else
  echo "No verifier entry point found" >&2
  exit 3
fi
"""
        run_cmd = [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{task_path}:/task:ro",
            image,
            "bash",
            "-lc",
            run_script,
        ]
        run = self._run_command(run_cmd, log_dir / "run.log")
        reward = self._extract_reward(log_dir / "run.log")
        return RunResult(task_name, image, log_dir, build.returncode, run.returncode, reward)

    def _find_dockerfile(self, task_path: Path) -> Path | None:
        for candidate in [
            task_path / "Dockerfile",
            task_path / "environment" / "Dockerfile",
            task_path / "environment" / "main.Dockerfile",
        ]:
            if candidate.exists():
                return candidate
        return None

    def _run_command(self, cmd: list[str], log_file: Path) -> subprocess.CompletedProcess[str]:
        process = subprocess.run(cmd, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        log_file.write_text(process.stdout, encoding="utf-8")
        return process

    def _extract_reward(self, log_file: Path) -> str | None:
        if not log_file.exists():
            return None
        text = log_file.read_text(encoding="utf-8", errors="ignore")
        patterns = [
            r"Final score:\s*([0-9]+(?:\.[0-9]+)?)",
            r"reward[:=]\s*([0-9]+(?:\.[0-9]+)?)",
            r"score[:=]\s*([0-9]+(?:\.[0-9]+)?)",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)
        return None

