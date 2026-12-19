from flask import Blueprint, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def health_check():
    return jsonify({
        "application": "AgentSphere AI Service",
        "message": "Flask AI microservice is running successfully",
        "status": "UP"
    }), 200
