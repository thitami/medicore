import os
import pytest
import tempfile


# ── Fixture ───────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def setup_env():
    os.environ["DATABASE_URL"] = "postgresql://medicore:medicore@localhost:5432/medicore_test"
    os.environ["SECRET_KEY"]   = "testsecretkey"
    os.environ["ANTHROPIC_API_KEY"] = "placeholder"


@pytest.fixture
def client():
    import importlib
    import app.database
    import app

    importlib.reload(app.database)
    importlib.reload(app)

    flask_app = app.create_app()
    flask_app.config["TESTING"] = True

    with flask_app.test_client() as client:
        yield client

    # Clean up all tables between tests
    from app.database import engine
    from app.models import Patient, Practitioner, Appointment, AppointmentStatus
    from app.models.availability import AvailabilityRule
    from sqlalchemy import text
    with engine.connect() as conn:
        conn.execute(text("DELETE FROM appointments"))
        conn.execute(text("DELETE FROM availability_rules"))
        conn.execute(text("DELETE FROM patients"))
        conn.execute(text("DELETE FROM practitioners"))
        conn.commit()


# ── Helpers ───────────────────────────────────────────────────────────────────

def register(client, role="practitioner"):
    r = client.post("/auth/register", json={
        "email": f"{role}@test.com",
        "password": "secret",
        "role": role,
    })
    return r.get_json()["token"]


def make_practitioner(client, token, **overrides):
    payload = {
        "first_name": "Sarah",
        "last_name": "Connor",
        "specialty": "General Practice",
        "email": "sarah.connor@test.com",
        "address": "10 Downing Street, London, UK",
        **overrides,
    }
    return client.post("/practitioners",
                       json=payload,
                       headers={"Authorization": f"Bearer {token}"})


def make_patient(client, token, **overrides):
    payload = {
        "first_name": "John",
        "last_name": "Doe",
        "birth_date": "1990-01-15",
        "email": "john.doe@test.com",
        "address": "221B Baker Street, London, UK",
        **overrides,
    }
    return client.post("/patients",
                       json=payload,
                       headers={"Authorization": f"Bearer {token}"})


def make_availability(client, token, practitioner_id, **overrides):
    payload = {
        "day_of_week": 0,
        "start_time": "09:00",
        "end_time": "17:00",
        "slot_duration_minutes": 30,
        **overrides,
    }
    return client.post(f"/practitioners/{practitioner_id}/availability",
                       json=payload,
                       headers={"Authorization": f"Bearer {token}"})


def make_appointment(client, token, patient_id, practitioner_id, **overrides):
    payload = {
        "patient_id": patient_id,
        "practitioner_id": practitioner_id,
        "starts_at": "2026-04-07T09:00:00",
        "slot_duration_minutes": 30,
        "reason": "Checkup",
        **overrides,
    }
    return client.post("/appointments",
                       json=payload,
                       headers={"Authorization": f"Bearer {token}"})


# ── Health ────────────────────────────────────────────────────────────────────

def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.get_json()["status"] == "ok"


# ── Auth ──────────────────────────────────────────────────────────────────────

def test_register(client):
    r = client.post("/auth/register", json={
        "email": "test@test.com",
        "password": "secret",
        "role": "patient",
    })
    assert r.status_code == 201
    data = r.get_json()
    assert "token" in data
    assert data["role"] == "patient"


def test_register_invalid_role(client):
    r = client.post("/auth/register", json={
        "email": "test@test.com",
        "password": "secret",
        "role": "admin",
    })
    assert r.status_code == 400


def test_protected_route_without_token(client):
    r = client.get("/patients")
    assert r.status_code == 401


def test_protected_route_with_invalid_token(client):
    r = client.get("/patients", headers={"Authorization": "Bearer badtoken"})
    assert r.status_code == 401


# ── Practitioners ─────────────────────────────────────────────────────────────

def test_create_practitioner(client):
    token = register(client)
    r = make_practitioner(client, token)
    assert r.status_code == 201
    data = r.get_json()
    assert data["first_name"] == "Sarah"
    assert data["specialty"] == "General Practice"
    assert "coordinates" in data
    assert "geocoded" in data["coordinates"]


def test_create_practitioner_missing_field(client):
    token = register(client)
    r = client.post("/practitioners",
                    json={"first_name": "Sarah"},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400


def test_create_practitioner_duplicate_email(client):
    token = register(client)
    make_practitioner(client, token)
    r = make_practitioner(client, token)
    assert r.status_code == 409


def test_list_practitioners(client):
    token = register(client)
    make_practitioner(client, token)
    r = client.get("/practitioners",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.get_json()
    assert "data" in body
    assert "pagination" in body
    assert len(body["data"]) == 1


def test_get_practitioner(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = client.get(f"/practitioners/{pid}",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["id"] == pid


def test_get_practitioner_not_found(client):
    token = register(client)
    r = client.get("/practitioners/bad-id",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 404


def test_update_practitioner(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = client.put(f"/practitioners/{pid}",
                   json={"specialty": "Cardiology"},
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["specialty"] == "Cardiology"


# ── Patients ──────────────────────────────────────────────────────────────────

def test_create_patient(client):
    token = register(client, role="patient")
    r = make_patient(client, token)
    assert r.status_code == 201
    data = r.get_json()
    assert data["first_name"] == "John"
    assert "coordinates" in data


def test_create_patient_invalid_date(client):
    token = register(client, role="patient")
    r = make_patient(client, token, birth_date="not-a-date")
    assert r.status_code == 400


def test_create_patient_duplicate_email(client):
    token = register(client, role="patient")
    make_patient(client, token)
    r = make_patient(client, token)
    assert r.status_code == 409


def test_list_patients(client):
    token = register(client, role="patient")
    make_patient(client, token)
    r = client.get("/patients",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.get_json()
    assert len(body["data"]) == 1
    assert body["pagination"]["total"] == 1


def test_update_patient(client):
    token = register(client, role="patient")
    pid = make_patient(client, token).get_json()["id"]
    r = client.put(f"/patients/{pid}",
                   json={"first_name": "Jane"},
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["first_name"] == "Jane"


# ── Availability ──────────────────────────────────────────────────────────────

def test_create_availability(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = make_availability(client, token, pid)
    assert r.status_code == 201
    data = r.get_json()
    assert data["day_name"] == "Monday"
    assert data["slot_duration_minutes"] == 30


def test_create_availability_invalid_day(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = make_availability(client, token, pid, day_of_week=9)
    assert r.status_code == 400


def test_create_availability_invalid_time_range(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = make_availability(client, token, pid, start_time="17:00", end_time="09:00")
    assert r.status_code == 400


def test_get_slots(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    make_availability(client, token, pid)
    r = client.get(f"/practitioners/{pid}/slots?date=2026-04-06",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["total_slots"] == 16
    assert body["available_slots"] == 16


def test_get_slots_no_availability(client):
    token = register(client)
    pid = make_practitioner(client, token).get_json()["id"]
    r = client.get(f"/practitioners/{pid}/slots?date=2026-04-08",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    body = r.get_json()
    assert body["slots"] == []
    assert "message" in body


# ── Appointments ──────────────────────────────────────────────────────────────

def test_create_appointment(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient2@test.com").get_json()["id"]
    make_availability(client, token, prac_id)

    r = make_appointment(client, token, pat_id, prac_id)
    assert r.status_code == 201
    data = r.get_json()
    assert data["status"] == "pending"
    assert data["patient_id"] == pat_id
    assert data["practitioner_id"] == prac_id


def test_double_booking_rejected(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient3@test.com").get_json()["id"]
    make_availability(client, token, prac_id)

    make_appointment(client, token, pat_id, prac_id)
    r = make_appointment(client, token, pat_id, prac_id)
    assert r.status_code == 409
    assert "already booked" in r.get_json()["error"]


def test_confirm_appointment(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient4@test.com").get_json()["id"]
    make_availability(client, token, prac_id)

    appt_id = make_appointment(client, token, pat_id, prac_id).get_json()["id"]
    r = client.put(f"/appointments/{appt_id}/confirm",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["status"] == "confirmed"


def test_cancel_appointment(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient5@test.com").get_json()["id"]
    make_availability(client, token, prac_id)

    appt_id = make_appointment(client, token, pat_id, prac_id).get_json()["id"]
    r = client.put(f"/appointments/{appt_id}/cancel",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.get_json()["status"] == "cancelled"


def test_cancel_already_cancelled(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient6@test.com").get_json()["id"]
    make_availability(client, token, prac_id)

    appt_id = make_appointment(client, token, pat_id, prac_id).get_json()["id"]
    client.put(f"/appointments/{appt_id}/cancel",
               headers={"Authorization": f"Bearer {token}"})
    r = client.put(f"/appointments/{appt_id}/cancel",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 422


def test_list_appointments_filter_by_patient(client):
    token = register(client)
    prac_id = make_practitioner(client, token).get_json()["id"]
    pat_id  = make_patient(client, token, email="patient7@test.com").get_json()["id"]
    make_availability(client, token, prac_id)
    make_appointment(client, token, pat_id, prac_id)

    r = client.get(f"/appointments?patient_id={pat_id}",
                   headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert len(r.get_json()["data"]) == 1


# ── Triage ────────────────────────────────────────────────────────────────────

def test_triage_missing_symptoms(client):
    token = register(client, role="patient")
    r = client.post("/triage",
                    json={},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400


def test_triage_empty_symptoms(client):
    token = register(client, role="patient")
    r = client.post("/triage",
                    json={"symptoms": []},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400


def test_triage_invalid_symptoms_type(client):
    token = register(client, role="patient")
    r = client.post("/triage",
                    json={"symptoms": "fever"},
                    headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400

# ── Nearby Practitioners ──────────────────────────────────────────────────────

def test_nearby_practitioners_found(client):
    token = register(client)
    # Create practitioner with known London coordinates
    make_practitioner(client, token)

    # Search near 10 Downing Street
    r = client.get(
        "/practitioners/nearby?lat=51.5074&lng=-0.1278&radius=10",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    body = r.get_json()
    assert "data" in body
    assert "total" in body
    assert "search" in body
    assert body["search"]["radius_km"] == 10.0


def test_nearby_practitioners_missing_params(client):
    token = register(client)
    r = client.get(
        "/practitioners/nearby",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 400


def test_nearby_practitioners_invalid_params(client):
    token = register(client)
    r = client.get(
        "/practitioners/nearby?lat=notanumber&lng=-0.1278",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 400


def test_nearby_practitioners_distance_sorted(client):
    token = register(client)
    make_practitioner(client, token)
    make_practitioner(client, token,
                      email="far@test.com",
                      address="Edinburgh, Scotland, UK")

    r = client.get(
        "/practitioners/nearby?lat=51.5074&lng=-0.1278&radius=1000",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    data = r.get_json()["data"]
    if len(data) > 1:
        # Verify sorted by distance ascending
        distances = [p["distance_km"] for p in data]
        assert distances == sorted(distances)


# ── ICD-10 Coding ─────────────────────────────────────────────────────────────

def test_icd10_coding_success(client):
    token = register(client)
    r = client.post(
        "/coding/icd10",
        json={
            "description": "chest pain and shortness of breath",
            "context": "52 year old male",
        },
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    body = r.get_json()
    assert "description" in body
    assert "result" in body
    assert "codes" in body["result"]
    assert len(body["result"]["codes"]) > 0
    assert "disclaimer" in body["result"]


def test_icd10_coding_missing_description(client):
    token = register(client)
    r = client.post(
        "/coding/icd10",
        json={"context": "some context"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 400


def test_icd10_coding_description_too_short(client):
    token = register(client)
    r = client.post(
        "/coding/icd10",
        json={"description": "ab"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 400


def test_icd10_coding_no_context(client):
    token = register(client)
    r = client.post(
        "/coding/icd10",
        json={"description": "fever and headache"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    body = r.get_json()
    assert "codes" in body["result"]


def test_icd10_code_structure(client):
    token = register(client)
    r = client.post(
        "/coding/icd10",
        json={"description": "chest pain and dizziness"},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert r.status_code == 200
    codes = r.get_json()["result"]["codes"]
    for code in codes:
        assert "code" in code
        assert "description" in code
        assert "confidence" in code
        assert code["confidence"] in ("high", "moderate", "low")