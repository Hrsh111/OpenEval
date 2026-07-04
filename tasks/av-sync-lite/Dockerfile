FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends 'bash' 'ca-certificates' 'ffmpeg'  \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir 'pytest' 'numpy' 'scipy' 'opencv-python'  \
    && chmod +x /app/solve.sh /app/test.sh /app/solution/solve.sh

RUN mkdir -p /app/output /app/data \
    && if [ -d /app/environment/resources ]; then cp -R /app/environment/resources/. /app/data/; fi

CMD ["/app/test.sh"]

