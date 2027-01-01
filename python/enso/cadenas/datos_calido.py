"""Cuántos meses seguidos lleva cálido el mar de la costa, y cuántos llevaría si El Niño acaba cuando dice el ENFEN o llega a fin de año. Al lado, cuánto duraron los más largos desde 1950.

Se cuenta el ICEN del IGP, que el observatorio ya lee y publica en su sitio: cada mes que llega, la cuenta cambia sola. La frase es la que firmó Validación.

* **Cálido es más de 0,5 °C sobre lo usual,** el corte de los tres caminos (``datos_duracion``).
* **No se dice «más que en cualquier otro».** Con 18 meses ganaría por uno, y ese uno depende del corte: a 1997-98 le faltó una centésima para durar 18, y con 0,4 son 19. Con 20 o más, como
  los 22 de diciembre, es más largo con cualquier corte: ahí sí, «ninguno duró tanto».
* **Se calla** si el último mes ya no es cálido, si van menos de tres, que es cuando todavía no es El Niño, o si el IGP dejó de publicar el mes que tocaba.
* **Si el IGP corrige los de antes y los más largos ya no duran 17, se calla y avisa:** lo que se firmó era otra cuenta.
"""

from __future__ import annotations

from datetime import date
from typing import NamedTuple, Optional

from .datos_ultimos import NOMBRES, mas, vence
from .refresco import FuenteCambio

#: Lo que el sitio publica del ICEN, debajo de su dirección.
COPIA = "data/sources/igp-icen.json"
CALIDO, MINIMO = 0.5, 3
#: El IGP da cada mes hasta tres meses después.
TARDA = 3
#: Cuánto duraron los tres más largos, y desde cuánto ninguno duró tanto con ningún corte. Son parte de lo firmado.
LARGOS, SIN_DUDA = 17, 20
#: El archivo del IGP no responde por https, y la página no enlaza a otra cosa: va la del ENFEN que lo muestra.
FUENTE = {"institucion": "ENFEN e IGP, Índice Costero El Niño (ICEN)", "url": "https://siofen.imarpe.gob.pe/nivel2/indice-costero-el-nino-icen"}
FIRMA = "Validación, 1 de enero de 2027: la frase, con más de 0,5 y los más largos de 17 meses"


class Racha(NamedTuple):
    """Meses cálidos seguidos."""

    desde: date
    hasta: date

    @property
    def meses(self) -> int:
        return cuantos(self.desde, self.hasta)


def cuantos(desde: date, hasta: date) -> int:
    """De un mes a otro, contando los dos."""
    return 12 * (hasta.year - desde.year) + hasta.month - desde.month + 1


def _mes(texto: str) -> date:
    return date.fromisoformat(f"{texto}-01")


def serie(copia: dict) -> dict[date, float]:
    """El ICEN entero. Un mes que falta en medio partiría una racha en dos."""
    icen = {_mes(x["period"]): float(x["value"]) for x in copia.get("data") or [] if x["value"] is not None}
    if not icen:
        raise FuenteCambio("la copia del sitio ya no trae el ICEN")
    if len(icen) != cuantos(min(icen), max(icen)):
        raise FuenteCambio(f"al ICEN del sitio le faltan meses entre {min(icen):%Y-%m} y {max(icen):%Y-%m}")
    return icen


def rachas(icen: dict[date, float]) -> list[Racha]:
    sale: list[Racha] = []
    for mes in sorted(m for m, v in icen.items() if v > CALIDO):
        sigue = bool(sale) and mas(sale[-1].hasta, 1) == mes
        sale[-1:] = [Racha(sale[-1].desde, mes)] if sigue else [*sale[-1:], Racha(mes, mes)]
    return sale


# --- La frase -----------------------------------------------------------------------------------------------------------------

def _los_mas_largos(otros: list[Racha]) -> list[Racha]:
    largo = max(r.meses for r in otros)
    if largo != LARGOS:
        raise FuenteCambio(f"el ICEN cambió: el más largo desde {otros[0].desde.year} dura {largo} meses y la frase se firmó con {LARGOS}")
    return [r for r in otros if r.meses == largo]


def _caso(va: Racha, mes: date) -> dict:
    return {"mes": f"{mes:%Y-%m}", "meses": cuantos(va.desde, mes)}


def _si_acaba(va: Racha, termina: Optional[list[str]], ya: date) -> list[dict]:
    """Los meses que nombra el ENFEN, uno o dos. De lo que ya pasó no se dice «si acaba»."""
    meses = sorted({_mes(x) for x in termina or []})
    return [_caso(va, m) for m in meses] if meses and meses[-1] >= ya else []


def _entre(casos: list[dict]) -> tuple[str, str]:
    """«en julio o agosto» y «17 o 18»; si no van seguidos, «entre junio y agosto» y «de 16 a 18»."""
    nombres, cifras = [NOMBRES[_mes(c["mes"]).month] for c in casos], [f"{c['meses']}" for c in casos]
    if casos[-1]["meses"] - casos[0]["meses"] > 1:
        return f"entre {' y '.join(nombres)}", f"de {' a '.join(cifras)}"
    return f"en {' o '.join(nombres)}", " o ".join(cifras)


def _dice(va: Racha, acaba: list[dict], sigue: Optional[dict]) -> str:
    """Cuánto duraron los más largos va siempre."""
    frases, largos = [f"Frente a la costa, el mar llevaba {va.meses} meses seguidos cálido en {NOMBRES[va.hasta.month]}."], f"os más largos desde 1950 duraron {LARGOS}."
    cuando, serian = _entre(acaba) if acaba else ("", "")
    frases.append(f"Si acaba {cuando}, como espera el ENFEN, serían {serian}; l{largos}" if acaba else f"L{largos}")
    if sigue:
        frases.append(f"Si llegara a diciembre serían {sigue['meses']}{', y ninguno duró tanto' if sigue['meses'] >= SIN_DUDA else ''}.")
    return " ".join(frases)


def calido(icen: dict[date, float], termina: Optional[list[str]], ano: int, hoy: date) -> Optional[dict]:
    """``termina``: el primer y el último mes que nombra el ENFEN, si nombra alguno. ``ano``: el que se mira hasta diciembre."""
    todas = [r for r in rachas(icen) if r.meses >= MINIMO]
    if not todas or todas[-1].hasta != max(icen) or vence(max(icen), TARDA) < hoy:
        return None
    *otros, va = todas
    ya, diciembre, largos = hoy.replace(day=1), date(ano, 12, 1), _los_mas_largos(otros)
    acaba = _si_acaba(va, termina, ya)
    sigue = _caso(va, diciembre) if diciembre > ya and f"{diciembre:%Y-%m}" > (acaba[-1]["mes"] if acaba else "") else None
    return {"desde": f"{va.desde:%Y-%m}", "hasta": f"{va.hasta:%Y-%m}", "meses": va.meses, "umbral": CALIDO, "siAcaba": acaba, "siSigue": sigue,
            "masLargos": {"meses": LARGOS, "desde": [f"{r.desde:%Y-%m}" for r in largos]}, "dice": _dice(va, acaba, sigue), "fuente": FUENTE, "firma": FIRMA}
