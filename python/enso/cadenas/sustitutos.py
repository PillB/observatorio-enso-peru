"""Si falta papa, ¿qué se come en su lugar, cuánto cuesta y cuánto hay? Una cuenta con precios al por mayor y toneladas de Lima: no dice qué causa qué.

El 15 de diciembre de 2026 el INS recomendó alternar la papa con camote, yuca, olluco o plátano, según la disponibilidad y los precios de cada localidad. Esto pone los dos
números al lado, y siempre juntos: que salen más baratos y que no alcanzan. Si una de las dos deja de ser cierta, no sale nada.

Se mira en las últimas cuatro semanas enteras, y **cada frase se vuelve a comprobar**: la que deja de ser cierta sale en ``None``. Entre la tercera y la cuarta semana de
diciembre de 2026 «el olluco cuesta más que la papa», por kilo, dejó de serlo; por eso se compara por energía.

La energía es la que usa el INEI para medir la pobreza; lo que se bota al pelar, de la FAO. Del plátano y del olluco no lo da: esos van sin pelar y se dice.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import NamedTuple, Optional

from enso.tablero.ext_defensoria import MESES

from . import crecimiento
from .documento import MEDIDAS, SEMANA, SIEA, Lleva, al_tamanio_de_hoy, cerrada, dias, semanas, usual

CUANTAS = 4
FIRMA = "Validación, 1 de enero de 2027"
FUENTES = [SIEA, {"institucion": "INEI, calorías de cada alimento (nota 02)", "url": "https://www.inei.gob.pe/media/cifras_de_pobreza/nota02.pdf"},
           {"institucion": "FAO, lo que se bota al pelar", "url": "https://www.fao.org/4/X5557E/x5557e0h.htm"}]

#: Quién lo recomienda. El INS no dejó una nota propia: lo publicó el diario oficial.
RECOMIENDA = {"institucion": "INS", "fecha": "2026-12-15", "comidas": ["camote", "yuca", "olluco", "platano"],
              "url": "https://elperuano.pe/noticia/311090-subio-el-precio-de-la-papa-ins-recomienda-reemplazarla-por-camote-yuca-oca-mashua-olluco-chuno-y-platano"}


class Comida(NamedTuple):
    nombre: str
    precio: str
    #: ``None``: lo que llega al Gran Mercado no es todo lo que come Lima, y al lado de las demás se leería así.
    llega: Optional[str]
    #: Por 100 gramos, ya pelado.
    kcal: float
    #: Qué parte se bota al pelar. ``None``: la FAO no lo da.
    bota: Optional[float]


COMIDAS = {"papa": Comida("Papa", "papa", "papa", 97, 0.15), "camote": Comida("Camote", "camote", "camote", 116, 0.17), "yuca": Comida("Yuca", "yuca", "yuca", 162, 0.25),
           "platano": Comida("Plátano bellaco", "platano.platano-bellaco", "platano", 152, None), "olluco": Comida("Olluco", "olluco", "olluco", 62, None),
           "arroz": Comida("Arroz superior", "arroz.arroz-superior", None, 358.5, 0.0)}
RAICES = ("camote", "yuca")
#: Solo se dice si falta papa (10 % o más bajo lo usual) y sale a cuenta cambiarla (con camote y con yuca, la misma energía por menos de la mitad).
FALTA, CONVIENE = 0.1, 0.5
#: Cuánto puede alejarse de la fracción para decir «cerca de».
PARTES, CERCA = {1 / 3: "la tercera parte", 1 / 4: "la cuarta parte", 1 / 5: "la quinta parte"}, 0.04
NUMEROS = ("", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho")


class Visto(NamedTuple):
    """De una comida, en las cuatro semanas: soles por kilo, toneladas por semana, y el último precio."""

    kilo: float
    llego: Optional[float]
    ultimo: tuple[date, float]

    def energia(self, c: Comida) -> float:
        """Soles por 1 000 kilocalorías que se comen."""
        return self.kilo / (c.kcal / 100) / (1 - (c.bota or 0))


# --- Las frases -------------------------------------------------------------------------------------------------------------

def cuantos(veces: float) -> str:
    """De medio en medio y hacia abajo: 1,99 es «dos» y 2,72, «más de dos y medio»."""
    medios = round(2 * veces) if abs(2 * veces - round(2 * veces)) <= 0.1 else int(2 * veces)
    entero, medio = divmod(medios, 2)
    return ("" if 2 * veces - medios <= 0.1 else "más de ") + NUMEROS[entero] + (" y medio" if medio else "")


def parte(cuales: list[float]) -> Optional[str]:
    """La fracción que les queda cerca a todas. Si no es la misma, no hay frase."""
    return next((dice for p, dice in PARTES.items() if all(abs(x - p) <= CERCA for x in cuales)), None)


def _dia(d: date) -> str:
    return f"{d.day} de {MESES[d.month - 1]}"


def miles(x: float) -> str:
    """A la centena y como en todo el tablero: 2600 y 11.700."""
    redondo = round(x / 100) * 100
    return f"{redondo:,}".replace(",", ".") if redondo >= 10_000 else str(redondo)


def _kilos(v: dict[str, Visto], cuando: str) -> Optional[str]:
    """Con la razón al lado: un tercio por caloría y dos kilos por uno parecían contradecirse a los cuatro lectores de prueba. Un kilo de papa pelada deja 825 kcal; de camote, 963; de yuca, 1 215."""
    yuca, camote = (v["papa"].kilo / v[a].kilo for a in ("yuca", "camote"))
    if not 1.5 <= min(yuca, camote) <= max(yuca, camote) < len(NUMEROS):
        return None
    return f"{cuando}, lo que costaba un kilo de papa al por mayor en Lima alcanzaba para {cuantos(yuca)} de yuca o {cuantos(camote)} de camote, y un kilo de cualquiera de los dos da más calorías que uno de papa."


def _energia(v: dict[str, Visto]) -> str:
    """«Calorías» y no «energía», que cuatro de cuatro lectores tomaron por luz o combustible; ni «alimentarse lo mismo», porque la yuca tiene menos proteína. Si no le queda cerca ninguna fracción, lo que ya se sabe: que es menos de la mitad, o esto no saldría."""
    cerca = parte([v[a].energia(COMIDAS[a]) / v["papa"].energia(COMIDAS["papa"]) for a in RAICES])
    return f"Con yuca o camote, las mismas calorías cuestan {f'cerca de {cerca}' if cerca else 'menos de la mitad'} que con papa"


def _olluco(v: dict[str, Visto]) -> Optional[str]:
    """Aunque del olluco no se botara nada."""
    return "Por las mismas calorías, el olluco cuesta más que la papa." if v["olluco"].energia(COMIDAS["olluco"]) > v["papa"].energia(COMIDAS["papa"]) else None


def _arroz(v: dict[str, Visto]) -> Optional[str]:
    return "Por las mismas calorías, el arroz cuesta menos que los dos." if v["arroz"].energia(COMIDAS["arroz"]) < min(v[a].energia(COMIDAS[a]) for a in RAICES) else None


def lo_que_bastaria(v: dict[str, Visto], falta: float) -> float:
    """Cuánto tendrían que traer los dos, por semana, para cubrir la papa que falta. Por kilo o por calorías, lo que pida menos: con la cuenta que más los ayuda."""
    juntos, comen = sum(v[a].llego for a in RAICES), lambda a, t: t * COMIDAS[a].kcal * (1 - COMIDAS[a].bota)
    return juntos * (1 + min(falta / juntos, comen("papa", falta) / sum(comen(a, v[a].llego) for a in RAICES)))


def _no_alcanzan(v: dict[str, Visto], cuando: str, falta: float, record: float) -> Optional[str]:
    """Solo si pedirían más de lo que esos dos trajeron nunca en cuatro semanas."""
    juntos = sum(v[a].llego for a in RAICES)
    if (bastaria := lo_que_bastaria(v, falta)) <= record:
        return None
    return (f"El camote y la yuca no alcanzan para cubrir la papa que falta. {cuando} llegaron a Lima cada semana {miles(falta)} toneladas menos de papa que lo usual. "
            f"Del camote y la yuca juntos llegaron {miles(juntos)}, que ya se consumen. Como tienen más calorías que la papa, bastaría que llegaran {miles(bastaria)}, pero lo más que ha llegado en cuatro semanas, desde 2019, es {miles(record)} por semana.")


# --- Los datos --------------------------------------------------------------------------------------------------------------

def _series(carpeta: Path, medida: str, series: list[str]) -> dict[str, dict[date, float]]:
    m = MEDIDAS[medida]
    return {s.split(".", 1)[1]: v for s, v in dias(carpeta / m.archivo, [f"{m.serie}.{x}" for x in series], m.lugar).items()}


def _llegadas(carpeta: Path, corte: date) -> dict[str, dict[date, Optional[float]]]:
    """Toneladas de cada semana ya cerrada, de las comidas que tienen esa cuenta."""
    con, m = {a: c.llega for a, c in COMIDAS.items() if c.llega}, MEDIDAS["abasto"]
    toneladas = _series(carpeta, "abasto", [*con.values()])
    return {a: cerrada(semanas(toneladas[x], m.serie, m.minimo), corte) for a, x in con.items()}


def las_ultimas(llega: dict[str, dict[date, Optional[float]]]) -> list[date]:
    """Las cuatro últimas semanas seguidas en que se sabe cuánto llegó de cada una."""
    hay = {s for s in llega["papa"] if all(x.get(s) is not None for x in llega.values())}
    fin = max(s for s in hay if all(s - SEMANA * n in hay for n in range(CUANTAS)))
    return [fin - SEMANA * n for n in reversed(range(CUANTAS))]


def _visto(precios: dict[date, float], llega: Optional[dict[date, float]], cuatro: list[date], corte: date) -> Visto:
    ultimo = max(d for d in precios if d <= corte)
    return Visto(fmean(v for d, v in precios.items() if cuatro[0] <= d <= _hasta(cuatro)), llega and fmean(llega[s] for s in cuatro), (ultimo, precios[ultimo]))


def record(llega: dict[str, dict[date, Optional[float]]]) -> tuple[float, date]:
    """Lo más que trajeron el camote y la yuca juntos en cuatro semanas seguidas desde que hay datos (2019), por semana, y el domingo en que terminaron."""
    juntos = {s: x + y for s, x in llega["camote"].items() if x is not None and (y := llega["yuca"].get(s)) is not None}
    de_cuatro = {s: fmean(juntos[s - SEMANA * n] for n in range(CUANTAS)) for s in juntos if all(s - SEMANA * n in juntos for n in range(CUANTAS))}
    fin = max(de_cuatro, key=de_cuatro.__getitem__)
    return de_cuatro[fin], fin + timedelta(days=6)


def _conviene(v: dict[str, Visto], falta: float, normal: float) -> bool:
    de_papa = v["papa"].energia(COMIDAS["papa"])
    return falta >= FALTA * normal and all(v[a].energia(COMIDAS[a]) < CONVIENE * de_papa for a in RAICES)


def _comida(a: str, v: Visto) -> dict:
    c = COMIDAS[a]
    return {"id": a, "nombre": c.nombre, "kilo": round(v.kilo, 2), "energia": round(v.energia(c), 2), "kcal": c.kcal, "bota": None if c.bota is None else round(100 * c.bota),
            "toneladas": v.llego and round(v.llego), "ultimo": {"fecha": v.ultimo[0].isoformat(), "valor": round(v.ultimo[1], 2)}}


def _hasta(cuatro: list[date]) -> date:
    return cuatro[-1] + timedelta(days=6)


def hasta_cuando(carpeta: Path, corte: date) -> str:
    """El domingo en que terminan las cuatro semanas que se miran, salga algo o no."""
    return _hasta(las_ultimas(_llegadas(carpeta, corte))).isoformat()


def _lo_usual(papa: dict[date, Optional[float]], cuatro: list[date], lleva: Lleva) -> Optional[float]:
    """De esas mismas semanas, el de la página. ``None``: todavía no hay tres años con qué compararlas."""
    cada = [usual(papa, s, MEDIDAS["abasto"], lleva) for s in cuatro]
    return fmean(u["valor"] for u in cada) if all(cada) else None


def _frases(v: dict[str, Visto], cuando: str, falta: float, record: float) -> Optional[dict]:
    """Nunca que es más barato sin decir que no alcanza."""
    if not (no_alcanzan := _no_alcanzan(v, cuando, falta, record)):
        return None
    energia = _energia(v)
    return {"titular": f"{energia}, pero entre los dos no alcanzan para cubrir la papa que falta.", "kilo": _kilos(v, cuando), "energia": f"{energia}.", "olluco": _olluco(v), "arroz": _arroz(v),
            "falta": no_alcanzan}


def arma(carpeta: Path, corte: date, firma: Optional[str] = FIRMA) -> dict:
    """La lista ``sustitutos`` del documento: vacía si no falta papa, si no conviene cambiarla, si lo otro alcanza o si nadie firmó."""
    llega, precios = _llegadas(carpeta, corte), _series(carpeta, "precio", [c.precio for c in COMIDAS.values()])
    cuatro = las_ultimas(llega)
    v = {a: _visto(precios[c.precio], llega.get(a), cuatro, corte) for a, c in COMIDAS.items()}
    normal = _lo_usual(llega["papa"], cuatro, al_tamanio_de_hoy(crecimiento.carga(carpeta)))
    if not (firma and normal and _conviene(v, normal - v["papa"].llego, normal)):
        return {"sustitutos": []}
    falta, (mas, cuando_mas), hasta = normal - v["papa"].llego, record(llega), _hasta(cuatro)
    frases = _frases(v, f"Del {_dia(cuatro[0])} al {_dia(hasta)}", falta, mas)
    return {"sustitutos": [{
        "id": "papa", "nodo": "abasto-papa", "evidencia": "cuenta", "firma": firma, "desde": cuatro[0].isoformat(), "hasta": hasta.isoformat(), "recomienda": RECOMIENDA, "fuentes": FUENTES,
        "comidas": [_comida(a, x) for a, x in v.items()], "falta": {"toneladas": round(falta), "usual": round(normal), "bastaria": round(lo_que_bastaria(v, falta)), "record": {"toneladas": round(mas), "hasta": cuando_mas.isoformat()}},
        "frases": frases}] if frases else []}
