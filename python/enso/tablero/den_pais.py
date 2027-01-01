"""Cuántos casos de dengue se notificarían en todo el país en las cuatro semanas del pronóstico, con su rango.

Es una regla corta, elegida con los datos de 2000 a 2026 (``tools/dengue_pais.py``), y va aparte del modelo por distrito porque sumar
distritos no da el rango del país. Parte del nivel de la última semana cerrada, ya completada por el atraso, y le aplica dos cambios:

- el habitual de esa época del año: la mediana de lo que cambió el país, desde esa misma semana, en las temporadas anteriores;
- el de las dos últimas semanas, que se va apagando: una curva que sube no sube igual para siempre.

El rango sale de los errores de la misma regla en temporadas pasadas, y se probó en temporadas que no se usaron para calcularlo. La prueba
decide también hasta dónde llega: el bloque que no pasa (``bloques``, en ``datos/den_pais.json``) no se publica.

La prueba y la corrida diaria usan este mismo código: si alguien lo cambia, ``tests/test_tablero_dengue_pais.py`` lo dice.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from functools import lru_cache
from math import exp, log
from pathlib import Path
from statistics import median
from typing import NamedTuple, Optional

from .den_lista import Ventana, redondo
from .den_sala import aviso
from .ext_salud import fechas_se

DATOS = Path(__file__).parent / "datos/den_pais.json"
#: Con menos casos por semana, la regla no se ha probado.
MINIMO = 500
#: Las temporadas en que esa época del año tuvo menos de 30 casos no dicen cuánto cambia una epidemia.
HABITUAL_DESDE, HABITUAL_TEMPORADAS = 30, 3
#: Cada semana del cambio reciente pesa 0,7 de la anterior.
APAGA = 0.7
#: Desde qué parte de los casos del país ya no se proyecta sin un lugar. Menos no mueve la cifra, que va redondeada y con un rango mucho más ancho.
FALTA_PARTE = 0.05
#: La historia se alarga y la prueba se rehace una vez al año, con el modelo por distrito.
VIEJA = timedelta(days=400)


class Historia(NamedTuple):
    """Los casos de cada semana del país, por su domingo."""
    casos: dict[date, float]

    @classmethod
    def de(cls, doc: dict) -> "Historia":
        desde = date.fromisoformat(doc["desde"])
        return cls({desde + timedelta(weeks=i): n for i, n in enumerate(doc["valores"])})

    def log(self, domingo: date) -> Optional[float]:
        n = self.casos.get(domingo)
        return None if n is None else log(n + 1)


def _cambio(h: Historia, domingo: date, semanas: int) -> Optional[list[float]]:
    """Lo que cambió el país desde esa semana, en logaritmo; nada si había muy pocos casos o falta alguna."""
    alrededor = [h.casos.get(domingo + timedelta(weeks=i)) for i in (-1, 0, 1)]
    if None in alrededor or sum(alrededor) < 3 * HABITUAL_DESDE:
        return None
    logs = [h.log(domingo + timedelta(weeks=i)) for i in range(semanas + 1)]
    return None if None in logs else [x - logs[0] for x in logs[1:]]


def _mismo_domingo(domingo: date, anios: int) -> date:
    """El domingo que cae más cerca de esa misma fecha, tantos años antes: a cuatro días o menos. Son años de 365,25 días y no de 52 semanas, que se corren
    un día y cuarto por año, y no números de semana: así, ni la 53 ni el 29 de febrero se quedan sin pareja."""
    return domingo - timedelta(weeks=round(anios * 365.25 / 7))


def habitual(h: Historia, domingo: date, semanas: int) -> Optional[list[float]]:
    """El cambio de siempre en esa época: la mediana de las temporadas anteriores a ``domingo``. Nunca mira hacia adelante."""
    cambios = [_cambio(h, _mismo_domingo(domingo, anios), semanas) for anios in range(1, domingo.year - min(h.casos).year + 1)]
    utiles = [c for c in cambios if c]
    return [median(x) for x in zip(*utiles)] if len(utiles) >= HABITUAL_TEMPORADAS else None


def apagado(semanas: int, por: float = APAGA) -> list[float]:
    """Cuánto pesa el cambio reciente al cabo de 1, 2, 3… semanas."""
    return [sum(por ** k for k in range(1, n + 1)) for n in range(1, semanas + 1)]


def combina(nivel: float, ritmo: float, epoca: list[float]) -> list[float]:
    """Los casos de cada semana: mitad del cambio habitual de la época y mitad del reciente, que se apaga. ``nivel`` y ``ritmo`` van en logaritmo."""
    return [exp(nivel + 0.5 * e + 0.5 * ritmo * a) for e, a in zip(epoca, apagado(len(epoca)))]


def trayectoria(h: Historia, domingo: date, ultimas: list[float], semanas: int) -> Optional[list[float]]:
    """Los casos de cada semana que sigue. ``ultimas``: las tres últimas cerradas, ya completadas, de la más vieja a la más nueva."""
    epoca = habitual(h, domingo, semanas)
    if epoca is None:
        return None
    antes, _, ahora = (log(n + 1) for n in ultimas)
    return combina(ahora, (ahora - antes) / 2, epoca)


class Proyeccion(NamedTuple):
    esperado: float
    rango: tuple[float, float]
    #: El nivel de partida es más alto que cualquier semana de la historia: la regla no ha visto nada así.
    sin_precedente: bool


class NoAlcanza(ValueError):
    """Por qué hoy no hay proyección, en palabras para quien la lee."""


class Calma(NoAlcanza):
    """No la hay porque hay pocos casos. Es lo normal en una temporada tranquila: se dice en su lugar y no es un aviso."""


@lru_cache
def ficha() -> dict:
    return json.loads(DATOS.read_text(encoding="utf-8"))


def _entrada(ultimas: list[Optional[float]]) -> list[float]:
    """La regla solo mira la primera y la última de las tres: la de en medio puede venir estimada. Así, la semana 52, que la sala deja de mostrar
    antes de cerrarse, no quita la proyección apenas empieza enero."""
    if len(ultimas) != 3 or None in ultimas:
        raise NoAlcanza("a la fuente le falta la última semana cerrada o la de dos semanas antes")
    if min(ultimas) <= 0:
        raise NoAlcanza("alguna de las tres últimas semanas cerradas no trae casos")
    if sum(ultimas[-2:]) / 2 < MINIMO:
        raise Calma(f"solo se da con {MINIMO} casos por semana o más en el país, y hoy hay menos")
    return ultimas


def proyecta(domingo: date, ultimas: list[Optional[float]], doc: Optional[dict] = None) -> Proyeccion:
    """La de las cuatro semanas del pronóstico, de la segunda a la quinta después de ``domingo``, la última cerrada."""
    f = doc or ficha()
    b = f["bloques"][0]
    if not b["publica"]:
        raise NoAlcanza("en las temporadas anteriores, su rango fue demasiado ancho o acertó poco")
    ultimas, h = _entrada(ultimas), Historia.de(f["historia"])
    camino = trayectoria(h, domingo, ultimas, b["hasta"])
    if camino is None:
        raise NoAlcanza("no hay temporadas anteriores con que comparar esta época del año")
    centro = sum(camino[b["desde"] - 1:])
    return Proyeccion(centro, (centro * exp(-b["margen"]), centro * exp(b["margen"])), ultimas[-1] > max(h.casos.values()))


# --- Lo que va en el documento --------------------------------------------------------------------------------------------

def _doc(p: Proyeccion, f: dict) -> dict:
    este, segundo = f["bloques"]
    return {"esperado": redondo(p.esperado), "rango": [redondo(x) for x in p.rango], "sinPrecedente": p.sin_precedente,
            "prueba": {"temporadas": este["temporadas"], "fechas": este["fechas"], "dentro": este["dentro"], "contraIgual": este["comparadas"][f["regla"]]["contraIgual"]},
            "segundoMes": {"seDa": False, "veces": round(exp(2 * segundo["margen"]), 1)}}


def _de_hoy(v: Ventana, f: dict) -> Proyeccion:
    """Con las semanas completadas, como el resto del documento. En las dos que mandan no vale un promedio de sus lados."""
    antes, medio, ahora = [sum(c) for c in zip(*v.casos.values())][-3:]
    leida = [n is not None for n in v.pais[-3:]]
    return proyecta(fechas_se(*v.semana)[0], [antes if leida[0] else None, medio, ahora if leida[2] else None], f)


def _comprueba_que_esten(v: Ventana, ausentes: dict[str, dict]) -> None:
    """Sin Lima, el país «bajaría» un tercio y la proyección con él. ``ausentes``: los lugares que dejaron de venir (``den_archivo``), por su nombre, con lo
    que traían en cada semana."""
    traian = {lugar: sum(n for _, n in sorted((int(s), n) for s, n in x["semanas"].items())[-4:]) / min(4, len(x["semanas"])) for lugar, x in ausentes.items() if x["semanas"]}
    hay = sum(sum(c[-4:]) for c in v.casos.values()) / 4
    if sum(traian.values()) >= FALTA_PARTE * (hay + sum(traian.values())) > 0:
        raise NoAlcanza(f"a la fuente le faltan casos que antes traía de {', '.join(sorted(traian, key=lambda k: -traian[k])[:3])}")


def _hasta(f: dict) -> date:
    """El último día de la historia con que compara."""
    return max(Historia.de(f["historia"]).casos) + timedelta(days=6)


def publica(v: Ventana, hoy: date, doc: Optional[dict] = None, ausentes: Optional[dict[str, dict]] = None) -> tuple[dict, list[dict]]:
    """Lo que se suma a ``pais`` y los avisos. Sin proyección, ``sinProyeccion`` dice por qué: nunca falta en silencio."""
    f = doc or ficha()
    avisos = [aviso("den-proyeccion-vieja", f"La proyección del país compara con temporadas anteriores que llegan hasta el {_hasta(f):%d/%m/%Y}.")] if (
        hoy - date.fromisoformat(f["ajustadoEl"]) > VIEJA) else []  # qué hacer con este aviso va en docs/operaciones.md, no en la página
    try:
        _comprueba_que_esten(v, ausentes or {})
        return {"proyeccion": _doc(_de_hoy(v, f), f), "sinProyeccion": None}, avisos
    except NoAlcanza as exc:
        dicho = [] if isinstance(exc, Calma) else [aviso("den-sin-proyeccion", f"Hoy no hay proyección de casos del país: {exc}.")]
        return {"proyeccion": None, "sinProyeccion": f"{exc}"}, avisos + dicho
