"""De lo que se siembra y se cosecha este año, qué pasaría el calor que aguanta si el resto siguiera como 1998, como 1983, o si El Niño durara todo 2027. La clave ``calendario`` del documento.

1998 es lo que espera el ENFEN: terminó en agosto. 1983 duró hasta noviembre. El largo dura todo el año y no pasó nunca entero: 1983 hasta agosto y 2015 desde setiembre, tan caluroso en el mar como la más
calurosa de las corridas a un año del ECMWF.
Ninguno es un pronóstico; quien le pone números a cuánto dura es el ENFEN. La cuenta es la de ``cultivos_casos``: a cada semana que falta se le pone el calor de esos mismos días de ese año.

Cada entrada va de la siembra a la cosecha y dice si pasa su límite, nunca cuánto se pierde. El camino largo no es un techo. El 2 de enero de 2027 se probó con 2023 escondido: las noches de lo que se sembró en
junio y julio pasaron lo que ese camino decía, y la pérdida no acertó ni los meses ni los kilos. El limón trae solo lo que se cosechó en aquellos años: con calor o con lluvia, no se habría visto venir 2023
(``docs/tablero/cadenas/cultivos-2023.md``).
Calla el verano que no ha pasado: diciembre de 2026 ya iba más caluroso que el de 1982 y el de 1997, y «como en 1998» habría sido una buena noticia falsa. Hasta marzo lo dice ``piso``.

``entonces`` es lo que pasó con la cosecha del país en esos dos años: un año contra el anterior, dos casos y no un efecto. Va al lado porque no pasar el límite no es salvarse: en 1998 el tomate no lo
habría pasado en casi ningún campo, y se cosechó 21 % menos. ``ha``, las hectáreas que se cosecharon: la papa de 1983 bajó 23 % porque hubo 22 % menos campo, y cada hectárea rindió casi igual.

    python -m enso.cadenas.cultivos_calendario CARPETA SALIDA.json    # cuenta esas cosechas: campo-1970-1998.csv
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import Iterable, Mapping, NamedTuple, Optional, Sequence

from . import cultivos_abasto as abasto
from . import cultivos_casos as casos
from . import cultivos_diario as diario
from . import cultivos_limites as lim
from . import cultivos_pantalla as pantalla
from .calor import FUENTE
from .cultivos_siembras import siguiente

ANO = 2027
Camino = tuple[tuple[int, int], ...]
"""Desde qué mes manda qué año."""
CAMINOS: dict[str, Camino] = {"1998": ((1, 1998),), "1983": ((1, 1983),), "largo": ((1, 1983), (9, 2015))}
#: De cada alimento, su regla y cuántos meses después de sembrar se cosecha. De los sembrados, el que mejor junta los meses de siembra y de cosecha del MIDAGRI en las regiones que mandan a Lima, de 2016 a
#: 2025.
REGLAS = {"papa-noche": 5, "cebolla-bulbo": 4, "tomate-cuajado": 5, "zanahoria-calor": 4}
#: De estos, solo lo que se cosechó en 1998 y en 1983.
SOLO_ENTONCES = ("limon",)
RIESGO = {"minima": "noches de más de {} °C", "media": "días y noches de más de {} °C en promedio", "maxima": "días de más de {} °C"}
#: Los tres años que se repiten fueron más frescos en el mar que lo que el ENFEN espera de enero a marzo de 2027: para esos meses ninguno es un peor caso.
PISO = "Hasta marzo, el mar estaría más caliente que en 1983 y en 1998."
ENTONCES = casos.DATOS / "cultivos-calendario-entonces.json"
DUDOSO = {("papa", 1998): ("13",)}
#: Cuántos años enteros dicen lo que suele mandar cada lugar.
ANOS_DE_ABASTO = 4
#: Si los lugares que se miran mandan esto más o menos, de cada 100 kg, que cuando se firmó, las cifras ya no son las firmadas. En 2027 los cuatro años no cambian: solo se mueve si falta un lugar o si el
#: ministerio corrige. Huaral y Barranca juntos son 5.
SE_CORRE = 2
#: Un lugar sale si su última semana leída es de antes de estas. Con una suelta sin leer sigue: aquí se mira una etapa entera, y no las cuatro últimas como en ``limites``.
CALLA = 3 * lim.SEMANA


class Campo(NamedTuple):
    de: casos.Lugar
    manda: Mapping[int, float]
    """mes → de cada 100 kg que llegan a Lima en un año, cuántos manda ese lugar en ese mes."""

    def pesa(self) -> float:
        return sum(self.manda.values())


class Cultivo(NamedTuple):
    regla: lim.Regla
    campos: Sequence[Campo]
    todo: Mapping[int, float]
    """mes → de esos 100 kg, cuántos llegan ese mes de todas partes, también de donde la regla no mira."""


def _ese_dia(de: casos.Lugar, d: date, camino: Camino) -> float:
    """La última semana de 2026 termina el 3 de enero: mientras no se lea, vale la de antes."""
    ano = next(a for mes, a in reversed(camino) if mes <= d.month)
    aquel = casos.mismo_dia(d, ano)
    lunes, hubo = aquel - timedelta(days=aquel.weekday()), de.visto if ano >= ANO - 1 else de.antes
    return hubo[lunes] if lunes in hubo else hubo[lunes - lim.SEMANA]


def _se_sabe(d: date) -> bool:
    return d.year == ANO and d.month >= casos.PASADO_EL_VERANO


def en_dias(de: casos.Lugar, dias: Iterable[date], camino: Camino) -> Optional[float]:
    """El promedio de esos días: lo que ya pasó, tal como fue; lo demás, como en ese camino. ``None`` si alguno es de un verano que no ha pasado. Una semana pasada que nadie pudo leer no cuenta: llenarla con otro
    año sería decir un camino de lo que ya fue."""
    ultimo, suman = max(de.visto), []
    for d in dias:
        lunes = d - timedelta(days=d.weekday())
        if lunes <= ultimo:
            suman += [v] if (v := de.visto.get(lunes)) is not None else []
        elif _se_sabe(d):
            suman.append(_ese_dia(de, d, camino))
        else:
            return None
    return fmean(suman) if suman else None


def _riesgo(r: lim.Regla, mes: str) -> list[date]:
    """Los días en que lo que se siembra ese mes está en la etapa que el calor daña."""
    return [lunes + k for lunes in lim.semanas_de(r, mes) for k in casos.DIAS]


def _se_siembra(c: Campo, mes: str) -> bool:
    return c.de.siembra.get(int(mes[5:]), 0) > 0


def _promedio(pares: Sequence[tuple[float, float]]) -> float:
    return sum(v * kg for v, kg in pares) / sum(kg for _, kg in pares)


def _pasa(r: lim.Regla, grados: float) -> bool:
    return lim.estado(grados - r.limite) == "pasa"


def _caso(r: lim.Regla, suyos: Sequence[tuple[Campo, float]], dias: Sequence[date], camino: Camino, todo: float) -> Optional[dict]:
    """``pasa``: de cada 100 kg que llegan a Lima el mes de esa cosecha, cuántos vendrían de esta siembra y de lugares que pasan su límite."""
    grados = [en_dias(c.de, dias, camino) for c, _ in suyos]
    if None in grados:
        return None
    return {"pasa": round(100 * sum(kg for v, (_, kg) in zip(grados, suyos) if _pasa(r, v)) / todo)}


def _siembra(x: Cultivo, mes: str) -> Optional[dict]:
    """``None`` si nadie siembra ese mes, o si su etapa ya pasó y de algún lugar no se leyó ninguna semana: eso ya no se va a saber."""
    r, cosecha = x.regla, siguiente(mes, REGLAS[x.regla.regla])
    suyos = [(c, kg) for c in x.campos if _se_siembra(c, mes) and (kg := c.manda.get(int(cosecha[5:]), 0))]
    if not suyos:
        return None
    dias, todo = _riesgo(r, mes), x.todo[int(cosecha[5:])]
    da, decidida = [_caso(r, suyos, dias, camino, todo) for camino in CAMINOS.values()], _ya_paso(dias, x.campos)
    return None if decidida and None in da else {
        "siembra": mes, "riesgo": [f"{dias[0]:%Y-%m}", f"{dias[-1]:%Y-%m}"], "cosecha": cosecha, "decidida": decidida, "parte": round(sum(kg for _, kg in suyos), 1), "mes": round(todo, 1),
        "siempre": _siempre(r, suyos, dias, todo), "da": da}


def _siempre(r: lim.Regla, suyos: Sequence[tuple[Campo, float]], dias: Sequence[date], todo: float) -> int:
    """``pasa``, en un año usual."""
    return round(100 * sum(kg for c, kg in suyos if _pasa(r, c.de.usual_de(dias))) / todo)


def _ya_paso(dias: Sequence[date], campos: Sequence[Campo]) -> bool:
    """Se leyó la última de esas semanas en todos: los tres caminos dicen lo mismo."""
    return dias[-1] <= min(max(c.de.visto) for c in campos) + casos.DIAS[-1]


def _sobre(campos: Sequence[Campo], camino: Camino) -> list[Optional[float]]:
    """Por mes, °C sobre lo usual en los lugares que pasan su límite en algún camino, o en todos si ninguno lo pasa. Cada uno pesa lo que manda."""
    def de(m: int) -> Optional[float]:
        dias = casos.dias_de(date(ANO, m, 1))
        hay = [(en_dias(c.de, dias, camino), c.de.usual_de(dias), c.pesa()) for c in campos]
        return None if any(v is None for v, *_ in hay) else round(_promedio([(v - u, kg) for v, u, kg in hay]), 1) + 0.0
    return [de(m) for m in range(1, 13)]


def _pasa_en(r: lim.Regla, c: Campo, siembras: Sequence[dict]) -> list[str]:
    """Los caminos en que pasa el límite al menos una siembra que falta decidir, si un año usual no lo pasa."""
    suyas = [_riesgo(r, s["siembra"]) for s in siembras if not s["decidida"] and _se_siembra(c, s["siembra"])]
    nuevas = [d for d in suyas if not _pasa(r, c.de.usual_de(d))]
    return [k for k, camino in CAMINOS.items() if any((v := en_dias(c.de, d, camino)) is not None and _pasa(r, v) for d in nuevas)]


def _por_mes_del_ano(dias: Mapping[str, float], anos: set[str]) -> dict[int, float]:
    suma: dict[int, float] = defaultdict(float)
    for dia, v in dias.items():
        if dia[:4] in anos:
            suma[int(dia[5:7])] += v
    return suma


def manda(t: abasto.PorDia, corte: date) -> dict[str, dict[int, float]]:
    """Lugar → mes → de cada 100 kg que llegan a Lima en un año, cuántos manda. De los últimos años enteros."""
    ultimo = corte.year if (corte.month, corte.day) == (12, 31) else corte.year - 1
    suma = {lugar: _por_mes_del_ano(dias, {str(ultimo - k) for k in range(ANOS_DE_ABASTO)}) for lugar, dias in t.items()}
    todo = sum(sum(meses.values()) for lugar, meses in suma.items() if len(lugar) == 2)
    return {lugar: {m: 100 * v / todo for m, v in meses.items()} for lugar, meses in suma.items()}


def _siembras(x: Cultivo) -> list[dict]:
    """Las que se cosechan este año y las que se siembran este año."""
    tarda = REGLAS[x.regla.regla]
    return [s for k in range(12 + tarda) if (s := _siembra(x, siguiente(siguiente(f"{ANO}-01", -tarda), k)))]


def _lugares(x: Cultivo, siembras: Sequence[dict]) -> list[dict]:
    """Del que más manda al que menos."""
    return [{"lugar": c.de.lugar, "nombre": c.de.nombre, "manda": round(c.pesa(), 1), "pasa": _pasa_en(x.regla, c, siembras)} for c in sorted(x.campos, key=Campo.pesa, reverse=True)]


def _los_que_pasan(x: Cultivo, lugares: Sequence[dict]) -> Sequence[Campo]:
    pasan = {lugar["lugar"] for lugar in lugares if lugar["pasa"]}
    return [c for c in x.campos if c.de.lugar in pasan] or x.campos


def de_una(x: Cultivo, hasta: str) -> dict:
    """``otros``: de cada 100 kg, los que mandan lugares que esta regla no mira."""
    r, siembras = x.regla, _siembras(x)
    lugares = _lugares(x, siembras)
    calientes = _los_que_pasan(x, lugares)
    return {"alimento": r.alimento, "regla": r.regla, "riesgo": RIESGO[r.variable].format(f"{r.limite:g}"), "evidencia": "cuenta", "fuente": casos.FUENTE, "estimada": FUENTE,
            "hasta": hasta, "ano": ANO, "caminos": [*CAMINOS], "anos": [*CAMINOS.values()], "piso": PISO, "sobre": [_sobre(calientes, k) for k in CAMINOS.values()], "lugares": lugares,
            "otros": round(100 - sum(c.pesa() for c in x.campos), 1), "siembras": siembras}


def _hasta_hoy(de: casos.Lugar, ultimo: date) -> Optional[casos.Lugar]:
    """El lugar con todo lo que ya pasó hasta ese lunes, leído o no: la semana que le falta va en ``None`` y no se llena con la de otro año. ``None`` si calló."""
    return de._replace(visto={ultimo: None, **de.visto}) if max(de.visto) >= ultimo - CALLA else None


def _cultivo(r: lim.Regla, leido: casos.Leido, antes: casos.Antes, nombres: Mapping[str, str], suyo: Mapping[str, Mapping[int, float]], ultimo: date) -> Cultivo:
    lugares = [lugar for lugar in r.lugares if lugar in suyo and any(leido.semanal.get((r.variable, campos, lugar)) for campos in lim.campos_de(r, lugar))]
    campos = [Campo(de, suyo[lugar]) for lugar in lugares if (de := _hasta_hoy(casos.lugar_de(r, leido, antes, lugar, nombres[lugar]), ultimo))]
    return Cultivo(r, campos, {m: sum(meses.get(m, 0) for lugar, meses in suyo.items() if len(lugar) == 2) for m in range(1, 13)})


def _entonces(alimento: str, aquel: Mapping) -> dict:
    return {"entonces": {"anos": aquel["anos"][alimento], "fuente": aquel["fuente"]}}


def firmas() -> dict[str, dict]:
    """Alimento → ``firma``, quién repitió su calendario, y ``mandan``, lo que mandaba cada lugar ese día de cada 100 kg."""
    return json.loads(casos.FIRMA.read_text("utf-8")).get("calendario", {})


def le_falta(x: Cultivo, mandan: Mapping[str, float], nombres: Mapping[str, str]) -> str:
    """Por qué ya no es lo que se firmó, o nada. Sin un lugar, porque calló su temperatura o porque cambió su código, todo lo demás cuadra y la cifra sale más baja de lo que es."""
    hoy, antes, hay = sum(c.pesa() for c in x.campos), sum(mandan.values()), {c.de.lugar for c in x.campos}
    if abs(hoy - antes) <= SE_CORRE:
        return ""
    sin = ", ".join(nombres[lugar] for lugar in mandan if lugar not in hay)
    return f"{x.regla.alimento}: los lugares que se miran mandan {hoy:.0f} de cada 100 kg, y se firmó con {antes:.0f}{f' (sin {sin})' if sin else ''}"


def _solo_entonces(quien: Mapping[str, Mapping], aquel: Mapping) -> list[dict]:
    """Los que no dicen nada de este año: lo que se cosechó en aquellos, con su firma."""
    return [{"alimento": a, "firma": quien[a]["firma"], "fuente": aquel["fuente"], **_entonces(a, aquel)} for a in SOLO_ENTONCES if a in quien]


def arma(carpeta: Path, corte: date) -> tuple[list[dict], list[str]]:
    """(Una entrada por alimento firmado, por qué no sale cada uno de los que faltan.) Vacías si no hay ninguno, y cuando pasa el año."""
    if not (quien := firmas()):
        return [], []
    x = pantalla.lee(carpeta, corte, diario.FIJOS / diario.INICIO)
    ultimo, *_ = pantalla.al_dia(x, lim.reglas())
    if ultimo.year > ANO:
        return [], []
    x, antes, nombres, aquel, salen, faltan = pantalla.hasta(x, ultimo), casos.lee(), pantalla.nombres_de_provincias(), json.loads(ENTONCES.read_text("utf-8"))["cosecha"], [], []
    hasta = (ultimo + casos.DIAS[-1]).isoformat()
    for r in lim.reglas():
        if r.regla in REGLAS and r.alimento in quien:
            t = abasto.por_dia(carpeta, r.alimento)
            suyo = _cultivo(r, x, antes, nombres, manda(t, corte), ultimo)
            if porque := le_falta(suyo, quien[r.alimento]["mandan"], nombres):
                faltan.append(porque)
            else:
                salen.append({**de_una(suyo, hasta), "firma": quien[r.alimento]["firma"], **_entonces(r.alimento, aquel)})
    return [*salen, *_solo_entonces(quien, aquel)], faltan


# --- La cosecha de esos años ---------------------------------------------------------------------------------------------------

def _cambio(t: Mapping[tuple[str, str, str], float], serie: str, ano: int, sin: tuple[str, ...] = ()) -> Optional[int]:
    """Lo del país de ese año contra el anterior, en %. ``sin``: departamentos que se quitan de los dos."""
    antes, aquel = (t.get((serie, "PE", str(a)), 0) - sum(t[serie, d, str(a)] for d in sin) for a in (ano - 1, ano))
    return round(100 * (aquel / antes - 1)) if antes and aquel else None


def _ese_ano(t: Mapping[tuple[str, str, str], float], alimento: str, ano: int) -> Optional[dict]:
    """``ha`` en ``None`` si la tabla no trae las hectáreas de ese alimento."""
    serie = f"produccion-t.{alimento}"
    entero = _cambio(t, serie, ano)
    return None if entero is None else {"ano": str(ano), "pct": sorted({entero, _cambio(t, serie, ano, DUDOSO.get((alimento, ano), ()))}), "ha": _cambio(t, f"cosecha-ha.{alimento}", ano)}


def cuenta_cosecha(carpeta: Path) -> dict:
    """De lo menos a lo más. La papa de La Libertad se duplica en 1998 y nadie lo explica: el país, con ella y sin ella."""
    with open(carpeta / "campo-1970-1998.csv", encoding="utf-8", newline="") as f:
        t = {(x["serie"], x["lugar"], x["fecha"][:4]): float(x["valor"]) for x in csv.DictReader(f)}
    suyos = {r.regla: r.alimento for r in lim.reglas()}
    anos = {a: [v for y in casos.ANOS if (v := _ese_ano(t, a, y))] for a in (*(suyos[r] for r in REGLAS), *SOLO_ENTONCES)}
    return {"fuente": {"institucion": "INEI, con cifras del Ministerio de Agricultura", "url": "https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0172/cap02.htm"}, "anos": anos}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    Path(argv[1]).write_text(json.dumps({"cosecha": cuenta_cosecha(Path(argv[0]))}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
