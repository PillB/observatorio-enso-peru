# Datos sobre El Niño del 24 de diciembre de 2026

Datos públicos reunidos a mano el 24 de diciembre de 2026 para la mitad externa del tablero: agua, ríos, vías, salud,
conflictos, precios y cultivos. **Es una foto: no se actualiza sola y no es un aviso oficial.** La muestra la
subpestaña pública `/tablero/#/publico/fen`, que lee la copia de `public/assets/tablero/fen-2026-12-24/`.

- `data/tablero/fen-2026-12-24/tablas/`: una tabla CSV por tema, con el `ubigeo` más fino que se puede afirmar (2, 4 o 6
  dígitos; léalo como texto).
- `tablas.json`: de cada tabla, su fuente, enlace, corte, hora de consulta, frecuencia y cautelas (`nota`).
- `externo-provisional.json`: las diez dimensiones externas del tablero con 52 indicadores calculados desde las tablas,
  `noCuadra` (las cifras que difieren entre fuentes) y `peligro` (las alertas de cada departamento).
  Lo escribe `python -m tools.tablero_fen`, junto con la copia del sitio; `--check` comprueba que están al día.

## Cómo leer los indicadores

- `estado`: `vigente`, `atrasado` (pasó de `maxDias` al consultarlo) o `sin_dato`, con su motivo. `maxDias` sale de la
  frecuencia que declara cada fuente, no de una medición de sus retrasos.
- `rango`: 0 a 3, la escala de `python/enso/severity.py`. Solo lo llevan los ríos que pasaron el
  umbral naranja o rojo de la ANA, que no publica umbral amarillo: por debajo queda en `null`, no en 0. Las
  escalas de MIDAGRI y CENEPRED no tienen equivalencia acordada: su nivel queda en `nivelFuente` y `rango` en `null`.
- En la subpestaña, el estado se vuelve a calcular con `maxDias` y la fecha del día en que se mira: pasado el plazo, el dato
  sale «Atrasado» aunque aquí diga `vigente`.
- `metodo`: `oficial`, `cálculo propio` o `titulares` (solo prensa).

El formato es **provisional** (`tablero-externo/0-provisional`). El contrato `tablero-externo/1` está en la rama
`claude/project-thread-3dg271`; al llegar a `main`, hay que convertir el documento y validarlo contra él. En el
contrato va un indicador por ámbito: `dengue-departamento`, por ejemplo, se separa.

## La vista única

`#/publico/fen` muestra las diez dimensiones a la vez, con el mapa y lo que no cuadra, sin desplazarse en 1366×768 y en
1920×1080. En el teléfono se apila. El detalle de cada tema, las tablas y la lista de fuentes están a un toque.

- `corto` es el nombre de la fila en esa vista. Un indicador sin `corto` solo sale en su tema.
- `porDepartamento` lleva la fila al mapa; `puntos` agrega círculos en el **centro** del distrito o la provincia, no en el
  lugar exacto. `sentido: baja` y `tope` marcan los indicadores donde lo grave es lo bajo (embalses, siembras).
- Al elegir un departamento, cada fila dice lo de ese departamento, o por qué no puede: «sin dato» (se sabe que falta),
  «sin registros» (nada entra en ese conteo), «solo país» u «otro lugar». Ninguna de las cuatro es un cero.
- `decide` dice para qué decisión sirve una cifra. Es una pregunta que el dato ayuda a responder, no una recomendación
  oficial. Hoy lo tienen los de alimentos y precios.
- Junto al departamento que va primero en un tema se nombran los que no tienen dato: sin eso parecería primero entre todos.
- No hay un puntaje que resuma los temas: juntar escalas sin equivalencia acordada diría algo que ninguna fuente dice.

Sin mapa, porque su fuente no los da por departamento: alza de los alimentos, papa en Lima, canasta, producción agrícola de
2026, hectáreas perdidas, embalses del país, fallecidos por dengue y pronóstico del ENFEN.

## Prioridad por alertas

`peligro` cuenta, departamento por departamento, cuántas de 15 alertas se cumplen a la vez. La vista abre con ese mapa, y
`#/publico/fen/prioridad` da el orden completo, cuáles son y su regla. Lo calcula `python/tools/tablero_fen_peligro.py`.

- **No es un índice de gravedad.** Cada alerta es una condición que se cumple o no, y todas valen uno. El orden es por número de
  alertas; en un empate va antes quien tiene más de producción.
- **Los umbrales propios** son dos: embalse por debajo del 50 % y siembra al menos 10 % bajo su promedio de cinco campañas. El
  dengue, la pobreza y la inflación se comparan con la cifra del país; lo demás es lo que publica cada fuente.
- **Dengue por habitante**, no por casos: por casos ganaría siempre el departamento más poblado. Usa la población de 2020 de
  `data/historico/ref/distritos.csv` y el corte del 12 de diciembre, el último con los 25 departamentos.
- **Lo que no se sabe no cuenta como alerta ni como calma**: queda en `sinDato`, a la vista. El Callao tiene cuatro.
- **Fuentes parciales** (`parcial`): fallecidos, cultivos dañados, protestas y parte de los cortes de agua salen de prensa o de unas pocas
  emergencias. Ahí, no aparecer no prueba que no pase; la página y el mapa lo dicen.
- **Cortes de agua:** cuentan los imprevistos en curso del registro de Sunass y los reportados. Los programados no (Moquegua).
- Un mismo hecho puede sumar varias veces: el huaico de San Gabán le da a Puno varias alertas.
- Un departamento grande suma con más facilidad, porque basta un distrito o una vía para que la alerta cuente.

## Tablas

| Tabla | Contenido | Filas | Fuente | Corte |
|---|---|---|---|---|
| `cortes_sunass` | Cortes de agua potable iniciados desde el 1 de diciembre y programados | 1084 | [Sunass, registro de interrupciones](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html) | 2026-12-24 |
| `situacion_agua` | Situación del servicio por localidad, según Sunass, empresas y prensa | 42 | varias, en cada fila | 2026-12-24 |
| `deficit_hidrico_distritos` | Distritos en emergencia por déficit hídrico | 904 | [PCM, DS 158-2026-PCM](https://cdn.www.gob.pe/uploads/document/file/11170873/8967277-1-ds-n-158-2026-pcm.pdf) | 2026-12-14 |
| `rios` | Nivel y caudal por estación, con sus umbrales | 126 | [ANA, SNIRH](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PRIOS) | 2026-12-24 |
| `embalses` | Agua almacenada en embalses | 21 | [ANA, SNIRH](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PEMBALSES) | 2026-12-24 |
| `emergencias_ana` | Emergencias hídricas registradas del 6 al 21 de diciembre | 11 | [ANA, SNIRH](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PEMERGENCIAS) | 2026-12-21 |
| `riesgo_lluvias` | Distritos en riesgo muy alto por lluvias del 24 al 26 de diciembre | 15 | [CENEPRED e INDECI](https://www.gob.pe/institucion/indeci/noticias/1491890-565-distritos-de-la-costa-norte-y-sierra-en-riesgo-por-precipitaciones) | 2026-12-24 |
| `vias` | Vías nacionales con tránsito interrumpido o restringido | 126 | [MTC, COES, reporte N.° 056-2026 (mañana)](https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos) | 2026-12-24 |
| `dengue_nacional` | Dengue en el país, acumulado de 2026 | 1 | [CDC-MINSA, citado por La República](https://larepublica.pe/sociedad/2026/12/24/peru-registra-mas-de-196000-casos-de-dengue-y-393-fallecidos-en-medio-de-la-emergencia-sanitaria-2050968) | 2026-12-24 |
| `dengue_departamento` | Dengue por departamento, acumulado a la semana epidemiológica 49 | 25 | [CDC-MINSA, sala situacional](https://www.dge.gob.pe/sala-situacional-dengue) | 2026-12-12 |
| `dengue_provincia_piura` | Dengue por provincia en Piura, semana epidemiológica 49 | 8 | [DIRESA Piura](https://www.gob.pe/institucion/regionpiura-diresa/informes-publicaciones/8957424-sala-situacional-s-e-n-049-2026-epidemiologia) | 2026-12-16 |
| `dengue_distrito` | Dengue por distrito en Lambayeque y Tumbes | 51 | GERESA Lambayeque y DIRESA Tumbes | 2026-12-19 |
| `impacto_lluvias` | Fallecidos y desaparecidos por emergencias de diciembre | 3 | varias, en cada fila | 2026-12-22 |
| `regiones` | Conflictos, pobreza, inseguridad alimentaria y emergencias por departamento | 26 | [Defensoría (reporte 272), INEI 2025 y PCM](https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html) | 2026-10-31 |
| `conflictos_agua` | Conflictos y protestas relacionados con el agua o El Niño | 35 | [Defensoría (reporte 272) y prensa de diciembre](https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html) | 2026-10-31 |
| `antecedentes_saqueos` | Antecedentes de saqueos y violencia por agua y comida, 1975 a 2026 | 81 | varias, en cada fila | 2026-12-20 |
| `ipc_ciudades` | Inflación en 26 ciudades, noviembre | 27 | [INEI, Informe de Precios N.° 12](https://www.gob.pe/institucion/inei/informes-publicaciones/8883430-informe-de-precios-n-12-diciembre-2026-variacion-de-los-indicadores-de-precios-de-la-economia) | 2026-11-30 |
| `ipc_lima` | Índice de precios al consumidor de Lima, noviembre de 2025 a noviembre de 2026 | 13 | [BCRP, serie PN38705PM](https://estadisticas.bcrp.gob.pe/estadisticas/series/api/PN38705PM/json/2025-11/2026-11) | 2026-11-30 |
| `canasta` | Canasta básica mensual por persona, 2025 | 8 | [INEI, pobreza monetaria 2016-2025](https://www.gob.pe/institucion/inei/informes-publicaciones/8088591-peru-evolucion-de-la-pobreza-monetaria-2016-2025) | 2025-12-31 |
| `precios_mayoristas_dia` | Precios mayoristas en Lima, 10 al 23 de diciembre | 149 | [MIDAGRI, boletín de abastecimiento](https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736-boletin-de-abastecimiento-y-precios-mayoristas-en-el-mercado-mayorista-de-lima-gmml-y-mercado-de-frutas-n-2-mm-n-2-diciembre-2026) | 2026-12-23 |
| `precios_mayoristas_mes` | Precio medio mensual de papa, zanahoria, camote y yuca en Lima | 24 | [MIDAGRI, SISAP](http://sistemas.midagri.gob.pe/sisap/portal2/mayorista/) | 2026-12-24 |
| `riesgo_cultivos` | Riesgo por cultivo y zona | 27 | [MIDAGRI, Alerta Agropecuaria N.° 5](https://www.gob.pe/institucion/midagri/informes-publicaciones/8748807) | 2026-12-16 |
| `siembras` | Hectáreas sembradas en agosto y setiembre | 26 | [MIDAGRI, El Agro en Cifras](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) | 2026-09-30 |
| `urea` | Precio minorista de la urea por provincia, setiembre | 92 | [MIDAGRI, Insumos y Servicios](https://www.gob.pe/institucion/midagri/informes-publicaciones/7801529-boletin-mensual-insumos-y-servicios-agropecuarios-2026) | 2026-09-30 |
| `danos_agricolas` | Hectáreas dañadas, según quién lo dice | 4 | varias, en cada fila | 2026-12-23 |
| `caidas_previstas` | Caídas de producción previstas | 9 | varias, en cada fila | 2026-12-18 |
| `produccion_2025` | Cinco primeros departamentos de 12 cultivos, 2025 | 60 | [MIDAGRI, El Agro en Cifras, diciembre de 2025, cuadro C.18](https://www.gob.pe/institucion/midagri/informes-publicaciones/6573082-boletin-estadistico-mensual-el-agro-en-cifras-2025) | 2025-12-31 |
| `cifras_sueltas` | Cifras sueltas de comunicados, informes y prensa | 13 | varias, en cada fila | 2026-12-24 |
| `fuentes` | Fuentes evaluadas y si respondieron el 24 de diciembre | 52 | elaboración propia | 2026-12-24 |

## Cautelas

- **Cortes de agua.** El registro de Sunass da la hora de retorno que anuncia la empresa; no confirma que el agua
  volvió. Los cortes largos de Piura y Talara no figuran abiertos ahí: `agua-cortes` deja en `null` los departamentos
  con un corte que el registro no muestra, y `agua-cortes-reportados` los cuenta desde `situacion_agua`. No se suman.
- **Lo que no se suma.** Hectáreas dañadas de distintos emisores, `afectados` de `situacion_agua` y las filas de Lima
  Metropolitana y Lima Provincias en emergencias por lluvias.
- **Salud.** Los conteos de 1 a 4 se dejan vacíos, con `suprimido` en `si`.
- **Víctimas de las lluvias.** `impacto_lluvias` reúne tres emergencias (San Gabán, Ascensión y Piura) desde prensa que cita a
  Indeci y a los gobiernos regionales. No es el total del país. En San Gabán, Indeci daba 61 fallecidos y la Fiscalía, 64.
- **Emergencias por lluvias en Lima.** Los 161 distritos de `regiones` se repiten en Lima Metropolitana y Lima Provincias: sumar la
  columna da 1541, no 1380.
- **Servicio reducido.** `agua-reducido` cuenta solo las localidades con dato de los últimos 7 días (7 de 17). Un departamento que
  solo tiene datos más viejos queda en `null`.
- **Fallecidos por dengue.** El Minsa da 431. La República da dos cifras de Sinadef, las actas de defunción: 621 en
  el titular y hasta 743 en el texto, con más criterios de búsqueda. No se comparan directamente con la del Minsa.
- **Embalses.** Unos informan el porcentaje sobre su capacidad útil y otros sobre la total: no se comparan entre sí. El conteo
  de los que están bajo la mitad dice cuántos hay de cada clase. El dato de Poechos coincide con el del SENAMHI.
- **Antecedentes de saqueos.** Es una base de prensa, no un censo.

## Alimentos y precios

La vista muestra nueve cifras elegidas para decidir; el resto queda en «Más datos», dentro del tema.

- **Producción expuesta** (`arroz-expuesto`, `limon-expuesto`): suma lo que produjo en 2025 cada departamento de las zonas que
  nombra la alerta del MIDAGRI. El nivel de la alerta es el del producto en el país; por departamento, solo da el del arroz. No es producción perdida. Es un mínimo, porque el cuadro solo trae los cinco primeros de cada cultivo, y a la vez
  cuenta el departamento entero aunque la alerta nombre solo unos valles.
- **`contraste`** es lo que dice otra fuente en contra, a la vista junto a la cifra: el MIDAGRI descarta escasez.
- **`gasto-familia`:** canasta de alimentos de 2025 por el alza en 12 meses. No hay canasta oficial de 2026.
- **`hogares-golpeados`:** cuenta dos condiciones (pobreza e inflación mayores que las del país). No es un puntaje.
- **`vias-alimentos`:** la vía interrumpida está en el departamento que más produce; no se sabe si es la que usa ese alimento.
- **`alimentos`** en el documento es la tabla «Alimento por alimento». El precio del arroz es el del superior en saco de 49 kg,
  del boletín diario de arroz. Faltan las existencias, las importaciones y los precios fuera de Lima.

## Qué falta

- El total nacional de fallecidos, damnificados y afectados: el portal del INDECI no respondió.
- Las quebradas activas no se copiaron aquí, porque el observatorio ya las lee. Del ENFEN hay una fila con su comunicado 22.
- El cambio desde ayer: es una sola foto. Donde la fuente trae un valor anterior, la fila lo dice.
- Conflictos de noviembre: la Defensoría no había publicado el reporte.
- La lectura automática de estas fuentes. Los ríos y embalses de la ANA solo abrieron desde el Perú.
