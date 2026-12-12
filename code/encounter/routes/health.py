from flask import Blueprint, jsonify

# Blueprint containing the health check endpoint for the Encounter service.
health_bp = Blueprint("health", __name__)

# GET /health
@health_bp.get("/health")
def health():
    return jsonify({"status": "ok", "service": "encounter"}), 200
