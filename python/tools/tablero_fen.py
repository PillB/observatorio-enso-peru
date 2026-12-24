"""Indicadores del tablero a partir de los datos sobre El Niño reunidos el 24 de diciembre de 2026.

Lee ``data/tablero/fen-2026-12-24/`` (``tablas.json`` describe cada CSV de ``tablas/``: fuente, corte y cuánto vale) y
escribe ``externo-provisional.json``: las diez dimensiones externas del tablero, cada cifra con su fuente, su corte y
su estado. Es una foto: no consulta ninguna fuente. Ver ``docs/tablero/datos-fen-2026-12.md``.

El formato es provisional (``tablero-externo/0-provisional``) porque el contrato ``tablero-externo/1`` aún no está
en ``main``. Cuando esté, solo cambia ``indicador`` y ``documento``.

Uso:
    python -m tools.tablero_fen            # escribe el documento y la copia que lee la subpestaña «fen»
    python -m tools.tablero_fen --check    # 0 al día · 1 el documento o la copia no corresponden a las tablas
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from statistics import median
from typing import Callable, Iterable, Optional

BASE = Path(__file__).resolve().parents[2] / "data" / "tablero" / "fen-2026-12-24"
OUT = BASE / "externo-provisional.json"
#: Copia que lee la subpestaña pública (``public/assets/js/tablero/publico/fen.js``).
PUBLICO = BASE.parents[2] / "public" / "assets" / "tablero" / BASE.name
SCHEMA = "tablero-externo/0-provisional"
#: Hora de Lima de la consulta del registro de Sunass: separa los cortes en curso de los que ya debían terminar.
CONSULTA_SUNASS = "2026-12-24 10:34"
DIMENSIONES = ("lluvia", "rios", "quebradas", "agua", "transporte", "salud", "impacto", "social", "alimentos", "enfen")
Filas = list[dict[str, str]]


def tabla(nombre: str) -> Filas:
    with (BASE / "tablas" / f"{nombre}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def estado(corte: str, consulta: str, max_dias: Optional[int]) -> str:
    """``vigente`` mientras el dato no pase de ``max_dias`` días al consultarlo; después, ``atrasado``."""
    dias = (date.fromisoformat(consulta[:10]) - date.fromisoformat(corte[:10])).days
    return "vigente" if max_dias is None or dias <= max_dias else "atrasado"


def mide_crecida(naranja: str, rojo: str) -> bool:
    """Falso sin umbrales, o si son de estiaje (rojo por debajo de naranja)."""
    return bool(naranja and rojo) and float(rojo) >= float(naranja)


def rango_rio(valor: str, naranja: str, rojo: str) -> Optional[int]:
    """2 (naranja) o 3 (rojo) en la escala común; ``None`` si no se sabe.

    La ANA no publica umbral amarillo: por debajo del naranja no se puede afirmar 0, «sin peligro».
    """
    if not (valor and mide_crecida(naranja, rojo)):
        return None
    if float(valor) >= float(rojo):
        return 3
    return 2 if float(valor) >= float(naranja) else None


def en_curso(corte: dict[str, str], ahora: str = CONSULTA_SUNASS) -> bool:
    return corte["inicio"] <= ahora < corte["retorno_previsto"]


def por_departamento(filas: Iterable[dict[str, str]]) -> dict[str, int]:
    return dict(sorted(Counter(f["ubigeo"][:2] for f in filas if f["ubigeo"]).items()))


def puntos(filas: Iterable[dict[str, str]], *columnas: str) -> list[list[str]]:
    """[ubigeo, texto] de cada fila con provincia o distrito: el mapa la dibuja en el centro de ese lugar."""
    return [[f["ubigeo"], ", ".join(f[c] for c in columnas if f[c])] for f in filas if len(f["ubigeo"]) > 2]


def decimales(filas: Iterable[dict[str, str]], columna: str, elige: Callable = max) -> dict[str, float]:
    """{departamento: valor}. Si un departamento tiene varias filas (ciudades, embalses), queda la que diga ``elige``."""
    grupos: dict[str, list[float]] = {}
    for f in filas:
        if f["ubigeo"] and f[columna]:
            grupos.setdefault(f["ubigeo"][:2], []).append(float(f[columna]))
    return {d: elige(v) for d, v in sorted(grupos.items())}


def valores(filas: Filas, columna: str) -> dict[str, Optional[int]]:
    """{departamento: valor}; un conteo suprimido queda en ``None``, nunca en 0."""
    return {f["ubigeo"][:2]: int(f[columna]) if f[columna] else None for f in filas}


# --- Una función por indicador: devuelve los campos que cambian; el resto sale de tablas.json ---------------------

def _lluvia() -> dict:
    filas = tabla("riesgo_lluvias")
    return {"valor": sum(int(f["distritos_muy_alto"]) for f in filas), "unidad": "distritos en riesgo muy alto",
            "nivelFuente": "muy alto", "porDepartamento": valores(filas, "distritos_muy_alto"),
            "cuenta": "distritos en riesgo muy alto; los de riesgo alto no entran"}


def _rios() -> dict:
    filas = [f for f in tabla("rios") if mide_crecida(f["umbral_naranja"], f["umbral_rojo"])]
    peor: dict[str, Optional[int]] = {}
    sobre = []
    for f in filas:
        rango = rango_rio(f["valor"], f["umbral_naranja"], f["umbral_rojo"])
        peor[f["ubigeo"]] = max(rango or 0, peor.get(f["ubigeo"]) or 0) or None
        if rango:
            sobre.append((rango, f["estado_ana"]))
    rango, nivel = max(sobre, default=(None, "Normal"))
    return {"valor": len(sobre), "total": len(filas), "unidad": "estaciones sobre su umbral naranja o rojo",
            "rango": rango, "nivelFuente": nivel, "cortoDepartamento": "Nivel más alto de sus ríos", "rangoPorDepartamento": dict(sorted(peor.items())),
            "cuenta": "el nivel más alto entre las estaciones que miden crecida",
            "motivoSinDato": "ninguna estación pasó su umbral naranja; por debajo, la ANA no publica un nivel de peligro."}


def coma(numero: str) -> str:
    return numero.replace(".", ",")


def suelta(ident: str) -> dict:
    """Una fila de ``cifras_sueltas``: trae su propia fuente, su fecha y su plazo."""
    f = next(f for f in tabla("cifras_sueltas") if f["id"] == ident)
    return {"valor": float(f["valor"]) if "." in f["valor"] else int(f["valor"]), "unidad": f["unidad"], "fuente": f["quien"], "url": f["url"],
            "corte": f["fecha"], "maxDias": int(f["max_dias"]), "nota": f"{f['cifra']}."}


def _emergencia_lluvias() -> dict:
    # Los 161 distritos de Lima se repiten en sus dos filas (Metropolitana y Provincias): se toma una.
    return {**suelta("lluvias-emergencia"), "cuenta": "distritos en emergencia por lluvias",
            "porDepartamento": {d: int(n) for d, n in decimales(tabla("regiones"), "distritos_emergencia_lluvias").items()}}


def _embalses_bajos() -> dict:
    filas = tabla("embalses")
    bajos = Counter(f["capacidad"] for f in filas if float(f["porcentaje"]) < 50)
    return {"valor": sum(bajos.values()), "total": len(filas),
            "unidad": f"embalses por debajo de la mitad: {bajos['útil']} sobre su capacidad útil y {bajos['total']} sobre la total",
            "salvedad": "Mezcla capacidad útil y total: el orden es orientativo.",
            "cortoDepartamento": "Su embalse más bajo, %", "metodo": "cálculo propio", "porDepartamento": decimales(filas, "porcentaje", min), "sentido": "baja", "tope": 100,
            "cuenta": "% almacenado en el embalse más bajo de cada departamento, según dónde está y no a quién abastece; unos lo miden sobre la capacidad útil y otros sobre la total, que no se comparan entre sí"}


def _emergencias_ana() -> dict:
    filas = tabla("emergencias_ana")
    return {"valor": len(filas), "unidad": "emergencias que se leyeron, del 6 al 21 de diciembre", "porDepartamento": por_departamento(filas),
            "cuenta": "emergencias hídricas que se leyeron; la lista de la ANA tiene más"}


def _fallecidos() -> dict:
    filas = tabla("impacto_lluvias")
    return {"valor": sum(int(f["fallecidos"]) for f in filas), "unidad": f"fallecidos en {len(filas)} emergencias; no es el total del país",
            "cortoDepartamento": "Fallecidos reportados",
            "metodo": "titulares", "corte": min(f["fecha_dato"] for f in filas), "puntos": puntos(filas, "lugar", "evento"),
            "porDepartamento": valores(filas, "fallecidos"),
            "cuenta": "fallecidos en las tres emergencias que se recogieron; puede haber otras"}


def _desaparecidos() -> dict:
    # Un 0 es de quien terminó la búsqueda; un vacío, de quien no dio el dato. La fecha es la más vieja de quienes sí lo dan.
    filas = tabla("impacto_lluvias")
    con_dato = [f for f in filas if f["desaparecidos"]]
    hay = [f for f in con_dato if f["desaparecidos"] != "0"]
    return {"valor": sum(int(f["desaparecidos"]) for f in con_dato), "unidad": "desaparecidos, todos en San Gabán (Puno); no es el total del país",
            "cortoDepartamento": "Desaparecidos reportados", "metodo": "titulares", "corte": min(f["fecha_dato"] for f in con_dato),
            "porDepartamento": valores(filas, "desaparecidos"), "puntos": puntos(hay, "lugar", "evento"),
            "cuenta": "desaparecidos en las tres emergencias que se recogieron; en Huancavelica la búsqueda terminó y son 0",
            "motivoSinDato": "Piura no informa cuántos desaparecidos hay; no es cero."}


def _enfen() -> dict:
    # Es un pronóstico en palabras: no tiene cifra, y el número del comunicado no es una medida.
    return {"valor": None, "texto": "superior a otros eventos extraordinarios", "unidad": "sería la intensidad de El Niño costero en el verano", "corte": "2026-12-14",
            "fuente": "ENFEN, comunicado oficial 22-2026", "consultado": "2026-12-24", "maxDias": 16,
            "url": "https://www.gob.pe/institucion/imarpe/noticias/1488068-comunicado-oficial-enfen-n-22-2026",
            "cambio": "fuerte entre abril y mayo; fin entre julio y agosto",
            "nota": "El comunicado dice que El Niño costero «alcanzaría una intensidad superior a otros eventos extraordinarios» en el próximo verano. Se esperan lluvias muy superiores a lo normal en la "
                    "costa y de normales a inferiores en la sierra sur. Próximo comunicado: 30 de diciembre."}


def _poechos() -> dict:
    fila = next(f for f in tabla("embalses") if f["embalse"] == "Poechos")
    return {"valor": float(fila["porcentaje"]), "unidad": "% de la capacidad total", "corte": fila["fecha"], "lugar": fila["ubigeo"]}


def con_corte_reportado(situacion: Filas) -> Filas:
    return [f for f in situacion if f["estado"] == "corte"]


def resumen_cortes(registro: Filas, situacion: Filas) -> dict:
    """Los cortes en curso del registro. Un departamento con un corte que solo reportan otras fuentes sale en ``None``:
    el registro no lo muestra abierto, y sin él parecería que no tiene cortes."""
    filas = [f for f in registro if en_curso(f)]
    cuenta = por_departamento(filas)
    faltan = {f["ubigeo"][:2]: None for f in con_corte_reportado(situacion) if f["ubigeo"][:2] not in cuenta}
    conexiones = sum(int(f["conexiones"]) for f in filas if f["conexiones"] and f["cifra_dudosa"] == "no")
    return {"valor": len(filas), "unidad": "cortes en curso según su horario anunciado", "metodo": "cálculo propio",
            "conexiones": conexiones, "porDepartamento": dict(sorted({**cuenta, **faltan}.items())),
            "cuenta": "cortes en curso el 24 de diciembre a las 10:34, según su horario; los programados y los terminados no entran",
            "motivoSinDato": "hay un corte reportado que el registro no muestra abierto; ver «Localidades con corte de agua reportado»."}


def _cortes() -> dict:
    registro = tabla("cortes_sunass")
    return {**resumen_cortes(registro, tabla("situacion_agua")),
            "puntos": puntos([f for f in registro if en_curso(f)], "distrito", "causa")}


def _cortes_reportados() -> dict:
    filas = con_corte_reportado(tabla("situacion_agua"))
    return {"valor": len(filas), "unidad": "localidades con corte, según Sunass, empresas y prensa",
            "metodo": "titulares", "corte": min(f["ultimo_dato"] for f in filas), "maxDias": 7,
            "cuenta": "localidades con corte; las que tienen servicio reducido, racionamiento u otra situación no entran",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "lugar", "causa")}


def _localidades_reducidas() -> dict:
    filas = [f for f in tabla("situacion_agua") if f["estado"] in ("reducido", "racionamiento")]
    return {"valor": len(filas), "unidad": "localidades con servicio reducido o racionado", "metodo": "titulares",
            "corte": min(f["ultimo_dato"] for f in filas), "maxDias": 7,
            "cuenta": "localidades con servicio reducido o racionado, cada una a la fecha de su último dato",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "lugar", "causa")}


def _deficit() -> dict:
    filas = tabla("deficit_hidrico_distritos")
    return {"valor": len(filas), "unidad": "distritos en emergencia", "porDepartamento": por_departamento(filas),
            "cuenta": "distritos en emergencia por el decreto"}


def _vias_restringidas() -> dict:
    filas = [f for f in tabla("vias") if f["estado"] == "Restringido"]
    return {"valor": len(filas), "total": len(tabla("vias")), "unidad": "puntos con tránsito restringido",
            "cuenta": "puntos con tránsito restringido; algunos siguen abiertos desde 2020 y no todos son por El Niño",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "via", "tramo", "causa")}


def _quebradas_en_vias() -> dict:
    filas = [f for f in tabla("vias") if f["causa"] in ("Activación de quebrada", "Huaico")]
    return {"valor": len(filas), "unidad": "puntos de vías nacionales dañados por una quebrada o un huaico",
            "metodo": "cálculo propio", "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "via", "tramo", "causa"),
            "cuenta": "puntos de vías nacionales dañados por una quebrada o un huaico; no cuenta las quebradas activas lejos de una vía"}


def _vias() -> dict:
    filas = [f for f in tabla("vias") if f["estado"] == "Interrumpido"]
    return {"valor": len(filas), "total": len(tabla("vias")), "unidad": "puntos con tránsito interrumpido",
            "cuenta": "puntos con tránsito interrumpido; los de tránsito restringido no entran",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "via", "tramo", "causa")}


def _dengue_nacional() -> dict:
    fila = tabla("dengue_nacional")[0]
    return {"valor": int(fila["casos"]), "unidad": "casos en 2026", "fallecidos": int(fila["fallecidos"]),
            "fallecidosEnInvestigacion": int(fila["fallecidos_investigacion"]), "capa": "dengue-departamento"}


def _dengue_fallecidos() -> dict:
    fila = tabla("dengue_nacional")[0]
    return {"valor": int(fila["fallecidos"]), "unidad": f"fallecidos en 2026, {fila['fallecidos_investigacion']} de ellos en investigación",
            "cambio": f"{fila['fallecidos_investigacion']} en investigación"}


def _dengue_departamento() -> dict:
    filas = tabla("dengue_departamento")
    mayor = max(filas, key=lambda f: int(f["casos_12dic"] or 0))
    return {"valor": int(mayor["casos_12dic"]), "unidad": f"casos en {mayor['departamento']}, el departamento con más",
            "porDepartamento": valores(filas, "casos_12dic"),
            "cuenta": "casos de 2026 acumulados hasta el 12 de diciembre",
            "motivoSinDato": "de 1 a 4 casos; la cifra se omite para no identificar a nadie."}


def _conflictos() -> dict:
    suma: dict[str, Optional[int]] = {}
    for f in tabla("regiones"):
        activos, dep = f["conflictos_activos_oct2026"], f["ubigeo"][:2]
        suma[dep] = (suma.get(dep) or 0) + int(activos) if activos else suma.get(dep)
    return {"valor": sum(n or 0 for n in suma.values()),
            "unidad": "conflictos activos de alcance departamental, sin multirregionales ni nacionales",
            "cuenta": "conflictos activos de alcance departamental; los latentes, los multirregionales y los nacionales no entran",
            "porDepartamento": dict(sorted(suma.items())),
            "motivoSinDato": "el cuadro por departamento de la Defensoría no lo trae; no es cero."}


def _de_regiones(columna: str) -> dict[str, Optional[float]]:
    """Lima sale con el valor de Lima Metropolitana: la tabla separa Lima Provincias, y un porcentaje no se suma."""
    return decimales([f for f in tabla("regiones") if f["ambito"] != "Lima Provincias"], columna)


def _pobreza() -> dict:
    return {**suelta("pobreza-pais"), "porDepartamento": _de_regiones("pobreza_2025"),
            "cuenta": "% de la población en pobreza monetaria en 2025; en Lima, solo Lima Metropolitana",
            "nota": "El INEI considera referencial la cifra de Ica, Madre de Dios y Moquegua."}


def _inseguridad() -> dict:
    por = _de_regiones("inseguridad_alimentaria_2025")
    fila = max(tabla("regiones"), key=lambda f: float(f["inseguridad_alimentaria_2025"]))
    return {"valor": max(por.values()), "unidad": f"% de la población de {fila['ambito']}, el departamento con más", "porDepartamento": por,
            "corte": "2025-12-31", "maxDias": 500, "fuente": "INEI 2025", "url": "", "cambio": f"en {fila['ambito']}, el mayor",
            "cuenta": "% de la población con inseguridad alimentaria moderada o grave en 2025; en Lima, solo Lima Metropolitana",
            "nota": "Leída de un gráfico del INEI."}


def _conflictos_agua() -> dict:
    filas = [f for f in tabla("conflictos_agua") if f["origen"].startswith("Defensoría")]
    return {"valor": len(filas), "unidad": "conflictos de octubre que tienen que ver con el agua o El Niño", "metodo": "cálculo propio",
            "cuenta": "conflictos de octubre que tienen que ver con el agua o El Niño; las protestas de diciembre no entran",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "lugar", "motivo")}


def _saqueos() -> dict:
    filas = tabla("antecedentes_saqueos")
    return {"valor": len(filas), "unidad": "hechos desde 1975", "metodo": "titulares", "porDepartamento": por_departamento(filas),
            "puntos": puntos(filas, "lugar", "hecho"),
            "cuenta": "hechos que recogió la prensa desde 1975: no es un censo, y un departamento con más hechos puede ser solo uno con más prensa"}


def _protestas() -> dict:
    filas = [f for f in tabla("conflictos_agua") if f["origen"].startswith("Prensa")]
    return {"valor": len(filas), "unidad": "protestas de diciembre", "metodo": "titulares", "fuente": "prensa",
            "url": "", "corte": max(f["fecha"] for f in filas), "maxDias": 7,
            "cuenta": "protestas de diciembre que recogió la prensa; los conflictos del reporte de la Defensoría no entran",
            "porDepartamento": por_departamento(filas), "puntos": puntos(filas, "lugar", "caso")}


def _inflacion() -> dict:
    fila = next(f for f in tabla("ipc_ciudades") if f["ciudad"] == "Nacional")
    return {"valor": float(fila["ipc_anual_nov2026"]), "unidad": "% en 12 meses", "cambio": f"octubre: {coma(fila['ipc_anual_oct2026'])}",
            "porDepartamento": decimales(tabla("ipc_ciudades"), "ipc_anual_nov2026"),
            "cuenta": "% en 12 meses en la ciudad que mide el INEI; en Áncash y San Martín, que tienen dos, la más alta"}


def _papa() -> dict:
    precio = {f["mes"]: f["soles_por_kg"] for f in tabla("precios_mayoristas_mes") if f["producto"] == "Papa única"}
    return {"valor": float(precio["2026-12"]), "unidad": "soles por kg de papa única, promedio de diciembre en el mayorista de Lima",
            "cambio": f"hace un año: {coma(precio['2025-12'])}"}


def _siembras() -> dict:
    pais = next(f for f in tabla("siembras") if f["departamento"] == "Nacional")
    return {"valor": float(pais["variacion"]), "unidad": "% de hectáreas sembradas frente a agosto y setiembre de 2025",
            "porDepartamento": decimales([f for f in tabla("siembras") if f["departamento"] != "Lima Metropolitana"], "variacion"),
            "sentido": "baja", "tope": 0,
            "cuenta": "% de cambio en las hectáreas sembradas; el color marca las caídas, y donde aumentó queda en blanco. Lima, sin Lima Metropolitana"}


def _urea() -> dict:
    filas = [f for f in tabla("urea") if f["soles_t_set2026"]]
    pares = [f for f in filas if f["soles_t_set2025"]]
    antes, ahora = (median(float(f[c]) for f in pares) for c in ("soles_t_set2025", "soles_t_set2026"))
    return {"valor": median(float(f["soles_t_set2026"]) for f in filas), "unidad": f"soles por tonelada, mediana de {len(filas)} provincias",
            "metodo": "cálculo propio", "porDepartamento": decimales(filas, "soles_t_set2026", median),
            "cuenta": "soles por tonelada, mediana de las provincias de cada departamento",
            "nota": f"En las {len(pares)} provincias con precio en los dos años, la mediana pasó de {antes:.0f} a {ahora:.0f} soles."}


def _canasta() -> dict:
    fila = next(f for f in tabla("canasta") if f["ambito"] == "Nacional")
    return {"valor": int(fila["total"]), "unidad": f"soles al mes por persona en 2025; {int(fila['familia4_total'])} una familia de cuatro"}


def _produccion() -> dict:
    filas = tabla("produccion_2025")
    por = por_departamento(filas)
    return {"valor": len({f["cultivo"] for f in filas}), "unidad": "cultivos con sus cinco primeros departamentos", "porDepartamento": por,
            "cortoDepartamento": "Cultivos en que está entre los 5 primeros",
            "metodo": "cálculo propio",
            "cuenta": "en cuántos de los 12 cultivos está el departamento entre los cinco que más producen: ahí, un daño local puede mover el precio nacional"}


def _hectareas() -> dict:
    fila = next(f for f in tabla("danos_agricolas") if f["ambito"] == "Perú")
    return {"valor": 30000, "unidad": f"hectáreas perdidas, aproximado, {fila['periodo']}", "metodo": "titulares", "fuente": fila["quien"],
            "url": fila["url"], "corte": "2026-12-20"}


def _cultivos() -> dict:
    filas = [f for f in tabla("riesgo_cultivos") if f["nivel"] == "muy alto"]
    return {"valor": len(filas), "total": len(tabla("riesgo_cultivos")), "unidad": "cultivos y zonas en riesgo muy alto",
            "nivelFuente": "muy alto", "porDepartamento": por_departamento(filas),
            "cuenta": "cultivos y zonas en riesgo muy alto; los demás niveles no entran"}


def _suelta(ident: str) -> Callable[[], dict]:
    return lambda: suelta(ident)


#: (id, tabla, título, función, nombre corto en la vista única). Sin nombre corto, solo sale en su tema.
#: El primero de cada dimensión es su cifra principal.
INDICADORES: tuple[tuple[str, str, str, Callable[[], dict], str], ...] = (
    ("lluvia-riesgo", "riesgo_lluvias", "Riesgo por lluvias, 24 al 26 de diciembre", _lluvia, "Distritos en riesgo muy alto"),
    ("lluvia-provincias", "cifras_sueltas:lluvia", "Provincias expuestas a lluvias", _suelta("lluvia-provincias"), "Provincias con pronóstico de lluvia"),
    ("lluvias-emergencia", "cifras_sueltas:lluvia", "Emergencia por lluvias", _emergencia_lluvias, "Distritos en emergencia por lluvias"),
    ("rios-umbral", "rios", "Ríos sobre su umbral", _rios, "Estaciones sobre su umbral"),
    ("embalses-bajos", "embalses", "Embalses por debajo de la mitad", _embalses_bajos, "Embalses bajo la mitad"),
    ("embalse-poechos", "embalses", "Embalse Poechos", _poechos, "Embalse Poechos, %"),
    ("embalses-pais", "cifras_sueltas:rios", "Embalses del país", _suelta("embalses-pais"), "Embalses del país, %"),
    ("tacna-reservorios", "cifras_sueltas:rios", "Reservorios de Tacna", _suelta("tacna-reservorios"), ""),
    ("emergencias-ana", "emergencias_ana", "Emergencias hídricas", _emergencias_ana, "Emergencias hídricas"),
    ("quebradas-vias", "vias:quebradas", "Vías dañadas por quebradas o huaicos", _quebradas_en_vias, "Vías dañadas por quebrada o huaico"),
    ("agua-cortes", "cortes_sunass", "Cortes de agua en curso", _cortes, "Cortes en curso (Sunass)"),
    ("agua-cortes-reportados", "situacion_agua", "Localidades con corte de agua reportado", _cortes_reportados, "Localidades con corte reportado"),
    ("agua-reducido", "situacion_agua", "Localidades con servicio reducido", _localidades_reducidas, "Localidades con servicio reducido"),
    ("agua-deficit", "deficit_hidrico_distritos", "Emergencia por déficit hídrico", _deficit, "Distritos en emergencia por sequía"),
    ("majes-riego", "cifras_sueltas:agua", "Riego en Majes", _suelta("majes-riego"), ""),
    ("vias-interrumpidas", "vias", "Vías nacionales interrumpidas", _vias, "Puntos interrumpidos"),
    ("vias-restringidas", "vias", "Vías nacionales restringidas", _vias_restringidas, "Puntos restringidos"),
    ("dengue-nacional", "dengue_nacional", "Dengue en el país", _dengue_nacional, "Casos de dengue en 2026"),
    ("dengue-departamento", "dengue_departamento", "Dengue por departamento", _dengue_departamento, ""),
    ("dengue-fallecidos", "dengue_nacional", "Fallecidos por dengue", _dengue_fallecidos, "Fallecidos por dengue"),
    ("impacto-fallecidos", "impacto_lluvias", "Fallecidos en tres emergencias por lluvias", _fallecidos, "Fallecidos en 3 emergencias"),
    ("impacto-desaparecidos", "impacto_lluvias", "Desaparecidos en San Gabán", _desaparecidos, "Desaparecidos en San Gabán"),
    ("familias-damnificadas", "cifras_sueltas:impacto", "Familias agricultoras damnificadas", _suelta("familias-damnificadas"), "Familias agricultoras damnificadas"),
    ("bono-200", "cifras_sueltas:impacto", "Bono de S/ 200", _suelta("bono-200"), ""),
    ("conflictos", "regiones", "Conflictos sociales activos", _conflictos, "Conflictos activos"),
    ("conflictos-agua", "conflictos_agua", "Conflictos por agua o El Niño", _conflictos_agua, "Conflictos por agua o El Niño"),
    ("protestas-agua", "conflictos_agua", "Protestas por agua o daños de las lluvias", _protestas, "Protestas por agua en diciembre"),
    ("saqueos", "antecedentes_saqueos", "Antecedentes de saqueos y violencia", _saqueos, "Antecedentes de saqueos"),
    ("pobreza", "regiones", "Pobreza monetaria, 2025", _pobreza, "Pobreza, %"),
    ("inseguridad-alimentaria", "regiones", "Inseguridad alimentaria, 2025", _inseguridad, "Inseguridad alimentaria, %"),
    ("inflacion", "ipc_ciudades", "Inflación nacional, noviembre", _inflacion, "Inflación en 12 meses, %"),
    ("alimentos-12m", "cifras_sueltas:alimentos", "Alza de los alimentos, noviembre", _suelta("alimentos-12m"), "Alza de alimentos en 12 meses, %"),
    ("inflacion-proyeccion", "cifras_sueltas:alimentos", "Inflación proyectada de 2026", _suelta("inflacion-proyeccion"), ""),
    ("papa", "precios_mayoristas_mes", "Papa única en el mayorista de Lima", _papa, "Papa única en Lima, S/ por kg"),
    ("canasta", "canasta", "Canasta básica, 2025", _canasta, "Canasta por persona, S/ al mes"),
    ("siembras", "siembras", "Siembras de agosto y setiembre", _siembras, "Siembras frente a 2025, %"),
    ("produccion-octubre", "cifras_sueltas:alimentos", "Producción agrícola de octubre", _suelta("produccion-octubre"), "Producción agrícola de octubre, %"),
    ("produccion-acumulada", "cifras_sueltas:alimentos", "Producción agrícola de enero a octubre", _suelta("produccion-acumulada"), ""),
    ("hectareas-perdidas", "danos_agricolas", "Hectáreas de cultivo perdidas", _hectareas, "Hectáreas perdidas, aprox."),
    ("cultivos-riesgo", "riesgo_cultivos", "Cultivos en riesgo", _cultivos, "Cultivos en riesgo muy alto"),
    ("produccion-primeros", "produccion_2025", "Dónde se produce cada alimento, 2025", _produccion, "Dónde se producen 12 cultivos"),
    ("urea", "urea", "Precio de la urea, setiembre", _urea, "Urea, S/ por tonelada"),
    ("enfen", "cifras_sueltas:enfen", "Pronóstico del ENFEN para el verano", _enfen, "Intensidad prevista en el verano"),
)


def discrepancias() -> list[dict]:
    """Lo que no cuadra entre fuentes, con las cifras de las tablas. Se muestra; no se elige una."""
    agua = resumen_cortes(tabla("cortes_sunass"), tabla("situacion_agua"))["porDepartamento"]
    nombre = {f["ubigeo"][:2]: f["departamento"] for f in tabla("situacion_agua")}
    faltan = " y ".join(sorted(nombre[d] for d, n in agua.items() if n is None))
    return [
        {"dimension": "impacto", "texto": "San Gabán: 61 fallecidos según Indeci y 64 según la Fiscalía, el mismo día."},
        {"dimension": "agua", "texto": f"{faltan}: hay cortes reportados que el registro de Sunass no muestra abiertos."},
        {"dimension": "alimentos", "texto": "Hectáreas perdidas: 8 536 en Piura según la región; 1 000 en Piura y Tumbes según el ministerio."},
    ]


def indicador(ident: str, titulo: str, meta: dict, campos: dict, corto: str = "") -> dict:
    """Un indicador completo. ``rango`` queda en ``None`` si la fuente no da un nivel de la escala común."""
    base = {"id": ident, "titulo": titulo, "corto": corto, "valor": None, "unidad": "", "rango": None, "metodo": "oficial",
            "fuente": meta["fuente"], "url": meta["url"], "corte": meta["corte"], "consultado": meta["consultado"],
            "maxDias": meta["maxDias"], "motivo": None, "nota": meta["nota"], "tabla": f"tablas/{meta['id']}.csv", "anterior": None}
    propios = dict(campos)
    max_dias = propios.get("maxDias", meta["maxDias"])
    base["estado"] = estado(propios.get("corte", meta["corte"]), meta["consultado"], max_dias)
    base.update(propios)
    if base["estado"] == "atrasado" and not base["motivo"]:
        base["motivo"] = f"El dato es del {base['corte'][:10]}; la fuente publica con frecuencia {meta['frecuencia']}."
    return base


def sin_dato(falta: dict) -> dict:
    return {"id": falta["id"], "titulo": falta["titulo"], "corto": falta["corto"], "valor": None, "rango": None, "estado": "sin_dato",
            "motivo": falta["motivo"], "url": falta["url"]}


def documento() -> dict:
    manifiesto = json.loads((BASE / "tablas.json").read_text(encoding="utf-8"))
    metas = {t["id"]: t for t in manifiesto["tablas"]}
    por_dim: dict[str, list[dict]] = {d: [] for d in DIMENSIONES}
    for ident, donde, titulo, calcula, corto in INDICADORES:
        nombre, _, dim = donde.partition(":")  # «tabla:dimensión» cuando la cifra va en otra dimensión que su tabla
        por_dim[dim or metas[nombre]["dimension"]].append(indicador(ident, titulo, metas[nombre], calcula(), corto))
    for falta in manifiesto["sinDato"]:
        por_dim[falta["dimension"]].append(sin_dato(falta))
    return {"schema": SCHEMA, "demo": False, "corte": manifiesto["corte"],
            "aviso": "Foto del 24 de diciembre de 2026: no se actualiza sola y no es un aviso oficial. "
                     "El estado de cada indicador es el de ese día.",
            "noCuadra": discrepancias(),
            "dimensiones": [{"id": d, "indicadores": por_dim[d]} for d in DIMENSIONES]}


def texto() -> str:
    return json.dumps(documento(), ensure_ascii=False, indent=1) + "\n"


def copia() -> dict[Path, bytes]:
    """Cada archivo de la copia del sitio con el contenido que debe tener."""
    fuentes = [BASE / "tablas.json", *sorted((BASE / "tablas").glob("*.csv"))]
    return {PUBLICO / "externo-provisional.json": texto().encode("utf-8"),
            **{PUBLICO / p.relative_to(BASE): p.read_bytes() for p in fuentes}}


def desactualizados() -> list[Path]:
    """El documento y los archivos de la copia que faltan, sobran o no dicen lo mismo que las tablas."""
    debe = {OUT: texto().encode("utf-8"), **copia()}
    sobran = {p for p in PUBLICO.rglob("*") if p.is_file()} - set(debe)
    return sorted({p for p, b in debe.items() if not p.exists() or p.read_bytes() != b} | sobran)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="no escribe: comprueba que el documento está al día")
    args = ap.parse_args(argv)
    if not args.check:
        (PUBLICO / "tablas").mkdir(parents=True, exist_ok=True)
        for p, contenido in {OUT: texto().encode("utf-8"), **copia()}.items():
            p.write_bytes(contenido)
        return 0
    mal = desactualizados()
    if not mal:
        return 0
    print(f"{', '.join(map(str, mal))}: no corresponde a tablas/ y tablas.json. Corra «python -m tools.tablero_fen» y suba el cambio.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
