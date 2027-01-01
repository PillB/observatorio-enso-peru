"""Catálogo de todas las fuentes que usa el sitio (``data/catalogo-fuentes.json`` y ``csv/catalogo-fuentes.csv``).

La página de Metodología mostraba solo las fuentes de ``observatory.SOURCES`` (índices y estado oficial). Las de avisos,
noticias, documentos del ENFEN, escenarios del CENEPRED, Memoria de desastres y cartografía estaban en el código y en
``docs/``, pero no en el sitio. Este módulo las junta en una sola lista.

No es otra lista escrita a mano: las fuentes que se piden cada día salen del registro (``registry``: los mismos ``Entry``
que usan los recolectores), y las de la Memoria, de ``data/historico/fuentes.json``. Solo se escribe aquí lo que ningún
catálogo del código tiene: la cartografía incluida en el sitio, lo que se usa para calcular o validar y los estudios que
se citan (``FIJAS``). ``tests/test_catalogo.py`` falla si el código pide datos a un servidor que no está en esta lista.

Quedan fuera las páginas que el recolector del Perú solo archiva o mide (ningún dato del sitio sale de ellas).

El estado de cada fuente es el que ya midió la corrida (``sources.json``, ``news/feeds.json``); el que no se mide por
fuente se queda sin estado: nunca se da por buena una fuente que nadie comprobó.
"""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urlsplit

from .registry import (_COLLECTOR_READERS, ROOT, Entry, _collector_entries, _escenario_entries, _feed_entries,
                       _report_entries, _source_entries)

SCHEMA = "enso-catalogo-fuentes/1"
FILE = "catalogo-fuentes.json"
CSV_FILE = "csv/catalogo-fuentes.csv"
HISTORICO = ROOT / "data" / "historico" / "fuentes.json"
REPO = "github.com/PillB/"

#: Pestañas del sitio donde se ve lo que sale de una fuente (ruta: nombre, como en ``public/assets/js/sitio.js``). El
#: Tablero es otra página, con su propio ingreso.
VIEWS = {
    "": "Resumen", "boletin": "Boletín", "costero": "El Niño Costero", "pacifico": "Pacífico",
    "oceano": "Océano y atmósfera", "mapa": "Mapa", "historia": "Historia", "memoria": "Memoria de desastres",
    "zona": "Mi zona", "noticias": "Noticias", "datos": "Datos", "tablero": "Tablero",
}

#: Los grupos, en el orden en que se muestran: id, título y qué hay en cada uno.
GROUPS = [
    ("indices", "Índices del océano y la atmósfera, y estado oficial",
     "Las series de los gráficos y los estados de alerta del ENFEN y de la NOAA. Se piden cada día."),
    ("documentos", "Documentos del ENFEN y del IMARPE",
     "Los informes de los que se leen las probabilidades, el ICEN temporal y la termoclina, y las direcciones oficiales "
     "por las que se busca cada documento."),
    ("alertas", "Avisos y alertas oficiales de peligros",
     "Lo que pinta el mapa de alertas y el Boletín. El nivel es siempre el que dio la institución."),
    ("riesgo", "Escenarios de riesgo", "El riesgo por distrito y por manzana que calcula el CENEPRED."),
    ("estado", "Noticias: entidades del Estado y organismos", "Notas de prensa oficiales, nacionales y regionales."),
    ("medios", "Noticias: medios nacionales y del mundo", "Titular, resumen y enlace de lo que publica cada medio."),
    ("regionales", "Noticias: medios regionales", "Diarios, radios y televisoras de cada departamento."),
    ("busquedas", "Noticias: búsquedas en Google Noticias",
     "Búsquedas por tema y por departamento, para lo que no llega por el canal propio de un medio."),
    ("memoria", "Memoria de desastres",
     "Registros de desastres pasados, prevención y peligro identificado. No se piden cada día: se actualizan aparte."),
    ("territorio", "Mapas, límites y lugares",
     "La cartografía con que se ubica cada aviso, noticia y registro. Está incluida en el sitio."),
    ("calculo", "Cálculo, validación y respaldo",
     "Definiciones, umbrales y datos con los que se calcula o se comprueba, y el archivo que respalda las descargas."),
    ("estudios", "Estudios citados", "Publicaciones que sustentan textos del sitio."),
]

_COSTA, _TODO_ALERTA = ("noticias", "zona"), ("boletin", "noticias", "zona")
_TABLERO = ("tablero",)
#: Para qué se usa cada fuente de ``observatory.SOURCES`` y en qué pestañas se ve.
SOURCE_USE: dict[str, tuple[str, tuple[str, ...]]] = {
    "cpc-wksst": ("Anomalía semanal por región Niño y colores del mapa", ("", "costero", "oceano", "mapa", "datos")),
    "cpc-sstoi": ("Anomalía mensual por región Niño y señal del equipo GRD", ("", "pacifico", "oceano", "datos")),
    "psl-ersst6-nino12": ("Serie larga de Niño 1+2, desde 1950", ("oceano", "datos")),
    "psl-ersst6-nino34": ("Serie larga de Niño 3.4, desde 1950", ("oceano", "datos")),
    "cpc-nino34-detrend": ("Contraste de la serie larga de Niño 3.4; si un mes reciente no cuadra, se publica su valor", ("oceano", "datos")),
    "cpc-rnino34": ("Contraste del RONI; no se grafica", ()),
    "cpc-roni": ("Índice oficial de la NOAA", ("", "pacifico", "datos")),
    "cpc-oni": ("Índice tradicional, como referencia", ("pacifico", "datos")),
    "cpc-soi": ("SOI estandarizado de la NOAA", ("datos",)),
    "cpc-tahiti": ("Cálculo del SOI en escala Troup", ("", "oceano", "datos")),
    "cpc-darwin": ("Cálculo del SOI en escala Troup", ("", "oceano", "datos")),
    "cpc-wpac850": ("Vientos alisios en el Pacífico occidental", ("oceano", "datos")),
    "cpc-cpac850": ("Vientos alisios en el Pacífico central", ("", "oceano", "datos")),
    "cpc-epac850": ("Vientos alisios en el Pacífico oriental", ("", "oceano", "datos")),
    "cpc-heat": ("Calor bajo la superficie, de 0 a 300 m", ("", "oceano", "datos")),
    "cpc-godas-d20": ("Cálculo de la profundidad de la termoclina", ("", "oceano", "datos")),
    "igp-icen": ("Índice oficial de la costa y eventos pasados", ("", "costero", "historia", "memoria", "datos")),
    "cpc-ensodisc": ("Estado de alerta de la NOAA", ("", "boletin", "pacifico", "noticias")),
    "enfen-comunicados": ("Estado de alerta del Perú y su perspectiva", ("", "boletin", "costero", "noticias", "tablero")),
}
#: Lo mismo para las demás entradas del registro que lee el pipeline (id: grupo, uso, pestañas).
REPORT_USE: dict[str, tuple[str, str, tuple[str, ...]]] = {
    "enfen-informes": ("documentos", "Probabilidades por mes, ICEN temporal y estado de la termoclina costera",
                       ("", "boletin", "costero", "oceano")),
    "gobpe-senamhi-enfen": ("documentos", "Otra dirección oficial de los comunicados e informes del ENFEN",
                            ("", "boletin", "costero")),
    "imarpe-repositorio-enfen": ("documentos", "Otra dirección oficial de los comunicados e informes del ENFEN",
                                 ("", "boletin", "costero")),
    "imarpe-repositorio-bsobp": ("documentos", "Anomalía bajo la superficie frente a Paita y Chicama", ("oceano",)),
    "cenepred-sigrid-escenarios": ("riesgo", "Riesgo por lluvias de cada distrito: huaicos, deslizamientos e inundaciones",
                                   ("boletin", "zona", "datos")),
}
PUBLICA = "Información pública del Estado peruano (Ley N° 27806)"
#: Condiciones de uso por institución (docs/atribucion-licencias.md); la de un medio es la de la cita.
LICENSES = {
    "NOAA / CPC": "Dominio público (EE. UU.)", "NOAA / PSL": "Dominio público (EE. UU.)", "USGS": "Dominio público (EE. UU.)",
    "NASA FIRMS": "Dominio público (EE. UU.)", "PTWC": "Dominio público (EE. UU.)", "ENFEN / IGP": PUBLICA, "ENFEN": PUBLICA,
}
CITA = "Titular, resumen y enlace (cita, D. Leg. 822, art. 44); el texto es del medio"

#: Las páginas del recolector del Perú que se leen (``_COLLECTOR_READERS``): nombre y uso.
_PERU = {
    "https://www.senamhi.gob.pe/?p=aviso-meteorologico": (
        "Tabla de avisos meteorológicos", "Respaldo del nivel de los avisos meteorológicos"),
    "https://servicios.senamhi.gob.pe/api/risks/weather-warnings": (
        "Servicio de avisos de la aplicación del SENAMHI (copia hecha desde el Perú)",
        "Nivel y vigencia de cada aviso meteorológico, y los avisos que ni Telegram ni el COEN difunden, cuando la API no "
        "se consulta y esa copia existe"),
}

#: Fuentes fijas cuya página explica el dato, pero que se piden a otro servidor (copias oficiales en la nube).
SERVIDOR = {
    "inaigem-lagunas": ["monitoreo-api.inaigem.gob.pe"],
    "copernicus-inundado": ["geoserver.gfm.eodc.eu"],
    "autodema-embalses": ["simhei-api.autodema.gob.pe"],
    "nasa-power": ["nasa-power.s3.us-west-2.amazonaws.com"],
    "midagri-siea": ["wabi-paas-1-scus-api.analysis.windows.net"],
    "minsa-camas-dengue": ["wabi-south-central-us-api.analysis.windows.net"],
    "nasa-imerg": ["climateserv.servirglobal.net", "cmr.earthdata.nasa.gov"],
    "senamhi-pisco": ["api.figshare.com"],
    "noaa-goes19-lluvia": ["noaa-enterprise-rainrate-pds.s3.amazonaws.com"],
    "noaa-gfs-ambiente": ["noaa-gfs-bdp-pds.s3.amazonaws.com", "storage.googleapis.com"],
    "ecmwf-ifs-ambiente": ["storage.googleapis.com", "ecmwf-forecasts.s3.eu-central-1.amazonaws.com"],
}
#: Lo que ningún catálogo del código tiene: (id, grupo, nombre, institución, dirección, uso, pestañas, condiciones).
FIJAS: list[tuple[str, str, str, str, str, str, tuple[str, ...], str]] = [
    ("senamhi-idesep-avisos", "alertas", "Nivel y zonas por día de los avisos meteorológicos (GeoServer IDESEP)", "SENAMHI",
     "https://observatorio.senamhi.gob.pe/gestion-riesgo-desastres/avisos-meteorologicos",
     "Qué distritos cubre cada día un aviso meteorológico y con qué nivel, y los avisos que la lista copiada anoche aún no trae",
     (*_TODO_ALERTA, "tablero"), PUBLICA),
    ("senamhi-geoserver-tablero", "alertas", "Umbrales de lluvia, estaciones de ríos, embalses y quebradas con lo expuesto", "SENAMHI",
     "https://idesep.senamhi.gob.pe/geoserver/", "Lluvia medida, ríos y quebradas, en el tablero estratégico", _TABLERO, PUBLICA),
    ("autodema-embalses", "alertas", "Volumen diario de ocho represas de las cuencas Chili y Colca (SIMHEI)", "AUTODEMA",
     "https://simhei.autodema.gob.pe/", "Llenado de los embalses de Arequipa, en el tablero estratégico", _TABLERO, PUBLICA),
    ("pechp-chira-piura", "alertas", "Informe hidrometeorológico diario de los ríos Chira y Piura", "PECHP, Gobierno Regional de Piura",
     "https://servicios.regionpiura.gob.pe/datosh", "Caudal de los ríos Chira y Piura, lo que suelta y guarda Poechos y lluvia de las "
     "estaciones del operador, en el tablero estratégico", _TABLERO, PUBLICA),
    # Uno de los dos caminos de enso/senamhi_api.py: el otro, el servicio de la aplicación, sale del registro (_PERU).
    ("senamhi-api-avisos", "alertas", "API de interoperabilidad: avisos meteorológicos", "SENAMHI",
     "https://interoperabilidad.senamhi.gob.pe/", "Nivel y vigencia de cada aviso meteorológico. Pide clave: sin ella no se "
     "consulta y se usa la copia hecha desde el Perú", _TODO_ALERTA, PUBLICA),
    ("cdc-dengue", "alertas", "Salas situacionales de dengue: la diaria, con casos y muertes por departamento y semana, y la semanal, con la población y los años anteriores", "MINSA, CDC Perú",
     "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue", "Salud, en el tablero estratégico, con su fecha de corte", _TABLERO, PUBLICA),
    ("cdc-observatorio-clima", "alertas", "Observatorio de Clima y Salud: casos de dengue por distrito y semana desde 2018", "MINSA, CDC Perú",
     "https://app7.dge.gob.pe/maps2/shiny_observatorio_web/", "Ajustar y probar el modelo de dengue por distrito", _TABLERO, PUBLICA),
    ("cdc-dengue-distrito", "alertas", "Sala situacional diaria de dengue: casos por distrito y semana", "MINSA, CDC Perú",
     "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue",
     "Listas de distritos donde se esperan más casos o puede empezar un brote, para el tablero estratégico. Son un modelo propio, "
     "no un aviso", _TABLERO, PUBLICA),
    ("defensoria-conflictos", "alertas", "Reporte mensual de conflictos sociales, por departamento", "Defensoría del Pueblo",
     "https://www.defensoria.gob.pe/adjuntia/prevencion-de-conflictos/", "Contexto social, en el tablero estratégico", _TABLERO, PUBLICA),
    ("mtc-vias", "alertas", "Reporte diario de vías nacionales interrumpidas y restringidas", "MTC, centro de emergencias",
     "https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos",
     "Transporte, en el tablero estratégico", _TABLERO, PUBLICA),
    ("mtc-notas", "alertas", "Notas de prensa que nombran una vía cerrada: plazo previsto y ruta alterna", "MTC, notas de prensa",
     "https://www.gob.pe/institucion/mtc/noticias", "Transporte, junto a cada vía cerrada, en el tablero estratégico", _TABLERO, PUBLICA),
    ("sunass-cortes", "alertas", "Registro de interrupciones del servicio de agua potable", "SUNASS",
     "https://aplicaciones.sunass.gob.pe/Interrupciones/consultaInterrupcion.html",
     "Cortes de agua en curso por departamento, en el tablero estratégico", _TABLERO, PUBLICA),
    ("agua-notas", "alertas", "Notas oficiales sobre el agua donde la empresa no anota sus cortes", "Vivienda, OTASS, ANA, Defensa y EPS Grau",
     "https://www.gob.pe/institucion/vivienda/noticias", "Agua, en el tablero estratégico. No dicen cuántos cortes ni cuántas horas", _TABLERO, PUBLICA),
    ("osinergmin-cortes", "alertas", "Interrupciones del servicio eléctrico que registran las empresas", "OSINERGMIN",
     "https://gisem.osinergmin.gob.pe/InterrupcionesxSE/",
     "Electricidad, en el tablero estratégico. Las empresas registran tarde", _TABLERO, PUBLICA),
    ("inaigem-lagunas", "alertas", "Semáforo de cinco lagunas glaciares, con su nivel del agua y sus umbrales", "INAIGEM",
     "https://cenmgem.inaigem.gob.pe/monitoreo-tiempo-real", "Lagunas glaciares, en el tablero estratégico", _TABLERO, PUBLICA),
    ("minem-emergencias", "alertas", "Resoluciones que declaran o terminan una emergencia de suministro de combustibles, gas o electricidad", "MINEM",
     "https://www.gob.pe/institucion/minem/normas-legales",
     "Combustible y gas, en el tablero estratégico", _TABLERO, PUBLICA),
    ("contraloria-medicinas", "alertas", "Notas de sus visitas a establecimientos de salud: medicinas que faltan", "Contraloría",
     "https://www.gob.pe/institucion/contraloria/noticias",
     "Medicinas, en el tablero estratégico. Visita unos pocos establecimientos", _TABLERO, PUBLICA),
    ("ayuda-alimentaria", "alertas", "Notas sobre alimentos para los afectados: a qué distritos va la ayuda", "PAE, INDECI y MIDIS",
     "https://www.gob.pe/institucion/pae/noticias",
     "Alimentos, en el tablero estratégico. Dice a dónde va la ayuda, no dónde falta comida", _TABLERO, PUBLICA),
    ("copernicus-inundado", "alertas", "Global Flood Monitoring: agua fuera de lo normal que ve el radar de Sentinel-1, cada 6 días", "Copernicus, Servicio de Gestión de Emergencias",
     "https://global-flood.emergency.copernicus.eu/",
     "Hectáreas inundadas en Piura, como mínimo, en el tablero estratégico. No ve dentro de las ciudades ni da la altura del agua", _TABLERO,
     "Copernicus: uso libre; se dice que contiene información modificada del Servicio de Gestión de Emergencias"),
    ("defensoria-notas", "alertas", "Notas diarias de sus intervenciones: protestas y bloqueos", "Defensoría del Pueblo",
     "https://www.defensoria.gob.pe/noticias/", "Problemas sociales, en el tablero estratégico", _TABLERO, PUBLICA),
    ("cdc-diarreas", "alertas", "Sala situacional de diarreas: episodios, hospitalizados y muertes, por departamento y semana", "MINSA, CDC Perú",
     "https://app7.dge.gob.pe/maps2/shiny_eda_web/", "Salud, en el tablero estratégico", _TABLERO, PUBLICA),
    ("cdc-respiratorias", "alertas", "Sala situacional de infecciones respiratorias en menores de 5 años y neumonía de todas las edades",
     "MINSA, CDC Perú", "https://app7.dge.gob.pe/maps2/shiny_ira_web/", "Salud, en el tablero estratégico", _TABLERO, PUBLICA),
    ("cdc-leptospirosis", "alertas", "Sala situacional diaria de leptospirosis: casos, hospitalizados y muertes por departamento", "MINSA, CDC Perú",
     "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=leptospirosis", "Salud, en el tablero estratégico", _TABLERO, PUBLICA),
    ("cdc-leptospirosis-boletin", "alertas", "Boletín semanal de leptospirosis: cambio frente al año anterior", "MINSA, CDC Perú",
     "https://www.dge.gob.pe/portalnuevo/vigilancia-epidemiologica/", "Salud, en el tablero estratégico", _TABLERO, PUBLICA),
    ("minsa-camas-dengue", "alertas", "Panel de camas de los hospitales: ocupadas por dengue, UVICLIN, hospitalización y UCI", "MINSA, Dirección de Operaciones en Salud",
     "https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUyYS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9",
     "Sistema sanitario, en el tablero estratégico. Solo hospitales del MINSA y de los gobiernos regionales", _TABLERO, PUBLICA),
    ("essalud-camas", "alertas", "EsSalud en Cifras: camas de hospital de cada mes y cuántas estuvieron ocupadas en promedio", "EsSalud",
     "https://www.gob.pe/institucion/essalud/colecciones/50032-estadistica-institucional",
     "Sistema sanitario, en el tablero estratégico. Es el promedio de un mes, no las camas libres de hoy", _TABLERO, PUBLICA),
    ("coen-reportes", "alertas", "Reportes de emergencia: fallecidos, desaparecidos, heridos, damnificados, afectados y viviendas destruidas por lluvias y huaicos", "INDECI, COEN",
     "https://portal.indeci.gob.pe/emergencias/", "Impacto humano, en el tablero estratégico. Es un mínimo: solo las emergencias cuyo reporte se leyó", _TABLERO, PUBLICA),
    ("midagri-mercado", "alertas", "Boletín diario del Gran Mercado Mayorista de Lima: ingreso de alimentos", "MIDAGRI",
     "https://www.gob.pe/institucion/midagri/informes-publicaciones", "Alimentos, en el tablero estratégico", _TABLERO, PUBLICA),
    ("midagri-siea", "alertas", "Precios de alimentos por ciudad y al por mayor, e ingreso a los mercados mayoristas de Lima (SIEA)", "MIDAGRI",
     "https://siea.midagri.gob.pe/portal/", "Periodos de la página de alimentos, en el tablero estratégico", _TABLERO, PUBLICA),
    ("nasa-power", "alertas", "Temperatura de cada día desde 1981 (MERRA-2)", "NASA, proyecto POWER",
     "https://power.larc.nasa.gov/", "Calor de cada cultivo en la ruta de los alimentos, en el tablero estratégico", _TABLERO, "Uso libre, citando a la NASA"),
    ("senamhi-piscot", "alertas", "PISCOt: temperatura más alta y más baja de cada día desde 1981, en cuadrícula", "SENAMHI",
     "https://doi.org/10.6084/m9.figshare.35281606.v1", "Calor de cada cultivo hoy, en un año usual, en 1983 y en 1998, en la ruta de los alimentos del tablero estratégico", _TABLERO, "No declara licencia; se cita"),
    ("senamhi-piscop", "alertas", "PISCOp: lluvia de cada día desde 1981, en cuadrícula, hecha con pluviómetros", "SENAMHI",
     "https://doi.org/10.6084/m9.figshare.32411886.v2", "Qué lluvia es la usual en cada zona de siembra, en la ruta de los alimentos del tablero estratégico", _TABLERO, "No declara licencia; se cita"),
    ("servir-climateserv", "alertas", "ClimateSERV: la lluvia rápida del satélite (GPM IMERG) de todos los años, en la misma versión", "SERVIR (NASA y USAID)",
     "https://climateserv.servirglobal.net/", "Comparar la lluvia de hoy con la de antes, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Uso libre, citando a la NASA"),
    ("emmsa-mayorista", "alertas", "Precio de cada alimento por día en el Gran Mercado Mayorista de Lima, de antes de 2019", "EMMSA",
     "https://rpdiarios.emmsa.com.pe", "Cuánto duró cada vez un precio al doble, en la ruta de los alimentos del tablero estratégico", _TABLERO, PUBLICA),
    ("nasa-imerg", "alertas", "Lluvia estimada por satélite (GPM IMERG)", "NASA", "https://gpm.nasa.gov/data/imerg",
     "Lluvia en las zonas de siembra, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Uso libre, citando a la NASA"),
    ("iem-aeropuertos", "alertas", "Temperatura medida en los aeropuertos del Perú", "Universidad Estatal de Iowa, IEM",
     "https://mesonet.agron.iastate.edu/request/daily.phtml", "Corregir la temperatura estimada, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Uso libre, citando la fuente"),
    ("senamhi-pisco", "alertas", "Lluvia y temperatura de todo el Perú desde 1981, con los pluviómetros y estaciones (PISCOp y PISCOt)", "SENAMHI",
     "https://doi.org/10.6084/m9.figshare.32411886.v2", "Qué es lo usual en cada zona de siembra, en la ruta de los alimentos del tablero estratégico", _TABLERO, PUBLICA),
    ("emmsa-mayorista", "alertas", "Precios y toneladas de cada día en el Gran Mercado Mayorista de Lima, desde 2005", "EMMSA",
     "https://rpdiarios.emmsa.com.pe", "Precios de antes de 2019 en la ruta de los alimentos, en el tablero estratégico", _TABLERO, PUBLICA),
    ("inei-compendio-agrario", "alertas", "Compendio de estadísticas económicas 1998-99: cosechas, hectáreas y precios de 1983 y 1998", "INEI",
     "https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/", "Lo que pasó con la cosecha en otros El Niño, en la ruta de los alimentos del tablero estratégico", _TABLERO, PUBLICA),
    ("siembras-2001-2015", "alertas", "Siembras por región y mes de 2001 a 2015, de los boletines del Ministerio de Agricultura", "Crofils, Gallic y Vermandel (2024)",
     "https://3wen.github.io/weather-peru/", "Qué se sembró en otros años, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Se cita a los autores"),
    ("fao-desperdicio", "alertas", "Cuánto se bota al pelar raíces y tubérculos", "FAO",
     "https://www.fao.org/4/X5557E/x5557e0h.htm", "Lo que se come en lugar de la papa, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Se cita a la FAO"),
    ("ins-reemplazos", "alertas", "Con qué recomienda el Instituto Nacional de Salud reemplazar la papa", "INS, en El Peruano",
     "https://elperuano.pe/noticia/311090-subio-el-precio-de-la-papa-ins-recomienda-reemplazarla-por-camote-yuca-oca-mashua-olluco-chuno-y-platano",
     "Lo que se come en lugar de la papa, en la ruta de los alimentos del tablero estratégico", _TABLERO, PUBLICA),
    ("osinergmin-precios", "alertas", "Último precio del diésel que declaró cada grifo", "OSINERGMIN",
     "https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop", "Combustibles y costo de traer los alimentos, en el tablero estratégico", _TABLERO, PUBLICA),
    ("bcrp-alimentos", "alertas", "Índice de precios de los alimentos, sueldo mínimo e ingreso formal (series del INEI y otros)", "BCRP",
     "https://estadisticas.bcrp.gob.pe/estadisticas/series/", "Indicadores de la página de alimentos, en el tablero estratégico. Se copian a mano", _TABLERO, PUBLICA),
    ("defunciones", "alertas", "Certificados de defunción (SINADEF): muertes por toda causa, por mes y departamento donde ocurrieron",
     "Minsa, SINADEF", "https://www.datosabiertos.gob.pe/dataset/informaci%C3%B3n-de-fallecidos-del-"
     "sistema-inform%C3%A1tico-nacional-de-defunciones-sinadef-ministerio",
     "Salud, en el tablero estratégico. El archivo llega por el recolector del "
     "Perú, que solo sube totales", _TABLERO, "Datos abiertos del Minsa; ODC-BY 1.0 según su copia en Zenodo"),
    ("cenepred-coen-fen-2027", "riesgo", "Escenario de riesgo ante El Niño 2026-2027, por manzana (Piura, Tumbes y Lambayeque)",
     "CENEPRED", "https://sigrid.cenepred.gob.pe/sigridv3/", "Manzanas en riesgo, con población y viviendas del censo 2017 "
     "(INEI)", ("memoria", "zona"), PUBLICA),
    ("ecmwf-ens-lluvia", "riesgo", "Probabilidad de lluvia a 15 días (modelo IFS, 51 pronósticos, datos abiertos)", "ECMWF",
     "https://data.ecmwf.int/forecasts/", "Lo que viene, en el tablero estratégico. Es un modelo, no un aviso", _TABLERO, "CC BY 4.0"),
    ("noaa-goes19-lluvia", "riesgo", "Lluvia estimada por el satélite GOES-19, cada 10 minutos (Enterprise Rain Rate)", "NOAA / NESDIS",
     "https://registry.opendata.aws/noaa-goes/", "Tormentas de las próximas 6 horas, en el tablero estratégico: dónde llueve y hacia "
     "dónde va. Es una estimación desde el espacio, no un pluviómetro", _TABLERO, "Dominio público (EE. UU.)"),
    ("noaa-gfs-ambiente", "riesgo", "Humedad, energía para tormentas y lluvia del modelo GFS", "NOAA / NCEP",
     "https://registry.opendata.aws/noaa-gfs-bdp-pds/", "Tormentas de las próximas 6 horas, en el tablero estratégico. Es un modelo, "
     "no un aviso", _TABLERO, "Dominio público (EE. UU.)"),
    ("ecmwf-ifs-ambiente", "riesgo", "Humedad, energía para tormentas y lluvia del modelo IFS (datos abiertos)", "ECMWF",
     "https://www.ecmwf.int/en/forecasts/datasets/open-data", "Tormentas de las próximas 6 horas, en el tablero estratégico. Es un "
     "modelo, no un aviso", _TABLERO, "CC BY 4.0"),
    ("senamhi-sonics-silvia", "riesgo", "Modelos SONICS (crecidas de ríos, 7 días) y SILVIA (movimientos en masa, 3 días)", "SENAMHI",
     "https://idesep.senamhi.gob.pe/geoserver/", "Lo que viene, en el tablero estratégico. Son modelos, no avisos", _TABLERO, PUBLICA),
    ("indeci-limites", "territorio", "Límites de distritos, provincias y departamentos", "INDECI (GEOSINPAD)",
     "https://geosinpad.indeci.gob.pe/", "Dibujar los mapas del Perú y ubicar coordenadas",
     ("boletin", "memoria", "zona", "noticias", "tablero"), PUBLICA),
    ("inei-censo-2025", "territorio", "Censos Nacionales 2025: población, viviendas y servicio de agua por distrito", "INEI",
     "https://redatamcpv2025.inei.gob.pe/", "Listas de distritos por dengue, para el tablero estratégico", _TABLERO, PUBLICA),
    ("idep-centros-poblados", "territorio", "Centros poblados (censo 2017)", "INEI, IGN y SDOT-PCM, vía la IDEP",
     "https://www.idep.gob.pe/", "Ubicar un aviso o un registro dentro de su distrito", ("memoria", "zona", "noticias"), PUBLICA),
    ("idep-cuencas", "territorio", "Unidades hidrográficas (cuencas)", "ANA, vía la IDEP", "https://www.idep.gob.pe/",
     "Capa de cuencas y cuenca de cada registro", ("memoria", "noticias"), PUBLICA),
    ("idep-carta-nacional", "territorio", "Carta Nacional 1:100 000: ríos, quebradas, lagunas y nevados", "IGN, vía la IDEP",
     "https://www.idep.gob.pe/", "Ubicar lo que nombra un río o una laguna, y dibujar los ríos", ("memoria", "noticias"), PUBLICA),
    ("openstreetmap", "territorio", "Nombres y coordenadas de lugares del Perú", "Colaboradores de OpenStreetMap",
     "https://www.openstreetmap.org/copyright", "Buscador de lugares del mapa de tormentas y camino de cada provincia a Lima", _TABLERO, "ODbL 1.0"),
    ("natural-earth", "territorio", "Línea de costa y países", "Natural Earth", "https://www.naturalearthdata.com/",
     "Mapa de la temperatura del mar", ("mapa",), "Dominio público"),
    ("smithsonian-gvp", "territorio", "Coordenadas de los volcanes del sur del Perú",
     "Smithsonian Institution, Global Volcanism Program", "https://volcano.si.edu/", "Ubicar las alertas de volcanes",
     ("noticias", "zona"), "Se cita Volcanoes of the World (Smithsonian Institution)"),
    ("enfen-nota-tecnica", "calculo", "Nota Técnica ENFEN 01-2024: definición de los eventos El Niño y La Niña costeros", "ENFEN",
     "https://enfen.imarpe.gob.pe/download/nota-tecnica-enfen-01-2024-definicion-operacional-de-los-eventos-el-nino-costero-y-"
     "la-nina-costera-en-el-peru/", "Categorías del ICEN", ("", "costero", "historia"), PUBLICA),
    ("inei-poblacion", "calculo", "Población por distrito: estimaciones 1990-2005, censo 2017 y proyecciones 2018-2022", "INEI",
     "https://www.inei.gob.pe/", "Comprobar las cifras de personas y viviendas de los registros", ("memoria",), PUBLICA),
    ("inei-compendio-1998", "calculo", "Compendio estadístico 1998-99: lo que cosechó el país de cada cultivo desde 1970", "INEI",
     "https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0172/cap02.htm", "Cosecha de 1983 y de 1998 contra la del año anterior, en la ruta de los alimentos del tablero estratégico", _TABLERO, PUBLICA),
    ("midagri-boletines-2001", "calculo", "Siembras por región y mes de 2001 a 2015, de los boletines del ministerio, reunidas para un estudio (2024)", "Crofils, Gallic y Vermandel",
     "https://3wen.github.io/weather-peru/", "Qué se sembró en los años secos, calurosos o caros, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Se cita"),
    ("banco-mundial-pbi", "calculo", "PBI del Perú en dólares (World Development Indicators)", "Banco Mundial",
     "https://data.worldbank.org/indicator/NY.GDP.MKTP.CD?locations=PE", "Tope para comprobar las pérdidas en dólares",
     ("memoria",), "CC BY 4.0"),
    ("desinventar-guia", "calculo", "DesInventar Methodological Guide 8.1.9 (2009)", "UNDRR / Corporación OSSO",
     "https://preparecenter.org/wp-content/uploads/2021/04/DesInventar_MethodologicalGuide_8.1.9.pdf",
     "Unidades de cada columna de DesInventar", ("memoria",), "Se cita; no se redistribuye"),
    ("era5-land", "calculo", "ERA5-Land: temperatura habitual por distrito, tomada del Observatorio de Clima y Salud del CDC Perú",
     "Copernicus Climate Change Service, ECMWF", "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
     "Modelo de dengue por distrito: en qué época del año favorece al zancudo", _TABLERO, "CC BY 4.0"),
    ("bom-soi", "calculo", "SOI mensual en escala Troup, copia archivada", "Bureau of Meteorology (Australia)",
     "http://www.bom.gov.au/climate/enso/soi/", "Validar el SOI que calcula el observatorio; no se publica", (),
     "No se republica"),
    ("pmel-tao", "calculo", "Profundidad de la isoterma de 20 °C de las boyas TAO", "NOAA / PMEL",
     "https://www.pmel.noaa.gov/gtmba/", "Validar una vez el cálculo de la termoclina; no se publica", (),
     "Dominio público (EE. UU.)"),
    ("internet-archive", "calculo", "Wayback Machine", "Internet Archive", "https://web.archive.org/",
     "Copia de respaldo cuando una fuente no responde", (), "Cada copia conserva las condiciones de su fuente"),
    ("french-mechler-2020", "estudios", "Root causes of recurrent catastrophe: the political ecology of El Niño-related disasters "
     "in Peru (2020)", "French, Mechler et al., IJDRR", "https://www.preventionweb.net/quick/49809", "Contexto de los daños",
     ("memoria",), "Se cita"),
    ("french-mechler-2017", "estudios", "Managing El Niño risks under uncertainty in Peru (2017)", "French y Mechler, IIASA",
     "https://pure.iiasa.ac.at/id/eprint/14849/", "Contexto de los daños", ("memoria",), "Se cita"),
    ("yglesias-2023", "estudios", "Coastal El Niño 2017 in Peru: impacts and lessons (2023)", "Yglesias-González et al., PLoS ONE",
     "https://pmc.ncbi.nlm.nih.gov/articles/PMC10522041/", "Impactos de los eventos pasados", ("", "historia", "memoria"), "CC BY"),
    ("iset-2017", "estudios", "Learning from El Niño Costero 2017", "Venkateswaran, MacClune y Enríquez, ISET",
     "https://www.i-s-e-t.org/learning-from-el-nino-costero-2017", "Contexto de los daños", ("memoria",), "Se cita"),
    ("caf-2000", "estudios", "Las lecciones de El Niño: Perú (2000)", "CAF",
     "https://dipecholac.net/docs/files/994-las-lecciones-de-el-nino.pdf", "Contexto de los daños", ("memoria",), "Se cita"),
    ("undrr-gar15", "estudios", "Informe de evaluación global GAR15: riesgo extensivo e intensivo (2015)", "UNDRR",
     "https://preventionweb.net/english/hyogo/gar/2015/en/home/GAR_2015/GAR_2015_93.html", "Cómo leer los indicadores",
     ("memoria",), "Se cita"),
    ("emdat-sesgos", "estudios", "Sesgos conocidos de las bases de desastres", "EM-DAT",
     "https://doc.emdat.be/docs/known-issues-and-limitations/specific-biases/", "Límites de los registros", ("memoria",), "Se cita"),
    ("fao-composicion-1953", "estudios", "Tablas de composición de alimentos para uso internacional (1953): cuánto se bota al pelar", "FAO",
     "https://www.fao.org/4/X5557E/x5557e0h.htm", "Qué se come en lugar de la papa, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Se cita"),
    ("ins-papa-2026", "estudios", "El INS recomienda alternar la papa con camote, yuca, olluco o plátano (diciembre de 2026)", "El Peruano, con el INS",
     "https://elperuano.pe/noticia/311090-subio-el-precio-de-la-papa-ins-recomienda-reemplazarla-por-camote-yuca-oca-mashua-olluco-chuno-y-platano",
     "Qué se come en lugar de la papa, en la ruta de los alimentos del tablero estratégico", _TABLERO, "Se cita"),
    ("pircc-2017", "estudios", "Plan Integral de Reconstrucción con Cambios, versión para consulta (2017)",
     "Autoridad para la Reconstrucción con Cambios",
     "https://elregionalpiura.com.pe/web-pdf/Plan-Integral-de-Reconstruccion-con-Cambios-18082017.pdf",
     "Departamentos del Niño Costero 2017 y registros curados", ("memoria",), PUBLICA),
]

KIND = {"gobierno": "entidad del Estado", "diario": "diario", "radio": "radio", "tv": "televisión", "digital": "medio digital",
        "agregador": "buscador", "organismo": "organismo"}
MEMORIA_USE = {
    "eventos": "Registros de desastres", "complemento": "Cifras de daños y punto de cada emergencia",
    "emergencias": "Reportes de emergencia", "prensa": "Notas de prensa que corroboran o agregan un registro",
    "hemeroteca": "Periódicos antiguos que corroboran un registro", "prevencion": "Declaratorias, evaluaciones y llamamientos",
    "contexto": "Peligro identificado hoy por distrito", "referencia": "Nombre, código y atributos de cada distrito",
}
#: Quién produce lo que baja una fuente de la Memoria, cuando el nombre del catálogo empieza por el producto.
MEMORIA_INSTITUTION = {
    "desinventar-per": "UNDRR / Corporación OSSO", "sinpad-2016-2018": "INDECI (copia de terceros en ArcGIS Online)",
    "sinpad-api": "INDECI", "sinpad-geosinpad": "INDECI", "coen-reportes": "INDECI (COEN)", "ana-puntos-criticos": "ANA / CENEPRED",
    "ipress-2023": "MINSA / CENEPRED", "glof-base-mundial": "Universidad de Potsdam", "ifrc-llamamientos": "Cruz Roja (IFRC)",
    "curado": "Informes, estudios y prensa, cada registro con su cita", "ubigeo-aumentado": "INEI y PNUD, compilado por J. M. Castagnetto",
}


def _lower(label: str) -> str:
    """En minúscula dentro de una frase, salvo el nombre propio («El Niño / La Niña»)."""
    return label if label.startswith("El Niño") else label.lower()


def _host(url: str) -> str:
    return urlsplit(url).netloc


def _row(e: Entry, group: str, use: str, views, license_: str) -> dict:
    """Una fila desde una entrada del registro. ``mirrors``: los otros servidores que dan lo mismo."""
    hosts = {_host(u) for u in e.alt_urls} - {_host(e.url)}
    row = {"id": e.id.removeprefix("news-"), "group": group, "name": e.name, "institution": e.institution,
           "url": e.home or e.url, "data": e.url, "use": use, "views": list(views), "license": license_}
    return row | ({"mirrors": sorted(hosts)} if hosts else {})


def _alert_row(e: Entry, feed) -> dict:
    from .boletin import FEN_HAZARDS
    from .news import HAZARD_LABELS

    views = _TODO_ALERTA if set(feed.covers) & set(FEN_HAZARDS) else _COSTA
    # «sismo» ya se llama «Sismos y tsunamis»: no se repite «tsunami» al lado.
    what = ", ".join(_lower(HAZARD_LABELS.get(h, h)) for h in feed.covers if h != "tsunami" or "sismo" not in feed.covers)
    return _row(e, "alertas", f"Avisos de: {what}", views, LICENSES.get(e.institution, PUBLICA))


def _news_row(e: Entry, feed) -> dict:
    from .boletin import DEP_NAMES

    if feed.kind == "agregador":
        group = "busquedas"
    elif feed.kind in ("gobierno", "organismo"):
        group = "estado"
    else:
        group = "regionales" if feed.department else "medios"
    where = DEP_NAMES.get(feed.department or "") or ("Perú" if feed.region == "peru" else "mundo")
    return _row(e, group, f"Noticias · {KIND.get(feed.kind, feed.kind)} · {where}", ("noticias",), CITA)


def _daily() -> list[dict]:
    """Lo que se pide en cada corrida, desde el registro."""
    from .news import FEED_BY_ID

    rows = []
    for e in _source_entries():
        use, views = SOURCE_USE[e.id]
        rows.append(_row(e, "indices", use, views, LICENSES.get(e.institution, PUBLICA)))
    for e in [*_report_entries(), *_escenario_entries()]:
        group, use, views = REPORT_USE[e.id]
        rows.append(_row(e, group, use, views, PUBLICA))
    for e in _feed_entries():
        feed = FEED_BY_ID[e.id.removeprefix("news-")]
        rows.append((_alert_row if feed.covers else _news_row)(e, feed))
    for e in _collector_entries(set()):
        if e.url in _COLLECTOR_READERS:  # las demás páginas del recolector solo se archivan
            name, use = _PERU[e.url]
            rows.append(_row(e, "alertas", use, _TODO_ALERTA, PUBLICA) | {"name": name})
    return rows


def _memoria_institution(f: dict) -> str:
    return MEMORIA_INSTITUTION.get(f["id"]) or f.get("medio") or re.split(r":|,| \(", f["nombre"])[0]


def _memoria_url(f: dict) -> str:
    """La página de la fuente; vacía si es el propio repositorio (el sitio en Cloudflare no lo enlaza)."""
    url = f.get("pagina") or f.get("url") or ""
    return "" if REPO in url else url


def _memoria(path: Path = HISTORICO) -> list[dict]:
    rows = []
    for f in json.loads(path.read_text(encoding="utf-8"))["fuentes"]:
        kind = f.get("tipo") or "eventos"
        row = {"id": f"memoria-{f['id']}", "group": "territorio" if kind == "referencia" else "memoria", "name": f["nombre"],
               "institution": _memoria_institution(f), "url": _memoria_url(f), "use": MEMORIA_USE[kind], "views": ["memoria"], "license": f["licencia"]}
        extra = {"coverage": f.get("cobertura"), "retrievedAt": f.get("obtenido")}
        rows.append(row | {k: v for k, v in extra.items() if v})
    return rows


def entries() -> list[dict]:
    """Todas las fuentes, sin estado, en el orden de los grupos."""
    keys = ("id", "group", "name", "institution", "url", "use", "views", "license")
    fixed = [dict(zip(keys, f)) | {"views": list(f[6])} | ({"mirrors": SERVIDOR[f[0]]} if f[0] in SERVIDOR else {}) for f in FIJAS]
    order = {g[0]: i for i, g in enumerate(GROUPS)}
    return sorted([*_daily(), *_memoria(), *fixed], key=lambda r: order[r["group"]])


def _source_state(h: dict) -> dict:
    """El estado de una fuente de índices. La copia de un recolector no es la fuente respondiendo."""
    status = h.get("status")
    channel = str(h.get("channel") or "")
    if status == "ok" and channel == "previous-publication":
        state = "kept"
    elif status == "ok":
        state = "copy" if channel.startswith("relay-") else "ok"
    else:
        state = {"archive": "copy", "carried": "kept"}.get(status, "down")
    return {"state": state, "retrievedAt": (state == "copy" and h.get("archivedAt")) or h.get("retrievedAt")}


def _unread_feed(st: dict, earlier: bool) -> dict:
    """Un feed sin lectura: «no respondió» solo si se pidió, o si su servidor ya había fallado en la corrida
    (``omitted: host``). Sin fecha de obtención: no se obtuvo nada; si el pedido es de otra corrida, su fecha."""
    if st.get("skipped") == "robots":
        return {"state": "skip"}
    unasked = st.get("skipped") or str(st.get("error") or "").startswith("omitido:")
    if st.get("omitted") != "host" and (st.get("omitted") or unasked):
        return {"state": "unasked"}
    return {"state": "down", "askedAt": st.get("checkedAt") if earlier else None}


def _feed_state(st: dict, carried_doc: bool = False) -> dict:
    """``carried_doc``: los estados son los de la publicación anterior (``carriedFrom``): nada se pidió ahora."""
    earlier = carried_doc or bool(st.get("carried"))
    if not st.get("ok"):
        return _unread_feed(st, earlier)
    live = "earlier" if earlier else "ok" if st.get("active") else "quiet"
    return {"state": "copy" if st.get("channel") else live, "retrievedAt": st.get("copyAt") or st.get("checkedAt"),
            "latest": st.get("latest")}


def _document_states(official: dict, bsobp: Optional[dict], escenario: Optional[dict]) -> dict[str, dict]:
    """De los documentos no se publica si su listado respondió, sino cuál es el último que se leyó."""
    out = {}
    informe = (official.get("enfen") or {}).get("informe") or {}
    if informe.get("number"):
        out["enfen-informes"] = {"read": f"Informe N° {informe['number']}", "retrievedAt": informe.get("retrievedAt")}
    listed = ((bsobp or {}).get("bulletins") or [{}])[0]
    if listed.get("number"):
        out["imarpe-repositorio-bsobp"] = {"read": f"Boletín N° {listed['number']}-{listed.get('year')}",
                                           "latest": listed.get("issued")}
    sc = (escenario or {}).get("scenario") or {}
    if sc.get("id"):
        out["cenepred-sigrid-escenarios"] = {"read": f"Escenario {sc['id']}, de {sc.get('from')} a {sc.get('until')}"}
    return out


def _states(health: list[dict], news_dash: Optional[tuple], *documents) -> dict[str, dict]:
    """Por fuente, lo que midió esta corrida. ``news_dash``: (``news/feeds.json``, ``news/clusters.json``) o ``None``."""
    news = news_dash[0] if news_dash else {}
    states = {h["id"]: _source_state(h) for h in health}
    states |= {f["id"]: _feed_state(f, bool(news.get("carriedFrom"))) for f in news.get("feeds") or [] if f.get("id")}
    return states | _document_states(*documents)


def build(health: list[dict], news_dash: Optional[tuple], official: dict, bsobp: Optional[dict] = None,
          escenario: Optional[dict] = None) -> dict:
    """El catálogo con el estado que midió esta corrida."""
    states = _states(health, news_dash, official, bsobp, escenario)
    rows = [r | {k: v for k, v in states.get(r["id"], {}).items() if v} for r in entries()]
    groups = [{"id": i, "title": t, "note": n, "count": sum(1 for r in rows if r["group"] == i)} for i, t, n in GROUPS]
    return {"schema": SCHEMA, "total": len(rows), "views": VIEWS, "groups": groups, "sources": rows}


STATE_TEXT = {"ok": "respondió", "copy": "copia de respaldo", "kept": "último dato válido", "quiet": "responde, sin publicaciones recientes",
              "earlier": "lectura anterior: no se pidió en esta corrida", "unasked": "no se pidió en esta corrida",
              "down": "no respondió", "skip": "no se pide: su robots.txt no lo permite"}


def csv_text(doc: dict) -> str:
    title = {g["id"]: g["title"] for g in doc["groups"]}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["grupo", "institucion", "fuente", "uso", "pestanas", "enlace", "condiciones", "estado", "obtenido", "id"])
    for r in doc["sources"]:
        w.writerow([title[r["group"]], r["institution"], r["name"], r["use"], "; ".join(VIEWS[v] for v in r["views"]), r["url"],
                    r["license"], STATE_TEXT.get(r.get("state", ""), ""), r.get("retrievedAt", ""), r["id"]])
    return buf.getvalue()


def publish(tmp: Path, dump: Callable[[str, dict], None], log, *args) -> None:
    """Escribe el catálogo en la publicación. Nunca la detiene: sin él, la página dice que no está disponible."""
    try:
        doc = build(*args)
        text = csv_text(doc)
    except Exception as exc:  # noqa: BLE001
        log.add("error", "catalogo-fuentes", "build", "catalogo-exception", f"{type(exc).__name__}: {exc}"[:300])
        return
    dump(FILE, doc)
    (tmp / CSV_FILE).write_text(text, encoding="utf-8")
