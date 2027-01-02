# Vigilancia de fuentes nuevas

Hay capas y mapas oficiales que podrían mejorar el sitio, pero nadie los ha visto contestar hora tras hora. Durante 14 días se les
pide un dato por hora, junto a las fuentes que hoy se usan, y se anota qué pasó. Al final, cada una dice si sirve o no con
criterios escritos **antes** de empezar. Nada de esto cambia el sitio.

La lista, los criterios y su porqué están en [`data/vigilancia/fuentes.json`](../data/vigilancia/fuentes.json). Una vez que empieza, los
criterios no se tocan: si uno resulta mal pensado, se dice en el informe y se empieza otra vigilancia. Lo único que se puede corregir
después es un error de esta lista, como dice [la revisión a mano](#la-revisión-a-mano-de-la-primera-ronda).

## Qué cuenta como «igual de buena que la de hoy»

Tiene que cumplir todo lo de su fila, con al menos 250 de las 336 rondas medidas. Las horas de atraso y de edad se cumplen en nueve de
cada diez mediciones.

| Fuente en prueba | Se compara con | Qué se le pide |
|---|---|---|
| Caminos departamentales expuestos al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Caminos vecinales expuestos al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Lugar de cada centro poblado expuesto al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Lugar de cada colegio expuesto al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Pronóstico de ríos, como complemento | Estaciones de río (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; hecho hoy o ayer (48 h); al menos 10 fechas distintas; al menos 10 lugares con un pronóstico de hoy o de ayer |
| Pronóstico de rayos a 30 minutos | Ninguna | contesta 95 de cada 100 veces; al menos 100 dibujos distintos |
| Pronóstico de rayos a 60 minutos | Ninguna | contesta 95 de cada 100 veces; al menos 100 dibujos distintos |
| Rayos observados por el satélite GOES-19 | Ninguna | contesta 95 de cada 100 veces; datos de 6 minutos o menos; están 98 de cada 100 archivos de los últimos diez minutos |
| Focos de calor, satélite NOAA-21 | Focos de calor, satélite NOAA-20 (los de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; datos de 12 h o menos; no más de 3 h detrás de la de hoy; 80 % de las fechas de la de hoy; 50 % de los focos de la de hoy en el Perú |
| Sismos, resumen semanal del USGS | Sismos, consulta del USGS (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; datos de 0,5 h o menos; 99 % de los sismos de la de hoy desde magnitud 4,5 |

- **Una fecha del futuro no es una fuente al día.** Si una de cada diez mediciones trae una fecha más de una hora por delante del reloj, o
  más de un día por delante de la fuente de hoy, la fecha está mal leída o mal escrita y el veredicto es «faltan datos».
- **Una hora que no dice su zona** se juzga dos veces, como hora de Lima y como UTC, que la haría cinco horas más vieja. Si no da lo mismo,
  el veredicto es «faltan datos» hasta que alguien averigüe la zona y la escriba en `zona` (`Lima` o `UTC`). Lo ya medido sirve.
- **Pronóstico de ríos:** el 30 de diciembre trajo 34 filas, la más nueva de ese día y la más vieja de agosto de 2024. Su fecha parece la del día
  en que se hizo, y cubre cerca de una de cada cuatro estaciones. Por eso se cuentan solo los lugares al día, y aunque cumpla es un
  complemento: no reemplaza a las estaciones.
- **Rayos a 30 y a 60 minutos:** la capa no dice de qué hora es. Se cuenta cuántas veces cambió su dibujo, que solo dice si está viva. Aunque
  cumpla, no se usa hasta encontrar quién dice la hora.
- **Rayos del satélite:** cada hora se pide solo la lista de archivos de los últimos diez minutos (13 KB), que dice si el satélite está mandando
  y con cuánto atraso. Los archivos no se bajan. Qué traen se vio a mano: en nueve del 30 de diciembre, de tres minutos en total, había 7268
  destellos, 140 de ellos en el recuadro del Perú. De once horas de diciembre, de días distintos, diez tenían sus 180 archivos y una, 179. Ve rayos dentro de las nubes y los que
  caen a tierra, sin distinguirlos, con una precisión de unos 10 kilómetros: sirve para decir «hay tormenta eléctrica aquí», no «cayó un rayo aquí».
- **Centros poblados y colegios:** el tablero ya lee esas dos capas cada hora, solo para el total nacional. Lo que se prueba es si
  también traen bien el lugar de cada uno.
- **Sismos, resumen semanal:** empieza en magnitud 4,5 y la consulta de hoy, en 4. Aunque cumpla, solo puede ser un respaldo.
- **Los mapas de vías del MTC y de Provías Nacional no están:** contestan desde el Perú y no desde la nube, donde corre esta vigilancia.
- **La SUTRAN no está:** su servicio ya se negó.

### Lo que todavía no sirve, por qué y qué falta probar

El 30 de diciembre se pidió una vez cada capa del SENAMHI ([lo que se vio](https://github.com/PillB/observatorio-enso-peru/pull/528#issuecomment-8241449846)).
Con eso se corrigieron los criterios de ríos y de rayos, y dos capas salieron de la lista. Ninguna se da por perdida: vuelve apenas una de
estas pruebas la haga contestar. Se cambia una sola cosa por pedido, y se para ante un «no autorizado» o una verificación antirobots.

El 31 de diciembre se corrió además una ronda de prueba con el mismo programa, sin guardar nada: las siete candidatas del SENAMHI, las dos de hoy
con que se comparan y los rayos del satélite contestaron, y todas se pudieron leer.

| Fuente | Qué pasa | Qué se probó | Qué falta probar |
|---|---|---|---|
| Aviso meteorológico, versión 2 (`g_aviso:AVISO METEOROLÓGICO NACIONAL - V2`) | Contesta vacía, y no porque falten avisos: el 31 de diciembre, con la misma pregunta (`qry:547_1_2026`), la capa de hoy trajo 4 filas y esta, ninguna. Sus campos son los de la capa de hoy más uno, `anio`: no suma nada que el sitio necesite ya | El 30 de diciembre, cuatro preguntas. El 31, otras once: el número interno del aviso en la página nueva del SENAMHI (`qry:29526_1_2026`, `qry:29526_1`, `qry:29526`), el número solo, con el año, con el año delante, sin `qry` y con los nombres de sus campos, el aviso anterior, y un filtro por `nro_aviso`. Todas vacías. No está en las copias de `data-peru`, ni en la del INDECI (GEOSINPAD), que solo tiene la lluvia de 24 horas | Leer qué parámetro manda la página de avisos del SENAMHI, que solo contesta desde el Perú. Si tampoco la usa, preguntarle al SENAMHI |
| Descargas eléctricas observadas (`g_nowcasting:descargas_electricas`) | Contesta, pero todas sus filas son del 15 de mayo de 2026: está detenida. Usada sin mirar la fecha, mostraría rayos de mayo | La reemplaza en la lista el satélite GOES-19, que manda un archivo cada 20 segundos. `g_nowcasting_desc_electrica:analysis` trae 14 zonas sin hora; `view_nowcasting_desc_electrica`, ninguna fila | Nada más: el satélite ya da lo que esta capa daba |
| La hora del pronóstico de rayos | Las capas a 30 y a 60 minutos no dicen de qué hora son | Sus campos y su descripción no la traen. Se compararon con cien minutos de destellos del satélite, uno de cada dos archivos: solo 2 de las 15 zonas del pronóstico a 30 minutos, y 3 de las 14 del análisis, tenían un destello. No alcanza para ponerles hora, y es una razón para no usarlas todavía | `g_nowcasting:view_nowcasting` tiene los campos que faltan (`fecha1`, `fecha2`, `fichero`), pero sin parámetro contesta vacía. El parámetro está en la página del SENAMHI que la dibuja |
| Mapa de Provías Nacional | Contesta desde el Perú y no desde la nube, así que no está en esta vigilancia, que corre en la nube | La página abrió desde el Perú el 30 de diciembre a las 22:28, hora de Lima. Desde la nube, la página y su servicio de datos (`giserver.proviasnac.gob.pe`, `PROVIAS/MTC_Emergencias_Viales`) cortaron la conexión; el servicio, las tres veces que se le pidió. El geoportal nacional marca la página «en mantenimiento» | Desde el Perú: los campos del servicio, su fecha y sus condiciones de uso. Si sirve, se lee desde allá |
| Mapa de vías del MTC | Contesta desde el Perú y no desde la nube, así que tampoco está en esta vigilancia. El sitio ya lee el reporte del MTC dos veces al día (rama `data-vias-mtc`); el mapa solo sumaría la hora y el lugar exacto | La página (`saecoe.mtc.gob.pe/visor`) abrió desde el Perú el 30 de diciembre a las 22:28, hora de Lima. Desde la nube cortó la conexión | Desde el Perú: qué servicio consulta la página, su fecha y sus condiciones de uso. Si sirve, se lee desde allá |
| Pronóstico de ríos | Contesta, y cubre una de cada cuatro estaciones | En el catálogo no hay otra capa que lo reemplace | Nada: se vigila como complemento |

Con la versión 2 salió también el aviso de hoy, que solo servía para compararla.

El veredicto es uno de nueve: «como la de hoy», «sirve de complemento», «sirve para mostrar rayos observados», «cambia; falta saber de qué hora es», «no alcanza», «faltan datos», «sin comparación», cuando la que
se detuvo es la fuente de hoy, «detenida», con el motivo, o «falta probar desde el Perú», que pasa a «contesta desde el Perú» si allá
contestó.

## Qué se anota en cada medición

Una línea por fuente y por hora en `rondas/AAAA-MM-DD.jsonl`, en la rama `data-vigilancia`:

| Campo | Qué dice |
|---|---|
| `contesta`, `estado`, `clase`, `motivo` | Si llegó un dato que se pudo leer, el código HTTP, la clase de falla (las de `enso/reach.py`) y por qué |
| `fecha`, `desde`, `edad_h` | La fecha más nueva y la más vieja que traen los datos, y cuántas horas tiene la más nueva |
| `filas`, `bytes`, `ms`, `huella` | Cuántas filas declara, cuánto pesó, cuánto tardó y una marca para notar si cambió |
| `contenido`, `vigentes` | La marca de lo que dicen y dibujan sus filas, sin lo que el servidor inventa en cada respuesta, y, en el pronóstico de ríos, cuántos lugares traen uno de hoy o de ayer |
| `lugar`, `nombre` | Desde dónde se pidió y con qué nombre |
| `sin_zona`, `duda_base_h` | Si la fecha es una hora que no dice su zona, y cuántas horas más de atraso serían si fuera UTC |
| `atraso_base_h`, `filas_mas_que_base`, `cobertura` | En qué se aparta de la fuente de hoy, medida en la misma ronda |

`resumen.md` y `resumen.json` se rehacen en cada ronda. `muestras/` guarda, de cada capa, los nombres de sus campos, de qué clase es cada uno y
cómo escribe las fechas. Los demás valores no se guardan: la rama es pública y nadie los ha mirado.

## Cómo pide

- **Dónde:** en GitHub Actions (`vigilancia-fuentes.yml`), que para un repositorio público no cuesta. Desde ahí ya contestan el SENAMHI, el
  USGS y FIRMS. En la computadora del Perú habría que instalar una tarea nueva, porque hoy trabaja solo de noche.
- **Cuándo:** una ronda por hora de reloj. La lanza el final de ocho flujos que el proyecto ya corre en `main` (el tablero, lo que viene, el dengue, las
  fuentes lentas, la publicación, el vigilante, la cosecha de desastres y los pluviómetros), porque GitHub cumple pocos de sus propios horarios. Una corrida
  que empieza en la segunda media hora espera y mide también la hora siguiente; en la primera, esa hora le toca a la corrida que viene.
- **Cuántas horas se miden:** con las corridas del 29 de diciembre al 1 de enero, de 19 a 20 al día aunque nadie fusione nada, y 23 o 24 con fusiones. En 14 días
  son unas 275 rondas o más, y hacen falta 250. Ocupa una máquina de GitHub de cuatro a siete horas al día. Hasta el 1 de enero la lanzaba solo el tablero;
  desde que sus lecturas las hace Google Cloud ([nube](tablero/nube.md)), eso daría de 4 a 7 horas al día y todo terminaría en «faltan datos».
- **Cuánto:** hasta 18 pedidos por hora: 14 a las fuentes y el `robots.txt` de cada uno de los cuatro servidores. De ellos, 10 van al SENAMHI, con
  al menos un segundo entre uno y otro. Donde se puede, se piden pocas filas o solo lo que
  cambió. Ninguna respuesta pasa de 8 MB.
- **Con qué nombre:** el del proyecto, siempre el mismo (`python/enso/nombre.py`), y con las reglas de `robots.txt` del resto del proyecto ([catalogo-fuentes](catalogo-fuentes.md)).
  Sin claves ni cuentas.
- **Un «no» definitivo** termina la vigilancia de esa fuente: un «no autorizado» (también un 401 o un 407), una verificación antirobots o, en la
  NASA, la NOAA y el USGS, un `robots.txt` que lo prohíbe. En los servidores del Estado peruano `robots.txt` no decide. Queda en `detenidas`, en
  `estado.json`, y no se busca otra ruta.
- **Un rechazo que no dice más** (403, 451 o «Forbidden») visto solo desde la nube no la termina: puede ser por el lugar. Queda en `por_probar`,
  con el lugar, el nombre y la hora, y se le vuelve a pedir una vez al día, desde el mismo lugar y con el mismo nombre. Si contesta, vuelve
  a medirse cada hora.
- **Cuándo se cuenta por todo el servidor:** una verificación antirobots, y el segundo «no» de un servidor que nunca dejó leer nada. Un
  servidor caído (5xx) que copia un «Forbidden» no es un «no».
- **Ese día se avisa:** las corridas salen mal, para que el vigilante abra un issue. Si es una fuente de hoy, sus candidatas se quedan sin
  comparación mientras tanto: son cuatro en el caso de la vía nacional.

### Probar una vez desde el Perú

Lo hace una persona, o Claude con su permiso, desde una computadora en el Perú: un solo pedido, con el mismo nombre y la dirección que está en
`fuentes.json` (en la de los rayos, `{desde}` es la hora UTC de hace once minutos). Es la regla de «When a source refuses us», en [AGENT.md](../AGENT.md).

```bash
curl -s -A "proyecto-datos-abiertos/1.0 (programa automatico)" -w "\n%{http_code}\n" "DIRECCIÓN" | tail -c 400
```

El resultado se escribe en `desde_peru`, en `fuentes.json`, con otro PR, y la ronda siguiente lo aplica:

```json
{"id": "rios-pronostico", "hora": "2027-01-04T15:00:00Z", "nombre": "proyecto-datos-abiertos/1.0 (programa automatico)", "rechaza": true, "motivo": "HTTP 403"}
```

- `rechaza: true` la detiene: ya dijo que no desde los dos lugares y con el mismo nombre. También si allá pide comprobar que no es un robot.
- `rechaza: false` la deja en «contesta desde el Perú». Esta vigilancia corre en la nube y no la mide desde allá: sirve para decidir por dónde leerla.
- Una prueba con otro nombre, o anterior al rechazo de la nube, no cuenta.

## Empezar, detener y terminar

- **Empieza** con la primera ronda en `main`: al fusionar el cambio que trae el flujo. Esa ronda escribe `inicio` y `fin` en `estado.json`.
- **La primera ronda se mira a mano**, como dice la sección siguiente.
- **Para detenerla**, Actions → vigilancia-fuentes → «Disable workflow».
- **Termina sola** a los 14 días: las corridas ya no piden nada. Con el informe hecho, se borran el flujo, su línea en
  `.github/scripts/watchdog.cjs` y sus filas en [infraestructura](infraestructura.md) y [operaciones](operaciones.md). La rama se queda.

Para rehacer el resumen, sin red, con una copia de la rama en `CARPETA`:

```bash
cd python && python -m tools.vigila_fuentes resumen --archivo CARPETA
```

Si `estado.json` se pierde, la ronda falla en vez de empezar otros 14 días encima de lo ya medido. Se recupera de la historia de la rama.

## La revisión a mano de la primera ronda

A las del SENAMHI y a la lista de rayos de la NOAA se las vio contestar antes de empezar; a las demás, no. Quien fusiona, o Claude si se lo pide, revisa la rama `data-vigilancia` dentro de las seis
horas de la primera ronda, y otra vez al día siguiente, con 24 rondas. Lo que encuentre va al registro de la ronda, en `docs/rondas/`.

| Qué se mira | Dónde | Si no está bien |
|---|---|---|
| Las cuatro fuentes de hoy contestan, y traen lo mismo que muestra el tablero | `rondas/`, filas de las cuatro primeras | Si ninguna contesta, se detiene el flujo: el error es de la vigilancia |
| Un 400 o un 404 | `estado`, `motivo` | El nombre de la capa o la dirección está mal en la lista. La de NOAA-21 se dedujo de la de NOAA-20 |
| La fecha es la que toca: la del dato, no la de un censo o la del fin de un permiso | `fechas` en `muestras/`, contra `fecha` y la hora de la ronda | Se anota; si ningún campo es la fecha del dato, esa fuente queda en «faltan datos» |
| La zona de la hora | `sin_zona`, y si `edad_h` queda siempre cerca de −5 o de 5 | Cerca de −5 y sin zona, es UTC: se escribe `"zona": "UTC"`. Cerca de 5, se compara con otra fuente antes de creerle al veredicto |
| Cuántas filas y cuántas en el Perú | `filas`, `cobertura` | Cero filas con un aviso vigente, o casi ninguna en el Perú, se busca por qué ese mismo día |
| La muestra alcanza la fila más nueva | `filas` mayor que las que se piden (`maxFeatures`) y una `fecha` vieja o que no avanza | Las primeras filas pueden ser las más viejas: se pide el orden por fecha, ya con el nombre del campo, en una fuente con `id` nuevo |
| Los nombres de los campos | `campos` en `muestras/` | Si alguno es de una persona (nombre, teléfono, correo), se anota: esa capa no se usará con esos campos |
| Ninguna detenida ni por probar | `estado.json`, `detenidas` y `por_probar` | La detenida se queda así; si es una de hoy, se decide si se empieza de nuevo. La que está por probar se prueba una vez desde el Perú |

Un error de la lista se corrige con otro PR, y la fuente corregida lleva un `id` nuevo para no mezclar sus mediciones con las del error. Con las 250
rondas que se piden, hay tres días y medio para corregirla. Los criterios no cambian.

## Lo que no puede decir

- Dos semanas de verano no dicen cómo se porta una fuente en una emergencia ni en otra estación.
- Si una capa dice que su hora es UTC y en verdad es de Lima, saldrá cinco horas más vieja y «no alcanza». Por eso se mira a mano.
- De las capas grandes se ubica solo una muestra de hasta 100 filas, siempre las primeras.
