"""Un alimento lleva un mes al doble de lo usual o más: qué pasó las otras veces. La lista ``caras`` del documento, mientras dura.

La cuenta es de ``temporadas_caras`` y viene firmada en ``CUENTA``: a los seis meses, cuántas de las otras costaban lo usual o menos y cuántas seguían al doble. Aquí se mira cada
ronda cuáles de los de la página están en una temporada así, y solo de esos sale algo. No dice cuándo volverá ninguno.

* **El limón nunca.** De sus cinco temporadas, las dos que empezaron en marzo de un año de lluvia volvieron, y a los seis meses estaban a 3,2 y 4,0 veces lo usual. Tiene su propia pieza.
* **La frase se va sola si este año no se le parece** (``vigila``). Las que empezaron desde julio de 2026 se cuentan al cumplir 13 y 26 semanas. Si caen donde cayeron 8 de cada 10
  tan pocas que por azar pasaría menos de una de cada cien veces, no sale nada y el estado de la ronda dice por qué. Con una de cada veinte, mirando cada vez que otra cumple, se
  iría una frase cierta de 20 a 39 veces de cada 100; con una de cada cien, de 4 a 23 (cuenta de quien valida).

Cada enero, desde ``python/``: ``python -m enso.cadenas.caras_hoy CARPETA`` vuelve a contar y escribe ``CUENTA`` sin frases ni firma: las pone quien valida.
"""

from __future__ import annotations

import json
import math
import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Optional

import numpy as np

from .alzas import OTRAS, VENCE
from .documento import SIEA, lunes
from .escasez import ALIMENTOS
from .inflacion import carga
from .temporadas_caras import CARA, CUENTA as PRIMERO, DE_SIEA, DECIDE, DESPUES, EXAMEN, LENTAS, OCHO, SIEA as PRECIOS, VOLVIO, Precio, Temporada, _entre, _lee, _sabidas, cabe, lee, temporadas, veces

CUENTA = Path(__file__).resolve().parents[1] / "data" / "cadenas" / "temporadas-caras.json"
SE_MIRAN = tuple(a for a in ALIMENTOS if a != "limon")
#: Desde cuándo se vigila: lo que empezó antes ya está en la cuenta.
DESDE = date(2026, 7, 1)
#: Cada cuántas veces se iría por puro azar, mirando una sola vez.
AZAR = 0.01
#: Cuándo hubo El Niño en la costa: tres meses seguidos o más con el índice del ENFEN (ICEN) sobre 0,5. El último sigue; cada enero se mira si terminó.
NINO = ((date(2017, 1, 1), date(2017, 4, 30)), (date(2018, 11, 1), date(2019, 1, 31)), (date(2023, 3, 1), date(2024, 2, 29)), (date(2026, 3, 1), None))
MERCADO = {"institucion": "Gran Mercado Mayorista de Lima, precios de antes de 2019", "url": "https://rpdiarios.emmsa.com.pe"}
IPC = {"institucion": "Banco Central de Reserva del Perú, índice de precios", "url": "https://estadisticas.bcrp.gob.pe/estadisticas/series/mensuales/resultados/PN38705PM/html"}


class YaNoCabe(ValueError):
    """Este año salió distinto de los otros. No es un error de los datos: hay que decirlo y volver a contar."""


def _firmada(cuenta: dict, hoy: date) -> dict:
    if not (cuenta.get("firma") and cuenta.get("frases")):
        raise ValueError("la cuenta de las temporadas caras no trae sus frases y su firma")
    if hoy - date.fromisoformat(cuenta["hecha"]) > VENCE:
        raise ValueError(f"la cuenta de las temporadas caras es del {cuenta['hecha']}: falta volver a contar en enero")
    return cuenta


def vigila(ts: Sequence[Temporada], banda: dict[str, list[float]]) -> Optional[str]:
    """Lo que no cabe de este año, o ``None``. ``banda``: a las tantas semanas, entre cuántas veces lo usual cayeron 8 de cada 10 de las otras."""
    for n, semanas in enumerate(DESPUES):
        _, v = _sabidas(ts, n)
        if str(semanas) in banda and not cabe(dentro := int(np.sum([banda[str(semanas)][0] <= x <= banda[str(semanas)][1] for x in v])), len(v), (8, 10), AZAR):
            return f"a las {semanas} semanas, {dentro} de {len(v)} cayeron donde caían 8 de cada 10: este año no se parece a los otros, y la frase salió de la pantalla"
    return None


def _ahora(p: Precio) -> Optional[Temporada]:
    """La temporada en la que está: empezó hace seis meses o menos y todavía no ha vuelto."""
    ultima, t = next(reversed(temporadas(p)), None), len(p.semanas) - 1
    if ultima is None or (p.lunes(t) - ultima.empieza).days >= 7 * DECIDE:
        return None
    return ultima if veces(p.semanas, t) > VOLVIO else None


def una(t: Temporada, cuenta: dict, hasta: date) -> dict:
    """Las frases van tal cual. La de las que tardan en crecer va siempre con las que tardan."""
    lenta, frases = t.alimento in LENTAS, cuenta["frases"]
    return {"id": t.alimento, "nodo": f"precio-{t.alimento}", "evidencia": "cuenta", "firma": cuenta["firma"], "hecha": cuenta["hecha"], "fuentes": [SIEA, MERCADO, IPC],
            "desde": t.empieza.isoformat(), "seisMeses": (t.empieza + timedelta(weeks=DECIDE)).isoformat(), "hasta": hasta.isoformat(), "todas": cuenta["todas"],
            "lentas": cuenta["lentas"] if lenta else None, "conNino": cuenta["conNino"], "frases": {**frases, "lentas": frases["lentas"] if lenta else None}}


def _precios(carpeta: Path, hasta: date) -> list[Precio]:
    return _lee(carpeta / PRECIOS, {a: f"precio-mayor.{a}" for a in (*OTRAS, *ALIMENTOS)}, DE_SIEA, hasta, carga(carpeta), hasta)


def hasta_cuando(corte: date) -> date:
    """El último domingo."""
    return lunes(corte + timedelta(days=1)) - timedelta(days=1)


def arma(carpeta: Path, corte: date, ruta: Path = CUENTA) -> dict:
    cuenta, hasta = _firmada(json.loads(ruta.read_text(encoding="utf-8")), corte + timedelta(days=1)), hasta_cuando(corte)
    precios = _precios(carpeta, hasta)
    if motivo := vigila(_entre([t for p in precios for t in temporadas(p)], DESDE, hasta), cuenta["banda"]):
        raise YaNoCabe(motivo)
    return {"caras": [una(t, cuenta, hasta) for p in precios if p.alimento in SE_MIRAN and (t := _ahora(p))]}


# --- La cuenta de cada enero ------------------------------------------------------------------------------------------------

def _a_los_seis(ts: Sequence[Temporada]) -> np.ndarray:
    return _sabidas(ts, DESPUES.index(DECIDE))[1]


def _banda(ts: Sequence[Temporada], semanas: int) -> list[float]:
    return np.quantile(_sabidas(ts, DESPUES.index(semanas))[1], OCHO).round(2).tolist()


def con_nino(t: Temporada) -> bool:
    """Si a los seis meses de empezar todavía había El Niño en la costa."""
    dia = t.empieza + timedelta(weeks=DECIDE)
    return any(de <= dia and (a is None or dia <= a) for de, a in NINO)


def _vuelven(v: np.ndarray) -> dict:
    return {"casos": len(v), "usualOMenos": int((v <= 1).sum())}


def cuenta(ts: Sequence[Temporada]) -> dict:
    """Las cifras que dicen las frases."""
    lentas = [t for t in ts if t.alimento in LENTAS]
    v, suyas, a_los_tres = _a_los_seis(ts), _a_los_seis(lentas), _sabidas(lentas, DESPUES.index(13))[1]
    return {"todas": {**_vuelven(v), "alDoble": int((v >= CARA).sum())}, "conNino": _vuelven(_a_los_seis([t for t in ts if con_nino(t)])),
            "lentas": {"casos": len(suyas), "hastaUnCuarto": int((suyas <= VOLVIO).sum()), "alDoble": int((suyas >= CARA).sum()), "aLosTresMeses": math.floor(10 * float(np.median(a_los_tres))) / 10}}


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    de, a = PRIMERO[0], EXAMEN[1]
    ts = _entre([t for p in lee(Path(argv[0]), a + timedelta(weeks=DECIDE, days=6)) for t in temporadas(p)], de, a)
    # La banda es la que se escribió antes del examen: no se mueve con lo que salió después.
    banda = {str(n): _banda(_entre(ts, *PRIMERO), n) for n in (13, DECIDE)}
    nueva = {"hecha": date.today().isoformat(), "desde": de.isoformat(), "hasta": a.isoformat(), **cuenta(ts), "banda": banda, "frases": None, "firma": None}
    CUENTA.write_text(json.dumps(nueva, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{CUENTA.name}: {nueva['todas']} y {nueva['lentas']}. Falta que quien valida ponga las frases y la firma")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
