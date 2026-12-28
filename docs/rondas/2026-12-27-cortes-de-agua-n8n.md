# 2026-12-27 · Propuesta: cortes de agua de la Sunass con n8n

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `ext_sunass.py` ya cuenta los cortes en curso por departamento. Falta el distrito, la dirección, la causa y la alerta. No hay otro flujo de n8n que lea la Sunass | Sin prueba: revisión de lo que existe |
| R1 | Dejar el flujo que hoy corre en un equipo local, con su nota, para que se revise y pase al n8n del proyecto. No cambia el sitio, los otros flujos ni la publicación | `n8n/test/cortes-agua.test.mjs` |
| R2 | [Registro de interrupciones de la Sunass](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html) y la ficha PDF de cada corte | Resultado publicado en la rama `data-cortes-agua` |
| R3 | Dejar solo un enlace (no se puede revisar ni probar aquí); solo el JSON y una nota (fue la primera versión: el CI no probaba ese archivo con n8n real y el código no pasaba por el medidor de complejidad); elegido, tras la revisión del dueño: código en `n8n/lib` y `n8n/nodes`, construido por `build.mjs` a `n8n/cortes-agua/`, fuera de `n8n/dist` hasta que se active | `node n8n/build.mjs --check` sigue al día |
| R4 | Once objeciones abajo | Las pruebas de cada una |
| R5 | `n8n/cortes-agua.mjs`, `n8n/lib/cortes*`, `n8n/nodes/cortes-*` y la nota | `n8n/test/cortes-agua.test.mjs` |
| R6 | Mutaciones: otra credencial, formulario activo, rama `main`, conexión rota, umbral de lugar en 0, orden de códigos invertido, otra dirección de GitHub y pausa quitada o más corta. Cada una hace fallar una prueba | `n8n/test/cortes-agua.test.mjs`. Además, `n8n/test/e2e-cortes.mjs` corre el JSON en n8n real, con Sunass, GitHub y modelo falsos |
| R7 | Si el modelo falla, el CSV sale igual y la causa queda `pendiente`. Si la Sunass no responde o faltan más de una de cada cinco fichas, la corrida falla y no publica | `n8n/test/e2e-cortes.mjs` |
| R8 | Sin verificar: que la Sunass responda desde AWS y otro modelo que no sea Gemini. Lo revisó el dueño (primera versión); sin revisión de otros roles | Sin prueba: informe |

## Decision red team

Alternativas: ponerlo ya en `n8n/dist`, o abrir una incidencia con un enlace.

1. El archivo podía llevar una clave o un correo a un repositorio público. Fixed: `cortes de agua: el flujo no trae claves ni correos`.
2. Al publicar el flujo en un servidor, el formulario quedaba abierto a cualquiera. Fixed: viene desactivado, `cortes de agua: se importa apagado, sin formulario abierto a internet, y escribe solo en su rama de datos`.
3. El equipo local y la nube podían escribir a la vez. Does not apply: GitHub rechaza la escritura si la rama cambió desde que se leyó, y la nota pide apagar el local.
4. La Sunass puede no responder a AWS. Gap: se mide en ese n8n antes de publicar; un bloqueo no se evade.
5. Las fichas se pedían de ocho en ocho, contra la regla de 1 segundo entre peticiones a un servidor público del Perú. Fixed: `cortes de agua: la Sunass recibe una ficha por segundo`. Lo halló la revisión.
6. Una corrección del motivo o de la empresa no se volvía a leer. Fixed: `solo se piden las fichas nuevas o cambiadas y las que comparten empresa y horario con ellas`. Lo halló el dueño.
7. El PDF puede corregirse sin que cambie el registro. Trade-off T200: se relee lo de los últimos dos días.
8. Una ficha caída quedaba solo en un resumen que n8n no guarda. Fixed: `estado.json` en la rama de datos, `el CSV y su estado salen en un solo commit, hijo del que se leyó, y la rama no se fuerza`. Lo halló el dueño.
9. El texto libre podía llevar un nombre al proveedor del modelo. Fixed: el modelo viene apagado, `con usar_modelo en «no», ningún texto de las fichas llega al modelo ni al agente`. Lo halló el dueño.
10. Las pruebas corrían cada nodo sin sus bibliotecas y no vieron un nombre declarado dos veces. Fixed: lo detuvo la prueba con n8n real, y ahora `cada nodo Code compila con sus bibliotecas, tal como lo recibe n8n`.
11. El CSV y `estado.json` se escribían uno tras otro: si fallaba el segundo, quedaba un CSV nuevo con el estado anterior. Fixed: un solo commit con los dos, `n8n/test/e2e-cortes.mjs` hace fallar cada una de las tres escrituras. Lo halló el dueño.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T200 | 2026-12-28 | El flujo de cortes de agua relee las fichas de los últimos dos días, no todas | Si la empresa corrige el PDF de un corte más antiguo sin tocar el registro, el CSV conserva lo anterior | El registro no da la versión de la ficha y releer todas serían unas 1200 peticiones al día a la Sunass. De 181 fichas comparadas tras unas 25 horas, ninguna cambió | Si se halla una corrección que el CSV no recogió, o si la Sunass publica la versión de la ficha |
