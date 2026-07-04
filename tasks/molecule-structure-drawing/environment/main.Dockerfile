FROM python:3.12-slim

ARG MAIN_APT_PACKAGES="openbabel"
ARG MAIN_PIP_PACKAGES="rdkit"

RUN if [ -n "$MAIN_APT_PACKAGES" ]; then \
      apt-get update && apt-get install -y --no-install-recommends $MAIN_APT_PACKAGES && rm -rf /var/lib/apt/lists/*; \
    fi

RUN if [ -n "$MAIN_PIP_PACKAGES" ]; then \
      pip install --no-cache-dir $MAIN_PIP_PACKAGES; \
    fi

RUN mkdir -p /workspace /downloads /logs
WORKDIR /workspace

CMD ["tail", "-f", "/dev/null"]
