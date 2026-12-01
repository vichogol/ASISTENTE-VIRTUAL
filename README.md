
# Peñalolín · Peñalolén, tu asistente virtual municipal

Aplicación web en español para consultar trámites y servicios de la Municipalidad de Peñalolén, identificar dónde hacerlos y encontrar el canal oficial para recibir atención. El frontend usa React, Vite y TypeScript. El backend usa FastAPI y un servicio de consultas independiente de HTTP.

## Levantar el proyecto

Requisitos: Python 3.13 o 3.14, Node.js 22.12 o superior y la carpeta `data/` junto a `backend/` y `frontend/`. No necesitas cuenta, modelo de IA ni servicios externos para el modo local.

**Terminal 1 · API en Windows**

~~~powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
Copy-Item .env.example .env
# Solo para desarrollo local sin claves de Turnstile:
$env:TURNSTILE_ENABLED = "false"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
~~~

En macOS o Linux, reemplaza la creación del entorno por `python3 -m venv .venv` y usa `.venv/bin/python` en los comandos siguientes. Si `backend\.env` ya existe, no lo sobrescribas: solo agrega las opciones nuevas que necesites.

**Terminal 2 · Interfaz**

~~~powershell
cd frontend
npm ci
npm run dev
~~~

`npm ci` instala también `three`, que aporta `three/addons` para el mapa 3D. Si el repositorio trae cambios recientes en `package.json` y `npm ci` falla por el lockfile, ejecuta `npm install` una vez y vuelve a intentar.

Abre [el asistente](http://localhost:5173), [la documentación interactiva de la API](http://127.0.0.1:8000/docs) o comprueba el estado en [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health). Vite reenvía `/api` al backend local en `127.0.0.1:8000`.

**Comprobación rápida**

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/chat `
  -ContentType 'application/json; charset=utf-8' `
  -Body '{"message":"Como pago el permiso de circulacion en linea?"}'
~~~

La interfaz espera entre 1,5 y 2,5 segundos antes de mostrar una respuesta correcta para que el indicador de búsqueda resulte legible. Las consultas de la base municipal conservan el texto oficial; solo varían los saludos, aclaraciones y mensajes de orientación.

**Demo de exportación**

El botón está oculto por defecto. Para activarlo, agrega `VITE_ENABLE_CHAT_EXPORT=true` en `frontend/.env.local` y reinicia Vite o vuelve a compilar.

Haz un par de consultas y pulsa **Exportar JSON** en el encabezado del chat. El archivo registra la bienvenida y los turnos de la conversación abierta, con el texto, las secciones, las sugerencias, los enlaces, las fuentes municipales, los contactos, los recintos con sus referencias de fotos y las valoraciones guardadas. Una consulta en curso aparece con estado `pending` y una consulta fallida con estado `error`. [Ver conversación de ejemplo](docs/demo-conversacion-penalolin.json).

En producción, sirve `frontend/dist/` tras `npm run build` y reenvía `/api` al backend desde el mismo origen, o establece `VITE_API_URL` durante el build y configura `CORS_ORIGINS` en el backend. No uses `vite` ni `npm run dev` como servidor permanente en producción.

## Consultas y respaldo municipal

- El Excel original permanece en `data/raw/preguntas_frecuentes_penalolen.xlsx` y es idéntico al adjunto «20.07.2026 preguntasfrecuentes Equipos.xlsx». El lector prioriza 843 fichas de la hoja visible «Revisdas» y conserva 191 fichas activas de la hoja oculta «preguntasfrecuentes» como referencia histórica. Las fichas históricas se presentan con el contacto para confirmar vigencia. Las fuentes identifican hoja, número de ficha, dependencia y revisión.
- El buscador distingue coincidencia exacta, equivalencia tras normalizar expresiones en español y similitud léxica ponderada. Comprueba que la ficha cubra la intención consultada, por ejemplo costo, horario, documentos o pago. Ante resultados incompatibles o detalles sin respaldo, indica el canal de atención en lugar de extrapolar.
- La expansión local conecta conceptos compuestos antes de recurrir a un proveedor externo. Por ejemplo, una consulta sobre beneficios para personas con discapacidad busca las fichas de subsidio habitacional relacionadas. La selección final conserva evidencia en la pregunta y la ficha municipal.
- Las respuestas muestran enlaces oficiales como acciones clickeables. Se priorizan páginas directas de `tramites.penalolen.cl` y otros subdominios municipales; la renovación de licencia abre [su trámite en línea](https://tramites.penalolen.cl/Tramites/ver/renovacion-online-de-licencia-de-b---c---d---f) y el pago de multas TAG abre [su página de pago](https://tramites.penalolen.cl/Tramites/ver/pagos-on-line-multas-tag-infraccion). Los enlaces externos guardados en una ficha no se ofrecen automáticamente. Cuando no hay una página municipal específica, se ofrece el [portal municipal de trámites](https://tramites.penalolen.cl/) si la consulta busca realizar un trámite en línea.
- Las URLs que aparecen dentro del texto de una respuesta, como `www.minvu.cl`, también se convierten en enlaces clickeables seguros en la introducción, los párrafos y las listas.
- El asistente saluda, responde a agradecimientos y propone preguntas cuando el tema es amplio. Por ejemplo, «piscina» pide elegir entre ubicación, horarios y talleres. «Horario piscina» combina el recinto y la intención para abrir la ficha revisada correspondiente. También entiende expresiones como «carnet para manejar» y «permiso del auto». Las sugerencias envían la pregunta canónica del Excel y los saludos y turnos de aclaración se manejan fuera del historial de aprendizaje.
- El chat retoma el tema de la sesión para consultas breves como «¿Y cuánto cuesta?» o «Ese enlace no abre». El servidor conserva temporalmente el tema y la referencia al enlace (hasta 30 minutos de inactividad dentro del mismo proceso).
- `app.services.rag.answer(message, session=None)` puede llamarse desde otros adaptadores. Devuelve un campo `answer` de texto y campos estructurados para secciones, fuentes, enlaces, recintos, derivación y valoración. `GET /api/buildings` entrega el catálogo. `PUT /api/chat/{interaction_id}/feedback` permite registrar o corregir una valoración en su sesión. `GET /health` sigue disponible.
- El catálogo reúne 15 recintos. `place_catalog.py` registra direcciones, ubicaciones verificadas y fotos con fuente. `municipal.py` vincula nombres y dependencias con las fichas. La vista Three.js combina calles y huellas de OpenStreetMap, elevación de Mapzen y modelos arquitectónicos de referencia. Permite girar, acercar, seleccionar un recinto, revisar sus servicios, llevar un trámite al chat y abrir indicaciones externas mediante la dirección publicada. [Portal de recintos y trámites](https://tramites.penalolen.cl/Tramites/buscar) · [Directorio municipal](https://www.penalolen.cl/directorio-telefonico/) · [OpenStreetMap](https://www.openstreetmap.org/copyright).
- La derivación aplica reglas explícitas por tema y dependencia. Muestra los datos disponibles de la unidad o, cuando faltan, el canal central de la OIRS. [Atención vecinal](https://participa.penalolen.cl/p/4-informacion-y-atencion-vecinal) · [Preguntas frecuentes municipales](https://tramites.penalolen.cl/Preguntas/ver) · [Directorio del portal](https://tramites.penalolen.cl/Telefonos).

Para actualizar la fuente, reemplaza el Excel por la versión autorizada con los mismos encabezados. También puedes indicar `FAQ_PATH` en `backend/.env`. Si activaste Chroma, vuelve a generar su índice después del cambio. Las promociones guardadas se aplican solo mientras la revisión de la ficha siga vigente.

## Cómo funciona la base de datos

El proyecto usa tres capas distintas. Ninguna reemplaza al Excel como fuente de verdad.

1. **Fichas municipales (solo lectura).** `data/raw/preguntas_frecuentes_penalolen.xlsx` contiene las preguntas frecuentes oficiales. Al arrancar, `app/services/knowledge.py` lee las hojas con los encabezados esperados, descarta fichas inactivas y convierte el HTML de cada respuesta en líneas legibles y enlaces seguros. La hoja visible `Revisdas` es la fuente principal; la hoja oculta `preguntasfrecuentes` se conserva como referencia histórica y se responde con una advertencia de vigencia. Si reemplazas el archivo, el índice se regenera automáticamente porque la caché usa la fecha y el tamaño del archivo.
2. **Índice de recuperación (en memoria).** `app/services/retrieval.py` normaliza el español, corrige errores de tipeo, aplica sinónimos y puntúa cada ficha por cobertura de palabras, precisión e intención. Para conectar paráfrasis generales exige que al menos dos términos concretos de la consulta aparezcan en la ficha y sean poco frecuentes en el corpus; así «La muni tiene redes sociales» llega a la ficha de redes sociales sin aceptar una palabra aislada como «becas» o «trámites». También reconoce nombres de plataformas (`instagram`, `facebook`, `tiktok`, etc.) como «redes sociales». `app/services/conversation.py` reconoce saludos, agradecimientos, identidad, temas generales y consultas de contacto. Una respuesta solo se entrega como ficha oficial si la coincidencia es suficientemente independiente; si hay dos fichas incompatibles, se deriva a la unidad responsable en vez de elegir una al azar.
3. **Registro de mejora (SQLite).** `data/processed/interactions.sqlite3` guarda cada interacción con la pregunta enmascarada, los candidatos, la ficha elegida, su revisión y las valoraciones. No es la base de respuestas: sirve para promover formulaciones alternativas cuando al menos tres sesiones distintas las valoran bien y se supera el umbral de confianza. Las promociones se invalidan si cambia la revisión de la ficha. `LEARNING_ENABLED=false` desactiva todo este registro.

La búsqueda vectorial con Chroma es opcional y se suma al ranking léxico cuando `SEMANTIC_SEARCH=true` y el índice existe. Si falta el modelo, el índice o el proveedor de IA, el asistente sigue respondiendo con el Excel y la búsqueda local. Los detalles de retención y borrado del registro SQLite están en la sección siguiente.

## Mejora continua

El registro SQLite local, por defecto `data/processed/interactions.sqlite3`, guarda consultas con enmascarado básico de correos, RUT y números largos, similitud y ficha propuesta, valoraciones y eventos de promoción/revocación. Usa un hash del identificador de sesión. Para promover una formulación se requieren al menos tres sesiones distintas, una similitud de al menos 0,84 en cada voto favorable y al menos un 85 % de apoyo. Los votos duplicados de una sesión cuentan una vez y una valoración posterior puede revocar una promoción.

La promoción conserva una copia de la respuesta oficial y las referencias a las interacciones que la respaldan. Solo refuerza candidatos de la misma revisión que coincidan de forma independiente con la intención y términos de la consulta. Las formulaciones cercanas también pueden beneficiarse. El Excel sigue siendo la fuente de las respuestas públicas.

Mantén el archivo SQLite fuera del control de versiones y restringe su acceso en el servidor. El enmascarado automático es parcial y pueden quedar datos personales escritos en texto libre. Acuerda con el equipo responsable el acceso, la retención y el borrado antes de habilitar el registro en una instalación pública. `LEARNING_ENABLED=false` deshabilita el registro y las valoraciones. `LEARNING_PATH` cambia la ubicación; si hay que reiniciar el aprendizaje, detén el backend y mueve la base fuera de la ruta configurada.

## Opciones del backend

Copia `backend/.env.example` a `backend/.env` para ajustar estas opciones.

| Opción | Uso |
| --- | --- |
| `SEMANTIC_SEARCH=true` | Añade similitud vectorial al ranking de candidatos que ya cuentan con respaldo léxico. Instala `requirements-semantic.txt` en el mismo entorno y ejecuta `python scripts/ingest.py` desde `backend/`. El índice corresponde a la versión del Excel y del modelo. |
| `AI_ROUTER_ENABLED=true` | Si la expansión local no basta, solicita al router OpenAI-compatible sinónimos y nombres oficiales probables. El backend solo responde con una ficha revisada que tenga evidencia relacionada. Requiere `FREELLMAPI_BASE_URL`, `FREELLMAPI_API_KEY` y `FREELLMAPI_MODEL`; sin clave, sigue usando la búsqueda y el razonamiento local. |
| `FREELLMAPI_MODEL` | Nombre del modelo que acepta el router FreeLLMAPI. El valor inicial es `auto`. Para reducir consumo, reemplázalo en `backend/.env` por el identificador de un modelo más económico disponible en tu router y reinicia Uvicorn. No es necesario cambiar código. |
| `AI_SUMMARY_ENABLED=true` | Activa una frase introductoria seleccionada por el modelo entre extractos oficiales. Está apagado por defecto; mantenerlo así evita llamadas adicionales para redactar presentaciones. Si se activa, configura `FREELLMAPI_BASE_URL`, `FREELLMAPI_API_KEY` y `FREELLMAPI_MODEL`. |
| `TURNSTILE_ENABLED=true` | Activa Cloudflare Turnstile en modo invisible. Configura `TURNSTILE_SECRET_KEY` en el backend y `VITE_TURNSTILE_SITE_KEY` en el frontend con sus credenciales. |
| `TURNSTILE_HOSTNAME` | Nombre de host público que debe devolver Siteverify. |
| `RATE_LIMIT` | Cuota `30/30 minutes` por IP y ruta protegida, en memoria por proceso. |
| `GEO_BLOCKING_ENABLED=true` | Restringe el servicio a los países de `ALLOWED_COUNTRIES` (por defecto `CL`). |
| `TRUSTED_PROXY_IPS` | IP de cada proxy inmediato autorizado. Vacío por defecto. |
| `GEOIP_HEADER` / `GEOIP_TRUST_HEADER` | Nombre de cabecera del país (`CF-IPCountry` en Cloudflare) y habilitación de lectura desde un proxy autorizado. |
| `GEOIP_DB_PATH` | Ruta a una base local `GeoLite2-Country.mmdb` para resolver el país sin depender de cabeceras. |
| `LOAD_SHEDDING_ENABLED` / `MAX_INFLIGHT_REQUESTS` | Rechaza con 503 y `Retry-After` cuando hay demasiadas consultas simultáneas. `0` corta toda la API para mantenimiento. |

El modo local funciona con el Excel sin descargar modelos, instalar Chroma ni configurar un proveedor de IA. Si el índice falta o el proveedor falla, la búsqueda y la presentación locales siguen disponibles.

### Cambiar el modelo del router

El proyecto no fija un modelo de IA en el código. FreeLLMAPI recibe el valor de `FREELLMAPI_MODEL`; con `auto`, el router decide qué modelo usar. Para cambiarlo por uno de menor consumo, configura el nombre que ofrece tu router en `backend/.env` y reinicia el backend:

~~~dotenv
FREELLMAPI_MODEL=nombre-del-modelo-elegido
~~~

El razonamiento local no consume llamadas externas. Cuando está habilitado y tiene credenciales, el router solo se consulta si la búsqueda local no encuentra una ficha respaldada. `AI_SUMMARY_ENABLED` permanece `false` por defecto, para no generar una llamada separada de presentación. El nombre concreto del modelo económico depende de los modelos disponibles en la instancia de FreeLLMAPI.

## Canales de mensajería en reserva

La aplicación web es el canal habilitado. WhatsApp y Telegram se conservan en el repositorio para que el equipo pueda retomarlos.

| Canal | Qué está listo | Cómo retomarlo |
| --- | --- | --- |
| WhatsApp | El webhook piloto verifica la firma de Meta, acepta mensajes de texto de números autorizados y evita duplicados recientes dentro del proceso. | Mantén `WHATSAPP_ENABLED=false` en el uso normal. Para probarlo, usa un número de prueba de Meta, configura el backend y habilita el webhook HTTPS en el proxy. |
| Telegram | La capa común ya admite el canal y separa su cuota y contexto por usuario. | Implementar el adaptador de Telegram y probar con un bot de desarrollo. Todavía no hay un proceso que reciba mensajes de Telegram. |

La [capa común](backend/app/services/channels.py) llama al mismo motor municipal que la web y aplica el límite de 1.000 caracteres y 30 consultas cada 30 minutos por cuenta y canal. El tope de 40 solicitudes simultáneas se comparte cuando los canales se ejecutan en el mismo proceso. Al habilitar el piloto, el modo predeterminado envía un enlace al chat web para mantener el geobloqueo y Turnstile. [Guía para desarrollar y probar ambos canales](docs/canales.md).

## Perímetro y protección

Consulta la [guía de despliegue y claves](docs/perimetro.md) para activar el perímetro público con Cloudflare Tunnel y Nginx.

- **Rate limit.** Tienes 30 peticiones cada 30 minutos por IP en el chat y una cuota aparte para valoraciones. La petición 31 devuelve 429 y `Retry-After` indica lo que resta de la ventana.
- **Captcha invisible.** El backend valida cada envío del chat por defecto. Configura la clave pública en `frontend/.env.local` y el secreto en `backend/.env`. La falta de secreto o una falla de Siteverify devuelve 503.
- **Bloqueo geográfico.** La API permite Chile y rechaza conexiones públicas de otros países o sin país verificable. Usa una cabecera de un proxy configurado o una base MaxMind. Loopback directo queda disponible en desarrollo y `/health` sigue accesible localmente. La regla WAF extiende el bloqueo al sitio completo.
- **Load shedding.** `LoadSheddingMiddleware` cuenta las peticiones `/api/*` en vuelo y responde 503 con `Retry-After` al superar `MAX_INFLIGHT_REQUESTS`. `/health` siempre queda disponible.
- **CORS y secretos.** Mantén `CORS_ORIGINS` con los dominios reales, no publiques `backend/.env` y rota las claves de Turnstile y del proveedor de IA si se filtran.

## Verificar y preparar para Git

~~~powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
cd ..\frontend
npm ci
npx playwright install chromium
npm run lint
npm run build
npm test
~~~

Para reutilizar Edge instalado en Windows, ejecuta `$env:PLAYWRIGHT_CHANNEL='msedge'` antes de `npm test`. Si Uvicorn está en el puerto 8000 con aprendizaje habilitado, `$env:RUN_LIVE_API='1'` activa también la prueba que consulta la API real y guarda una valoración. `npm test` levanta su propio Vite en el puerto 5174.

## Solución de problemas

| Síntoma | Causa y solución |
| --- | --- |
| `Failed to resolve import "three/addons/controls/OrbitControls.js"` | Falta `three` en `frontend/node_modules`. Ejecuta `npm install` dentro de `frontend/` y reinicia Vite. Verifica con `Test-Path node_modules\three\examples\jsm\controls\OrbitControls.js`. |
| El mapa queda en blanco o muestra un aviso de WebGL | El navegador no pudo crear el contexto 3D. Actualiza el navegador, habilita aceleración por hardware o prueba en Edge/Chrome. |
| `npm run dev` no responde en 5173 | Revisa si el puerto está ocupado con `Get-NetTCPConnection -LocalPort 5173`. Vite elegirá otro puerto si está libre; lee la URL que imprime la terminal. |
| El chat devuelve error de conexión | Confirma que Uvicorn está en `127.0.0.1:8000` y que `GET /health` responde. Si cambiaste el puerto, ajusta el proxy de `frontend/vite.config.ts`. |
| 429 en el chat | Se superó `RATE_LIMIT`. El encabezado `Retry-After` indica cuántos segundos esperar. |
| 503 en el chat | Revisa si el mensaje indica saturación, falta del secreto de Turnstile o indisponibilidad de Siteverify. |
| 403 con «solo para conexiones desde Chile» | Geobloqueo activo. Desactiva `GEO_BLOCKING_ENABLED` en local o configura bien `GEOIP_HEADER`/`GEOIP_DB_PATH`. |
| El captcha no aparece | El widget invisible se carga si se define `VITE_TURNSTILE_SITE_KEY`. Recompila o reinicia Vite después de configurarlo. |
| Los tests de Playwright no encuentran el navegador | Ejecuta `npx playwright install chromium` dentro de `frontend/`. |
| `npm ci` falla por lockfile desactualizado | Ejecuta `npm install` una vez, confirma que `package-lock.json` incluye `three` y vuelve a `npm ci`. |

### Publicar cambios en el repositorio compartido

La carpeta extraída del Escritorio es una copia del proyecto. Para publicar los cambios y conservar el historial compartido, aplica el parche completo en un clon limpio.

~~~powershell
git clone https://github.com/vichogol/ASISTENTE-VIRTUAL.git
cd ASISTENTE-VIRTUAL
git switch -c mejora/asistente-conversacional
$parche = 'C:\ruta\mejora-asistente-municipal.patch'
git apply --check $parche
git apply $parche
git status --short
git add -A
git diff --cached --stat
git commit -m "Mejora el asistente municipal y sus respuestas"
git push -u origin mejora/asistente-conversacional
~~~

Cambia la ruta del parche por la ubicación real del archivo descargado. Si la comprobación del parche falla, revisa en qué rama estás y si ese trabajo ya estaba aplicado. Después del push, abre el repositorio en GitHub y crea un pull request desde `mejora/asistente-conversacional` hacia `main`. Si tu cuenta carece de acceso de escritura, publica la rama en un fork y abre el pull request hacia el repositorio compartido.

Consulta [el estado y los límites de la entrega](ESTADO_PROYECTO.md) y [la documentación de las entregas anteriores](docs/entrega-2/00-INDICE.md).
