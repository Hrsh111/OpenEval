#!/usr/bin/env bash
set -euo pipefail

printf 'pcm.!default { type pulse }\nctl.!default { type pulse }\n' > /etc/asound.conf
useradd -m -s /bin/bash appuser
