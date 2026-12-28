"""Quién es cada aparato: lo dice el registro propio (`aparatos.csv`), no el archivo que llegó esta noche.

El SENAMHI manda cada noche los mismos 15 días. Si una noche llegaran sin código, con otros códigos o con las coordenadas
redondeadas, guardarlos tal cual duplicaría la red: cada copia, a 0 km, le daría la razón a un aparato trabado. Por eso:

1. **Mismo código en el mismo lugar:** es él.
2. **Sin código, o con uno que traen dos series:** es el único aparato conocido de ese lugar que falta por ver. Si hay dos
   posibles, esta noche no se guarda.
3. **Código nuevo en un lugar nuevo:** es un aparato nuevo y entra. No entra si cambió la red: si aparecen muchos y a la vez
   faltan muchos, o si a muchos les cambió el código.
4. **Lo demás espera** (`espera.csv`): otro código en un lugar conocido o al lado de uno que hoy falta, o un código conocido
   en otro lugar. Entra a la tercera noche, solo con los días que no estaban guardados en su lugar. Si son muchos a la vez no
   entra ninguno: cambió la fuente, no los aparatos, y alguien tiene que mirar.

Esperar no pierde lluvia, porque cada día sigue en línea 15 días. La excepción es un aparato que nadie conocía y llega sin
código, o con el de otro: se le van los dos días más viejos.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path

from .archivo import CAMPOS_ESPERA, Aparato, aparatos, escribe_tabla, lee_tabla, ultimo_dato
from .lluvia import DIAS, LUGAR, Dichos, Serie, Sitio, estan_cerca, son_muchos

CERCA = 0.02             # grados, unos 2 km: un código nuevo tan cerca de uno que hoy falta puede ser el mismo, mudado
NOCHES_ESPERA = 3


class CodigosPerdidos(Exception):
    """No se sabe de quién es cada valor: mejor no guardar que guardar dos veces."""


def _lugar(a: Aparato) -> Sitio:
    return a.lat, a.lon


def _es(s: Serie, a: Aparato) -> None:
    """Le pone a la serie el código, el nombre y el lugar con que ya se conocía al aparato."""
    s.codigo, s.punto = a.codigo, replace(s.punto, nombre=a.nombre, sitio=_lugar(a))


def _parte(series: list[Serie], cumple: Callable[[Serie], bool]) -> tuple[list[Serie], list[Serie]]:
    """Las que cumplen y las que no. Pregunta una sola vez por cada una: reconocerla la saca de las que faltan."""
    si: list[Serie] = []
    no: list[Serie] = []
    for s in series:
        (si if cumple(s) else no).append(s)
    return si, no


def _sin(series: list[Serie], fuera: list[Serie]) -> list[Serie]:
    ids = {id(s) for s in fuera}
    return [s for s in series if id(s) not in ids]


@dataclass
class Espera:
    """Un aparato que espera, o que esperó y ya entró: el último día que ya estaba guardado en su lugar y las noches en que vino."""
    desde: str
    noches: set[str]

    def entra(self) -> bool:
        return len(self.noches) >= NOCHES_ESPERA


def _espera(carpeta: Path, hoy: date) -> dict[str, Espera]:
    """Lo anotado en `espera.csv`, sin las noches de hace más de 15 días."""
    hace = (hoy - timedelta(days=DIAS)).isoformat()
    filas = {f["clave"]: Espera(f["desde"], {n for n in f["noches"].split() if n >= hace})
             for f in lee_tabla(carpeta / "espera.csv", CAMPOS_ESPERA)}
    return {k: e for k, e in filas.items() if e.noches}


def vigentes(carpeta: Path, hoy: date) -> dict[str, Aparato]:
    """Los que deberían venir esta noche: los que tienen algún dato en los últimos 15 días y nadie reemplazó.

    A uno lo reemplazaron si junto a él entró otro código y desde entonces no volvió a dar un dato. Sin esto seguiría contando
    dos semanas como un segundo aparato, y los ceros del nuevo quedarían sin dueño.
    """
    todos, ultimo = aparatos(carpeta), ultimo_dato(carpeta, hoy)
    entraron = [(todos[k], e.desde) for k, e in _espera(carpeta, hoy).items() if k in todos and e.entra()]

    def reemplazado(a: Aparato) -> bool:
        return any(b.clave != a.clave and estan_cerca(_lugar(a), _lugar(b), CERCA) and ultimo[a.clave].isoformat() <= desde
                   for b, desde in entraron)
    return {k: todos[k] for k in ultimo if not reemplazado(todos[k])}


class _Noche:
    """El registro propio frente a lo que llegó esta noche."""

    def __init__(self, carpeta: Path, hoy: date) -> None:
        self.carpeta, self.hoy, self.conocidos = carpeta, hoy, aparatos(carpeta)
        self.sin_ver, self.vigentes = dict(self.conocidos), vigentes(carpeta, hoy)
        self.espera = _espera(carpeta, hoy)

    def por_codigo(self, s: Serie) -> bool:
        """¿Tiene el código y el lugar de uno conocido? Si es así, es él."""
        a = self.sin_ver.get(s.clave)
        if a is None or not estan_cerca(s.punto.sitio, _lugar(a), LUGAR):
            return False
        _es(s, self.sin_ver.pop(s.clave))
        return True

    def ya_vino(self, s: Serie) -> bool:
        """¿Es de un aparato que esta noche ya se reconoció en otra serie?"""
        return s.clave in self.conocidos and s.clave not in self.sin_ver

    def borra_repetidos(self, series: list[Serie]) -> list[Serie]:
        """Un código en dos lugares no dice de quién es: esas series siguen como si no lo trajeran."""
        veces = Counter(s.codigo for s in series)
        repetidas = [s for s in series if s.codigo and (veces[s.codigo] > 1 or self.ya_vino(s))]
        for s in repetidas:
            s.codigo = ""
        return repetidas

    def _unico(self, s: Serie, series: list[Serie], grados: float) -> Aparato | None:
        """El aparato que falta por ver en el lugar de `s`, si es uno solo y no hay otra serie que pueda ser él.

        Tampoco si a su lado falta otro que no trae la suya: con las coordenadas redondeadas, los dos pudieron caer en `s`.
        """
        ellos = [a for a in self.sin_ver.values() if estan_cerca(s.punto.sitio, _lugar(a), grados)]
        ellas = [t for t in series for a in ellos if estan_cerca(t.punto.sitio, _lugar(a), grados)]
        return ellos[0] if len(ellas) == len(ellos) == 1 and not self._otro_sin_serie(ellos[0], series, grados) else None

    def _otro_sin_serie(self, a: Aparato, series: list[Serie], grados: float) -> bool:
        cerca = [b for b in self.faltan() if b is not a and estan_cerca(_lugar(a), _lugar(b), LUGAR)]
        return any(not any(estan_cerca(t.punto.sitio, _lugar(b), grados) for t in series) for b in cerca)

    def por_lugar(self, series: list[Serie], grados: float) -> list[Serie]:
        """Reconoce a las que llegaron sin código y son las únicas de su lugar. Devuelve las que quedan sin dueño."""
        parejas = [(s, self._unico(s, series, grados)) for s in series if not s.codigo]
        halladas = [(s, a) for s, a in parejas if a]
        for s, a in halladas:
            _es(s, self.sin_ver.pop(a.clave))
        return _sin(series, [s for s, _ in halladas])

    def faltan(self) -> list[Aparato]:
        """Los que hace poco reportaban y esta noche nadie reconoció."""
        return [a for k, a in self.vigentes.items() if k in self.sin_ver]

    def es_de_aqui(self, s: Serie) -> bool:
        """¿Se conoce su código, o su lugar?"""
        return s.clave in self.conocidos or any(estan_cerca(s.punto.sitio, _lugar(a), LUGAR) for a in self.conocidos.values())

    def es_nueva(self, s: Serie, faltan: list[Aparato]) -> bool:
        """Código y lugar que nadie conoce, y sin uno que falte a su lado."""
        return bool(s.codigo) and not self.es_de_aqui(s) and not any(estan_cerca(s.punto.sitio, _lugar(a), CERCA) for a in faltan)

    def cambio_la_red(self, nuevas: list[Serie], raras: list[Serie], faltan: list[Aparato]) -> bool:
        """¿Son los mismos con otra cara? Aparecen muchos y a la vez faltan otros tantos, o a muchos les cambió el código."""
        nuevas_y_faltan = all(son_muchos(x, len(self.conocidos)) for x in (nuevas, faltan))
        return nuevas_y_faltan or son_muchos(raras, len(self.conocidos))

    def _de_su_lugar(self, s: Serie) -> set[str]:
        """Los que esta noche faltan junto a `s`, y ella misma: su código se pudo conocer en otra parte."""
        return {k for k, a in self.sin_ver.items() if estan_cerca(s.punto.sitio, _lugar(a), CERCA)} | {s.clave}

    def _anota(self, dudosas: list[Serie]) -> None:
        """Apunta la noche y hasta qué día está guardado su lugar. Se mira cada noche: el código viejo pudo venir una vez más."""
        ultimo = ultimo_dato(self.carpeta, self.hoy, 2 * DIAS)
        for s in dudosas:
            e = self.espera.setdefault(s.clave, Espera("", set()))
            e.desde = max([e.desde, *(ultimo[k].isoformat() for k in self._de_su_lugar(s) if k in ultimo)])
            e.noches.add(self.hoy.isoformat())
        if self.espera:
            filas = ((k, e.desde, " ".join(sorted(e.noches))) for k, e in sorted(self.espera.items()))
            escribe_tabla(self.carpeta / "espera.csv", CAMPOS_ESPERA, filas)

    def entran(self, dudosas: list[Serie]) -> list[Serie]:
        """Las que ya se vieron tres noches. Si son muchas a la vez, ninguna.

        Los días que ya estaban guardados en su lugar pueden ser los mismos con el código anterior: `archivo.guarda` no los toma.
        """
        if son_muchos(dudosas, len(self.conocidos)):
            return []
        self._anota(dudosas)
        return [s for s in dudosas if self.espera[s.clave].entra()]


def _la_primera(series: list[Serie], sin_codigo: list[Serie], repetidas: list[Serie], dichos: Dichos) -> list[Serie]:
    """Sin registro propio, el código es lo único que dice quién es quién."""
    malas = sin_codigo + repetidas
    if son_muchos(malas, len(series)):
        raise CodigosPerdidos(f"la primera noche {len(malas)} de {len(series)} series llegaron sin código de aparato, o con uno repetido")
    dichos.di("codigo_repetido", "series traen un código que está en dos lugares, y la primera noche no se guardan", repetidas,
              len(series))
    return _sin(series, repetidas)


def identifica(series: list[Serie], carpeta: Path, hoy: date, dichos: Dichos) -> list[Serie]:
    """Las series que se pueden guardar esta noche, cada una con la clave de siempre."""
    noche = _Noche(carpeta, hoy)
    sin_codigo, _ = _parte(series, lambda s: not s.codigo)
    _, quedan = _parte(series, noche.por_codigo)
    repetidas = noche.borra_repetidos(quedan)
    if not noche.conocidos:
        return _la_primera(series, sin_codigo, repetidas, dichos)
    for grados in (0.0, LUGAR):
        quedan = noche.por_lugar(quedan, grados)
    repetidas += noche.borra_repetidos(quedan)                           # traen el de uno que se acaba de reconocer
    faltan = noche.faltan()
    nuevas, resto = _parte(quedan, lambda s: noche.es_nueva(s, faltan))
    perdidas, dudosas = _parte(resto, lambda s: not s.codigo and noche.es_de_aqui(s))
    if noche.cambio_la_red(nuevas, repetidas + _sin(dudosas, repetidas), faltan):
        dudosas += nuevas
    por_lugar, _ = _parte(sin_codigo + repetidas, lambda s: bool(s.codigo))          # ya tienen el que les dio el registro
    red = len(noche.conocidos)
    dichos.di("faltan_codigos", "aparatos llegaron sin su código, o con uno repetido, y se siguen por el lugar", por_lugar, red)
    dichos.di("sin_dueno", "series sin código en un lugar con más de un aparato no se guardan esta noche", perdidas, red)
    dichos.di("codigos_cambiados", "aparatos con otro código o en otro lugar esperan tres noches", dudosas, red)
    return _sin(series, perdidas + _sin(dudosas, noche.entran(dudosas)))
