
# Fuentes municipales

`raw/preguntas_frecuentes_penalolen.xlsx` conserva el archivo municipal original. La hoja visible «Revisdas» contiene 843 fichas y es la referencia preferida. La hoja oculta «preguntasfrecuentes» aporta 191 fichas activas de referencia histórica. La hoja oculta «Hoja1» contiene nombres de dependencias y carece de preguntas y respuestas.

`snapshots/preguntas_frecuentes_penalolen.xlsx` es el respaldo versionado que usa el chat si el archivo original está bloqueado o no se puede leer. Al publicar una actualización del Excel, actualiza también ese respaldo. Una fuente personalizada configurada en `FAQ_PATH` se usa exclusivamente para esa instancia.

La base SQLite de interacciones y el índice semántico opcional se generan en `processed/`, excluido de Git. Las reglas de derivación y los recintos con dirección y coordenadas trazables están en `backend/app/services/municipal.py`.

## Formato de las fichas de Yunus

El Excel contiene 49 fichas de Corporación Yunus en las que la descripción guarda el área (por ejemplo, «Desarrollo Laboral») y la columna de etiquetas guarda la respuesta. El lector reconoce esa combinación en ambos archivos y la corrige al cargar, sin modificar el Excel. Las etiquetas del resto de la base conservan su función de búsqueda. Si se usa la búsqueda semántica opcional, vuelve a ejecutar `python scripts/ingest.py` desde `backend/` para regenerar el índice.

Las preguntas con varias fichas revisadas que discrepan se derivan a la unidad correspondiente y conservan las referencias para revisión municipal. En la auditoría se identificaron 13 grupos, entre ellos horarios de OIRS, integrantes del Concejo, patentes y subsidios. La Municipalidad debe unificar las fichas de estos grupos antes de que el asistente pueda ofrecer una sola respuesta.

Grupos de identificadores en «Revisdas» para la revisión de contenidos: `62/689`, `195/572`, `196/573`, `206/583`, `272/273/327`, `282/283/330`, `320/337`, `410/731`, `421/770`, `423/751`, `424/752`, `433/775` y `436/777`.
