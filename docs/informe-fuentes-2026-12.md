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
- CENVUL: la última alerta vulcanológica publicada es del 1 jun 2026 (Sabancaya); los boletines siguen al día.
- PTWC: el último mensaje es la prueba mensual de comunicaciones del 1 dic 2026, que el lector reconoce como prueba.
- Capa de peligro de incendios (FWI) del SENAMHI en GEOSINPAD: vacía desde el 10 dic, coherente con la temporada de
  lluvias; las capas de lluvias, quebradas e hidrológica traen avisos del 14 dic.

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
