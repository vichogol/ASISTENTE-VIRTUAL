
# Fuentes municipales

`raw/preguntas_frecuentes_penalolen.xlsx` conserva el archivo municipal original. La hoja visible «Revisdas» contiene 843 fichas y es la referencia preferida. La hoja oculta «preguntasfrecuentes» aporta 191 fichas activas de referencia histórica. La hoja oculta «Hoja1» contiene nombres de dependencias y carece de preguntas y respuestas.

`snapshots/preguntas_frecuentes_penalolen.xlsx` es el respaldo versionado que usa el chat si el archivo original está bloqueado o no se puede leer. Al publicar una actualización del Excel, actualiza también ese respaldo. Una fuente personalizada configurada en `FAQ_PATH` se usa exclusivamente para esa instancia.

La base SQLite de interacciones y el índice semántico opcional se generan en `processed/`, excluido de Git. Las reglas de derivación y los recintos con dirección y coordenadas trazables están en `backend/app/services/municipal.py`.
