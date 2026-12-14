# Optional Docker runtime for ContractIQ with native English OCR support.
# Keep the existing Render Python service unchanged unless explicitly switched
# to a Docker runtime (the current live site uses a native Python runtime).
FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
 && apt-get install --no-install-recommends -y tesseract-ocr tesseract-ocr-eng tesseract-ocr-hin tesseract-ocr-osd \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

RUN useradd --create-home --uid 10001 contractiq
USER contractiq

EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]
