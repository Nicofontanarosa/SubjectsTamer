"""Endpoint HTTP dell'Authenticator: ricezione richieste e preparazione risposte."""

import logging

from flask import Flask, jsonify, request
from common.service_auth import protect
from common.secure import harden, is_clean_text

from authenticator.component import authentication, sessions
from authenticator.component.exceptions import (
    ApplicationError, AuthenticationError, ConflictError,
    NotFoundError, StorageError, ValidationError,
)
from authenticator.database import Database


app = Flask(__name__)
harden(app)
protect(app, "authenticator")
app.logger.setLevel(logging.INFO)
Database.initialize_database()

# le componenti sollevano eccezioni applicative; qui associamo lo status HTTP.
ERROR_STATUS = {
    ValidationError: 400,
    AuthenticationError: 401,
    NotFoundError: 404,
    ConflictError: 409,
    StorageError: 500,
}


@app.errorhandler(ApplicationError)
def handle_application_error(error):
    status = ERROR_STATUS.get(type(error), 500)
    response = jsonify({"error": error.code, "message": error.message})
    if status == 401:
        response.headers["WWW-Authenticate"] = "Bearer"
    return response, status


def get_json_body():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValidationError("invalid_request", "A JSON object is required")
    return body


def get_bearer_token():
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer":
        return ""
    return token if is_clean_text(token, max_length=8192) else ""


@app.post("/internal/credentials")
def reserve_account():
    account, created = authentication.reserve_account(get_json_body())
    return jsonify(account), 201 if created else 200


@app.get("/internal/credentials/<player_id>")
def account_state(player_id):
    return jsonify(account_status=authentication.account_state(player_id))


@app.post("/internal/credentials/<player_id>/activate")
def activate_account(player_id):
    authentication.transition(player_id, "pending", "active")
    return "", 204


@app.post("/internal/credentials/<player_id>/begin-deletion")
def begin_deletion(player_id):
    authentication.transition(player_id, "active", "deleting")
    return "", 204


@app.post("/internal/credentials/<player_id>/begin-rollback")
def begin_rollback(player_id):
    authentication.transition(player_id, "pending", "rolling_back")
    return "", 204


@app.delete("/internal/credentials/<player_id>")
def remove_account(player_id):
    authentication.remove_account(player_id)
    return "", 204


@app.post("/token")
@app.post("/auth/login")
def login():
    # /token accetta anche il password grant in formato form; l'email è lo username.
    if request.path == "/token" and request.mimetype == "application/x-www-form-urlencoded":
        if any(len(request.form.getlist(key)) != 1 for key in request.form):
            raise ValidationError("invalid_request", "Duplicate form fields are not allowed")
        body = request.form.to_dict()
    else:
        body = get_json_body()
    if body.get("grant_type", "password") != "password":
        raise ValidationError("unsupported_grant_type", "Only password grant is supported")
    if "email" not in body and "username" in body:
        body["email"] = body["username"]
    return jsonify(authentication.login(body)), 200


@app.post("/introspect")
def introspect():
    token = request.form.get("token", "")
    if not is_clean_text(token, max_length=8192):
        token = ""
    allow_deleting = request.form.get("operation") == "delete_account"
    identity = sessions.inspect_session(token, allow_deleting=allow_deleting)
    return jsonify(identity or {"active": False})


@app.post("/auth/logout")
def logout():
    token = get_bearer_token()
    if not sessions.inspect_session(token):
        raise authentication.invalid_credentials()
    sessions.revoke_session(token)
    return "", 204


@app.get("/health")
def health():
    return jsonify(status="ok", service="authenticator")


@app.after_request
def no_cache(response):
    # le risposte contenenti credenziali temporanee non devono essere salvate in cache.
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    return response
