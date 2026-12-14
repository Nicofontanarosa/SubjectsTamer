"""Regole di autorizzazione condivise dal Gateway e dai microservizi.

La decisione è locale a ogni destinatario; autenticazione e introspection
rimangono responsabilità del chiamante della policy.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceRule:
    path_pattern: str
    methods: tuple[str, ...]
    method_overrides: tuple[tuple[str, tuple[str, ...]], ...] = ()


# Policy tra servizi: destinatario -> chiamante -> percorso e metodi ammessi.
# Soltanto i chiamanti elencati possono accedere ai percorsi associati.
# Le eccezioni ai metodi si applicano soltanto a percorsi già autorizzati.
# I pattern dei percorsi e le precedenze delle regole originali sono invariati.
SERVICE_POLICY = {
    "authenticator": {
        "gateway": ServiceRule(
            r"/(?:internal/credentials|auth/(?:login|logout)|token|introspect)",
            ("POST",),
        ),
        "player_manager": ServiceRule(
            r"/(?:introspect|internal/credentials/[^/]+(?:/(?:activate|begin-deletion|begin-rollback))?)",
            ("GET", "DELETE"),
            ((r"(?:\A/introspect|/(?:activate|begin-deletion|begin-rollback))\Z", ("POST",)),),
        ),
        "collector": ServiceRule(r"/introspect", ("POST",)),
        "encounter": ServiceRule(r"/introspect", ("POST",)),
        "game_manager": ServiceRule(r"/introspect", ("POST",)),
    },
    "player_manager": {
        "gateway": ServiceRule(
            r"/(?:players/[^/]+|tutorial|internal/(?:registration|players/[^/]+))",
            ("GET",),
            (
                (r"\A/internal/registration\Z", ("POST",)),
                (r"\A/internal/players/", ("DELETE",)),
                (r"\A/players/", ("GET", "PUT")),
            ),
        ),
    },
    "collector": {
        "gateway": ServiceRule(
            r"/(?:monsters(?:/[^/]+/image)?|players/[^/]+/(?:collection|team))",
            ("GET",),
            ((r"/team\Z", ("PUT",)),),
        ),
        "player_manager": ServiceRule(
            r"/internal/players/[^/]+/collection(?:/initialize)?",
            ("DELETE",),
            ((r"/initialize\Z", ("POST",)),),
        ),
        "game_manager": ServiceRule(
            r"/internal/players/[^/]+/(?:team|collection/monsters(?:/[^/]+)?)",
            ("DELETE",),
            ((r"/team\Z", ("GET",)), (r"/monsters\Z", ("POST",))),
        ),
    },
    "encounter": {
        "gateway": ServiceRule(r"/players/[^/]+/encounters", ("GET",)),
        "player_manager": ServiceRule(r"/internal/players/[^/]+/encounters", ("DELETE",)),
        "game_manager": ServiceRule(
            r"/internal/(?:encounters|players/[^/]+/encounters/[^/]+)",
            ("DELETE",),
            (
                (r"/team\Z", ("GET",)),
                (r"(?:/monsters|\A/internal/encounters)\Z", ("POST",)),
            ),
        ),
    },
    "game_manager": {
        "gateway": ServiceRule(r"/battles(?:/[^/]+/actions)?", ("POST",)),
        "player_manager": ServiceRule(r"/internal/players/[^/]+/battles", ("DELETE",)),
    },
}


def service_access_allowed(rule, path, method):
    """Nega l'accesso se il percorso o il metodo non sono autorizzati."""
    if rule is None or not re.fullmatch(rule.path_pattern, path):
        return False
    for pattern, methods in rule.method_overrides:
        if re.search(pattern, path):
            return method in methods
    return method in rule.methods


# Policy degli utenti: il ruolo e l'ownership sono verificati a entrambi i livelli.
# I percorsi interni del Player Manager sono inclusi per la DELETE riscritta dal Gateway.
PLAYER_ROLE = "player"
OWNERSHIP_POLICY = (
    (r"/(?:internal/)?players/([^/]+)(?:/(?:collection|team|encounters))?", None, "path"),
    (r"/monsters", None, "query"),
    (r"/battles(?:/[^/]+/actions)?", "POST", "body"),
)


def has_player_role(roles):
    return PLAYER_ROLE in roles


def owns_resource(path, method, player_id, *, query_ids, json_body):
    """Applica la policy; legge query e body soltanto quando necessario.

    La validazione applicativa degli input mancanti o malformati rimane nei
    microservizi, come prima del refactoring.
    """
    for pattern, required_method, source in OWNERSHIP_POLICY:
        if required_method is not None and method != required_method:
            continue
        match = re.fullmatch(pattern, path)
        if not match:
            continue
        if source == "path":
            return match.group(1) == player_id
        if source == "query":
            ids = query_ids()
            return not ids or ids == [player_id]
        if source == "body":
            body = json_body()
            return not (
                isinstance(body, dict)
                and isinstance(body.get("playerId"), str)
                and body["playerId"]
                and body["playerId"] != player_id
            )
    return True
