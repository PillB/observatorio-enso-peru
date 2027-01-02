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

## De dónde sale

De la [lista diaria de precios de GLP](https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop) que publica OSINERGMIN.
Trae todo el año en un solo archivo de unos 1,2 GB, que se genera cerca del mediodía y crece unos 3,4 MB por día.

### Las rutas que se compararon

| Ruta | A favor | En contra | Decisión |
|---|---|---|---|
| **El recolector del Perú** ([servidor-peru.md](../servidor-peru.md)) | Ya bajó el archivo entero. Es el único que puede juntar diciembre con enero | Alguien tiene que tenerlo prendido | **El primero** |
| **Una corrida diaria en GitHub** | No depende de que alguien prenda una computadora; deja registro y el vigilante la mira | La página de OSINERGMIN respondió a GitHub, pero el archivo grande no se probó antes de fusionar | **El relevo**, y quien arma la señal cada noche |
| Un archivo ya bajado (`--archivo`) | Sirve si los dos lectores fallan | Lo hace una persona | La última |
| El flujo de n8n de los precios ([combustibles.md](combustibles.md)) | Compartiría una sola bajada | Lee otro archivo, un Excel con el último precio de cada grifo: no dice qué días registró, y sin eso no hay regla | No sirve para esta señal |

No se pudo compartir la bajada, así que se pide lo menos posible:

* **Un solo lector por noche**, nunca los dos a la vez. Ninguno vuelve a pedirla en 20 horas, aunque alguien lance el flujo a mano.
* El primero es de 64 KB. Si la lista no cambió, termina ahí. Si el servidor acepta pedidos por partes, se pide solo el final, 200 MB, que
  alcanza para los 43 días que hacen falta. Si no acepta, se lee entera. Se pide comprimida cuando va entera.
* La primera corrida mide cuál de los tres casos es y lo escribe en su registro.
* **Si OSINERGMIN dice que no (401, 403 o 429), se detiene siete días.** No prueba con otro nombre ni por otro lado.
* El programa se presenta como `proyecto-datos-abiertos/1.0 (programa automatico)`, sin correo ni nombre de nadie.

## Dos lectores y su orden

OSINERGMIN se negó una vez a un servidor de fuera del Perú. Por eso la lista tiene dos lectores, que usan el mismo programa y la misma regla.

| Orden | Quién | Cuándo | Qué deja |
|---|---|---|---|
| 1 | El recolector del Perú (`glp_equipo.py`) | Entre las 20:00 y las 22:30, menos los domingos | Cuentas por provincia y día en `data-peru` |
| 2 | GitHub (`glp-senal.yml`, `glp_orden.py`) | 22:45 | Con las cuentas del Perú arma la señal sin pedir nada. Si no llegaron, pide la lista |

* **Los domingos** lee GitHub, para saber antes de necesitarlo que todavía puede. En diciembre y enero no: un día sin anotar en la memoria del
  equipo es un día que falta para cruzar el año.
* **Si OSINERGMIN se niega** (401, 403, 429 o una verificación antirobots), ese lector descansa siete días. El otro no la pide esa misma noche: empieza
  en la siguiente. Nadie cambia de nombre ni de camino para pasar.
* **Si al equipo del Perú no le alcanza el tiempo**, esa noche lee GitHub. Descansa siete días solo si la esperó sus 600 segundos enteros:
  repetirlo cada noche sería bajar la lista dos veces al día. Si tuvo menos tiempo, vuelve a intentarlo la noche siguiente.
* **El equipo del Perú baja como mucho 300 MB por noche**, porque usa la conexión de una casa. Ver [cuánto baja](#cuánto-baja-el-equipo-del-perú).
* **Una copia de anoche no cuenta como lectura de hoy.** `data-peru` conserva lo último bueno hasta tres días; aquí se mira la hora del intento.
* **Las cuentas que llegan se revisan** antes de usarlas: esquema, provincias, sumas y fechas. Si no cuadran, lee GitHub.
* **Si el equipo nunca leyó**, porque no se instaló o está apagado, lee GitHub como siempre y no se dice que faltó nadie.

### Cuánto baja el equipo del Perú

La lista trae todo el año. En enero pesa poco; en diciembre puede llegar a 1,2 GB. Lo que se baja depende de si el servidor de OSINERGMIN
acepta mandar solo una parte, y eso se sabrá la primera noche que lea.

| El servidor | Qué baja el equipo | Cuándo |
|---|---|---|
| Acepta mandar una parte | Unos 54 MB: los días que le faltan y cinco más. El resto ya está en su memoria | Cada noche. Mientras la lista pesa menos de 108 MB, entera |
| Acepta, y el equipo no tiene memoria o perdió muchas noches | 200 MB | La primera noche, si la lista ya pesa más de 400 MB |
| La manda entera | La lista completa, mientras no pase de 300 MB. Después avisa que pesa de más y se corta antes de recibirla: lee GitHub | Con 3,4 a 5 MB por día, pasa de 300 MB en marzo |
| La manda entera sin decir cuánto pesa | Hasta 300 MB, y ahí se corta. Descansa siete días | Como mucho una vez por semana |

El límite suma todo lo que se baja en la noche, comprimido o no. Se cambia desde GitHub, con `"equipoMB"` en `config/senal-glp.json`, sin tocar la
computadora. Si ese valor falta o no se entiende, vale 300.

La lista de últimos precios ([combustibles.md](combustibles.md)) y las fuentes que no son de OSINERGMIN no reemplazan a la
lista: ninguna dice cuántos días seguidos calló un grifo.

### Ningún cambio de lector es callado

| Qué pasa | Qué se ve |
|---|---|
| Leyó el Perú | «…y se leyeron desde el Perú» |
| Leyó GitHub en su lugar | «Se leyó desde GitHub:» y el motivo (`relevo` en el documento) |
| Las dos lecturas del mismo día señalan provincias distintas | Se muestra la última, con «Las dos lecturas del … no coinciden en …» (`difieren`) |
| Las dos lecturas del mismo día cuentan distinto el país, por más de 5 % | La señal se esconde: «dos lecturas de la misma lista de OSINERGMIN no coinciden» (`discrepan`) |

El documento guarda el último intento de cada uno en `lecturas`, con su hora y su motivo.

### La memoria del equipo

En `.glp-memoria.json`, en la carpeta del recolector, queda qué días registró precio cada grifo en los últimos 45 días. El grifo va con un
código al azar que solo sirve en esa computadora. El archivo lo lee solo su dueño, no sube nunca y no entra en el repositorio. Con ella la regla sigue
después del 1 de enero sin esperar 28 días, si de los 28 anteriores no faltan más de dos.

**En enero de 2027 no se usa para adelantar la señal:** la memoria empieza vacía y la lista de 2026 no se le carga. Enero es el mes con el que se
juzga la regla, y verla antes le quitaría valor a esa prueba. Sale el 29 de enero, igual que sin memoria.

## Datos de terceros

La lista trae RUC, razón social y dirección de cada grifo. **Nada de eso se guarda.** El programa la lee al vuelo y se queda con la
provincia y el día; el código del grifo solo vive en la memoria mientras cuenta, y en el equipo del Perú queda cambiado por otro al azar. A la rama `data-glp` y al sitio llega un documento de
cuentas ([esquema](contrato/glp-senal.schema.json), [ejemplo](contrato/ejemplos/glp-senal.json)) que rechaza cualquier campo de más.
Desde febrero de 2027 esa rama guarda además `cuentas.json` ([Año nuevo](#año-nuevo)), que no se publica en el sitio: fechas, provincias
y cuentas, nada más. Una provincia que nunca llega a 12 grifos solo entra en el total del país.
`test_glp_privacidad.py` y `test_glp_diario.py` lo prueban con filas inventadas: busca cada dato personal en los archivos, en lo que se imprime y en los errores.

Las cuentas de septiembre a diciembre de 2026 (`python/enso/tablero/datos/glp_semilla.csv`) las hizo el propietario en su computadora:
son grifos por provincia y día. Con ellas la señal sale desde el primer día.

## Año nuevo

La lista empieza de nuevo el 1 de enero y la del año anterior no queda en línea. En 2027, la dirección de siempre pasó a dar un archivo vacío a las
7:25 de la mañana de ese día. Sin 28 días atrás no hay con qué comparar:

* Mientras venga vacía, vale lo último que se leyó, con su fecha.
* Mientras lo último que se juzgó tenga cuatro días o menos, se muestra eso, con su fecha.
* Después dice «Aún faltan datos de GLP vehicular» y desde qué día sale la señal: el 29 de enero. **Nunca** «Ninguna provincia revisada se aparta…».
* Si la lista del año nuevo tiene otro nombre, el programa lo busca en la página de OSINERGMIN, en el mismo servidor.

### Para enero de 2028

La regla necesita saber qué días registró **cada grifo**. Las cuentas por provincia no lo dicen: con las mismas cuentas de diciembre y
la misma lista de enero, la respuesta puede ser la contraria. Por eso este enero queda sin señal, y para el siguiente hay dos caminos:

1. **Si OSINERGMIN deja en línea la lista del año anterior,** leer el final de las dos. La regla es la misma. No se cuenta con eso: el 1 de enero de
   2027, a las 7:25 de la mañana, la dirección de siempre quedó vacía.
2. **Si no la deja,** una regla distinta, que solo use cuentas: cuántos grifos registraron en dos días seguidos frente a la mediana de los
   28 días anteriores, menos lo que bajó el resto del país. **No está probada** y el programa no la aplica.

Para poder probar la segunda durante 2027, al lado de la que se usa, cada lectura anota en `cuentas.json` cuántos grifos registraron ese
día o el anterior, por provincia. Empieza el 1 de febrero de 2027, para no mostrar enero antes de juzgarlo, y guarda 400 días. Un día que
no está es un día sin dato, no un cero. Las noches en que lee el equipo del Perú, las cuenta él y suben con las demás: de una provincia que
en esas dos semanas no llega a 12 grifos no dice nada, y ahí tampoco se anota un cero. Si ese archivo no se puede guardar, la corrida sale en rojo y la señal sigue igual.
Estas cuentas tienen su propio interruptor y siguen aunque se apague la señal ([Apagarla](#apagarla)).

### Con las dos listas en una computadora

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
| Las dos lecturas del mismo día no cuentan lo mismo | «Dos lecturas de la misma lista de OSINERGMIN no coinciden» | `discrepan` |
| No llegó el documento, o no se entiende | «No llegó la última lectura» | — |

Una falla de la red o una negativa no la esconde: queda lo anterior, con su fecha, y se dice que la última lectura falló.
Lo mismo si el servidor contesta «bien» pero sin nada adentro, como el 1 de enero de 2027: es una lectura que no llegó, no una lista sin
grifos. No se insiste esa noche; se pide otra vez en la siguiente.

## Apagarla

`config/senal-glp.json` tiene tres interruptores. Solo `true` enciende: si el archivo falta o no se entiende, quedan apagados los tres.

| `encendida` (la señal) | `cuentas` (para enero de 2028) | Qué pasa |
|---|---|---|
| `true` | `true` | Se ve la señal y se guardan las cuentas. Es lo de hoy |
| `false` | `true` | El bloque desaparece del Tablero. La lista se sigue pidiendo una vez al día, solo para guardar las cuentas en `data-glp` |
| `true` | `false` | Se ve la señal y no se anotan más cuentas |
| `false` | `false` | El bloque desaparece y no se le pide nada a OSINERGMIN |

El bloque desaparece desde la publicación siguiente, y el resto del detalle de combustible queda igual. Con la señal apagada, la corrida
sale en rojo por lo mismo que antes: ese día tampoco hubo cuentas que guardar.

El tercero, `equipo`, dice si el equipo del Perú lee primero. Con `"equipo": false`, esa misma noche ya no la pide y lee solo GitHub.

Para quitarla del todo: el flujo `glp-senal.yml`, el paso «Fetch the vehicle gas signal» de `observatory.yml`, los archivos `glp*` y
`senal-glp*`, y las menciones de `senalGlp` y `LECTURA_GLP` en `pantalla1.js`, `lecturas.js` y `publico/temas.js`.

## Si algo falla

El flujo sale en rojo si no pudo leer la lista o si la señal quedó escondida, y el vigilante abre una incidencia.

| Qué dice la corrida | Qué hacer |
|---|---|
| `negado` | Nada en siete días: la noche siguiente lee el otro. Si se niega a los dos, bajar la lista en una computadora y leerla con `--archivo` |
| `peso` | Nada: la lista entera pesa más de lo que puede bajar el equipo, y lee GitHub. El equipo lo vuelve a mirar cada noche sin bajarla |
| `plazo` | Nada: lee GitHub. Si se repite, ver cuánto tardó en `logs/recolector.log` y quitarle la lista al equipo con `"equipo": false` |
| `discrepan` | Mirar `lecturas` en el documento: dos cuentas del mismo día. Se va sola cuando una lectura nueva coincide |
| `mudado` | Mirar en la página de OSINERGMIN qué nombre tiene ahora la lista |
| `red` | Esperar a la corrida siguiente |
| `formato` | Comparar los encabezados con los de `glp_cuenta.py`. No aflojar la revisión sin ver qué cambió |
| `cortado`, `atras` | Esperar un día. Si sigue, mirar la fecha del archivo en la página |
| `las cuentas para enero no se guardaron` | Ver qué tiene `cuentas.json` en la rama `data-glp` y volver a la última versión buena. La señal no depende de él, pero cada lectura recupera solo los últimos días |
| `pocos`, `pais` | Mirar la prensa antes que el programa: puede ser un desabastecimiento nacional |
