"""¿Cambia lo que se informa sembrado después de un año caluroso, seco o de precios altos? Cinco preguntas, su regla y las frases firmadas. Deja ``partes/siembra.json``.

La pregunta, la regla y lo que salió: ``docs/tablero/cadenas/efectos-siembra.md``. Las frases van juntas (K24): la de la lluvia sola haría creer que el calor y el precio no se miraron.

Uso, desde ``python/``: ``python -m enso.cadenas.efectos_siembra CARPETA SALIDA.json``. ``CARPETA`` trae lo que deja ``efectos_siembra_panel``.
"""

from __future__ import annotations

import json
import sys
from math import exp, log
from pathlib import Path
from typing import Mapping, NamedTuple, Sequence

import numpy as np

from .efectos_siembra_panel import filas

#: Validación firma las frases con sus cifras. Si al volver a medir cambia una, la página la rechaza hasta que se firme otra.
FIRMA = "Validación, 1 de enero de 2027"
TITULO = "De 2000 a 2025, no se ve que se informe menos papa sembrada con el calor ni con el precio. Con la falta de lluvia, las oficinas de agricultura suelen informar 4 % menos."
LLUVIA = ("Cuando llueve 30 % menos antes y durante la siembra, las oficinas de agricultura suelen informar 4 % menos papa sembrada (entre 2 y 7 % menos), en los 13 departamentos donde "
          "suele llover en esa época.")
CALOR = ("No se ve que un año más caluroso cambie cuánto se informa sembrado de papa, ni de cebolla, tomate y zanahoria. En ninguno de esos años el mar del norte se calentó tanto como "
         "en 2026.")
PRECIO = "Cuando la papa valía 50 % más antes de la siembra, se informó casi la misma papa sembrada: entre 1 % menos y 5 % más."
FUENTES = [{"institucion": "MIDAGRI, siembras y precio en chacra (SIEA)", "url": "https://siea.midagri.gob.pe/"},
           {"institucion": "Boletines del ministerio de 2001 a 2015, reunidos por Crofils, Gallic y Vermandel (2024)", "url": "https://3wen.github.io/weather-peru/"},
           {"institucion": "SENAMHI, lluvia PISCOp v3.0", "url": "https://doi.org/10.6084/m9.figshare.32411886.v2"},
           {"institucion": "SENAMHI, temperatura PISCOt v1.2.1", "url": "https://doi.org/10.6084/m9.figshare.35281606.v1"}]

MINIMO = {"papa": 500, "cebolla": 100, "tomate": 50, "zanahoria": 50}
COSTA = ("04", "11", "14", "15", "18", "20", "23")
VERDURAS = ("cebolla", "tomate", "zanahoria")
#: Los dos tramos vienen de dos fuentes: el boletín hasta 2015-16 y el anuario desde 2016-17.
SEGUNDO = 2016
MAS_SECA = 2022
VECES = 4000
Z90, Z95, Z99 = 1.645, 1.960, 2.576
IGUAL = 5.0


class Pregunta(NamedTuple):
    alimentos: tuple[str, ...]
    causas: tuple[str, ...]
    al_lado: tuple[str, ...]
    por: float
    """Cuánto de la causa se dice: medio grado, 30 % menos lluvia, 50 % más cara."""
    igual: float
    """Por cuánto de la causa se juzga «más o menos lo mismo»: un grado, no medio."""


_CALOR, _LLUVIA = ("calor_antes", "calor_siembra"), ("lluvia_antes", "lluvia_siembra")
PREGUNTAS = {"papa-calor": Pregunta(("papa",), _CALOR, (), 0.5, 1.0), "papa-lluvia": Pregunta(("papa",), _LLUVIA, (), log(0.7), log(0.7)),
             "papa-precio": Pregunta(("papa",), ("precio",), ("sembrado_antes", "calor_antes"), log(1.5), log(1.5)),
             "verduras-calor": Pregunta(VERDURAS, _CALOR, (), 0.5, 1.0), "verduras-precio": Pregunta(VERDURAS, ("precio",), ("sembrado_antes", "calor_antes"), log(1.5), log(1.5))}


class Panel(NamedTuple):
    """Una fila por alimento, departamento y campaña."""

    alimento: np.ndarray
    lugar: np.ndarray
    campana: np.ndarray
    peso: np.ndarray
    sembrado: np.ndarray
    causas: Mapping[str, np.ndarray]

    def con(self, k: np.ndarray) -> "Panel":
        return Panel(self.alimento[k], self.lugar[k], self.campana[k], self.peso[k], self.sembrado[k], {n: v[k] for n, v in self.causas.items()})

    def sin(self, *campanas: int) -> "Panel":
        return self.con(~np.isin(self.campana, campanas))

    def solo(self, alimentos: Sequence[str]) -> "Panel":
        return self.con(np.isin(self.alimento, alimentos))

    @property
    def unidad(self) -> np.ndarray:
        return np.char.add(self.alimento, self.lugar)

    @property
    def tramo(self) -> np.ndarray:
        return (self.campana >= SEGUNDO).astype(int)


class Cifra(NamedTuple):
    """Por unidad de causa, en logaritmos."""

    valor: float
    error: float

    def dice(self, por: float) -> float:
        return round(100 * (exp(self.valor * por) - 1), 1)

    def rango(self, por: float, z: float = Z95) -> list[float]:
        return sorted(round(100 * (exp((self.valor + s * z * self.error) * por) - 1), 1) for s in (-1, 1))

    def sin_cero(self, z: float) -> bool:
        return abs(self.valor) > z * self.error


def _por(claves: np.ndarray, v: np.ndarray, que) -> np.ndarray:
    sale = np.empty(len(v))
    for c in np.unique(claves):
        sale[claves == c] = que(v[claves == c])
    return sale


def _usual(p: Mapping[str, np.ndarray]) -> np.ndarray:
    return _por(np.array([f"{a}{l}{c >= SEGUNDO}" for a, l, c in zip(p["alimento"], p["lugar"], p["campana"])]), p["hectareas"], np.median)


def _un_ano_antes(p: Panel) -> np.ndarray:
    de = dict(zip(zip(p.unidad, p.campana), p.sembrado))
    return np.array([de.get((u, c - 1), np.nan) for u, c in zip(p.unidad, p.campana)])


def _columnas(ruta: Path) -> dict[str, np.ndarray]:
    x = list(filas(ruta))
    textos = {c: np.array([f[c] for f in x]) for c in ("alimento", "lugar")}
    return {**textos, "campana": np.array([int(f["campana"]) for f in x]), **{c: np.array([float(f[c] or "nan") for f in x]) for c in ("hectareas", *_CALOR, *_LLUVIA, "precio")}}


def lee(ruta: Path) -> Panel:
    """Quedan los departamentos con bastante del alimento. Un salto a más del triple o a menos de la tercera parte se deja en ese tope."""
    t = _columnas(ruta)
    usual = _usual(t)
    k = usual >= np.array([MINIMO[a] for a in t["alimento"]])
    t, usual = {c: v[k] for c, v in t.items()}, usual[k]
    del_ano = np.char.add(t["alimento"], t["campana"].astype(str))
    p = Panel(t["alimento"], t["lugar"], t["campana"], usual / _por(del_ano, usual, np.sum), np.log(np.clip(t["hectareas"] / usual, 1 / 3, 3)),
              {**{c: t[c] for c in (*_CALOR, *_LLUVIA)}, "precio": np.log(t["precio"])})
    return p._replace(causas={**p.causas, "sembrado_antes": _un_ano_antes(p)})


# --- La cuenta ---------------------------------------------------------------------------------------------------------------

def _cada_una(claves: np.ndarray) -> np.ndarray:
    return (claves[:, None] == np.unique(claves)[None, :]).astype(float)


def _fijos(p: Panel, por_campana: bool) -> np.ndarray:
    """El nivel y la tendencia de cada departamento en cada tramo; y, si se pide, lo que cada campaña tuvo en todo el país."""
    suyo = np.char.add(p.unidad, p.tramo.astype(str))
    nivel = _cada_una(suyo)
    del_pais = [_cada_una(np.char.add(p.alimento, p.campana.astype(str)))] if por_campana else []
    return np.hstack([nivel, nivel * (p.campana - _por(suyo, p.campana.astype(float), np.mean))[:, None], *del_pais])


class Cuenta:
    """Mínimos cuadrados, cada departamento con el peso de sus hectáreas usuales. Se suman los cambios de todas las causas."""

    def __init__(self, p: Panel, causas: Sequence[str], al_lado: Sequence[str] = (), por_campana: bool = False):
        X, Z = (np.column_stack([p.causas[c] for c in cs]) if cs else np.empty((len(p.campana), 0)) for cs in (causas, al_lado))
        k = np.isfinite(X).all(1) & np.isfinite(Z).all(1)
        self.p, self.raiz = p.con(k), np.sqrt(p.peso[k])
        U, s, _ = np.linalg.svd(np.hstack([_fijos(self.p, por_campana), Z[k]]) * self.raiz[:, None], full_matrices=False)
        self.Q = U[:, s > s[0] * 1e-9]
        self.y = self._limpia(self.p.sembrado * self.raiz)
        # Se baraja lo que queda de la causa sin lo que va al lado: si no, el azar sale más angosto de lo que es.
        self.X = self._limpia(X[k] * self.raiz[:, None]) / self.raiz[:, None] if al_lado else X[k]

    def _limpia(self, v: np.ndarray) -> np.ndarray:
        return v - self.Q @ (self.Q.T @ v)

    def suma(self, X: np.ndarray) -> float:
        X = self._limpia(X * self.raiz[:, None])
        return float(np.linalg.solve(X.T @ X, X.T @ self.y).sum())

    def _palanca(self) -> tuple[np.ndarray, np.ndarray]:
        X = self._limpia(self.X * self.raiz[:, None])
        A = np.linalg.inv(X.T @ X)
        return X @ A.sum(1), self.y - X @ (A @ (X.T @ self.y))

    def pesos(self) -> dict[int, float]:
        """Qué parte de la respuesta pone cada campaña. Sale solo de las causas."""
        l = self._palanca()[0] ** 2
        return {int(c): float(l[self.p.campana == c].sum() / l.sum()) for c in np.unique(self.p.campana)}

    def por_grupo(self) -> float:
        """Error con las campañas como grupos. Solo, da 5 a 8 falsas alarmas de cada 100 donde debería dar una: nunca va sin el de barajar."""
        l, e = self._palanca()
        s = [float((l * e)[self.p.campana == c].sum()) for c in np.unique(self.p.campana)]
        return float(np.sqrt(np.square(s).sum() * len(s) / (len(s) - 1)))

    def _tabla(self) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        us, fila = np.unique(self.p.unidad, return_inverse=True)
        cs, columna = np.unique(self.p.campana, return_inverse=True)
        t = np.full((len(us), len(cs), self.X.shape[1]), np.nan)
        t[fila, columna] = self.X
        return t, fila, columna, cs

    def barajadas(self, veces: int = VECES, semilla: int = 1) -> np.ndarray:
        """El cambio que saldría si cada campaña hubiera tenido las causas de otra, con todos sus departamentos juntos y sin salir de su tramo."""
        rng, (t, fila, columna, cs) = np.random.default_rng(semilla), self._tabla()
        tramos, sale = [np.flatnonzero(cs < SEGUNDO), np.flatnonzero(cs >= SEGUNDO)], np.empty(veces)
        for n in range(veces):
            de = np.arange(len(cs))
            for k in tramos:
                de[k] = rng.permutation(k)
            X = t[fila, de[columna]]
            sale[n] = self.suma(np.where(np.isfinite(X), X, np.nanmean(X, axis=0)))
        return sale

    def cifra(self, veces: int = VECES) -> Cifra:
        return Cifra(self.suma(self.X), max(float(self.barajadas(veces).std()), self.por_grupo()))


# --- La regla ----------------------------------------------------------------------------------------------------------------

def _valor(p: Panel, q: Pregunta) -> float:
    c = Cuenta(p.solo(q.alimentos), q.causas, q.al_lado)
    return c.suma(c.X)


def _por_dentro(p: Panel, q: Pregunta) -> bool:
    """En la papa, la sierra va como el total. En las verduras, al menos dos de las tres."""
    signo = np.sign(_valor(p, q))
    if q.alimentos == ("papa",):
        return np.sign(_valor(p.con(~np.isin(p.lugar, COSTA)), q)) == signo
    return sum(np.sign(_valor(p.solo((a,)), q)) == signo for a in q.alimentos) >= 2


def _mismo_signo(p: Panel, q: Pregunta, c: Cuenta, marzo: Panel) -> bool:
    pesan = c.pesos()
    dos = sorted(pesan, key=pesan.get)[-2:]
    otras = [_valor(p.con(p.tramo == t), q) for t in (0, 1)] + [_valor(p.sin(x), q) for x in pesan] + [_valor(p.sin(*dos), q)]
    if not q.al_lado:
        otras.append(_valor(marzo, q))
    return len({np.sign(x) for x in (_valor(p, q), *otras)}) == 1


def aguanta(p: Panel, q: Pregunta, c: Cuenta, marzo: Panel) -> bool:
    """Lo que se pide además de que el rango no toque el cero. Lo de la campaña más seca es solo de la lluvia: ya se sabía que fue la de menos papa."""
    sin_la_seca = q.causas != _LLUVIA or _valor(p.sin(MAS_SECA), q) / _valor(p, q) >= 0.5
    return sin_la_seca and _mismo_signo(p, q, c, marzo) and _por_dentro(p, q)


class Hallado(NamedTuple):
    cifra: Cifra
    palabra: str
    casi_igual: bool
    campanas: int
    departamentos: int


def responde(p: Panel, marzo: Panel, q: Pregunta, veces: int = VECES) -> Hallado:
    """La palabra la pone el programa. Nunca «efecto»: eso lo firma Validación."""
    c = Cuenta(p.solo(q.alimentos), q.causas, q.al_lado)
    x = c.cifra(veces)
    va = x.sin_cero(Z99) and aguanta(p, q, c, marzo)
    bajo, alto = x.rango(q.igual)
    return Hallado(x, "asociacion" if va else "no-se-ve", not va and -IGUAL <= bajo and alto <= IGUAL, len(np.unique(c.p.campana)), len(np.unique(c.p.lugar)))


# --- Lo que sale -------------------------------------------------------------------------------------------------------------

def _sale(h: Hallado, q: Pregunta) -> dict:
    return {"valor": h.cifra.dice(q.por), "rango": h.cifra.rango(q.por), "campanas": h.campanas, "departamentos": h.departamentos}


def _campana(c: int) -> str:
    return f"{c}-{(c + 1) % 100:02d}"


def arma(hallado: Mapping[str, Hallado], primera: int, ultima: int) -> dict:
    """Vence dos años y medio después de la última cosecha medida: para entonces el ministerio ya cerró otra campaña y toca volver a medir."""
    de = {k: _sale(h, PREGUNTAS[k]) for k, h in hallado.items()}
    palabra = {k: h.palabra for k, h in hallado.items()}
    if len({palabra["papa-calor"], palabra["verduras-calor"]}) > 1:
        raise ValueError("el calor ya no dice lo mismo de la papa y de las verduras: hacen falta dos frases")
    return {"siembra": [{
        "id": "papa", "firma": FIRMA, "fuentes": FUENTES, "frase": TITULO, "campanas": f"{_campana(primera)} a {_campana(ultima)}", "vence": f"{ultima + 3}-12-31",
        "lluvia": {"frase": LLUVIA, "evidencia": palabra["papa-lluvia"], "porcentajeDeLluvia": -30, **de["papa-lluvia"]},
        "calor": {"frase": CALOR, "evidencia": palabra["papa-calor"], "grados": PREGUNTAS["papa-calor"].por, "papa": de["papa-calor"], "verduras": de["verduras-calor"]},
        "precio": {"frase": PRECIO, "evidencia": palabra["papa-precio"], "porcentajeDePrecio": 50, **de["papa-precio"]}}]}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    p, marzo = (lee(Path(argv[0]) / n) for n in ("siembra-panel.csv", "siembra-panel-marzo.csv"))
    hallado = {k: responde(p, marzo, q) for k, q in PREGUNTAS.items()}
    for k, h in hallado.items():
        print(k, h.palabra, "más o menos lo mismo" if h.casi_igual else "", _sale(h, PREGUNTAS[k]))
    Path(argv[1]).write_text(json.dumps(arma(hallado, int(p.campana.min()), int(p.campana.max())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
