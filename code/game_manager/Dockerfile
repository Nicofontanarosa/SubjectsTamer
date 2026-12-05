FROM python:3.12.10-slim-bookworm
WORKDIR /app
COPY game_manager/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
ENV DATA_DIR=/data
COPY common /app/common
COPY shared /app/shared
COPY game_manager/app.py /app/app.py
USER 10001:10001
EXPOSE 5005
CMD ["gunicorn", "--bind", "0.0.0.0:5005", "--workers", "1", "--threads", "8", "--certfile=/run/secrets/cert", "--keyfile=/run/secrets/key", "app:app"]
