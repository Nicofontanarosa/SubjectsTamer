"""Shared request hardening for the Flask services."""

import json
import math

from flask import jsonify, request
from flask.json.provider import DefaultJSONProvider

# 10 KB request body limit, 1 KB string limit, 8 KB request target limit, 
# 64 query parameters, 128 path segment length, 64 JSON nesting depth
MAX_BODY_BYTES = 10_000
MAX_TEXT_LENGTH = 1_000
MAX_REQUEST_TARGET_BYTES = 8_192
MAX_QUERY_PARAMETERS = 64
MAX_PATH_SEGMENT_LENGTH = 128
MAX_JSON_NESTING = 64
MAX_INTEGER = (1 << 63) - 1
MIN_INTEGER = -(1 << 63)

def _reject_constant(name):
    raise ValueError(f"{name} is not valid JSON")


def _finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("JSON numbers must be finite")
    return number


def _bounded_integer(value):
    if len(value.lstrip("-")) > 19:
        raise ValueError("JSON integer is out of range")
    number = int(value)
    if not MIN_INTEGER <= number <= MAX_INTEGER:
        raise ValueError("JSON integer is out of range")
    return number


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _validate_json_strings(value):
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            if not is_clean_text(item):
                raise ValueError("JSON strings must be printable and at most 1000 characters")
        elif isinstance(item, dict):
            pending.extend(item.keys())
            pending.extend(item.values())
        elif isinstance(item, list):
            pending.extend(item)


def _validate_json_nesting(value):
    depth = 0
    in_string = False
    escaped = False
    for character in value:
        if in_string:
            if escaped:
                escaped = False
            elif character == "\\":
                escaped = True
            elif character == '"':
                in_string = False
        elif character == '"':
            in_string = True
        elif character in "[{":
            depth += 1
            if depth > MAX_JSON_NESTING:
                raise ValueError("JSON nesting is too deep")
        elif character in "]}":
            depth -= 1


class StrictJSONProvider(DefaultJSONProvider):
    """Reject ambiguous JSON, non-finite numbers, oversized integers and hostile strings."""

    def loads(self, value, **kwargs):
        kwargs.update(
            parse_constant=_reject_constant,
            parse_float=_finite_float,
            parse_int=_bounded_integer,
            object_pairs_hook=_unique_object,
        )
        try:
            source = value
            if isinstance(source, (bytes, bytearray)):
                source = source.decode(json.detect_encoding(source))
            _validate_json_nesting(source)
            parsed = json.loads(source, **kwargs)
        except RecursionError as exc:
            raise ValueError("JSON nesting is too deep") from exc
        _validate_json_strings(parsed)
        return parsed

    def dumps(self, value, **kwargs):
        kwargs["allow_nan"] = False
        return super().dumps(value, **kwargs)


def is_clean_text(value, *, max_length=MAX_TEXT_LENGTH):
    return (
        isinstance(value, str)
        and len(value) <= max_length
        and value.isprintable()
    )


def harden(app):
    app.json = StrictJSONProvider(app)
    app.config.update(
        MAX_CONTENT_LENGTH=MAX_BODY_BYTES,
        MAX_FORM_MEMORY_SIZE=MAX_BODY_BYTES,
        MAX_FORM_PARTS=32,
    )

    @app.before_request
    def limit_request_target():
        if (
            len(request.path.encode("utf-8", errors="replace")) + len(request.query_string)
            > MAX_REQUEST_TARGET_BYTES
        ):
            return jsonify(
                error="request_target_too_large",
                message="Request path and query string are too large",
            ), 414
        if any(
            not is_clean_text(segment, max_length=MAX_PATH_SEGMENT_LENGTH)
            for segment in request.path.split("/")
        ):
            return jsonify(
                error="invalid_request_target",
                message="Path segments must be printable and at most 128 characters",
            ), 400
        if len(request.args) > MAX_QUERY_PARAMETERS:
            return jsonify(
                error="too_many_query_parameters",
                message="Too many query parameters",
            ), 400
        return None

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="request_too_large", message="Request body is too large"), 413
