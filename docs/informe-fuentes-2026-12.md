# Errores y observaciones en las fuentes · diciembre de 2026

Informe para el equipo técnico y, si lo aprueba, para enviar a cada institución como comentario. Cada punto dice
qué se vio, dónde (documento, página, dirección y fecha de lectura), la evidencia, por qué importa y qué se sugiere.
Las copias de los documentos citados están en la rama `data-archive` del repositorio (la huella SHA-256 identifica
el archivo exacto). Revisión del 14 de diciembre de 2026.

Resumen: **4 errores en documentos y archivos oficiales** (dos del ENFEN, uno de NOAA PSL en su texto y uno en un
valor de octubre de 2026), **2 observaciones de método** para los expertos y **2 cambios de fuentes** que el sitio ya
adaptó. El valor del ICEN de setiembre de 2026 que publica el sitio (+4,50 °C) **es correcto**: es el del
archivo oficial del IGP y lo confirman OISST y el propio informe del ENFEN del 27 de noviembre.

## 1. ENFEN · dos informes técnicos con el número «AÑO 12 N° 20»

| | Informe del 11 nov 2026 | Informe del 27 nov 2026 |
|---|---|---|
| Portada | AÑO 12 N° 20 | **AÑO 12 N° 20** |
| Dirección en el portal del ENFEN | `…/informe-tecnico-enfen-ano-12-n20-al-11-noviembre-2026/` | `…/informe-tecnico-enfen-ano-12-n21/` |
| Copia (SHA-256) | `8eeec2b81028…` (92 páginas) | `7e001fae2b0f…` (81 páginas) |

![Portada del informe del 11 de noviembre](img/informe-fuentes-2026-12/enfen-informe-11nov-portada.png)
![Portada del informe del 27 de noviembre](img/informe-fuentes-2026-12/enfen-informe-27nov-portada.png)

- **Por qué importa**: quien cite «Informe Técnico ENFEN N° 20» puede estar hablando de dos documentos con datos
  distintos (el ICEN temporal de octubre es +4,69 °C en uno y +5,00 °C en el otro). La numeración del año (N° 17 del
  25 set, N° 18 del 13 oct, N° 20 del 11 nov) y la dirección del portal indican que el del 27 nov es el **N° 21**.
- **Sugerencia al ENFEN**: corregir la portada del informe del 27 de noviembre a «AÑO 12 N° 21».
- **En el sitio**: se muestra el número de la portada (con el que se cita), se guarda el de la dirección
  (`numberUrl`) y la corrida anota `informe-number-mismatch`.

## 2. ENFEN · Informe Técnico N° 20 (11 nov 2026): ICEN de setiembre 4,98 en lugar de 4,50

Tabla 3 («Valores del ICEN, RONI, ONI…»), página 27 del informe (página 30 del PDF): `Set-26 4.98 Cálida
Extraordinaria`. El archivo oficial del IGP (`http://met.igp.gob.pe/datos/ICEN.txt`, leído el 14 dic 2026) dice
`2026 9 4.50`, y el informe siguiente (27 nov, misma tabla) también dice 4.50.

![Tabla 3 del informe del 11 de noviembre: Set-26 4.98](img/informe-fuentes-2026-12/enfen-informe-11nov-tabla3.png)
![Tabla 3 del informe del 27 de noviembre: Set-26 4.50](img/informe-fuentes-2026-12/enfen-informe-27nov-tabla3.png)

- **Por qué 4,50 es el correcto**: el ICEN de setiembre es la media de agosto, setiembre y octubre de Niño 1+2. Con
  OISST v2.1 (`sstoi.indices` de NOAA CPC) da (4,08 + 4,69 + 5,25) / 3 = 4,67 °C; 4,98 exigiría un octubre de +6,2 °C
  que ningún producto muestra (OISST: +5,25).
- **Sugerencia al ENFEN**: publicar una fe de erratas del informe N° 20 o reemplazar el PDF (no pudimos comprobar si
  ya se reemplazó: el portal responde con una verificación anti-robots a los servidores del sitio).
- **En el sitio**: lo detecta `informe-icen-mismatch` y dice qué lado es coherente (`tests/test_cross_checks.py`).

## 3. ENFEN · encabezado de la fila de temporales en la Tabla 3

En los dos informes, la fila de los valores temporales (ICENtmp, RONItmp, ONItmp) titula «Mes» las columnas que
contienen la **categoría** («Cálida Extraordinaria», «Cálida Muy Fuerte»). Es menor, pero un lector automático o
humano que se guíe por el encabezado lee mal la tabla. **Sugerencia**: titularlas «Categoría».

## 4. NOAA PSL · la región Niño 1+2 dice «270W-280E»

El pie de `https://psl.noaa.gov/data/correlation/nina1.anom.data` (leído el 14 dic 2026) describe la región como
`0N-10S 270W-280E`. Niño 1+2 es 0°–10°S, **90°O–80°O, es decir 270°E–280°E**; «270W» no existe como longitud (y
leído como «270°O» sería 90°E, el océano Índico).

![Pie del archivo nina1.anom.data de PSL](img/informe-fuentes-2026-12/psl-nina1-pie.png)

- **Sugerencia a PSL**: corregir el texto a «0N-10S 270E-280E». El dato no parece afectado (ver el punto 5), pero
  en noviembre de 2026 PSL ya corrigió sin aviso una caja de longitudes mal puesta en Niño 3.4 (AGENT.md, sección 6),
  así que conviene que lo confirmen.

## 5. Para los expertos · ERSSTv6 de Niño 1+2 queda muy por debajo de ERSSTv5 y OISST en los picos cálidos

Anomalía de Niño 1+2, °C, base 1991–2020 (ERSSTv6 de PSL llevado de 1981–2010 a 1991–2020 por mes calendario):

| Mes | ERSSTv5 (CPC) | ERSSTv6 (PSL) | OISST v2.1 (CPC) |
|---|---|---|---|
| nov 1997 | 4,47 | 3,48 | 3,73 |
| ene 1998 | 3,55 | 2,82 | 2,88 |
| ago 2023 | 3,29 | 2,45 | 3,30 |
| jun 2026 | 2,82 | 2,30 | 2,83 |
| set 2026 | — | 3,87 | 4,69 |
| oct 2026 | — | 4,27 | 5,25 |
| nov 2026 | — | 4,71 | 5,68 |

En 1991–2020 la diferencia v5 − v6 tiene media 0,00 °C pero desviación de 0,26 °C y llega a 0,99 °C, siempre con v6
más frío en los picos. ICEN oficial de setiembre de 2026: 4,50; con ERSSTv6 daría 3,77 y con OISST 4,67.

- **Por qué importa**: ERSSTv6 es el sucesor oficial de ERSSTv5, y quien calcule un ICEN con él subestimaría el evento
  en ~0,7 °C. El sitio no estima el ICEN con ERSSTv6 (ver `docs/metodologia.md`) y la señal costera usa OISST.
- **Pregunta al IGP / ENFEN**: el archivo de ERSSTv5 de NOAA CPC (`ersst5.nino.mth.91-20.ascii`) no se actualiza
  desde junio de 2026, y el ICEN de setiembre necesita octubre. ¿Con qué producto y base se calcula hoy el ICEN?
  La Nota Técnica ENFEN 01-2024 define ERSSTv5; un cambio de producto debería constar en el archivo (`ICEN.txt`
  solo dice «Versión oficial»).

## 6. NOAA PSL · Niño 3.4 ERSSTv6 de octubre de 2026 no coincide con el de CPC

PSL (`nina34.anom.data`) y CPC (`detrend.nino34.ascii.txt`) publican el **mismo** producto, Niño 3.4 de ERSSTv6, con
otra climatología (PSL 1981–2010; CPC la del ONI). Por eso su diferencia es una constante por mes del calendario: en
2015–2026, octubre siempre da PSL − CPC = −0,04 o −0,05 °C (PSL llevado a 1991–2020). En octubre de 2026 da
**−0,19 °C**: PSL 2,72 °C (base 1981–2010) frente a CPC 2,83 °C (leídos el 14 dic 2026; noviembre vuelve a cuadrar).

- **Cuál es coherente**: el ONI oficial de CPC para SON 2026 (2,73) es la media de CPC de setiembre, octubre y
  noviembre (2,54 + 2,83 + 2,82) / 3 = 2,73. Y OISST (`sstoi.indices`) da octubre ≈ noviembre (3,25 y 3,20), como CPC
  (2,83 y 2,82), no una subida de 0,17 °C como PSL (2,72 → 2,89). Lo más probable es que PSL no haya tomado la
  revisión de octubre que NCEI publica con el mes siguiente.
- **Sugerencia a PSL**: regenerar `nina34.anom.data` (y revisar `nina1.anom.data`, que se arma igual).
- **En el sitio**: la corrida diaria compara los dos archivos y avisa `nino34-products-disagree` cuando un mes reciente
  se aparta más de 0,10 °C de su diferencia habitual (`drift.offset_breaks`).

## 7. Cambios en las fuentes (diciembre de 2026)

| Fuente | Cambio | Qué hace ahora el sitio |
|---|---|---|
| NOAA NCEI · ERSSTv5 | Retirado en junio de 2026 (aviso de PSL del 26 abr 2026); ERSSTv6 es el oficial para la fase ENSO desde el 3 ago 2026. `ersst5.nino.mth.91-20.ascii` de CPC quedó en junio de 2026 y ya no figura en el índice de CPC | El sitio ya usaba ERSSTv6. Suma los dos archivos mensuales de ERSSTv6 que CPC publica en su lugar: `detrend.nino34.ascii.txt` (Niño 3.4 con la climatología del ONI) y `Rnino34.ascii.txt` (Niño 3.4 relativo, la serie mensual del RONI: su media de setiembre a noviembre, 2,15, es el RONI de SON), para contrastar PSL |
| Andina | `andina.pe/agencia/rss/3.xml` responde 404 desde el 11 dic 2026 (5 corridas caídas) | Lee el feed general `andina.pe/agencia/rss` |

**Lo que implica para el ICEN (pregunta del punto 5)**: con ERSSTv5 retirado en junio, el ICEN de junio en adelante
no puede salir de ERSSTv5 de NCEI. Despejando la media de 3 meses del `ICEN.txt` desde mayo (que sí cuadra con
ERSSTv5: (1,31 + 1,82 + 2,82) / 3 = 1,98), los meses que usa el IGP serían julio 3,34, agosto 3,98, setiembre 4,62 y
octubre 4,90 °C: entre 0,07 y 0,35 °C por debajo de OISST y entre 0,5 y 0,8 °C por encima de ERSSTv6. No es ninguno de los dos
productos públicos, así que conviene que el IGP documente la fuente en el archivo.

## 8. Lo que se revisó y estaba bien

- **ICEN +4,50 °C** (aviso de las corridas del 11 y 14 dic): es el valor del IGP; las fallas de esas corridas fueron
  de navegación del sitio, no del dato.
- Índices de NOAA (ONI, RONI, SOI, vientos a 850 hPa, contenido de calor, D20 de GODAS) contra sus archivos: iguales.
  Los vientos del Pacífico central (−8,4 m/s de anomalía en noviembre) son extremos pero son los del archivo de CPC.
  La base de las anomalías de vientos, en cambio, estaba mal rotulada en el sitio (punto 10).
- CENVUL: la última alerta vulcanológica publicada es del 1 jun 2026 (Sabancaya); los boletines siguen al día.
- PTWC: el último mensaje es la prueba mensual de comunicaciones del 1 dic 2026, que el lector reconoce como prueba.
- Capa de peligro de incendios (FWI) del SENAMHI en GEOSINPAD: vacía desde el 10 dic, coherente con la temporada de
  lluvias; las capas de lluvias, quebradas e hidrológica traen avisos del 14 dic.

## 9. ENFEN · Informe Técnico N° 21 (27 nov 2026): el título de las tablas 6 y 7 no corresponde a sus columnas

![Tabla 6 del informe del 27 de noviembre: el título dice «entre noviembre de 2026 y agosto de 2027», las columnas empiezan en diciembre y terminan con «Verano»](img/informe-fuentes-2026-12/enfen-informe-27nov-tabla6.png)

El título de las tablas 6 (Niño 3.4) y 7 (Niño 1+2) dice «entre noviembre de 2026 y agosto de 2027», como en el informe
del 11 de noviembre, pero las columnas son **diciembre a agosto más «Verano»**. El sitio tomaba los meses del título:
publicó las probabilidades corridas un mes (el 92 % de «cálida muy fuerte» de diciembre como si fuera de noviembre) y
la columna de verano como si fuera agosto (54 % de «cálida muy fuerte» en agosto de 2027, cuando la de agosto es 0 %).
Las columnas sumaban 100, así que ningún control lo veía. Además, el lector buscaba «VERANO» en mayúsculas y perdía
esa columna también en el informe del 11 de noviembre.

**Para el ENFEN:** actualizar el título de la tabla cuando cambian sus columnas.

**En el observatorio:** los meses salen del encabezado de la tabla (que rotula cada columna); si el título dice otra cosa
queda un aviso `informe-probability-row`, y la columna de verano se reconoce en mayúsculas o minúsculas.

## 10. NOAA CPC · los índices de vientos a 850 hPa cambiaron de reanálisis sin aviso, y el sitio rotulaba mal su base

![Readme de los índices de CPC: dice que los vientos salen del CDAS/reanálisis NCEP/NCAR con base 1981–2010](img/informe-fuentes-2026-12/cpc-readme-cdas.png)

- **Cambio de origen.** El NCEP dejó de correr el CDAS, la extensión en tiempo real del reanálisis NCEP/NCAR (R1), el 18
  de marzo de 2026 y lo reemplazó por el CORe ([aviso SCN 26-12 del NWS](https://www.weather.gov/media/notification/pdf_2026/scn26-12_Updated_CDAS_COReUpdate_aaa.pdf);
  [PSL: R1 dejó de actualizarse el 17 de marzo](https://psl.noaa.gov/data/notices/); [CPC: CORe](https://www.cpc.ncep.noaa.gov/products/CORe/index.html)).
  Los índices de alisios `wpac850`, `cpac850` y `epac850` siguieron saliendo cada mes, pero el
  [Readme de CPC](https://www.cpc.ncep.noaa.gov/data/indices/Readme.index.shtml) todavía dice que vienen del CDAS. La serie
  empalma R1 (hasta febrero) con CORe (desde marzo o abril) y nadie documentó el empalme. CORe no asimila radiancias de
  satélite, a diferencia del CDAS: puede haber un salto pequeño en la media.
- **Valores para revisar.** En el Pacífico occidental, enero, marzo y abril de 2026 valen exactamente «−0,0» m/s (en 1979–2025
  eso pasó 4 veces en 564 meses), y setiembre se corrigió de −2,1 a −1,0 m/s en la publicación de noviembre (el
  Pacífico oriental, de 3,8 a 4,2). Las anomalías son coherentes con esos valores, así que no son un error de cálculo,
  pero conviene que CPC confirme que no son meses sin dato del cambio de sistema.

![wpac850 de CPC: enero, marzo y abril de 2026 en −0,0](img/informe-fuentes-2026-12/cpc-wpac850-2026.png)

- **Error del observatorio.** Las anomalías de CPC están en base 1981–2010 (lo dice el Readme y se comprueba: su media
  en 1981–2010 es 0,00 ± 0,05 en cada mes del año). El sitio las mostraba rotuladas «1991–2020» sin cambiarlas. En
  1991–2020 promedian hasta **+1,11 m/s** (Pacífico occidental, diciembre) y **−0,78 m/s** (Pacífico oriental, enero):
  la tarjeta «Alisios hacia la costa» de noviembre de 2026 decía −5,5 m/s y en base 1991–2020 es −4,9 m/s.

**Para CPC:** actualizar el Readme (origen CORe desde marzo de 2026, fecha del empalme y si se recalculó la
climatología) y confirmar los «−0,0» de 2026 en `wpac850`.

**En el observatorio:** las anomalías de vientos se llevan a 1991–2020 como ERSSTv6, la descripción de cada serie dice
de dónde salen y, para que no se repita, toda serie con una base fija se comprueba en cada corrida: si no promedia
cero en su base, aviso `base-mismatch`. El control revisó las 18 series con base fija del sitio; solo los vientos
fallaban.

## 11. ENFEN · Comunicado N° 22-2026 (14 dic 2026): perspectiva costera con otra redacción

El comunicado de hoy no dice «magnitud extraordinaria hasta …» sino «El Niño Costero (región Niño 1+2) durante el
próximo verano alcanzaría una **intensidad superior a otros eventos extraordinarios**. Se espera que el evento
**disminuya a una magnitud fuerte** entre abril y mayo, finalizando entre julio y agosto de 2027». El titular ocupa
dos renglones («… PODRÍA / EXTENDERSE HASTA MARZO 2027»). No es un error del ENFEN, pero el sitio:

- no leía la perspectiva costera, la más importante para el Perú, y **no avisaba**: el detector de perspectivas sin
  leer buscaba «evento» en singular;
- publicaba el resumen como «… El Niño Costero podría. EXTENDERSE HASTA MARZO 2027 …».

**En el observatorio:** se lee «intensidad (superior a otros eventos) extraordinaria», «durante el próximo verano» como
hasta marzo (con el año que dice el texto, como el titular: «hasta marzo 2027»; sin año escrito no se adivina) y el
cambio de magnitud de la oración siguiente si no habla de otra región. El detector reconoce «eventos» e «intensidad».
Resultado: Niño 1+2 extraordinaria hasta marzo de 2027 y luego fuerte; Niño 3.4 muy fuerte hasta enero de 2027.

## 12. Contrastes automáticos nuevos

- **ICEN frente a OISST.** El último ICEN del IGP se compara con la media de 3 meses centrada de Niño 1+2 OISST de CPC.
  En 1982–2026 nunca se apartaron más de 1,03 °C (1983) y desde 2000, 0,71 °C (mayo de 2007); el ICEN de setiembre de
  2026 (+4,50) queda 0,17 °C por debajo (+4,67). Más de 1,0 °C da `icen-uncorroborated`: así un ICEN récord queda
  corroborado sin revisarlo a mano, y un signo perdido (−4,50) se detecta.
- **Niño 3.4 de PSL frente al de CPC** dentro de la corrida (punto 6): en la corrida de hoy, octubre de 2026 sigue
  0,14 °C fuera de la diferencia habitual (PSL − CPC = −0,19 °C frente a −0,05 °C).

## 13. Cobertura de esta revisión

Se pidieron en vivo las 226 URL del registro (222 fuentes) el 14 de diciembre de 2026. De las 23 que no respondieron, 22 ya
estaban marcadas en el registro: 12 solo responden desde el Perú (SENAMHI, ANA, repositorios) y 10 están caídas para
todos (DNS de `www.indeci.gob.pe`, `repositorio.bnp.gob.pe`, `www.rcc.gob.pe`; 403 de TV Perú y Radio Nacional). La
otra, el índice de Common Crawl, responde desde GitHub Actions; el corte fue de la red de esta revisión. Se buscaron avisos de
cambio de NOAA (PSL, NCEI, NWS, CPC), del NCEP (GODAS: el sucesor NG-GODAS aún no tiene fecha operativa) y del ENFEN
(sistema de alerta de la Nota Técnica 02-2026). Quedan fuera de esta revisión los pronósticos de modelos (IRI, NMME,
Copernicus, BoM), que el observatorio no publica.

## 14. Prueba de estrés de la lectura (ronda 4)

Para adelantarse a errores que las fuentes aún no han cometido, `python -m tools.estres_lectura` toma el archivo real de
cada tabla de texto (CPC, PSL e IGP: 16 fuentes) y lo corrompe de 15 maneras con semillas fijas: un valor histórico
editado, un renglón que falta o se repite, dos renglones cambiados de orden, un año mal escrito (2032 por 2026 o 2015
por 2016), un mes 13 o 0, un trimestre mal escrito («SNO»), el signo menos tipográfico (−, U+2212), la descarga
cortada a mitad de renglón, una línea basura o enorme y un punto decimal corrido. Cada variante pasa por el lector y
por la guardia de regresión contra la publicación anterior; se clasifica como avisada, inocua, error o valor erróneo
sin aviso.

La primera pasada dio **232 de 993 variantes con un valor erróneo publicado sin ningún aviso**, y ninguna caída del
programa. Lo que pasaba:

- Un valor antiguo editado (el ICEN de noviembre de 1972, +1,94, subido entre 1,2 y 3 °C) pasaba, porque la regla de historia reescrita pide
  varios puntos cambiados. Ahora un solo valor que no sea de los 3 últimos y cambie más de 1,0 da `history-point-changed`.
  En el archivo de 2026 ninguna revisión real de un mes antiguo pasó de 0,6.
- Un renglón ilegible en medio de la serie (por ejemplo «−0.42» con el signo tipográfico) se saltaba y la serie perdía
  ese mes. Ahora el signo tipográfico y el espacio duro se leen. Un periodo que falta en medio da `series-hole`.
- Un año mal escrito hacia adelante se volvía el «último dato». Los periodos de más de 45 días después de hoy se quitan
  y avisan (`future-period`).
- Una descarga cortada en «3.» se leía como 3,0 y se publicaba como el dato del mes. Si el último renglón no termina en
  salto de línea y sus números no tienen la forma del anterior, se descarta (`cut-last-line`).
- Un mes 13 en el último renglón se publicaba como «2026-13», un periodo posterior a diciembre. Ahora un mes fuera de
  1–12 detiene la lectura de esa fuente (se usa la publicación anterior y se avisa).
- Un trimestre mal escrito en el primer o el último renglón de ONI o RONI se perdía sin aviso (`unread-row`).

Después de los arreglos, 4 semillas y unas 18.000 variantes dan **0 valores erróneos sin aviso**, sin ningún caso
aceptado. Los dos últimos estaban en la TSM semanal de CPC: un punto decimal corrido en el último valor (1,1 → 0,1) y
una TSM editada sin su anomalía. Los dos rompen la climatología de esa semana (TSM − anomalía), que en 1981–2026 nunca
se movió más de 0,5 °C de una semana a la siguiente: más de 0,7 da `weekly-clim-break`.

El simulador de cambios de formato tenía un caso pendiente: una capa de avisos del GEOSINPAD que el servidor deja de
llenar se ve igual que «sin avisos». Para la capa de lluvias de 24 h hay una prueba independiente, la tabla de avisos
vigentes del SENAMHI. Si un aviso de lluvias rige desde ayer o antes y la capa responde vacía, se avisa
(`rain-layer-empty`). Las capas de quebradas, hidrológicos e incendios no tienen una tabla con qué compararse.

Las reglas nuevas se probaron contra todas las copias archivadas de 2026: dan los mismos 39 hallazgos ya conocidos y
ninguna falsa alarma.

## Lo que cambió en el observatorio por esta revisión

| Hallazgo | Riesgo | Arreglo |
|---|---|---|
| Un signo perdido solo en el mes nuevo (+3,98 → −3,98) pasaba sin aviso en 13 fuentes (simulador de deriva) | El sitio publicaría el contrario del dato | `step-beyond-record`: el salto del último mes frente al mayor de toda la serie; `recent-sign-flip`: un valor publicado que vuelve como su espejo |
| Meses finales rellenados con 0,00 se publicaban como datos | Un ICEN «neutro» inventado en plena alerta | `zero-fill`: dos o más 0,00 exactos al final se quitan, como el centinela |
| PSL y CPC dan Niño 3.4 distinto en octubre de 2026 | Un error de una fuente sin contraste | `nino34-products-disagree` con los archivos nuevos de CPC |
| Los lectores descartaban un ICEN > 6,0 °C y un Niño 1+2 mensual > 7,0 °C como «implausibles» | Con Niño 1+2 semanal en +6,4 °C, el pico del evento habría desaparecido y el sitio habría mostrado el mes anterior como «último» | Control en dos niveles: fuera del límite físico (−8 a +12 °C) se descarta; entre el récord y ese límite se **publica** y se avisa con `value-beyond-record` para comprobarlo con otra fuente |
| El esquema del informe técnico rechazaba un ICEN > 6,0 °C | Un ICEN temporal récord habría bloqueado toda la tabla de índices del informe | El ICEN usa el límite físico costero; ONI y RONI conservan el suyo |
| La perspectiva del comunicado N° 21 se publicó sin «hasta febrero de 2027» ni «luego fuerte» | Dato oficial omitido en silencio | Se lee «del mismo año», «de ese año» y «cambiar/pasar a»; un «hasta <mes>» que no se lee marca la perspectiva como no leída (aviso) |
| Dos informes «N° 20» | Cita ambigua | `informe-number-mismatch` y `numberUrl` |
| Las probabilidades del informe N° 21 se publicaban corridas un mes y el verano como agosto | Probabilidades oficiales equivocadas, sin aviso | Los meses salen del encabezado de la tabla; título distinto da `informe-probability-row`; «Verano» en cualquier mayúscula |
| Anomalías de alisios en base 1981–2010 rotuladas 1991–2020 | Hasta 1,1 m/s de error en la tarjeta de inicio | Se llevan a 1991–2020; `base-mismatch` comprueba la base de toda serie |
| La perspectiva costera del comunicado N° 22 no se leía y nada avisaba | La perspectiva más importante para el Perú omitida | Se lee «intensidad superior a otros eventos extraordinarios», «durante el próximo verano» y el cambio de la oración siguiente; el detector reconoce plurales |
| El titular de dos renglones salía partido | Resumen ilegible | Se juntan los renglones en mayúsculas del titular |
| Un ICEN récord se confirmaba a mano | Un error del IGP pasaría como récord | `icen-uncorroborated` frente a OISST |
| Un valor antiguo editado en la fuente (ICEN de noviembre de 1972) | Historia falsa publicada sin aviso | `history-point-changed`: más de 1,0 en un mes que no sea de los 3 últimos |
| Un renglón ilegible en medio de la serie | Un mes perdido sin aviso | El signo menos tipográfico se lee; `series-hole` |
| Año mal escrito hacia adelante o mes 13 | Un dato inventado publicado como el más reciente | `future-period` (más de 45 días adelante); un mes fuera de 1–12 detiene la lectura |
| Descarga cortada a mitad del último renglón | «3.» publicado como 3,0 | `cut-last-line`: se lee sin ese renglón |
| Trimestre mal escrito en ONI o RONI | Un mes perdido sin aviso | `unread-row` |
| Punto decimal corrido o TSM editada en la TSM semanal | Un valor plausible pero falso | `weekly-clim-break`: la climatología de la semana salta más de 0,7 °C |
| Capa de lluvias del GEOSINPAD vacía con un aviso vigente del SENAMHI | El mapa sin el aviso, y nada avisaba | `rain-layer-empty`: contraste con la tabla de avisos del SENAMHI |
