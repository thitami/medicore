import os
import jwt
import logging
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask import request, g
from app.utils import json_response

logger = logging.getLogger(__name__)

SECRET_KEY = os.environ.get("SECRET_KEY", "changeme")
ALGORITHM  = "HS256"
TOKEN_TTL  = timedelta(hours=24)


def generate_token(user_id: str, role: str) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + TOKEN_TTL,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get("Authorization")
        if not auth_header or not auth_header.startswith("Bearer "):
            return json_response({"error": "Missing or invalid Authorization header"}, 401)

        token = auth_header.split(" ")[1]
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            g.user_id = payload["sub"]
            g.user_role = payload["role"]
        except jwt.ExpiredSignatureError:
            return json_response({"error": "Token expired"}, 401)
        except jwt.InvalidTokenError:
            return json_response({"error": "Invalid token"}, 401)

        return f(*args, **kwargs)
    return decorated


def require_role(role: str):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(g, "user_role") or g.user_role != role:
                return json_response({"error": "Insufficient permissions"}, 403)
            return f(*args, **kwargs)
        return decorated
    return decorator