FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home --uid 10001 smartstudy

COPY requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir --upgrade pip \
    && python -m pip install --no-cache-dir -r requirements.txt

COPY --chown=smartstudy:smartstudy . .
RUN mkdir -p /data/uploads/documents /data/uploads/videos \
    /data/uploads/thumbnails /data/uploads/avatars \
    && chown -R smartstudy:smartstudy /data

USER smartstudy
EXPOSE 8000

CMD ["gunicorn", "--workers=1", "--threads=4", "--timeout=180", "--bind=0.0.0.0:8000", "--access-logfile=-", "--error-logfile=-", "app:create_app()"]
