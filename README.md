# MediCore

An open source healthcare API toolkit built with Python, Flask, and PostgreSQL.
Self-host in minutes with Docker.

## Features

- Appointment scheduling with atomic double-booking prevention
- AI-powered symptom triage via Claude
- AI-powered ICD-10 medical coding via Claude
- Practitioner and patient management with automatic geocoding
- Nearby practitioner search with distance calculation
- Availability rules and slot generation
- JWT authentication
- Paginated list endpoints
- Mock mode for development without API credits
- Fully tested

## Stack

| Layer       | Technology              | Reason                              |
|-------------|-------------------------|-------------------------------------|
| Language    | Python 3.11             | Clean, expressive, strong ecosystem |
| Framework   | Flask                   | Lightweight, no REST framework      |
| Database    | PostgreSQL              | Production-grade, strong concurrency|
| ORM         | SQLAlchemy              | Clean model definitions             |
| Auth        | JWT                     | Stateless, cross-device friendly    |
| AI          | Claude (Anthropic)      | Symptom triage                      |
| Geocoding   | OpenStreetMap Nominatim | Free, no API key needed             |
| Docker      | docker-compose          | One command setup                   |

## Quick Start

1. Clone the repository

       git clone https://github.com/yourusername/medicore.git
       cd medicore

2. Create your environment file

       cp .env.example .env

   Edit .env and fill in your values:

       DATABASE_URL=postgresql://medicore:medicore@localhost:5432/medicore
       SECRET_KEY=your-secret-key-here
       ANTHROPIC_API_KEY=your-anthropic-api-key-here

3. Start PostgreSQL via Docker

       docker-compose up db -d

4. Create a virtual environment and install dependencies

       python3 -m venv .venv
       source .venv/bin/activate
       pip install -r requirements.txt

5. Run the server

       python3 run.py

   API is now running at http://localhost:5000

## Run with Docker (full stack)

       docker-compose up --build

## Running Tests

       source .venv/bin/activate
       python3 -m pytest tests/ -v

## API Reference

### Authentication

All endpoints except /health require a Bearer token.

       POST /auth/register    register and receive a JWT token
       POST /auth/login       login and receive a JWT token

Payload:

       { "email": "...", "password": "...", "role": "patient|practitioner" }

Include the token in all subsequent requests:

       Authorization: Bearer <token>

### Practitioners

       GET    /practitioners                     list all practitioners
       POST   /practitioners                     create a practitioner
       GET    /practitioners/:id                 get a practitioner
       PUT    /practitioners/:id                 update a practitioner
       GET    /practitioners/nearby?lat=&lng=    find nearby practitioners

### Patients

       GET    /patients                          list all patients
       POST   /patients                          create a patient
       GET    /patients/:id                      get a patient
       PUT    /patients/:id                      update a patient

### Availability

       POST   /practitioners/:id/availability    define a recurring schedule
       GET    /practitioners/:id/availability    list availability rules
       GET    /practitioners/:id/slots?date=     get available slots for a date

Availability payload:

       {
         "day_of_week": 0,
         "start_time": "09:00",
         "end_time": "17:00",
         "slot_duration_minutes": 30
       }

day_of_week: 0 = Monday, 6 = Sunday

### Appointments

       GET    /appointments                      list appointments
       GET    /appointments?patient_id=          filter by patient
       GET    /appointments?practitioner_id=     filter by practitioner
       POST   /appointments                      book an appointment
       PUT    /appointments/:id/confirm          confirm an appointment
       PUT    /appointments/:id/cancel           cancel an appointment

Booking payload:

       {
         "patient_id": "uuid",
         "practitioner_id": "uuid",
         "starts_at": "2026-04-07T09:00:00",
         "slot_duration_minutes": 30,
         "reason": "Annual checkup"
       }

Appointments are atomically booked — double booking is prevented at the
database level using SELECT FOR UPDATE.

### Triage

       POST   /triage                            AI symptom assessment
       GET    /triage/specialties?symptom=       suggest specialties for symptoms

Triage payload:

       {
         "symptoms": ["fever", "cough", "fatigue"],
         "patient_age": 45,
         "patient_sex": "male"
       }

Response includes urgency level, possible conditions, red flags, recommended
specialties, and a plain English recommendation. Powered by Claude.

### Nearby Practitioners

       GET /practitioners/nearby?lat=&lng=&radius=

Returns practitioners within the specified radius, sorted by distance.

Parameters:

       lat       latitude of search center (required)
       lng       longitude of search center (required)
       radius    search radius in km (optional, default 10)

Response includes distance_km for each practitioner.

### Medical Coding

       POST /coding/icd10    map clinical description to ICD-10 codes

Payload:

       {
         "description": "chest pain and shortness of breath",
         "context": "52 year old male, no prior cardiac history"
       }

Response includes ICD-10 codes with confidence levels and clinical notes.
Powered by Claude. Always verify codes with a qualified medical coder before
use in billing or records.

## Project Structure

       medicore/
       ├── app/
       │   ├── __init__.py            # app factory + error handlers
       │   ├── database.py            # SQLAlchemy engine + session
       │   ├── auth.py                # JWT generation + middleware
       │   ├── utils.py               # shared helpers + pagination
       │   ├── models/
       │   │   ├── patient.py
       │   │   ├── practitioner.py
       │   │   ├── appointment.py
       │   │   └── availability.py
       │   ├── routes/
       │   │   ├── auth.py
       │   │   ├── patients.py
       │   │   ├── practitioners.py
       │   │   ├── appointments.py
       │   │   ├── availability.py
       │   │   └── triage.py
       │   └── services/
       │       ├── triage.py          # Claude integration
       │       └── geocoding.py       # OpenStreetMap Nominatim
       ├── tests/
       │   └── test_api.py
       ├── Dockerfile
       ├── docker-compose.yml
       ├── requirements.txt
       ├── .env.example
       └── .gitignore

## Key Design Decisions

Atomic appointments: Bookings use SELECT FOR UPDATE to lock the slot row
during the transaction, preventing double bookings even under concurrent load.

Geocoding on write: Coordinates are resolved once when an address is created
or changed, never on read. Fails gracefully with null coordinates if the
service is unavailable.

JWT stateless auth: Tokens are self-contained and verified without a database
lookup on every request.

Services layer: Business logic lives in app/services/, keeping routes thin
and focused on HTTP concerns only.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Write tests for your changes
4. Make sure all tests pass
5. Open a pull request

## License

MIT