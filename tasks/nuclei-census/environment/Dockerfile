FROM ghcr.io/laude-institute/t-bench/ubuntu-24-04:20250624
ENV DEBIAN_FRONTEND=noninteractive HOME=/root OMP_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip python3-venv ca-certificates \
    libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
# Classical image-analysis stack only (no pretrained DL segmentation model).
RUN pip install --no-cache-dir --break-system-packages \
    pytest==8.3.4 pillow==11.1.0 numpy==2.1.3 scipy==1.14.1 \
    opencv-python-headless==4.10.0.84 scikit-image==0.25.0 pandas==2.2.3
WORKDIR /app
RUN mkdir -p /app/output /app/data
COPY resources/ /app/data/
