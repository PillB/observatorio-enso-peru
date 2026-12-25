"""Lluvia diaria medida por el SENAMHI, estación por estación.

Fuente: servidor de mapas abierto del SENAMHI, capas `monitoreo_meteorologico:prec_1..15_all_points` (lluvia de cada uno
de los últimos 15 días, de 07:00 a 07:00) y `prec_1..16_ac07d_all_points` (suma de 7 días, con el código del aparato).

Tres cosas que las capas no dicen y que este lector resuelve sin adivinar:

1. **La fecha.** Ninguna capa trae fecha. Se confirma comparándola con los días ya archivados (`archivo.fecha_por_archivo`).
2. **Qué aparato midió.** En unos 20 sitios hay dos aparatos, uno que lee una persona y uno automático, con el mismo
   nombre y las mismas coordenadas. La suma de 7 días sí trae el código, y es la suma exacta de siete capas diarias: con
   eso se sabe a quién pertenece cada valor (`reparte`). Si no hay una única forma de repartir, ese día queda sin dato.
3. **El hueco.** La estación que no reportó no aparece. Eso se guarda como hueco, nunca como cero.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterable
from dataclasses import dataclass, field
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
    """Los días de un aparato. `mm[i]` es la capa `i` (1 = el último día completo); `None` es hueco."""

    codigo: str
    punto: Punto
    mm: dict[int, float | None] = field(default_factory=dict)

    @property
    def clave(self) -> str:
        """El código del aparato; sin código, el nombre y el sitio."""
        return self.codigo or f"{self.punto.nombre}@{self.punto.sitio[0]},{self.punto.sitio[1]}"


@dataclass
class Lectura:
    """`avisos` pide que alguien mire; `notas` es lo normal de esta red, dicho para que se pueda auditar."""

    series: list[Serie]
    avisos: list[str]
    notas: list[str]
    sumas: int        # cuántas de las 16 capas de sumas llegaron: solo ellas dicen de qué aparato es cada valor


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
    """Suma de 7 días por sitio y código de aparato."""
    salida: dict[Sitio, dict[str, float]] = defaultdict(dict)
    for r in rasgos:
        v = _numero(r["properties"]["precacd"], MAX_MM * VENTANA)
        if v is not None:
            salida[_sitio(r)][r["properties"]["codigo"].lstrip("#")] = v
    return salida


Dia = tuple[float | None, float | None]


def _opciones(valores: list[float]) -> list[Dia]:
    """Formas distintas de dar los valores de un día a dos aparatos."""
    if not valores:
        return [(None, None)]
    if len(valores) == 1:
        return [(valores[0], None), (None, valores[0])]
    a, b = valores
    return [(a, b)] if a == b else [(a, b), (b, a)]


def _cuadra(semana: list[Dia], sumas: tuple[float | None, float | None]) -> bool:
    """¿Estos siete días explican las dos sumas publicadas?

    La capa de sumas nombra a un aparato si reportó al menos un día de los siete, y entonces la suma es exacta. Comprobado
    el 24-12-2026 con los sitios de un solo aparato: 5.247 sumas de 5.247.
    """
    for k, suma in enumerate(sumas):
        hay = [d[k] for d in semana if d[k] is not None]
        if bool(hay) != (suma is not None):
            return False
        if suma is not None and abs(sum(hay) - suma) > TOLERANCIA_MM:
            return False
    return True


def reparte(por_dia: dict[int, list[float]], sumas: tuple[dict[int, float], dict[int, float]],
            semanas: Collection[int] = range(1, SUMAS + 1)) -> list[Dia]:
    """Da a cada uno de los dos aparatos de un sitio sus valores, del día 1 al 15.

    Recorre los repartos posibles y corta en cuanto una semana completa no cuadra. Los días en que los repartos que
    quedan no coinciden salen sin dato para los dos. Solo descartan las `semanas` de las que llegaron la suma y los siete días.
    """
    caminos: list[list[Dia]] = [[]]
    for d in range(1, DIAS + 1):
        caminos = [c + [o] for c in caminos for o in _opciones(por_dia.get(d, []))]
        if d - VENTANA + 1 in semanas:
            caminos = _los_que_cuadran(d - VENTANA + 1, caminos, sumas)
    return [_unico({c[d] for c in caminos}) or (None, None) for d in range(DIAS)]


def _unico(valores: set[Any]) -> Any:
    """El valor, si hay uno solo."""
    return next(iter(valores)) if len(valores) == 1 else None


def _los_que_cuadran(i: int, caminos: list[list[Dia]], sumas: tuple[dict[int, float], dict[int, float]]) -> list[list[Dia]]:
    """Al cerrar la semana que resume la capa de sumas `i`, quedan los repartos que explican sus dos sumas."""
    esperado = (sumas[0].get(i), sumas[1].get(i))
    return [c for c in caminos if _cuadra(c[-VENTANA:], esperado)]


def _de_dos(dias: dict[int, list[Punto]], sumas: dict[str, dict[int, float]], notas: list[str],
            semanas: Collection[int]) -> list[Serie]:
    """Las series de los dos aparatos de un sitio."""
    punto, codigos = next(iter(dias.values()))[0], sorted(sumas)
    reparto = reparte({d: [p.mm for p in v] for d, v in dias.items() if len(v) <= 2}, (sumas[codigos[0]], sumas[codigos[1]]),
                      semanas)
    perdidos = sum(1 for d in dias if reparto[d - 1] == (None, None))
    if perdidos:
        notas.append(f"dos_aparatos: {punto.nombre} ({', '.join(codigos)}): {perdidos} de {len(dias)} días no se "
                     f"pueden atribuir y quedan sin dato")
    return [Serie(c, punto, {d + 1: v[k] for d, v in enumerate(reparto)}) for k, c in enumerate(codigos)]


def _del_sitio(dias: dict[int, list[Punto]], sumas: dict[str, dict[int, float]], notas: list[str],
               semanas: Collection[int]) -> list[Serie]:
    """Series de un sitio: directa si hay un aparato, repartida si hay dos, sin dato donde no se puede saber."""
    if len(sumas) == 2:
        return _de_dos(dias, sumas, notas, semanas)
    punto = next(iter(dias.values()))[0]
    if len(sumas) != 1:
        notas.append(f"sin_codigo: {punto.nombre}: {len(sumas)} códigos en el mismo sitio; se sigue por nombre")
    codigo = next(iter(sumas)) if len(sumas) == 1 else ""
    return [Serie(codigo, punto, {d: _unico({p.mm for p in v}) for d, v in dias.items()})]


def arma(capas: dict[int, list[dict[str, Any]]], sumas: dict[int, list[dict[str, Any]]]) -> Lectura:
    """Une las 15 capas diarias y las 16 de sumas en una serie por aparato."""
    avisos: list[str] = []
    notas: list[str] = []
    dias: dict[Sitio, dict[int, list[Punto]]] = defaultdict(dict)
    for i, rasgos in sorted(capas.items()):
        for p in lee_capa(rasgos, i, avisos):
            dias[p.sitio].setdefault(i, []).append(p)
    totales: dict[Sitio, dict[str, dict[int, float]]] = defaultdict(lambda: defaultdict(dict))
    for i, rasgos in sorted(sumas.items()):
        for sitio, codigos in lee_sumas(rasgos).items():
            for c, v in codigos.items():
                totales[sitio][c][i] = v
    semanas = {i for i in sumas if set(range(i, i + VENTANA)) <= set(capas)}
    series = [s for sitio in sorted(dias) for s in _del_sitio(dias[sitio], totales.get(sitio, {}), notas, semanas)]
    return Lectura(series, avisos, notas, len(sumas))
