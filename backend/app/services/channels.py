"""Entrada común para adaptadores de mensajería con remitentes autenticados."""

from dataclasses import dataclass
from hashlib import sha256
from math import ceil
from time import time
from typing import Literal
from urllib.parse import urlsplit

from limits import parse

from app.config import settings
from app.core.access import capacity
from app.core.rate_limit import limiter
from app.services import rag

MAX_MESSAGE_LENGTH = 1000
Channel = Literal["telegram", "whatsapp"]


@dataclass(frozen=True)
class ChannelReply:
    status: Literal["answered", "web", "invalid", "limited", "busy"]
    text: str = ""
    answer: dict[str, object] | None = None
    retry_after: int | None = None


async def reply_to_message(
    channel: Channel, sender_id: str, text: str, *, web_url: str, allow_direct: bool = False,
) -> ChannelReply:
    """Se llama tras validar el origen del evento y extraer su remitente."""
    if channel not in ("telegram", "whatsapp") or not sender_id.strip():
        raise ValueError("Canal o remitente inválido")
    if not text.strip() or len(text) > MAX_MESSAGE_LENGTH:
        return ChannelReply("invalid", f"Escribe una consulta de hasta {MAX_MESSAGE_LENGTH} caracteres.")
    session = sha256(f"{channel}:{sender_id}".encode()).hexdigest()
    quota = parse(settings.rate_limit)
    key = ("messaging", session)
    if not allow_direct:
        url = urlsplit(web_url)
        if url.scheme != "https" or not url.hostname or url.username is not None:
            raise ValueError("La URL pública del chat debe usar HTTPS")
    with capacity.slot() as available:
        if not available:
            return ChannelReply("busy", "El asistente está ocupado.", retry_after=max(1, settings.load_shed_retry_after))
        if not limiter.limiter.hit(quota, *key):
            reset_at, _ = limiter.limiter.get_window_stats(quota, *key)
            return ChannelReply("limited", "Has alcanzado el límite de consultas.", retry_after=max(1, ceil(reset_at - time())))
        if not allow_direct:
            return ChannelReply("web", f"Continúa tu consulta en Peñalolín: {web_url}")
        result = await rag.answer(" ".join(text.split()), session=session)
        return ChannelReply("answered", answer=result)
