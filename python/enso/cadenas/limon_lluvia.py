"""Llueve fuerte en la costa de Piura en verano y en setiembre falta limón: los años en que pasó, y cómo va este. La lista ``repeticiones`` del documento.

Cuando de enero a abril caen ``UMBRAL`` milímetros o más en la provincia de Sullana, la cosecha de agosto y setiembre fue menor las seis veces. Es una asociación,
firmada por quien valida (``docs/tablero/cadenas/metodos.md``, sección 5). Cada semana de lluvia cuenta en el mes en que empieza, y en el año si empieza de enero a abril.

Lo que no cambia viene con el código, en ``FIJO``: la lluvia por semana desde noviembre de 2000, la cosecha del país por mes desde enero de 2000, la frase y su firma. La ronda le pone encima lo
que va llegando. Las dos lluvias son la versión rápida de la NASA: la definitiva de un año llega meses después y da otra cifra, de 0,7 a 2,2 veces. Los años los elige la regla; si pasa uno que la frase no nombra, se detiene y lo dice: falta volver a contar.

La **apuesta** se escribió el 1 de enero de 2027, antes de que hubiera un dato de ese año, y aquí queda como programa: ``apuesta`` y, la del precio, ``apuesta_del_precio``.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date, timedelta
from itertools import accumulate
from pathlib import Path
from statistics import fmean, median
from typing import Callable, Iterable, NamedTuple, Optional

from .documento import dias, lunes
from .inflacion import _mes
from .inflacion import carga as carga_ipc
from .refresco import ESCALA, Clave, Dato, Filas, FuenteCambio

FIJO = Path(__file__).resolve().parents[1] / "data" / "cadenas" / "limon-lluvia.json"
#: La lluvia que la ronda ya guarda: la del satélite en los campos de limón. Con la de todos los cultivos salen los mismos seis años.
LLUVIA, LLUEVE, SULLANA = "clima-lluvia-imerg-alimento.csv.gz", "lluvia.total.imerg-limon", "2006"
LLEGA, LLEGADA, LIMA = "siea-ingreso.csv.gz", "ingreso.limon", "lima-mayor"
COSECHA, SERIE, PAIS, CODIGO = "bcrp-limon", "cosecha.limon", "PE", "PN01788AM"
URL = f"https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{CODIGO}/json/2007-1/"
NOMBRE = "Producción agropecuaria (miles de toneladas) - Agrícola - Limón"
#: Desde 2001 ningún año tuvo de 329 a 509 mm: con cualquier raya entre esos dos números salen los mismos años.
UMBRAL, MESES, PRIMERO = 400, (1, 4), 2001
SEMANA, CERCA = timedelta(days=7), 3
#: Lo que se pide para dar por cumplida la apuesta, en %. Cada mes necesita 8 de cada 10 días con dato.
PIDE, PIDE_MES_A_MES, DIAS = -20, -25, 0.8
#: La del precio: S/ 4 o más el kilo de limón sutil en bolsa, al por mayor en Lima, en agosto y setiembre, en soles de noviembre de 2026. Cada mes necesita 15 días con precio.
PRECIO, EN_BOLSA, SOLES_DE, PIDE_SOLES, DIAS_CON_PRECIO = "siea-precio-lima.csv.gz", "precio-mayor.limon.limon-sutil-bolsa", date(2026, 11, 1), 4, 15
PorDia = dict[date, float]
PorMes = dict[tuple[int, int], float]


# --- La cosecha, del Banco Central ------------------------------------------------------------------------------------------

def filas(doc: dict) -> Filas:
    """La respuesta del BCRP, ya revisada. ``publicado``: unos 45 días después de que termina el mes, que es lo que suele tardar. Los últimos meses pueden venir sin dato."""
    nombres = [s["name"] for s in doc["config"]["series"]]
    if nombres != [NOMBRE]:
        raise FuenteCambio(f"el BCRP respondió {nombres} y se pidió la cosecha de limón")
    leidos = [(_mes(p["name"]), p["values"][0]) for p in doc["periods"]]
    meses = {m: float(v) for m, v in leidos if v not in ("n.d.", "")}
    if not meses or [*meses] != [_mas(min(meses), k) for k in range(len(meses))]:
        raise FuenteCambio("a la cosecha de limón del BCRP le falta un mes, o vinieron en desorden")
    return {Clave(SERIE, PAIS, m.isoformat()): Dato(round(v, 3), _mas(m, 2).replace(day=15).isoformat()) for m, v in meses.items()}


def _mas(mes: date, cuantos: int) -> date:
    todos = 12 * mes.year + mes.month - 1 + cuantos
    return date(todos // 12, todos % 12 + 1, 1)


# --- La lluvia, por semana y por mes ----------------------------------------------------------------------------------------

def _lunes_de(anio: int, mes: int) -> list[date]:
    primero, siguiente = date(anio, mes, 1), _mas(date(anio, mes, 1), 1)
    primero += timedelta(days=-primero.weekday() % 7)
    return [primero + k * SEMANA for k in range((siguiente - primero).days // 7 + 1) if primero + k * SEMANA < siguiente]


def de_la_cuenta(anio: int) -> list[date]:
    """Los lunes de enero a abril: 17 o 18."""
    return [x for mes in range(MESES[0], MESES[1] + 1) for x in _lunes_de(anio, mes)]


class Lluvia(NamedTuple):
    """Milímetros de cada semana, por su lunes, y el último lunes que ya se sabe."""

    mm: PorDia
    ultima: date

    def meses(self, anio: int) -> list[Optional[float]]:
        """De noviembre del año anterior a diciembre. Sin dato: el mes que no ha empezado, o al que le falta una semana. El que corre lleva lo que va."""
        return [self._mes(_mas(date(anio - 1, 11, 1), k)) for k in range(14)]

    def _mes(self, mes: date) -> Optional[float]:
        pasaron = [self.mm.get(x) for x in _lunes_de(mes.year, mes.month) if x <= self.ultima]
        return round(sum(pasaron), 1) if pasaron and None not in pasaron else None

    def semanas(self, anio: int) -> list[Optional[float]]:
        """Cuánto va sumando desde enero. Una semana sin dato queda en blanco y las que siguen no la cuentan: es lo menos que pudo llover."""
        son = [self.mm.get(x) for x in de_la_cuenta(anio) if x <= self.ultima]
        return [None if v is None else round(s, 1) for v, s in zip(son, accumulate(v or 0 for v in son))]

    def suma(self, anio: int) -> float:
        return max((v for v in self.semanas(anio) if v is not None), default=0.0)

    def completa(self, anio: int) -> bool:
        return all(x in self.mm and x <= self.ultima for x in de_la_cuenta(anio))


def _secos(x: Lluvia, hasta: int) -> list[int]:
    """Los años enteros que no llegaron a la raya. Uno al que le faltan semanas y no llegó no se sabe qué fue."""
    return [a for a in range(PRIMERO, hasta) if x.completa(a) and x.suma(a) < UMBRAL]


def _lo_mas_seco(x: Lluvia, secos: list[int]) -> list[float]:
    """Lo más que llevaba un año seco en cada semana. A los de 17 semanas, la última les vale también para la 18."""
    largos = [(s := x.semanas(a)) + s[-1:] * (18 - len(s)) for a in secos]
    return [max(cada) for cada in zip(*largos)]


# --- La cosecha contra lo usual ---------------------------------------------------------------------------------------------

def usual(cosecha: PorMes, anio: int, secos: Iterable[int]) -> list[Optional[float]]:
    """De cada mes, el promedio de ese mes en los tres años secos de antes: lo que se sabía entonces. Con los de después, lo que faltó en 2023 pasaba de 14 a 26 % solo porque en 2024 creció la cosecha."""
    cerca = [a for a in secos if a < anio][-CERCA:]
    salen = [[cosecha[a, m] for a in cerca if (a, m) in cosecha] for m in range(1, 13)]
    return [round(fmean(v), 1) if v else None for v in salen]


def _dos_meses(cosecha: PorMes, secos: list[int], anio: int) -> Optional[dict]:
    """Agosto y setiembre juntos de un año seco, contra lo usual sin él mismo."""
    hay, de_siempre = (v[7:9] for v in (_cosechado(cosecha, anio), usual(cosecha, anio, [a for a in secos if a != anio])))
    return None if None in (*hay, *de_siempre) else {"ano": anio, "hay": round(sum(hay), 1), "usual": round(sum(de_siempre), 1)}


def _falto(hay: float, usual: float) -> int:
    return round(100 * (1 - hay / usual))


def _lo_que_dice(anos: list[dict], cosechas: list[dict]) -> list[int]:
    """Los números de la frase de los secos, en su orden: entre cuánto y cuánto faltó en los años de la raya, cuántos secos hay, y en cuáles de ellos faltó tanto y cuánto; una cifra igual va una vez."""
    con_lluvia = [_falto(sum(a["cosecha"][7:9]), sum(a["usual"][7:9])) for a in anos]
    secos = [(x["ano"], f) for x in cosechas if (f := _falto(x["hay"], x["usual"])) >= min(con_lluvia)]
    return [min(con_lluvia), max(con_lluvia), len(cosechas), *(a for a, _ in secos), *dict.fromkeys(f for _, f in secos)]


def _numeros(frase: str) -> list[int]:
    return [int(n) for n in re.findall(r"\d+", frase)]


def _antes(x: Lluvia, fijo: dict, anio: int) -> dict:
    """Noviembre y diciembre de antes, contra los de todos los años desde 2000. La frase sale solo mientras es cierta: el año que viene, lo más alto será lo de este."""
    firmado, temporada = fijo["antes"], lambda a: sum(v or 0 for v in x.meses(a + 1)[:2])
    mayor = max([firmado["mayor"], *(round(temporada(a)) for a in range(firmado["hasta"] + 1, anio - 1))])
    desde, raya = _numeros(firmado["frase"])
    return {"desde": desde, "mayor": mayor, "frase": firmado["frase"] if mayor <= raya < temporada(anio - 1) else None}


def _con_cosecha(fijo: dict, secos: list[int]) -> list[int]:
    """Los secos de la cosecha. 2000 no está entre los de la lluvia porque la de la NASA empieza en junio; PISCO le da 52 mm de enero a abril, y 201 o más a los seis de la raya."""
    return [*fijo["secosSinNasa"], *secos]


def _los_secos(x: Lluvia, fijo: dict, cosecha: PorMes, secos: list[int], anos: list[dict]) -> dict:
    """``frase``: lo firmado de ellos. El BCRP corrige meses: si ya no son esos años, no va."""
    todos = _con_cosecha(fijo, secos)
    cosechas = [c for a in todos if (c := _dos_meses(cosecha, todos, a))]
    dice = _lo_que_dice(anos, cosechas) == _numeros(fijo["fraseSecos"])
    return {"anos": len(secos), "semanas": _lo_mas_seco(x, secos), "cosechas": cosechas, "frase": fijo["fraseSecos"] if dice else None}


def _cosechado(cosecha: PorMes, anio: int) -> list[Optional[float]]:
    return [None if (v := cosecha.get((anio, m))) is None else round(v, 1) for m in range(1, 13)]


# --- La apuesta ---------------------------------------------------------------------------------------------------------------

def _al_dia(llega: PorDia, anio: int, meses: Iterable[int]) -> Optional[float]:
    """Toneladas por día de esos meses. Con menos de 8 de cada 10 días no se dice."""
    de_cada = [[v for d, v in llega.items() if (d.year, d.month) == (anio, m)] for m in meses]
    todos = [(_mas(date(anio, m, 1), 1) - date(anio, m, 1)).days for m in meses]
    return fmean(v for suyos in de_cada for v in suyos) if all(len(s) >= DIAS * n for s, n in zip(de_cada, todos)) else None


def _contra(valor: Optional[float], base: Optional[float]) -> Optional[float]:
    return None if valor is None or not base else 100 * (valor / base - 1)


def _resultado(sale: Optional[float], pide: int, **mas: list[int]) -> Optional[dict]:
    """Se juzga la cifra que se muestra, con una décima: nadie puede leer «20 % menos» y al lado «no llegó a 20»."""
    return None if sale is None else {"pide": pide, "sale": round(sale, 1), "cumple": round(sale, 1) <= pide, **mas}


def _mes_contra_antes(llega: PorDia, anio: int, mes: int, previos: list[int]) -> Optional[float]:
    antes = [v for a in previos if (v := _al_dia(llega, a, (mes,))) is not None]
    return _contra(_al_dia(llega, anio, (mes,)), fmean(antes) if antes else None)


def _mes_a_mes(llega: PorDia, anio: int, secos: list[int]) -> Optional[dict]:
    """Los dos meses seguidos, de mayo a agosto, que peor fueron contra esos mismos meses de los tres años secos de antes."""
    previos = [a for a in secos if a < anio][-CERCA:]
    cae = [_mes_contra_antes(llega, anio, m, previos) for m in range(5, 9)]
    pares = [(fmean(dos), m) for m, dos in enumerate(zip(cae, cae[1:]), 5) if None not in dos]
    peor, mes = min(pares, default=(None, 0))
    return _resultado(peor, PIDE_MES_A_MES, meses=[mes, mes + 1])


def apuesta(llega: PorDia, anio: int, secos: list[int], corte: date) -> dict:
    """``primera``: en agosto y setiembre llega a Lima por día 20 % menos limón, o más, que de mayo a julio. Se sabe en octubre.

    ``segunda``: dos meses seguidos, de mayo a agosto, con 25 % menos que esos mismos meses de los tres años secos de antes. Se sabe en setiembre. Va aparte porque a Sullana ya le
    habían caído 590 mm antes de enero, lo que no pasó en ningún año desde 2000: si el limón falta antes, mayo a julio ya no sirven de comparación. Setiembre y octubre no
    entran: esa falta ya la mira la primera, y serían dos oportunidades más de acertar por suerte. Si solo se cumple esta, el limón faltó antes de lo que dice la frase, y no
    cuenta como la quinta vez. No va a la pantalla."""
    return {"primera": _resultado(_contra(_al_dia(llega, anio, (8, 9)), _al_dia(llega, anio, (5, 6, 7))), PIDE) if corte >= date(anio, 9, 30) else None,
            "segunda": _mes_a_mes(llega, anio, secos) if corte >= date(anio, 8, 31) else None}


def apuesta_del_precio(reales: PorDia, anio: int, corte: date) -> Optional[dict]:
    """En agosto y setiembre el kilo cuesta en promedio ``PIDE_SOLES`` o más. En 2012, 2017 y 2023 costó de 5 a 11; en los otros diez años con precio, 3,56 o menos. No es una
    prueba nueva del vínculo: la lluvia, la cosecha, lo que llega y el precio son los mismos pocos años vistos cuatro veces. ``reales``: ya en soles de noviembre de 2026."""
    meses = [[v for d, v in reales.items() if (d.year, d.month) == (anio, m)] for m in (8, 9)]
    if corte < date(anio, 9, 30) or min(map(len, meses)) < DIAS_CON_PRECIO:
        return None
    sale = round(fmean(v for mes in meses for v in mes), 2)
    return {"pide": PIDE_SOLES, "sale": sale, "cumple": sale >= PIDE_SOLES}


def _reales(carpeta: Path, corte: date) -> PorDia:
    precio = {d: v for d, v in _leida(carpeta / PRECIO, EN_BOLSA, LIMA).items() if d <= corte}
    ipc = carga_ipc(carpeta) if precio else None
    return {d: ipc.lleva(v, d, SOLES_DE) for d, v in precio.items()} if ipc else {}


def _lo_que_costo(fijo: dict, anio: int) -> Optional[dict]:
    """Cuánto costó en agosto y setiembre de cada año, con su frase firmada. Cuando se cierra un año que no está ahí, se calla hasta que alguien lo vuelva a contar."""
    firmado = fijo["precio"]
    return {k: v for k, v in firmado.items() if k != "hasta"} | {"pide": PIDE_SOLES} if firmado["hasta"] == anio - 1 else None


# --- Lo que sale --------------------------------------------------------------------------------------------------------------

def _seguidas(x: dict) -> PorDia:
    return {date.fromisoformat(x["desde"]) + k * SEMANA: v for k, v in enumerate(x["mm"])}


def _leida(ruta: Path, serie: str, lugar: str) -> PorDia:
    """Lo de la rama. Si esa fuente nunca respondió vale lo que viene con el código, con su fecha."""
    return dias(ruta, [serie], lugar)[serie] if ruta.exists() else {}


def _lluvia(carpeta: Path, fijo: dict, corte: date) -> Lluvia:
    todas = _seguidas(fijo["lluvia"]) | _leida(carpeta / LLUVIA, LLUEVE, SULLANA)
    sabidas = {d: v for d, v in todas.items() if d + SEMANA <= corte + timedelta(days=1)}
    return Lluvia(sabidas, max(sabidas))


def _misma_escala(firmada: PorDia, llega: PorDia) -> None:
    """El BCRP corrige meses sueltos. Si la mitad se movió, es otra serie u otra unidad: los años de la frase se contaron con la de antes."""
    veces = median([llega[m] / firmada[m] for m in {*firmada} & {*llega}] or [1.0])
    if not 1 / ESCALA <= veces <= ESCALA:
        raise FuenteCambio(f"la cosecha de limón del BCRP vino multiplicada por {veces:.3g} en los meses que ya se tenían")


def _seguidos(x: dict) -> PorDia:
    """Un valor por mes. Hasta 2006 son los informes mensuales del INEI, con una décima; desde 2007, la serie del BCRP. En 2007, donde están los dos, se separan 2,2 % o menos."""
    return {_mas(date.fromisoformat(x["desde"]), k): v for k, v in enumerate(x["miles"])}


def _cosecha(carpeta: Path, fijo: dict) -> PorMes:
    firmada, llega = _seguidos(fijo["cosecha"]), _leida(carpeta / f"{COSECHA}.csv.gz", SERIE, PAIS)
    _misma_escala(firmada, llega)
    return {(m.year, m.month): v for m, v in {**firmada, **llega}.items()}


def _nombra(frase: str, anos: list[int]) -> None:
    """La frase firmada termina con sus años. Si la lluvia trae otro, lo firmado ya no dice lo que pasó."""
    if [int(a) for a in re.findall(r"\b(?:19|20)\d\d\b", frase.rpartition(":")[2])] != anos:
        raise ValueError(f"los años con {UMBRAL} mm o más son {anos} y la frase firmada no los nombra: falta volver a contar")


def _del_anio(x: Lluvia, cosecha: PorMes, secos: list[int], anio: int) -> dict:
    return {"lluvia": x.meses(anio), "semanas": x.semanas(anio), "cosecha": _cosechado(cosecha, anio), "usual": usual(cosecha, anio, secos)}


def _apuestas(carpeta: Path, anio: int, secos: list[int], corte: date) -> dict:
    llega = {d: v for d, v in _leida(carpeta / LLEGA, LLEGADA, LIMA).items() if d <= corte}
    return {**apuesta(llega, anio, secos, corte), "precio": apuesta_del_precio(_reales(carpeta, corte), anio, corte)}


def _ahora(x: Lluvia, fijo: dict, cosecha: PorMes, secos: list[int], anio: int, apuestas: Callable[[], dict]) -> dict:
    return {"ano": anio, "antes": _antes(x, fijo, anio), **_del_anio(x, cosecha, secos, anio), "suma": x.suma(anio), "completa": x.completa(anio), "hasta": (x.ultima + timedelta(days=6)).isoformat(),
            "apuesta": apuestas() if x.suma(anio) >= UMBRAL else None}


def arma(carpeta: Path, corte: date, ruta: Path = FIJO) -> dict:
    """``corte``: el último día con datos completos. El año que corre va en ``ahora`` hasta que termina, haya pasado la raya o no."""
    fijo, anio = json.loads(ruta.read_text(encoding="utf-8")), (corte + timedelta(days=1)).year
    x, cosecha = _lluvia(carpeta, fijo, corte), _cosecha(carpeta, fijo)
    secos, mojados = _secos(x, anio), [a for a in range(PRIMERO, anio) if x.suma(a) >= UMBRAL]
    _nombra(fijo["frase"], mojados)
    anos = [{"ano": a, **_del_anio(x, cosecha, _con_cosecha(fijo, secos), a)} for a in mojados]
    return {"repeticiones": [{
        "id": "limon-lluvia", "alimento": "limon", "evidencia": "asociacion", **{k: fijo[k] for k in ("firma", "frase", "hecha", "fuenteLluvia", "fuenteCosecha")},
        "lugar": SULLANA, "nombre": "Sullana", "zona": "Piura", "umbral": UMBRAL, "desde": PRIMERO, "mesesDeLluvia": [*MESES], "anos": anos,
        "secos": _los_secos(x, fijo, cosecha, secos, anos), "ahora": _ahora(x, fijo, cosecha, secos, anio, lambda: _apuestas(carpeta, anio, secos, corte)),
        "precio": _lo_que_costo(fijo, anio)}]}
