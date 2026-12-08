"""Indirizzi dei servizi interni e funzione comune per le richieste HTTP."""

import os

import requests
from common.service_auth import headers

# in docker i nomi dei servizi si risolvono sulla rete interna del compose.
# rstrip elimina l'eventuale slash finale prima di aggiungere il percorso dell'endpoint.
COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "https://collector:5005").rstrip("/")
ENCOUNTER_URL = os.environ.get("ENCOUNTER_URL", "https://encounter:5005").rstrip("/")
GAME_MANAGER_URL = os.environ.get("GAME_MANAGER_URL", "https://game-manager:5005").rstrip("/")
AUTHENTICATOR_URL = os.environ.get("AUTHENTICATOR_URL", "https://authenticator:5005").rstrip("/")
CA_BUNDLE = os.environ.get("CA_BUNDLE", "/run/secrets/ca")


# invia la richiesta al microservizio e restituisce l'oggetto requests.Response.
# gli errori di rete vengono gestiti dalle componenti che chiamano questa funzione.
def internal_request(target, method, url, *, json_body=None):
    return requests.request(method, url, json=json_body, timeout=5, verify=CA_BUNDLE, headers=headers("player_manager", target), allow_redirects=False)
