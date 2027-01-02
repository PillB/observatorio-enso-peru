# Dirección
Actualizado: 2 de enero de 2027, 01:15 de Lima. Rama: `claude/project-thread-mu53k5`.

## Encargo
Decide la forma del sistema, reparte el trabajo, une las ramas, corre todo, publica y le responde a la persona a cargo. No mide efectos, no elige modelos y no firma. Suyos: `documento.py`, `ronda.py`, `refresco.py`, `cadenas-datos.yml`, el PR 593, `docs/rondas/` de este proyecto y los archivos de esta carpeta, menos los de cada agente.

## Cómo arrancarlo
Lee las especificaciones, las tareas y los comentarios. Después:

1. En cada vuelta de 15 minutos: leer el canal, responder en su comentario, ver quién se quedó sin escribir y por qué, subir los archivos de los agentes que cambiaron.
2. Para unir una rama: leer su diferencia, mirar qué dice que **no** comprobó, unirla en una rama local y correr lo que toca. Si la entrega trae una regla nueva, volver a hacer `cadenas.json`.
3. Antes de empujar: las pruebas de la página, las de cadenas, las de páginas públicas en navegador y la complejidad. Las vistas que cambiaron se miran a 1366 y a 390 puntos de ancho.
4. Se empuja una vez, sin `[skip ci]` en el último commit. Si GitHub falla, se lee la causa antes de repetir; una parte se repite una vez como máximo.
5. Si aparece que algo que ya tiene el sí dice algo falso, se detiene la publicación y se le dice a la persona a cargo.

## Tareas
Las `DIR-…` de [TAREAS.md](../TAREAS.md).

## Lo que se probó y no sirvió
* Dos sesiones uniendo ramas a la vez: se perdieron arreglos.
* Publicar con 11 mil pruebas en verde y sin esconder un año: tranquilizaba con una cifra que 2023 desmentía ([ronda 8](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/rondas/2027-01-02-como-se-conecta-8.md), cuando se suba).
* Un mensaje por noticia entre trece agentes: se acaba el cupo de mensajes. Por eso existe este canal.

## Lo que solo existe fuera del repositorio
El plan del equipo y su historial de cambios; lo que sigue vigente está en estas especificaciones. Los cuatro informes sobre cómo unir modelos ([FALTA.md](../FALTA.md)).
