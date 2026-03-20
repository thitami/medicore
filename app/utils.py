import json
from math import ceil
from datetime import datetime
from typing import List, Optional, Tuple

from flask import Response


def json_response(data, status: int = 200) -> Response:
    return Response(
        json.dumps(data, ensure_ascii=False, default=str),
        status=status,
        mimetype="application/json",
    )


def validate_fields(body: dict, required: List[str]) -> Optional[str]:
    for field in required:
        val = body.get(field)
        if val is None:
            return f"Missing required field: '{field}'"
        if isinstance(val, str) and not val.strip():
            return f"Field '{field}' must not be blank"
    return None


def parse_date(value: str) -> Tuple[Optional[str], Optional[str]]:
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            dt = datetime.strptime(value.strip(), fmt)
            return dt.strftime("%Y-%m-%d"), None
        except ValueError:
            continue
    return None, "Invalid date format. Use YYYY-MM-DD."


def paginate(rows: list, page: int, limit: int, total: int) -> dict:
    return {
        "data": rows,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "pages": ceil(total / limit) if total > 0 else 1,
        }
    }