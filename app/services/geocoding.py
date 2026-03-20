import json
import logging
import urllib.parse
import urllib.request
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "MediCore/1.0"
TIMEOUT = 5


def geocode_address(address: str) -> Tuple[Optional[float], Optional[float]]:
    if not address or not address.strip():
        return None, None

    params = urllib.parse.urlencode({"q": address, "format": "json", "limit": 1})
    url = f"{NOMINATIM_URL}?{params}"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode())
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"])
            logger.warning("No geocoding results for: %s", address)
    except Exception as exc:
        logger.warning("Geocoding failed for '%s': %s", address, exc)

    return None, None