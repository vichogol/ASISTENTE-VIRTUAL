# Publicar Peñalolín con Cloudflare Tunnel

La API activa por defecto geobloqueo, Turnstile y protección por saturación. Chat y valoraciones tienen cuotas separadas de 30 peticiones por IP cada 30 minutos, por proceso. La petición 31 recibe `429` y un `Retry-After` con los segundos que faltan. Al llegar a 40 peticiones simultáneas en `/api/*`, las siguientes reciben `503` y `Retry-After: 2`.

## Claves de Turnstile

Crea un widget **Invisible** en Cloudflare Turnstile y autoriza el nombre de host público. Configura estos valores en el entorno del despliegue o en los archivos locales ignorados por Git:

~~~dotenv
# frontend/.env.local (la clave es pública)
VITE_TURNSTILE_SITE_KEY=<site-key>
VITE_API_URL=
~~~

~~~dotenv
# backend/.env (el secreto queda en el servidor)
TURNSTILE_ENABLED=true
TURNSTILE_SECRET_KEY=<secret-key>
TURNSTILE_HOSTNAME=asistente.example.com
GEO_BLOCKING_ENABLED=true
ALLOWED_COUNTRIES=CL
TRUSTED_PROXY_IPS=127.0.0.1
CORS_ORIGINS=https://asistente.example.com
~~~

Usa solo el nombre de host en `TURNSTILE_HOSTNAME`. Recompila el frontend con `npm run build` y reinicia el backend. Si el secreto falta o Siteverify no está disponible, el chat devuelve `503`; un token inválido devuelve `400`. Para modo local sin captcha usa `TURNSTILE_ENABLED=false` y deja la clave pública vacía. Incluye el [anexo de privacidad de Turnstile](https://www.cloudflare.com/turnstile-privacy-policy/) en la política del sitio al usar modo invisible. [Configuración de Turnstile](https://developers.cloudflare.com/turnstile/get-started/) · [Validación en servidor](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/).

## Proxy y regla de país

1. En el servidor, instala [la plantilla Nginx](../infra/penalolin.nginx.conf.example), ajusta el dominio y la ruta de `frontend/dist`, y valida con `nginx -t`. Levanta Uvicorn desde `backend/` con `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers`. Nginx y Uvicorn deben escuchar solo en loopback en este esquema.
2. Configura un Cloudflare Tunnel del dominio público a `http://127.0.0.1:8080`. Habilita HTTPS público y redirige HTTP a HTTPS. Conserva `CF-Connecting-IP` y activa la cabecera de país `CF-IPCountry` con IP Geolocation. Nginx sobrescribe las cabeceras que usa la API y el backend solo las lee desde el proxy configurado. La API rechaza conexiones públicas sin país conocido. [Cloudflare Tunnel](https://developers.cloudflare.com/tunnel/get-started/) · [Cabeceras de Cloudflare](https://developers.cloudflare.com/fundamentals/reference/http-headers/).
3. Para restringir **todo el sitio**, incluidos los archivos estáticos, crea una regla WAF con acción **Block** y expresión `(http.host eq "asistente.example.com" and ip.src.country ne "CL")`. Usa tu dominio. Desde el exterior el origen debe quedar inaccesible directamente. [Reglas WAF por país](https://developers.cloudflare.com/waf/custom-rules/use-cases/block-traffic-from-specific-countries/).
4. Antes de publicar, verifica en el dominio real que Chile pueda abrir el sitio y consultar, que otro país reciba un bloqueo, y que la IP del visitante llegue al backend. Confirma que un token válido funciona y que un token vencido se rechaza. Verifica también el límite de cuota y que el origen solo sea accesible por el túnel.

La plantilla asume que Cloudflare, vía el túnel, es el único acceso público. Si sirves la API sin proxy, deja `TRUSTED_PROXY_IPS` vacío, desactiva `GEOIP_TRUST_HEADER` y configura una base MaxMind mediante `GEOIP_DB_PATH` para resolver países. Antes de agregar réplicas, coordina la cuota a través de almacenamiento compartido o del perímetro.
