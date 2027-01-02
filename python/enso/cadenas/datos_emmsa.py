"""Precios y toneladas del mercado mayorista de Lima según su operador, EMMSA, todos los días desde octubre de 2005: trece años más de los que da el SIEA.

* **Son dos mercados.** Hasta octubre de 2012 es el de La Parada; desde entonces, el de Santa Anita. Una comparación que cruza esa fecha compara dos lugares.
* **El precio es otra encuesta** que la del SIEA (se aparta 10 % en papa, 19 % en cebolla y 37 % en limón): cada una sirve contra su propio pasado. Las toneladas sí son las mismas.
* **Cada variedad va con su código y su nombre.** Si a un código le cambian el nombre, no se adivina: es un error.

**Su sistema se escribe encima.** Cuando corrigen el mínimo o el máximo de un día, el cambio cae también en ese mismo día de los meses anteriores del año. El 30 de diciembre de 2026 el limón costó 7,14 y
desde entonces la consulta da 7,14 para los días 30 de abril a noviembre. El último mes de cada año es el que dice la verdad. Las toneladas no lo tienen. De los precios se quita:

* **El año en que eso pasó a cada rato**: 2015 y 2016. No se puede saber qué decía cada día, y el año entero no sale. ``mezcla`` lo mide en cualquier año, sin decirle en cuál buscar.
* **En los demás años, el precio pisado**: el que se aparta de los días de al lado y trae el mínimo o el máximo de ese mismo día de un mes posterior. El 15 de marzo de 2017 el limón sale a 2,31 con el
  máximo de julio; la prensa de esa semana dio 1,25, que es lo que costó la víspera.
* Un precio que en un día se duplica o se parte en dos y al siguiente vuelve.
* El día en que se repitieron casi todos los de la víspera (Navidad y Año Nuevo). Los domingos se mide menos: en 2017 y 2018, ocho de cada diez precios del domingo son los del sábado. Salen, porque son los
  que dice la fuente.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from math import log
from statistics import fmean, median
from typing import Iterable, Iterator, Mapping, NamedTuple

from .datos_agua import PorDia, sin_saltos
from .datos_base import LIMA_MAYOR, Fila
from .refresco import FuenteCambio

UN_DIA = timedelta(days=1)
#: Código de producto y de variedad → (alimento, variedad, cómo la escribe EMMSA). Las que entran casi todos los días desde 2013. De fruta solo limón y maracuyá: la demás se vende en otro mercado.
VARIEDADES: dict[tuple[str, str], tuple[str, str, str]] = {
    ("38", "02"): ("papa", "blanca", "PAPA BLANCA/VALLE/OTROS"), ("38", "03"): ("papa", "color", "PAPA COLOR/VALLE/OTROS"), ("38", "11"): ("papa", "yungay", "PAPA YUNGAY"),
    ("38", "17"): ("papa", "canchan", "PAPA CANCHAN"), ("38", "01"): ("papa", "amarilla", "PAPA AMARILLA"), ("38", "13"): ("papa", "unica", "PAPA UNICA"),
    ("38", "04"): ("papa", "huayro", "PAPA HUAYRO (ROJO-MORO-NEGRO)RUNT/MARH/U"), ("38", "09"): ("papa", "peruanita", "PAPA PERUANITA (INJERTO)"), ("38", "10"): ("papa", "perricholi", "PAPA PERRICHOLI"),
    ("14", "02"): ("cebolla", "roja", "CEBOLLA CABEZA ROJA/MAJ/TAMB/LOC/CAM/MIL"), ("14", "01"): ("cebolla", "blanca", "CEBOLLA CABEZA BLANCA NACIONAL"),
    ("14", "03"): ("cebolla-china", "criolla", "CEBOLLA CHINA (CRIOLLA/SERRANA)"),
    ("30", "02"): ("limon", "bolsa", "LIMON CITRICO BOLSA"), ("30", "01"): ("limon", "cajon", "LIMON CITRICO CAJON"),
    ("48", "06"): ("tomate", "katia", "TOMATE KATIA"), ("53", "01"): ("zanahoria", "criolla", "ZANAHORIA (CRIOLLA/SERRANA)"),
    ("18", "04"): ("choclo", "serrano", "CHOCLO SERRANO TIPO CUZCO"), ("12", "01"): ("camote", "amarillo", "CAMOTE AMARILLO/LEGIT/JHONATAN/2001/FUTU"),
    ("12", "03"): ("camote", "morado", "CAMOTE MORADO/LEG/MILA/MEJ/PEPIN/PARAMON"), ("02", "09"): ("aji-fresco", "rocoto", "AJI ROCOTO (COSTA/SIERRA/SELVA)"),
    ("02", "02"): ("aji-fresco", "escabeche", "AJI ESCABECHE FRESCO/ZANAHOR/LISO"), ("52", "01"): ("yuca", "amarilla", "YUCA AMARILLA/LEGITIMO (COSTA/SELVA)"),
    ("07", "01"): ("arveja-verde", "americana", "ARVEJA VERDE AMER/MEJ/(CRIOLLA/SERRANA)"), ("07", "04"): ("arveja-verde", "blanca-serrana", "ARVEJA VERDE BLANCA SERRANA"),
    ("28", "01"): ("lechuga", "americana", "LECHUGA AMERICANA (CRIOLLA/SERRANA)"), ("03", "02"): ("ajo", "criollo", "AJO CRIOLLO O NAPURI"),
    ("54", "03"): ("zapallo", "macre", "ZAPALLO MACRE(COSTA/SIERRA/SELVA)"), ("31", "11"): ("maiz-seco", "morado", "MAIZ MORADO FRESC/MOJAD/SARASO/SECO"),
    ("74", "01"): ("maracuya", "costa", "MARACUYA (COSTA)"), ("35", "01"): ("olluco", "largo", "OLLUCO LARGO (SIN LAVAR/LAVADO)"), ("40", "01"): ("pepinillo", "pepinillo", "PEPINILLO"),
    ("21", "01"): ("espinaca", "criolla", "ESPINACA (CRIOLLA/SERRANA)"), ("50", "01"): ("vainita", "americana", "VAINITA AMERICANA/SEDA/PITO/CORRIENT/MAD"),
    ("24", "05"): ("haba-grano-verde", "serrana", "HABA VERDE SERRANA"), ("42", "01"): ("pimiento-fresco", "morron", "PIMIENTO MORRON/INJERTO/RANGER"), ("06", "01"): ("apio", "apio", "APIO"),
    ("17", "01"): ("culantro", "criollo", "CULANTRO (CRIOLLO/SERRANO)"), ("16", "01"): ("coliflor", "criolla", "COLIFLOR (CRIOLLA/SERRANA)"),
    ("09", "01"): ("beterraga", "criolla", "BETARRAGA (CRIOLLA/SERRANA)"), ("15", "02"): ("col", "corazon", "COL CORAZON/NENE/(CRIOLLA/SERRANA)"), ("26", "18"): ("brocoli", "brocoli", "BROCOLI"),
}
#: Las que entran poco: solo cuentan para la suma de su alimento, que con ellas es la del SIEA. Sin el ajo morado, la del ajo saldría 30 % corta.
MENORES: dict[tuple[str, str], tuple[str, str]] = {
    ("02", "03"): ("aji-fresco", "AJI MIRASOL FRESCO"), ("02", "05"): ("aji-fresco", "AJI MONO/PINCHITO DE MONO"), ("02", "06"): ("aji-fresco", "AJI MONTANA/CHAN(COSTA/SELVA)"),
    ("02", "07"): ("aji-fresco", "AJI NAUCHO O MISKUCHI"), ("02", "10"): ("aji-fresco", "AJI LIMO (COSTA/SELVA)"), ("03", "01"): ("ajo", "AJO PELADO"),
    ("03", "03"): ("ajo", "AJO MORADO/BARRAN/LEGIT/OTROS"), ("03", "05"): ("ajo", "AJO SERRANO SEMILLA CORRIENTE/ARICOTA"), ("03", "06"): ("ajo", "AJO CHINO"),
    ("07", "02"): ("arveja-verde", "ARVEJA VERDE AZUL (CRIOLLA/SERRANA)"), ("07", "03"): ("arveja-verde", "ARVEJA VERDE BLANCA CRIOLLA"), ("12", "04"): ("camote", "CAMOTE BLANCO"),
    ("14", "05"): ("cebolla", "CEBOLLA DE RABO (CRIOLLA/SERRANA)"), ("15", "03"): ("col", "COL CRESPA"), ("15", "04"): ("col", "COL MORADA"),
    ("24", "04"): ("haba-grano-verde", "HABA VERDE CRIOLLA/SRTA/GERG/PACAE/AMAR"), ("28", "02"): ("lechuga", "LECHUGA CRIOLLA SEDA"), ("28", "03"): ("lechuga", "LECHUGA SERRANA SEDA"),
    ("28", "04"): ("lechuga", "LECHUGA ROMANA/HIDROF./BLANCA/ROJA/ORG"), ("28", "05"): ("lechuga", "LECHUGA FRITZE"), ("30", "06"): ("limon", "LIMON TAHITI"),
    ("35", "02"): ("olluco", "OLLUCO REDONDO (SIN LAVAR/LAVADO)"), ("38", "06"): ("papa", "PAPA HUAMANTANGA"), ("38", "07"): ("papa", "PAPA NEGRA ANDINA"),
    ("38", "08"): ("papa", "PAPA TOMASA"), ("38", "12"): ("papa", "PAPA CAPIRO"), ("38", "14"): ("papa", "PAPA LENGUA"), ("38", "16"): ("papa", "PAPA NEGRA VIUDA"),
    ("38", "18"): ("papa", "PAPA AMARILIS"), ("38", "19"): ("papa", "PAPA NATIVA QEQORANI"), ("38", "25"): ("papa", "PAPA NATIVA HUAYRO MACHO"),
    ("38", "30"): ("papa", "PAPA HUEVO DE INDIO"), ("38", "31"): ("papa", "PAPA BELLA"), ("42", "02"): ("pimiento-fresco", "PIMIENTO/PAPRIKA/LARGO/PALILLO/SEDA"),
    ("48", "04"): ("tomate", "TOMATE CHERRY"), ("48", "05"): ("tomate", "TOMATE ORGANICO"), ("50", "02"): ("vainita", "VAINITA CRIOLLA"),
    ("50", "03"): ("vainita", "VAINITA BEBE/BLANCA/ORGANICA"), ("52", "02"): ("yuca", "YUCA BLANCA/LEGITIMO (COSTA/SELVA)"),
    ("54", "04"): ("zapallo", "ZAPALLO AVINCA"), ("74", "02"): ("maracuya", "MARACUYA (SELVA)"),
}
NOMBRES = {**{k: nombre for k, (_, _, nombre) in VARIEDADES.items()}, **{k: nombre for k, (_, nombre) in MENORES.items()}}
ALIMENTO = {**{k: alimento for k, (alimento, _, _) in VARIEDADES.items()}, **{k: alimento for k, (alimento, _) in MENORES.items()}}
#: El tomate llegó a este mercado poco a poco, de octubre de 2013 a junio de 2014: antes de esta fecha sus toneladas no son las que comía Lima.
EMPIEZA = {"tomate": date(2014, 7, 1)}
#: Un precio que en un día se aleja más del doble (o de la mitad) de los dos vecinos y vuelve.
DOBLE = log(2)
#: Con esta parte de los precios igual a la víspera, ese día nadie los tomó. Lo usual entre semana es la mitad o menos.
REPITE, COMUNES = 0.95, 20

#: Cuánto más se repite un precio en el mismo día de otro mes que en los tres días de cada lado. Sin mezcla sale de 0 a 0,2 puntos de cien en un año; en 2015 fue 8,7 y en 2016, 1,3.
#: Con menos precios que comparar (unos cuatro meses de días) la diferencia es azar.
MEZCLA, CORRIDOS, COMPARA = 0.01, (-3, -2, -1, 1, 2, 3), 5000
#: Cuánto se aparta un precio (en logaritmo, cerca de 28 %) de la mediana de cinco días para mirar si lo pisaron, y cuántos días van a cada lado.
APARTE, LADO = 0.25, 2


Clave = tuple[str, str]


class Dia(NamedTuple):
    """Clave de la variedad → soles por kilo, → toneladas y → los dos extremos del precio, el menor y el mayor."""
    precio: dict[Clave, float]
    toneladas: dict[Clave, float]
    extremos: dict[Clave, tuple[float, float]] = {}


def _leidos(respuesta: Mapping, columna: str) -> dict[tuple[str, str], float]:
    if respuesta.get("success") is not True or not isinstance(respuesta.get("data"), list):
        raise FuenteCambio(f"la consulta de EMMSA no trae «{columna}»: {str(respuesta)[:120]}")
    salen = {}
    for f in respuesta["data"]:
        clave = f["codpro"], f["coddet"]
        if (nombre := NOMBRES.get(clave)) is None:
            continue
        if f["variedad"].strip() != nombre:
            raise FuenteCambio(f"el código {'-'.join(clave)} de EMMSA era «{nombre}» y ahora es «{f['variedad'].strip()}»")
        salen[clave] = float(f[columna])
    return salen


def dia(crudo: Mapping) -> Dia:
    """``crudo``: las dos respuestas de su consulta, ``precio`` y ``volumen``. Un precio en cero es que no se tomó."""
    precio = {k: v for k, v in _leidos(crudo["precio"], "precio_prom").items() if v > 0 and k in VARIEDADES}
    menor, mayor = (_leidos(crudo["precio"], f"precio_{cual}") for cual in ("min", "max"))
    return Dia(precio, _leidos(crudo["volumen"], "volumen"), {k: (menor[k], mayor[k]) for k in precio})


def _copia(este: Mapping, antes: Mapping) -> bool:
    juntos = este.keys() & antes.keys()
    return len(juntos) >= COMUNES and sum(este[k] == antes[k] for k in juntos) >= REPITE * len(juntos)


def copiados(dias: Mapping[date, Dia]) -> set[date]:
    return {d for d, x in dias.items() if d - UN_DIA in dias and _copia(x.precio, dias[d - UN_DIA].precio)}


def _repetidos(del_anio: Mapping[tuple[int, int], Mapping], corre: int) -> float:
    """Qué parte de los precios de un día son iguales a los de otro mes, ``corre`` días más allá del mismo día del mes. Dos meses seguidos no cuentan: se parecen de verdad."""
    pares = [(suyos, del_anio[otro]) for (mes, n), suyos in del_anio.items() for m in range(mes + 2, 13) if (otro := (m, n + corre)) in del_anio]
    juntos = [suyos[k] == otros[k] for suyos, otros in pares for k in suyos.keys() & otros.keys()]
    return sum(juntos) / len(juntos) if len(juntos) >= COMPARA else 0.0


def mezcla(dias: Mapping[date, Dia], anio: int) -> float:
    """Cuánto de más se parece un día al mismo día de otros meses de ese año. Los precios quietos se parecen igual a cualquier día, y se restan."""
    suyos = {(d.month, d.day): x.precio for d, x in dias.items() if d.year == anio}
    return _repetidos(suyos, 0) - fmean(_repetidos(suyos, n) for n in CORRIDOS)


def mezclados(dias: Mapping[date, Dia]) -> set[int]:
    return {a for a in {d.year for d in dias} if mezcla(dias, a) > MEZCLA}


def _gemelo(dias: Mapping[date, Dia], d: date, clave: Clave) -> bool:
    """Si trae el mínimo o el máximo que tuvo ese mismo día de un mes posterior del año."""
    luego = (x.extremos[clave] for otro, x in dias.items() if otro.year == d.year and otro.month > d.month and otro.day == d.day and clave in x.extremos)
    return any(a == b for otro in luego for a, b in zip(dias[d].extremos[clave], otro))


def _aparte(suyos: PorDia) -> Iterator[date]:
    """Los días que no se parecen a los de al lado."""
    orden = sorted(suyos)
    for n, d in enumerate(orden):
        if abs(log(suyos[d] / median(suyos[x] for x in orden[max(0, n - LADO):n + LADO + 1]))) > APARTE:
            yield d


def _por_variedad(dias: Mapping[date, Dia]) -> dict[Clave, PorDia]:
    """Sin los días copiados ni los años mezclados."""
    fuera, salen = mezclados(dias), defaultdict(dict)
    for d in sorted(d for d in dias.keys() - copiados(dias) if d.year not in fuera):
        for clave, v in dias[d].precio.items():
            salen[clave][d] = v
    return salen


def _precios(dias: Mapping[date, Dia]) -> Iterator[Fila]:
    """El precio de un día sale esa misma madrugada."""
    for clave, suyos in _por_variedad(dias).items():
        alimento, variedad, _ = VARIEDADES[clave]
        pisados = {d for d in _aparte(suyos) if _gemelo(dias, d, clave)}
        for d in sin_saltos({d: log(v) for d, v in suyos.items() if d not in pisados}, DOBLE):
            yield Fila(f"emmsa-precio.{alimento}.{variedad}", LIMA_MAYOR, d, suyos[d], d)


def _toneladas(dias: Mapping[date, Dia]) -> Iterator[Fila]:
    """Las de un día se completan cuando ese día terminó. Un alimento suma todas sus variedades: la que ese día no está en la lista no entró."""
    for d, x in dias.items():
        suma: dict[str, float] = defaultdict(float)
        for clave, v in x.toneladas.items():
            if d < EMPIEZA.get(alimento := ALIMENTO[clave], date.min):
                continue
            suma[alimento] += v
            if clave in VARIEDADES:
                yield Fila(f"emmsa-ingreso.{alimento}.{VARIEDADES[clave][1]}", LIMA_MAYOR, d, v, d + UN_DIA)
        for alimento, v in suma.items():
            yield Fila(f"emmsa-ingreso.{alimento}", LIMA_MAYOR, d, v, d + UN_DIA)


def series(dias: Iterable[tuple[date, Dia]]) -> Iterator[Fila]:
    todos = dict(dias)
    yield from _precios(todos)
    yield from _toneladas(todos)
