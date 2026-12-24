"""Signed, expiring tokens for e-mail links (verification, password reset, unsubscribe)."""
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

import config


def _serializer(purpose: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(config.SECRET_KEY, salt="faceskin-" + purpose)


def make(purpose: str, user_id: int, extra: str = "") -> str:
    return _serializer(purpose).dumps({"u": user_id, "x": extra})


def read(purpose: str, token: str, max_age: int):
    """Return (user_id, extra) or None when the token is wrong or expired."""
    try:
        data = _serializer(purpose).loads(token, max_age=max_age)
        return int(data["u"]), data.get("x", "")
    except (BadSignature, SignatureExpired, KeyError, TypeError, ValueError):
        return None
