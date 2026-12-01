from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    freellmapi_base_url: str = "http://localhost:3001/v1"
    freellmapi_api_key: str = ""
    freellmapi_model: str = "auto"

    chroma_path: str = "../data/processed/chroma"
    embedding_model: str = "paraphrase-multilingual-MiniLM-L12-v2"

    turnstile_enabled: bool = True
    turnstile_secret_key: str = ""
    turnstile_hostname: str = ""
    whatsapp_enabled: bool = False
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_app_secret: str = ""
    whatsapp_verify_token: str = ""
    whatsapp_graph_version: str = ""
    whatsapp_test_recipients: str = ""
    whatsapp_allow_direct: bool = False
    whatsapp_web_url: str = ""

    rate_limit: str = "30/30 minutes"
    cors_origins: str = "http://localhost:5173"

    # Restricción geográfica. Se apoya en la cabecera del proxy (Cloudflare)
    # o en una base MaxMind local. Las IP públicas sin país quedan bloqueadas.
    geo_blocking_enabled: bool = True
    allowed_countries: str = "CL"
    geoip_db_path: str = ""
    geoip_header: str = "CF-IPCountry"
    geoip_trust_header: bool = True
    trusted_proxy_ips: str = ""

    # Load shedding: corta consultas cuando el servicio está saturado.
    load_shedding_enabled: bool = True
    max_inflight_requests: int = 40
    load_shed_retry_after: int = 2

    top_k: int = 5
    faq_path: str = ""
    semantic_search: bool = False
    ai_summary_enabled: bool = False
    # Razonamiento por IA para consultas que la búsqueda léxica no resuelve.
    # Si el router no responde, se degrada a la búsqueda local sin bloquear.
    ai_router_enabled: bool = True
    learning_enabled: bool = True
    learning_path: str = ""


settings = Settings()
