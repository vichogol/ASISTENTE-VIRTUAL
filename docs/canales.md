# Telegram y WhatsApp

Los dos canales quedan en reserva para desarrollo. En el uso normal, deja `WHATSAPP_ENABLED=false` (valor por defecto) y conserva comentada la ruta del webhook en Nginx. Telegram tiene la capa común lista para integrarse en un futuro adaptador.

`app.services.channels.reply_to_message()` es la entrada común para los adaptadores. Un adaptador valida el evento del proveedor y pasa canal, remitente y texto. El resultado indica si debe mostrar una respuesta de Peñalolín, enlazar al chat web o avisar de un límite. Para respuestas directas, usa `rag.answer()` con una sesión separada por canal y remitente. El resultado incluye las mismas fichas, sugerencias, enlaces y derivaciones del sitio. Cada adaptador deberá convertir ese resultado en un mensaje del proveedor.

El límite de texto es de 1.000 caracteres. Se usa la misma política de cuota del backend, 30 cada 30 minutos, con contador por cuenta y por canal. En un mismo proceso, web y mensajería comparten el tope de 40 peticiones simultáneas. Al separar procesos, los límites de concurrencia y los contadores requieren coordinación externa.

Por defecto, el canal deriva al chat web HTTPS, donde siguen aplicándose Chile y Turnstile. La respuesta directa exige habilitarla explícitamente. Telegram y Meta no proporcionan la IP del remitente; un número chileno tampoco verifica su ubicación.

## Reactivar el piloto de WhatsApp

1. Crea o abre una app en [Meta for Developers](https://developers.facebook.com/apps/) y añade WhatsApp. En la configuración de la API, usa el número de prueba y agrega tu teléfono como destinatario de prueba. Envía `hello_world` desde el panel para confirmar que Meta puede entregar mensajes. [Plataforma oficial](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/).
2. Completa estas variables en `backend/.env` y reinicia la API:

   | Variable | Valor |
   | --- | --- |
   | `WHATSAPP_ENABLED` | `true` |
   | `WHATSAPP_ACCESS_TOKEN` | Token de acceso de la configuración de la API de WhatsApp |
   | `WHATSAPP_PHONE_NUMBER_ID` | ID del número de prueba |
   | `WHATSAPP_APP_SECRET` | Secreto de la app de Meta |
   | `WHATSAPP_VERIFY_TOKEN` | Valor aleatorio que eliges y repites al configurar el webhook |
   | `WHATSAPP_GRAPH_VERSION` | Versión `vN.N` que muestra el ejemplo de la API en el panel |
   | `WHATSAPP_TEST_RECIPIENTS` | Tu número de prueba en formato internacional, solo dígitos. Separa varios con comas. |
   | `WHATSAPP_WEB_URL` | URL pública HTTPS del asistente para conservar los controles web |
   | `WHATSAPP_ALLOW_DIRECT` | `false` para derivar a web. `true` permite respuestas en WhatsApp para los números de prueba. |

3. Descomenta la ruta exacta del webhook en la [plantilla Nginx](../infra/penalolin.nginx.conf.example), valida con `nginx -t` y recarga el proxy. Registra `https://TU_DOMINIO/webhooks/whatsapp` en Meta como URL de devolución. Usa el mismo token de verificación del paso anterior y suscribe el campo `messages`. En Cloudflare, excluye **solo esa ruta** de la regla por país para que lleguen los eventos de Meta. El GET confirma el desafío y el POST verifica `X-Hub-Signature-256` sobre el cuerpo original. [Verificación de webhooks de Meta](https://developers.facebook.com/docs/graph-api/webhooks/getting-started/).
4. Escríbele al número de prueba desde tu teléfono autorizado. Verifica primero el enlace web. Si quieres probar respuestas directas, habilítalas y prueba una consulta con faltas de escritura, una repregunta sobre TAG y la consulta 31.

El piloto procesa texto y conserva hasta 4.096 IDs recientes en memoria para evitar reenvíos duplicados dentro del proceso. Antes de conectar el número municipal, faltan prueba real, cola persistente y deduplicación compartida para recuperarse de reinicios y trabajar con varias réplicas.

Para volver a dejar el piloto en reserva, configura `WHATSAPP_ENABLED=false`, reinicia la API y retira el registro del webhook de Meta, la ruta del proxy y su excepción de Cloudflare si llegaste a activarlos.

## Telegram

El adaptador puede usar `getUpdates` con long polling en un único worker, mantener el offset y aceptar mensajes de texto de chats privados. La primera prueba usaría un bot creado con [@BotFather](https://t.me/BotFather). El token queda en el servidor. [Recepción de mensajes de Telegram](https://core.telegram.org/bots/faq#getting-updates).
