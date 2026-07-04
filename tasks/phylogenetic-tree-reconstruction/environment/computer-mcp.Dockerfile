FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-lc"]

ARG TASK_APT_PACKAGES="seaview muscle clustalo phyml"
ARG TASK_PIP_PACKAGES="dendropy"

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    dbus-x11 \
    desktop-file-utils \
    fonts-dejavu-core \
    imagemagick \
    iptables \
    net-tools \
    obconf \
    openbox \
    procps \
    python3 \
    python3-pip \
    scrot \
    shared-mime-info \
    tint2 \
    x11-utils \
    x11vnc \
    xdg-utils \
    xdotool \
    xvfb \
    $TASK_APT_PACKAGES \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --break-system-packages --no-cache-dir fastmcp $TASK_PIP_PACKAGES

WORKDIR /mcp
COPY computer-mcp/ /mcp/
RUN mkdir -p /mcp/resources/data
COPY resources/data/sequences.fasta /mcp/resources/data/sequences.fasta
COPY resources/data/species_guide.png /mcp/resources/data/species_guide.png
RUN if [[ -f /mcp/image-setup.sh ]]; then bash /mcp/image-setup.sh; fi

ENV WIDTH=1280 HEIGHT=800 DISPLAY_NUM=1 WORKSPACE_DIR=/workspace DOWNLOAD_DIR=/downloads

CMD ["python3", "server.py"]
