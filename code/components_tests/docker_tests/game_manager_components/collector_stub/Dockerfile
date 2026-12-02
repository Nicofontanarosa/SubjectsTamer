FROM python:3.12.10-slim-bookworm
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home appuser
COPY --chown=10001:10001 app.py .
USER 10001:10001
EXPOSE 5005
CMD ["python", "app.py"]
