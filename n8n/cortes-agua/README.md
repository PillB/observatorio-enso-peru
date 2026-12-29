# Cortes de agua de la Sunass (propuesta, en revisión)

Flujo de n8n que lee el [registro de interrupciones de la Sunass](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html), abre la ficha PDF de cada corte y publica un CSV con lugar, causa, duración y alerta. Una versión previa, sin la pausa entre fichas, corre cada 3 horas, de 7:00 a 22:00 de Lima, en un n8n local (2.47.7, Windows): solo funciona si ese equipo está encendido. La propuesta es pasarlo al n8n del proyecto.

`enso-n8n-cortes-agua.json` es la versión para el n8n del proyecto. Lo que cambia:

- Los nodos de GitHub apuntan a la credencial `GitHub ENSO (n8n)`, la que usa el recolector. El nodo «Gemini» viene sin credencial.
- **El modelo viene apagado** (`usar_modelo` = `no`): ningún texto de las fichas sale de n8n.
- El nodo «Formulario» viene desactivado: en un servidor abierto a internet, publicar el flujo dejaría un formulario sin contraseña con el que cualquiera podría lanzar corridas.
- Pide a la Sunass una ficha por segundo, como los demás flujos de este repositorio. El del equipo local pide ocho a la vez.
- Vuelve a leer lo que la empresa corrige y deja escrito cómo terminó cada corrida.

El JSON no se edita a mano: sale de `n8n/cortes-agua.mjs`, `n8n/lib/cortes*` y `n8n/nodes/cortes-*` con `node n8n/build.mjs`.

El archivo no trae claves ni datos de personas.

## Estructura

```mermaid
flowchart TD
  T["Cada 3 horas, de 7 a 22 · Ejecutar a mano"] --> C["Configuración y Comprobar pedido<br/>14 días atrás y 14 adelante"]
  C --> G["Leer rama, Leer CSV y estado publicados<br/>en el mismo commit"]
  G --> S["Buscar en la Sunass"] --> E["Elegir fichas<br/>solo cortes nuevos o cambiados"]
  E --> P["Bajar ficha y Leer ficha<br/>PDF, una por segundo"]
  P --> M["Preguntar la causa (modelo)<br/>apagado; solo si la ficha no la deja clara"]
  M --> A["Agente investigador<br/>herramientas: leer_ficha y cortes_cercanos"]
  E --> R["Reunir filas"]
  P --> R
  M --> R
  A --> R
  R --> D["Quitar duplicados<br/>Python; si no hay ejecutor, JavaScript"]
  D --> V["Armar CSV<br/>horas seguidas, densidad y alerta"]
  V --> W["Crear árbol y Crear commit<br/>el CSV, si cambió, y estado.json"] --> X["Avanzar rama<br/>sin forzar"] --> Z["Resumen"]
```

| Tramo | Qué hace | Si falla |
|---|---|---|
| Pedido | Calcula las fechas (31 días como máximo) y lee el CSV ya publicado | La corrida se detiene sin publicar |
| Sunass | Pide la lista de cortes y baja las fichas nuevas, las que cambiaron en el registro (horario, tipo, estado, motivo o empresa) y las de los últimos días | Una ficha que no abre queda nombrada en `estado.json` y se pide otra vez en la corrida siguiente. Si fallan más de dos y más de una de cada cinco, sin contar las que ya habían fallado antes, termina en error y no publica |
| Causa | Primero lo que marcó la empresa y luego reglas de palabras. Con `usar_modelo` = `si`, después el modelo y al final el agente | El CSV sale igual y la causa queda `pendiente` |
| Duplicados | Un código es una fila; los anulados salen; el mismo corte con dos códigos queda una vez | Si quedaran códigos repetidos o se perdiera un corte sin motivo, no publica |
| Publicación | Escribe `cortes_sunass.csv` y `estado.json` en un solo commit de la rama `data-cortes-agua`, que no se une a `main`. Si el CSV no cambió, va solo el estado | La corrida termina en error y la rama queda como estaba. También si otro publicó mientras tanto: la rama nunca se fuerza |

## Cómo se sabe si una corrida salió bien

n8n no guarda las corridas de este flujo que terminan bien, porque llevan los PDF. Por eso cada una deja `estado.json` en la rama de datos, con la hora, las fichas pedidas y leídas, las que faltaron con su motivo y las causas pendientes. `resultado` dice:

| Valor | Significa |
|---|---|
| `sin_novedades` | Se leyó todo y el CSV ya estaba al día |
| `completo` | Se leyó todo y se publicó un CSV nuevo |
| `parcial` | Faltaron fichas: hasta dos, o una de cada cinco si son más, entre las que se piden por primera vez, más cualquiera de las que ya habían fallado. `fichas_pedidas` y `sin_ficha` dicen cuántas |

Los dos archivos se publican en el mismo commit, así que el estado siempre describe el CSV que tiene al lado. Quien lea los dos debe pedirlos en un mismo commit, no uno tras otro por el nombre de la rama. `csv_cambio` dice si esa corrida tocó el CSV.

Una corrida con error no toca ninguno de los dos. n8n la guarda y corre el «Error workflow». Si la hora de `estado.json` tiene más de un día, el flujo no corrió o falló.

El límite de dos fichas y una de cada cinco es una propuesta (`PERDIDA_TOLERADA` y `PERDIDA_MAXIMA` en `n8n/lib/cortes.js`).

## Cuándo se vuelve a leer una ficha

- Si en el registro cambian el horario, el tipo, el estado, el motivo o la empresa.
- Si el corte empezó hace dos días o menos, o todavía no empieza (`revisar_dias` = 2). El PDF puede corregirse sin que cambie el registro, que no da la versión de la ficha. Esta relectura se hace una vez al día, en la primera corrida que termina bien (`revision` en `estado.json`); las demás piden solo lo nuevo o cambiado.
- Si la ficha falló en una corrida anterior (`por_releer` en `estado.json`). Si esa corrida pidió otras fechas, sigue anotada hasta la que las vuelva a pedir.
- Si el corte comparte empresa y horario con uno de los anteriores, para reconocer duplicados.

El plazo de dos días es una propuesta con una medida corta detrás. Se compararon 181 fichas de los cortes más recientes, del 26 de diciembre hacia atrás, con su copia de unas 25 horas antes: ninguna cambió en lo que se publica. Con esa muestra, hasta un 2 % podría corregirse en un día sin que se vea. En el registro, uno de 443 cortes cambió en ese tiempo, y ese sí se vuelve a leer.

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

`n8n/test/e2e-cortes.mjs` corre este mismo archivo en n8n de verdad, con Sunass, GitHub y modelo falsos, y el CI lo repite en las dos versiones. Prueba una ficha caída, su recuperación, una corrida sin novedades, un motivo corregido, todas las fichas caídas, una falla en cada una de las tres escrituras a GitHub, otra corrida que publica a la vez, el modelo encendido y un duplicado que llega cuando la ficha de su gemelo no abre.

**Cuánto tarda.** Con una ficha por segundo, 441 fichas tomaron 8 minutos, y la repetición, con 20 fichas, 26 segundos. A ese ritmo una carga de 31 días, con unas 1200 fichas, tomaría unos 22 minutos (cálculo, no medida). El flujo se corta a los 60. En esas pruebas el modelo y la Sunass eran locales: con los de verdad tarda algo más.

## Para que corra en la nube

1. **Probar la Sunass desde ese n8n.** Es la línea «Sunass, cortes de agua» del flujo de una sola vez [`probar-fuentes`](../probar-fuentes/enso-n8n-probar-fuentes.json), en el [paso 10 de la guía](../../docs/n8n.md#puesta-al-día-en-una-sola-sesión). No está medido si responde desde AWS. Si responde con un bloqueo no se evade: tendría que correr en el [servidor del Perú](../../docs/servidor-peru.md).
2. **Decidir si se usa un modelo.** Sin él, las causas que la ficha no deja claras quedan `pendiente`; en la tabla de hoy las resolvió el modelo en 121 de 1184 cortes. Para usarlo hay que poner `usar_modelo` en `si` y aceptar que el texto libre de esas fichas sale hacia el proveedor. El flujo trae `gemini-3.5-flash-lite`, solo para la prueba. Se puede reemplazar el nodo «Gemini» por otro modelo de chat que admita herramientas, por ejemplo con la credencial `OpenAI ENSO (n8n)`, y se conecta a «Preguntar la causa» y a «Agente investigador». Con otro modelo hay que volver a medir los aciertos.
3. **Revisar las credenciales.** Los seis nodos de GitHub deben mostrar `GitHub ENSO (n8n)`. Las claves se escriben solo en n8n.
4. **Python es opcional.** Si ese n8n tiene ejecutor de Python, actúan las reglas en Python. Si no, actúa el respaldo en JavaScript, con las mismas reglas. El campo `reglas` del resumen dice cuál actuó.
5. **Probar sin tocar los datos.** En «Configuración», cambiar `rama` por una de prueba, creada desde `data-cortes-agua`, y ejecutar a mano.
6. **Poner el «Error workflow»**, como en los otros flujos. Sin él, una corrida con error queda guardada en n8n pero no avisa a nadie.
7. **Apagar el flujo del equipo local** el mismo día que se publique este, para que no escriban los dos.

## Límites

- La hora de retorno es la que anuncia la empresa. No confirma que el agua volvió. El registro da dos, la de restablecimiento y la de reapertura: vale la más tardía y, si se separan más de tres días o una no es posterior al inicio, la que resulta creíble. Es la regla de `_fin` en `python/enso/tablero/ext_sunass.py`. Si ninguna es posterior al inicio, `horario_dudoso` dice `si` y el corte no lleva color.
- La densidad es el promedio del distrito: una ciudad dentro de un distrito extenso queda por debajo del límite.
- Las fichas traen nombre y correo de trabajadores. No se copian al CSV ni a `estado.json`. Con el modelo encendido se quitan antes de llamarlo, pero en el texto libre podría escaparse un nombre: por eso viene apagado.
- Una fila publicada no se vuelve a leer si solo cambia una regla de causas, ni si la empresa corrige el PDF de un corte que empezó hace más de dos días.
- Si se relee una ficha cuya causa halló el modelo, se conserva esa causa mientras el motivo sea el mismo.
- En un corte imprevisto, «quebrada» cuenta como lluvia o huaico salvo justo detrás de AA.HH., urbanización, calle, jirón, avenida o pasaje. Un lugar nombrado de otra forma («en Quebrada Seca», «sector Quebrada Verde») puede salir con esa causa sin que haya llovido. Se prefiere ese error a perder un huaico.
- La causa del corte 079299 está mal: es un mantenimiento programado y dice «Falla de bomba o pozo».
- El Tablero ya lee este CSV: `python/enso/tablero/ext_sunass_detalle.py` toma de él el distrito, la dirección, la causa y los cortes anunciados. Si se quita o se renombra una de las columnas que exige, la prueba `el CSV trae todas las columnas que exige el Tablero` falla.
- Si las dos horas de retorno de un corte están mal escritas y dicen lo mismo, no hay con qué notarlo.

## Si se aprueba

Falta pasar el JSON a `n8n/dist` (de `PROPOSALS` a `WORKFLOWS` en `n8n/build.mjs`), sumarlo a la tabla de `docs/n8n.md` y al diagrama de arquitectura, y publicarlo en el n8n del proyecto.
