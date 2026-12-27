# Cortes de agua de la Sunass (propuesta, en revisión)

Flujo de n8n que lee el [registro de interrupciones de la Sunass](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html), abre la ficha PDF de cada corte y publica un CSV con lugar, causa, duración y alerta. Una versión previa, sin la pausa entre fichas, corre cada día a las 7:00 de Lima en un n8n local (2.47.7, Windows): solo funciona si ese equipo está encendido. La propuesta es pasarlo al n8n del proyecto.

`enso-n8n-cortes-agua.json` es ese flujo, con estos cambios:

- Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)`, la que usa el recolector. El nodo «Gemini» viene sin credencial.
- El nodo «Formulario» viene desactivado: en un servidor abierto a internet, publicar el flujo dejaría un formulario sin contraseña con el que cualquiera podría lanzar corridas.
- Pide a la Sunass una ficha por segundo, como los demás flujos de este repositorio. El del equipo local pide ocho a la vez.
- Cambian la nota adhesiva y una línea de comentario del código.

El archivo no trae claves ni datos de personas.

## Estructura

```mermaid
flowchart TD
  T["Cada día a las 7 · Ejecutar a mano"] --> C["Configuración y Comprobar pedido<br/>14 días atrás y 14 adelante"]
  C --> G["Listar rama y Leer CSV publicado"]
  G --> S["Buscar en la Sunass"] --> E["Elegir fichas<br/>solo cortes nuevos o cambiados"]
  E --> P["Bajar ficha y Leer ficha<br/>PDF, una por segundo"]
  P --> M["Preguntar la causa (modelo)<br/>solo si la ficha no la deja clara"]
  M --> A["Agente investigador<br/>herramientas: leer_ficha y cortes_cercanos"]
  E --> R["Reunir filas"]
  P --> R
  M --> R
  A --> R
  R --> D["Quitar duplicados<br/>Python; si no hay ejecutor, JavaScript"]
  D --> V["Armar CSV<br/>horas seguidas, densidad y alerta"]
  V --> W["Publicar en GitHub<br/>solo si algo cambió"] --> Z["Resumen"]
```

| Tramo | Qué hace | Si falla |
|---|---|---|
| Pedido | Calcula las fechas (31 días como máximo) y lee el CSV ya publicado | La corrida se detiene sin publicar |
| Sunass | Pide la lista de cortes y baja solo las fichas nuevas o cambiadas | Una ficha que no abre queda nombrada en el resumen y se pide otra vez en la corrida siguiente |
| Causa | Primero lo que marcó la empresa, luego reglas de palabras, luego el modelo y al final el agente | El CSV sale igual y la causa queda `pendiente` para la corrida siguiente |
| Duplicados | Un código es una fila; los anulados salen; el mismo corte con dos códigos queda una vez | Si quedaran códigos repetidos o se perdiera un corte sin motivo, no publica |
| Publicación | Escribe `cortes_sunass.csv` en la rama `data-cortes-agua`, que no se une a `main` | Si otro escribió antes, GitHub rechaza el cambio |

## Resultado

[`cortes_sunass.csv`](https://github.com/PillB/observatorio-enso-peru/blob/data-cortes-agua/cortes_sunass.csv), con sus 21 columnas explicadas en el [README de la rama](https://github.com/PillB/observatorio-enso-peru/blob/data-cortes-agua/README.md). Corrida del 27 de diciembre de 2026 a las 16:47, de Lima ([`bf1284b`](https://github.com/PillB/observatorio-enso-peru/commit/bf1284ba)):

| Medida | Valor |
|---|---|
| Cortes en la tabla | 1184, con inicio del 1 de diciembre de 2026 al 8 de enero de 2027 |
| Nuevos en esa corrida | 88 |
| Códigos repetidos | 0. Al repetir la corrida no hubo filas nuevas ni publicación |
| Tipo | 815 imprevistos y 369 programados |
| De dónde salió la causa | 847 de la ficha, 216 de las reglas, 100 del modelo y 21 del agente |
| Alerta | 481 rojo, 210 naranja, 208 amarillo, 281 verde y 4 sin dato |

La alerta usa las horas seguidas sin agua en la zona y la densidad del distrito:

| Horas seguidas | Menos de 1500 hab/km² | 1500 hab/km² o más |
|---|---|---|
| Más de 8 | rojo | rojo |
| De 6 a 8 | amarillo | naranja |
| De 4 a menos de 6 | verde | amarillo |
| Menos de 4 | verde | verde |

El rojo, el amarillo desde 6 horas y el uso de la densidad los pidió el responsable de los datos. El naranja, los tramos menores de 6 horas y el límite de 1500 son una propuesta y se pueden cambiar.

El archivo de esta carpeta también se probó con n8n 2.44.4, la versión 2.x que usa el CI, con GitHub y el modelo falsos y una copia guardada del registro de la Sunass. Cargó los 440 cortes del 16 al 26 de diciembre y al repetir no agregó ninguno. En n8n 1.123 no se probó.

**Cuánto tarda.** Con una ficha por segundo, 441 fichas tomaron 8 minutos, y la repetición, con 20 fichas, 26 segundos. A ese ritmo una carga de 31 días, con unas 1200 fichas, tomaría unos 22 minutos (cálculo, no medida). El flujo se corta a los 60. En esas pruebas el modelo y la Sunass eran locales: con los de verdad tarda algo más.

## Para que corra en la nube

1. **Probar la Sunass desde ese n8n.** Importar el flujo y ejecutar solo hasta «Buscar en la Sunass». No está medido si responde desde AWS. Si responde con un bloqueo no se evade: tendría que correr en el [servidor del Perú](../../docs/servidor-peru.md).
2. **Elegir el modelo.** El flujo usa `gemini-3.5-flash-lite`, solo para la prueba. Para producción se reemplaza el nodo «Gemini» por otro modelo de chat que admita herramientas, por ejemplo con la credencial `OpenAI ENSO (n8n)`, y se conecta a «Preguntar la causa» y a «Agente investigador». Con otro modelo hay que volver a medir los aciertos.
3. **Revisar las credenciales.** Los tres nodos de GitHub deben mostrar `GitHub ENSO (n8n)`. Las claves se escriben solo en n8n.
4. **Python es opcional.** Si ese n8n tiene ejecutor de Python, actúan las reglas en Python. Si no, actúa el respaldo en JavaScript, con las mismas reglas. El campo `reglas` del resumen dice cuál actuó.
5. **Probar sin tocar los datos.** En «Configuración», cambiar `rama` por una de prueba, creada desde `data-cortes-agua`, y ejecutar a mano.
6. **Poner el «Error workflow»**, como en los otros flujos, para que avise si falla.
7. **Apagar el flujo del equipo local** el mismo día que se publique este, para que no escriban los dos.

## Límites

- La hora de retorno es la que anuncia la empresa. No confirma que el agua volvió.
- La densidad es el promedio del distrito: una ciudad dentro de un distrito extenso queda por debajo del límite.
- Las fichas traen nombre y correo de trabajadores. No se copian al CSV y se quitan antes de llamar al modelo, pero en el texto libre podría escaparse un nombre. Quien ponga otro proveedor de modelo debe tenerlo en cuenta.
- Una fila publicada no se vuelve a leer si solo cambia una regla de causas.
- La causa del corte 079299 está mal: es un mantenimiento programado y dice «Falla de bomba o pozo».
- `python/enso/tablero/ext_sunass.py` ya lee el mismo registro para contar los cortes en curso por departamento. Este flujo agrega distrito, dirección, causa y alerta. Que el sitio lea el CSV sería otro cambio.

## Si se aprueba

El código de los nodos está dentro del JSON. Falta partirlo en `n8n/lib` y `n8n/nodes`, armarlo con `n8n/build.mjs` hacia `n8n/dist` y sumarlo a la prueba con n8n real. Las fuentes, sus pruebas y la prueba de punta a punta existen fuera de este repositorio y se pueden traer en ese paso. `n8n/test/check-node-types.mjs` hoy no admite nodos conectados solo como modelo o herramienta, y habría que ampliarlo.
