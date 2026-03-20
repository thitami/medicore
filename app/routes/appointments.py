import uuid
import logging
from datetime import datetime, timezone
from flask import Blueprint, request
from sqlalchemy import and_
from app.database import SessionLocal
from app.models.appointment import Appointment, AppointmentStatus
from app.models.patient import Patient
from app.models.practitioner import Practitioner
from app.auth import require_auth
from app.utils import json_response, validate_fields, paginate

appointments_bp = Blueprint("appointments", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["patient_id", "practitioner_id", "starts_at", "slot_duration_minutes"]


def _to_dict(a: Appointment) -> dict:
    return {
        "id": a.id,
        "patient_id": a.patient_id,
        "practitioner_id": a.practitioner_id,
        "starts_at": str(a.starts_at),
        "ends_at": str(a.ends_at),
        "status": a.status,
        "reason": a.reason,
        "notes": a.notes,
        "created_at": str(a.created_at),
        "updated_at": str(a.updated_at),
    }


@appointments_bp.route("/appointments", methods=["GET"])
@require_auth
def list_appointments():
    page            = max(1, request.args.get("page", 1, type=int))
    limit           = min(100, max(1, request.args.get("limit", 20, type=int)))
    patient_id      = request.args.get("patient_id")
    practitioner_id = request.args.get("practitioner_id")

    db = SessionLocal()
    try:
        query = db.query(Appointment)
        if patient_id:
            query = query.filter(Appointment.patient_id == patient_id)
        if practitioner_id:
            query = query.filter(Appointment.practitioner_id == practitioner_id)

        total        = query.count()
        appointments = query.order_by(Appointment.starts_at.desc()) \
                            .offset((page - 1) * limit).limit(limit).all()
        return json_response(paginate([_to_dict(a) for a in appointments], page, limit, total))
    finally:
        db.close()


@appointments_bp.route("/appointments/<appointment_id>", methods=["GET"])
@require_auth
def get_appointment(appointment_id):
    db = SessionLocal()
    try:
        appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
        if not appointment:
            return json_response({"error": "Appointment not found"}, 404)
        return json_response(_to_dict(appointment))
    finally:
        db.close()


@appointments_bp.route("/appointments", methods=["POST"])
@require_auth
def create_appointment():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    try:
        starts_at       = datetime.fromisoformat(body["starts_at"])
        slot_duration   = int(body["slot_duration_minutes"])
        ends_at         = starts_at + __import__("datetime").timedelta(minutes=slot_duration)
    except (ValueError, TypeError):
        return json_response({"error": "Invalid starts_at format. Use ISO 8601."}, 400)

    if starts_at < datetime.now():
        return json_response({"error": "Appointment must be in the future"}, 400)

    db = SessionLocal()
    try:
        patient = db.query(Patient).filter(Patient.id == body["patient_id"]).first()
        if not patient:
            return json_response({"error": "Patient not found"}, 404)

        practitioner = db.query(Practitioner).filter(
            Practitioner.id == body["practitioner_id"]
        ).first()
        if not practitioner:
            return json_response({"error": "Practitioner not found"}, 404)

        # Atomic double-booking check using SELECT FOR UPDATE
        conflict = db.query(Appointment).filter(
            and_(
                Appointment.practitioner_id == body["practitioner_id"],
                Appointment.status.in_([AppointmentStatus.pending, AppointmentStatus.confirmed]),
                Appointment.starts_at < ends_at,
                Appointment.ends_at > starts_at,
            )
        ).with_for_update().first()

        if conflict:
            return json_response({"error": "This slot is already booked"}, 409)

        appointment = Appointment(
            id=str(uuid.uuid4()),
            patient_id=body["patient_id"],
            practitioner_id=body["practitioner_id"],
            starts_at=starts_at,
            ends_at=ends_at,
            status=AppointmentStatus.pending,
            reason=body.get("reason", ""),
            notes=body.get("notes", ""),
        )
        db.add(appointment)
        db.commit()
        db.refresh(appointment)
        logger.info("Appointment created: %s", appointment.id)
        return json_response(_to_dict(appointment), 201)
    finally:
        db.close()


@appointments_bp.route("/appointments/<appointment_id>/confirm", methods=["PUT"])
@require_auth
def confirm_appointment(appointment_id):
    db = SessionLocal()
    try:
        appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
        if not appointment:
            return json_response({"error": "Appointment not found"}, 404)
        if appointment.status != AppointmentStatus.pending:
            return json_response({"error": "Only pending appointments can be confirmed"}, 422)

        appointment.status = AppointmentStatus.confirmed
        db.commit()
        db.refresh(appointment)
        logger.info("Appointment confirmed: %s", appointment_id)
        return json_response(_to_dict(appointment))
    finally:
        db.close()


@appointments_bp.route("/appointments/<appointment_id>/cancel", methods=["PUT"])
@require_auth
def cancel_appointment(appointment_id):
    db = SessionLocal()
    try:
        appointment = db.query(Appointment).filter(Appointment.id == appointment_id).first()
        if not appointment:
            return json_response({"error": "Appointment not found"}, 404)
        if appointment.status == AppointmentStatus.cancelled:
            return json_response({"error": "Appointment is already cancelled"}, 422)
        if appointment.status == AppointmentStatus.completed:
            return json_response({"error": "Completed appointments cannot be cancelled"}, 422)

        appointment.status = AppointmentStatus.cancelled
        db.commit()
        db.refresh(appointment)
        logger.info("Appointment cancelled: %s", appointment_id)
        return json_response(_to_dict(appointment))
    finally:
        db.close()