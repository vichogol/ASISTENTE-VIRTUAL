
import time

from openai import AsyncOpenAI

from app.config import settings

_client: AsyncOpenAI | None = None
_disabled_until = 0.0
COOLDOWN_SECONDS = 30.0


def client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            base_url=settings.freellmapi_base_url,
            api_key=settings.freellmapi_api_key or "dummy",
            timeout=8.0,
            max_retries=0,
        )
    return _client


def available() -> bool:
    """Evita llamadas cuando falta la clave o el router acaba de fallar."""
    return bool(settings.freellmapi_api_key) and time.monotonic() >= _disabled_until


async def chat_completion(
    system: str, user: str, *, temperature: float = 0.2, max_tokens: int | None = None,
    json_mode: bool = False,
) -> str:
    global _disabled_until
    if time.monotonic() < _disabled_until:
        raise RuntimeError("El router de IA está temporalmente no disponible")
    options: dict[str, object] = {}
    if max_tokens is not None:
        options["max_tokens"] = max_tokens
    if json_mode:
        options["response_format"] = {"type": "json_object"}
    try:
        resp = await client().chat.completions.create(
            model=settings.freellmapi_model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
            **options,
        )
        return (resp.choices[0].message.content or "").strip()
    except Exception:
        # Un proveedor caído no debe castigar cada consulta del vecino.
        _disabled_until = time.monotonic() + COOLDOWN_SECONDS
        raise
