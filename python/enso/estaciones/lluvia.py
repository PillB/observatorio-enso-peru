"""Lluvia diaria medida por el SENAMHI, estación por estación.

Fuente: servidor de mapas abierto del SENAMHI, capas `monitoreo_meteorologico:prec_1..15_all_points` (lluvia de cada uno
de los últimos 15 días, de 07:00 a 07:00) y `prec_1..16_ac07d_all_points` (suma de 7 días, con el código del aparato).

Tres cosas que las capas no dicen y que este lector resuelve sin adivinar:

1. **La fecha.** Ninguna capa trae fecha. Se confirma comparándola con los días ya archivados (`archivo.fecha_por_archivo`).
2. **Qué aparato midió.** En unos 20 sitios hay dos aparatos, uno que lee una persona y uno automático, con el mismo
   nombre y las mismas coordenadas. La suma de 7 días sí trae el código, y es la suma exacta de siete capas diarias: con
   eso se sabe a quién pertenece cada valor (`reparte`). Si no hay una única forma de repartir, ese día queda sin dato.
   Si falta el código de uno de los dos, se guarda lo que la suma del otro confirma y el resto queda sin dato.
3. **El hueco.** La estación que no reportó no aparece. Eso se guarda como hueco, nunca como cero.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sized
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from .satelite import dentro

DIAS = 15
SUMAS = 16
VENTANA = 7
CAPA_DIA = "monitoreo_meteorologico:prec_{i}_all_points"
CAPA_SUMA = "monitoreo_meteorologico:prec_{i}_ac07d_all_points"
TOLERANCIA_MM = 0.06     # las capas redondean a 0,1 mm
MAX_MM = 700.0           # por encima no hay registro diario creíble en el país
MUCHOS = 0.02            # si le pasa a más de esta parte de la red, cambió la fuente; el 24-12-2026 no traían código 2 de 669
FIRME = 0.005            # para fiarse de una semana: en 5.247 sumas bien leídas no falló ninguna
LUGAR = 0.001            # grados, unos 110 m: los dos aparatos de un pueblo salen a 0 a 70 m uno del otro
Sitio = tuple[float, float]


@dataclass(frozen=True)
class Punto:
    """Un valor de una capa diaria, ya validado."""

    sitio: Sitio
    nombre: str
    departamento: str
    provincia: str
    distrito: str
    mm: float


@dataclass
class Serie:
    """Los días de un aparato. `mm[i]` es la capa `i` (1 = el último día completo); `None` es hueco.

    `cuadra` dice si esos días dan las sumas que el SENAMHI publica para él. `semanas_mal` son las que no daban todos los
    valores de su sitio, sin que se sepa de otro aparato que lo explique: se recuerdan aunque después se guarde solo la parte
    que sí cuadra. En un sitio con dos códigos no se sabe cuál es la que falla.
    """

    codigo: str
    punto: Punto
    mm: dict[int, float | None] = field(default_factory=dict)
    cuadra: bool = True
    semanas_mal: frozenset[int] = frozenset()

    @property
    def clave(self) -> str:
        """El código del aparato; sin código, el nombre y el sitio."""
        return self.codigo or f"{self.punto.nombre}@{self.punto.sitio[0]},{self.punto.sitio[1]}"


@dataclass
class Lectura:
    """`avisos` pide que alguien mire; `notas` es lo normal de esta red, dicho para que se pueda auditar.

    `buenas` son las semanas cuya suma dan los siete días en casi toda la red, y `malas`, las que no: se leyó mientras el
    SENAMHI corría las capas, o cambió cómo suma. La que no se pudo leer no está en ninguna de las dos.
    """

    series: list[Serie]
    avisos: list[str]
    notas: list[str]
    buenas: set[int] = field(default_factory=set)
    malas: set[int] = field(default_factory=set)

    @property
    def firmes(self) -> set[int]:
        """Las semanas que fallan en 5 de cada mil aparatos o menos: sus siete días se leyeron juntos.

        No basta con `buenas`. En una semana seca, juntar días de dos lecturas solo cambia la suma de los pocos aparatos con
        lluvia, y menos del 2 % de la red falla. Entre semanas bien leídas no falló ninguno (24 y 28 de diciembre de 2026).
        """
        return {i for i in self.buenas if sum(i in s.semanas_mal for s in self.series) <= FIRME * len(self.series)}


def estan_cerca(uno: Sitio, otro: Sitio, grados: float) -> bool:
    return all(abs(x - y) <= grados for x, y in zip(uno, otro))


def son_muchos(cosas: Sized, todas: int) -> bool:
    return len(cosas) > MUCHOS * todas


@dataclass
class Dichos:
    """Lo que le pasó a unas cuantas series se dice una vez: como nota si son pocas y como aviso si son muchas."""

    avisos: list[str]
    notas: list[str]

    def di(self, codigo: str, texto: str, series: list[Serie], todas: int) -> None:
        if series:
            nombres = ", ".join(sorted(s.punto.nombre for s in series)[:5])
            (self.avisos if son_muchos(series, todas) else self.notas).append(f"{codigo}: {len(series)} {texto}: {nombres}")


def _sitio(rasgo: dict[str, Any]) -> Sitio:
    lon, lat = rasgo["geometry"]["coordinates"][:2]
    return round(float(lat), 5), round(float(lon), 5)


def _numero(v: Any, tope: float) -> float | None:
    """Lluvia creíble o nada. `None`, texto, negativos y NaN no son lluvia."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if 0 <= v <= tope else None


def lee_capa(rasgos: Iterable[dict[str, Any]], capa: int, avisos: list[str]) -> list[Punto]:
    """Puntos de una capa diaria. Un valor increíble, o un sitio fuera del país, se deja como hueco y se dice."""
    salida, malos, lejos = [], [], []
    for r in rasgos:
        p = r["properties"]
        mm = _numero(p["prec"], MAX_MM)
        if mm is None:
            malos.append(f"{p['estacion']!r}={p['prec']!r}")
            continue
        if not en_el_pais(_sitio(r)):
            lejos.append(f"{p['estacion']!r} en {_sitio(r)}")
            continue
        salida.append(Punto(_sitio(r), p["estacion"].strip(), (p["departamen"] or "").strip(),
                            (p["provincia"] or "").strip(), (p["distrito"] or "").strip(), round(mm, 1)))
    if malos:
        avisos.append(f"valor_imposible: capa {capa}, {len(malos)} estaciones: {', '.join(malos[:5])}")
    if lejos:
        avisos.append(f"fuera_del_pais: capa {capa}, {len(lejos)} estaciones sin guardar: {', '.join(lejos[:5])}")
    return salida


def en_el_pais(sitio: Sitio) -> bool:
    """Se mira antes de archivar: un punto en (0, 0) guardado un solo día dejaría sin documento a los 120 siguientes."""
    return bool(dentro(np.float64(sitio[0]), np.float64(sitio[1])))


def lee_sumas(rasgos: Iterable[dict[str, Any]]) -> dict[Sitio, dict[str, float]]:
    """Suma de 7 días por sitio y código de aparato. Una suma sin código no dice de quién es."""
    salida: dict[Sitio, dict[str, float]] = defaultdict(dict)
    for r in rasgos:
        v, codigo = _numero(r["properties"]["precacd"], MAX_MM * VENTANA), (r["properties"]["codigo"] or "").strip().lstrip("#")
        if v is not None and codigo:
            salida[_sitio(r)][codigo] = v
    return salida


Dia = tuple[float | None, float | None]


def _opciones(valores: list[float]) -> list[Dia]:
    """Formas distintas de dar los valores de un día a dos aparatos. Con tres o más no se sabe, y es como si no llegaran."""
    if len(valores) not in (1, 2):
        return [(None, None)]
    if len(valores) == 1:
        return [(valores[0], None), (None, valores[0])]
    a, b = valores
    return [(a, b)] if a == b else [(a, b), (b, a)]


#: Por capa, la suma de un aparato. `None`: su código no llegó, y no se sabe.
Sumas = dict[int, float] | None


def _cuadra(semana: list[Dia], sumas: tuple[Sumas, Sumas], i: int) -> bool:
    """¿Estos siete días explican lo que la capa de sumas `i` dice de los dos?

    La capa de sumas nombra a un aparato si reportó al menos un día de los siete, y entonces la suma es exacta. Comprobado
    el 24-12-2026 con los sitios de un solo aparato: 5.247 sumas de 5.247.
    """
    for k, suma in ((k, s.get(i)) for k, s in enumerate(sumas) if s is not None):
        hay = [d[k] for d in semana if d[k] is not None]
        if bool(hay) != (suma is not None):
            return False
        if suma is not None and abs(sum(hay) - suma) > TOLERANCIA_MM:
            return False
    return True


def _avanza(estados: Iterable[tuple[Dia, ...]], valores: list[float], cuadra: Callable[[list[Dia]], bool]
            ) -> dict[tuple[Dia, ...], set[tuple[Dia, ...]]]:
    """De cada reparto de los seis días anteriores, a cuáles se puede pasar con los valores de este."""
    return {e: {(*e, o)[1 - VENTANA:] for o in _opciones(valores) if cuadra([*e, o])} for e in estados}


def reparte(por_dia: dict[int, list[float]], sumas: tuple[Sumas, Sumas],
            semanas: Collection[int] = range(1, SUMAS + 1)) -> list[Dia] | None:
    """Da a cada uno de los dos aparatos de un sitio sus valores, del día 1 al 15.

    Va día por día con los repartos posibles de la última semana y descarta los que no dan la suma; al volver quita los que
    no llegaban al final. El día en que los que quedan no coinciden sale sin dato para los dos. Solo descartan las `semanas`
    de las que llegaron la suma y los siete días. `None`: ningún reparto explica las sumas.
    """
    pasos: list[dict[tuple[Dia, ...], set[tuple[Dia, ...]]]] = []
    llegan: set[tuple[Dia, ...]] = {()}
    for d in range(1, DIAS + 1):
        semana = d - VENTANA + 1
        pasos.append(_avanza(llegan, por_dia.get(d, []),
                             lambda s, i=semana: i not in semanas or _cuadra(s, sumas, i)))  # type: ignore[misc]
        llegan = set().union(*pasos[-1].values())
    salida: list[Dia] = []
    for paso in reversed(pasos):
        salida.append(_unico({e[-1] for e in llegan}) or (None, None))
        llegan = {antes for antes, despues in paso.items() if despues & llegan}
    return salida[::-1] if llegan else None


def _unico(valores: set[Any]) -> Any:
    """El valor, si hay uno solo."""
    return next(iter(valores)) if len(valores) == 1 else None


def _de_dos(dias: dict[int, list[Punto]], sumas: dict[str, Sumas], notas: list[str],
            semanas: Collection[int]) -> list[Serie] | None:
    """Las series de los dos aparatos de un sitio, sin la del que no trae su suma: no se sabe quién es."""
    punto, (uno, otro) = next(iter(dias.values()))[0], sorted(sumas)
    reparto = reparte({d: [p.mm for p in v] for d, v in dias.items()}, (sumas[uno], sumas[otro]), semanas)
    if reparto is None:
        return None
    perdidos = [reparto[d - 1] for d in dias].count((None, None))
    if perdidos:
        notas.append(f"dos_aparatos: {punto.nombre} ({uno}, {otro}): {perdidos} de {len(dias)} días no se "
                     f"pueden atribuir y quedan sin dato")
    series = [Serie(c, punto, dict(enumerate(mm, 1))) for c, mm in zip((uno, otro), zip(*reparto))]
    return [s for s in series if sumas[s.codigo] is not None]


def _de_uno(dias: dict[int, list[Punto]], codigo: str, suma: Sumas, semanas: Collection[int]) -> Serie:
    """La serie del único aparato de un sitio, y si sus días explican su suma.

    Dos valores iguales el mismo día son una fila repetida: pasó en 9 sitios el 22-12-2026, y la suma la cuenta una vez.
    """
    mm = {d: _unico({p.mm for p in v}) for d, v in dias.items()}
    mal = frozenset(i for i in semanas if suma is not None
                    and not _cuadra([(mm.get(d), None) for d in range(i, i + VENTANA)], (suma, None), i))
    return Serie(codigo, next(iter(dias.values()))[0], mm, suma is None or None not in mm.values() and not mal, mal)


def _con_un_codigo(dias: dict[int, list[Punto]], sumas: dict[str, Sumas], notas: list[str],
                   semanas: Collection[int], falta_otro: bool) -> list[Serie]:
    """Puede haber otro aparato: porque se le conoce y `falta_otro`, o porque lo delata una semana que no da la suma. Entonces
    se guarda lo que la suma confirma y el resto queda sin dato."""
    sola = _de_uno(dias, *next(iter(sumas.items())), semanas)
    if sola.cuadra and not falta_otro:
        return [sola]
    repartidas = _de_dos(dias, {**sumas, "otro sin código": None}, notas, semanas) or [sola]
    return [replace(s, semanas_mal=frozenset() if falta_otro else sola.semanas_mal) for s in repartidas]


def _del_sitio(dias: dict[int, list[Punto]], sumas: dict[str, Sumas], notas: list[str],
               semanas: Collection[int], falta_otro: bool) -> list[Serie]:
    """Series de un sitio: directa si hay un aparato, repartida si hay dos, sin dato donde no se puede saber."""
    if len(sumas) == 2:
        return _de_dos(dias, sumas, notas, semanas) or [Serie(c, next(iter(dias.values()))[0], {}, False) for c in sumas]
    if len(sumas) > 2:
        notas.append(f"varios_codigos: {next(iter(dias.values()))[0].nombre}: {len(sumas)} en el mismo sitio; no se sabe de "
                     f"quién es cada valor")
    if len(sumas) != 1:
        return [_de_uno(dias, "", None, semanas)]
    return _con_un_codigo(dias, sumas, notas, semanas, falta_otro)


def _dias_por_sitio(capas: dict[int, list[dict[str, Any]]], avisos: list[str]) -> dict[Sitio, dict[int, list[Punto]]]:
    dias: dict[Sitio, dict[int, list[Punto]]] = defaultdict(dict)
    for i, rasgos in sorted(capas.items()):
        for p in lee_capa(rasgos, i, avisos):
            dias[p.sitio].setdefault(i, []).append(p)
    return dias


def _sumas_por_sitio(sumas: dict[int, list[dict[str, Any]]]) -> dict[Sitio, dict[str, dict[int, float]]]:
    totales: dict[Sitio, dict[str, dict[int, float]]] = defaultdict(lambda: defaultdict(dict))
    for i, rasgos in sorted(sumas.items()):
        for sitio, codigos in lee_sumas(rasgos).items():
            for c, v in codigos.items():
                totales[sitio][c][i] = v
    return totales


def _con_dias(codigos: dict[str, dict[int, float]]) -> dict[str, dict[int, float]]:
    """Los códigos de un sitio que midieron en los 15 días. Si hay más de dos, uno pudo cambiar: el viejo solo queda en sumas de
    semanas anteriores, y contarlo dejaba sin dato a los dos aparatos por unas 16 noches."""
    return codigos if len(codigos) <= 2 else {c: v for c, v in codigos.items() if min(v) <= DIAS - VENTANA + 1}


def _al_dia(totales: dict[Sitio, dict[str, dict[int, float]]], semanas: set[int]) -> dict[Sitio, dict[str, dict[int, float]]]:
    """Las sumas por sitio sin los códigos viejos, si se leyeron todas las semanas que hacen falta para saberlo."""
    if not set(range(1, DIAS - VENTANA + 2)) <= semanas:
        return totales
    return {sitio: _con_dias(c) for sitio, c in totales.items()}


def _les_falta_otro(dias: Collection[Sitio], totales: Mapping[Sitio, Collection[str]],
                    conocidos: Mapping[Sitio, Collection[str]]) -> set[Sitio]:
    """Los sitios de esta noche donde se conoce un código que no llegó. Si las coordenadas vienen redondeadas, los de al lado."""
    faltan: set[Sitio] = set()
    for sitio, codigos in conocidos.items():
        aqui = {sitio} if sitio in dias else {s for s in dias if estan_cerca(s, sitio, LUGAR)}
        if set(codigos) - {c for s in aqui for c in totales.get(s, ())}:
            faltan |= aqui
    return faltan


def _semanas_malas(lectura: Lectura) -> set[int]:
    """Las semanas en que a muchos sus días no les dan la suma."""
    return {i for i in lectura.buenas if son_muchos([s for s in lectura.series if i in s.semanas_mal], len(lectura.series))}


def arma(capas: dict[int, list[dict[str, Any]]], sumas: dict[int, list[dict[str, Any]]],
         conocidos: Mapping[Sitio, Collection[str]] | None = None) -> Lectura:
    """Une las 15 capas diarias y las 16 de sumas en una serie por aparato.

    `conocidos` son los códigos que deberían venir en cada sitio (`registro.vigentes`). Si una semana no cuadra en casi
    ninguna parte, se vuelve a leer sin ella: su suma es de otros días, y no dice de quién es cada valor.
    """
    avisos: list[str] = []
    semanas = {i for i in sumas if set(range(i, i + VENTANA)) <= set(capas)}
    dias, totales = _dias_por_sitio(capas, avisos), _al_dia(_sumas_por_sitio(sumas), semanas)
    faltan = _les_falta_otro(dias, totales, conocidos or {})

    def lee(cuales: set[int]) -> Lectura:
        notas: list[str] = []
        por_sitio = (_del_sitio(dias[x], dict(totales.get(x, {})), notas, cuales, x in faltan) for x in sorted(dias))
        return Lectura([s for ellas in por_sitio for s in ellas], avisos, notas, cuales)

    lectura = lee(semanas)
    no_cuadran, malas = [s for s in lectura.series if s.semanas_mal or not s.cuadra], _semanas_malas(lectura)
    if malas:
        lectura = lee(semanas - malas)
        lectura.malas = malas
    Dichos(avisos, lectura.notas).di("sumas_no_cuadran", "aparatos tienen días que no dan la suma publicada",
                                     no_cuadran, len(lectura.series))
    return lectura
