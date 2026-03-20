import uuid
import logging
from datetime import datetime, date, time, timedelta
from flask import Blueprint, request
from app.database import SessionLocal
from app.models.availability import AvailabilityRule
from app.models.appointment import Appointment, AppointmentStatus
from app.models.practitioner import Practitioner
from app.auth import require_auth
from app.utils import json_response, validate_fields

availability_bp = Blueprint("availability", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["day_of_week", "start_time", "end_time", "slot_duration_minutes"]
DAYS = {0: "Monday", 1: "Tuesday", 2: "Wednesday",
        3: "Thursday", 4: "Friday", 5: "Saturday", 6: "Sunday"}


def _rule_to_dict(r: AvailabilityRule) -> dict:
    return {
        "id": r.id,
        "practitioner_id": r.practitioner_id,
        "day_of_week": r.day_of_week,
        "day_name": DAYS[r.day_of_week],
        "start_time": str(r.start_time),
        "end_time": str(r.end_time),
        "slot_duration_minutes": r.slot_duration_minutes,
        "is_active": r.is_active,
    }


def _parse_time(value: str):
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time(), None
        except ValueError:
            continue
    return None, "Invalid time format. Use HH:MM."


@availability_bp.route("/practitioners/<practitioner_id>/availability", methods=["POST"])
@require_auth
def create_availability(practitioner_id):
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    day = body["day_of_week"]
    if not isinstance(day, int) or day not in range(7):
        return json_response({"error": "day_of_week must be 0 (Monday) to 6 (Sunday)"}, 400)

    start_time, err = _parse_time(body["start_time"])
    if err:
        return json_response({"error": f"start_time: {err}"}, 400)

    end_time, err = _parse_time(body["end_time"])
    if err:
        return json_response({"error": f"end_time: {err}"}, 400)

    if end_time <= start_time:
        return json_response({"error": "end_time must be after start_time"}, 400)

    slot_duration = body["slot_duration_minutes"]
    if not isinstance(slot_duration, int) or slot_duration < 5:
        return json_response({"error": "slot_duration_minutes must be an integer >= 5"}, 400)

    db = SessionLocal()
    try:
        practitioner = db.query(Practitioner).filter(Practitioner.id == practitioner_id).first()
        if not practitioner:
            return json_response({"error": "Practitioner not found"}, 404)

        rule = AvailabilityRule(
            id=str(uuid.uuid4()),
            practitioner_id=practitioner_id,
            day_of_week=day,
            start_time=start_time,
            end_time=end_time,
            slot_duration_minutes=slot_duration,
            is_active=True,
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
        logger.info("Availability rule created: %s", rule.id)
        return json_response(_rule_to_dict(rule), 201)
    finally:
        db.close()


@availability_bp.route("/practitioners/<practitioner_id>/availability", methods=["GET"])
@require_auth
def list_availability(practitioner_id):
    db = SessionLocal()
    try:
        rules = db.query(AvailabilityRule).filter(
            AvailabilityRule.practitioner_id == practitioner_id,
            AvailabilityRule.is_active == True,
        ).order_by(AvailabilityRule.day_of_week).all()
        return json_response([_rule_to_dict(r) for r in rules])
    finally:
        db.close()


@availability_bp.route("/practitioners/<practitioner_id>/slots", methods=["GET"])
@require_auth
def get_slots(practitioner_id):
    date_str = request.args.get("date")
    if not date_str:
        return json_response({"error": "date query parameter is required (YYYY-MM-DD)"}, 400)

    try:
        target_date = date.fromisoformat(date_str)
    except ValueError:
        return json_response({"error": "Invalid date format. Use YYYY-MM-DD."}, 400)

    day_of_week = target_date.weekday()

    db = SessionLocal()
    try:
        practitioner = db.query(Practitioner).filter(Practitioner.id == practitioner_id).first()
        if not practitioner:
            return json_response({"error": "Practitioner not found"}, 404)

        rule = db.query(AvailabilityRule).filter(
            AvailabilityRule.practitioner_id == practitioner_id,
            AvailabilityRule.day_of_week == day_of_week,
            AvailabilityRule.is_active == True,
        ).first()

        if not rule:
            return json_response({
                "date": date_str,
                "day": DAYS[day_of_week],
                "slots": [],
                "message": "Practitioner is not available on this day",
            })

        # Generate all possible slots
        all_slots = []
        current = datetime.combine(target_date, rule.start_time)
        end     = datetime.combine(target_date, rule.end_time)

        while current + timedelta(minutes=rule.slot_duration_minutes) <= end:
            all_slots.append(current)
            current += timedelta(minutes=rule.slot_duration_minutes)

        # Remove booked slots
        booked = db.query(Appointment).filter(
            Appointment.practitioner_id == practitioner_id,
            Appointment.starts_at >= datetime.combine(target_date, time.min),
            Appointment.starts_at < datetime.combine(target_date, time.max),
            Appointment.status.in_([AppointmentStatus.pending, AppointmentStatus.confirmed]),
        ).all()

        booked_times = {a.starts_at.replace(tzinfo=None) for a in booked}
        free_slots   = [s for s in all_slots if s not in booked_times]

        return json_response({
            "date": date_str,
            "day": DAYS[day_of_week],
            "practitioner_id": practitioner_id,
            "slot_duration_minutes": rule.slot_duration_minutes,
            "total_slots": len(all_slots),
            "available_slots": len(free_slots),
            "slots": [s.isoformat() for s in free_slots],
        })
    finally:
        db.close()