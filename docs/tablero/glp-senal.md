# La señal de GLP vehicular, a prueba

Dice en qué provincias **podría** estar faltando GLP para vehículos. Es una señal propia de este observatorio, sin confirmar y no
oficial. Sale debajo del detalle de combustible: en `#/detalle/combustible`, en su ventana y, sin cuenta, en
`#/publico/combustible`. Junto al nombre lleva una «t» pequeña, que quiere decir «en prueba»: al tocarla se explica
(`public/assets/js/tablero/en-prueba.js`).

**No alimenta nada más:** ni avisos, ni mensajes, ni el color de un tema, ni el resumen. `test_glp_pantalla.py` revisa que fuera del
detalle no aparezca.

## Qué mira y qué no

Esto es para el equipo. La pantalla dice solo cómo leer la señal; lo que no ve está también en
[limites-y-pendientes.md](limites-y-pendientes.md#glp-vehicular).

Cada grifo registra su precio en OSINERGMIN, casi siempre todos los días. Cuando se queda sin producto suele dejar de registrarlo. La
señal cuenta cuántos grifos que registraban seguido callaron.

| Pregunta | Respuesta |
|---|---|
| ¿Qué producto? | Solo GLP para vehículos. No ve balones, gasolina ni diésel |
| ¿Dónde? | Unas 15 provincias. En las demás hay menos de 12 grifos con GLP y no se compara |
| ¿De cuándo? | De ayer o de anteayer. La fecha de los datos se ve siempre |
| ¿Y si falta en todo el país? | **No lo ve.** Compara cada provincia con las demás. Si callan grifos en todo el país, la señal se esconde y dice por qué |
| ¿«Ninguna provincia revisada se aparta del resto del país» quiere decir que hay gas? | No. Quiere decir que en ninguna callaron muchos más grifos que en el resto: la diferencia no llegó a 25 puntos |
| ¿Por qué más puede callar un grifo? | Un feriado, una falla del registro o un cierre. Por eso se dice «posible» |

## La regla

Se escribió antes de probarla y no se ha cambiado. El código es `python/enso/tablero/glp_regla.py`.

1. **Grifo habitual:** registró precio en 20 o más de los 28 días anteriores.
2. **Callado:** un grifo habitual que no registró precio ese día ni el anterior.
3. **Puntos:** el porcentaje de grifos habituales callados en la provincia, menos ese porcentaje en el resto del país.
4. **Señal:** 25 puntos o más, en una provincia con 12 grifos habituales o más.

Un día sin registros en la lista, y el que le sigue, no se juzgan.

**Cómo le fue.** Se eligió con los registros de enero a agosto de 2026 y se juzgó una sola vez con los de septiembre a diciembre. En 1821
días de provincia dio cinco señales. Cuatro coinciden con el desabastecimiento de fines de diciembre que contó la prensa: Arequipa el
27 y el 29, Tacna el 28 y el 29. La otra, en Lambayeque el 8 de noviembre, no tiene explicación conocida. **Son pocos casos:** una sola
crisis no prueba que vea la próxima.

**Cuándo se revisa.** En febrero de 2027, con los registros de enero y la misma regla. Si no pasa, se apaga.

## La carretera

Debajo de la cuenta de los grifos hay un renglón aparte: si la Panamericana Sur figura cerrada entre los km 440 y 980, de la salida sur de
Nasca a la entrada a Arequipa. Por ahí llega el GLP en camiones a Arequipa, Moquegua y Tacna. **No usa la lista de OSINERGMIN**, así que
sigue saliendo cuando esa lista falta. Es un hecho de la vía: no suma ni resta nada a la cuenta de los grifos y **nunca dice que falte GLP**.

Sale de las tablas de la rama `data-vias-mtc`, que ya lee el Tablero: los reportes de vías del MTC de la mañana y de la noche
([vías](../../n8n/vias-mtc/README.md)). Al MTC no se le pide nada más. El código es `python/enso/tablero/glp_via.py`.

1. **Cierre:** un tramo de la PE-1S que el MTC da por «interrumpido» y que toca esos kilómetros. «Restringido» no cuenta: hay paso.
2. **Figura cerrada:** dos reportes seguidos dan un cierre. Con uno solo, lo dice así: «solo en el último reporte».
3. **Deja de figurar:** dos reportes seguidos ya no lo dan. Con uno solo dice que ya no figura cerrada en el último.
4. **Seguidos:** entre un reporte y el siguiente hay dos días o menos. Si hay más, se empieza a contar de nuevo.

Una vía sin cierres no quiere decir que haya GLP. La pantalla dice «no figura cerrada», no «hay paso».

### Cuándo dice «s/d»

| Qué pasa | Motivo en el documento |
|---|---|
| No llegó la rama o falta una de sus tres tablas | `no_llego` |
| Cambió una columna, una fecha o el nombre de un departamento | `formato` |
| Las tablas no son de la misma corrida, o la cuenta de cierres difiere en más de dos de la del resumen del MTC | `a_medias` |
| El último reporte da un cierre en la Panamericana Sur sin kilómetro, y ninguno en el tramo | `sin_km` |
| El último reporte tiene más de dos días | Lo decide la pantalla, y dice de cuándo es |

Nada de esto toca la cuenta de los grifos. El motivo queda en el registro de la publicación: `GLP, carretera: sin datos (…)`.

### Cómo le fue

**Se midió con un solo caso.** Los reportes guardados empiezan el 20 de diciembre de 2026 y solo cubren el desabastecimiento de ese mes:

| | Se podía saber el |
|---|---|
| Carretera cerrada en dos reportes seguidos | 24 de diciembre, de día |
| Señal de los grifos en Arequipa | 28 de diciembre |
| Señal de los grifos en Tacna | 29 de diciembre |

* El 24 de noche el MTC dio la vía como restringida y el 25 de nuevo cerrada: el aviso habría cambiado dos veces en un día.
* No es una prueba a ciegas: al escribir la regla ya se sabía cuándo cerró la vía y cuándo faltó GLP.
* **Cuántas falsas alarmas daría en un año no se sabe.** Por la prensa, tres cierres de 2026 no trajeron desabastecimiento: el derrumbe del 26
  de agosto, el del 30 de noviembre y el bloqueo del 8 al 12 de diciembre, que dejaba pasar cada cuatro horas.
* En marzo de 2026 faltó GLP por una falla del ducto de Camisea, con la vía abierta. Esta regla no ve eso.

Por eso es un hecho de la vía y no un aviso de desabastecimiento.

### Apagar solo la carretera

Ponga `"carretera": false` en `config/senal-glp.json`. Desde esa publicación el renglón desaparece y la cuenta de los grifos queda igual. Si
la clave falta o no es `true`, también queda apagada.

## De dónde sale

De la [lista diaria de precios de GLP](https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop) que publica OSINERGMIN.
Trae todo el año en un solo archivo de unos 1,2 GB, que se genera cerca del mediodía y crece unos 3,4 MB por día.

### Las rutas que se compararon

| Ruta | A favor | En contra | Decisión |
|---|---|---|---|
| **Una corrida diaria en GitHub** | No depende de que alguien prenda una computadora; deja registro y el vigilante la mira | La página de OSINERGMIN respondió a GitHub, pero el archivo grande no se probó antes de fusionar | **La que se usa** |
| Una Mac | Ya bajó el archivo entero. Es la única que puede juntar diciembre con enero | Alguien tiene que tenerla prendida | La segunda: el mismo programa lee archivos ya bajados |
| El flujo de n8n de los precios ([combustibles.md](combustibles.md)) | Compartiría una sola bajada | Lee otro archivo, un Excel con el último precio de cada grifo: no dice qué días registró, y sin eso no hay regla | No sirve para esta señal |

No se pudo compartir la bajada, así que se pide lo menos posible:

* **Un pedido al día**, a las 21:25 de Lima, nunca dos a la vez. No se vuelve a pedir en 20 horas, aunque alguien lance el flujo a mano.
* El primero es de 64 KB. Si la lista no cambió, termina ahí. Si el servidor acepta pedidos por partes, se pide solo el final, 200 MB, que
  alcanza para los 43 días que hacen falta. Si no acepta, se lee entera. Se pide comprimida cuando va entera.
* La primera corrida mide cuál de los tres casos es y lo escribe en su registro.
* **Si OSINERGMIN dice que no (401, 403 o 429), se detiene siete días.** No prueba con otro nombre ni por otro lado.
* El programa se presenta como `proyecto-datos-abiertos/1.0 (programa automatico)`, sin correo ni nombre de nadie.

## Datos de terceros

La lista trae RUC, razón social y dirección de cada grifo. **Nada de eso se guarda.** El programa la lee al vuelo y se queda con la
provincia y el día; el código del grifo solo vive en la memoria mientras cuenta. A la rama `data-glp` y al sitio llega un documento de
cuentas ([esquema](contrato/glp-senal.schema.json), [ejemplo](contrato/ejemplos/glp-senal.json)) que rechaza cualquier campo de más.
`test_glp_privacidad.py` lo prueba con filas inventadas: busca cada dato personal en los archivos, en lo que se imprime y en los errores.

Las cuentas de septiembre a diciembre de 2026 (`python/enso/tablero/datos/glp_semilla.csv`) las hizo el propietario en su computadora:
son grifos por provincia y día. Con ellas la señal sale desde el primer día.

## Año nuevo

La lista empieza de nuevo el 1 de enero y la del año anterior no queda en línea. En 2027, la dirección de siempre pasó a dar un archivo vacío a las
7:25 de la mañana de ese día. Sin 28 días atrás no hay con qué comparar:

* Mientras venga vacía, vale lo último que se leyó, con su fecha.
* Mientras lo último que se juzgó tenga cuatro días o menos, se muestra eso, con su fecha.
* Después dice «Aún faltan datos de GLP vehicular» y desde qué día sale la señal: el 29 de enero. **Nunca** «Ninguna provincia revisada se aparta…».
* Si la lista del año nuevo tiene otro nombre, el programa lo busca en la página de OSINERGMIN, en el mismo servidor.

Para juzgar enero antes, con la lista de 2026 guardada en una computadora:

```bash
cd python
python -m enso.tablero.glp leer --doc senal.json --archivo GLP-2026.csv --archivo GLP-2027.csv
```

## Cuándo se esconde sola

| Qué pasa | Qué se ve | Motivo en el documento |
|---|---|---|
| Los datos tienen más de cuatro días | «Sin datos de GLP vehicular: los últimos son del …» | Lo decide la pantalla |
| Cambió una columna, el formato de una fecha o los nombres de las provincias | «La lista de OSINERGMIN cambió de formato» | `formato` |
| El archivo llegó incompleto o faltan días al final | «Llegó incompleta» | `cortado` |
| Termina antes que la última que se leyó | «Una lista más vieja que la anterior» | `atras` |
| Menos de 600 grifos habituales en el país | «Trae muchos menos grifos que lo habitual» | `pocos` |
| Callan grifos en todo el país | «En todo el país muchos grifos no registraron precio y no hay con qué comparar» | `pais` |
| No llegó el documento, o no se entiende | «No llegó la última lectura» | — |

Una falla de la red o una negativa no la esconde: queda lo anterior, con su fecha, y se dice que la última lectura falló.
Lo mismo si el servidor contesta «bien» pero sin nada adentro, como el 1 de enero de 2027: es una lectura que no llegó, no una lista sin
grifos. No se insiste esa noche; se pide otra vez en la siguiente.

## Apagarla

Ponga `"encendida": false` en `config/senal-glp.json`. Desde esa publicación no se pide la lista y el bloque desaparece; el resto del
detalle de combustible queda igual. Si el archivo falta o no se entiende, también queda apagada. Con la señal apagada tampoco sale la
carretera.

Para quitarla del todo: el flujo `glp-senal.yml`, los pasos «Fetch the road reports for the gas signal» y «Fetch the vehicle gas signal» de `observatory.yml`, los archivos `glp*` y
`senal-glp*`, y las menciones de `senalGlp` y `LECTURA_GLP` en `pantalla1.js`, `lecturas.js` y `publico/temas.js`.

## Si algo falla

El flujo sale en rojo si no pudo leer la lista o si la señal quedó escondida, y el vigilante abre una incidencia.

| Qué dice la corrida | Qué hacer |
|---|---|
| `negado` | Nada en siete días. Si sigue, usar la segunda ruta: bajar la lista en la Mac y leerla con `--archivo` |
| `mudado` | Mirar en la página de OSINERGMIN qué nombre tiene ahora la lista |
| `red` | Esperar a la corrida siguiente |
| `formato` | Comparar los encabezados con los de `glp_cuenta.py`. No aflojar la revisión sin ver qué cambió |
| `cortado`, `atras` | Esperar un día. Si sigue, mirar la fecha del archivo en la página |
| `pocos`, `pais` | Mirar la prensa antes que el programa: puede ser un desabastecimiento nacional |
