import logging
from flask import Blueprint, request
from app.auth import require_auth
from app.services.coding import get_icd10_codes
from app.utils import json_response, validate_fields

coding_bp = Blueprint("coding", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["description"]


@coding_bp.route("/coding/icd10", methods=["POST"])
@require_auth
def icd10():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    description = body["description"].strip()
    if len(description) < 3:
        return json_response({"error": "description must be at least 3 characters"}, 400)

    context = body.get("context", "")

    result = get_icd10_codes(description=description, context=context)

    if "error" in result:
        return json_response({"error": result["error"]}, 502)

    logger.info("ICD-10 coding completed for: %s", description[:50])

    return json_response({
        "description": description,
        "context": context,
        "result": result,
    })