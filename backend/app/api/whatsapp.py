"""Webhook de prueba para WhatsApp Cloud API."""

import hashlib
import hmac
import re
from collections import OrderedDict
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, ValidationError

from app.config import settings
from app.services.channels import ChannelReply, reply_to_message

router = APIRouter()
PATH = "/webhooks/whatsapp"
MAX_BODY = 256 * 1024
recent: OrderedDict[str, str | None] = OrderedDict()
processing: set[str] = set()


class Text(BaseModel):
    body: str


class Message(BaseModel):
    id: str
    sender: str = Field(alias="from")
    type: str
    text: Text | None = None


class Value(BaseModel):
    metadata: dict[str, str] = Field(default_factory=dict)
    messages: list[Message] = Field(default_factory=list)


class Change(BaseModel):
    field: str
    value: Value


class Entry(BaseModel):
    changes: list[Change]


class Event(BaseModel):
    object: str
    entry: list[Entry]


def equal(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode(), right.encode())


def recipients() -> set[str]:
    return {item.strip().lstrip("+") for item in settings.whatsapp_test_recipients.split(",") if item.strip()}


def require_config():
    if not settings.whatsapp_enabled:
        raise HTTPException(404)
    if not all(value.strip() for value in (
        settings.whatsapp_access_token, settings.whatsapp_app_secret, settings.whatsapp_verify_token,
    )) or not recipients() or not re.fullmatch(r"[0-9]+", settings.whatsapp_phone_number_id) or not re.fullmatch(
        r"v[0-9]+\.[0-9]+", settings.whatsapp_graph_version,
    ):
        raise HTTPException(503, "WhatsApp de prueba está pendiente de configuración.")
    if not settings.whatsapp_allow_direct:
        url = urlsplit(settings.whatsapp_web_url)
        if url.scheme != "https" or not url.hostname or url.username is not None:
            raise HTTPException(503, "Falta la URL HTTPS de Peñalolín.")


@router.get(PATH, include_in_schema=False)
async def verify(request: Request):
    require_config()
    query = request.query_params
    challenge = query.get("hub.challenge", "")
    if query.get("hub.mode") != "subscribe" or not challenge or not equal(
        query.get("hub.verify_token", ""), settings.whatsapp_verify_token,
    ):
        raise HTTPException(403)
    return PlainTextResponse(challenge)


def render(reply: ChannelReply) -> str:
    if not reply.answer:
        return reply.text + (f" Intenta en {reply.retry_after} segundos." if reply.retry_after else "")
    answer = reply.answer
    parts = [str(answer["answer"])]
    for action in answer.get("actions", []):
        parts.append(f'{action["label"]}: {action["url"]}')
    contact = answer.get("referral")
    if contact:
        parts.append(" · ".join(contact[key] for key in ("unit", "phone", "email", "url") if contact.get(key)))
    suggestions = answer.get("suggestions", [])
    if suggestions:
        parts.append("\n".join(item["question"] for item in suggestions[:3]))
    sources = answer.get("sources", [])
    if sources:
        parts.append("Fuentes municipales\n" + "\n".join(
            f'{source.get("pregunta") or "Ficha municipal"} · ficha {source["id"]}'
            for source in sources if source.get("id") is not None
        ))
    text = "\n\n".join(parts)
    return text if len(text) <= 4096 else text[:4050].rstrip() + "\nConsulta más detalles en Peñalolín."


async def deliver(message: Message):
    key = message.id
    if key in processing:
        raise HTTPException(503, "El evento está en proceso.")
    if key in recent and recent[key] is None:
        return
    processing.add(key)
    try:
        if key not in recent:
            reply = await reply_to_message(
                "whatsapp", message.sender, message.text.body,
                web_url=settings.whatsapp_web_url, allow_direct=settings.whatsapp_allow_direct,
            )
            recent[key] = render(reply)
        url = f"https://graph.facebook.com/{settings.whatsapp_graph_version}/{settings.whatsapp_phone_number_id}/messages"
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                response = await client.post(
                    url, headers={"Authorization": f"Bearer {settings.whatsapp_access_token}"},
                    json={"messaging_product": "whatsapp", "to": message.sender, "type": "text",
                          "text": {"body": recent[key]}},
                )
                response.raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(502, "Meta no confirmó el envío.") from None
        recent[key] = None
    finally:
        processing.discard(key)
        while len(recent) > 4096:
            oldest = next((item for item in recent if item not in processing), None)
            if oldest is None:
                break
            del recent[oldest]


@router.post(PATH, include_in_schema=False)
async def receive(request: Request):
    require_config()
    raw = bytearray()
    async for chunk in request.stream():
        if len(raw) + len(chunk) > MAX_BODY:
            raise HTTPException(413)
        raw.extend(chunk)
    signature = "sha256=" + hmac.new(settings.whatsapp_app_secret.encode(), raw, hashlib.sha256).hexdigest()
    if not equal(request.headers.get("X-Hub-Signature-256", ""), signature):
        raise HTTPException(403)
    try:
        event = Event.model_validate_json(raw)
    except ValidationError:
        raise HTTPException(400, "Evento de WhatsApp inválido.") from None
    allowed = recipients()
    if event.object == "whatsapp_business_account":
        for entry in event.entry:
            for change in entry.changes:
                value = change.value
                if change.field != "messages" or value.metadata.get("phone_number_id") != settings.whatsapp_phone_number_id:
                    continue
                for message in value.messages:
                    if message.type == "text" and message.text and message.sender in allowed:
                        await deliver(message)
    return {"ok": True}
