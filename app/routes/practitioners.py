import uuid
import logging
from flask import Blueprint, request
from app.database import SessionLocal
from app.models.practitioner import Practitioner
from app.auth import require_auth
from app.services.geocoding import geocode_address
from app.utils import json_response, validate_fields, paginate
from math import cos, pi

practitioners_bp = Blueprint("practitioners", __name__)
logger = logging.getLogger(__name__)

REQUIRED = ["first_name", "last_name", "specialty", "email", "address"]


def _to_dict(p: Practitioner) -> dict:
    return {
        "id": p.id,
        "first_name": p.first_name,
        "last_name": p.last_name,
        "specialty": p.specialty,
        "email": p.email,
        "phone": p.phone,
        "address": p.address,
        "bio": p.bio,
        "coordinates": {
            "latitude": p.latitude,
            "longitude": p.longitude,
            "geocoded": p.latitude is not None and p.longitude is not None,
        },
        "created_at": str(p.created_at),
        "updated_at": str(p.updated_at),
    }


@practitioners_bp.route("/practitioners", methods=["GET"])
@require_auth
def list_practitioners():
    page  = max(1, request.args.get("page", 1, type=int))
    limit = min(100, max(1, request.args.get("limit", 20, type=int)))
    db    = SessionLocal()
    try:
        total = db.query(Practitioner).count()
        practitioners = db.query(Practitioner) \
                          .order_by(Practitioner.created_at.desc()) \
                          .offset((page - 1) * limit).limit(limit).all()
        return json_response(paginate([_to_dict(p) for p in practitioners], page, limit, total))
    finally:
        db.close()


@practitioners_bp.route("/practitioners/<practitioner_id>", methods=["GET"])
@require_auth
def get_practitioner(practitioner_id):
    db = SessionLocal()
    try:
        practitioner = db.query(Practitioner).filter(Practitioner.id == practitioner_id).first()
        if not practitioner:
            return json_response({"error": "Practitioner not found"}, 404)
        return json_response(_to_dict(practitioner))
    finally:
        db.close()


@practitioners_bp.route("/practitioners", methods=["POST"])
@require_auth
def create_practitioner():
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    error = validate_fields(body, REQUIRED)
    if error:
        return json_response({"error": error}, 400)

    address = body["address"].strip()
    lat, lon = geocode_address(address)

    db = SessionLocal()
    try:
        existing = db.query(Practitioner).filter(Practitioner.email == body["email"]).first()
        if existing:
            return json_response({"error": "Email already registered"}, 409)

        practitioner = Practitioner(
            id=str(uuid.uuid4()),
            first_name=body["first_name"].strip(),
            last_name=body["last_name"].strip(),
            specialty=body["specialty"].strip(),
            email=body["email"].strip().lower(),
            phone=body.get("phone", "").strip(),
            address=address,
            latitude=lat,
            longitude=lon,
            bio=body.get("bio", "").strip(),
        )
        db.add(practitioner)
        db.commit()
        db.refresh(practitioner)
        logger.info("Practitioner created: %s", practitioner.id)
        return json_response(_to_dict(practitioner), 201)
    finally:
        db.close()


@practitioners_bp.route("/practitioners/<practitioner_id>", methods=["PUT"])
@require_auth
def update_practitioner(practitioner_id):
    body = request.get_json(silent=True)
    if not body:
        return json_response({"error": "Request body must be valid JSON"}, 400)

    db = SessionLocal()
    try:
        practitioner = db.query(Practitioner).filter(Practitioner.id == practitioner_id).first()
        if not practitioner:
            return json_response({"error": "Practitioner not found"}, 404)

        if "first_name" in body:
            practitioner.first_name = body["first_name"].strip()
        if "last_name" in body:
            practitioner.last_name = body["last_name"].strip()
        if "specialty" in body:
            practitioner.specialty = body["specialty"].strip()
        if "phone" in body:
            practitioner.phone = body["phone"].strip()
        if "bio" in body:
            practitioner.bio = body["bio"].strip()
        if "address" in body:
            address = body["address"].strip()
            if address != practitioner.address:
                lat, lon = geocode_address(address)
                practitioner.address = address
                practitioner.latitude = lat
                practitioner.longitude = lon

        db.commit()
        db.refresh(practitioner)
        logger.info("Practitioner updated: %s", practitioner.id)
        return json_response(_to_dict(practitioner))
    finally:
        db.close()

def _haversine(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    R = 6371  # Earth radius in km
    lat1, lng1, lat2, lng2 = map(lambda x: x * pi / 180, [lat1, lng1, lat2, lng2])
    dlat = lat2 - lat1
    dlng = lng2 - lng1
    a = (dlat/2)**2 + cos(lat1) * cos(lat2) * (dlng/2)**2
    return R * 2 * (a**0.5 / (1 - a)**0.5 if a < 1 else 1)

@practitioners_bp.route("/practitioners/nearby", methods=["GET"])
@require_auth
def nearby_practitioners():
    try:
        lat    = float(request.args.get("lat"))
        lng    = float(request.args.get("lng"))
        radius = float(request.args.get("radius", 10))
    except (TypeError, ValueError):
        return json_response({"error": "lat and lng are required and must be numbers"}, 400)

    db = SessionLocal()
    try:
        lat_delta = radius / 111.0
        lng_delta = radius / (111.0 * abs(cos(lat * pi / 180)) + 0.0001)

        practitioners = db.query(Practitioner).filter(
            Practitioner.latitude.between(lat - lat_delta, lat + lat_delta),
            Practitioner.longitude.between(lng - lng_delta, lng + lng_delta),
            Practitioner.latitude.isnot(None),
            Practitioner.longitude.isnot(None),
        ).all()

        # Calculate exact distance for each and sort by nearest
        results = []
        for p in practitioners:
            dist = _haversine(lat, lng, p.latitude, p.longitude)
            d = _to_dict(p)
            d["distance_km"] = round(dist, 2)
            results.append(d)

        results.sort(key=lambda x: x["distance_km"])

        return json_response({
            "search": {"lat": lat, "lng": lng, "radius_km": radius},
            "total": len(results),
            "data": results,
        })
    finally:
        db.close()