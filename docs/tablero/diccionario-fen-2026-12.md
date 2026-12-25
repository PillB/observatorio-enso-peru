# Diccionario de los datos sobre El Niño del 24 de diciembre de 2026

De qué entidad sale cada dato de [`data/tablero/fen-2026-12-24/`](datos-fen-2026-12.md), cada cuánto se publica y qué
significa cada columna. Es una referencia: no cambia lo que muestra el sitio.

| Archivo | Una fila es | Qué dice |
|---|---|---|
| `tablas.json` | una tabla | Fuente, corte, hora de consulta, plazo y cautelas |
| `diccionario/fuentes.csv` | una fuente de una entidad | Frecuencia, formato, nivel geográfico, acceso y qué tablas salen de ella |
| `diccionario/columnas.csv` | una columna de una tabla | Significado, tipo, unidad, si admite vacío y valores posibles |

Se unen así: `columnas.tabla` y cada valor de `fuentes.tablas` son el `id` de `tablas.json`. Los valores múltiples van
separados por `;`.

```mermaid
flowchart LR
  E["Entidades<br/>diccionario/fuentes.csv"] --> M["Lectura a mano<br/>24 de diciembre"]
  M --> T["Foto: tablas/*.csv<br/>tablas.json y columnas.csv"]
  T --> P["externo-provisional.json"]
  E --> L["Lectores automáticos<br/>python/enso"]
  L --> S["Tablero y sitio"]
```

## Cómo leerlo

- **La frecuencia es la de la entidad, no la de estas tablas.** Las tablas son una foto y no se actualizan. La fecha de
  cada una es su `corte`, en `tablas.json`.
- **`lector`** nombra los módulos de `python/enso/` que hoy leen esa fuente de forma automática. No escriben estas tablas y
  pueden tomar otra parte de la misma fuente, por su portal, una réplica o una copia. **«—» significa que no se halló un
  lector, no que nadie la lea.** El detalle de los que alimentan el Tablero está en [externo](externo.md#fuentes).
- **`acceso_24dic`** es lo que se comprobó ese día a mano y puede cambiar. Una fuente «sin acceso» o «por prensa» puede
  tener tablas: el dato llegó por otra entidad o por una nota que la cita.
- **Lugar:** `ubigeo` tiene 2, 4 o 6 dígitos (departamento, provincia, distrito) y se lee como texto.
- **Vacío no es cero.** En salud puede ser un conteo de 1 a 4 personas que se ocultó; lo dice `suprimido`.

## Fuentes por entidad

`—` en «Tablas» significa que la fuente se evaluó y no hay datos suyos en esta foto.

<!-- generado: entidad -->
| Entidad | Fuente | Frecuencia | Acceso el 24 dic | Tablas | Lector |
| --- | --- | --- | --- | --- | --- |
| ANA | [SNIRH, emergencias](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PEMERGENCIAS) | continua | navegador en el Perú | `emergencias_ana` | — |
| ANA | [SNIRH, ríos](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PRIOS) | cada hora | navegador en el Perú | `rios` | — |
| ANA | [SNIRH, embalses](https://snirh.ana.gob.pe/onrh/Reportes.aspx?R=PEMBALSES) | diaria | navegador en el Perú | `embalses` | — |
| BCRP | [Series estadísticas (API)](https://estadisticas.bcrp.gob.pe/estadisticas/series/ayuda/api) | mensual | directo | — | — |
| BCRP | [Reporte de Inflación](https://elcomercio.pe/economia/julio-velarde-sobre-inflacion-no-vacilaremos-en-subir-la-tasa-de-interes-si-fuera-necesario-bcr-noticia/) | trimestral | por prensa | `caidas_previstas` | — |
| CDC-Minsa | [Sala diaria de dengue](https://www.dge.gob.pe/sala-dengue-diaria/) | diaria | por prensa | `dengue_nacional` | `den_sala` |
| CDC-Minsa | [Sala de metaxénicas](https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/) | semanal | directo | — | `ext_cdc` |
| CDC-Minsa | [Sala situacional de dengue](https://www.dge.gob.pe/sala-situacional-dengue) | semanal | navegador en el Perú | `dengue_departamento` | — |
| CDC-Minsa | [Sala de leptospirosis](https://www.dge.gob.pe/portal/docs/vigilancia/sala/2026/SE48/leptospirosis.pdf) | semanal | directo | — | `ext_lento` |
| CDC-Minsa | [Boletines de diarreas y respiratorias](https://www.dge.gob.pe/portalnuevo/vigilancia-epidemiologica/) | semanal | directo | — | `ext_boletines` |
| Cenepred e Indeci | [Escenario de riesgo por lluvias](https://www.gob.pe/institucion/indeci/noticias/1491890-565-distritos-de-la-costa-norte-y-sierra-en-riesgo-por-precipitaciones) | por evento | directo | `riesgo_lluvias` | `cenepred_escenario` |
| Defensoría del Pueblo | [Reporte de conflictos sociales](https://www.defensoria.gob.pe/wp-content/uploads/2026/11/RCS_272_octubre_2026.html) | mensual | directo | `regiones`, `conflictos_agua`, `antecedentes_saqueos` | `ext_defensoria` |
| Defensoría del Pueblo | [Notas de prensa](https://www.defensoria.gob.pe/) | sin fecha fija | directo | `situacion_agua` | — |
| Dirección Regional de Agricultura Piura | [Noticias](https://www.gob.pe/institucion/regionpiura-dra/noticias) | sin fecha fija | directo | `danos_agricolas` | — |
| Diresa Piura | [Sala situacional](https://www.gob.pe/institucion/regionpiura-diresa/informes-publicaciones/tipos/1210-sala-situacional) | semanal | directo | `dengue_provincia_piura` | — |
| Diresa Tumbes | [Sala de dengue](https://cdn.www.gob.pe/uploads/document/file/11167501/8965060-sala_situacional_dengue_se50_2026.pdf) | semanal | directo | `dengue_distrito` | — |
| Empresas de agua (EPS) | [Comunicados](https://www.gob.pe/institucion/epssgrau/noticias) | varias al día | directo | `situacion_agua` | — |
| ENFEN | [Comunicado oficial](https://enfen.imarpe.gob.pe/comunicados/) | quincenal | directo | — | `observatory`, `gobpe_enfen` |
| ENFEN | [Informe técnico](https://enfen.imarpe.gob.pe/download/informe-tecnico-enfen-ano-12-n22-al-11-de-diciembre-del-2026/?wpdmdl=2251) | quincenal | directo | `situacion_agua` | `reports`, `gobpe_enfen` |
| Estado peruano | [Portal de Datos Abiertos](https://www.datosabiertos.gob.pe/) | sin confirmar | sin acceso | — | — |
| Geresa Lambayeque | [Sala diaria de dengue](https://cdn.www.gob.pe/uploads/document/file/11170199/8888552-sala-situacional-region-lambayeque-dengue-diaria-s-e-n-51-22-12-2026.pdf) | diaria | directo | `dengue_distrito` | — |
| Gremios agrarios (Promango, Conarroz y otros) | Declaraciones a la prensa | sin fecha fija | directo | `danos_agricolas`, `caidas_previstas` | — |
| Indeci (COEN) | [Emergencias y daños](https://portal.indeci.gob.pe/emergencias/) | varias al día | sin acceso | — | `news`, `documentos` |
| Indeci (COEN) | [Boletín de peligros](https://portal.indeci.gob.pe/) | diaria | sin acceso | — | — |
| Indeci (COEN) | [SINPAD en Datos Abiertos](https://www.datosabiertos.gob.pe/SEARCH/field_tags/sinpad-477) | sin confirmar | sin probar | — | — |
| INEI | [Informe de Precios (IPC)](https://www.gob.pe/institucion/inei/colecciones/6033-informes-de-precios-ipc) | mensual | directo | `ipc_ciudades` | — |
| INEI | [Empleo e ingreso (EPEN)](https://www.gob.pe/institucion/inei/noticias/1488247-poblacion-ocupada-aumento-6-7-en-lima-metropolitana-entre-los-meses-de-setiembre-a-noviembre-de-2026) | mensual | directo | — | — |
| INEI | [Pobreza monetaria y canasta básica (Enaho)](https://www.gob.pe/institucion/inei/informes-publicaciones/8088591-peru-evolucion-de-la-pobreza-monetaria-2016-2025) | anual | directo | `regiones`, `canasta` | — |
| INEI | [Servicios básicos (ENAPRES)](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/acceso-a-los-servicios-basicos-en-el-peru_set25-ago26.pdf) | sin confirmar | directo | — | — |
| Midagri | [SISAP Lima y Ciudades](http://sistemas.midagri.gob.pe/sisap/portal2/mayorista/) | diaria | navegador en el Perú | `precios_mayoristas_mes` | — |
| Midagri | [Boletín del mercado mayorista de Lima](https://www.gob.pe/institucion/midagri/informes-publicaciones/8885736-boletin-de-abastecimiento-y-precios-mayoristas-en-el-mercado-mayorista-de-lima-gmml-y-mercado-de-frutas-n-2-mm-n-2-diciembre-2026) | diaria | directo | `precios_mayoristas_dia` | `ext_midagri` |
| Midagri | [Alerta Agropecuaria](https://www.gob.pe/institucion/midagri/informes-publicaciones/8748807) | quincenal | directo | `riesgo_cultivos`, `danos_agricolas` | — |
| Midagri | [El Agro en Cifras](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) | mensual | directo | `siembras`, `produccion_2025` | — |
| Midagri | [Insumos y Servicios](https://www.gob.pe/institucion/midagri/informes-publicaciones/7801529-boletin-mensual-insumos-y-servicios-agropecuarios-2026) | mensual | directo | `urea` | — |
| Midagri | [Valor bruto de la producción](https://cdn.www.gob.pe/uploads/document/file/11053232/7800032-informe-mensual-del-valor-bruto-de-la-produccion-agropecuaria-octubre-2026.pdf) | mensual | directo | — | — |
| Midagri | [Tableros SIEA](https://siea.midagri.gob.pe/index.php/herramientas/estadistica-agropecuarias) | mensual | navegador en el Perú | — | — |
| Midagri | [Seguro Agrícola Catastrófico](https://www.datosabiertos.gob.pe/group/ministerio-de-desarrollo-agrario-y-riego-midagri) | anual | sin probar | — | — |
| Midis | [Bonos y canastas](https://www.gob.pe/institucion/midis/noticias/1484877-midis-conozca-quienes-accederan-a-los-bonos-de-s-200-y-s-500-que-otorgara-el-gobierno-para-enfrentar-los-efectos-de-el-nino) | por evento | directo | — | — |
| Minsa | [Sala de emergencias y desastres](https://www.gob.pe/institucion/minsa/informes-publicaciones) | semanal | directo | — | — |
| MTC (COES) | [Reporte de vías y puentes](https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos) | varias al día | directo | `vias` | `ext_mtc` |
| MVCS | [DATASS](https://datass.vivienda.gob.pe/) | sin confirmar | sin probar | — | — |
| Osinergmin | [Precios de combustibles](https://www.osinergmin.gob.pe/seccion/centro_documental/hidrocarburos/SCOP/SCOP-DOCS/2026/Reporte-Mensual-Precios-Noviembre-2026.pdf) | mensual | sin acceso | — | — |
| Otras entidades públicas (Vivienda, Chavimochic, Universidad de Bagua, Senamhi) | Noticias | sin fecha fija | directo | `situacion_agua` | — |
| PCM | [Decretos de emergencia](https://busquedas.elperuano.pe/dispositivo/NL/2571017-4) | por evento | directo | `deficit_hidrico_distritos`, `regiones` | — |
| Prensa nacional y regional | Notas de prensa | continua | directo | `situacion_agua`, `dengue_nacional`, `dengue_departamento`, `conflictos_agua`, `antecedentes_saqueos`, `danos_agricolas`, `caidas_previstas` | `news` |
| REDES | [Inflación por nivel de pobreza](https://www.redesarrollo.pe/inflacion-pobreza/) | mensual | sin probar | — | — |
| Senamhi | [Avisos de lluvia y de ríos](https://www.senamhi.gob.pe/?p=aviso-meteorologico) | diaria | directo | — | `senamhi_avisos`, `senamhi_api`, `senamhi_idesep` |
| Senamhi | [Datos de estaciones](https://observatorio.senamhi.gob.pe/investigadores/datos) | diaria | sin probar | — | — |
| Senamhi | [Riesgo agroclimático](https://www.gob.pe/institucion/senamhi/informes-publicaciones/8909551-pronostico-de-riesgo-agroclimatico-diciembre-2026-febrero-2027) | mensual | directo | — | — |
| Senamhi | [Servidor de mapas (IDESEP)](https://idesep.senamhi.gob.pe/geoserver/ows) | sin confirmar | directo | — | `ext_senamhi`, `pro_senamhi`, `senamhi_idesep`, `news` |
| Senamhi | [Phisis](https://www.gob.pe/21715-consultar-la-informacion-hidrologica-peruana-en-la-plataforma-phisis-consultar-el-volumen-de-almacenamiento-de-los-reservorios-peruanos) | sin confirmar | sin acceso | — | — |
| Sunass | [Registro de interrupciones](https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html) | continua | directo | `cortes_sunass`, `situacion_agua` | `ext_sunass` |
| Sunass | [Semáforo de interrupciones (CAMI Yaku)](https://www.gob.pe/institucion/sunass/pages/69565-consultar-las-interrupciones-de-los-servicios-de-saneamiento-a-nivel-nacional) | varias al día | sin permiso | — | — |
| Sunass | [Noticias](https://www.gob.pe/institucion/sunass/noticias) | diaria | directo | `situacion_agua` | — |
| Sunass | [Prestadores rurales en Datos Abiertos](https://www.datosabiertos.gob.pe/dataset/sistema-de-registro-de-informaci%C3%B3n-de-%C3%A1rea-t%C3%A9cnica-municipal-sobre-los-prestadores-del) | semestral | sin probar | — | — |
| Sunass | [Interrupciones en Datos Abiertos](https://www.datosabiertos.gob.pe/dataset/registro-de-interrupciones-del-servicio-de-agua-y-alcantarillado-imprevistas-y-programadas) | sin confirmar | sin probar | — | — |
| Sunass | [Distritos en emergencia en Datos Abiertos](https://www.datosabiertos.gob.pe/dataset/distritos-declarados-en-estado-de-emergencia-por-riesgos-asociados-recursos-h%C3%ADdricos-sunass) | sin confirmar | sin probar | — | — |
| Sutran | [Alertas viales](https://alertasviales.sutran.gob.pe/) | continua | sin acceso | — | — |
| UCSB, Climate Hazards Center | [CHIRPS v3](https://data.chc.ucsb.edu/products/CHIRPS/v3.0/) | cada 5 días | sin acceso | — | — |
<!-- fin: entidad -->

## Fuentes por frecuencia

<!-- generado: frecuencia -->
| Frecuencia | Fuentes | Con tablas | Cuáles |
| --- | --- | --- | --- |
| continua | 4 | 3 | Sunass: Registro de interrupciones; ANA: SNIRH, emergencias; Sutran: Alertas viales; Prensa nacional y regional: Notas de prensa |
| cada hora | 1 | 1 | ANA: SNIRH, ríos |
| varias al día | 4 | 2 | Sunass: Semáforo de interrupciones (CAMI Yaku); Empresas de agua (EPS): Comunicados; Indeci (COEN): Emergencias y daños; MTC (COES): Reporte de vías y puentes |
| diaria | 9 | 6 | Sunass: Noticias; ANA: SNIRH, embalses; Senamhi: Avisos de lluvia y de ríos; Senamhi: Datos de estaciones; Indeci (COEN): Boletín de peligros; Midagri: SISAP Lima y Ciudades; Midagri: Boletín del mercado mayorista de Lima; CDC-Minsa: Sala diaria de dengue; Geresa Lambayeque: Sala diaria de dengue |
| cada 5 días | 1 | 0 | UCSB, Climate Hazards Center: CHIRPS v3 |
| semanal | 7 | 3 | Minsa: Sala de emergencias y desastres; CDC-Minsa: Sala de metaxénicas; CDC-Minsa: Sala situacional de dengue; CDC-Minsa: Sala de leptospirosis; CDC-Minsa: Boletines de diarreas y respiratorias; Diresa Piura: Sala situacional; Diresa Tumbes: Sala de dengue |
| quincenal | 3 | 2 | ENFEN: Comunicado oficial; ENFEN: Informe técnico; Midagri: Alerta Agropecuaria |
| mensual | 11 | 4 | Senamhi: Riesgo agroclimático; Midagri: El Agro en Cifras; Midagri: Insumos y Servicios; Midagri: Valor bruto de la producción; Midagri: Tableros SIEA; INEI: Informe de Precios (IPC); INEI: Empleo e ingreso (EPEN); BCRP: Series estadísticas (API); Osinergmin: Precios de combustibles; REDES: Inflación por nivel de pobreza; Defensoría del Pueblo: Reporte de conflictos sociales |
| trimestral | 1 | 1 | BCRP: Reporte de Inflación |
| semestral | 1 | 0 | Sunass: Prestadores rurales en Datos Abiertos |
| anual | 2 | 1 | Midagri: Seguro Agrícola Catastrófico; INEI: Pobreza monetaria y canasta básica (Enaho) |
| por evento | 3 | 2 | Cenepred e Indeci: Escenario de riesgo por lluvias; PCM: Decretos de emergencia; Midis: Bonos y canastas |
| sin fecha fija | 4 | 4 | Dirección Regional de Agricultura Piura: Noticias; Gremios agrarios (Promango, Conarroz y otros): Declaraciones a la prensa; Defensoría del Pueblo: Notas de prensa; Otras entidades públicas (Vivienda, Chavimochic, Universidad de Bagua, Senamhi): Noticias |
| sin confirmar | 8 | 0 | Sunass: Interrupciones en Datos Abiertos; Sunass: Distritos en emergencia en Datos Abiertos; MVCS: DATASS; INEI: Servicios básicos (ENAPRES); Senamhi: Servidor de mapas (IDESEP); Senamhi: Phisis; Indeci (COEN): SINPAD en Datos Abiertos; Estado peruano: Portal de Datos Abiertos |
<!-- fin: frecuencia -->

La frecuencia es la que declara la entidad o la que se anotó al evaluar la fuente. No se midió con varias ediciones: para
decidir cuándo vence un dato vale `maxDias` de `tablas.json`. `detalle_frecuencia` guarda los matices.

## Mantenerlo al día

Desde `python/`, `python -m tools.tablero_fen_diccionario` comprueba el diccionario contra las tablas y reescribe los dos
cuadros; `--check` solo comprueba. `tests/test_tablero_fen_diccionario.py` hace lo mismo en cada corrida.

Comprueba la forma: columnas, tipos, vacíos, categorías y que cada tabla tenga su fuente. No comprueba que una cifra
coincida con lo que publicó la entidad; eso lo prueba, para los totales, `tests/test_tablero_fen.py`. De `lector` solo ve
que cada módulo nombrado exista: no detecta uno que falta ni uno que dejó de leer la fuente.
