FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=3000 \
    DATA_DIR=/data

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Kyma assigns a random non-root UID; /data is the volume mount point and must
# be group-writable for that UID to create output files.
RUN mkdir -p /data/output && chgrp -R 0 /app /data && chmod -R g=u /app /data

EXPOSE 3000
USER 1000

CMD ["python", "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "3000"]
