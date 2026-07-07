import uuid
from aiohttp import web

COOKIE_NAME = "user_session_id"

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
