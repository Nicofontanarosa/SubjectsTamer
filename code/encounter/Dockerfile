FROM python:3.12.10-slim-bookworm
WORKDIR /app
COPY encounter/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
COPY common /app/common
COPY shared/catalog.json /app/shared/catalog.json
COPY shared/assets /app/shared/assets
COPY encounter/app.py /app/app.py
COPY encounter/routes /app/routes
USER 10001:10001
EXPOSE 5005
CMD ["gunicorn", "--bind", "0.0.0.0:5005", "--workers", "2", "--certfile=/run/secrets/cert", "--keyfile=/run/secrets/key", "app:app"]
