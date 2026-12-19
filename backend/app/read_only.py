import os

from fastapi.responses import JSONResponse

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
READ_ONLY_DETAIL = "Divemap is read-only on this standby."


def is_read_only() -> bool:
    return os.getenv("READ_ONLY", "").strip().lower() in {"1", "true", "yes", "on"}


def request_allowed_in_read_only(method: str, path: str) -> bool:
    if method.upper() in SAFE_METHODS:
        return True
    if path == "/health":
        return True
    return False


def read_only_response() -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={"detail": READ_ONLY_DETAIL},
        headers={"Retry-After": "60"},
    )
