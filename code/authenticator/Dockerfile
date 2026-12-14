# Immagine base: Python 3.12 su una distribuzione Linux essenziale.
FROM python:3.12.10-slim-bookworm
# Directory di lavoro per i comandi successivi dentro il container.
WORKDIR /app
# Copia le dipendenze prima del codice, per sfruttare la cache della build.
COPY authenticator/requirements.txt .
# Installa le librerie, crea un utente non privilegiato e prepara /data.
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data \
    && chown -R appuser:appuser /app /data
# Copia i moduli condivisi e i sorgenti dell'Authenticator come package.
COPY common /app/common
COPY authenticator /app/authenticator
# Esegue il servizio come utente non root (UID e GID 10001).
USER 10001:10001
# Documenta la porta interna usata dal processo HTTP.
EXPOSE 5005
# Due worker; il timeout comprende anche le richieste di registrazione e cancellazione.
# Preload inizializza il database prima della creazione dei worker, evitando accessi concorrenti durante l'avvio.
CMD ["gunicorn", "--preload", "--bind", "0.0.0.0:5005", "--workers", "2", "--timeout", "40", "--certfile=/run/secrets/cert", "--keyfile=/run/secrets/key", "authenticator.app:app"]
