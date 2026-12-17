import secrets

from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

from . import config

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def verify_api_key(api_key: str | None = Security(api_key_header)) -> None:
    if not config.API_KEY:
        raise HTTPException(500, "API_KEY is not configured")
    if api_key is None or not secrets.compare_digest(api_key.encode(), config.API_KEY.encode()):
        raise HTTPException(401, "Invalid or missing API key")
