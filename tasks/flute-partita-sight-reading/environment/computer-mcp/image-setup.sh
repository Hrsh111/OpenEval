#!/usr/bin/env bash
set -euo pipefail

# MuseScore needs a writable HOME for its config; useradd -m creates it.
useradd -m -s /bin/bash appuser
