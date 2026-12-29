# Metodología e indicadores

El observatorio no recalcula los índices oficiales: publica los valores
que difunden las instituciones, con su categoría y su antigüedad. De los
indicadores del Pacífico solo calcula tres cosas propias, documentadas aquí:
el SOI en escala Troup (§5), la profundidad de la termoclina con GODAS (§7b) y
la señal del equipo GRD (§8).

La pestaña Metodología del sitio lista **todas las fuentes** (índices, avisos,
noticias, documentos, escenarios, Memoria, cartografía, validación y
estudios), con su uso, su estado y sus condiciones; se descarga en
`data/csv/catalogo-fuentes.csv`
([cómo se arma](catalogo-fuentes.md#la-lista-que-se-muestra-en-el-sitio)). El método
del Boletín está en [boletin](boletin.md); el de los niveles de los avisos, en
[niveles-de-aviso](niveles-de-aviso.md); el de Mi zona, en [mi-zona](mi-zona.md).

## 1. Estado oficial

| Sistema | Fuente | Cuándo se actualiza |
|---|---|---|
| ENFEN (Perú) | Comunicado oficial más reciente (PDF) | Normalmente cada dos semanas; con más frecuencia durante un evento |
| NOAA (EE. UU.) | ENSO Diagnostic Discussion del CPC | Segundo jueves de cada mes |

El estado del ENFEN se lee del propio comunicado (tipo de alerta, número
y fecha) y la fecha del siguiente se toma del texto. Si se publica un
comunicado nuevo que no se pudo leer, o si pasa la fecha prevista del
siguiente, el estado se marca vencido. El de NOAA se marca vencido tres
días después del segundo jueves esperado.

## 2. ICEN (Índice Costero El Niño)

- **Qué es:** media corrida de tres meses de la anomalía de TSM en la
  región Niño 1+2 (0°–10°S, 90°–80°O), calculada por el ENFEN con
  ERSSTv5.
- **Climatología:** periodos de 30 años que se actualizan cada cinco
  años; la vigente es 1991–2020.
- **Fuente:** `met.igp.gob.pe/datos/ICEN.txt` (IGP, miembro del ENFEN). Si el
  informe técnico del ENFEN ya trae el ICEN oficial de un mes que ese archivo
  todavía no, el sitio lo muestra aparte, con la página y la cita del informe
  (`latest.informeOfficial`, incidencia `icen-from-informe`). No entra a la serie,
  y no se publica si se aparta demasiado del último mes o de Niño 1+2 OISST
  (`informe-icen-implausible`).
- **Magnitudes** (Nota Técnica ENFEN 01-2024, vigente desde diciembre de
  2024), en °C:

| Categoría | Rango |
|---|---|
| Fría fuerte | < −1,3 |
| Fría moderada | −1,3 a < −1,1 |
| Fría débil | −1,1 a < −0,7 |
| Neutra | −0,7 a +0,5 |
| Cálida débil | > +0,5 a +1,3 |
| Cálida moderada | > +1,3 a +2,1 |
| Cálida fuerte | > +2,1 a +3,5 |
| Cálida extraordinaria | > +3,5 |

La tabla vive en `config/threshold-policies/enfen-icen-2024.yaml` y una
prueba verifica que el código la aplique igual.

**Eventos:** un evento El Niño (o La Niña) costero requiere al menos tres
meses consecutivos en condición cálida (o fría). Su magnitud es la máxima
alcanzada. El observatorio reconstruye la lista desde la serie publicada;
la prueba de backtesting confirma que coincide con el registro oficial
(1982–83 y 1997–98 extraordinarios, 2015–16 fuerte, 2017 moderado,
2023–24 fuerte).

## 3. Temperatura del mar por región

| Serie | Producto | Uso |
|---|---|---|
| Semanal Niño 1+2, 3, 3.4 y 4 | NOAA OISST v2.1, base 1991–2020 | Lo más reciente disponible (días de retraso); alimenta el mapa |
| Mensual por región | OISST v2.1 | Seguimiento mensual de las cuatro regiones y señal GRD |
| Mensual Niño 1+2 y 3.4 | NOAA ERSSTv6 (PSL), llevada de la base 1981–2010 a 1991–2020 | Serie larga desde 1950, la reconstrucción que NOAA usa para el RONI |

NOAA dejó de actualizar ERSSTv5 en 2026 (el último mes disponible es
junio). El cambio de base se hace restando, para cada mes del año, la
media de 1991–2020; frente a ERSSTv5 la diferencia media es de 0,2 °C en
Niño 1+2 y 0,14 °C en Niño 3.4. Si en un mes reciente el Niño 3.4 de PSL no
cuadra con el de CPC (`detrend.nino34`), se publica el de CPC, porque con él
calcula CPC el ONI y el RONI (`Builder._follow_cpc`, incidencia
`nino34-products-disagree`).

**Color de las tarjetas.** Niño 1+2 (OISST y ERSSTv6, mensual y semanal) se colorea
con el rango neutro del ENFEN y de la tabla GRD, [−0,7; +0,5] °C
(`signals.coastal_tone`): una anomalía de −0,6 °C es neutra en la costa. Niño
3, 3.4 y 4 y el contenido de calor usan el ±0,5 °C simétrico de NOAA. Es solo
el color: una anomalía mensual o semanal no es el ICEN y no recibe categoría.

**Por qué no hay un «ICEN estimado»:** una media de tres meses de
ERSSTv6 difiere del ICEN oficial hasta 0,7 °C (en agosto de 2026, 3,28
frente a 3,98) y coincide en la categoría solo el 71 % de los meses desde
1991. Mostrarlo confundiría la magnitud del evento, así que solo se
publica el ICEN oficial.

## 4. RONI y ONI

- **RONI** (Índice Oceánico Relativo de El Niño): índice oficial de NOAA
  desde el 1 de febrero de 2026. Es la anomalía de Niño 3.4 menos la
  anomalía media de los trópicos, reescalada; corrige la tendencia del
  calentamiento global.
- **Base:** el RONI usa una base fija 1991–2020 (página del RONI de CPC); el
  ONI, bases de 30 años centradas que se renuevan cada 5 años, así que su
  valor de 1950 no es una anomalía frente a 1991–2020. En 2026 CPC agregó la
  base 1996–2025: en `oni.ascii.txt` la climatología implícita (TOTAL − ANOM)
  de 2011 en adelante es la media 1996–2025 (JFM 26,78 °C; con 1991–2020 sería
  26,90). El ICEN del IGP sigue cuadrando con ERSSTv5 y 1991–2020 (diferencias
  ≤ 0,08 °C en 2021–2026). Cada serie publica su
  base en `climatology`. CPC advierte que los dos últimos meses del RONI pueden
  revisarse (filtro de alta frecuencia sobre ERSSTv6); la tarjeta lo dice.
- **ONI:** índice tradicional, se muestra solo como referencia.
- Umbral de condición El Niño o La Niña: ±0,5 °C en la media trimestral.
  NOAA declara un episodio cuando la condición persiste y la atmósfera
  responde; el observatorio muestra el estado que NOAA declara, no lo
  deduce.

## 5. Índice de Oscilación del Sur (SOI)

- Se publica el **SOI de NOAA/CPC** (estandarizado) y un **SOI en escala
  Troup** (×10), que es el que usa la tabla del equipo GRD.
- Troup se calcula con las presiones de Tahití y Darwin del CPC:
  `SOI = 10 × (ΔP − media mensual) / desviación mensual`, con
  `ΔP = Tahití − Darwin` y base 1951–1992 (el periodo común más largo en
  los archivos del CPC; BoM usa 1933–1992).
- Validación: frente a 64 meses del SOI mensual archivado de BoM, la
  diferencia media absoluta es 0,70 y la fase (±7) coincide en 62 (2008-04 y
  2012-04 caen a uno y otro lado del corte, con 3,1 y 1,0 de diferencia). La tabla del
  equipo GRD no dice qué SOI usar; el mensual en escala Troup es una elección
  del observatorio, pendiente de confirmación.
- Negativo sostenido (< −7) acompaña a El Niño; positivo (> +7), a La Niña.

## 6. Vientos alisios

Índices del CPC a 850 hPa en el Pacífico occidental, central y oriental.
El signo sigue la convención del CPC: **positivo = viento del este**,
la dirección de los alisios (si son más débiles que lo normal lo dice la
anomalía, no el signo); negativo = viento del oeste, típico del inicio o
refuerzo de El Niño.

CPC publica las anomalías de estos índices en base 1981–2010, aunque el resto del sitio usa 1991–2020: se llevan a
1991–2020 restando, para cada mes del año, su media en ese periodo (`cpc.rebase_anomalies`), para que «normal» quiera
decir lo mismo en todas las series. Antes de publicar se comprueba que cada serie de base fija promedie cero en su
base declarada (`drift.base_offsets`, incidencia `base-mismatch`): así se encontró el desfase. Desde marzo de 2026
NOAA calcula estos vientos con el reanálisis CORe, que reemplazó al CDAS/R1; CPC no anotó el cambio, y la serie
empalma R1 hasta febrero de 2026 con CORe después (puede haber un pequeño salto; la ficha de cada serie lo dice).

## 7. Contenido de calor del océano

Índice del CPC (GODAS): anomalía de la temperatura media de los 300 m
superiores en tres franjas ecuatoriales (130°E–80°O, 160°E–80°O y
180°–100°O), base 1981–2010. Un aumento suele anticipar el calentamiento
en superficie.

## 7b. Profundidad de la termoclina (isoterma de 20 °C, D20)

Ninguna institución publica una serie de D20 por región lista para usar
(se revisaron NOAA/CPC, NOAA/PMEL, PSL, IRI, Copernicus Marine, Argo,
ENFEN, IMARPE e IGP; ver el catálogo de fuentes). El observatorio la
calcula con los datos de los que derivan los mapas de D20 de NOAA/CPC:

1. **Dato:** archivo mensual de GODAS en
   `ftp.cpc.ncep.noaa.gov/godas/monthly/godas.M.AAAAMM.grb` (NCEP, dominio
   público). Se pide por rango HTTP solo la temperatura potencial de 5 a
   303 m (≈6 MB por mes). CPC publica cada mes unas dos semanas después
   de terminado (setiembre de 2026 salió el 16 de octubre).
2. **D20 en cada punto de grilla (1° × 1/3°):** profundidad del primer
   cruce de 20 °C desde la superficie, interpolando entre niveles. Si el
   agua ya está bajo 20 °C a 5 m (la isoterma aflora, como en el
   afloramiento costero en invierno), D20 = 0 m. La fracción de puntos
   que afloran se guarda con cada mes.
3. **Región:** promedio de área (peso cos(lat)) de los puntos de mar en
   Niño 1+2 (0°–10°S, 90°–80°O) para el «Niño Costero» y en Niño 3.4
   (5°N–5°S, 170°–120°O) para el «Niño Global». Como referencia, sin
   color, también la franja 5°N–5°S, 180°–100°O del índice subsuperficial
   de CPC.
4. **Anomalía:** D20 regional del mes menos la media 1991–2020 de ese mes,
   calculada con el mismo código (`python/enso/data/godas-d20.json`,
   generado por `python -m tools.godas_d20_climatology`). Positiva =
   termoclina más profunda.

**Validación.** El decodificador GRIB reproduce exactamente los valores
de ecCodes (2000 puntos al azar, diferencia 0). El D20 de GODAS de
setiembre de 2026 frente a la media mensual de las boyas TAO del ecuador
(PMEL, `pmelTaoDyIso`): 165°E 149,8 / 149,8 m; 180° 148,8 / 153,5 m;
140°O 163,7 / 163,8 m; 125°O 149,7 / 153,1 m; 110°O 142,4 / 132,9 m;
95°O 115,9 / 120,4 m (GODAS / TAO). Fue una comparación única: el
`robots.txt` del ERDDAP de NOAA prohíbe pedir CSV, así que no se repite
de forma automática. Es un solo mes y seis puntos del ecuador: ninguna boya
cae en Niño 1+2 (la más oriental está en 95°O), así que esta comparación no
dice nada del valor que se muestra frente al Perú. La anomalía de D20 en 180°–100°O
tiene una correlación de 0,93 con el índice de contenido de calor que
publica CPC para la misma franja (561 meses, 1980–2026). La serie reproduce los eventos
conocidos: +93 m en Niño 1+2 en diciembre de 1997 y −38 m en Niño 3.4 en
junio de 1998, al pasar a La Niña.

**Límites.** GODAS es un análisis (modelo más observaciones): frente a la
costa peruana hay pocas mediciones que asimilar (las boyas TAO terminan
en 95°O y los flotadores Argo casi no entran a la plataforma), así que el
valor de Niño 1+2 es una estimación regional, no una medición costera.
IMARPE describe la termoclina costera con la isoterma de 15 °C en sus
secciones (Paita, Chicama, Callao); esas mediciones no se publican como
serie y no son comparables con D20 (en los informes técnicos del ENFEN de
2024 a 2026 la profundidad de la isoterma de 15 °C sale solo en figuras,
no en el texto). Lo que sí escriben se muestra aparte,
debajo del gráfico de D20 («Termoclina frente a Paita y Chicama»): del
informe técnico del ENFEN, el estado de la termoclina costera frente a su
climatología y la anomalía subsuperficial más intensa; del boletín
semanal del IMARPE (BS-OBP, leído de su repositorio), la anomalía que el
resumen atribuye a Paita y Chicama, con la capa y la plataforma. Cada
valor lleva la cita y el enlace al documento, y no se le aplican los
umbrales de D20 (ver catálogo de fuentes). La tabla GRD no dice qué producto ni
qué región usar: Niño 1+2 y Niño 3.4 de GODAS son una elección del
observatorio, pendiente de confirmación del equipo GRD (ver
`observatory_application` en la política).

## 8. Señal del equipo GRD

Es una interpretación operativa basada en la tabla que entregó el equipo
de gestión del riesgo (imagen original y su SHA-256 en
`config/threshold-policies/`). **No es** el sistema oficial de alertas
del ENFEN ni el de NOAA, y el sitio lo dice junto a la señal.

| Indicador | Dato usado | Normal | Amarillo | Rojo |
|---|---|---|---|---|
| TSM costera | Anomalía mensual Niño 1+2 | −0,7 a +0,5 °C | +1,3 a +2,0 °C | > +2,1 °C |
| TSM de cuenca | Anomalía mensual Niño 3.4 | −0,5 a +0,5 °C | > +1,0 a +1,5 °C | > +1,5 °C |
| Vientos (costero y global) | Índice CPC 850 hPa oriental (135°O–120°O) y central (175°O–140°O) | Del este (sin aplicar) | — | Del oeste (sin aplicar) |
| Termoclina | Anomalía mensual de D20 de GODAS en Niño 1+2 y Niño 3.4 (§7b) | −20 a +20 m | 30 a 50 m | > 50 m |
| SOI | Troup | −7 a +7 | — | < −7 |

Reglas:

- Un valor que cae en un hueco de la tabla (por ejemplo +1,0 °C en la TSM
  costera) queda **sin clasificar** y se explica por qué; nunca se pinta
  de verde.
- Un dato vencido o ausente no recibe color.
- **Los vientos se muestran sin color.** La política pide no automatizar esa
  regla hasta que el equipo GRD confirme región, nivel de presión, valor
  observado o anomalía, duración, cobertura, magnitud mínima y convención de
  signo. Los siete puntos están en `winds.confirmed` de la política y el
  pipeline los lee: solo pinta con `automated: true` y cada punto confirmado con
  el valor que el código sabe aplicar (`WIND_APPLIED`); si el equipo confirma
  otro, la fila sigue sin color hasta que cambie el código. El índice oriental termina
  en 120°O, a más de 4000 km del Perú, y un viento del este puede ser mucho más
  débil que lo normal: pintarlo de verde diría «normal» sin saberlo.
- La señal se calcula solo en el pipeline (`signals.py`); el navegador la
  muestra tal cual.

## 9. Frescura

Cada serie tiene una antigüedad máxima aceptable de su último dato,
contada en días desde el **último día** del periodo observado (el mes, o
el trimestre móvil por su mes central; la fecha exacta en el semanal):

| Serie | Límite | Por qué |
|---|---|---|
| OISST semanal (Niño 1+2, 3, 3.4 y 4) | 16 días | Sale cada semana con unos días de retraso |
| Mensuales: OISST y ERSSTv6 por región, SOI (NOAA y escala Troup), alisios de 850 hPa, contenido de calor, D20 de GODAS | 50 días | El mes sale a inicios del siguiente |
| RONI y ONI | 80 días | Trimestre móvil: el mes central espera al mes siguiente |
| ICEN | 110 días | Media de 3 meses centrada: el ENFEN lo publica cuando tiene el mes siguiente, a veces con semanas de retraso |

Pasado ese límite el valor se marca vencido (`stale`), no recibe color en
la señal GRD (§8) y se registra una incidencia `stale-<serie>` (en el
semanal, `stale-weekly`). Los límites están en `python/enso/observatory.py`
(`slo_days` de cada serie).

## 10. Memoria de desastres

La pestaña «Memoria de desastres» tiene su propio método, en
[`memoria-desastres.md`](memoria-desastres.md): un catálogo de desastres de
origen climático desde 1559, ubicado por distrito y con su fuente; las
reglas de calidad; los indicadores por área (años con daños con intervalo
de Wilson, periodo de retorno y probabilidad en 5 años con su intervalo,
razón de El Niño con intervalo cuasi-Poisson y dosis-respuesta por grado
del ICEN); la validación fuera de muestra con las emergencias de 2016 a
2025, y cómo usar e interpretar cada cifra. Las temporadas con Niño costero
se definen con el ICEN del ENFEN (media de enero a marzo mayor que
+0,5 °C), el mismo índice que usa el resto del observatorio.
