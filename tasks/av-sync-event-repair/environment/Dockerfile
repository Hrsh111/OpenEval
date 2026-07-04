FROM ghcr.io/laude-institute/t-bench/ubuntu-24-04:20250624

# ffmpeg/ffprobe: decode the A/V streams and optionally rebuild a repaired clip.
# numpy/scipy: audio onset analysis. opencv: per-frame video analysis for
# locating the visible events. The primary graded deliverable is
# /app/output/sync_events.json; output.mp4 is only an optional sanity bonus.
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip ffmpeg ca-certificates fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir --break-system-packages \
    numpy==2.2.6 scipy==1.14.1 opencv-python-headless==4.10.0.84 pillow==11.1.0

ENV HOME=/root OMP_NUM_THREADS=1 MKL_NUM_THREADS=1

WORKDIR /app
RUN mkdir -p /app/output /app/data
# Solver-visible inputs ONLY: the misaligned clip + non-leaking notes + sources.
COPY resources/ /app/data/
