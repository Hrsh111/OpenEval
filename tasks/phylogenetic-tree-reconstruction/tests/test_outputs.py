"""Compatibility verifier wrapper for migrated tasks."""

from __future__ import annotations

import subprocess
from pathlib import Path


def test_existing_verifier() -> None:
    script = Path(__file__).with_name("test.sh")
    result = subprocess.run(["bash", str(script)], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
    assert result.returncode == 0, result.stdout
