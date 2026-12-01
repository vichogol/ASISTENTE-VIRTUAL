"""Identifica al visitante detrás de un proxy autorizado y protege la API."""

from __future__ import annotations

import ipaddress
import logging
import threading
from contextlib import contextmanager

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.config import settings

logger = logging.getLogger(__name__)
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
                logger.exception("No se pudo abrir la base GeoIP")
                _reader = False
        return _reader or None


def country_for(ip: str | None) -> str | None:
    if not ip:
        return None
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return None
    if address.is_loopback:
        return "LOCAL"
    reader = _geo_reader()
    if reader is None:
        return None
    try:
        return reader.country(ip).country.iso_code
    except Exception:
        return None


def visitor_ip(headers: Headers) -> str | None:
    try:
        address = ipaddress.ip_address(headers.get("x-penalolin-client-ip", ""))
    except ValueError:
        return None
    return str(address) if address.is_global else None


class GeoBlockMiddleware:
    """Rechaza peticiones fuera de los países permitidos (Chile por defecto)."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope["path"] in {"/health", "/webhooks/whatsapp"}:
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        peer_ip = client[0] if client else None
        trusted = {ip.strip() for ip in settings.trusted_proxy_ips.split(",") if ip.strip()}
        if peer_ip in trusted:
            headers = Headers(scope=scope)
            ip = visitor_ip(headers)
            if ip:
                scope = {**scope, "client": (ip, 0)}
            code = headers.get(settings.geoip_header, "").strip().upper()
            country = code if ip and settings.geoip_trust_header and len(code) == 2 else country_for(ip)
        else:
            country = country_for(peer_ip)

        if settings.geo_blocking_enabled and country != "LOCAL" and country not in _countries():
            response = JSONResponse(
                status_code=403,
                content={"detail": "Este servicio está disponible solo para conexiones desde Chile."},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


class Capacity:
    """Comparte el tope de trabajo entre la API y los canales del proceso."""

    def __init__(self) -> None:
        self.inflight = 0
        self.lock = threading.Lock()

    @contextmanager
    def slot(self):
        if not settings.load_shedding_enabled:
            yield True
            return
        with self.lock:
            available = self.inflight < max(0, settings.max_inflight_requests)
            if available:
                self.inflight += 1
        try:
            yield available
        finally:
            if available:
                with self.lock:
                    self.inflight -= 1


capacity = Capacity()


class LoadSheddingMiddleware:
    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        path = scope.get("path", "")
        if (
            scope["type"] != "http"
            or not settings.load_shedding_enabled
            or not path.startswith("/api/")
        ):
            await self.app(scope, receive, send)
            return
        with capacity.slot() as available:
            if available:
                await self.app(scope, receive, send)
            else:
                response = JSONResponse(
                    status_code=503,
                    content={"detail": "El asistente está recibiendo muchas consultas. Intenta nuevamente en unos segundos."},
                    headers={"Retry-After": str(max(1, settings.load_shed_retry_after))},
                )
                await response(scope, receive, send)
