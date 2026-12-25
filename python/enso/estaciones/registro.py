"""Quién es cada aparato: lo dice el registro propio (`aparatos.csv`), no el archivo que llegó esta noche.

El SENAMHI manda cada noche los mismos 15 días. Si una noche llegaran sin código, con otros códigos o con las coordenadas
redondeadas, guardarlos tal cual duplicaría la red: cada copia, a 0 km, le daría la razón a un aparato trabado. Por eso:

1. **Mismo código en el mismo lugar:** es él.
2. **Sin código:** es el único aparato conocido de ese lugar que falta por ver. Si hay dos posibles, esta noche no se guarda.
3. **Código nuevo en un lugar nuevo:** es un aparato nuevo y entra. Si aparecen muchos y a la vez faltan muchos, no.
4. **Lo demás espera** (`espera.csv`): otro código en un lugar conocido, o un código conocido en otro lugar. Entra a la tercera
   noche, solo con los días que no estaban guardados en su lugar. Si son muchos a la vez no entra ninguno: cambió la fuente,
   no los aparatos, y alguien tiene que mirar.
5. **Un código en dos lugares la misma noche:** entra el que ya se conocía. Si no se conocía ninguno, ninguno.

Esperar no pierde lluvia, porque cada día sigue en línea 15 días. La excepción es un aparato que se muda: puede perder dos.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

from .archivo import CAMPOS_ESPERA, Aparato, aparatos, escribe_tabla, lee_tabla, ultimo_dia, vivos
from .lluvia import DIAS, Dichos, Serie, Sitio, son_muchos

LUGAR = 0.001            # grados, unos 110 m: los dos aparatos de un pueblo salen a 0 a 70 m uno del otro
NOCHES_ESPERA = 3


class CodigosPerdidos(Exception):
    """No se sabe de quién es cada valor: mejor no guardar que guardar dos veces."""


def _en(s: Serie, sitio: Sitio, grados: float) -> bool:
    return all(abs(x - y) <= grados for x, y in zip(s.punto.sitio, sitio))


def _es(s: Serie, a: Aparato) -> None:
    """Le pone a la serie el código, el nombre y el lugar con que ya se conocía al aparato."""
    s.codigo, s.punto = a.codigo, replace(s.punto, nombre=a.nombre, sitio=(a.lat, a.lon))


def _parte(series: list[Serie], cumple: Callable[[Serie], bool]) -> tuple[list[Serie], list[Serie]]:
    """Las que cumplen y las que no. Pregunta una sola vez por cada una: reconocerla la saca de las que faltan."""
    si: list[Serie] = []
    no: list[Serie] = []
    for s in series:
        (si if cumple(s) else no).append(s)
    return si, no


class _Noche:
    """El registro propio frente a lo que llegó esta noche."""

    def __init__(self, carpeta: Path, hoy: date) -> None:
        self.carpeta, self.hoy, self.conocidos = carpeta, hoy, aparatos(carpeta)
        self.sin_ver = dict(self.conocidos)

    def por_codigo(self, s: Serie) -> bool:
        """¿Tiene el código y el lugar de uno conocido? Si es así, es él."""
        a = self.sin_ver.get(s.clave)
        if a is None or not _en(s, (a.lat, a.lon), LUGAR):
            return False
        _es(s, self.sin_ver.pop(s.clave))
        return True

    def _unico(self, s: Serie, series: list[Serie], grados: float) -> Aparato | None:
        """El aparato que falta por ver en el lugar de `s`, si es uno solo y ella es la única serie de ahí."""
        ellas = [t for t in series if _en(t, s.punto.sitio, grados)]
        ellos = [a for a in self.sin_ver.values() if _en(s, (a.lat, a.lon), grados)]
        return ellos[0] if len(ellas) == len(ellos) == 1 else None

    def por_lugar(self, series: list[Serie], grados: float) -> list[Serie]:
        """Reconoce a las que llegaron sin código y son las únicas de su lugar. Devuelve las que quedan sin dueño."""
        parejas = [(s, self._unico(s, series, grados)) for s in series if not s.codigo]
        halladas = [(s, a) for s, a in parejas if a]
        for s, a in halladas:
            _es(s, self.sin_ver.pop(a.clave))
        return _sin(series, [s for s, _ in halladas])

    def es_de_aqui(self, s: Serie) -> bool:
        """¿Se conoce su código, o su lugar?"""
        return s.clave in self.conocidos or any(_en(s, (a.lat, a.lon), LUGAR) for a in self.conocidos.values())

    def cambio_la_red(self, nuevas: list[Serie]) -> bool:
        """¿Aparecen muchos y a la vez faltan otros tantos de los que hace poco reportaban? Son los mismos con otra cara."""
        faltan = vivos(self.carpeta, self.hoy).keys() & self.sin_ver.keys()
        return all(son_muchos(x, len(self.conocidos)) for x in (nuevas, faltan))

    def _espera(self, dudosas: list[Serie]) -> dict[str, set[str]]:
        """Anota a las que esperan. Devuelve las noches de los últimos 15 días en que se vio cada una."""
        p, hace = self.carpeta / "espera.csv", (self.hoy - timedelta(days=DIAS)).isoformat()
        filas = lee_tabla(p, CAMPOS_ESPERA)
        noches = {f["clave"]: {n for n in f["noches"].split() if n >= hace} for f in filas}
        desde = {f["clave"]: f["desde"] for f in filas}
        for s in dudosas:
            previo = desde.get(s.clave, "") if noches.get(s.clave) else ""       # el código viejo pudo guardar otro día mientras tanto
            desde[s.clave] = max(previo, ultimo_dia(self.carpeta, self.hoy, self._de_su_lugar(s)))
            noches[s.clave] = noches.get(s.clave, set()) | {self.hoy.isoformat()}
        if noches:
            escribe_tabla(p, CAMPOS_ESPERA, ((k, desde[k], " ".join(sorted(n))) for k, n in sorted(noches.items()) if n))
        return noches

    def _de_su_lugar(self, s: Serie) -> set[str]:
        """Los que esta noche faltan en el lugar de `s`, y ella misma si su código se conocía en otro."""
        return {k for k, a in self.sin_ver.items() if _en(s, (a.lat, a.lon), LUGAR)} | {s.clave}

    def entran(self, dudosas: list[Serie]) -> list[Serie]:
        """Las que ya se vieron tres noches. Si son muchas a la vez, ninguna.

        Los días que ya estaban guardados en su lugar pueden ser los mismos con el código anterior: `archivo.guarda` no los toma.
        """
        if son_muchos(dudosas, len(self.conocidos)):
            return []
        noches = self._espera(dudosas)
        return [s for s in dudosas if len(noches[s.clave]) >= NOCHES_ESPERA]

    def en_dos_lugares(self, quedan: list[Serie]) -> list[Serie]:
        """Las que traen un código que esta noche ya tiene dueño, o que se repite sin que se sepa cuál es."""
        veces = Counter(s.clave for s in quedan if s.codigo)
        return [s for s in quedan if veces[s.clave] > 1 or s.clave in self.conocidos and s.clave not in self.sin_ver]


def _la_primera(series: list[Serie], sin_codigo: list[Serie], dobles: list[Serie]) -> list[Serie]:
    """Sin registro propio, el código es lo único que dice quién es quién."""
    if son_muchos(sin_codigo, len(series)):
        raise CodigosPerdidos(f"la primera noche {len(sin_codigo)} de {len(series)} series llegaron sin código de aparato")
    return _sin(series, dobles)


def _sin(series: list[Serie], fuera: list[Serie]) -> list[Serie]:
    ids = {id(s) for s in fuera}
    return [s for s in series if id(s) not in ids]


def identifica(series: list[Serie], carpeta: Path, hoy: date, dichos: Dichos) -> list[Serie]:
    """Las series que se pueden guardar esta noche, cada una con la clave de siempre."""
    noche = _Noche(carpeta, hoy)
    sin_codigo, _ = _parte(series, lambda s: not s.codigo)
    _, quedan = _parte(series, noche.por_codigo)
    dobles = noche.en_dos_lugares(quedan)
    dichos.di("codigo_repetido", "series traen un código que esta noche está en dos lugares y no se guardan", dobles, len(series))
    if not noche.conocidos:
        return _la_primera(series, sin_codigo, dobles)
    series, quedan = _sin(series, dobles), _sin(quedan, dobles)
    for grados in (0.0, LUGAR):
        quedan = noche.por_lugar(quedan, grados)
    nuevas, resto = _parte(quedan, lambda s: bool(s.codigo) and not noche.es_de_aqui(s))
    if noche.cambio_la_red(nuevas):
        resto = quedan
    perdidas, dudosas = _parte(resto, lambda s: not s.codigo and noche.es_de_aqui(s))
    por_lugar, _ = _parte(sin_codigo, lambda s: bool(s.codigo))          # ya tienen el que les dio el registro
    red = len(noche.conocidos)
    dichos.di("faltan_codigos", "aparatos llegaron sin su código y se siguen por el lugar", por_lugar, red)
    dichos.di("sin_dueno", "series sin código en un lugar con más de un aparato no se guardan esta noche", perdidas, red)
    dichos.di("codigos_cambiados", "aparatos con otro código o en otro lugar esperan tres noches", dudosas, red)
    return _sin(series, _sin(resto, noche.entran(dudosas)))
