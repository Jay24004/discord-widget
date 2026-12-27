import base64
import hashlib
import hmac
import json
import secrets
import uuid
from aiohttp import web
from config import ENCRYPTION_KEY

COOKIE_NAME = "user_session_id"
ROOM_COOKIE_NAME = "room_guest_session"
_SIGNING_KEY = (ENCRYPTION_KEY or "").encode("utf-8")


def set_session_cookie(response: web.Response, user_uuid: str):
    """Sets an HttpOnly session cookie storing the user's UUID."""
    response.set_cookie(
        COOKIE_NAME,
        str(user_uuid),
        max_age=30 * 24 * 3600,  # 30 days
        httponly=True,
        samesite="Lax"
    )


def get_session_user(request: web.Request) -> str | None:
    """Retrieves and validates the user UUID from the session cookie."""
    val = request.cookies.get(COOKIE_NAME)
    if not val:
        return None
    try:
        # Validate UUID format
        return str(uuid.UUID(val))
    except (ValueError, TypeError, AttributeError):
        return None


def clear_session_cookie(response: web.Response):
    """Clears the session cookie on logout."""
    response.del_cookie(COOKIE_NAME)


def hash_room_password(password: str) -> str:
    """Hashes a room password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${digest}"


def verify_room_password(password: str, stored_hash: str) -> bool:
    """Verifies a room password against a stored PBKDF2 hash."""
    if not password or not stored_hash or "$" not in stored_hash:
        return False
    salt, expected = stored_hash.split("$", 1)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return hmac.compare_digest(digest, expected)


def _sign_payload(payload_b64: str) -> str:
    return hmac.new(_SIGNING_KEY, payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()


def get_guest_session(request: web.Request) -> dict:
    """Reads and verifies the signed guest room session cookie."""
    raw = request.cookies.get(ROOM_COOKIE_NAME)
    if not raw or "." not in raw:
        return {"guest_id": None, "rooms": {}}
    payload_b64, sig = raw.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign_payload(payload_b64)):
        return {"guest_id": None, "rooms": {}}
    try:
        data = json.loads(base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8"))
        if not isinstance(data, dict):
            return {"guest_id": None, "rooms": {}}
        return {
            "guest_id": data.get("guest_id"),
            "rooms": data.get("rooms") if isinstance(data.get("rooms"), dict) else {},
        }
    except Exception:
        return {"guest_id": None, "rooms": {}}


def set_guest_room_access(response: web.Response, request: web.Request, code: str, nickname: str) -> str:
    """Grants guest access to a room code in a signed HttpOnly cookie."""
    session = get_guest_session(request)
    guest_id = session.get("guest_id") or str(uuid.uuid4())
    rooms = dict(session.get("rooms") or {})
    rooms[code.strip().upper()] = (nickname or "Guest").strip()[:30] or "Guest"

    payload_bytes = json.dumps({"guest_id": guest_id, "rooms": rooms}).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(payload_bytes).decode("utf-8")
    token = f"{payload_b64}.{_sign_payload(payload_b64)}"
    response.set_cookie(
        ROOM_COOKIE_NAME,
        token,
        max_age=7 * 24 * 3600,
        httponly=True,
        samesite="Lax",
    )
    return guest_id
