# Tormentas: anunciar lluvia fuerte con 3 horas

Página [`#/publico/tormentas`](https://enso-peru.pages.dev/tablero/#/publico/tormentas) del tablero, que se lee sin cuenta, y una
línea en «Lo que viene» (`publico/tormentas-tarjeta.js`). Dice qué llueve ahora en el Perú, la probabilidad de lluvia fuerte en las próximas 6 horas y cuáles de los lugares
que cada persona guardó en su navegador la necesitan saber a tiempo.

**Para qué.** Cerrar un local, mover una ruta o sacar gente toma unas 3 horas. La ventana que manda es la que empieza 3
horas después de publicado el cálculo; las tres anteriores, de una hora, dicen cuánto queda.

**Qué no es.** No es un aviso oficial ni reemplaza los del SENAMHI, del COEN o de Defensa Civil. Pronostica lluvia, no
inundación ni huaico: esos dependen también del suelo, la quebrada y lo que ya llovió. Está marcada como experimental, y para
evacuar no alcanza sola: de cada 10 marcas con 3 horas, 6 o 7 no ven lluvia fuerte en ese punto.

**Dónde se calcula.** En una Mac, no en GitHub. Mientras no se [instale](#el-reloj) y se pegue su clave en Cloudflare, la página
dice «Todavía no llega ningún cálculo».

## Cómo se calcula

1. **Lluvia de ahora.** Imagen de lluvia del GOES-19 (NOAA, cada 10 minutos, 2 km) llevada a celdas de 4,4 km.
2. **Movimiento.** Flujo óptico entre las imágenes de la última media hora, suavizado (es lo que en las propuestas
   llamamos «el gradiente de las manchas»). Se mide en cada corrida: en noviembre y diciembre de 2026 la dirección cambió de un día a otro.
3. **Rasgos de cada celda.** Cuánta lluvia hay alrededor (10, 25, 50 y 100 km) de *donde viene el aire* y de la celda misma,
   si crece o se apaga, la hora de Lima, la región y la altura. Si el satélite dejó un hueco, la cuenta se hace dos veces, con
   el hueco seco y con lluvia fuerte en él; donde las dos no coinciden, o falta más del 5 % a menos de 50 km, se dice «sin dato».
4. **El ambiente.** Dos modelos del tiempo que se equivocan por separado: GFS (NOAA) e IFS (ECMWF). A 3 horas o más ya no
   manda la tormenta que se ve, sino si la noche da para otra.
5. **Probabilidad.** Árboles de decisión sumados, unos por ventana, con el sentido de cada rasgo impuesto: más lluvia cerca
   nunca baja la probabilidad. Hay un juego por cada combinación de modelos que haya llegado, también para ninguno.
6. **Tormentas.** Cada mancha de 5 mm/h o más se sigue hacia atrás por superposición. La posición futura se dibuja solo
   para la primera hora, con el círculo que contuvo a 9 de cada 10 de las que seguían vivas: 6 de cada 10 a la media hora y 4
   de cada 10 a la hora. Las demás se apagaron o se juntaron con otra.

«Lluvia fuerte» es 5 mm/h o más según el satélite a menos de 10 km. Es una definición propia, no del SENAMHI. **El satélite no ve toda la lluvia fuerte.** En la única
tarde que se pudo comparar con el radar de la UDEP (24 de diciembre de 2026, 15:56 a 18:46, 17 imágenes), los dos dieron el
mismo promedio (0,97 y 0,94 mm/h), pero el satélite marcó lluvia fuerte cerca de 5 de cada 10 lugares donde el radar veía 10
mm/h o más. Una de cada 3 veces la marcó donde el radar no llegaba a 10. Es una sola tarde: sirve de advertencia, no de medida.

| Ventana | Minutos desde la imagen | Para qué |
|---|---|---|
| 1 a 3 | 30 a 90, 90 a 150, 150 a 210 | Cuánto falta |
| 4 | 210 a 390 | Decidir con 3 horas |

Los primeros 30 minutos no se cuentan como acierto: es lo que tardan el barrido, la publicación y el cálculo.

## Cuánto acierta

<!-- aciertos: lo escribe `python -m tools.tormentas_ajuste informe` -->
### Por bloques de días: 108 días entre el 2025-06-17 y el 2026-12-23, 4806253 casos

De las lluvias fuertes que **empiezan**, las anunciadas con 3 horas o más. Entre corchetes, el intervalo del 90 % sorteando bloques de 5 días:

| Marcar desde | Anunciadas, costa | Marcas sin lluvia ahí, costa | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Tiempo marcado, todo el Perú |
| --- | --- | --- | --- | --- | --- |
| 10 % | 89 % [81, 95] | 74 % | 85 % [83, 88] | 73 % | 25 % |
| 15 % | 80 % [70, 89] | 68 % | 73 % [69, 76] | 69 % | 17 % |
| 20 % | 70 % [55, 82] | 62 % | 59 % [55, 64] | 66 % | 12 % |
| 30 % | 50 % [34, 61] | 52 % | 36 % [31, 41] | 59 % | 6 % |
| 40 % | 31 % [20, 40] | 40 % | 20 % [16, 23] | 53 % | 3 % |
| 50 % | 17 % [11, 23] | 31 % | 8 % [6, 11] | 48 % | 1 % |

Cuánto mejora sobre decir «lo habitual a esa hora en esa región» (0 % es no saber más que eso; 100 %, no fallar nunca):

| Zona | Ventana 1 | Ventana 2 | Ventana 3 | Ventana 4 |
| --- | --- | --- | --- | --- |
| Todo el Perú | 50 % [47, 53] | 31 % [27, 34] | 20 % [17, 23] | 16 % [13, 18] |
| Costa | 63 % [56, 67] | 46 % [36, 52] | 36 % [27, 42] | 34 % [24, 40] |
| Sierra | 46 % [42, 49] | 27 % [24, 30] | 18 % [15, 20] | 16 % [14, 17] |
| Selva | 52 % [49, 55] | 32 % [28, 36] | 20 % [17, 24] | 15 % [11, 19] |
| Todo el Perú, solo donde no llovía | 33 % [32, 35] | 23 % [21, 25] | 16 % [14, 18] | 14 % [12, 16] |
| Costa, solo donde no llovía | 36 % [32, 40] | 29 % [24, 32] | 25 % [19, 29] | 28 % [21, 34] |

### Hacia adelante: ajuste con lo anterior al 2026-11-01, prueba en 46 días entre el 2026-11-08 y el 2026-12-23

La ventana de 3 a 6 horas de cada ruta, marcando desde 20 %:

| Ruta | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Mejora, todo el Perú | Anunciadas, costa | Marcas sin lluvia ahí, costa | Mejora, costa |
| --- | --- | --- | --- | --- | --- | --- |
| Lo habitual | 14 % [7, 21] | 75 % | 0 % [0, 0] | 0 % [0, 0] | — | 0 % [0, 0] |
| Sigue donde está | 4 % [3, 6] | 75 % | -0 % [-2, 2] | 5 % [3, 8] | 54 % | 4 % [-5, 9] |
| Logística | 55 % [45, 63] | 70 % | 13 % [6, 20] | 86 % [81, 92] | 58 % | 39 % [28, 44] |
| Solo modelos del tiempo | 64 % [55, 70] | 66 % | 11 % [3, 17] | 80 % [73, 89] | 51 % | 32 % [24, 36] |
| Árboles, gfs | 56 % [48, 62] | 71 % | 15 % [10, 20] | 61 % [55, 67] | 59 % | 28 % [23, 31] |
| **árboles (la elegida)** | 66 % [56, 72] | 69 % | 17 % [10, 23] | 82 % [76, 88] | 60 % | 37 % [29, 41] |
| Árboles y logística | 61 % [51, 69] | 68 % | 17 % [10, 23] | 86 % [80, 92] | 58 % | 40 % [31, 44] |

### El examen: 26 días entre el 2025-12-04 y el 2026-09-07 que no se usaron para nada

| Marcar desde | Anunciadas, costa | Marcas sin lluvia ahí, costa | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Tiempo marcado, todo el Perú |
| --- | --- | --- | --- | --- | --- |
| 10 % | 62 % [0, 83] | 82 % | 80 % [76, 83] | 73 % | 19 % |
| 15 % | 62 % [0, 83] | 74 % | 66 % [60, 71] | 68 % | 12 % |
| 20 % | 38 % [0, 60] | 77 % | 54 % [47, 60] | 64 % | 8 % |
| 30 % | 0 % [0, 0] | 100 % | 33 % [27, 40] | 57 % | 4 % |
| 40 % | 0 % [0, 0] | 100 % | 18 % [13, 23] | 50 % | 2 % |
| 50 % | 0 % [0, 0] | 100 % | 7 % [4, 10] | 44 % | 1 % |

| Zona | Ventana 1 | Ventana 2 | Ventana 3 | Ventana 4 |
| --- | --- | --- | --- | --- |
| Todo el Perú | 49 % [45, 52] | 29 % [25, 32] | 18 % [14, 21] | 14 % [11, 17] |
| Costa | 61 % [46, 82] | 51 % [34, 76] | 52 % [34, 75] | 55 % [38, 77] |
| Sierra | 47 % [40, 52] | 28 % [21, 33] | 18 % [12, 22] | 16 % [12, 20] |
| Selva | 50 % [46, 53] | 29 % [26, 33] | 18 % [14, 21] | 13 % [10, 16] |
| Todo el Perú, solo donde no llovía | 33 % [31, 35] | 22 % [19, 24] | 15 % [12, 17] | 13 % [11, 16] |
| Costa, solo donde no llovía | 65 % [46, 86] | 54 % [36, 77] | 54 % [37, 75] | 56 % [40, 77] |

### Cómo leerlo

- **En todo el Perú**, marcando desde 20 %, las lluvias fuertes anunciadas con 3 horas o más fueron 59 % por bloques, 66 % hacia adelante y 54 % en el examen. De las marcas del examen, 64 % no vio lluvia fuerte en ese punto. Marcando desde 10 % se anuncian 80 %, con 73 % de marcas sin lluvia.
- **En la costa no hay una cifra firme**: 70 % por bloques, 82 % hacia adelante y 38 % en el examen. El examen tuvo ahí 8 lluvias que empezaron, en 4 días: alcanza para desconfiar de la cifra alta y no para dar otra.
- **A 3 horas o más pesan sobre todo los modelos del tiempo.** Solos, hacia adelante, mejoran 11 % sobre lo habitual en todo el Perú y 32 % en la costa; con el satélite, 17 % y 37 %. En la primera hora manda el satélite.
- **Lo que «ocurrió» también lo dijo el satélite.** Contra pluviómetros los números pueden salir distintos, y no se midió.
<!-- /aciertos -->

**Cómo se midió.** Tres pruebas, de la más amplia a la más dura. *Por bloques:* cada día se predice con un ajuste que no vio
ese día ni los vecinos. *Hacia adelante:* se ajusta solo con el pasado y se prueba en la temporada de lluvias siguiente. *El
examen:* 26 días elegidos al azar antes de mirar nada, que no sirvieron ni para ajustar ni para elegir, y que se usan una sola
vez por versión.

**Qué muestra la página.** Los números por bloques, que cubren más días, salvo donde el examen salió por debajo de su intervalo:
ahí muestra los del examen y dice los otros al lado. La regla se escribió antes de correr el examen. Con el modelo de hoy pasó en
las dos zonas.

El intervalo sale de sortear bloques de 5 días y no celdas: dos celdas de la misma tormenta no son dos pruebas. «Empieza»
quiere decir 3 horas sin lluvia fuerte antes: acertar que sigue lloviendo es lo fácil. Una marca es una racha de horas
marcadas en un lugar, y es falsa si en ninguna de las ventanas que cubrió llovió fuerte ahí.

## Rutas que se probaron y se descartaron

| Ronda | Qué se probó | Qué se vio | Qué se hizo |
|---|---|---|---|
| 1. Fuente | Radar del SENAMHI y de la UDEP, INPE, IMERG, GOES-19 de la NOAA | El radar es mejor, pero el SENAMHI publica imágenes y no los datos, lista solo las últimas 3 horas y corta los pedidos de GitHub, y los de la UDEP no dicen si se pueden reutilizar; IMERG pide cuenta y llega horas tarde | GOES-19 de la NOAA, abierto y con archivo. El radar del SENAMHI se enlaza |
| 2. Movimiento | Dejarla quieta, moverla sin cambiar, moverla y dejar que cambie | Moverla sin cambiar mejora algo la primera hora y casi nada la cuarta | El movimiento es un rasgo más, no el pronóstico |
| 3. Modelo | Logística, árboles, árboles con sentido impuesto | El sentido impuesto cuesta unas décimas y evita respuestas absurdas | Árboles con sentido |
| 4. Viento | Viento del GFS a tres niveles | Nada: 0,404 contra 0,406 en la primera hora, y en la costa peor | Fuera |
| 5. Ventanas | Cuatro horas seguidas; después, 3 de una hora y una de 3 a 6 | Con horas sueltas, la cuarta daba números tan bajos que nadie avisaba a tiempo | Una ventana larga para decidir |
| 6. Más datos para las 3 horas | 23 rasgos: lluvia de las últimas 3 horas, la de ayer, zonas de 200 y 300 km, altura, latitud, GFS promediado, IFS | Solo la altura y el IFS mejoran (3 a 4 puntos en la ventana de 3 a 6 horas, en 108 días por bloques, antes de corregir la ronda 7) | Entran esos dos; la ronda 8 lo confirmó |
| 7. Calidad del dato | La marca de calidad de la NOAA leída como «distinto de 0 es malo» | Borraba la mitad de las celdas con 5 mm/h o más. Frente a CMORPH (30 días), las celdas marcadas aciertan más que las otras (correlación 0,28 contra 0,13) | Se lee por bits; se repitió todo lo anterior con el dato completo |
| 8. Otra vez, con el dato corregido | Siete rutas del 8 de noviembre al 23 de diciembre de 2026; mezclar árboles y logística; una curva que acerque lo dicho a lo ocurrido | La mezcla se iba a adoptar solo si ganaba más de 2 puntos en todo el Perú y en la costa: con curva dio 16,1 % y 38,2 %, contra 17,4 % y 36,8 % de los árboles solos. La curva sola dio 17,0 % y 36,0 % | Árboles solos, sin curva |
| 9. SENAMHI | Su pronóstico satelital a 1 y 2 horas, 11 días en común | A igual cantidad de marcas, en todo el Perú a la primera hora ve 57 de cada 100 lluvias fuertes, con 76 % de marcas falsas; el nuestro, 85 y 65 %. En la costa, 61 y 60 % contra 86 y 43 %. Sumarlo al nuestro cambia entre −0,1 y +0,4 puntos, dentro del azar. La verdad es el mismo satélite que usamos, y eso nos favorece | Se enlaza. T40 |
| 10. Huecos en la imagen | Decir «sin dato» solo a 25 km del hueco; también donde falte algo a 100 km; hacer la cuenta con el hueco seco y con el hueco lloviendo. Con un hueco de 330 km puesto sobre la mayor tormenta de 5 días reales | De 26 837 casos con 20 % o más, seguían con un número a la mitad o menos 853, 2 a 32 y 100. Se callaban sin necesidad 4 958, 12 510 a 17 938 y 7 921 | La doble cuenta. En 431 imágenes reales no hubo ningún hueco así cerca del Perú: es un seguro, no algo de todos los días |
| 11. Huecos más chicos | Sumar a la doble cuenta «sin dato» donde falte más del 5 % a menos de 50 km en alguna de las imágenes usadas. Con huecos de 160 km y franjas de 18 km puestos sobre la mayor tormenta de 8 días | De 97 471 casos con 20 % o más, los que seguían a la mitad o menos bajaron de 292 a 74 con el hueco y de 61 a 10 con la franja. Se callan 18 % y 67 % más celdas que antes | Se suma. En 810 cálculos con imágenes reales no calló ninguna celda. Queda algún número bajo: el peor bajó 52 puntos |

## Qué se guarda y cómo se corrige

- En la carpeta del programa, dentro de `datos/`: `pronosticos/`, cada uno guardado **antes** de enviarlo y sin reemplazarse
  después, 21 días; y `comprobacion.jsonl`, una línea por día con cuántas veces ocurrió lo que se dijo, para siempre. No hay otra
  copia (T37).
- Cada día ya cerrado (7 horas después de la medianoche UTC) se cuenta contra las imágenes de lo que pasó. Un lugar que el
  satélite no vio no cuenta ni como seco ni como mojado, y un día sin pronósticos se anota como día sin pronósticos. Un día al
  que le faltan imágenes espera 5 días sin detener a los que siguen; después se cuenta con las que haya.
- Con 20 días de lluvia o más, una corrección de dos números por ventana ajusta la probabilidad. Se usa solo si, en bloques de
  días que no vio, mejora con 9 de cada 10 de confianza y no empeora ni la costa ni ninguna región.
- El ajuste completo se rehace a mano (`tools/tormentas_ajuste.py`): un modelo que se cambia solo no se puede revisar.

## El reloj

`tools/tormentas_equipo.py` corre en una Mac cada 15 minutos (launchd). Cada vuelta mira si hay una imagen nueva, calcula, revisa
el documento contra el contrato, lo envía, cuenta un día terminado si toca y borra lo viejo. Son unos 7 segundos y, con las
imágenes y los modelos ya guardados, 2 MB por imagen nueva: unos 300 MB al día. **Con la computadora apagada o dormida no hay cálculo**, y
la página lo dice. Al despertar corre enseguida la vuelta que se perdió. Después de varios días apagada, contar los aciertos baja
hasta 370 MB por cada día pendiente, uno por vuelta. Por qué así, en D5 y T34.

Lo viejo se borra y los días se cuentan solo si hay una imagen de la NOAA de hace menos de 2 horas: es la prueba de que el reloj de
la computadora anda bien. Con el reloj adelantado se borraría todo lo guardado.

**Instalarla.** Con Python 3.12, 3.13 o 3.14, desde una copia de este repositorio:

```bash
python3.12 python/tools/tormentas_equipo.py --instalar
```

Queda en `~/Library/Application Support/ObservatorioENSO/tormentas`, con su propia copia del programa: la del repositorio se puede
borrar. Para actualizarla se instala otra vez, y eso también la repara si quedó a medias. `--estado` dice cómo va, `--probar` hace un cálculo sin enviar ni guardar nada y
`--quitar` la detiene sin borrar los datos.

**La clave.** El programa la inventa y la guarda en el llavero de macOS; `--clave` la copia al portapapeles sin mostrarla. El
propietario la pega en Cloudflare (*Workers & Pages → enso-peru → Settings → Variables and Secrets*) como secreto
`TABLERO_TORMENTAS_TOKEN`. Vale desde la publicación siguiente del sitio. Abre solo la entrada de las tormentas: si se pierde, nadie
puede cambiar con ella otra parte del tablero. Para cambiarla, borrar `io.github.pillb.observatorio-enso.tormentas` en el
llavero y repetir los dos pasos.

**Que no se duerma.** Dejarla enchufada y con la tapa abierta, y activar *Ajustes del Sistema → Batería → Opciones → Evitar que
la Mac entre en reposo automáticamente con el adaptador conectado y la pantalla apagada*. Con batería se duerme.

**Si se detiene:** a los 90 minutos de la última imagen la página deja de mostrar proyección y dice que no hay dato. A las 24
horas se abre la incidencia «No se calculan las tormentas»; antes no, porque de noche es normal que duerma. En la computadora,
`--estado` dice qué falla. Si se detuvo a propósito, la variable del repositorio `TORMENTAS` con el valor `no` cierra el aviso.

**Otras incidencias que se abren y se cierran solas:** falta un modelo del tiempo; la cuenta de aciertos se atrasa más de 3
días; y los pronósticos aciertan menos que decir lo habitual a esa hora, con todo el intervalo del 90 % bajo cero.

| Lo que dice `--estado` | Qué pasó | Qué hacer |
|---|---|---|
| `la última imagen del GOES-19 es de las …, hace N minutos` | La NOAA está atrasada | Nada: se prueba tres veces y, si no, en la vuelta siguiente |
| `HTTP 401: …` o `HTTP 503: … TABLERO_TORMENTAS_TOKEN` | La clave de Cloudflare no es la de esta computadora, o falta | `--clave`, pegarla en Cloudflare y esperar la publicación siguiente |
| `esta computadora todavía no tiene la clave` o `el llavero no entregó la clave` | No hay clave, o el llavero está cerrado | `--clave`; si está cerrado, iniciar sesión en la Mac |
| `el tablero no respondió` | Sin internet, o el sitio está caído | Nada: se envía en la vuelta siguiente mientras no venza |
| `cambió el formato (llegó, se esperaba): {…}` | La NOAA cambió la unidad, la escala, la grilla o el satélite | Revisar `enso/tormentas/goes.py` con ese archivo; no se publica nada hasta entonces |
| `solo N % de la malla tiene dato bueno` | Imagen incompleta | Nada, salvo que se repita más de una hora |
| `modelos del tiempo que llegaron: gfs` (o `ec`, o `ninguno`) | Falta un modelo; se usa el ajuste hecho para ese caso | Nada; si dura un día, revisar el aviso de más arriba, que dice qué falló |
| `modelo: la ficha dice … y el código usa …` | Se cambió un rasgo sin volver a ajustar | Volver a ajustar |
| `no se pudo comprobar el …` | Faltaron imágenes de ese día | Se reintenta cada 3 horas; al sexto día se cuenta con las que haya. El motivo se sigue viendo hasta que se pueda |
| `comprobacion.jsonl: N líneas dañadas` | Un corte dañó el archivo de los aciertos | Nada: los días de la última semana se cuentan otra vez. Los anteriores se pierden, salvo que haya copia |
| `ECMWF, …: campo, corrida, grilla o unidad distinta` | El ECMWF cambió el archivo | Revisar `enso/tormentas/ecmwf.py`; mientras, se calcula sin él |
| `el documento no cumple el contrato` | El programa y el contrato no son de la misma versión, o hay un error en el cálculo | Instalar la versión de `main`; no se envió nada |

## Privacidad

Los lugares que alguien agrega se guardan en su navegador (`localStorage`) y no se envían a ninguna parte. La búsqueda baja
la lista del departamento (hecha con OpenStreetMap) y filtra ahí mismo: ni este sitio ni OpenStreetMap saben qué se busca.

## Lo que falta

- **Permiso.** La Ley 24031, art. 4 j, le encarga al SENAMHI «otorgar conformidad a la información meteorológica» que se use en
  el país, y la RM 173-2015-PCM reserva las alertas a los organismos técnicos. Hacen falta una consulta legal y una carta al
  SENAMHI antes de difundirla (T38).
- **Pluviómetros.** Lo que «ocurrió» es también lo que ve el satélite: no ve bien la lluvia de nubes bajas y cálidas. Falta
  comprobarlo contra las estaciones del SENAMHI de cada hora.
- **Radar.** El SENAMHI publica [una imagen cada 5 minutos](https://observatorio.senamhi.gob.pe/investigadores/tiempo/radar), unos
  7 minutos después de medir: en Piura e Ica, la lluvia estimada en mm/h (dice «producto experimental»); en Lima, solo la fuerza
  del eco. También publica cada hora un informe en PDF con lo que espera en las dos horas siguientes. Sus términos permiten
  usarlos citándolo, sin venderlos y sin presentar una versión cambiada como oficial. Su servidor corta los pedidos de GitHub y
  la lista solo trae las últimas 36 imágenes (3 horas), aunque la página ofrezca 12. `tools/radar_senamhi.py` las junta desde una
  computadora en el Perú ([servidor-peru.md](servidor-peru.md)). Falta leer la lluvia de esas imágenes y medir si mejora las
  primeras horas; hasta entonces se enlazan. Los datos sin dibujar se pueden pedir al SENAMHI y a la UDEP.
- **Avisar con la página cerrada.** Hoy avisa solo con la página abierta: en el título de la pestaña y al lector de pantalla.

## Fuentes

- NOAA Enterprise Rain Rate: <https://registry.opendata.aws/noaa-goes/>; qué dice cada bit de calidad, en su ATBD, versión 3, tabla 6; GFS: <https://registry.opendata.aws/noaa-gfs-bdp-pds/>.
- ECMWF, datos abiertos (CC BY 4.0): <https://www.ecmwf.int/en/forecasts/datasets/open-data>.
- Germann y Zawadzki (2002), arrastre hacia atrás: <https://doi.org/10.1175/1520-0493(2002)130%3C2859:SDOTPO%3E2.0.CO;2>.
- Dixon y Wiener (1993), TITAN: <https://doi.org/10.1175/1520-0426(1993)010%3C0785:TTITAA%3E2.0.CO;2>.

## Decisiones, con su crítica

Cada una con dos alternativas y cinco formas en que podría estar mal.

### D1. Una ventana de 3 a 6 horas, y no «dónde estará la tormenta en 3 horas»

Alternativas: dibujar el recorrido a 4 horas, como en los huracanes; o dar solo la primera hora, que es donde más se acierta.

1. Un huracán se sigue por días y una tormenta de estas dura menos de una hora: a 2 horas solo se reconoce la misma en 24 de cada 100 casos (35 en la costa). Fixed: el recorrido se dibuja hasta una hora y se dice por qué no más.
2. Tres horas juntas no dicen a qué hora empieza. Trade-off T31: se da la hora de las tres primeras; la cuarta es para decidir, no para cronometrar.
3. Con 3 horas de aviso la mayoría de los avisos no ven lluvia fuerte ahí. Trade-off T31: la tabla de aciertos está en la página y el umbral se elige.
4. El aviso puede llegar tarde porque el cálculo demora. Fixed: la ventana se cuenta desde 30 minutos después de la imagen, y la página dice cuánto falta, no cuánto faltaba.
5. Lluvia fuerte no es inundación. Does not apply: la página dice «lluvia fuerte» y remite a los avisos del SENAMHI y a Defensa Civil.

### D2. Árboles con sentido impuesto, y no una red neuronal ni una regla fija

Alternativas: una red convolucional como las de radar (MetNet, DGMR); o mover la lluvia sin cambiarla.

1. Las redes ganan con años de radar y muchas tarjetas gráficas. Aquí hay 108 días y una computadora personal. Gap: se vuelve a mirar con un año de datos.
2. Los árboles podrían aprender un capricho de pocos días. Fixed: sentido impuesto, y prueba por bloques de días y hacia adelante.
3. Una regresión logística da casi lo mismo con menos piezas. Fixed: se midió hacia adelante. En la costa empata; en todo el país anuncia menos con las mismas marcas falsas.
4. El clima de 2026-2027 no se parece al de 2025. Fixed: la prueba hacia adelante ajusta antes de noviembre y prueba en la temporada de lluvias.
5. Si falta un modelo del tiempo, un campo vacío daría cualquier cosa. Fixed: un ajuste por cada combinación que puede llegar, también ninguna.

### D3. La intensidad del GOES-19, incluida la que lleva el bit 6, «no retrieval coefficients»

Alternativas: descartar todo lo que lleve una marca, como se hizo al comienzo; o usar IMERG o CMORPH.

1. Descartarla borraba la mitad de las celdas con 5 mm/h o más. Fixed: se lee por bits, y la lectura se detiene si la NOAA cambia lo que dice el bit 6. Que ahí se usaron las zonas vecinas es una deducción nuestra, no palabras de la NOAA.
2. Lo estimado así puede ser menos exacto. Trade-off T33: frente a CMORPH, en 30 días, la correlación de esas celdas es 0,28 y la de las demás 0,13; exageran la intensidad 1,5 veces.
3. CMORPH y el GOES se calibran con microondas, así que no son del todo independientes. Gap: falta comprobar con pluviómetros.
4. IMERG y CMORPH llegan horas tarde. Does not apply: no sirven para avisar, sí para comparar.
5. El umbral de 5 mm/h del satélite no es el de un pluviómetro. Trade-off T32.

### D4. Los lugares propios, en el navegador

Alternativas: una cuenta con la lista en el servidor; o un correo con cada alerta.

1. Quien cierra la página no recibe nada. Trade-off T35.
2. Un nombre copiado de OpenStreetMap podría traer código o una fórmula. Fixed: se escribe como texto y se le quitan los signos con que empieza una fórmula.
3. Buscar en un servicio ajeno diría qué lugares le importan a cada quien. Fixed: la búsqueda ocurre en el navegador.
4. En una computadora compartida otro vería la lista. Fixed: «Borrar todos» y descargar en CSV. «Borrar todos» deja el porcentaje y los minutos que la persona eligió: son de la página, no de un lugar.
5. OpenStreetMap no tiene todos los negocios. Fixed: se puede tocar el mapa o cargar un CSV. Si el archivo trae filas repetidas, sin coordenadas o más de 500 lugares, la página dice cuántas quedaron fuera y cuáles.
6. Con dos pestañas abiertas, la segunda borraba los lugares que la primera acababa de guardar. Fixed: cada cambio se suma a lo guardado antes de escribir, también si esta pestaña tiene algo que no pudo guardar, y la otra se actualiza sola (`junta`; `test_tormentas_pagina.py`).
7. Con los datos de sitios bloqueados o sin espacio, un lugar parecía guardado y se perdía al cerrar. Fixed: la página lo comprueba leyendo de vuelta, dice que no quedó guardado y ofrece descargarlo. «Borrar todos» también lo comprueba.
8. Al quitar un lugar, el foco del teclado caía en el desplegable del porcentaje, y la flecha para bajar por la página cambiaba el umbral de los avisos. Fixed: pasa al «Quitar» siguiente, o a «Deshacer» si no queda ninguno.

### D5. El reloj: una Mac personal, cada 15 minutos

Alternativas: GitHub Actions, con cada corrida pidiendo la siguiente, que fue la primera versión; un contenedor de Cloudflare que
calcule (plan pagado, desde 5 dólares al mes); o el n8n que ya copia las fuentes.

1. Una laptop se duerme, y las tormentas de la costa norte son de tarde y de noche. Trade-off T34: el propietario lo eligió sabiéndolo; la página dice que no hay dato en vez de mostrar uno vencido.
2. GitHub era más constante. Does not apply: sus términos no permiten usar Actions como servidor de una aplicación, y una suspensión de la cuenta pararía también el sitio.
3. Al despertar, la red tarda en volver y la primera vuelta fallaría. Fixed: una fuente que falla se prueba tres veces en 3 minutos, y lo que no se pudo enviar sale en la vuelta siguiente mientras no venza.
4. Nadie sabría que se detuvo. Fixed: la página se queda sin proyección a los 90 minutos y a las 24 horas se abre una incidencia. Trade-off: una noche entera sin cálculo no avisa a nadie.
5. Un programa en una computadora personal puede decir de quién es, o dejar a la vista una clave. Fixed: se presenta con un nombre genérico, sin dirección ni cuenta; la clave está en el llavero, no pasa como argumento ni se imprime, y abre una sola entrada (`test_tormentas_equipo.py`, `tablero_tormentas.test.mjs`).

### D6. Los pronósticos, en la computadora que los calcula

Alternativas: una rama del repositorio, como en la primera versión; o la base D1 del tablero.

1. Quien calcula también guarda y cuenta: podría cambiar un pronóstico después de saber qué pasó. Fixed: el programa no reemplaza uno que ya está. Trade-off T37: nadie de afuera lo puede comprobar.
2. Un disco que falla se lleva la cuenta de los aciertos. Trade-off T37.
3. Dos vueltas a la vez se pisarían. Fixed: la segunda no empieza, y tampoco se instala una versión nueva a mitad de una.
4. Contar un día pide 187 imágenes, 300 MB. Fixed: las que ya se leyeron se guardan 9 días, solo con la malla del Perú (40 kB cada una).
5. A los 21 días ya no se puede volver a contar. Trade-off T37.

### D7. Un documento que se lee sin cuenta

Alternativas: pedir la cuenta del tablero; o publicarlo como archivo del sitio.

1. Podría abrir una puerta a los datos internos. Fixed: el tipo está escrito en la consulta y ningún parámetro lo cambia; las demás rutas siguen pidiendo sesión (`tablero_tormentas.test.mjs`).
2. Con el tablero en demostración, una tormenta de verdad saldría como «Datos de ejemplo». Fixed: el servidor guarda este tipo siempre como real y no acepta uno de ejemplo.
3. Mucha gente mirando gastaría el cupo gratis del sitio. Trade-off T39: se guarda un minuto en la caché y la página pide solo cuando toca un cálculo nuevo.
4. Una respuesta guardada podría mostrarse como de ahora. Fixed: la página compara la hora del documento con la suya y lo retira cuando vence.
5. Otro programa podría leerlo y presentarlo como aviso. Trade-off T38: el documento dice que es experimental y no oficial.
