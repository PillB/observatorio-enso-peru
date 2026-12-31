"""La revisión de cada día: qué se esperaba y no llegó, qué se repite, qué no cuadra y qué hay que volver a leer antes de publicar.

Recibe lo leído hoy y lo último bueno de cada serie. Devuelve qué se publica y, con nombre y motivo, qué no.

* **Una serie que falta no desaparece:** sigue con su último precio bueno y su fecha, y se avisa.
* **Un salto grande se publica y se marca** para una segunda lectura: el limón pasó de S/ 1,94 a S/ 5,47 en un día y era cierto.
* **Solo se retiene lo que no puede ser:** un precio que cambia tanto como los kilos de un envase, el que otro boletín del mismo
  día contradice o el que viene dos veces con dos valores.
"""

from __future__ import annotations

from datetime import date
from types import MappingProxyType
from typing import Iterable, Mapping, NamedTuple

from .alimentos_diario import Dato

#: Desde cuántas veces el precio anterior, hacia arriba o hacia abajo, se pide otra lectura. En 480 pasos de un día hábil al siguiente
#: (24 de noviembre al 30 de diciembre de 2026) pasó 3 veces: menos de una por semana.
SALTO = 1.5
#: Desde aquí se leyó otra unidad. El mayor salto real de 833 pasos fue 2,8; el envase más chico trae 10 (fideos).
OTRA_UNIDAD = 8
#: Diferencia que explica el redondeo entre dos boletines del mismo día.
REDONDEO = 0.011
_NADA: Mapping = MappingProxyType({})


class Serie(NamedTuple):
    alimento: str
    nivel: str
    mercado: str


class Aviso(NamedTuple):
    serie: Serie
    que: str


class Revision(NamedTuple):
    publicar: list[Dato]
    faltan: list[Aviso]
    releer: list[Aviso]
    retenidos: list[Aviso]

    @property
    def limpia(self) -> bool:
        return not (self.faltan or self.retenidos)


def serie(d: Dato) -> Serie:
    """El pescado va por especie: cada una es una serie, nunca un promedio."""
    return Serie(d.variedad if d.alimento == "Pescado" else d.alimento, d.nivel, d.mercado)


def _veces(a: float, b: float) -> float:
    return max(a / b, b / a)


def _dudoso(nuevo: Dato, antes: Dato | None, otro: float | None) -> str | None:
    """Por qué no se puede publicar, si no se puede."""
    if otro is not None and abs(otro - nuevo.precio) > REDONDEO:
        return f"otro boletín del mismo día dice S/ {otro:.2f} y este S/ {nuevo.precio:.2f}"
    if antes and antes.precio and (v := _veces(nuevo.precio, antes.precio)) >= OTRA_UNIDAD:
        return f"de S/ {antes.precio:.2f} a S/ {nuevo.precio:.2f} ({v:.0f} veces): parece otra unidad de venta"
    if antes and nuevo.dia < antes.dia:
        return f"la fecha retrocede: del {antes.dia:%d/%m} al {nuevo.dia:%d/%m}"
    return None


def _sin_repetidos(leido: Iterable[Dato]) -> tuple[dict[Serie, Dato], list[Aviso]]:
    """El dato más nuevo de cada serie. Dos valores distintos para el mismo día no se eligen al azar: se retienen los dos."""
    precios: dict[Serie, dict[date, set[float]]] = {}
    ultimo: dict[Serie, Dato] = {}
    for d in sorted((d for d in leido if d.precio is not None), key=lambda d: d.dia):
        precios.setdefault(serie(d), {}).setdefault(d.dia, set()).add(d.precio)
        ultimo[serie(d)] = d
    choca = [Aviso(s, f"viene dos veces el {d.dia:%d/%m}: " + " y ".join(f"S/ {p:.2f}" for p in sorted(precios[s][d.dia])))
             for s, d in ultimo.items() if len(precios[s][d.dia]) > 1]
    aparte = {a.serie for a in choca}
    return {s: d for s, d in ultimo.items() if s not in aparte}, choca


def _saltos(hoy: dict[Serie, Dato], ultimos: dict[Serie, Dato]) -> list[Aviso]:
    con_antes = [(s, ultimos[s], d) for s, d in hoy.items() if s in ultimos and ultimos[s].precio]
    return [Aviso(s, f"de S/ {a.precio:.2f} a S/ {d.precio:.2f} desde el {a.dia:%d/%m}") for s, a, d in con_antes if _veces(d.precio, a.precio) >= SALTO]


def _falta(s: Serie, antes: Dato | None, falla: str | None) -> Aviso:
    desde = f"sin reporte desde el {antes.dia:%d/%m}" if antes else "nunca llegó"
    return Aviso(s, f"{desde}: {falla or 'el boletín llegó y esta fila no trae precio'}")


def _faltan(esperadas: Iterable[Serie], llegaron: set[Serie], ultimos: dict[Serie, Dato], fallas: Mapping[str, str]) -> list[Aviso]:
    return [_falta(s, ultimos.get(s), fallas.get(s.mercado)) for s in esperadas if s not in llegaron]


def revisa(leido: Iterable[Dato], ultimos: dict[Serie, Dato], esperadas: Iterable[Serie], otra_fuente: Mapping[Serie, float] = _NADA,
           fallas: Mapping[str, str] = _NADA) -> Revision:
    """``ultimos``: el último dato bueno de cada serie. ``otra_fuente``: el mismo precio según otro boletín del mismo día. ``fallas``:
    mercado → por qué no se pudo leer su boletín."""
    leidos, choques = _sin_repetidos(leido)
    dudas = {s: que for s, d in leidos.items() if (que := _dudoso(d, ultimos.get(s), otra_fuente.get(s)))}
    hoy = {s: d for s, d in leidos.items() if s not in dudas}
    retenidos = [*choques, *(Aviso(s, que) for s, que in dudas.items())]
    faltan = _faltan(esperadas, set(leidos) | {a.serie for a in choques}, ultimos, fallas)
    return Revision([*hoy.values(), *(d for s, d in ultimos.items() if s not in hoy)], faltan, _saltos(hoy, ultimos), retenidos)


def no_avanza(leido: Iterable[Dato], ultimos: dict[Serie, Dato], hoy: date, max_dias: dict[str, int]) -> list[str]:
    """Mercados cuyo dato más nuevo ya es viejo. ``max_dias``: cuántos días corridos puede tardar cada uno, con fin de semana y feriados."""
    nuevo: dict[str, date] = {}
    for d in [*ultimos.values(), *leido]:
        nuevo[d.mercado] = max(d.dia, nuevo.get(d.mercado, d.dia))
    return [f"{m}: lo último es del {nuevo[m]:%d/%m}, hace {(hoy - nuevo[m]).days} días" if m in nuevo else f"{m}: nunca llegó"
            for m, tope in max_dias.items() if m not in nuevo or (hoy - nuevo[m]).days > tope]
