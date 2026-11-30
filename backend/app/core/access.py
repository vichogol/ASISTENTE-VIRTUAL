"""Perímetro de acceso: bloqueo geográfico y load shedding.

El bloqueo geográfico es deliberadamente conservador: si no hay cabecera de
proxy ni base MaxMind disponible, la petición continúa. Así una configuración
incompleta no deja el servicio inaccesible.
"""

from __future__ import annotations

import ipaddress
import logging
import threading

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)
_warned = False
_reader = None
_reader_lock = threading.Lock()


def _countries() -> set[str]:
    return {code.strip().upper() for code in settings.allowed_countries.split(",") if code.strip()}


def _geo_reader():
    global _reader
    if not settings.geoip_db_path:
        return None
    with _reader_lock:
        if _reader is None:
            try:
                import geoip2.database

                _reader = geoip2.database.Reader(settings.geoip_db_path)
            except Exception:
                logger.exception("No se pudo abrir la base GeoIP; el bloqueo geográfico queda inactivo")
                _reader = False
        return _reader or None


def country_for(ip: str | None) -> str | None:
    if not ip:
        return None
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if address.is_private or address.is_loopback or address.is_link_local:
        return "LOCAL"
    reader = _geo_reader()
    if reader is None:
        return None
    try:
        return reader.country(ip).country.iso_code
    except Exception:
        return None


def request_country(headers: Headers, ip: str | None) -> str | None:
    if settings.geoip_trust_header and settings.geoip_header:
        header = headers.get(settings.geoip_header)
        if header:
            code = header.strip().upper()[:2]
            return code or None
    return country_for(ip)


class GeoBlockMiddleware:
    """Rechaza peticiones fuera de los países permitidos (Chile por defecto)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        global _warned
        if scope["type"] != "http" or not settings.geo_blocking_enabled:
            await self.app(scope, receive, send)
            return
        if scope["path"] in {"/health", "/docs", "/openapi.json"}:
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        ip = client[0] if client else None
        country = request_country(Headers(scope=scope), ip)
        allowed = _countries()
        if country is None:
            if not _warned:
                logger.warning("Bloqueo geográfico activo sin país resoluble; se permite la petición")
                _warned = True
        elif country != "LOCAL" and country not in allowed:
            response = JSONResponse(
                status_code=403,
                content={"detail": "Este servicio está disponible solo para conexiones desde Chile."},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class LoadSheddingMiddleware:
    """Limita las peticiones simultáneas a la API para proteger el proceso."""

    def __init__(self, app) -> None:
        self.app = app
        self.inflight = 0

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if (
            scope["type"] != "http"
            or not settings.load_shedding_enabled
            or not path.startswith("/api/")
        ):
            await self.app(scope, receive, send)
            return
        if self.inflight >= max(0, settings.max_inflight_requests):
            response = JSONResponse(
                status_code=503,
                content={"detail": "El asistente está recibiendo muchas consultas. Intenta nuevamente en unos segundos."},
                headers={"Retry-After": str(max(1, settings.load_shed_retry_after))},
            )
            await response(scope, receive, send)
            return
        self.inflight += 1
        try:
            await self.app(scope, receive, send)
        finally:
            self.inflight -= 1
