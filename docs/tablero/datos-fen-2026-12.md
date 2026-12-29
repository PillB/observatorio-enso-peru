# Datos sobre El Niño del 24 de diciembre de 2026

Datos públicos reunidos a mano el 24 de diciembre de 2026 para la mitad externa del tablero: agua, ríos, vías, salud,
conflictos, precios y cultivos. **Es una foto: no se actualiza sola, no se muestra en el sitio y no es un aviso
oficial.**

- `data/tablero/fen-2026-12-24/tablas/`: una tabla CSV por tema, con el `ubigeo` más fino que se puede afirmar (2, 4 o 6
  dígitos; léalo como texto).
- `tablas.json`: de cada tabla, su fuente, enlace, corte, hora de consulta, frecuencia y cautelas (`nota`).
- `externo-provisional.json`: las diez dimensiones externas del tablero con 13 indicadores calculados desde las tablas.
  Lo escribe `python -m tools.tablero_fen`; `--check` comprueba que está al día.

## Cómo leer los indicadores

- `estado`: `vigente`, `atrasado` (pasó de `maxDias` al consultarlo) o `sin_dato`, con su motivo. `maxDias` sale de la
  frecuencia que declara cada fuente, no de una medición de sus retrasos.
- `rango`: 0 a 3, la escala de `python/enso/severity.py`. Solo lo llevan los ríos que pasaron el
  umbral naranja o rojo de la ANA, que no publica umbral amarillo: por debajo queda en `null`, no en 0. Las
  escalas de MIDAGRI y CENEPRED no tienen equivalencia acordada: su nivel queda en `nivelFuente` y `rango` en `null`.
- `metodo`: `oficial`, `cálculo propio` o `titulares` (solo prensa).

El formato es **provisional** (`tablero-externo/0-provisional`) y no es el del [contrato](contrato/externo.schema.json)
`tablero-externo/1`, que lleva un indicador por ámbito: `dengue-departamento`, por ejemplo, iría separado. El documento no
se convirtió: por ser una foto, no se conecta a la pantalla, que muestra lo que lee el robot ([externo](externo.md)).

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
| `dengue_nacional` | Dengue en el país, acumulado de 2026 | 1 | [CDC-MINSA, citado por La República](https://larepublica.pe/sociedad/2026/12/24/peru-registra-mas-de-196000-casos-de-dengue-y-393-fallecidos-en-medio-de-la-emergencia-sanitaria-2050968) | 2026-12-23 |
| `dengue_departamento` | Dengue por departamento, acumulado a la semana epidemiológica 49 | 25 | [CDC-MINSA, sala situacional](https://www.dge.gob.pe/sala-situacional-dengue) | 2026-12-12 |
| `dengue_provincia_piura` | Dengue por provincia en Piura, semana epidemiológica 49 | 8 | [DIRESA Piura](https://www.gob.pe/institucion/regionpiura-diresa/informes-publicaciones/8957424-sala-situacional-s-e-n-049-2026-epidemiologia) | 2026-12-16 |
| `dengue_distrito` | Dengue por distrito en Lambayeque y Tumbes | 49 | GERESA Lambayeque y DIRESA Tumbes | 2026-12-19 |
| `regiones` | Conflictos, pobreza, inseguridad alimentaria y emergencias por departamento | 26 | [Defensoría (reporte 272), INEI 2025 y PCM](https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html) | 2026-10-31 |
| `conflictos_agua` | Conflictos y protestas relacionados con el agua o El Niño | 35 | [Defensoría (reporte 272) y prensa de diciembre](https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html) | 2026-10-31 |
| `antecedentes_saqueos` | Antecedentes de saqueos y violencia por agua y comida, 1975 a 2026 | 81 | varias, en cada fila | 2026-12-20 |
| `ipc_ciudades` | Inflación en 26 ciudades, noviembre | 27 | [INEI, Informe de Precios N.° 12](https://www.gob.pe/institucion/inei/informes-publicaciones/8883430-informe-de-precios-n-12-diciembre-2026-variacion-de-los-indicadores-de-precios-de-la-economia) | 2026-11-30 |
| `canasta` | Canasta básica mensual por persona, 2025 | 8 | [INEI, pobreza monetaria 2016-2025](https://www.gob.pe/institucion/inei/informes-publicaciones/8088591-peru-evolucion-de-la-pobreza-monetaria-2016-2025) | 2025-12-31 |
| `precios_mayoristas_dia` | Precios mayoristas en Lima, 10 al 23 de diciembre | 148 | [MIDAGRI, boletín de abastecimiento](https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736-boletin-de-abastecimiento-y-precios-mayoristas-en-el-mercado-mayorista-de-lima-gmml-y-mercado-de-frutas-n-2-mm-n-2-diciembre-2026) | 2026-12-23 |
| `precios_mayoristas_mes` | Precio medio mensual de papa, zanahoria, camote y yuca en Lima | 24 | [MIDAGRI, SISAP](http://sistemas.midagri.gob.pe/sisap/portal2/mayorista/) | 2026-12-24 |
| `riesgo_cultivos` | Riesgo por cultivo y zona | 27 | [MIDAGRI, Alerta Agropecuaria N.° 5](https://www.gob.pe/institucion/midagri/informes-publicaciones/8748807) | 2026-12-16 |
| `siembras` | Hectáreas sembradas en agosto y setiembre | 26 | [MIDAGRI, El Agro en Cifras](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) | 2026-09-30 |
| `urea` | Precio minorista de la urea por provincia, setiembre | 92 | [MIDAGRI, Insumos y Servicios](https://www.gob.pe/institucion/midagri/informes-publicaciones/7801529-boletin-mensual-insumos-y-servicios-agropecuarios-2026) | 2026-09-30 |
| `danos_agricolas` | Hectáreas dañadas, según quién lo dice | 4 | varias, en cada fila | 2026-12-23 |
| `caidas_previstas` | Caídas de producción previstas | 9 | varias, en cada fila | 2026-12-18 |
| `produccion_2025` | Cinco primeros departamentos de 12 cultivos, 2025 | 60 | [MIDAGRI, El Agro en Cifras, cuadro C.18](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) | 2025-12-31 |
| `fuentes` | Fuentes evaluadas y si respondieron el 24 de diciembre | 53 | elaboración propia | 2026-12-24 |

## Cautelas

- **Cortes de agua.** El registro de Sunass da la hora de retorno que anuncia la empresa; no confirma que el agua
  volvió. Los cortes largos de Piura y Talara no figuran abiertos ahí: `agua-cortes` deja en `null` los departamentos
  con un corte que el registro no muestra, y `agua-cortes-reportados` los cuenta desde `situacion_agua`. No se suman.
- **Lo que no se suma.** Hectáreas dañadas de distintos emisores, `afectados` de `situacion_agua` y las filas de Lima
  Metropolitana y Lima Provincias en emergencias por lluvias.
- **Salud.** Los conteos de 1 a 4 se dejan vacíos, con `suprimido` en `si`.
- **Antecedentes de saqueos.** Es una base de prensa, no un censo.

## Qué falta

- Impacto humano (fallecidos y damnificados por lluvias): el portal del INDECI no respondió.
- Quebradas y ENFEN no se copiaron aquí, porque el observatorio ya los lee.
- Conflictos de noviembre: la Defensoría no había publicado el reporte.
- La lectura automática de parte de estas fuentes. El tablero ya lee solo los cortes de Sunass, las vías del MTC, el dengue
  por departamento, los conflictos de la Defensoría y el ingreso al mercado mayorista ([externo](externo.md)); sus ríos y
  embalses son los del SENAMHI. No tiene lector para lo demás. Los de la ANA solo abrieron desde el Perú.
