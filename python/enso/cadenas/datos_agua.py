"""El agua guardada, la que corre y la que se reparte en Arequipa y en Piura, día por día, según quien opera cada sistema.

* **Arequipa**, AUTODEMA (Proyecto Especial Majes Siguas): ocho represas, la primera desde 1986, el río Chili, lo que recibe Majes y la lluvia junto a cada represa. Los números de cada
  estructura y de cada lectura son los de su sistema (``tablero/ext_autodema.py``).
* **Piura**, PECHP (Proyecto Especial Chira Piura), desde febrero de 2016: la represa de Poechos, los ríos y los canales. Su informe se lee con ``tablero/ext_pechp.py``, que ya sabe qué no puede ser.

Un hueco no se escribe. Lo que se quita, y por qué:

* **Un día que salta solo** y al día siguiente vuelve: una cifra mal escrita. El 30 de septiembre de 2026 las de Bamputañe y Chalhuanca están cambiadas entre sí. En Poechos se queda
  si el mismo informe dice que ese día cambió eso: el 7 de diciembre de 2026 soltó 68 hm³ y el 8 recuperó 52.
* **El mismo volumen más de 60 días seguidos,** si no es cero: nadie lo midió (Chalhuanca, de marzo a septiembre de 2011).
* **El año en que llovió casi todos los días del invierno.** De 2005 a 2007 la columna de lluvia de Condoroma trae otra cosa: entre 2 y 7 mm cada día del año, como su evaporación.
* **El río Chili no es una casilla, es la suma de tres** (central, compuerta y aliviadero). La de la central dice cero 22 días en que el agua salió por la compuerta.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from itertools import groupby
from typing import Callable, Iterable, Iterator, Mapping, NamedTuple

from ..tablero import ext_pechp
from ..tablero.ext_base import FuenteCaida
from .datos_base import Fila
from .refresco import FuenteCambio

UN_DIA = timedelta(days=1)
PorDia = dict[date, float]

# --- Lo que no puede ser ------------------------------------------------------------------------------------------------------

#: Un salto de ida y vuelta se quita si pasa de esta parte de lo más que tuvo la represa. Las crecidas de verdad no vuelven al día siguiente.
SALTO = 0.04
#: Hasta cuántos días puede estar el vecino con el que se compara.
CERCA = timedelta(days=3)
#: Con el mismo volumen más días que estos, nadie lo midió. El Frayle sí estuvo vacío 109 días de 2001, y eso es un cero. Condoroma, llena, 54 días de 2000.
CONGELADO = 60
ISLA = timedelta(days=30)
#: Milímetros en un día. Las tres cifras mayores (102, 86,1 y 65) salen de un día en que las represas vecinas no pasaron de 18: les falta la coma.
LLUVIA_TOPE = 60
#: En la sierra de Arequipa llueve menos de uno de cada cinco días de junio a agosto.
INVIERNO, INVIERNO_LLUEVE = (6, 7, 8), 0.5


def _salta(antes: float, este: float, sigue: float, piso: float) -> bool:
    """Si entre los vecinos hay la mitad o menos que hasta este, los dos quedan del mismo lado: fue y volvió."""
    return min(abs(este - antes), abs(este - sigue)) > max(piso, 2 * abs(antes - sigue))


def sin_saltos(dias: PorDia, piso: float) -> PorDia:
    """Sin los días que se apartan más de ``piso`` de los dos vecinos mientras los vecinos se parecen entre sí."""
    orden = sorted(dias)
    malos = {d for a, d, s in zip(orden, orden[1:], orden[2:]) if s - a <= CERCA and _salta(dias[a], dias[d], dias[s], piso)}
    return {d: v for d, v in dias.items() if d not in malos}


def sin_congelados(dias: PorDia) -> PorDia:
    """De una racha larga queda el primer día, el único que se sabe que alguien miró."""
    quedan: PorDia = {}
    for valor, racha in groupby(sorted(dias.items()), key=lambda x: x[1]):
        suyos = [d for d, _ in racha]
        quedan |= dict.fromkeys(suyos[:1] if valor and len(suyos) > CONGELADO else suyos, valor)
    return quedan


def sin_islas(dias: PorDia) -> PorDia:
    """Sin el día que no tiene otro a menos de un mes: una fecha mal escrita. La lluvia de tres represas trae un solo día de 2001 o 2002 y sigue recién en 2009."""
    orden = sorted(dias)
    return {d: dias[d] for a, d, s in zip([date.min, *orden], orden, [*orden[1:], date.max]) if min(d - a, s - d) <= ISLA}


def volumen(dias: PorDia, ciertos: Iterable[date] = ()) -> PorDia:
    """``ciertos``: los días que se quedan aunque salten, porque otra cifra los confirma."""
    return sin_congelados(sin_saltos(sin_islas(dias), SALTO * max(dias.values(), default=0)) | {d: dias[d] for d in ciertos})


def _llueve_en_invierno(dias: PorDia, anio: int) -> bool:
    suyos = [v > 0 for d, v in dias.items() if d.year == anio and d.month in INVIERNO]
    return bool(suyos) and sum(suyos) > INVIERNO_LLUEVE * len(suyos)


def lluvia(dias: PorDia) -> PorDia:
    malos = {anio for anio in {d.year for d in dias} if _llueve_en_invierno(dias, anio)}
    return {d: v for d, v in sin_islas(dias).items() if d.year not in malos and v <= LLUVIA_TOPE}


# --- Arequipa -----------------------------------------------------------------------------------------------------------------

class Medida(NamedTuple):
    """``casillas``: (estructura, lectura) en su sistema; si son varias, se suman y el día vale solo con todas. ``sabe``: a cuántos días se publica."""
    serie: str
    casillas: tuple[tuple[int, int], ...]
    unidad: str
    entre: float
    limpia: Callable[[PorDia], PorDia]
    sabe: int


def _represa(nombre: str, estructura: int, lectura: int) -> Medida:
    """Viene en metros cúbicos aunque diga «Hm3»."""
    return Medida(f"embalse.{nombre}", ((estructura, lectura),), "Hm3", 1e6, volumen, 1)


def _caudal(serie: str, *casillas: tuple[int, int]) -> Medida:
    """El promedio de un día se publica cuando ese día terminó."""
    return Medida(serie, casillas, "m3/s", 1, sin_islas, 2)


def _pluviometro(nombre: str, estructura: int, lectura: int) -> Medida:
    return Medida(f"lluvia-represa.{nombre}", ((estructura, lectura),), "mm", 1, lluvia, 2)


AREQUIPA = (
    _represa("condoroma", 1, 47), _represa("el-pane", 4, 50), _represa("dique-los-espanoles", 5, 53), _represa("pillones", 6, 56),
    _represa("el-frayle", 7, 59), _represa("aguada-blanca", 8, 62), _represa("bamputane", 12, 68), _represa("chalhuanca", 13, 71),
    _caudal("rio.chili", (8, 12), (8, 13), (8, 22)), _caudal("entra.condoroma", (1, 1)), _caudal("riego.majes", (3, 9)), _caudal("riego.santa-rita", (16, 37)),
    _pluviometro("condoroma", 1, 79), _pluviometro("tuti", 2, 83), _pluviometro("el-pane", 4, 87), _pluviometro("dique-los-espanoles", 5, 91),
    _pluviometro("el-frayle", 7, 99), _pluviometro("aguada-blanca", 8, 103), _pluviometro("bamputane", 12, 115),
)
#: Pillones y Chalhuanca también miden lluvia, pero entre 2021 y 2024 marcan un tercio de lo suyo frente a las vecinas: no salen.

Casillas = dict[tuple[int, int], PorDia]


def lecturas(reportes: Iterable[dict]) -> Casillas:
    """Junta los reportes de la AUTODEMA (``reporte`` de su API, uno por cuenca y periodo). Lo que su sistema trae vacío no es una lectura."""
    unidades = {c: m.unidad for m in AREQUIPA for c in m.casillas}
    salen: Casillas = defaultdict(dict)
    for d in (d for r in reportes for d in r["detalles"] or [] if d["lectura"] is not None):
        casilla = d["estructura"], d["tipolectura"]
        if unidades.get(casilla, d["medida_unidad"]) != d["medida_unidad"]:
            raise FuenteCambio(f"la AUTODEMA cambió la unidad de {casilla}: dice {d['medida_unidad']} y era {unidades[casilla]}")
        salen[casilla][date.fromisoformat(d["fecha"])] = float(d["lectura"])
    return dict(salen)


def _junta(m: Medida, leidas: Casillas) -> PorDia:
    if faltan := [c for c in m.casillas if c not in leidas]:
        raise FuenteCambio(f"la AUTODEMA ya no trae {faltan}, de donde sale {m.serie}")
    partes = [leidas[c] for c in m.casillas]
    return {d: sum(p[d] for p in partes) / m.entre for d in set.intersection(*map(set, partes))}


def arequipa(leidas: Casillas) -> Iterator[Fila]:
    for m in AREQUIPA:
        for dia, v in sorted(m.limpia(_junta(m, leidas)).items()):
            yield Fila(m.serie, "04", dia, round(v, 3), dia + UN_DIA * m.sabe)


# --- Piura --------------------------------------------------------------------------------------------------------------------

#: Lo que se reparte de Poechos y de las presas de abajo: (cuenca, estación) como las escribe el informe → cómo se llama aquí.
#: El canal de Derivación (Daniel Escobar) se mide tres veces: a la salida, en el kilómetro 29,9 y al llegar a Curumuy. Cuando lo cierran, la salida queda en blanco y las
#: otras dos siguen: en 36 de los 37 días de 2016 a 2026 en que pasó, el kilómetro 29,9 no llevó más de 2,5 m³/s. El otro, 20. Para saber si hay riego se mira ahí.
CANALES = {("SALIDA DE RESERVORIO", "C. MIGUEL CHECA"): "miguel-checa", ("SALIDA DE RESERVORIO", "C. DERIVACIÓN"): "derivacion",
           ("PUNTOS DE CONTROL CD", "CHECK(KM 29+900)"): "derivacion-km29", ("PUNTOS DE CONTROL CD", "CURUMUY"): "derivacion-curumuy",
           ("PRESA SULLANA", "CANAL NORTE"): "canal-norte", ("PRESA EJIDOS", "CANAL PRINCIPAL"): "bajo-piura"}
RIOS = {"PECHP-SANCHEZ-CERRO": "piura-sanchez-cerro", "PECHP-TAMBOGRANDE": "piura-tambogrande", "PECHP-NACARA": "piura-nacara", "PECHP-SULLANA": "chira-sullana",
        "PECHP-ARDILLA": "chira-ardilla", "PECHP-EL-CIRUELO": "chira-el-ciruelo", "PECHP-MACARA": "macara", "PECHP-PARAJE-GRANDE": "quiroz"}


class DelInforme(NamedTuple):
    """``dia``: de qué día habla la casilla. El volumen es de las siete de esa mañana; el promedio y el máximo, de las veinticuatro horas de antes."""
    serie: str
    clave: ext_pechp.Clave
    unidad: str
    columna: str
    dia: timedelta


def _del_rio(clave: ext_pechp.Clave, nombre: str) -> tuple[DelInforme, DelInforme]:
    return DelInforme(f"rio.{nombre}", clave, "m3/s", "PROMEDIO24H", -UN_DIA), DelInforme(f"rio-maximo.{nombre}", clave, "m3/s", "MAXIMO24H", -UN_DIA)


ENTRA = DelInforme("entra.poechos", ext_pechp.ENTRADA, "m3/s", "PROMEDIO24H", -UN_DIA)
PIURA = (DelInforme("embalse.poechos", ext_pechp.VOLUMEN, "mmc", "CAUDAL07H", timedelta(0)), ENTRA,
         *(m for clave, punto in ext_pechp.RIOS.items() for m in _del_rio(clave, RIOS[punto.codigo])),
         *(DelInforme(f"riego.{nombre}", clave, "m3/s", "PROMEDIO24H", -UN_DIA) for clave, nombre in CANALES.items()))


def _casilla(filas: Mapping[ext_pechp.Clave, dict], clave: ext_pechp.Clave, columna: str, unidad: str) -> float | None:
    """``None`` si está vacía, si la fila no vino o si no puede ser. Vacía no es cero: el informe deja igual el río seco y el que nadie midió."""
    if (fila := filas.get(clave)) is None:
        return None
    if fila["UNIDAD_MEDIDA"].strip() != unidad:
        raise FuenteCambio(f"el informe del PECHP cambió la unidad de {clave[1]}: dice {fila['UNIDAD_MEDIDA']} y era {unidad}")
    v = ext_pechp._valor(fila[columna])
    return v if v is not None and 0 <= v <= ext_pechp.TOPE[unidad] else None


def _cuadra(filas: Mapping[ext_pechp.Clave, dict]) -> bool:
    """Lo que entró a Poechos menos lo que salió es lo que cambió su volumen. Sin los tres datos no se puede saber, y no se dice que no."""
    entra, sale, cambio = (ext_pechp._valor(filas[c]["PROMEDIO24H"]) if c in filas else None for c in (ext_pechp.ENTRADA, ext_pechp.SALE, ext_pechp.CAMBIO))
    return None in (entra, sale, cambio) or abs((entra - sale) * ext_pechp.HM3_POR_M3S - cambio) <= ext_pechp.DESCUADRE


#: Lo que el operador dice que cambió el volumen de Poechos desde la mañana anterior, en hm³. No se publica: sirve para saber si un salto ocurrió.
CAMBIA = "cambia.poechos"


def _cambio(filas: Mapping[ext_pechp.Clave, dict], dia: date) -> dict[str, tuple[date, float]]:
    v = ext_pechp._valor(filas[ext_pechp.CAMBIO]["PROMEDIO24H"]) if ext_pechp.CAMBIO in filas else None
    return {} if v is None else {CAMBIA: (dia, v)}


def que_cuadran(dias: PorDia, cambios: PorDia) -> set[date]:
    """Los días en que el volumen se movió lo que el operador dice. De los nueve saltos de Poechos de 2016 a 2026, siete; en los otros dos se movió 48 y 100 y él dice 3 y 2."""
    return {d for d, c in cambios.items() if {d, d - UN_DIA} <= dias.keys() and abs(dias[d] - dias[d - UN_DIA] - c) <= ext_pechp.DESCUADRE}


REDONDEO = 1.05


def _al_reves(vale: Mapping[DelInforme, float | None]) -> Iterator[DelInforme]:
    """El promedio y el máximo de un río el día en que el promedio es mayor: uno de los dos está mal escrito, y no se sabe cuál. Unas décimas son redondeo."""
    for promedio, maximo in (_del_rio(clave, RIOS[punto.codigo]) for clave, punto in ext_pechp.RIOS.items()):
        if None not in (vale[promedio], vale[maximo]) and vale[promedio] > REDONDEO * vale[maximo]:
            yield from (promedio, maximo)


#: m³/s que no caben en cada canal. Lo más que llevaron de verdad fue 20,6, 68, 57,3, 50,7 y 27,6.
NO_CABE = {"riego.miguel-checa": 30, "riego.derivacion": 100, "riego.derivacion-km29": 100, "riego.derivacion-curumuy": 100, "riego.canal-norte": 40}


def _corridos(vale: Mapping[DelInforme, float | None]) -> list[DelInforme]:
    """Todos los canales del informe en que uno trae más agua de la que le cabe: el 1 y el 4 de marzo de 2024 las filas vinieron corridas, y el canal norte decía lo del río Chira."""
    canales = [m for m in vale if m.serie.startswith("riego.")]
    return canales if any((vale[m] or 0) > NO_CABE.get(m.serie, float("inf")) for m in canales) else []


Informe = tuple[date, dict[str, tuple[date, float]]]


def informe(cuerpo: bytes, pedido: date) -> Informe:
    """(el día del informe, serie → (de qué día habla, cuánto))."""
    filas = ext_pechp._filas(cuerpo)
    if (dia := ext_pechp._fecha(filas)) != pedido:
        raise FuenteCaida("dio el informe de otro día", f"{dia} en vez de {pedido}")
    vale = {m: _casilla(filas, m.clave, m.columna, m.unidad) for m in PIURA}
    vale |= dict.fromkeys([*_al_reves(vale), *_corridos(vale), *([] if _cuadra(filas) else [ENTRA])])
    return dia, {m.serie: (dia + m.dia, v) for m, v in vale.items() if v is not None} | _cambio(filas, dia)


def _volumen_de_poechos(dias: PorDia, cambios: PorDia) -> PorDia:
    return volumen(dias, que_cuadran(dias, cambios))


def piura(informes: Iterable[Informe]) -> Iterator[Fila]:
    """``publicado`` es el día que sigue al del informe: el del 30 de diciembre de 2026 era el último que se podía leer el 1 de enero en la madrugada."""
    series: dict[str, dict[date, tuple[float, date]]] = defaultdict(dict)
    for dia, dice in informes:
        for serie, (de, v) in dice.items():
            series[serie][de] = v, dia + UN_DIA
    cambios = {d: v for d, (v, _) in series.pop(CAMBIA, {}).items()}
    for serie, dias in sorted(series.items()):
        quedan = _volumen_de_poechos({d: v for d, (v, _) in dias.items()}, cambios) if serie.startswith("embalse.") else dias
        for d in sorted(quedan):
            yield Fila(serie, "20", d, dias[d][0], dias[d][1])
