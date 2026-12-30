"""Modelos del SENAMHI para los días que vienen: SONICS (crecidas, 7 días) y SILVIA (deslizamientos, 3 días).

Tres cosas que estas capas hacen distinto de lo que parece:

* El número de la capa no es el día. El 24-12-2026 la ``-01`` de SONICS traía fecha del 23. El día sale del campo
  ``fecha``, que solo está en la capa de ríos; las de establecimientos y vías se ubican con ella.
* SONICS va de 1 a 3 (3 es rojo) y SILVIA de 1 a 4 (1 es normal y 4, rojo).
* Las capas de establecimientos y vías listan solo lo afectado: el total sale de ``datos/pro_padrones.json``.

Nunca se pide la geometría (20 MB por día). SILVIA no trae el departamento, pero el identificador de cada cuenca es fijo
y el padrón dice dónde cae. Ambos son modelos, no avisos: la pantalla lo dice.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode

from ..geo import department_names
from .pro_lluvia import tramo
from .pro_red import FuenteError

WFS = "https://idesep.senamhi.gob.pe/geoserver/ows"
PADRONES = Path(__file__).resolve().parent / "datos" / "pro_padrones.json"
DIAS_SONICS, DIAS_SILVIA = 7, 3
COLOR = ("sin peligro", "amarillo", "naranja", "rojo")
ESCALA = {"sonics": ("SENAMHI SONICS (1 a 3)", {1: 1, 2: 2, 3: 3}), "silvia": ("SENAMHI SILVIA (1 a 4)", {1: 0, 2: 1, 3: 2, 4: 3})}
#: Un departamento toma el nivel que alcanza al menos una de cada diez de sus cuencas. Con el máximo, casi toda la
#: sierra saldría en rojo cada día por una sola cuenca. Provisional.
PARTE_CUENCAS = 0.10


def nivel(modelo: str, valor: int) -> dict:
    nombre, tabla = ESCALA[modelo]
    if valor not in tabla:
        raise FuenteError(f"{nombre}: llegó el nivel {valor!r}; la escala cambió")
    return {"rango": tabla[valor], "texto": f"Nivel {valor} ({COLOR[tabla[valor]]})", "escala": nombre, "original": valor}


@lru_cache(maxsize=1)
def padrones() -> dict:
    return json.loads(PADRONES.read_text(encoding="utf-8"))


# --- Leer las capas -----------------------------------------------------------------------------------------------

def direccion(capa: str, campos: str, tope: int = 0) -> str:
    q = {"service": "WFS", "version": "1.0.0", "request": "GetFeature", "outputFormat": "application/json",
         "typeName": capa, "propertyName": campos}
    return f"{WFS}?{urlencode({**q, 'maxFeatures': tope} if tope else q, safe=':,')}"


def filas(contenido: bytes, capa: str, campos: str) -> list[dict]:
    """Las propiedades de cada fila, con su ``id``. Una capa vacía o sin un campo pedido es una falla, no un cero."""
    try:
        rasgos = json.loads(contenido)["features"]
    except (ValueError, KeyError, TypeError) as e:
        raise FuenteError(f"{capa}: no llegó GeoJSON ({contenido[:80]!r})") from e
    if not rasgos:
        raise FuenteError(f"{capa}: llegó vacía")
    faltan = [c for c in campos.split(",") if c not in rasgos[0]["properties"]]
    if faltan:
        raise FuenteError(f"{capa}: ya no trae {faltan}; trae {sorted(rasgos[0]['properties'])}")
    return [{**r["properties"], "id": r["id"]} for r in rasgos]


def fecha(filas_: list[dict], capa: str) -> date:
    """El día que dice la capa. GeoServer le pega una «Z» que no es una hora."""
    dias = {str(f["fecha"])[:10] for f in filas_}
    if len(dias) != 1:
        raise FuenteError(f"{capa}: mezcla {len(dias)} fechas: {sorted(dias)[:3]}")
    try:
        return datetime.strptime(dias.pop(), "%Y-%m-%d").date()
    except ValueError as e:
        raise FuenteError(f"{capa}: fecha ilegible: {e}") from e


def nivel_sonics(texto) -> int:
    m = re.fullmatch(r"Nivel ([123])", str(texto))
    if not m:
        raise FuenteError(f"SONICS: nivel {texto!r} fuera de «Nivel 1» a «Nivel 3»; la escala cambió")
    return int(m.group(1))


def por_nivel(filas_: list[dict], depto: Callable[[dict], str], cuanto: Callable[[dict], float]) -> dict[str, Counter]:
    """Departamento → nivel → cantidad (establecimientos o km)."""
    fuera: dict[str, Counter] = {}
    for f in filas_:
        fuera.setdefault(depto(f), Counter())[nivel_sonics(f["nivel"])] += cuanto(f)
    return fuera


def salud(filas_: list[dict]) -> dict[str, Counter]:
    return por_nivel(filas_, lambda f: str(f["estubigeo"])[:2], lambda f: 1)


def vias(filas_: list[dict]) -> dict[str, Counter]:
    return por_nivel(filas_, lambda f: str(f["coddep"]), lambda f: f["longitud"] / 1000)


# --- Armar --------------------------------------------------------------------------------------------------------

@dataclass
class Modelo:
    """Lo que dejó un modelo: su ficha para ``corridas`` y lo que aporta al documento."""

    ficha: dict
    pronosticos: list[dict] = field(default_factory=list)
    expuestos: list[dict] = field(default_factory=list)


def _ambito(codigo: str) -> dict:
    return {"nivel": "departamento", "codigo": codigo, "nombre": department_names()[codigo]}


def _pronostico(peligro: str, codigo: str, dia: date, hoy: date, nivel_: dict, lectura: str, fuente: str) -> dict:
    h = (dia - hoy).days
    return {"id": f"{peligro}:{codigo}:{dia}", "peligro": peligro, "ambito": _ambito(codigo), "dia": dia.isoformat(),
            "horizonte": h, "tramo": tramo(h), "clase": "modelo_oficial", "fuente": fuente, "nivel": nivel_,
            "probabilidades": [], "calibrado": False, "lectura": lectura}


def _expuesto(que: str, codigo: str, dia: date, cuenta: Counter, total: float) -> list[dict]:
    """Lo que está en el nivel más alto que haya ese día. Si no hay nada, ninguna fila."""
    alto = max((n for n, v in cuenta.items() if v > 0), default=0)
    if not alto:
        return []
    return [{"ambito": _ambito(codigo), "dia": dia.isoformat(), "que": que, "cantidad": min(round(cuenta[alto], 1), total),
             "total": total, "nivelMinimo": alto, "fuente": "senamhi-sonics"}]


def pasados(que: str, cuenta: dict[str, Counter]) -> list[str]:
    """Departamentos donde la capa lista más de lo que hay en el padrón: en pantalla queda el total, y se dice. El 29 de diciembre de 2026
    Loreto traía 147,7 km de vía en rojo y el MTC cuenta 129,9."""
    totales = padrones()[que]["total"]
    return [f"{department_names()[c]} lista {max(n.values()):.1f} y hay {totales[c]:g}" for c, n in sorted(cuenta.items())
            if c in totales and max(n.values()) > totales[c] + 0.05]


def dia_sonics(dia: date, hoy: date, eess: dict[str, Counter], km: dict[str, Counter]) -> tuple[list[dict], list[dict]]:
    """Los 25 departamentos de un día. Sin nada listado, el modelo no ve crecidas junto a centros de salud ni vías."""
    pronosticos, expuestos = [], []
    for codigo in sorted(department_names()):
        a, b = eess.get(codigo, Counter()), km.get(codigo, Counter())
        suyos = (_expuesto("establecimientos_salud", codigo, dia, a, padrones()["salud"]["total"][codigo])
                 + _expuesto("km_vias", codigo, dia, b, padrones()["vias"]["total"][codigo]))
        alto = max((e["nivelMinimo"] for e in suyos), default=0)
        n = nivel("sonics", alto) if alto else {"rango": 0, "texto": "Sin crecida prevista", "escala": ESCALA["sonics"][0], "original": 0}
        lectura = f"Ríos en nivel {alto} de 3 junto a centros de salud o vías" if alto else "Nada junto a ríos con crecida prevista"
        pronosticos.append(_pronostico("inundacion_fluvial", codigo, dia, hoy, n, lectura, "senamhi-sonics"))
        expuestos += suyos
    return pronosticos, expuestos


def nivel_cuencas(niveles: list[int]) -> int:
    """El nivel más alto que alcanza al menos una de cada diez cuencas."""
    return next(n for n in (4, 3, 2, 1) if sum(v >= n for v in niveles) >= PARTE_CUENCAS * len(niveles))


def dia_silvia(dia: date, hoy: date, filas_: list[dict]) -> list[dict]:
    valor = {int(f["id"].rsplit(".", 1)[1]): f["silvia"] for f in filas_}
    fuera = []
    for codigo, ids in padrones()["cuencas"]["de"].items():
        perdidas = [i for i in ids if i not in valor]
        if perdidas:
            raise FuenteError(f"SILVIA: faltan {len(perdidas)} cuencas de {codigo}, por ejemplo {perdidas[0]}; cambió la capa")
        niveles = [valor[i] for i in ids]
        alto = nivel_cuencas(niveles)
        cuantas = sum(v >= alto for v in niveles)
        lectura = f"{cuantas} de {len(ids)} cuencas en nivel {alto} o más" if alto > 1 else "Menos de una de cada diez cuencas con peligro"
        fuera.append(_pronostico("movimiento_masa", codigo, dia, hoy, nivel("silvia", alto), lectura, "senamhi-silvia"))
    return fuera


def _ficha(fuente: str, modelo: str, primero: date | None, ahora: str, estado: str, detalle: str) -> dict:
    """El SENAMHI publica el día de cada capa, no la hora de la corrida: se pone el comienzo de ese día en Lima."""
    return {"fuente": fuente, "modelo": modelo, "corrida": f"{primero}T05:00:00Z" if primero else ahora,
            "licencia": "SENAMHI, uso con cita de la fuente", "estado": estado, "detalle": detalle}


def _junta(fuente: str, modelo: str, dias: int, atraso: int, lee_dia: Callable[[int], tuple], hoy: date, ahora: str) -> Modelo:
    """Lee cada día por separado: uno que falla se cuenta y no tumba a los demás. ``atraso`` son los días normales."""
    fallas: list[str] = []

    def uno(k: int):
        try:
            return lee_dia(k)
        except FuenteError as e:
            fallas.append(str(e))
            return None

    with ThreadPoolExecutor(3) as hilos:
        leidos = [x for x in hilos.map(uno, range(1, dias + 1)) if x]
    if len({d for d, *_ in leidos}) < len(leidos):  # dos capas con el mismo día: no se sabe cuál vale
        leidos, fallas = [], [f"{modelo}: dos capas traen la misma fecha", *fallas]
    m = Modelo({}, [p for _, ps, _ in leidos for p in ps], [e for *_, es in leidos for e in es])
    primero = min((d for d, *_ in leidos), default=None)
    estado, detalle = _estado(fallas, dias, primero, hoy, atraso, bool(m.pronosticos))
    m.ficha = _ficha(fuente, modelo, primero, ahora, estado, detalle)
    return m


def _estado(fallas: list[str], dias: int, primero: date | None, hoy: date, atraso: int, sirve: bool) -> tuple[str, str]:
    if primero is None:
        return "error", f"No se leyó ningún día. {fallas[0]}"[:300]
    if fallas:
        return "error", f"Faltan {len(fallas)} de {dias} días. {fallas[0]}"[:300]
    if not sirve or (hoy - primero).days > atraso:
        return "atrasado", f"El modelo empieza el {primero}; se esperaba uno más nuevo"
    return "ok", f"Modelo, no observación. Empieza el {primero}"


def sonics(pide: Callable[[str], bytes], hoy: date, ahora: str) -> Modelo:
    sobran: set[tuple[str, str]] = set()

    def lee(capa: str, campos: str, tope: int = 0) -> list[dict]:
        return filas(pide(direccion(capa, campos, tope)), capa, campos)

    def dia(k: int):
        rio = f"dhi-seh-sonics:SONICS-PRONOSTICO-0{k}"
        cual = fecha(lee(rio, "fecha", 1), rio)
        a = salud(lee(f"dhi-seh-sonics:SONICS-EESS-PRONOSTICO-0{k}", "estubigeo,nivel"))
        b = vias(lee(f"dhi-seh-sonics:SONICS-VIAL-NACIONAL-PRONOSTICO-0{k}", "longitud,coddep,nivel"))
        for que, cuenta in (("salud", a), ("vias", b)):
            sobran.update((que, dicho) for dicho in pasados(que, cuenta))
        return cual, *(dia_sonics(cual, hoy, a, b) if cual >= hoy else ([], []))

    modelo = _junta("senamhi-sonics", "SENAMHI SONICS, crecidas de ríos", DIAS_SONICS, 1, dia, hoy, ahora)
    for que, dicho in sorted(sobran):
        print(f"  senamhi-sonics: la capa pasa del padrón de {que}: {dicho}; queda el total")
    return modelo


def silvia(pide: Callable[[str], bytes], hoy: date, ahora: str) -> Modelo:
    def dia(k: int):
        capa, campos = f"silvia:cuencas_nivel_12_prono{k}_silvia", "silvia,fecha"
        filas_ = filas(pide(direccion(capa, campos)), capa, campos)
        cual = fecha(filas_, capa)
        return cual, dia_silvia(cual, hoy, filas_) if cual >= hoy else [], []

    return _junta("senamhi-silvia", "SENAMHI SILVIA, movimientos en masa", DIAS_SILVIA, 0, dia, hoy, ahora)
