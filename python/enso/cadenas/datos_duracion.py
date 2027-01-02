"""Cuánto puede durar este El Niño frente a la costa, según el ENFEN: para cada mes que viene, cuánto le da a cada intensidad, de cada 100.

Sale de la tabla de la región Niño 1+2 de su Informe Técnico, que aparece con cada comunicado, unas dos veces al mes. El PDF ya lo lee el observatorio (``reports.py``) y lo publica en su
sitio: aquí se usa esa copia y no se vuelve a pedir nada al ENFEN.

* **La de la costa, no la del Pacífico central.** Vienen juntas y cambian de número en cada informe: la de la costa fue la tabla 10 en el N.° 22 y la 7 en el N.° 23. Se reconoce por su
  título y por sus intensidades: solo la costa tiene «extraordinaria» y solo el centro, «muy fuerte». El centro se enfriaría meses antes: con su tabla, el calor de la costa parecería más corto.
* **Cuándo termina** lo dice el comunicado, con sus palabras (``cita``). Si no lo dice con un mes, no se pone ninguno.
* **El más nuevo de cada uno.** El informe puede tardar días más que su comunicado en llegar al sitio. ``partes/duracion.json`` trae el último leído aparte, con ``tools/cadenas_enfen.py``.
* **Vence a las cinco semanas** del último dato del informe, y cada mes que pasa sale de la lista (``documento.vigente``).
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Iterable, Optional

from ..feeds import MONTHS_ES
from .datos_calido import CALIDO
from .refresco import FuenteCambio

#: Lo que el sitio publica del ENFEN, debajo de su dirección.
COPIA = "data/sources/enfen-comunicados.json"
COSTA, VENCE = "nino12", timedelta(days=35)
#: Cómo se llaman aquí las intensidades de la costa. Las tres frías van juntas: la pregunta es cuánto dura lo cálido.
INTENSIDADES = {"extraordinaria": ("calida_extraordinaria",), "fuerte": ("calida_fuerte",), "moderada": ("calida_moderada",), "debil": ("calida_debil",), "neutra": ("neutro",),
                "fria": ("fria_debil", "fria_moderada", "fria_fuerte")}
#: Cuánto más caliente que lo usual estuvo el mar de la costa, de enero a diciembre (ICEN del IGP, °C): los dos El Niño más fuertes, y 2015, que siguió fuerte hasta fin de año. De más de
#: ``CALIDO`` es cálido.
MAR = {"2015": (-0.06, -0.18, 0.20, 0.88, 1.60, 2.10, 2.13, 2.15, 2.02, 2.23, 2.21, 2.06),
               "1998": (3.49, 3.03, 2.76, 2.81, 2.66, 2.22, 1.58, 0.87, 0.49, 0.11, -0.05, -0.40), "1983": (2.85, 2.63, 2.87, 3.48, 4.13, 4.32, 3.99, 3.00, 2.03, 1.13, 0.70, 0.24)}


#: El año que sigue al de este El Niño. Los caminos son de él: en otro no dicen nada.
ANO = 2027
#: Lo que costó la comida en el mercado mayorista de Lima en 1998, con las dos frases de Validación. Es lo que pasó un año, y 2023 va al lado porque fue distinto.
CARO = json.loads((Path(__file__).resolve().parents[1] / "data" / "cadenas" / "caro-1998.json").read_text(encoding="utf-8"))


def _camino(ano: str) -> dict:
    """Ese año, puesto en el de ahora."""
    return {"id": ano, "termina": f"{ANO}-{max(i for i, v in enumerate(MAR[ano], 1) if v > CALIDO):02d}", "mar": [*MAR[ano]]}


#: El tercero es el peor caso: 1983 hasta agosto y 2015 desde setiembre. Ningún año pasó entero así. Es lo más caliente que dan los pronósticos de un año (ECMWF, 1 de noviembre de 2026: de
#: 15 corridas, 4 siguen en moderado o más en noviembre y ninguna en fuerte). Repetir 2026 sería más caliente que todas. Empalma sin salto: el mar baja de 3,0 a 2,0, como en el propio 1983.
CAMBIA = 9
CAMINOS = [{**_camino("1998"), "caro": CARO}, _camino("1983"),
           {"id": "largo", "termina": None, "anos": [{"ano": 1983}, {"ano": 2015, "desde": f"{ANO}-{CAMBIA:02d}"}], "mar": [*MAR["1983"][:CAMBIA - 1], *MAR["2015"][CAMBIA - 1:]]}]

_MES, _EVENTO = "|".join(MONTHS_ES), r"(?:\s+(?:el|este|dicho)\s+(?:evento|(?:El\s+)?Ni[ñn]o(?:\s+costero)?))?"
_ENTRE = rf"entre\s+(?P<de>{_MES})(?:\s+de\s+(?P<ano>20\d\d))?\s+y\s+(?P<a>{_MES})"
#: «finalizando el evento entre julio y agosto de 2027» (N.° 23), «se extendería hasta julio de 2027» (N.° 21). No sirve «una magnitud extraordinaria hasta febrero», que es hasta cuándo
#: dura esa intensidad, ni «disminuiría gradualmente hasta junio», que no dice que ahí acabe.
_FIN = re.compile(rf"(?<!\bno )(?:\b(?:finali|culmin|conclu|termin)\w*{_EVENTO}\s+(?:{_ENTRE}|(?:en|hacia|a|durante)\s+(?:\w+\s+de\s+)?(?P<en>{_MES}))"
                  rf"|\bse\s+(?:extender|prolongar)[íi]a,?\s+(?:por\s+lo\s+pronto,?\s+)?hasta\s+(?:\w+\s+de\s+)?(?P<hasta>{_MES}))\s+del?\s+(?P<fin>20\d\d)", re.I)


def termina(cita: str) -> Optional[dict]:
    """El primer y el último mes en que el ENFEN espera que acabe, y la oración que lo dice. ``None`` si no nombra un mes con su año."""
    if (m := _FIN.search(cita)) is None:
        return None
    ultimo, fin = MONTHS_ES[(m["a"] or m["en"] or m["hasta"]).lower()], int(m["fin"])
    primero = MONTHS_ES[m["de"].lower()] if m["de"] else ultimo
    desde = int(m["ano"] or fin - (primero > ultimo))
    oracion = next(o for o in re.split(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚ])", cita) if m[0] in o)
    return {"meses": [f"{desde}-{primero:02d}", f"{fin}-{ultimo:02d}"], "cita": re.sub(r"\s*\(Figura \d+\)", "", oracion).strip()}


def _de_la_costa(informe: dict) -> dict:
    numero, tabla = informe.get("number"), next((t for t in informe.get("probabilities") or [] if t["region"] == COSTA), None)
    if tabla is None:
        raise FuenteCambio(f"el Informe Técnico N.° {numero} del ENFEN no trae la tabla de la costa, o no pasó la revisión del observatorio")
    titulo, suyas = tabla["evidence"]["quote"], {c for cuales in INTENSIDADES.values() for c in cuales}
    if not re.search(r"1\s*\+\s*2", titulo) or re.search(r"3[.,]4", titulo) or set(tabla["categories"]) != suyas:
        raise FuenteCambio(f"la tabla que el Informe Técnico N.° {numero} da para la costa no es la de la costa: «{titulo[:160]}», con {', '.join(sorted(tabla['categories']))}")
    return tabla


def _tabla(informe: dict) -> dict:
    """Lo que dice el informe. ``fecha``: hasta qué día llegan sus datos."""
    tabla, fecha = _de_la_costa(informe), date.fromisoformat(informe["dataTo"])
    meses = [{"mes": mes, **{k: sum(tabla["categories"][c][i] for c in cuales) for k, cuales in INTENSIDADES.items()}} for i, mes in enumerate(tabla["months"])]
    return {"numero": informe["number"], "fecha": fecha.isoformat(), "vence": (fecha + VENCE).isoformat(), "titulo": tabla["evidence"]["quote"], "pagina": tabla["evidence"]["page"], "meses": meses,
            "fuente": {"institucion": f"ENFEN, Informe Técnico N.° {informe['number']} de {fecha.year}", "url": informe["url"]}}


def _dicho(comunicado: dict) -> dict:
    """Lo que dice el comunicado: cuándo acabaría y qué día sale el que sigue."""
    fin = termina(" ".join(o["quote"] for o in comunicado.get("outlook") or [] if o["region"] == COSTA))
    return {"comunicado": {"numero": comunicado["id"], "fecha": comunicado["issued"], "cita": fin and fin["cita"]}, "termina": fin and fin["meses"], "proximo": comunicado.get("next_issue")}


def del_sitio(copia: dict, avisa: Callable[[str], None]) -> dict:
    """Lo que el observatorio publica del ENFEN, como va en el documento."""
    datos = copia.get("data") or {}
    comunicado, informe = datos.get("latest"), datos.get("informe")
    if not comunicado or not informe:
        raise FuenteCambio("la copia del sitio ya no trae el último comunicado del ENFEN o su informe técnico")
    if informe.get("communique") not in (None, comunicado["id"]):
        avisa(f"el ENFEN ya publicó el comunicado {comunicado['id']} y el sitio sigue con el Informe Técnico N.° {informe['number']}")
    sale = {"id": "costa", "region": "Niño 1+2", "indice": "ICEN", **_tabla(informe), **_dicho(comunicado), "caminos": CAMINOS}
    if sale["termina"] is None:
        avisa(f"el comunicado {comunicado['id']} no dice en qué mes acabaría El Niño costero, o lo dice con otras palabras")
    return sale


_DEL_COMUNICADO = ("comunicado", "termina", "proximo")


def el_mas_nuevo(leidos: Iterable[dict]) -> dict:
    """La tabla del último informe con lo que dice el último comunicado, aunque hayan llegado por separado. Los caminos, los de hoy: no dependen del informe."""
    todos = [*leidos]
    dice = max(todos, key=lambda x: x["comunicado"]["fecha"])
    return {**{k: v for k, v in max(todos, key=lambda x: x["fecha"]).items() if k != "calido"}, **{k: dice[k] for k in _DEL_COMUNICADO}, "caminos": CAMINOS}


def arma(copia: dict, antes: Iterable[dict], avisa: Callable[[str], None], cuenta: Callable[[Optional[list[str]]], Optional[dict]] = lambda termina: None) -> dict:
    """La parte del documento. ``antes``: lo que ya se tenía, leído aparte o en otra ronda. ``cuenta``: los meses cálidos seguidos (``datos_calido``), con lo que dice el último comunicado."""
    x = el_mas_nuevo([*antes, del_sitio(copia, avisa)])
    calido = cuenta(x["termina"])
    return {"duracion": [{**x, "calido": calido} if calido else x]}
