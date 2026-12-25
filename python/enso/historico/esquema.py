"""Columnas del catálogo histórico y clasificación de peligros.

Las 13 primeras columnas son las que pidió el equipo de prevención de desastres para su tablero, con
sus nombres exactos; las demás son metadatos para análisis de recurrencia y riesgo, procedencia y
calidad. Todas las filas tienen todas las columnas (vacías si la fuente no da el dato: nunca se
inventa un valor; ``0`` significa «la fuente dice cero» solo en las columnas de impacto con
``ImpactoReportado = si``).
"""

from __future__ import annotations

import re
from typing import Optional

from ..geo import key

__all__ = ["key"]

#: Columnas del tablero del equipo de prevención (nombres exactos, en este orden).
TEAM_COLUMNS = [
    "Date", "DangerType", "Ubicacion", "Distrito", "Provincia", "Departamento", "Descripción",
    "DuraciónEvento", "Ubigeo", "TipoEvento", "Fuente", "Latitud", "Longitud",
]

#: Metadatos del observatorio.
EXTRA_COLUMNS = [
    "Id",                  # estable: <origen>-<id en la fuente>
    "Origen",              # desinventar | curado | …
    "IdFuente",            # identificador del registro en su fuente
    "FechaFin",            # Date + duración − 1, si se conoce la duración
    "PrecisionFecha",      # dia | mes | anio
    "Anio", "Mes",
    "AnioHidrologico",     # julio a junio: «1997-98»; agrupa la temporada de lluvias completa
    "GrupoPeligro",        # hidrometeorologico | climatologico | geologico-hidro | biologico
    "PeligroFuente",       # el tipo tal como lo nombra la fuente
    "DangerTypeMetodo",    # fuente | texto | causa | por-omision
    "CausaFuente",         # la causa tal como la nombra la fuente
    "NivelUbigeo",         # distrito | provincia | departamento
    "PrecisionGeo",        # coordenada-fuente | centro-poblado | cuerpo-de-agua | capital-distrito | interior-distrito | capital-provincia | capital-departamento
    "PuntoFuente",         # qué se hizo con el punto de la fuente: en-el-lugar | por-defecto-capital | por-defecto-repetido | fuera-del-area
    "Lugar",               # centro(s) poblado(s) oficiales (INEI, IGN) que nombra la fuente, dentro del distrito
    "LugarCodigo",         # código de centro poblado del INEI (10 dígitos) del primero
    "CuerpoAgua",          # río(s), quebrada(s), laguna(s), nevado(s) o abra(s) de la Carta Nacional del IGN que nombra la fuente, dentro del distrito
    "RadioKm",             # incertidumbre del punto de un centro poblado o de un cuerpo de agua
    "Cuenca", "CuencaCodigo",  # unidad hidrográfica de la ANA (Pfafstetter) del punto, o del distrito si cae casi entero en una
    "Region",              # macrorregión INEI (Norte, Centro, Sur, Oriente, Lima Metropolitana)
    "AltitudCapital",      # m s. n. m. de la capital del distrito
    "FaseENSO",            # El Niño costero | La Niña costera | Neutro (ICEN del mes)
    "EventoENSO",          # «El Niño costero 1997-98 (extraordinario)»
    "ICEN", "ONI",         # valor del mes (°C)
    "AtribucionENSO",      # fuente | curado | ventana-icen | pendiente | ninguna
    "Fallecidos", "Desaparecidos", "Heridos", "Afectados", "Damnificados", "Evacuados", "Reubicados",
    "Desplazados",         # personas desplazadas según el IDMC (calculadas de las viviendas inhabitables del INDECI)
    "ViviendasDestruidas", "ViviendasAfectadas", "HectareasCultivo", "KmVias", "CentrosEducativos",
    "CentrosSalud", "PerdidasUSD",
    "ImpactoReportado",    # si | no | sin leer
    "ImpactoEnTotales",    # si | no (resumen curado de un área y evento que otra fuente ya detalla: no se suma dos veces)
    "AreaCifras",          # UBIGEO del área mayor de la que son las cifras de daños, no las de víctimas (conciliacion.py)
    "Conciliacion",        # cifra-de-area | homonimo | duplicado | consolidado | transcripcion | tope-poblacion («; »)
    "CifrasFuente",        # el valor de la fuente de lo que cambió la conciliación («Afectados=11705»)
    "FuenteCita",          # la cita original (periódico y fecha, INDECI…) en texto legible
    "Licencia",
    "Confianza",           # alta | media | baja (resumen de la calidad de fecha, lugar y tipo)
    "FechaTipo",           # evento | informe (del primer reporte) | publicacion (de la nota) | texto (la que cita la nota)
    "Corroboracion",       # cuántos reportes o notas de otras fuentes cuentan el mismo evento (enlace.link)
    "OrigenesCorroboran",  # de qué fuentes son (coen, prensa…)
    "FuentesAdicionales",  # sus enlaces, separados por « | » (hasta 10)
]

COLUMNS = TEAM_COLUMNS + EXTRA_COLUMNS

#: ``ImpactoReportado`` de una fila cuyo reporte trae un cuadro de daños que el lector no entendió, y lo que dice la fila.
UNREAD = "sin leer"
UNREAD_NOTE = "Nuestro programa no pudo leer el cuadro de daños del reporte del COEN: sus cifras no están en esta fila."
#: Y si la fila ya tiene las cifras de otra fuente o de otro reporte.
UNREAD_TOO = "Además, nuestro programa no pudo leer el cuadro de daños de un reporte del COEN: esas cifras no están en esta fila."
#: Un reporte con la ficha «SI/NO» marcada y sin cantidades: la fuente no da cifras, pero tampoco dice que no hubo daños.
MARKED_NOTE = "El reporte del COEN marca daños, pero no dice cuántos."
#: Una cifra de cultivos, cobertura natural o vías que el cuadro da sin su unidad.
NO_UNIT_NOTE = "El cuadro del COEN trae otra cifra sin decir si son hectáreas, metros o unidades: no está en esta fila."
#: El INDECI anota a quienes enferman por el frío como lesionados («han sufrido afectación a la salud», manual EDAN de 2018)
#: o como afectados: la fila lo dice, para que no se lean como heridos por un golpe.
ILLNESS_NOTE = ("El reporte habla de infecciones respiratorias (IRAS): el INDECI cuenta a quienes enferman como lesionados o "
                "afectados.")
#: Diccionario de datos (``diccionario.csv``, para cargar el catálogo en un tablero): columna → (tipo, qué dice,
#: valores o regla de llenado). El porcentaje de filas con dato, total y por fuente, lo calcula la construcción.
_NOT_ZERO = "Vacío no es cero: la fuente no lo reporta, o su reporte no se ha descargado o no se pudo leer (ImpactoReportado)"
_IMPACT_DOC = ("entero", "{} según la fuente", _NOT_ZERO)
COLUMN_DOCS = {
    "Date": ("fecha AAAA-MM-DD", "Fecha de inicio del evento (o de publicación, ver FechaTipo)",
             "Si la fuente solo da el mes, el día 01; si solo el año, el 01-01 (ver PrecisionFecha)"),
    "DangerType": ("texto", "Tipo de peligro, con el vocabulario del tablero del equipo",
                   "Uno de los valores de DANGER_TYPES; «Inundacion» = la fuente no dice si fue fluvial o pluvial"),
    "Ubicacion": ("texto", "El lugar más fino que da la fuente (sector, caserío, localidad, punto crítico)",
                  "Vacío si la fuente solo da el distrito (el SINPAD desde 2019 no da más)"),
    "Distrito": ("texto", "Nombre oficial del INEI", "Vacío si el registro es de provincia o departamento"),
    "Provincia": ("texto", "Nombre oficial del INEI", "Vacío si el registro es de todo un departamento"),
    "Departamento": ("texto", "Nombre oficial del INEI", "Siempre lleno"),
    "Descripción": ("texto", "Qué pasó, con la causa y los daños que describe la fuente",
                    "Las notas de prensa traen un extracto de hasta 200 caracteres y el enlace"),
    "DuraciónEvento": ("entero (días)", "Duración del evento", "Solo si la fuente la da; vacío si no (no se estima)"),
    "Ubigeo": ("texto (6, 4 o 2 dígitos)", "Código vigente del INEI del área del registro",
               "6 = distrito, 4 = provincia, 2 = departamento (ver NivelUbigeo). Léalo como texto: lleva ceros a la "
               "izquierda («010101»)"),
    "TipoEvento": ("texto", "Evento ENSO o temporada a la que pertenece",
                   "FEN 1997-98, Niño Costero 2017, Ciclón Yaku 2023…; fuera de ellos, Temporada de lluvias, Temporada "
                   "de heladas y friaje o Sin asociación ENSO; ICEN pendiente si el mes es posterior al último ICEN "
                   "publicado y la fuente no atribuye el evento a El Niño o La Niña (ver AtribucionENSO)"),
    "Fuente": ("URL", "Enlace al registro en su fuente o a la fuente",
               "Siempre lleno; enlaza a la fuente cuando no tiene una página por registro (DesInventar, capas de ArcGIS)"),
    "Latitud": ("decimal (grados)", "Punto de la fuente si cae en el distrito asignado y no es un punto por defecto; "
                "si no, el centro poblado que nombra la fuente; si no, el río, la quebrada o la laguna que nombra (si su "
                "tramo en el distrito es corto); si no, la capital del área",
                "Ver PrecisionGeo. Las filas de provincia o departamento llevan la capital de la provincia o del "
                "departamento: en un mapa de puntos se agrupan en las capitales y no son el lugar exacto"),
    "Longitud": ("decimal (grados)", "Igual que Latitud", "Ver PrecisionGeo"),
    "Id": ("texto", "Identificador estable del registro", "<origen>-<id en la fuente>; no se repite"),
    "Origen": ("texto", "Fuente del registro",
               "desinventar, sinpad, coen, idmc, prensa, hemeroteca, glof, nasa-glc, curado. Las filas del IDMC que "
               "quedan son las que no tienen gemela en el SINPAD: casi todas por departamento y mes, resúmenes de "
               "desplazamiento más que eventos"),
    "IdFuente": ("texto", "Identificador del registro en su fuente", ""),
    "FechaFin": ("fecha AAAA-MM-DD", "Último día del evento", "Date + DuraciónEvento − 1, si se conoce la duración"),
    "PrecisionFecha": ("texto", "Qué tan precisa es Date", "dia, mes o anio"),
    "Anio": ("entero", "Año calendario de Date", ""),
    "Mes": ("entero", "Mes de Date", "Vacío si solo se sabe el año"),
    "AnioHidrologico": ("texto", "Temporada de julio a junio («1997-98»)", "Vacío si solo se sabe el año"),
    "GrupoPeligro": ("texto", "Grupo del peligro", "hidrometeorologico, climatologico, geologico-hidro, biologico"),
    "PeligroFuente": ("texto", "El tipo de peligro tal como lo nombra la fuente", ""),
    "DangerTypeMetodo": ("texto", "Cómo se eligió DangerType",
                         "fuente (la fuente lo dice), texto (por la descripción), causa, por-omision"),
    "CausaFuente": ("texto", "La causa tal como la nombra la fuente", ""),
    "NivelUbigeo": ("texto", "Nivel del área del registro", "distrito, provincia o departamento"),
    "PrecisionGeo": ("texto", "De dónde salen Latitud y Longitud",
                     "coordenada-fuente (el punto que da la fuente, dentro del distrito; no la capital ni un punto que la "
                     "fuente repite para todo el distrito), centro-poblado (el centro poblado que nombra la fuente: INEI "
                     "2017 o IGN, ver Lugar y RadioKm), cuerpo-de-agua (el río, la quebrada, la laguna, el nevado o el "
                     "abra que nombra la fuente, sobre su tramo en el distrito: Carta Nacional 1:100 000 del IGN, ver "
                     "CuerpoAgua y RadioKm), capital-distrito, interior-distrito (un punto dentro del distrito, lejos de "
                     "sus bordes: el nomenclátor no trae su capital), capital-provincia o capital-departamento"),
    "PuntoFuente": ("texto", "Qué se hizo con el punto (coordenadas) que dio la fuente",
                    "en-el-lugar (se usa: PrecisionGeo = coordenada-fuente), por-defecto-capital (era la capital del "
                    "distrito, la provincia o el departamento: la fuente lo pone cuando no hay un punto de campo), "
                    "por-defecto-repetido (la fuente repite ese punto en 5 filas o más del distrito sin que sea un centro "
                    "poblado), fuera-del-area (no cae en el área del registro); vacío si la fuente no da un punto"),
    "Lugar": ("texto", "Centro(s) poblado(s) oficiales que nombra la fuente (Ubicacion o Descripción), dentro del distrito",
              "Nombre del INEI o del IGN; varios separados por « · ». Vacío si la fuente no nombra uno que exista en el "
              "distrito, o si el nombre se repite en el distrito (homónimos: no se adivina)"),
    "LugarCodigo": ("texto (10 dígitos)", "Código de centro poblado del INEI del primer Lugar",
                    "Léalo como texto. Vacío si el lugar viene solo del IGN, sin código"),
    "CuerpoAgua": ("texto", "Río(s), quebrada(s), laguna(s), nevado(s) o abra(s) que nombra la fuente, dentro del distrito",
                   "Nombre de la Carta Nacional 1:100 000 del IGN; varios separados por « · ». Solo si el texto lo "
                   "presenta como tal («río», «quebrada», «laguna»…) y existe en el distrito"),
    "RadioKm": ("decimal (km)", "Incertidumbre del punto cuando PrecisionGeo es centro-poblado o cuerpo-de-agua",
                "Centro poblado: 1 km (5 km si el INEI y el IGN lo ubican a más de 5 km); con varios lugares, la distancia "
                "del punto medio al más lejano más 1 km. Cuerpo de agua: la distancia del punto al extremo más lejano de "
                "su tramo en el distrito (hasta 10 km)"),
    "Cuenca": ("texto", "Unidad hidrográfica de la ANA (cuenca o intercuenca, Pfafstetter)",
               "La del punto si PrecisionGeo es coordenada-fuente, centro-poblado o cuerpo-de-agua; si no, la del río o la "
               "quebrada que nombra la fuente (si el 60 % o más de su tramo en el distrito está en una), o la del distrito cuando el 80 % "
               "o más de él está en una sola; vacío en las demás"),
    "CuencaCodigo": ("texto", "Código Pfafstetter de la ANA de la Cuenca", "Léalo como texto"),
    "Region": ("texto", "Macrorregión del INEI", "Norte, Centro, Sur, Oriente, Lima Metropolitana"),
    "AltitudCapital": ("entero (m s. n. m.)", "Altitud de la capital del distrito", ""),
    "FaseENSO": ("texto", "Fase costera del mes según el ICEN", "El Niño costero, La Niña costera, Neutro"),
    "EventoENSO": ("texto", "Evento del ICEN en curso ese mes", "«El Niño costero 1997-98 (extraordinario)»"),
    "ICEN": ("decimal (°C)", "Índice Costero El Niño del mes (ENFEN/IGP)", "Vacío si solo se sabe el año"),
    "ONI": ("decimal (°C)", "Índice Oceánico El Niño del mes (NOAA/CPC)", "Vacío si solo se sabe el año"),
    "AtribucionENSO": ("texto", "De dónde sale TipoEvento",
                       "fuente, curado, ventana-icen (la fecha cae en un evento del ICEN), pendiente (el ICEN del mes "
                       "aún no se publica) o ninguna; que un registro caiga en un Niño no prueba que el Niño lo causó"),
    **{c: (_IMPACT_DOC[0], _IMPACT_DOC[1].format(c), _IMPACT_DOC[2]) for c in (
        "Fallecidos", "Desaparecidos", "Afectados", "Damnificados", "Evacuados", "Reubicados",
        "ViviendasDestruidas", "ViviendasAfectadas", "CentrosEducativos", "CentrosSalud")},
    "Heridos": ("entero", "Personas heridas o lesionadas según la fuente",
                f"{_NOT_ZERO}. El INDECI (COEN y SINPAD) cuenta como lesionada a toda persona con daños a la salud: en "
                "heladas, friajes, granizadas y nevadas incluye a quienes tienen infecciones respiratorias (IRAS)"),
    "Desplazados": ("entero", "Personas desplazadas según el IDMC (calculadas de las viviendas inhabitables del INDECI)",
                    "Vacío = la fuente no lo reporta"),
    "HectareasCultivo": ("decimal", "Hectáreas de cultivo o cobertura natural dañadas", _NOT_ZERO),
    "KmVias": ("decimal", "Kilómetros de vías dañadas", _NOT_ZERO),
    "PerdidasUSD": ("decimal", "Pérdidas en dólares según la fuente", "Vacío = la fuente no lo reporta"),
    "ImpactoReportado": ("texto", "Si la fila tiene alguna cifra de daños de la fuente",
                         f"si; no = la fuente no da cifras, solo las da de daños que el catálogo no guarda (ganado, canales, puentes, "
                         f"aulas) o su reporte todavía no se ha descargado (casi todos los del COEN anteriores a 2025); {UNREAD} = nuestro programa no pudo leer el cuadro de daños del reporte del COEN. "
                         "Ni «no» ni «sin leer» quieren decir que no hubo daños: vea el reporte (Fuente o FuentesAdicionales). "
                         "Solo está en el catálogo completo (ZIP), no en el CSV de un filtro"),
    "ImpactoEnTotales": ("texto", "Si los impactos de la fila entran a las sumas",
                         "si; no = resumen curado de un área y evento que otra fuente ya detalla, o ficha con las "
                         "mismas cifras que otra (Conciliacion = duplicado): no se suma dos veces"),
    "AreaCifras": ("texto (UBIGEO)", "Área a la que corresponden las cifras de daños de la fila (personas, viviendas, "
                   "hectáreas, vías, locales y pérdidas; no fallecidos, desaparecidos ni heridos), si es mayor que la "
                   "de la fila (la fuente dio la cifra de la provincia, del departamento o de un valle en un distrito)",
                   "Vacío = la de la fila. Al sumar por área, esas cifras cuentan en AreaCifras y en las áreas que la "
                   "contienen, no en las menores; ver conciliaciones.csv"),
    "Conciliacion": ("texto", "Cómo se concilió una cifra que no cuadraba: más personas que la población del área en "
                     "el año del evento (INEI), más viviendas que su mayor población, más hectáreas que su superficie, "
                     "pérdidas en dólares que no cuadran con el tipo de cambio de la propia fuente, o la misma cifra "
                     "en otra fila",
                     "cifra-de-area (la cifra es del área de AreaCifras), homonimo (la fila pasó al departamento o la "
                     "provincia del mismo nombre), duplicado (la cifra está en otra fila: se cuenta una vez), "
                     "consolidado (total cuyas partes tienen filas: cuenta el resto), transcripcion (error de copia, "
                     "corregido con la propia fuente) o tope-poblacion (se cuenta toda la población); varias se separan "
                     "con «; »; vacío = no hizo falta. Unas las investigó el proyecto (conciliaciones.yaml) y otras "
                     "las aplica una regla; el método, el motivo y la evidencia de cada fila están en "
                     "conciliaciones.csv"),
    "CifrasFuente": ("texto", "El valor de la fuente de lo que cambió la conciliación",
                     "«Columna=valor» separados por «; » (Ubigeo si la fila cambió de área); vacío = nada cambió"),
    "FuenteCita": ("texto", "La cita original legible (institución, periódico y fecha…)", ""),
    "Licencia": ("texto", "Condiciones de uso de la fuente", "Ver docs/atribucion-licencias.md"),
    "Confianza": ("texto", "Resumen de la calidad de fecha, lugar y tipo",
                  "alta (distrito, día y tipo de la fuente o del texto), media (provincia o mejor y mes), baja (el "
                  "resto); nunca alta si la fecha es la de un reporte o una publicación (FechaTipo)"),
    "FechaTipo": ("texto", "De qué es la fecha Date",
                  "evento; informe (primer reporte del COEN); publicacion (de la nota); texto (la que cita la nota)"),
    "Corroboracion": ("entero", "Cuántos reportes o notas de otras fuentes cuentan el mismo evento", ""),
    "OrigenesCorroboran": ("texto", "De qué fuentes son esos reportes o notas", "Separados por coma"),
    "FuentesAdicionales": ("texto", "Sus enlaces", "Separados por « | », hasta 10"),
}
assert set(COLUMN_DOCS) == set(COLUMNS), set(COLUMNS) ^ set(COLUMN_DOCS)
IMPACT_COLUMNS =["Fallecidos", "Desaparecidos", "Heridos", "Afectados", "Damnificados", "Evacuados", "Reubicados",
                  "Desplazados", "ViviendasDestruidas", "ViviendasAfectadas", "HectareasCultivo", "KmVias", "CentrosEducativos",
                  "CentrosSalud", "PerdidasUSD"]

#: Columnas que cuentan lo mismo de otra manera: quien es damnificado en un reporte puede ser afectado en otro, y una
#: vivienda inhabitable, destruida. Dos reportes de una emergencia no se mezclan dentro de un grupo.
SAME_THING = [("Afectados", "Damnificados", "Evacuados", "Reubicados", "Desplazados"),
              ("ViviendasDestruidas", "ViviendasAfectadas"), ("Fallecidos", "Desaparecidos")]
#: A quien enferma, un reporte lo cuenta como lesionado y otro como afectado.
SAME_SICK = ("Heridos", "Afectados")

#: Nombre legible de cada columna de impacto (para descripciones).
IMPACT_LABELS = {
    "Fallecidos": "fallecidos", "Desaparecidos": "desaparecidos", "Heridos": "heridos", "Afectados": "personas afectadas",
    "Damnificados": "damnificados", "Evacuados": "evacuados", "Reubicados": "reubicados", "Desplazados": "desplazados",
    "ViviendasDestruidas": "viviendas destruidas o colapsadas", "ViviendasAfectadas": "viviendas afectadas o inhabitables",
    "HectareasCultivo": "hectáreas de cultivo o cobertura natural", "KmVias": "km de vías",
    "CentrosEducativos": "locales educativos", "CentrosSalud": "establecimientos de salud", "PerdidasUSD": "pérdidas (US$)",
}

# ---------------------------------------------------------------------------
# Peligros
# ---------------------------------------------------------------------------
#: Vocabulario de DangerType: los valores del equipo (sin tildes, como su tablero) y los adicionales
#: necesarios para no forzar un tipo que la fuente no dice. Valor → (grupo, código IRDR).
DANGER_TYPES = {
    "Inundacion fluvial": ("hidrometeorologico", "HY-FL-RIV"),
    "Inundacion pluvial": ("hidrometeorologico", "HY-FL-FLA"),
    "Inundacion": ("hidrometeorologico", "HY-FL"),
    "Desborde de rio": ("hidrometeorologico", "HY-FL-RIV"),
    "Huayco/Alud": ("geologico-hidro", "HY-MM-DEB"),
    "Deslizamiento": ("geologico-hidro", "HY-MM-LAN"),
    "Lluvias intensas": ("hidrometeorologico", "MET-CS-RAI"),
    "Oleaje anomalo": ("hidrometeorologico", "HY-WA-SWE"),
    "Erosion costera": ("hidrometeorologico", "HY-WA"),
    "Nevada": ("hidrometeorologico", "MET-ET-SEV"),
    "Granizada": ("hidrometeorologico", "MET-CS-HAI"),
    "Helada/Friaje": ("climatologico", "MET-ET-CW"),
    "Ola de calor": ("climatologico", "MET-ET-HW"),
    "Vientos fuertes": ("hidrometeorologico", "MET-CS-WIN"),
    "Tormenta electrica": ("hidrometeorologico", "MET-CS-LIG"),
    "Tormenta": ("hidrometeorologico", "MET-CS"),  # la fuente no dice si fue lluvia, viento o rayos
    "Sequias": ("climatologico", "CLI-DR"),
    "Incendio forestal": ("climatologico", "CLI-WF-FOR"),
    "Erosion": ("geologico-hidro", "HY-MM"),
    "Epidemia": ("biologico", "BIO-EP"),
    "Plaga": ("biologico", "BIO-IN"),
}

#: Nombre legible (con tildes) de cada DangerType, para descripciones.
DANGER_LABELS = {
    "Inundacion fluvial": "Inundación fluvial", "Inundacion pluvial": "Inundación pluvial",
    "Inundacion": "Inundación", "Desborde de rio": "Desborde de río", "Huayco/Alud": "Huayco o alud",
    "Oleaje anomalo": "Oleaje anómalo", "Erosion costera": "Erosión costera", "Helada/Friaje": "Helada o friaje",
    "Tormenta electrica": "Tormenta eléctrica", "Sequias": "Sequía", "Erosion": "Erosión",
}

#: Tipos de DesInventar que entran al catálogo (los demás son tecnológicos o sísmicos: no dependen
#: del clima). Epidemias y plagas solo si la fuente las atribuye a El Niño o a lluvias.
DESINVENTAR_TYPES = {
    "Inundación": "Inundacion", "Lluvias": "Lluvias intensas", "Aluvión (Huayco)": "Huayco/Alud",
    "Avenida torrencial": "Huayco/Alud", "Alud": "Huayco/Alud", "Deslizamiento": "Deslizamiento",
    "Marejada": "Oleaje anomalo", "Cambio línea de costa": "Erosion costera", "Nevada": "Nevada",
    "Granizada": "Granizada", "Helada": "Helada/Friaje", "Ola de frío": "Helada/Friaje",
    "Ola de calor": "Ola de calor", "Vendaval": "Vientos fuertes", "Tempestad": "Vientos fuertes",
    "Tormenta eléctrica": "Tormenta electrica", "Sequía": "Sequias", "Incendio forestal": "Incendio forestal",
    "Erosión": "Erosion", "Sedimentación": "Erosion", "Epidemia": "Epidemia", "Plaga": "Plaga",
}
CLIMATE_CAUSES = {"El Niño", "La Niña", "Lluvias", "Condiciones atmosféricas", "Desbordamiento", "Inundación",
                  "Sequía", "Vendaval", "Tempestad"}

_RIVER_OVERFLOW = re.compile(r"\bdesbord\w*(?: de| del)?(?: los| las| la| el| sus)?(?: aguas del?)?(?: rio| rios| quebrada| laguna| cauce| caudal)"
                             r"|\brio\b[^.;]{0,40}\bdesbord|\bcolapso de (?:la |las )?defensas?|\brompi\w* (?:de )?(?:la |las )?defensas?")
_RIVER = re.compile(r"\brio\b|\brios\b|\bcrecida|\bcaudal|\bquebrada|\bfluvial|\briberen|\bcrecient")
_RAIN_FLOOD = re.compile(r"\blluvi|\bprecipitac|\baniego|\bempoz|\bdrenaje|\bpluvial|\btormenta")
_HUAYCO = re.compile(r"\bhuayco|\bhuaico|\bhuaycos|\bhuaicos|\baluvi|\blloclla|\bflujo de (?:lodo|detritos)")


def classify_flood(texts: list[str], cause: str) -> tuple[str, str]:
    """Inundación de la fuente → fluvial, pluvial o desborde, por el texto o la causa.

    Devuelve (DangerType, método). Sin pistas queda «Inundacion»: no se adivina."""
    t = key(" ".join(x for x in texts if x))
    if _RIVER_OVERFLOW.search(t):
        return "Desborde de rio", "texto"
    if _RIVER.search(t):
        return "Inundacion fluvial", "texto"
    if _RAIN_FLOOD.search(t):
        return "Inundacion pluvial", "texto"
    if cause == "Desbordamiento":
        return "Desborde de rio", "causa"
    if cause in ("Lluvias", "Condiciones atmosféricas"):
        return "Inundacion pluvial", "causa"
    return "Inundacion", "por-omision"


def danger_group(dt: str) -> str:
    return DANGER_TYPES.get(dt, ("otro", ""))[0]


def irdr_code(dt: str) -> str:
    return DANGER_TYPES.get(dt, ("", ""))[1]


def hydro_year(year: int, month: Optional[int]) -> str:
    """Año hidrológico julio–junio: la temporada de lluvias de diciembre a abril queda en un solo año."""
    if not month:
        return ""
    y0 = year if month >= 7 else year - 1
    return f"{y0}-{str(y0 + 1)[2:]}"


def is_huayco_text(text: str) -> bool:
    return bool(_HUAYCO.search(key(text)))
