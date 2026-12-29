"""Arma ``tablero-radar/1``: lo que ve cada radar ahora, hacia dónde va y a qué hora llegaría a cada lugar (docs/tormentas.md, D11).

Va una entrada por radar, cada una con su hora: si el de Lima se atrasa, Piura no espera. Lo que el radar no alcanza a ver sale como «no se
sabe» y nunca como seco."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np

from ..tormentas.celulas import Tormenta
from ..tormentas.documento import CLASES, SIN_DATO, capitales, comprime, iso
from . import pronostico as pr
from .rejilla import SITIOS, Rejilla, alcanza, en_rango

ESQUEMA = "tablero-radar/1"
NOTA = ("Pronóstico experimental del Observatorio ENSO Perú, calculado con imágenes de radar del SENAMHI. No es un aviso oficial: los emite el "
        "SENAMHI.")
#: La leyenda que piden sus términos (sección 5), tal cual.
CREDITO = ("Información recopilada y trabajada por el Servicio Nacional de Meteorología e Hidrología del Perú. El uso que se le da a esta "
           "información es de mi (nuestra) entera responsabilidad.")
#: Los minutos que se dibujan, además del de la imagen.
PASOS = (30, 60, 90, 120)
VENCE = timedelta(minutes=pr.HASTA)
CINCO = timedelta(minutes=5)
MAXIMO_MANCHAS = 40
AJUSTE = Path(__file__).with_name("ajuste.json")
#: Los radares que se siguen pero de los que no sale ningún pronóstico, porque lo que marcan no resultó ser lluvia (``tools/radar_ecos.py``). De Lima el SENAMHI publica
#: solo la señal sin filtrar: el 29 de diciembre de 2026 marcaba lluvia en 47 de cada 100 casos en que el satélite no veía nada. Sale de aquí cuando pase esa cuenta.
SIN_COMPROBAR = ("LIM",)


class Ajuste(NamedTuple):
    """Lo que salió del examen de un radar. ``habla``: por intensidad, hasta qué ventana se da un porcentaje (0: ninguna). ``pesos``: por
    intensidad y ventana. ``aciertos``: las llegadas que anunció y las que hubo, o ``None`` si todavía no se midió."""

    habla: dict[str, int]
    pesos: dict[str, dict[str, list[float]]]
    aciertos: Optional[dict]


SIN_AJUSTE = Ajuste({u: 0 for u in pr.UMBRALES}, {}, None)


#: De lo que cuenta ``radar_examen``, lo que se publica.
ACIERTOS = ("dias", "diasConLlegadas", "dijo", "dijoYLlego", "llegaron", "minutosDeError")


def _ajuste(x: dict) -> Ajuste:
    return Ajuste(x["habla"], x["pesos"], x["aciertos"] and {k: x["aciertos"][k] for k in ACIERTOS})


@lru_cache(maxsize=1)
def ajustes() -> dict[str, Ajuste]:
    return {clave: _ajuste(x) for clave, x in json.loads(AJUSTE.read_text(encoding="utf-8")).items()} if AJUSTE.exists() else {}


def _punto(r: Rejilla, centro: tuple[float, float]) -> list[float]:
    return [round(x, 3) for x in r.punto(*centro)]


def _clases(a: pr.Arrastre, k: int) -> str:
    """La lluvia dentro de ``k`` pasos, en las clases del mapa. Detrás de un cerro, o donde el aire viene de donde no se ve, sale la lluvia que se vio
    venir; lo que no se dice es que esté seco. Con una sola imagen no se sabe adónde va."""
    clave, clase = a.rejilla.clave, np.digitize(a.pasos[k], CLASES)
    sabe = alcanza(clave) & (a.sabe[k] >= 1 - pr.FALTA)
    if k == 0 or len(a.cuadros) > 1:
        sabe = en_rango(clave) & (sabe | (clase > 0))
    return comprime(np.where(sabe, clase, SIN_DATO))


def _tendencia(t: Tormenta, a: pr.Arrastre) -> Optional[str]:
    """Que recién aparece se dice solo si hay una imagen de media hora antes en la que no estaba; si no la hay, no se sabe."""
    habia = any(20 <= (a.hora - c.hora).total_seconds() / 60 <= 40 for c in a.cuadros)
    return t.tendencia(a.hora) or ("recién aparece" if habia else None)


def _mancha(t: Tormenta, numero: int, a: pr.Arrastre) -> dict:
    futuro = [_punto(a.rejilla, t.dentro_de(m)) for m in (30, 60)]
    return {"id": numero, "centro": _punto(a.rejilla, t.centro), "areaKm2": max(1, round(t.area_km2)), "maximoMmH": round(t.maximo, 1),
            "velocidadKmH": round(t.rapidez), "rumbo": t.rumbo, "tendencia": _tendencia(t, a), "futuro": futuro if t.rumbo else []}


def _rato(imagen: datetime, ll: pr.Llegada) -> list[str]:
    """Entre qué horas, hacia afuera y de 5 en 5 minutos: una hora al minuto diría una precisión que no hay. Nunca antes de la imagen: ahí se vio que no."""
    desde, hasta = (imagen + timedelta(minutes=m) for m in ll.entre)
    return [iso(max(imagen, desde - (desde - datetime.min.replace(tzinfo=desde.tzinfo)) % CINCO)), iso(hasta + (datetime.min.replace(tzinfo=hasta.tzinfo) - hasta) % CINCO)]


def _llega(a: pr.Arrastre, lugar: tuple[int, int], umbral: float) -> Optional[dict]:
    ll = pr.llegada(a, lugar, umbral)
    return ll and {"hora": iso(a.hora + timedelta(minutes=ll.minutos)), "entre": _rato(a.hora, ll) if ll.minutos else None, "yaLlueve": ll.minutos == 0,
                   "maximoMmH": round(ll.maximo, 1)}


def _en_pct(p: float) -> int:
    """De 5 en 5: más fino diría una precisión que no hay. Nunca 0 ni 100."""
    return int(min(max(5 * round(20 * p), 5), 95))


class Pronostico:
    """Un radar ya movido, con lo que se le puede preguntar de cada lugar."""

    def __init__(self, a: pr.Arrastre, ajuste: Ajuste):
        self.a, self.ajuste = a, ajuste
        self.quieta = pr.arrastra(a.rejilla.clave, a.cuadros, quieta=True)
        ve = alcanza(a.rejilla.clave)  # detrás de un cerro no se sabe aunque alrededor sí se vea
        self.hoy, self.sabe = ve & (a.sabe[0] >= 1 - pr.FALTA), [ve & pr.se_sabe(a, n) for n in pr.VENTANAS]
        self.p = {u: [self._p(u, n) for n in pr.VENTANAS if n <= ajuste.habla[u]] for u in pr.UMBRALES}

    def _p(self, umbral: str, ventana: int) -> np.ndarray:
        movida, quieta = (pr.rasgos(x, ventana, pr.UMBRALES[umbral]) for x in (self.a, self.quieta))
        return pr.probabilidad(pr.mezcla(movida, quieta), self.ajuste.pesos[umbral][str(ventana)])

    def en_rango(self, celda: Optional[tuple[int, int]]) -> bool:
        return celda is not None and bool(en_rango(self.a.rejilla.clave)[celda])

    def lugar(self, nombre: str, lat: float, lon: float) -> dict:
        """``seSabeHasta``: hasta qué hora el aire que llega viene de donde el radar ve; la de la imagen, si ni ahora se ve."""
        celda = self.a.rejilla.celda(lat, lon)
        hoy = [self.hoy, *self.sabe]
        seguidas = max(next((i for i, s in enumerate(hoy) if not s[celda]), len(hoy)) - 1, 0)
        minutos = pr.VENTANAS[seguidas][1] if seguidas else 0
        return {"nombre": nombre, "punto": [lat, lon], "lluvia": _llega(self.a, celda, pr.UMBRALES["lluvia"]), "fuerte": _llega(self.a, celda, pr.UMBRALES["fuerte"]),
                "seSabeHasta": iso(self.a.hora + timedelta(minutes=minutos)),
                "p": {u: [_en_pct(float(x[celda])) if self.sabe[i][celda] else None for i, x in enumerate(ps)] for u, ps in self.p.items()}}


def _sin_saber(hasta: list[str], imagen: datetime) -> list[int]:
    """De los lugares sin lluvia, de cuántos ya no se sabe a la hora de la imagen y desde que termina cada ventana menos la última."""
    desde = [iso(imagen + timedelta(minutes=m)) for m in (0, *(b for _, b in list(pr.VENTANAS.values())[:-1]))]
    return [sum(h <= m for h in hasta) for m in desde]


def _distritos(p: Pronostico) -> dict:
    """Los distritos cuya capital tiene lluvia ahora o la tendría en 2 horas, primero la fuerte y la que llega antes; cuántos se miraron, y de cuántos no se sabe."""
    todos = [{"ubigeo": ubigeo, **p.lugar(*resto)} for ubigeo, *resto in capitales() if p.en_rango(p.a.rejilla.celda(*resto[1:]))]
    salen = [d for d in todos if d["lluvia"]]
    salen.sort(key=lambda d: (d["fuerte"] is None, (d["fuerte"] or d["lluvia"])["hora"], d["ubigeo"]))
    return {"distritos": salen, "distritosVistos": len(todos), "distritosSinSaber": _sin_saber([d["seSabeHasta"] for d in todos if not d["lluvia"]], p.a.hora)}


def de_un_radar(clave: str, cuadros: list[pr.Cuadro], ajuste: Ajuste = SIN_AJUSTE) -> dict:
    a = pr.arrastra(clave, cuadros)
    r, s, p, manchas = a.rejilla, SITIOS[clave], Pronostico(a, ajuste), pr.manchas(a)
    return {"clave": clave, "nombre": r.nombre, "imagen": iso(a.hora), "imagenes": len(a.cuadros), "venceEn": iso(a.hora + VENCE),
            "radar": {"punto": [s.lat, s.lon], "alcanceKm": s.km[1], "cercaKm": r.cerca, "deEco": clave == "LIM"},
            "malla": {"norte": round(r.norte, 5), "oeste": round(r.oeste, 5), "paso": round(r.paso, 7), "filas": r.filas, "columnas": r.columnas, "clases": list(CLASES)},
            "ahora": _clases(a, 0), "pasos": [{"minutos": m, "datos": _clases(a, m // pr.PASO)} for m in PASOS],
            "manchas": [_mancha(t, i + 1, a) for i, t in enumerate(manchas[:MAXIMO_MANCHAS])], "manchasVistas": len(manchas),
            "ciudad": p.lugar(*r.ciudad), **_distritos(p), "habla": ajuste.habla, "aciertos": ajuste.aciertos}


def documento(radares: list[dict], ahora: datetime, demo: bool, ultimas: Optional[dict[str, str]] = None) -> dict:
    """``ultimas``: la última imagen que se pudo leer de cada radar que se sigue, también de los que hoy no salen: así se nota que uno se calló. ``sinComprobar``: de
    cuáles no se da pronóstico aunque haya imágenes, para que la página diga por qué y no que faltan."""
    salen = {x["clave"]: x["imagen"] for x in radares}
    return {"schema": ESQUEMA, "nota": NOTA, "credito": CREDITO, "demo": demo, "generadoEn": iso(ahora), "venceEn": max((x["venceEn"] for x in radares), default=iso(ahora + VENCE)),
            "ventanas": [list(v) for v in pr.VENTANAS.values()], "ultimas": {**(ultimas or {}), **salen}, "sinComprobar": [k for k in SIN_COMPROBAR if k not in salen], "radares": radares}


def escribe(doc: dict) -> bytes:
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
