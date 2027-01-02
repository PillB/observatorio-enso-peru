"""De los boletines y anuarios del MIDAGRI a hectáreas sembradas, cosechadas y toneladas de cada mes, con la fecha en que se supo cada cifra.

Dos cifras por mes: la primera (``siembra.papa``), la que había al salir ese boletín, y la de cierre (``siembra-cierre.papa``), un año después o
en el anuario. Una región que no informa aparece con poco o nada: por eso cada cifra lleva su fecha y los casi ceros van en lista aparte.
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from typing import Iterable, NamedTuple

from enso.cadenas.cultivos_boletin import LIMA_REGION, Acumulado

Clave = tuple[str, str, str, str]
"""(variable, alimento, lugar, mes ``AAAA-MM``)."""

#: Fecha de subida que da el servidor. De la mayoría de ediciones no se sabe: se le suponen ``TARDA`` días desde el fin del mes. Lo visto va de 44 a 108.
SUBIDO = {
    "2019-01": "2019-03-26", "2019-02": "2019-04-17", "2019-03": "2019-05-24", "2019-04": "2019-06-26", "2019-05": "2019-07-23",
    "2019-06": "2019-09-05", "2019-07": "2019-09-20", "2019-08": "2019-11-06", "2019-09": "2019-12-10", "2019-10": "2019-12-31",
    "2019-11": "2020-01-13", "2019-12": "2020-02-13", "2020-03": "2020-06-15", "2020-04": "2020-06-19", "2020-05": "2020-07-23",
    "2025-09": "2025-12-23", "2025-10": "2026-02-16", "2025-11": "2026-02-16", "2025-12": "2026-02-21", "2026-01": "2026-04-01",
    "2026-02": "2026-04-30", "2026-03": "2026-06-03", "2026-04": "2026-07-09", "2026-05": "2026-07-22", "2026-06": "2026-09-03",
    "2026-07": "2026-09-29", "2026-08": "2026-10-24", "2026-09": "2026-11-27", "2026-10": "2026-12-31",
}
TARDA = timedelta(days=75)
#: Los anuarios de 2017 y 2018 se subieron juntos a inicios de 2022. De 2019 en adelante la cifra de cierre ya estaba en el boletín de un año después.
SUBIDO_ANUARIO = "2022-02-28"
#: Una edición se descarta si más de la mitad de sus acumulados baja de un mes al otro: trae solo el mes, o repite el cuadro anterior.
CAEN = 0.5
#: Lo que suma cada columna del cuadro de siembras: ver ``JUNTOS`` en ``cultivos_boletin``.
SUMAN = {"maiz-amilaceo-y-choclo": ("maiz-amilaceo", "choclo"), "arveja-grano": ("arveja-grano-seco", "arveja-verde")}
USUAL_MINIMO, CASI_CERO, PARECIDO = 20.0, 0.1, 0.5


class Cifra(NamedTuple):
    valor: float
    publicado: str


class Duda(NamedTuple):
    alimento: str
    lugar: str
    mes: str
    usual: float
    primera: float
    cierre: float | None
    veredicto: str
    llego_pct: float | None = None
    """Lo que ese departamento mandó a Lima de tres a cinco meses después, en % de lo usual. Cerca de 100: el campo existía."""


def siguiente(mes: str, cuantos: int = 1) -> str:
    n = int(mes[:4]) * 12 + int(mes[5:]) - 1 + cuantos
    return f"{n // 12}-{n % 12 + 1:02d}"


def publicado(edicion: str) -> str:
    if edicion in SUBIDO:
        return SUBIDO[edicion]
    return str(date.fromisoformat(siguiente(edicion) + "-01") - timedelta(days=1) + TARDA)


def mes_de(variable: str, inicio: int, meses: int) -> str:
    return siguiente(f"{inicio}-08" if variable == "siembra" else f"{inicio}-01", meses - 1)


def _caidas(acumulados: list[Acumulado]) -> dict[tuple[str, str], list[bool]]:
    """Por cuadro y edición: ¿cada acumulado vigente es menor que el del boletín anterior?"""
    vigente = {(a.variable, a.alimento, a.lugar, a.edicion): a.valor for a in acumulados if mes_de(a.variable, a.inicio, a.meses) == a.edicion}
    cae = defaultdict(list)
    for a in acumulados:
        antes = vigente.get((a.variable, a.alimento, a.lugar, siguiente(a.edicion, -1)))
        if a.meses > 1 and antes and mes_de(a.variable, a.inicio, a.meses) == a.edicion:
            cae[a.variable, a.edicion].append(a.valor < 0.999 * antes)
    return cae


def descartadas(acumulados: list[Acumulado]) -> set[tuple[str, str]]:
    """(variable, edición) que no traen lo acumulado. Una edición repetida después de una mala se ve porque trae lo mismo que ella."""
    malas = {k for k, v in _caidas(acumulados).items() if sum(v) > CAEN * len(v)}
    vigente = defaultdict(dict)
    for a in acumulados:
        if mes_de(a.variable, a.inicio, a.meses) == a.edicion:
            vigente[a.variable, a.edicion][a.alimento, a.lugar] = a.valor
    for variable, edicion in sorted(malas):
        despues = (variable, siguiente(edicion))
        if vigente[despues] == vigente[variable, edicion]:
            malas.add(despues)
    return malas


def por_mes(acumulados: Iterable[Acumulado]) -> dict[int, dict[Clave, Cifra]]:
    """{0: primera cifra, 1: la de un año después}. La de cada mes es lo acumulado hasta él menos lo acumulado hasta el anterior, en la edición de
    cada uno. Una resta negativa es una corrección, no una siembra: ese mes queda sin dato."""
    todos = list(acumulados)
    malas = descartadas(todos)
    junto: dict[int, dict[Clave, float]] = {0: {}, 1: {}}
    for a in todos:
        mes = mes_de(a.variable, a.inicio, a.meses)
        if (a.variable, a.edicion) not in malas:
            junto[int(a.edicion[:4]) - int(mes[:4])][a.variable, a.alimento, a.lugar, mes] = a.valor
    return {vuelta: dict(_restas(serie, vuelta)) for vuelta, serie in junto.items()}


def _restas(serie: dict[Clave, float], vuelta: int) -> Iterable[tuple[Clave, Cifra]]:
    for (variable, alimento, lugar, mes), total in serie.items():
        arranca = mes[5:] == ("08" if variable == "siembra" else "01")
        antes = 0.0 if arranca else serie.get((variable, alimento, lugar, siguiente(mes, -1)))
        if antes is not None and total - antes >= 0:
            yield (variable, alimento, lugar, mes), Cifra(round(total - antes, 1), publicado(siguiente(mes, 12 * vuelta)))


def con_sumas(anuarios: dict[Clave, float]) -> dict[Clave, float]:
    """El anuario, con las mismas sumas que hace el boletín en las siembras."""
    sale = dict(anuarios)
    for junto, (uno, otro) in SUMAN.items():
        for (variable, alimento, lugar, mes), valor in anuarios.items():
            resto = anuarios.get((variable, otro, lugar, mes)) if (variable, alimento) == ("siembra", uno) else None
            if resto is not None:
                sale[variable, junto, lugar, mes] = valor + resto
    return sale


def cierre(un_anio_despues: dict[Clave, Cifra], anuarios: dict[Clave, float]) -> dict[Clave, Cifra]:
    """La cifra del anuario manda. Su fecha es la del boletín de un año después, que ya la traía casi siempre igual."""
    sale = dict(un_anio_despues)
    for clave, valor in con_sumas(anuarios).items():
        fecha = publicado(siguiente(clave[3], 12)) if clave[3] >= "2018-08" else SUBIDO_ANUARIO
        sale[clave] = Cifra(round(valor, 1), fecha)
    return sale


def usual(cifras: dict[Clave, Cifra], clave: Clave) -> float | None:
    """Mediana del mismo mes en los otros años. Con menos de tres no se dice."""
    otros = [c.valor for y in range(2016, 2027) if str(y) != clave[3][:4] and (c := cifras.get((*clave[:3], f"{y}{clave[3][4:]}")))]
    return statistics.median(otros) if len(otros) >= 3 else None


def en_duda(primera: dict[Clave, Cifra], ultima: dict[Clave, Cifra]) -> list[Duda]:
    """Siembras casi nulas (10 % o menos) donde lo usual son 20 ha o más. Solo una edición posterior dice si faltaba el informe."""
    sale = []
    for clave, cifra in primera.items():
        normal = usual(ultima, clave) if clave[0] == "siembra" and clave[2] != "PE" else None
        if normal is None or normal < USUAL_MINIMO or cifra.valor > CASI_CERO * normal:
            continue
        final = ultima.get(clave)
        sale.append(Duda(*clave[1:], round(normal, 1), cifra.valor, final.valor if final else None, _veredicto(normal, final)))
    return sorted(sale, key=lambda d: (d.mes, d.lugar, d.alimento))


def _veredicto(normal: float, final: Cifra | None) -> str:
    if final is None:
        return "sin confirmar"
    if final.valor >= PARECIDO * normal:
        return "no reporto"
    return "sigue casi en nada" if final.valor <= CASI_CERO * normal else "reporto en parte"


def _tres_meses(toneladas: dict[tuple[str, str, str], float], alimento: str, lugar: str, desde: str) -> float | None:
    partes = [toneladas.get((alimento, lugar, siguiente(desde, k))) for k in range(3)]
    return None if None in partes else sum(p for p in partes if p)


def con_lo_que_llego(dudas: list[Duda], toneladas: dict[tuple[str, str, str], float]) -> list[Duda]:
    """Prueba de un cero que no depende del MIDAGRI. Solo donde lo usual son 100 t o más; Lima Metropolitana no se separa en el mercado."""
    sale = []
    for d in dudas:
        desde = siguiente(d.mes, 3)
        otros = [v for y in range(-7, 8) if y and (v := _tres_meses(toneladas, d.alimento, d.lugar, siguiente(desde, 12 * y))) is not None]
        normal, este = statistics.median(otros) if len(otros) >= 3 else 0, _tres_meses(toneladas, d.alimento, d.lugar, desde)
        sale.append(d if este is None or normal < 100 else d._replace(llego_pct=round(100 * este / normal)))
    return sale


def departamento(cifras: dict[Clave, Cifra]) -> dict[Clave, Cifra]:
    """Lima (``15``) es la región más Lima Metropolitana. Si falta una de las dos, no se dice. ``1501`` queda también por su cuenta."""
    sale = {k: v for k, v in cifras.items() if k[2] != LIMA_REGION}
    for (variable, alimento, lugar, mes), c in cifras.items():
        capital = cifras.get((variable, alimento, "1501", mes)) if lugar == LIMA_REGION else None
        if capital:
            sale[variable, alimento, "15", mes] = Cifra(round(c.valor + capital.valor, 1), max(c.publicado, capital.publicado))
    return sale


class Comparacion(NamedTuple):
    alimento: str
    lugar: str
    desde: str
    hasta: str
    hectareas: float
    usual: float
    menor: float
    mayor: float
    campanas: int
    en_duda: int
    """Meses del periodo con casi nada donde lo usual son 20 ha o más."""

    @property
    def cambio(self) -> float:
        return 100 * (self.hectareas / self.usual - 1) if self.usual else float("nan")


def compara(primera: dict[Clave, Cifra], dudas: list[Duda], desde: str, hasta: str) -> list[Comparacion]:
    """Lo sembrado entre dos meses contra los mismos meses de otros años, siempre primera cifra contra primera cifra: las dos tienen los mismos huecos."""
    largo = (int(hasta[:4]) - int(desde[:4])) * 12 + int(hasta[5:]) - int(desde[5:]) + 1
    raras = Counter((d.alimento, d.lugar) for d in dudas if desde <= d.mes <= hasta)
    sale = []
    for alimento, lugar in sorted({k[1:3] for k in primera if k[0] == "siembra"}):
        este = _suma(primera, alimento, lugar, desde, largo)
        otros = _otros_anios(primera, alimento, lugar, desde, largo)
        if este is not None and len(otros) >= 3:
            sale.append(Comparacion(alimento, lugar, desde, hasta, este, round(statistics.median(otros), 1), min(otros), max(otros),
                                    len(otros), raras[alimento, lugar]))
    return sale


def _otros_anios(primera: dict[Clave, Cifra], alimento: str, lugar: str, desde: str, largo: int) -> list[float]:
    sumas = (_suma(primera, alimento, lugar, siguiente(desde, -12 * y), largo) for y in range(1, 10))
    return [v for v in sumas if v is not None]


def _suma(primera: dict[Clave, Cifra], alimento: str, lugar: str, desde: str, largo: int) -> float | None:
    cifras = [primera.get(("siembra", alimento, lugar, siguiente(desde, k))) for k in range(largo)]
    return None if None in cifras else round(sum(c.valor for c in cifras if c), 1)
