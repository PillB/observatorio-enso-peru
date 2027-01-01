"""Tres casos para lo que todavía no pasó: el calor vuelve a lo usual, el mar queda como lo espera el ENFEN, y un grado más que eso. La clave ``casos`` de cada límite.

    python -m enso.cadenas.cultivos_casos CARPETA ICEN.txt SALIDA.json    # aprende; con clima-temperatura-pisco*.csv.gz y clima-usual.csv

El ENFEN da, mes por mes, la probabilidad de cada categoría del ICEN, el índice del mar frente al norte. De ahí sale un ICEN esperado. En los valles de la costa, de 1981 a
2023, cada grado de ICEN trajo casi siempre de 0,3 a 1,2 °C sobre lo usual, según el lugar y el mes: eso es ``grados`` en ``FIJO``. Donde el mar no ayuda a acertar, el lugar no está ahí y
sus dos casos con calor salen en ``None``. Lo que se pierde es la misma cuenta de ``cultivos_limites``.

Solo entra lo que aún puede cambiar. Una cosecha cuyas semanas ya pasaron no tiene casos: su cifra está en ``cosechas``. Sin la firma de quien valida, no sale nada.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import Iterable, Mapping, NamedTuple, Optional, Protocol, Sequence

from . import cultivos_limites as lim
from .cultivos_siembras import siguiente
from .refresco import Clave, Dato, Filas, FuenteCambio

FIJO = Path(__file__).resolve().parents[1] / "data" / "cadenas" / "cultivos-casos.json"
#: Lo que el sitio ya lee del informe técnico del ENFEN y publica, revisado, varias veces al día.
URL = "https://enso-peru.pages.dev/data/dashboard.json"
ARCHIVO, REGION, SERIE = "enfen-nino12", "nino12", "enfen"
#: Cuánto vale cada categoría: el centro de su rango. Las de los extremos no tienen otro borde; «extraordinaria» vale lo más alto de 1981 a 2023, 4,3, y un poco más.
CENTRO = {"fria_fuerte": -1.5, "fria_moderada": -1.2, "fria_debil": -0.9, "neutro": -0.1, "calida_debil": 0.9, "calida_moderada": 1.7, "calida_fuerte": 2.8, "calida_extraordinaria": 4.4}
#: El ENFEN publica cada dos semanas. Después de tres sin uno nuevo, lo que esperaba ya no es lo que espera.
VENCE = timedelta(days=45)
NOMBRES = ("usual", "espera", "unoMas")
#: «Un grado más» se le suma al segundo caso, no a lo usual.
UN_GRADO = 1.0
#: Con el mar más caliente que esto se aprende si el ICEN ayuda a acertar, y lo que se aprende llega hasta 2023.
CALIDO, HASTA = 0.5, 2023
Tres = tuple[float, Optional[float], Optional[float]]


# --- Lo que espera el ENFEN ---------------------------------------------------------------------------------------------------

def _tabla(doc: Mapping) -> tuple[Mapping, Mapping]:
    informe = doc["official"]["enfen"]["informe"]
    tablas = [t for t in (informe or {}).get("probabilities", ()) if t["region"] == REGION]
    if len(tablas) != 1 or tablas[0]["review"] or {*tablas[0]["categories"]} != {*CENTRO}:
        raise FuenteCambio("el informe del ENFEN no trae la tabla de Niño 1+2 por mes, o falta que alguien la mire")
    return informe, tablas[0]


def filas(doc: Mapping) -> Filas:
    """Una por categoría y mes. La serie lleva hasta qué día miró el informe: los anteriores se quedan, y un día dirán cuánto acertó el ENFEN."""
    informe, tabla = _tabla(doc)
    suman = [sum(mes) for mes in zip(*tabla["categories"].values(), strict=True)]
    if len(suman) != len(tabla["months"]) or not all(97 <= s <= 103 for s in suman):
        raise FuenteCambio(f"las probabilidades del ENFEN para Niño 1+2 suman {suman}")
    return {Clave(f"{SERIE}.{informe['dataTo']}.{c}", REGION, f"{mes}-01"): Dato(float(p), informe["dataTo"])
            for c, ps in tabla["categories"].items() for mes, p in zip(tabla["months"], ps)}


class Mar(NamedTuple):
    fecha: date
    """Hasta qué día miró el informe."""
    icen: dict[str, float]
    """Mes → °C que se esperan."""


def esperado(vienen: Iterable[Mapping[str, str]], corte: date) -> Optional[Mar]:
    """Del último informe que se conocía ese día. ``None`` si no hay, o si ya venció."""
    sabidas = [x for x in vienen if x["publicado"] <= corte.isoformat()]
    if not sabidas:
        return None
    fecha = max(x["publicado"] for x in sabidas)
    if date.fromisoformat(fecha) + VENCE < corte:
        return None
    suma: dict[str, float] = defaultdict(float)
    pesa: dict[str, float] = defaultdict(float)
    for x in (x for x in sabidas if x["publicado"] == fecha):
        suma[x["fecha"][:7]] += float(x["valor"]) * CENTRO[x["serie"].rpartition(".")[2]]
        pesa[x["fecha"][:7]] += float(x["valor"])
    return Mar(date.fromisoformat(fecha), {m: suma[m] / pesa[m] for m in sorted(suma)})


# --- El calor en cada caso ----------------------------------------------------------------------------------------------------

class Lugar(NamedTuple):
    lugar: str
    nombre: str
    visto: Mapping[date, float]
    normal: Mapping[int, float]
    grados: Optional[Mapping[int, float]]
    """Mes → °C por cada grado de ICEN. ``None``: ahí el mar no ayuda a acertar."""
    siembra: Mapping[int, float]

    def mes(self, mes: str, icen: float) -> Tres:
        m = int(mes[5:])
        if self.grados is None:
            return self.normal[m], None, None
        espera = self.normal[m] + self.grados[m] * icen
        return self.normal[m], espera, espera + UN_GRADO

    def semana(self, lunes: date, mar: Mar) -> Tres:
        """La que ya pasó es la misma en los tres."""
        return (self.visto[lunes],) * 3 if lunes in self.visto else self.mes(f"{lunes:%Y-%m}", mar.icen[f"{lunes:%Y-%m}"])


def _caso(r: lim.Regla, valor: Optional[float], usual: float) -> Optional[dict]:
    """``+ 0.0``: una pérdida de dos centésimas se redondea a −0,0."""
    if valor is None:
        return None
    pct, menos, mas = (round(p, 1) + 0.0 for p in lim.contra_lo_usual(r, valor, usual))
    return {"valor": round(valor, 1), "sobre": round(valor - r.limite, 1), "pct": pct, "menos": menos, "mas": mas, "alMenos": valor > r.probado}


def _media(valores: Sequence[Optional[float]]) -> Optional[float]:
    return None if None in valores else fmean(valores)


def _cosecha(r: lim.Regla, de: Lugar, mar: Mar, mes: str) -> Optional[dict]:
    """De lo que se siembra ese mes. ``None`` si ya está decidida, o si su etapa sigue después de lo que mira el ENFEN."""
    lunes = lim.semanas_de(r, mes)
    faltan = {f"{d:%Y-%m}" for d in lunes if d not in de.visto}
    if not faltan or not faltan <= {*mar.icen}:
        return None
    usual, medias = fmean(de.normal[d.month] for d in lunes), map(_media, zip(*(de.semana(d, mar) for d in lunes)))
    return {"siembra": mes, "cosecha": siguiente(mes, r.cosecha), "desde": lunes[0].isoformat(), "hasta": (lunes[-1] + timedelta(days=6)).isoformat(),
            "usual": round(usual, 1), "da": [_caso(r, v, usual) for v in medias]}


def _siembras(corte: date, mar: Mar) -> list[str]:
    """Los meses de siembra que pueden tener algo por pasar: desde ocho meses antes hasta el último que mira el ENFEN."""
    primero, ultimo = siguiente(f"{corte:%Y-%m}", -8), max(mar.icen)
    return [m for m in (siguiente(primero, k) for k in range(24)) if m <= ultimo]


def _cosechas(r: lim.Regla, lugares: Iterable[Lugar], mar: Mar, corte: date) -> list[dict]:
    salen = []
    for de in lugares:
        siembras = [(m, ha) for m in _siembras(corte, mar) if (ha := de.siembra.get(int(m[5:]), 0))]
        suyas = ((ha, _cosecha(r, de, mar, m)) for m, ha in siembras)
        salen += [{"lugar": de.lugar, "nombre": de.nombre, "parte": round(100 * ha / sum(de.siembra.values()), 1), **c} for ha, c in suyas if c]
    return salen


def _pasa(r: lim.Regla, valores: Sequence[dict], caso: int) -> list[str]:
    return [v["mes"] for v in valores if v["da"][caso] is not None and lim.estado(v["da"][caso] - r.limite) == "pasa"]


def _hay_cultivo(r: lim.Regla, de: Lugar, mes: str) -> bool:
    """A mitad de ese mes, ¿está en la etapa que el calor daña al menos el 2 % de lo que se siembra en un año?"""
    return (lim.en_etapa(r, de.siembra, date.fromisoformat(f"{mes}-12")) or 0) >= lim.POCOS


def _por_mes(r: lim.Regla, lugares: Iterable[Lugar], mar: Mar, corte: date) -> list[dict]:
    """De los meses que no han empezado, los que tienen cultivo en esa etapa."""
    vienen, salen = [m for m in mar.icen if f"{m}-01" > corte.isoformat()], []
    for de in lugares:
        valores = [{"mes": m, "da": [v and round(v, 1) for v in de.mes(m, mar.icen[m])]} for m in vienen if _hay_cultivo(r, de, m)]
        salen.append({"lugar": de.lugar, "nombre": de.nombre, "valores": valores, "pasa": [_pasa(r, valores, k) for k in range(len(NOMBRES))]})
    return salen


# --- Lo que va en el documento ------------------------------------------------------------------------------------------------

def _lineas(carpeta: Path) -> list[dict[str, str]]:
    with gzip.open(carpeta / f"{ARCHIVO}.csv.gz", "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def con_el_codigo(fijos: Path) -> Filas:
    """Los informes que se leyeron antes de que la ronda los pidiera."""
    return {Clave(x["serie"], x["lugar"], x["fecha"]): Dato(float(x["valor"]), x["publicado"]) for x in _lineas(fijos)}


def lee(carpeta: Path, corte: date) -> Optional[Mar]:
    """Lo que trajo la ronda; si no lo ha traído nunca, lo que vino con el código."""
    return esperado(_lineas(carpeta), corte)


class Leido(Protocol):
    """Lo que ``cultivos_pantalla.lee`` ya juntó."""

    semanal: lim.Semanal
    normales: lim.Usuales
    siembra: lim.Siembras


def _lugares(r: lim.Regla, x: Leido, grados: Mapping[str, Sequence[float]], nombres: Mapping[str, str]) -> list[Lugar]:
    salen = []
    for lugar in r.lugares:
        campos, visto = lim.serie_de(x.semanal, r, lugar)
        suyos = dict(enumerate(grados[lugar], 1)) if lugar in grados else None
        salen.append(Lugar(lugar, nombres[lugar], visto, x.normales[r.variable, campos, lugar], suyos, lim.sembrado_en(r, x.siembra, lugar)))
    return salen


def arma(r: lim.Regla, con_cifra: bool, x: Leido, mar: Optional[Mar], corte: date, nombres: Mapping[str, str], fijo: Mapping) -> Optional[dict]:
    """``casos`` de una regla, o ``None``: sin firma, sin pronóstico, o de una regla que no se probó contra el ICEN."""
    if not (fijo["firma"] and mar and r.regla in fijo["grados"]):
        return None
    lugares = _lugares(r, x, fijo["grados"][r.regla], nombres)
    dice = {"cosechas": _cosechas(r, lugares, mar, corte)} if con_cifra else {"meses": _por_mes(r, lugares, mar, corte)}
    return {"nombres": [*NOMBRES], "unGradoSobre": "espera", "firma": fijo["firma"], "hasta": max(mar.icen), "vence": (mar.fecha + VENCE).isoformat(),
            "fuente": {"institucion": "ENFEN", "fecha": mar.fecha.isoformat(), "url": "https://enfen.imarpe.gob.pe/comunicados/"}, **dice}


# --- Cuántos grados trae cada grado de ICEN -------------------------------------------------------------------------------------

Meses = dict[tuple[int, int], tuple[float, float]]


def lee_icen(ruta: Path) -> dict[tuple[int, int], float]:
    """El archivo del IGP: año, mes y valor; los comentarios empiezan con ``%``."""
    partidas = (x.split() for x in ruta.read_text("utf-8").splitlines() if x.strip() and not x.startswith("%"))
    return {(int(a), int(m)): float(v) for a, m, v, *_ in partidas}


def _juntos(x: Mapping[date, float], normal: Mapping[int, float], icen: Mapping[tuple[int, int], float]) -> Meses:
    """(año, mes) → ICEN y °C sobre lo usual, hasta 2023. Cada semana cuenta en el mes de su lunes."""
    por_mes: dict[tuple[int, int], list[float]] = defaultdict(list)
    for d, v in x.items():
        if d.year <= HASTA and (d.year, d.month) in icen:
            por_mes[d.year, d.month].append(v - normal[d.month])
    return {k: (icen[k], fmean(v)) for k, v in por_mes.items()}


def _vecinos(mes: int) -> set[int]:
    return {(mes + k - 1) % 12 + 1 for k in (-1, 0, 1)}


def pendiente(juntos: Meses, mes: int, sin: Optional[tuple[int, int]] = None) -> float:
    """De ese mes y sus dos vecinos, sin constante: con el mar en lo usual, el calor es el usual. ``sin``: deja fuera los ocho meses de cada lado de ese."""
    usa = [v for (a, m), v in juntos.items() if m in _vecinos(mes) and (sin is None or abs(12 * (a - sin[0]) + m - sin[1]) > 8)]
    return sum(i * g for i, g in usa) / sum(i * i for i, _ in usa)


def ayuda(juntos: Meses) -> bool:
    """¿Con el mar caliente se yerra menos con el ICEN del mes que diciendo «lo usual»? Cada mes se prueba con una cuenta que no lo vio."""
    calidos = {k: v for k, v in juntos.items() if v[0] > CALIDO}
    con = fmean(abs(pendiente(juntos, k[1], k) * i - g) for k, (i, g) in calidos.items())
    return con < fmean(abs(g) for _, g in calidos.values())


def aprende(t: lim.Semanal, normales: lim.Usuales, rs: Iterable[lim.Regla], icen: Mapping[tuple[int, int], float]) -> dict[str, dict[str, list[float]]]:
    sale: dict[str, dict[str, list[float]]] = defaultdict(dict)
    for r in rs:
        for lugar in r.lugares:
            campos, x = lim.serie_de(t, r, lugar)
            juntos = _juntos(x, normales[r.variable, campos, lugar], icen)
            if ayuda(juntos):
                sale[r.regla][lugar] = [round(pendiente(juntos, m), 2) for m in range(1, 13)]
    return dict(sale)


#: Las que se midieron. En choclo y camote no se ha probado.
PROBADAS = ("papa-noche", "tomate-cuajado", "zanahoria-calor", "cebolla-bulbo", "limon-flor", "limon-fruto")


def main(argv: list[str]) -> int:
    from . import cultivos_pantalla as pantalla

    if len(argv) != 3:
        print(__doc__)
        return 2
    carpeta, icen, salida = map(Path, argv)
    t = lim.semanal(pantalla.cuatro(pantalla.filas(carpeta, "clima-temperatura-pisco.csv.gz", "clima-temperatura-pisco-alimento.csv.gz")))
    normales = pantalla._por_mes(carpeta / pantalla.USUAL, ("variable", "campos", "lugar"), "valor")
    grados = aprende(t, normales, [r for r in lim.reglas() if r.regla in PROBADAS], lee_icen(icen))
    salida.write_text(json.dumps({"firma": None, "hecha": None, "grados": grados}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print({k: len(v) for k, v in grados.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
