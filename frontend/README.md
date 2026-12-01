
# Interfaz del asistente de Peñalolén

Desde esta carpeta, instala el proyecto con `npm ci` y levanta Vite con `npm run dev`. El proxy de Vite conecta `/api` con el backend en `127.0.0.1:8000`. En un servidor separado, define `VITE_API_URL` antes de compilar la aplicación.

`npm ci` instala `three`, necesario para `three/addons` en el mapa 3D. Si aparece `Failed to resolve import "three/addons/..."`, ejecuta `npm install` y reinicia Vite.

Copia `.env.example` a `.env` solo si necesitas apuntar a otra API o activar Turnstile:

~~~powershell
Copy-Item .env.example .env
~~~

- `VITE_API_URL`: URL pública del backend. Déjalo vacío para usar el proxy de Vite.
- `VITE_TURNSTILE_SITE_KEY`: clave pública de Cloudflare Turnstile. Guárdala en `.env.local` y recompila para producción. El secreto queda solo en el backend. Para desarrollo sin claves desactiva Turnstile en el backend. [Guía de despliegue](../docs/perimetro.md).
- `VITE_ENABLE_CHAT_EXPORT`: cambia a `true` para mostrar el botón de exportación JSON durante la revisión.

La interfaz espera entre 1,5 y 2,5 segundos antes de mostrar una respuesta correcta para que el indicador de búsqueda resulte natural.

Ejecuta `npm run lint`, `npm run build` y `npm test` para verificarla. Instala el navegador de pruebas con `npx playwright install chromium`. Consulta [la guía del proyecto](../README.md) para ejecutar Playwright con Edge y habilitar la prueba con la API real.
