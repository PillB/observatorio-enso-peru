"""Soles de otro año dichos en soles de una semana, con el índice de precios al consumidor de Lima (BCRP, serie PN38705PM, todos los precios).

Con el índice de alimentos no: la papa está adentro, y se descontaría parte de lo que se quiere ver. El índice sale un mes después; mientras tanto vale el último. Si
deja de salir, pasados ``ATRASO`` meses es un error y no un dato viejo.

Uso, desde ``python/``: ``python -m enso.cadenas.inflacion CARPETA`` deja ``bcrp-ipc.csv.gz`` con todos los meses. Es un archivo de cien líneas: se baja entero cada vez.
``python -m enso.cadenas.inflacion CARPETA 2012-1`` deja aparte los de más atrás, en ``bcrp-ipc-desde-2012-1.csv.gz``. La ronda de cada día no lo usa.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import NamedTuple

from .refresco import Clave, Dato, Filas, FuenteCambio, escribe, lee

ARCHIVO, SERIE, LUGAR, CODIGO = "bcrp-ipc.csv.gz", "ipc.lima", "15", "PN38705PM"
DESDE = "2018-12"
API = f"https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{CODIGO}/json"
URL = f"{API}/{DESDE}/"
NOMBRE = "Índice de precios Lima Metropolitana (índice Dic.2021 = 100) - Índice de Precios al Consumidor (IPC)"
MESES = ("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic")
#: Cuántos meses puede venir atrasado, y cuánto puede moverse de un mes a otro. El mes que más se movió desde 2018 fue 2,4 %.
ATRASO, SALTO = 4, 0.05


def _meses(dia: date) -> int:
    return 12 * dia.year + dia.month - 1


class Ipc(NamedTuple):
    """Mes (contado desde el año cero) → índice."""

    indice: dict[int, float]

    def de(self, dia: date) -> float:
        """El de ese mes o, si todavía no sale, el último."""
        mes, ultimo, primero = _meses(dia), max(self.indice), min(self.indice)
        if not primero <= mes <= ultimo + ATRASO:
            raise FuenteCambio(f"no hay índice de precios para {dia}: el del BCRP va de {primero // 12}-{primero % 12 + 1:02} a {ultimo // 12}-{ultimo % 12 + 1:02}")
        return self.indice[min(mes, ultimo)]

    def lleva(self, soles: float, desde: date, hasta: date) -> float:
        """Lo que costaba ``soles`` el día ``desde``, en soles del día ``hasta``."""
        return soles * self.de(hasta) / self.de(desde)


def _mes(nombre: str) -> date:
    """«Dic.2018» → el 1 de diciembre de 2018."""
    corto, _, anio = nombre.partition(".")
    if corto not in MESES or not anio.isdigit():
        raise FuenteCambio(f"el BCRP escribió un mes que no se entiende: «{nombre}»")
    return date(int(anio), MESES.index(corto) + 1, 1)


def _siguen(meses: list[date], valores: list[float]) -> None:
    for a, b, v, w in zip(meses, meses[1:], valores, valores[1:]):
        if _meses(b) != _meses(a) + 1:
            raise FuenteCambio(f"al índice de precios del BCRP le falta un mes: pasa de {a:%Y-%m} a {b:%Y-%m}")
        if abs(w / v - 1) > SALTO:
            raise FuenteCambio(f"el índice de precios del BCRP salta de {v:.2f} a {w:.2f} en {b:%Y-%m}: parece otra base")


def filas(doc: dict) -> Filas:
    """La respuesta del BCRP, ya revisada. ``publicado`` es el primer día del mes siguiente: el INEI lo da ese día."""
    nombres = [s["name"] for s in doc["config"]["series"]]
    if nombres != [NOMBRE]:
        raise FuenteCambio(f"el BCRP respondió {nombres} y se pidió el índice de precios de Lima")
    meses, valores = [_mes(p["name"]) for p in doc["periods"]], [float(p["values"][0]) for p in doc["periods"]]
    _siguen(meses, valores)
    return {Clave(SERIE, LUGAR, m.isoformat()): Dato(round(v, 4), date(m.year + m.month // 12, m.month % 12 + 1, 1).isoformat()) for m, v in zip(meses, valores)}


def archivo(desde: str = DESDE) -> str:
    return ARCHIVO if desde == DESDE else f"bcrp-ipc-desde-{desde}.csv.gz"


def carga(carpeta: Path, desde: str = DESDE) -> Ipc:
    return Ipc({_meses(date.fromisoformat(k.fecha)): d.valor for k, d in lee(carpeta / archivo(desde)).items()})


def main(argv: list[str]) -> int:
    import httpx

    from enso.nombre import UA
    from enso.red_publica import only_public
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    desde = argv[1] if argv[1:] else DESDE
    with only_public(httpx.Client(timeout=60, headers={"User-Agent": UA})) as cliente:
        r = cliente.get(f"{API}/{desde}/{date.today().year}-12")
    r.raise_for_status()
    nuevas = filas(r.json())
    escribe(Path(argv[0]) / archivo(desde), nuevas)
    print(f"{archivo(desde)}: {len(nuevas)} meses, hasta {max(nuevas).fecha}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
