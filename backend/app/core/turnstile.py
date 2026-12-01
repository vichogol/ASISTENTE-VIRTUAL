import logging

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


async def verify_turnstile(token: str, ip: str | None = None) -> bool:
    secret = settings.turnstile_secret_key.strip()
    if not secret:
        return False
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                data={"secret": secret, "response": token, "remoteip": ip or ""},
            )
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError):
        logger.warning("Turnstile no pudo verificar la solicitud")
        raise
    hostname = settings.turnstile_hostname.strip().lower()
    return isinstance(result, dict) and result.get("success") is True and (
        not hostname or result.get("hostname") == hostname
    )
