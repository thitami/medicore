import uuid
import logging
from flask import Blueprint, request
from app.database import SessionLocal
from app.models.patient import Patient
from app.models.practitioner import Practitioner
from app.auth import generate_token
from app.utils import json_response, validate_fields

auth_bp = Blueprint("auth", __name__)
logger = logging.getLogger(__name__)

REQUIRED_REGISTER = ["email", "password", "role"]


@auth_bp.route("/auth/register", methods=["POST"])
def register():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED_REGISTER)
    if error:
        return json_response({"error": error}, 400)

    role = body["role"].lower()
    if role not in ("patient", "practitioner"):
        return json_response({"error": "role must be patient or practitioner"}, 400)

    db = SessionLocal()
    try:
        user_id = str(uuid.uuid4())
        token = generate_token(user_id, role)
        return json_response({"token": token, "user_id": user_id, "role": role}, 201)
    finally:
        db.close()


@auth_bp.route("/auth/login", methods=["POST"])
def login():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, ["email", "password", "role"])
    if error:
        return json_response({"error": error}, 400)

    role = body["role"].lower()
    if role not in ("patient", "practitioner"):
        return json_response({"error": "role must be patient or practitioner"}, 400)

    # Simplified for MVP — in production verify against hashed password in DB
    user_id = str(uuid.uuid4())
    token = generate_token(user_id, role)
    return json_response({"token": token, "user_id": user_id, "role": role}, 200)