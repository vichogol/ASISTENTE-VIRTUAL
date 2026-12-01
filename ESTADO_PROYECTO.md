
# Estado de Peñalolín, asistente municipal de Peñalolén

Actualizado el 30 de noviembre de 2026.

## Perímetro y puesta en marcha

- Geobloqueo activo para la API. Permite Chile y bloquea conexiones públicas de país desconocido. Las cabeceras de visitante y país solo se aceptan desde un proxy configurado.
- Cuota de 30 peticiones por IP cada 30 minutos, con contadores separados para chat y valoraciones, por proceso. El límite simultáneo de la API está activo con 40 peticiones por proceso.
- Turnstile invisible implementado en ambos lados y exigido por defecto en el chat. Pendiente cargar las claves reales, recompilar el frontend y validar el dominio. El chat responde 503 hasta que se configure el secreto.
- Plantilla Nginx de origen privado disponible. Pendiente instalar el proxy y publicar el túnel, HTTPS y la regla WAF. Falta validar el acceso desde Chile y desde fuera al dominio real, medir carga y compartir cuota si se despliega más de un proceso.
- [Guía de despliegue, variables y comprobaciones](docs/perimetro.md).

## Entrega web

- Mapa móvil a pantalla completa con selector, ficha, indicaciones y alternativa sin WebGL. Verificado en Chrome con pantalla táctil emulada. Queda probar Safari en iPhone y Android en equipos físicos.
- La exportación de conversación a JSON queda disponible mediante `VITE_ENABLE_CHAT_EXPORT=true`. El botón viene oculto.

- Interfaz adaptable con el lema municipal, avatar original inspirado en montaña y sol, y animación que sigue la preferencia de movimiento reducido. El chat incluye accesos rápidos, fuentes, acciones, derivación y valoración.
- Fondo y encabezado institucional `#252D6B` con texto blanco y acentos `#FF8500` y `#0450C0`. Las tarjetas y las fichas del mapa comparten la misma fotografía y su crédito.
- Catálogo de 15 recintos con dirección consultable. Doce fichas tienen una ubicación 3D vinculada a OpenStreetMap, incluyendo recintos que comparten emplazamiento. CAF, Bodega y Mediación tienen enlace para llegar con su dirección publicada y quedan pendientes de coordenadas confirmadas.
- Three.js se carga al abrir el visor. La escena incorpora elevación real, red vial, parques y árboles representativos. El foco de cámara se anima al elegir un recinto, y pasa directamente a la nueva vista con movimiento reducido. La lista, las fotos y los enlaces permanecen disponibles si WebGL no funciona.
- Chimkowe, Consistorial y Yunus tienen modelos diferenciados a partir de huellas cartográficas y referencias visuales. Fachadas, cubiertas, materiales y jardinería tienen un nivel de detalle orientativo.
- Peñalolín se presenta antes de la recuperación RAG cuando recibe un saludo o una pregunta como «¿Quién eres?». Las consultas abreviadas combinan intención y palabras clave. La búsqueda difusa corrige cambios de una letra y transposiciones si el vocabulario de las fichas ofrece una interpretación clara.
- La recuperación combina lógica local contextual con una expansión opcional mediante FreeLLMAPI. El modelo solo propone sinónimos y nombres probables para buscar; la respuesta se toma de una ficha oficial revisada. El nombre del modelo se configura con `FREELLMAPI_MODEL` (por defecto `auto`), así se puede cambiar por uno de menor consumo sin modificar el código. La capa local funciona si no hay clave o proveedor disponible; los resúmenes de IA están apagados por defecto.
- Recuperación con el Excel oficial y opción de añadir Chroma. La base se consulta en modo lectura. El servicio ofrece derivación en caso de incertidumbre, ausencia de evidencia o consultas sobre expedientes particulares.
- Historial auditable en SQLite, con feedback por sesión, umbrales y control de vigencia por versión de ficha. El sistema ajusta la recuperación de fichas municipales existentes.
## Canales reservados para desarrollo

- **WhatsApp:** el webhook piloto se conserva desactivado (`WHATSAPP_ENABLED=false`). La ruta del proxy queda comentada en la plantilla. Se verificaron el desafío, la firma y la deduplicación con eventos simulados. Queda conectar el número de prueba de Meta y validar el flujo real. Antes de usar un número municipal se requiere una cola persistente y deduplicación que sobreviva a reinicios.
- **Telegram:** conserva la capa común de mensajería. Queda implementar el adaptador que recibe y responde mensajes y probarlo con un bot de desarrollo.
- **Común a ambos:** mismo motor y fichas municipales que la web, sesión por cuenta y canal, cuota por cuenta y tope de concurrencia compartido dentro del proceso. La derivación a la web mantiene geobloqueo y Turnstile. Las respuestas directas del piloto requieren habilitación explícita.
- [Guía para desarrolladores y pasos de reactivación](docs/canales.md).

## Archivos por componente

| Componente | Archivos |
| --- | --- |
| Lectura de Excel, normalización y evidencias | `backend/app/services/knowledge.py` |
| Búsqueda y composición de respuesta | `retrieval.py`, `rag.py` y `vector_store.py` dentro de `backend/app/services/` |
| Directorio y derivación | `backend/app/services/place_catalog.py` y `backend/app/services/municipal.py` |
| Feedback, promoción y revocación | `backend/app/services/learning.py` |
| Interfaz, fotos y visor | `frontend/src/MapViewport.tsx`, `mapScene.ts`, `mapBuildings.ts`, `mapLandscape.ts` y `frontend/public/recintos/` |
| Pruebas | `backend/tests/` y `frontend/tests/` |

Para cambiar de modelo, define `FREELLMAPI_MODEL` en `backend/.env` con un nombre aceptado por el router y reinicia el backend. El modelo objetivo de menor consumo aún debe elegirse en el proveedor. Mantén los contactos y recintos alineados con los enlaces oficiales guardados en el catálogo. La derivación usa el directorio oficial para indicar dónde confirmar información que cambia con el tiempo.

## Fotografías y cartografía

- Consistorial usa la fotografía del encargo. El render adjunto de Chimkowe sirvió de referencia para la cubierta y el basamento. La fotografía de Chimkowe es de Carlos Figueroa Rojas, en resolución reducida por Wikimedia Commons, con licencia CC BY-SA 4.0. [Archivo original](https://commons.wikimedia.org/wiki/File:Centro_Cultural_Chimkowe,_Pe%C3%B1alol%C3%A9n,_Santiago_20260916_03.jpg) · [Licencia](https://creativecommons.org/licenses/by-sa/4.0/).
- Las otras fotografías identifican el CAV, la Piscina, el interior de San Luis, el acceso compartido a KINTUN y Centro de Adulto Mayor, la fachada de Ictinos 1626 y las vistas aéreas rotuladas de Yunus y Registro Civil. Las fichas distinguen las fotografías interiores y de contexto. [CAV](https://gubbinsarquitectos.cl/galeria-cav) · [Piscina](https://deportespenalolen.cl/blog/2020/11/26/piscina-temperada-reabre-sus-puertas-la-primera-semana-de-diciembre/) · [San Luis](https://chimkowe.cl/wp-content/uploads/2021/10/Ficha-Tecnica-CCCSL.pdf#page=4) · [KINTUN](https://www.flickr.com/photos/penalolen/10192400613/in/album-72157636399494125/) · [Ictinos](https://www.penalolen.cl/wp-content/uploads/2024/05/Revista-Nosotras-Nov-2024.pdf#page=8) · [Catastro del Centro Cívico](https://participa.penalolen.cl/uploads/archivos/a-PSCC_CATASTRO_URBANO_CENTRO_CIVICO_PENALOLEN_Art%2072_230623.pdf).
- CAF, Bodega Municipal, Edificio Orientales y Juzgado muestran su ficha y dirección mientras falta confirmar una fotografía del recinto. [Sucursales municipales](https://tramites.penalolen.cl/Sucursales/listar) · [Edificios municipales](https://www.penalolen.cl/edificios-municipales/).
- Las calles, parques y huellas se extraen de OpenStreetMap con licencia ODbL 1.0. La malla se generó a partir de teselas Terrarium de Mapzen en zoom 12, índices X 1244–1245 e Y 2452–2453, con alturas de USGS/NASA SRTM. Los colores del suelo y la ubicación de los árboles se usan para representar el paisaje en el visor. [OpenStreetMap](https://www.openstreetmap.org/copyright) · [Mapzen y créditos del relieve](https://github.com/tilezen/joerd/blob/master/docs/attribution.md).
- Maravedies 1076 es la dirección que publica el portal de sucursales y la que usa el catálogo para Bodega Municipal. [Portal de sucursales](https://tramites.penalolen.cl/Sucursales/listar).

Consulta la [guía de instalación y pruebas](README.md).
