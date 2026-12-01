from math import ceil
from time import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.api import chat, health, whatsapp
from app.config import settings
from app.core.access import GeoBlockMiddleware, LoadSheddingMiddleware
from app.core.rate_limit import limiter

app = FastAPI(title="Asistente Virtual Peñalolén", version="0.1.0")
app.state.limiter = limiter

@app.exception_handler(RateLimitExceeded)
async def rate_limit_exceeded(request: Request, exc: RateLimitExceeded):
    limit, key = request.state.view_rate_limit
    reset_at, _ = limiter.limiter.get_window_stats(limit, *key)
    return JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas solicitudes. Intenta en un momento."},
        headers={"Retry-After": str(max(1, ceil(reset_at - time())))},
    )

# El último middleware agregado queda más afuera: CORS debe envolver los
# rechazos de geobloqueo y load shedding para que el navegador lea el error.
app.add_middleware(LoadSheddingMiddleware)
app.add_middleware(GeoBlockMiddleware)
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(chat.router, prefix="/api")
app.include_router(whatsapp.router)
