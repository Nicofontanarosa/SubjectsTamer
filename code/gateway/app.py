"""Flask entry point: HTTP routes, request hooks and administrative commands."""

import logging

import requests
from flask import Flask, jsonify, make_response, request

from common.secure import harden

# Support both the container entry point (app:app) and package imports.
if __package__:
    from .component.account import account_call, account_entry
    from .component.authentication import authenticate_request
    from .component.http import add_cors_headers
    from .component.routing import forward_request
else:
    from component.account import account_call, account_entry
    from component.authentication import authenticate_request
    from component.http import add_cors_headers
    from component.routing import forward_request


app = Flask(__name__)
harden(app)
app.logger.setLevel(logging.INFO)
app.after_request(add_cors_headers)
app.before_request(authenticate_request)


# Dispatches incoming requests to the appropriate backend service based on the request path and method.
@app.route("/<path:public_path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def dispatch(public_path):
    if request.method == "OPTIONS":
        return make_response("", 204)
    if request.method == "POST" and public_path in ("players", "auth/login", "token"):
        return account_entry(public_path)
    return forward_request(public_path)


# Health check endpoint to verify the API gateway is operational.
@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "api-gateway"}), 200



# Root endpoint providing basic service information.
@app.get("/")
def root():
    return jsonify({"service": "monster-tamer-api", "health": "/health"}), 200



@app.cli.command("create-user")
def create_user():
    """Provision a complete player via the same registration flow (password prompt)."""
    import click
    email = click.prompt("Email")
    nickname = click.prompt("Nickname")
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
    with app.test_request_context("/players", method="POST", json={"email": email, "nickname": nickname, "password": password}):
        response = app.make_response(account_entry("players"))
        if response.status_code != 201:
            raise click.ClickException("Registration did not complete; retry or inspect service logs")
        result = response.get_json()
        try:
            account_call("authenticator", "POST", "/auth/logout", token=result["access_token"])
        except requests.RequestException:
            pass
        click.echo("Created player " + result["player"]["playerId"])
