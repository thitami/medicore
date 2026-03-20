import uuid
import logging
from flask import Blueprint, request
from app.database import SessionLocal
from app.models.patient import Patient
from app.auth import require_auth
from app.services.geocoding import geocode_address
from app.utils import json_response, validate_fields, parse_date, paginate

patients_bp = Blueprint("patients", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["first_name", "last_name", "birth_date", "email", "address"]


def _to_dict(p: Patient) -> dict:
    return {
        "id": p.id,
        "first_name": p.first_name,
        "last_name": p.last_name,
        "birth_date": str(p.birth_date),
        "email": p.email,
        "phone": p.phone,
        "address": p.address,
        "coordinates": {
            "latitude": p.latitude,
            "longitude": p.longitude,
            "geocoded": p.latitude is not None and p.longitude is not None,
        },
        "created_at": str(p.created_at),
        "updated_at": str(p.updated_at),
    }


@patients_bp.route("/patients", methods=["GET"])
@require_auth
def list_patients():
    page  = max(1, request.args.get("page", 1, type=int))
    limit = min(100, max(1, request.args.get("limit", 20, type=int)))
    db    = SessionLocal()
    try:
        total    = db.query(Patient).count()
        patients = db.query(Patient).order_by(Patient.created_at.desc()) \
                     .offset((page - 1) * limit).limit(limit).all()
        return json_response(paginate([_to_dict(p) for p in patients], page, limit, total))
    finally:
        db.close()


@patients_bp.route("/patients/<patient_id>", methods=["GET"])
@require_auth
def get_patient(patient_id):
    db = SessionLocal()
    try:
        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            return json_response({"error": "Patient not found"}, 404)
        return json_response(_to_dict(patient))
    finally:
        db.close()


@patients_bp.route("/patients", methods=["POST"])
@require_auth
def create_patient():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    birth_date, err = parse_date(body["birth_date"])
    if err:
        return json_response({"error": f"birth_date: {err}"}, 400)

    address = body["address"].strip()
    lat, lon = geocode_address(address)

    db = SessionLocal()
    try:
        existing = db.query(Patient).filter(Patient.email == body["email"]).first()
        if existing:
            return json_response({"error": "Email already registered"}, 409)

        patient = Patient(
            id=str(uuid.uuid4()),
            first_name=body["first_name"].strip(),
            last_name=body["last_name"].strip(),
            birth_date=birth_date,
            email=body["email"].strip().lower(),
            phone=body.get("phone", "").strip(),
            address=address,
            latitude=lat,
            longitude=lon,
        )
        db.add(patient)
        db.commit()
        db.refresh(patient)
        logger.info("Patient created: %s", patient.id)
        return json_response(_to_dict(patient), 201)
    finally:
        db.close()


@patients_bp.route("/patients/<patient_id>", methods=["PUT"])
@require_auth
def update_patient(patient_id):
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    db = SessionLocal()
    try:
        patient = db.query(Patient).filter(Patient.id == patient_id).first()
        if not patient:
            return json_response({"error": "Patient not found"}, 404)

        if "first_name" in body:
            patient.first_name = body["first_name"].strip()
        if "last_name" in body:
            patient.last_name = body["last_name"].strip()
        if "phone" in body:
            patient.phone = body["phone"].strip()
        if "birth_date" in body:
            birth_date, err = parse_date(body["birth_date"])
            if err:
                return json_response({"error": f"birth_date: {err}"}, 400)
            patient.birth_date = birth_date
        if "address" in body:
            address = body["address"].strip()
            if address != patient.address:
                lat, lon = geocode_address(address)
                patient.address = address
                patient.latitude = lat
                patient.longitude = lon

        db.commit()
        db.refresh(patient)
        logger.info("Patient updated: %s", patient.id)
        return json_response(_to_dict(patient))
    finally:
        db.close()