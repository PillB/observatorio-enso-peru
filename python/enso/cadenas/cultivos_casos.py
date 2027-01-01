"""Tres maneras de seguir para lo que todavía no pasó: con el calor de un año usual, con el de 1998 y con el de 1983. La clave ``casos`` de cada límite.

    python -m enso.cadenas.cultivos_casos CARPETA SALIDA.csv.gz    # aparta esos dos años de clima-temperatura-pisco*.csv.gz

Son los años en que terminaron los dos El Niño extraordinarios de 1981 a 2023: en 1998 el calor se fue temprano y en 1983 duró hasta julio. Nada se pronostica: a cada semana que falta se le pone el calor que
hubo esos mismos días de ese año, y lo que se pierde es la misma cuenta de ``cultivos_limites``. Una cuenta con lo que espera el ENFEN se probó y no salió: ``docs/tablero/cadenas/cultivos.md``.

Solo entra lo que aún puede cambiar. Una cosecha cuyas semanas ya pasaron no tiene casos: su cifra está en ``cosechas``. Sin la firma de quien valida, no sale nada.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import sys
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import Iterable, Mapping, NamedTuple, Optional, Protocol, Sequence

from . import cultivos_limites as lim
from .cultivos_siembras import siguiente

DATOS = Path(__file__).resolve().parents[1] / "data" / "cadenas"
FIRMA, CALOR = DATOS / "cultivos-casos.json", DATOS / "cultivos-casos-calor.csv.gz"
#: Del que enfrió antes al que enfrió después.
ANOS = (1998, 1983)
NOMBRES = ("usual", *map(str, ANOS))
#: De agosto a diciembre, las semanas de ahora se comparan con las de antes de aquel verano, que son del año anterior.
ANTES_DEL_VERANO = 8
#: Los casos por mes van de abril a diciembre. El verano que ya empezó lo dice el calor de hoy: en diciembre de 2026 los campos de tomate de Barranca iban 6,3 °C sobre lo usual, contra 3,1 y 3,5 de
#: entonces, y «como en 1998» habría sido una buena noticia falsa.
PASADO_EL_VERANO = 4
#: Los días que se apartan: los de esos años, desde agosto del anterior, y de setiembre a diciembre de 2015, con los que cierra el camino largo de ``cultivos_calendario``.
PLAZOS = (*((date(a - 1, ANTES_DEL_VERANO, 1), date(a, 12, 31)) for a in ANOS), (date(2015, 9, 1), date(2015, 12, 31)))
#: Las cosechas y los meses de un año: después se repite el calendario.
MESES = 12
FUENTE = {"institucion": "SENAMHI, PISCOt", "url": "https://doi.org/10.6084/m9.figshare.35281606.v1"}
DIAS = [timedelta(days=k) for k in range(7)]
CABECERA = ("serie", "lugar", "fecha", "valor", "usual")


def mismo_dia(d: date, ano: int) -> date:
    """El 29 de febrero es el 28 de un año que no lo tiene."""
    return date(ano, d.month, min(d.day, monthrange(ano, d.month)[1]))


def en_esos_dias(x: Mapping[date, float], dias: Iterable[date]) -> float:
    """El promedio. Cada día vale lo que su semana."""
    return fmean(x[d - timedelta(days=d.weekday())] for d in dias)


def de_ese_ano(x: Mapping[date, float], dias: Iterable[date], ano: int) -> float:
    return en_esos_dias(x, (mismo_dia(d, ano) for d in dias))


def dias_de(primero: date) -> list[date]:
    return [primero.replace(day=k + 1) for k in range(monthrange(primero.year, primero.month)[1])]


class Lugar(NamedTuple):
    lugar: str
    nombre: str
    visto: Mapping[date, float]
    antes: Mapping[date, float]
    """Las semanas de los años de ``ANOS``, y las de agosto a diciembre del anterior."""
    usual: Mapping[date, float]
    """Lo usual de esas mismas semanas."""
    siembra: Mapping[int, float]

    def usual_de(self, dias: Iterable[date]) -> float:
        return de_ese_ano(self.usual, dias, ANOS[0])

    def _casos(self, dias: Sequence[date]) -> tuple[float, ...]:
        return (self.usual_de(dias), *(de_ese_ano(self.antes, dias, a) for a in ANOS))

    def mes(self, mes: str) -> tuple[float, ...]:
        primero = date.fromisoformat(f"{mes}-01")
        return self._casos(dias_de(primero))

    def sobre_en(self, ano: int, mes: int) -> float:
        """°C sobre lo usual, en ese mes de ese año."""
        dias = dias_de(date(ano, mes, 1))
        return round(en_esos_dias(self.antes, dias) - en_esos_dias(self.usual, dias), 1) + 0.0

    def semana(self, lunes: date) -> tuple[float, ...]:
        """La que ya pasó es la misma en los tres."""
        return (self.visto[lunes],) * len(NOMBRES) if lunes in self.visto else self._casos([lunes + k for k in DIAS])


def _caso(r: lim.Regla, valor: float, usual: float) -> dict:
    """``+ 0.0``: una pérdida de dos centésimas se redondea a −0,0."""
    pct, menos, mas = (round(p, 1) + 0.0 for p in lim.contra_lo_usual(r, valor, usual))
    return {"valor": round(valor, 1), "sobre": round(valor - r.limite, 1), "pct": pct, "menos": menos, "mas": mas, "alMenos": valor > r.probado}


def _cosecha(r: lim.Regla, de: Lugar, mes: str, ultimo: date) -> Optional[dict]:
    """De lo que se siembra ese mes. ``None`` si ya está decidida: la última semana que se leyó es la suya, o una de después."""
    lunes = lim.semanas_de(r, mes)
    if lunes[-1] <= ultimo:
        return None
    usual, medias = de.usual_de(d + k for d in lunes for k in DIAS), map(fmean, zip(*map(de.semana, lunes)))
    return {"siembra": mes, "cosecha": siguiente(mes, r.cosecha), "desde": lunes[0].isoformat(), "hasta": (lunes[-1] + DIAS[-1]).isoformat(),
            "usual": round(usual, 1), "da": [_caso(r, v, usual) for v in medias]}


def _siembras(r: lim.Regla, ultimo: date) -> list[str]:
    """Los meses de siembra de lo que se cosecha de aquí a un año."""
    return [siguiente(f"{ultimo:%Y-%m}", k - r.cosecha) for k in range(MESES + 1)]


def _cosechas(r: lim.Regla, lugares: Iterable[Lugar], ultimo: date) -> list[dict]:
    """``ultimo``: el lunes de la última semana que se leyó."""
    salen = []
    for de in lugares:
        siembras = [(m, ha) for m in _siembras(r, ultimo) if (ha := de.siembra.get(int(m[5:]), 0))]
        suyas = ((ha, _cosecha(r, de, m, ultimo)) for m, ha in siembras)
        salen += [{"lugar": de.lugar, "nombre": de.nombre, "parte": round(100 * ha / sum(de.siembra.values()), 1), **c} for ha, c in suyas if c]
    return salen


def _junta(suyas: Sequence[dict], caso: int) -> dict:
    total = sum(x["parte"] for x in suyas)
    return {**{k: round(sum(x["parte"] * x["da"][caso][k] for x in suyas) / total, 1) + 0.0 for k in ("pct", "menos", "mas")}, "alMenos": any(x["da"][caso]["alMenos"] for x in suyas)}


def _juntas(cosechas: Sequence[dict]) -> list[dict]:
    """Por lugar, todas sus cosechas como una sola: cada una pesa lo que se siembra en su mes. Supone que una hectárea rinde lo mismo sembrada en cualquiera de esos meses. De 2017 a 2023 fue así:
    de setiembre a diciembre, la papa de Lima rindió de 28 a 30 t por hectárea; la de Ica, de 33 a 35; y la de Arequipa, de 34 a 37."""
    por_lugar: dict[str, list[dict]] = defaultdict(list)
    for x in cosechas:
        por_lugar[x["lugar"]].append(x)
    return [{"lugar": lugar, "nombre": suyas[0]["nombre"], "parte": round(sum(x["parte"] for x in suyas), 1), "da": [_junta(suyas, k) for k in range(len(NOMBRES))]} for lugar, suyas in por_lugar.items()]


def _pasa(r: lim.Regla, valores: Sequence[dict], caso: int) -> list[str]:
    return [v["mes"] for v in valores if lim.estado(v["da"][caso] - r.limite) == "pasa"]


def _hay_cultivo(r: lim.Regla, de: Lugar, mes: str) -> bool:
    """A mitad de ese mes, ¿está en la etapa que el calor daña al menos el 2 % de lo que se siembra en un año?"""
    return (lim.en_etapa(r, de.siembra, date.fromisoformat(f"{mes}-12")) or 0) >= lim.POCOS


def _por_mes(r: lim.Regla, lugares: Iterable[Lugar], corte: date) -> list[dict]:
    """De los doce meses que no han empezado, los que no son de verano y tienen cultivo en esa etapa."""
    vienen, salen = [siguiente(f"{corte:%Y-%m}", k) for k in range(1, MESES + 1)], []
    for de in lugares:
        valores = [{"mes": m, "da": [round(v, 1) for v in de.mes(m)]} for m in vienen if int(m[5:]) >= PASADO_EL_VERANO and _hay_cultivo(r, de, m)]
        salen.append({"lugar": de.lugar, "nombre": de.nombre, "valores": valores, "pasa": [_pasa(r, valores, k) for k in range(len(NOMBRES))]})
    return salen


def _de_aquel_verano(dias: Sequence[date], ano: int) -> list[date]:
    """De agosto a diciembre, las del año anterior; cuatro semanas que empiezan en julio todavía son las del mismo año: de julio de 1997 y de 1982 no se guarda la temperatura."""
    primero = ano - (min(dias[0].month, dias[-1].month) >= ANTES_DEL_VERANO)
    return [mismo_dia(d, primero + d.year - dias[-1].year) for d in dias]


def _tramo(dias: Sequence[date]) -> dict:
    return {"desde": dias[0].isoformat(), "hasta": dias[-1].isoformat()}


def _entero(de: Lugar, dias: Sequence[date]) -> bool:
    return {d for d in dias if not d.weekday()} <= {*de.visto}


def _sobre(de: Lugar, dias: Sequence[date], aquellos: Sequence[Sequence[date]]) -> list[float]:
    usual = de.usual_de(dias)
    return [round(v - usual, 1) + 0.0 for v in (en_esos_dias(de.visto, dias), *(en_esos_dias(de.antes, x) for x in aquellos))]


def _ahora(lugares: Iterable[Lugar], ultimo: date) -> dict:
    """Cuántos °C sobre lo usual van las últimas cuatro semanas, y cuántos iban esas mismas semanas en torno al verano de 1998 y al de 1983. Quien tenga un hueco en ellas no sale."""
    dias = [ultimo + timedelta(days=k) for k in range(7 - 7 * lim.SEMANAS, 7)]
    aquellos = [_de_aquel_verano(dias, a) for a in ANOS]
    salen = [{"lugar": de.lugar, "nombre": de.nombre, "da": _sobre(de, dias, aquellos)} for de in lugares if _entero(de, dias)]
    return {**_tramo(dias), "entonces": [_tramo(x) for x in aquellos], "lugares": salen}


def _se_separan(sobre: Sequence[Sequence[float]]) -> Optional[str]:
    """Desde qué mes 1983 dejó atrás a 1998 por más de lo que falla la temperatura: hasta ahí, mirar las noches no dice a cuál se parece este año. ``None`` si antes ya se distinguían, porque fue
    1998 el que iba delante."""
    aparte = ((m, tarde > temprano) for m, (temprano, tarde) in enumerate(sobre, 1) if round(abs(tarde - temprano), 1) > lim.ERROR)
    mes, gana_1983 = next(aparte, (None, False))
    return f"{mes:02}" if gana_1983 else None


def _ano_a_ano(lugares: Iterable[Lugar]) -> list[dict]:
    """Por lugar, cuántos °C sobre lo usual fue cada mes de esos dos años."""
    salen = []
    for de in lugares:
        sobre = [[de.sobre_en(a, m) for a in ANOS] for m in range(1, 13)]
        salen.append({"lugar": de.lugar, "nombre": de.nombre, "sobre": sobre, "separan": _se_separan(sobre)})
    return salen


# --- Lo que va en el documento ------------------------------------------------------------------------------------------------

class Antes(NamedTuple):
    """Lo que viene con el código."""

    firma: Optional[str]
    alimentos: frozenset[str]
    """Lo que esa firma cubre. Los demás no salen hasta que quien valida los firme."""
    calor: lim.Semanal
    usual: lim.Semanal


def lee(firma: Path = FIRMA, calor: Path = CALOR) -> Antes:
    with gzip.open(calor, "rt", encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    dos = (lim.semanal((x["serie"], x["lugar"], x["fecha"], float(x[que])) for x in filas) for que in ("valor", "usual"))
    firmado = json.loads(firma.read_text("utf-8"))
    return Antes(firmado["firma"], frozenset(firmado["alimentos"]), *dos)


class Leido(Protocol):
    """Lo que ``cultivos_pantalla.lee`` ya juntó."""

    semanal: lim.Semanal
    siembra: lim.Siembras


def lugar_de(r: lim.Regla, x: Leido, antes: Antes, lugar: str, nombre: str) -> Lugar:
    """Los grados de antes y los usuales son de los mismos campos que los de hoy."""
    campos, visto = lim.serie_de(x.semanal, r, lugar)
    clave = r.variable, campos, lugar
    return Lugar(lugar, nombre, visto, antes.calor[clave], antes.usual[clave], lim.sembrado_en(r, x.siembra, lugar))


def arma(r: lim.Regla, con_cifra: bool, x: Leido, antes: Antes, dias: tuple[date, date], nombres: Mapping[str, str]) -> Optional[dict]:
    """``casos`` de una regla, o ``None``: sin firma, de un alimento que la firma no cubre, o de una regla que no mira el calor de cada semana. ``dias``: hoy, y el lunes de la última semana que se leyó."""
    if not (antes.firma and r.alimento in antes.alimentos and r.se_calcula):
        return None
    lugares = [lugar_de(r, x, antes, lugar, nombres[lugar]) for lugar in r.lugares]
    dice = {"cosechas": (suyas := _cosechas(r, lugares, dias[1])), "juntas": _juntas(suyas)} if con_cifra else {"meses": _por_mes(r, lugares, dias[0])}
    return {"nombres": [*NOMBRES], "evidencia": "cuenta", "firma": antes.firma, "fuente": FUENTE, "ahora": _ahora(lugares, dias[1]), "anos": _ano_a_ano(lugares), **dice}


# --- Apartar esos dos años ----------------------------------------------------------------------------------------------------

def _hacen_falta(rs: Iterable[lim.Regla]) -> set[tuple[str, str, str]]:
    """(variable, campos, provincia). Para la media, la mínima y la máxima. De «campo» también: es lo que se usa si falta la del alimento."""
    dos = {"media": ("minima", "maxima")}
    return {(v, campos, lugar) for r in rs if r.se_calcula for v in dos.get(r.variable, (r.variable,)) for lugar in r.lugares for campos in lim.campos_de(r, lugar)}


def _de(serie: str) -> tuple[str, str]:
    _, variable, resto = serie.split(".")
    return variable, resto.partition("-")[2] or "campo"


def _toca(lunes: date) -> bool:
    return any(primero <= lunes + DIAS[-1] and lunes <= ultimo for primero, ultimo in PLAZOS)


def lo_usual(x: Mapping[date, float], lunes: date) -> float:
    """De esos mismos siete días, de 1991 a 2020. Por mes sería un escalón: en mayo, cuando refresca rápido, se iría 0,3 °C."""
    return fmean(de_ese_ano(x, [lunes + k for k in DIAS], a) for a in range(lim.USUAL[0], lim.USUAL[1] + 1))


def aparta(vienen: Iterable[Mapping[str, str]], rs: Iterable[lim.Regla]) -> list[tuple]:
    """Las semanas de esos años y de los meses de antes, cada una con lo usual de sus mismos días."""
    buscadas, juntas = _hacen_falta(rs), defaultdict(dict)
    for x in vienen:
        if (*_de(x["serie"]), x["lugar"]) in buscadas:
            juntas[x["serie"], x["lugar"]][date.fromisoformat(x["fecha"])] = float(x["valor"])
    return [(*clave, d.isoformat(), v, round(lo_usual(x, d), 2)) for clave, x in sorted(juntas.items()) for d, v in sorted(x.items()) if _toca(d)]


def main(argv: list[str]) -> int:
    from . import cultivos_pantalla as pantalla

    if len(argv) != 2:
        print(__doc__)
        return 2
    filas = aparta(pantalla.filas(Path(argv[0]), "clima-temperatura-pisco.csv.gz", "clima-temperatura-pisco-alimento.csv.gz"), lim.reglas())
    texto = io.StringIO()
    csv.writer(texto, lineterminator="\n").writerows([CABECERA, *filas])
    Path(argv[1]).write_bytes(gzip.compress(texto.getvalue().encode(), mtime=0))
    print(f"{len(filas)} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
