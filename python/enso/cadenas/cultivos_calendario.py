"""De lo que se siembra y se cosecha este año, qué pasaría el calor que aguanta si el resto siguiera como 1998, como 1983, o si El Niño durara todo 2027. La clave ``calendario`` del documento.

1998 es lo que espera el ENFEN: terminó en agosto. 1983 duró hasta noviembre. El largo es el peor caso y no pasó nunca entero: 1983 hasta agosto y 2015 desde setiembre, tan caluroso en el mar como la más
calurosa de las corridas a un año del ECMWF. Más duro todavía es repetir 2026 desde julio: ningún pronóstico lo da, y no es un camino sino un tope, que solo se dice de la papa que entra a Lima.
Ninguno es un pronóstico; quien le pone números a cuánto dura es el ENFEN. La cuenta es la de ``cultivos_casos``: a cada semana que falta se le pone el calor de esos mismos días de ese año.

Cada entrada va de la siembra (en el limón, de la flor) a la cosecha. Solo la papa dice cuánto se pierde; los demás, si pasan su límite.
Calla el verano que no ha pasado: diciembre de 2026 ya iba más caluroso que el de 1982 y el de 1997, y «como en 1998» habría sido una buena noticia falsa. Hasta marzo lo dice ``piso``.
El limón trae además la lluvia: en qué meses de esos años cayeron en una semana ``mm`` milímetros o más, los de los deslizamientos. No dice que esa lluvia dañe el limón.

``entonces`` es lo que pasó con la cosecha del país en esos dos años: un año contra el anterior, dos casos y no un efecto. Va al lado porque no pasar el límite no es salvarse: en 1998 el tomate no lo
habría pasado en casi ningún campo, y se cosechó 21 % menos. ``ha``, las hectáreas que se cosecharon: la papa de 1983 bajó 23 % porque hubo 22 % menos campo, y cada hectárea rindió casi igual.

``meses``, solo en la papa de 1998: el total del año escondía que la cosecha vino antes. Cuatro de cuatro lectores preguntaron por qué costó el doble en Lima si hubo más.

    python -m enso.cadenas.cultivos_calendario CARPETA SALIDA.json
    # cuenta esas semanas de lluvia y esas cosechas: clima-lluvia-pisco-alimento.csv.gz, campo-1970-1998.csv, cosecha-mes-1996-1999.csv
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from statistics import fmean
from typing import Callable, Iterable, Mapping, NamedTuple, Optional, Sequence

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
#: En el cambio de julio, 1983 y 2026 iban los dos unos 4 °C sobre lo usual en los valles de Lima: no hay salto.
TOPE: Camino = ((1, 1983), (7, 2026))
#: De cada alimento, su regla y cuántos meses después de sembrar se cosecha. De los sembrados, el que mejor junta los meses de siembra y de cosecha del MIDAGRI en las regiones que mandan a Lima, de 2016 a
#: 2025. Del limón, de la flor al fruto: 138 a 140 días en Portoviejo, Ecuador (https://revistas.lamolina.edu.pe/index.php/jpagronomy/article/download/1228/pdf_18/5282).
REGLAS = {"papa-noche": 5, "cebolla-bulbo": 4, "tomate-cuajado": 5, "zanahoria-calor": 4, "limon-flor": 4}
RIESGO = {"minima": "noches de más de {} °C", "media": "días y noches de más de {} °C en promedio", "maxima": "días de más de {} °C"}
DEL_TOPE = "Si se repitiera el calor de julio a diciembre de 2026, que ningún pronóstico da: de {} a {} de cada 100 kg de {}."
#: Los tres años que se repiten fueron más frescos en el mar que lo que el ENFEN espera de enero a marzo de 2027: para esos meses ninguno es un peor caso.
PISO = "Hasta marzo, el mar estaría más caliente que en 1983 y en 1998."
ENTONCES = casos.DATOS / "cultivos-calendario-entonces.json"
DUDOSO = {("papa", 1998): ("13",)}
#: De qué meses habla la frase firmada de la papa de 1998: el año entero, lo que vino de más y los meses en que costó más en Lima.
PARTES = ((1, 12), (1, 4), (7, 9))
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
    """Los días en que lo que se siembra ese mes está en la etapa que el calor daña. Del limón, los del mes de la flor."""
    if r.meses:
        return casos.dias_de(date.fromisoformat(f"{mes}-01"))
    return [lunes + k for lunes in lim.semanas_de(r, mes) for k in casos.DIAS]


def _se_siembra(r: lim.Regla, c: Campo, mes: str) -> bool:
    m = int(mes[5:])
    return m in r.meses if r.meses else c.de.siembra.get(m, 0) > 0


def _promedio(pares: Sequence[tuple[float, float]]) -> float:
    return sum(v * kg for v, kg in pares) / sum(kg for _, kg in pares)


def _pierde(r: lim.Regla, c: Campo, dias: Sequence[date], camino: Camino) -> Optional[tuple[float, ...]]:
    """Cuánto rinde de menos contra un año usual: la cifra, lo menos y lo más. ``None`` si alguno de esos días no se sabe."""
    v = en_dias(c.de, dias, camino)
    return None if v is None else lim.contra_lo_usual(r, v, c.de.usual_de(dias))


def _pasa(r: lim.Regla, grados: float) -> bool:
    return lim.estado(grados - r.limite) == "pasa"


def _lo_que_pierden(r: lim.Regla, pasan: Sequence[tuple[Campo, float]], dias: Sequence[date], camino: Camino) -> dict:
    """De lo menos a lo más, en promedio, los lugares que pasan su límite. Con los que no pierden nada en el promedio, «22 de cada 100 kg» perderían la mitad de lo que pierden."""
    pierden = [(_pierde(r, c, dias, camino), kg) for c, kg in pasan]
    return {k: round(_promedio([(p[i], kg) for p, kg in pierden]), 1) + 0.0 for i, k in ((1, "menos"), (2, "mas"))}


def _caso(r: lim.Regla, suyos: Sequence[tuple[Campo, float]], dias: Sequence[date], camino: Camino, todo: float) -> Optional[dict]:
    """``pasa``: de cada 100 kg que llegan a Lima el mes de esa cosecha, cuántos vendrían de esta siembra y de lugares que pasan su límite. En la papa, además, cuánto perderían esos lugares."""
    grados = [en_dias(c.de, dias, camino) for c, _ in suyos]
    if None in grados:
        return None
    pasan = [x for v, x in zip(grados, suyos) if _pasa(r, v)]
    pasa = round(100 * sum(kg for _, kg in pasan) / todo)
    return {"pasa": pasa, **(_lo_que_pierden(r, pasan, dias, camino) if r.cosecha and pasa else {})}


def _siembra(x: Cultivo, mes: str) -> Optional[dict]:
    """``None`` si nadie siembra ese mes, o si su etapa ya pasó y de algún lugar no se leyó ninguna semana: eso ya no se va a saber."""
    r, cosecha = x.regla, siguiente(mes, REGLAS[x.regla.regla])
    suyos = [(c, kg) for c in x.campos if _se_siembra(r, c, mes) and (kg := c.manda.get(int(cosecha[5:]), 0))]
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
    suyas = [_riesgo(r, s["siembra"]) for s in siembras if not s["decidida"] and _se_siembra(r, c, s["siembra"])]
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


def _llueve(x: Cultivo, anos: Mapping[str, Mapping[str, Sequence[float]]], hasta: str) -> dict:
    """Por camino y mes, de cada 100 kg que llegan, cuántos vienen de provincias que ese mes tuvieron al menos una semana de lluvia fuerte. Un mes que ya pasó
    va en ``None``: lo que llovió entonces ya no es un camino. ``usual``: lo mismo, en promedio, de 1991 a 2020."""
    def de(m: int, parte: Callable[[str], float]) -> int:
        return round(100 * sum(c.manda.get(m, 0) * parte(c.de.lugar) for c in x.campos) / x.todo[m])

    def en(camino: Camino, m: int) -> Optional[int]:
        if f"{ANO}-{m:02}" < hasta[:7]:
            return None
        ano = str(next(a for mes, a in reversed(camino) if mes <= m))
        return de(m, lambda lugar: anos[ano][lugar][m - 1] > 0)
    return {"caminos": [[en(camino, m) for m in range(1, 13)] for camino in CAMINOS.values()], "usual": [de(m, lambda lugar: anos["usual"][lugar][m - 1]) for m in range(1, 13)]}


def _lima(x: Cultivo, t: abasto.PorDia, corte: date) -> Optional[dict]:
    """Como ``casos.lima``: de cada 100 kg que entran a Lima en los meses de esas cosechas, entre cuántos y cuántos dejarían de mandar esos lugares en cada camino, y aparte en el tope, si dice más que
    el camino largo."""
    r, todos = x.regla, (*CAMINOS.values(), TOPE)
    siembras = [m for k in range(1, 13) if siguiente(m := f"{ANO}-{k:02}", r.cosecha)[:4] == str(ANO)]
    cosechas = [{"lugar": c.de.lugar, "nombre": c.de.nombre, "cosecha": siguiente(m, r.cosecha), "da": [_entre(_pierde(r, c, _riesgo(r, m), k)) for k in todos]} for c in x.campos for m in siembras if _se_siembra(r, c, m)]
    if not (dice := abasto.arma(abasto.por_mes(t), cosechas, corte)):
        return None
    *da, tope = dice["lima"]["da"]
    return {**dice["lima"], "da": da, **({"tope": {"da": tope, "frase": DEL_TOPE.format(*tope, r.alimento)}} if tope and tope != da[-1] else {})}


def _entre(pierde: Optional[tuple[float, ...]]) -> Optional[dict]:
    return pierde and {"menos": pierde[1], "mas": pierde[2]}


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
    return {"alimento": r.alimento, "regla": r.regla, "riesgo": RIESGO[r.variable].format(f"{r.limite:g}"), "de": "flor" if r.meses else "siembra", "evidencia": "cuenta", "fuente": casos.FUENTE, "estimada": FUENTE,
            "hasta": hasta, "ano": ANO, "caminos": [*CAMINOS], "anos": [*CAMINOS.values()], "piso": PISO, "sobre": [_sobre(calientes, k) for k in CAMINOS.values()], "lugares": lugares,
            "otros": round(100 - sum(c.pesa() for c in x.campos), 1), "siembras": siembras}


def _hasta_hoy(de: casos.Lugar, ultimo: date) -> Optional[casos.Lugar]:
    """El lugar con todo lo que ya pasó hasta ese lunes, leído o no: la semana que le falta va en ``None`` y no se llena con la de otro año. ``None`` si calló."""
    return de._replace(visto={ultimo: None, **de.visto}) if max(de.visto) >= ultimo - CALLA else None


def _cultivo(r: lim.Regla, leido: casos.Leido, antes: casos.Antes, nombres: Mapping[str, str], suyo: Mapping[str, Mapping[int, float]], ultimo: date) -> Cultivo:
    lugares = [lugar for lugar in r.lugares if lugar in suyo and any(leido.semanal.get((r.variable, campos, lugar)) for campos in lim.campos_de(r, lugar))]
    campos = [Campo(de, suyo[lugar]) for lugar in lugares if (de := _hasta_hoy(casos.lugar_de(r, leido, antes, lugar, nombres[lugar]), ultimo))]
    return Cultivo(r, campos, {m: sum(meses.get(m, 0) for lugar, meses in suyo.items() if len(lugar) == 2) for m in range(1, 13)})


def _con_meses(alimento: str, cosecha: Mapping) -> list[dict]:
    """Los años de ese alimento; el que tiene una frase firmada con sus meses la lleva."""
    anos, suyos, firma = cosecha["anos"][alimento], cosecha["meses"], firmas().get("meses")
    if not firma or alimento != suyos["alimento"]:
        return anos
    return [{**a, "meses": {"frase": firma["frase"], "firma": firma["firma"], "da": suyos["da"], "fuente": suyos["fuente"]}} if a["ano"] == suyos["ano"] else a for a in anos]


def _mas(x: Cultivo, t: abasto.PorDia, corte: date, hasta: str, aquel: Mapping) -> dict:
    """La cosecha de aquellos años, y lo que solo trae uno: la papa, cuánto faltaría en Lima; el limón, la lluvia, si está firmada."""
    lima = _lima(x, t, corte) if x.regla.cosecha else None
    llovio, cosecha = aquel["lluvia"], aquel["cosecha"]
    lluvia = {**_llueve(x, llovio["anos"], hasta), "mm": llovio["mm"], "fuente": llovio["fuente"]} if x.regla.alimento == llovio["alimento"] and "lluvia" in firmas() else None
    return {"entonces": {"anos": _con_meses(x.regla.alimento, cosecha), "fuente": cosecha["fuente"]}, **({"lima": lima} if lima else {}), **({"lluvia": lluvia} if lluvia else {})}


def firmas() -> dict[str, dict]:
    """Alimento → ``firma``, quién repitió su calendario, y ``mandan``, lo que mandaba cada lugar ese día de cada 100 kg. ``lluvia`` y ``meses`` se firman aparte."""
    return json.loads(casos.FIRMA.read_text("utf-8")).get("calendario", {})


def le_falta(x: Cultivo, mandan: Mapping[str, float], nombres: Mapping[str, str]) -> str:
    """Por qué ya no es lo que se firmó, o nada. Sin un lugar, porque calló su temperatura o porque cambió su código, todo lo demás cuadra y la cifra sale más baja de lo que es."""
    hoy, antes, hay = sum(c.pesa() for c in x.campos), sum(mandan.values()), {c.de.lugar for c in x.campos}
    if abs(hoy - antes) <= SE_CORRE:
        return ""
    sin = ", ".join(nombres[lugar] for lugar in mandan if lugar not in hay)
    return f"{x.regla.alimento}: los lugares que se miran mandan {hoy:.0f} de cada 100 kg, y se firmó con {antes:.0f}{f' (sin {sin})' if sin else ''}"


def arma(carpeta: Path, corte: date) -> tuple[list[dict], list[str]]:
    """(Una entrada por alimento firmado, por qué no sale cada uno de los que faltan.) Vacías si no hay ninguno, y cuando pasa el año."""
    if not (quien := firmas()):
        return [], []
    x = pantalla.lee(carpeta, corte, diario.FIJOS / diario.INICIO)
    ultimo, *_ = pantalla.al_dia(x, lim.reglas())
    if ultimo.year > ANO:
        return [], []
    x, antes, nombres, aquel, salen, faltan = pantalla.hasta(x, ultimo), casos.lee(), pantalla.nombres_de_provincias(), json.loads(ENTONCES.read_text("utf-8")), [], []
    hasta = (ultimo + casos.DIAS[-1]).isoformat()
    for r in lim.reglas():
        if r.regla in REGLAS and r.alimento in quien:
            t = abasto.por_dia(carpeta, r.alimento)
            suyo = _cultivo(r, x, antes, nombres, manda(t, corte), ultimo)
            if porque := le_falta(suyo, quien[r.alimento]["mandan"], nombres):
                faltan.append(porque)
            else:
                salen.append({**de_una(suyo, hasta), "firma": quien[r.alimento]["firma"], **_mas(suyo, t, corte, hasta, aquel)})
    return salen, faltan


# --- La lluvia y la cosecha de esos años ---------------------------------------------------------------------------------------------------

def cuenta_lluvia(carpeta: Path) -> dict:
    """Semanas de lluvia fuerte por provincia y mes: desde los milímetros con que ``efectos_lluvia`` cuenta los deslizamientos, sea o no raro para la época. Pedir además que fuera rara, como allá, hacía ver lo usual
    más seco de lo que es (Zarumilla la tiene en 27 de 30 febreros). Una semana es del mes de su jueves. ``usual``: en qué parte de los años de 1991 a 2020 hubo al menos una."""
    from . import efectos_lluvia as campo
    from .pronostico_panel import lunes_de

    corte = campo.Corte()
    provincias = campo.provincias(carpeta, "limon", corte.cuales)
    llovio, primera = campo.milimetros(carpeta, corte.fuente, "limon", provincias)
    (mm,) = {*campo.cuanto_dana(carpeta, "limon", corte, provincias).tolist()}
    jueves = [lunes_de(primera + i) + timedelta(days=3) for i in range(len(llovio))]

    def semanas(j: int, ano: int, mes: int) -> int:
        return sum(bool(llovio[i, j] >= mm) for i, d in enumerate(jueves) if (d.year, d.month) == (ano, mes))
    treinta = range(lim.USUAL[0], lim.USUAL[1] + 1)
    anos = {str(a): {lugar: [semanas(j, a, m) for m in range(1, 13)] for j, lugar in enumerate(provincias)} for a in sorted({a for camino in CAMINOS.values() for _, a in camino})}
    usual = {lugar: [round(fmean(semanas(j, a, m) > 0 for a in treinta), 2) for m in range(1, 13)] for j, lugar in enumerate(provincias)}
    return {"alimento": "limon", "mm": round(mm), "fuente": {"institucion": "SENAMHI, PISCOp", "url": "https://doi.org/10.6084/m9.figshare.32411886.v2"}, "anos": {**anos, "usual": usual}}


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
    anos = {a: [v for y in casos.ANOS if (v := _ese_ano(t, a, y))] for a in (suyos[r] for r in REGLAS)}
    return {"fuente": {"institucion": "INEI, con cifras del Ministerio de Agricultura", "url": "https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0172/cap02.htm"}, "anos": anos}


def cuenta_meses(carpeta: Path, alimento: str = "papa", ano: int = 1998) -> dict:
    """Miles de toneladas del país en cada una de las ``PARTES``, ese año (``ese``) y el anterior (``antes``)."""
    with open(carpeta / "cosecha-mes-1996-1999.csv", encoding="utf-8", newline="") as f:
        t = {(int(x["ano"]), int(x["mes"])): float(x["valor"]) for x in csv.DictReader(f) if (x["que"], x["producto"]) == ("miles_t", alimento)}

    def suma(de_ano: int, de: int, a: int) -> float:
        return round(sum(t[de_ano, m] for m in range(de, a + 1)), 1)
    return {"alimento": alimento, "ano": str(ano), "da": [{"de": de, "a": a, "antes": suma(ano - 1, de, a), "ese": suma(ano, de, a)} for de, a in PARTES],
            "fuente": {"institucion": "INEI, informes mensuales de 1998 y 1999, cuadro 1.202", "url": "https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0129/C1-202.htm"}}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    Path(argv[1]).write_text(json.dumps({"lluvia": cuenta_lluvia(Path(argv[0])), "cosecha": {**cuenta_cosecha(Path(argv[0])), "meses": cuenta_meses(Path(argv[0]))}}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
