import uuid
import logging
from flask import Blueprint, request
from app.auth import require_auth
from app.services.triage import assess_symptoms
from app.utils import json_response, validate_fields

triage_bp = Blueprint("triage", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["symptoms"]


@triage_bp.route("/triage", methods=["POST"])
@require_auth
def triage():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    symptoms = body["symptoms"]
    if not isinstance(symptoms, list) or len(symptoms) == 0:
        return json_response({"error": "symptoms must be a non-empty list"}, 400)

    patient_age = body.get("patient_age")
    patient_sex = body.get("patient_sex")

    result = assess_symptoms(
        symptoms=symptoms,
        patient_age=patient_age,
        patient_sex=patient_sex,
    )

    if "error" in result:
        return json_response({"error": result["error"]}, 502)

    logger.info("Triage completed for %d symptoms, urgency: %s",
                len(symptoms), result.get("urgency"))

    return json_response({
        "id": str(uuid.uuid4()),
        "symptoms": symptoms,
        "patient_age": patient_age,
        "patient_sex": patient_sex,
        "assessment": result,
    }, 201)


@triage_bp.route("/triage/specialties", methods=["GET"])
@require_auth
def suggest_specialty():
    symptoms = request.args.getlist("symptom")
    if not symptoms:
        return json_response({"error": "At least one symptom query param is required"}, 400)

    result = assess_symptoms(symptoms=symptoms)
    if "error" in result:
        return json_response({"error": result["error"]}, 502)

    return json_response({
        "symptoms": symptoms,
        "recommended_specialties": result.get("recommended_specialties", []),
    })