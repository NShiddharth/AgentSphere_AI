import hmac
import logging
import re
from functools import wraps
from typing import Any

from flask import current_app, jsonify, request

from app.config import Config

logger = logging.getLogger(__name__)

_USER_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def validate_user_id(user_id: Any) -> str:
    """Validate and normalize an authenticated user_id supplied by Spring Boot."""
    if isinstance(user_id, bool) or user_id is None:
        raise ValueError("Authenticated user_id is required.")

    if isinstance(user_id, int):
        if user_id <= 0:
            raise ValueError("user_id must be a positive identifier.")
        normalized = str(user_id)
    elif isinstance(user_id, str):
        normalized = user_id.strip()
    else:
        raise ValueError("user_id must be a valid string or positive integer.")

    if not normalized or not _USER_ID_PATTERN.fullmatch(normalized):
        raise ValueError(
            "user_id must be 1-128 characters containing only letters, digits, '-' or '_'."
        )

    return normalized


def require_internal_service_auth(view_func):
    """Fail-closed internal service token guard for Spring Boot -> Flask requests."""

    @wraps(view_func)
    def wrapper(*args, **kwargs):
        if "INTERNAL_SERVICE_TOKEN" in current_app.config:
            expected_token = str(current_app.config.get("INTERNAL_SERVICE_TOKEN") or "").strip()
        else:
            expected_token = str(Config.INTERNAL_SERVICE_TOKEN or "").strip()

        if not expected_token:
            logger.error("Internal service authentication token is not configured.")
            return jsonify({"error": "Internal service authentication is not configured."}), 503

        header_name = current_app.config.get(
            "INTERNAL_SERVICE_HEADER",
            Config.INTERNAL_SERVICE_HEADER,
        )
        provided_token = (request.headers.get(header_name) or "").strip()

        if not provided_token:
            logger.warning("Rejected internal request with missing service token.")
            return jsonify({"error": "Unauthorized internal service request."}), 401

        if not hmac.compare_digest(
            provided_token.encode("utf-8"),
            expected_token.encode("utf-8"),
        ):
            logger.warning("Rejected internal request with invalid service token.")
            return jsonify({"error": "Forbidden internal service request."}), 403

        return view_func(*args, **kwargs)

    return wrapper
