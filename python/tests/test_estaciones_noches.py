"""Tres semanas de noches seguidas: que ninguna deje un valor en el día o en el aparato que no es, y que el archivo no se detenga.

Los sitios y los códigos son los del SENAMHI; la lluvia es inventada, así que se sabe qué midió cada aparato cada día. Las capas
se arman con ella y pasan por la corrida entera. La vara es esa lluvia, no lo que diga el programa.
"""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("h5py")
import estaciones_base as B  # noqa: E402

from enso.estaciones import archivo, lluvia, revisa  # noqa: E402

INICIO = dt.date(2027, 1, 1)                                # el último día que ya está guardado al empezar
NOCHES = 20
Capas = tuple[dict[int, list], dict[int, list]]


@pytest.fixture(scope="module")
def red() -> list[lluvia.Serie]:
    """240 aparatos con código: los de sitios con dos y otros que están solos."""
    series = [s for s in lluvia.arma(*B.capas()).series if s.codigo]
    sitios = [s.punto.sitio for s in series]
    return sorted(series, key=lambda s: (-sitios.count(s.punto.sitio), s.clave))[:240]


class Mundo:
    """Lo que llovió de verdad, y las 31 capas que el SENAMHI publica cada día con eso."""

    def __init__(self, red: list[lluvia.Serie], semilla: int = 5) -> None:
        azar = np.random.default_rng(semilla)
        self.red, self.suma = red, lambda siete: siete
        mm = np.where(azar.random((90, len(red))) < 0.5, 0.0, azar.uniform(0.2, 60, (90, len(red)))).round(1)
        self.mm = {INICIO + dt.timedelta(days=i - 45): fila for i, fila in enumerate(mm)}

    def llueve(self, parte: Callable[[int], float], semilla: int = 5) -> None:
        """Cambia la lluvia: `parte(n)` es qué parte de la red la registra el día `n`."""
        azar = np.random.default_rng(semilla)
        for d, fila in self.mm.items():
            moja = azar.random(len(fila)) < parte((d - INICIO).days)
            self.mm[d] = np.where(moja, azar.uniform(0.2, 60, len(fila)), 0.0).round(1)

    def _fila(self, k: int, **propiedades) -> dict:
        p = self.red[k].punto
        return {"geometry": {"coordinates": [p.sitio[1], p.sitio[0]]},
                "properties": {"estacion": p.nombre, "departamen": p.departamento, "provincia": p.provincia, "distrito": p.distrito,
                               **propiedades}}

    def capa(self, dia: dt.date) -> list[dict]:
        return [self._fila(k, prec=float(v)) for k, v in enumerate(self.mm[dia])]

    def semana(self, dia: dt.date) -> list[dict]:
        siete = sum(self.mm[dia - dt.timedelta(days=i)] for i in range(7))
        return [self._fila(k, codigo="#" + s.codigo, precacd=round(float(self.suma(siete[k])), 1)) for k, s in enumerate(self.red)]

    def publica(self, dia: dt.date) -> Capas:
        """Lo que hay en el servidor cuando la capa 1 es `dia`."""
        atras = lambda i: dia - dt.timedelta(days=i - 1)  # noqa: E731
        return ({i: self.capa(atras(i)) for i in range(1, lluvia.DIAS + 1)}, {i: self.semana(atras(i)) for i in range(1, lluvia.SUMAS + 1)})

    def satelite(self, lectura: lluvia.Lectura, hoy: dt.date) -> dt.date:
        """La fecha de la capa 1 con la que más capas se parecen a lo que llovió: eso hace el satélite de verdad."""
        def parecido(ultimo: dt.date) -> int:
            return sum(v == self.mm[ultimo - dt.timedelta(days=i - 1)][k] for k, s in list(enumerate(self.red))[200:] for i, v in de[s.clave].items())
        de = {s.clave: s.mm for s in lectura.series}
        return max((hoy - dt.timedelta(days=k) for k in range(1, 7)), key=parecido)

    def documento(self, carpeta: Path, hasta: dt.date, *_) -> dict:
        self.hasta = hasta
        return {}

    def guardado(self, carpeta: Path) -> tuple[list, dt.date, set]:
        """(los valores que no son lo que llovió ese día en ese aparato, el último día guardado, los días sin algún aparato)."""
        todo = archivo.lluvia(carpeta, INICIO - dt.timedelta(days=30), INICIO + dt.timedelta(days=60))
        fila = {s.clave: k for k, s in enumerate(self.red)}
        ultimo = max(d for d, _ in todo)
        dias = [INICIO + dt.timedelta(days=i) for i in range(1, (ultimo - INICIO).days + 1)]
        faltan = {d for d in dias if sum(x == d for x, _ in todo) < len(self.red)}
        return [(d, k) for (d, k), v in todo.items() if v != self.mm[d][fila[k]]], ultimo, faltan


def _empieza(m: Mundo, carpeta: Path, monkeypatch) -> tuple[Mundo, Path]:
    """Con el archivo ya empezado. El juicio de cada noche no hace falta aquí, y tarda. """
    monkeypatch.setattr(revisa, "documento", m.documento)
    monkeypatch.setattr(revisa, "fecha_por_satelite", lambda lectura, carpeta, hoy: m.satelite(lectura, hoy))
    _corre(carpeta, INICIO, m.publica(INICIO))
    assert m.guardado(carpeta)[:2] == ([], INICIO)
    return m, carpeta


@pytest.fixture
def mundo(red, tmp_path, monkeypatch) -> tuple[Mundo, Path]:
    return _empieza(Mundo(red), tmp_path, monkeypatch)


def _corre(carpeta: Path, dia: dt.date, capas: Capas, atraso: int = 1) -> set[str]:
    """La corrida de la noche siguiente a `dia`."""
    prec, suma = capas
    faltan = {m.format(i=i): None for m, f, n in ((lluvia.CAPA_DIA, prec, lluvia.DIAS), (lluvia.CAPA_SUMA, suma, lluvia.SUMAS))
              for i in range(1, n + 1) if i not in f}
    ahora = dt.datetime.combine(dia + dt.timedelta(days=atraso), dt.time(21), tzinfo=revisa.LIMA)
    return {a.split(":")[0] for a in revisa.corre(carpeta, ahora, B.servidor(prec, suma, faltan), B.sin_red)["avisos"]}


def _dia(n: int) -> dt.date:
    return INICIO + dt.timedelta(days=n)


def _buena(m: Mundo, n: int) -> Capas:
    return m.publica(_dia(n))


def _mezcla(nuevas: Callable[[int], bool], sumas_nuevas: bool) -> Callable[[Mundo, int], Capas]:
    """Leída mientras el SENAMHI corría las capas: unas son de hoy y las demás todavía de ayer."""
    def noche(m: Mundo, n: int) -> Capas:
        (hoy, suma), (ayer, suma_ayer) = m.publica(_dia(n)), m.publica(_dia(n - 1))
        return {i: (hoy if nuevas(i) else ayer)[i] for i in hoy}, suma if sumas_nuevas else suma_ayer
    return noche


def _sin_sumas(cuales: range, noche: Callable[[Mundo, int], Capas] = _buena) -> Callable[[Mundo, int], Capas]:
    def otra(m: Mundo, n: int) -> Capas:
        prec, suma = noche(m, n)
        return prec, {i: v for i, v in suma.items() if i not in cuales}
    return otra


#: Qué pasa cada noche durante tres semanas, y cuántos días de atraso lleva el archivo mientras dura. `None`: no avanza.
SEGUIDAS = {
    "todo bien": (_buena, 0),
    "falta la suma más reciente": (_sin_sumas(range(1, 2)), 0),
    "la capa 1 es de hoy y lo demás de ayer": (_mezcla(lambda i: i == 1, False), 2),
    "tres de hoy y lo demás de ayer": (_mezcla(lambda i: i <= 3, False), 4),
    "la capa 1 es de ayer y lo demás de hoy": (_mezcla(lambda i: i > 1, True), 1),
    "tres de ayer y lo demás de hoy": (_mezcla(lambda i: i > 3, True), 3),
    "la capa 1 es de ayer, lo demás de hoy y sin sumas": (_sin_sumas(range(1, 17), _mezcla(lambda i: i > 1, True)), 1),
    "la capa 1 es de hoy, lo demás de ayer y sin sumas": (_sin_sumas(range(1, 17), _mezcla(lambda i: i == 1, True)), None),
    "los días de hoy y las sumas de ayer": (_mezcla(lambda i: True, False), None),
}


@pytest.mark.parametrize("caso", SEGUIDAS)
def test_la_misma_falla_todas_las_noches_no_guarda_un_dia_por_otro(mundo, caso):
    """La corrida es siempre a la misma hora: lo que pasó una noche puede pasar todas. Antes, a la sexta se guardaba igual."""
    m, carpeta = mundo
    noche, atraso = SEGUIDAS[caso]
    for n in range(1, NOCHES + 1):
        _corre(carpeta, _dia(n), noche(m, n))
        mal, ultimo, _ = m.guardado(carpeta)
        assert (mal, ultimo) == ([], INICIO if atraso is None else max(INICIO, _dia(n - atraso))), n
        assert m.hasta == ultimo, "se juzga hasta donde hay datos: si no, toda la red parece callada"
    _corre(carpeta, _dia(NOCHES + 1), _buena(m, NOCHES + 1))
    mal, ultimo, _ = m.guardado(carpeta)
    assert (mal, ultimo) == ([], _dia(NOCHES + 1))


def _ya_cambiadas(cuantas: int, de: int, desde_la_ultima: bool) -> set[int]:
    return set(range(de - cuantas + 1, de + 1) if desde_la_ultima else range(1, cuantas + 1))


def _al_azar(azar: np.random.Generator) -> Callable[[Mundo, int], Capas]:
    """Dos noches de cada cinco van bien. En las demás el cambio quedó en una capa cualquiera, en un orden cualquiera."""
    if azar.random() < 0.4:
        return _buena
    dias, sumas = (_ya_cambiadas(int(azar.integers(0, n + 1)), n, azar.random() < 0.5) for n in (lluvia.DIAS, lluvia.SUMAS))

    def noche(m: Mundo, n: int) -> Capas:
        (hoy, suma), (ayer, suma_ayer) = m.publica(_dia(n)), m.publica(_dia(n - 1))
        return {i: (hoy if i in dias else ayer)[i] for i in hoy}, {i: (suma if i in sumas else suma_ayer)[i] for i in suma}
    return noche


@pytest.mark.parametrize("semilla", range(3))
def test_un_mes_de_noches_a_medias_al_azar_no_guarda_un_dia_por_otro(mundo, semilla):
    m, carpeta = mundo
    azar = np.random.default_rng(semilla)
    for n in range(1, 31):
        with suppress(archivo.FechaDudosa):
            _corre(carpeta, _dia(n), _al_azar(azar)(m, n))
        assert m.guardado(carpeta)[0] == [], n
    _corre(carpeta, _dia(31), _buena(m, 31))
    assert m.guardado(carpeta) == ([], _dia(31), set())


@pytest.fixture(scope="module")
def red_comun() -> list[lluvia.Serie]:
    """300 sitios elegidos al azar, con los sitios de dos aparatos que de verdad hay. En `red` son la mitad, y cada uno delata la mezcla."""
    todas = [s for s in lluvia.arma(*B.capas()).series if s.codigo]
    sitios = np.random.default_rng(7).permutation(sorted({s.punto.sitio for s in todas}))[:300]
    return sorted((s for s in todas if s.punto.sitio in set(map(tuple, sitios))), key=lambda s: s.clave)


def _a_ratos(semilla: int) -> Callable[[int], float]:
    """Unos días casi no llueve en el país y otros sí."""
    partes = np.random.default_rng(semilla).choice([0.5, 0.2, 0.05, 0.01], 90)
    return lambda n: partes[n]


#: Con más semillas es la prueba larga: `SEMILLAS_SECAS=60 python -m pytest tests/test_estaciones_noches.py -k mes_seco`.
#: De esos 120 meses falla uno, el 32 «seco a ratos», por un valor.
SEMILLAS = range(int(os.environ.get("SEMILLAS_SECAS", 2)))


@pytest.mark.parametrize("clima", ["siempre seco", "seco a ratos"])
@pytest.mark.parametrize("semilla", SEMILLAS)
def test_un_mes_seco_de_noches_a_medias_no_deja_un_dia_por_otro(red_comun, tmp_path, monkeypatch, clima, semilla):
    """En seco casi todo es cero, también lo del día de al lado. Al terminar, y no cada noche: una mala puede costar un dato
    mientras dura (T179), pero dos noches buenas tienen que dejar el archivo como si no hubiera pasado."""
    m, azar = Mundo(red_comun), np.random.default_rng(semilla)
    m.llueve(_a_ratos(semilla) if clima == "seco a ratos" else lambda n: 0.02, semilla)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    for n in range(1, 31):
        with suppress(archivo.FechaDudosa):
            _corre(carpeta, _dia(n), _al_azar(azar)(m, n))
    for n in (31, 32):
        _corre(carpeta, _dia(n), _buena(m, n))
    assert m.guardado(carpeta) == ([], _dia(32), set())


@pytest.mark.parametrize("sumas", [range(0), range(1, 17)], ids=["con sumas", "sin sumas"])
def test_lo_guardado_de_un_dia_seco_no_se_cambia_por_la_lluvia_del_de_al_lado(red_comun, tmp_path, monkeypatch, sumas):
    """Llueve un día sí y otro no, y el SENAMHI se detuvo tras correr las cuatro capas más nuevas. Se comparaban solo los aparatos
    con lluvia en el archivo **y** en la capa: no había ninguno, y la lluvia de cada día se guardaba encima del seco."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.4 if n % 2 else 0.0)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    assert "capas_a_medias" in _corre(carpeta, _dia(1), _sin_sumas(sumas, _mezcla(lambda i: i <= 4, True))(m, 1))
    assert m.guardado(carpeta)[0] == []
    _corre(carpeta, _dia(2), _buena(m, 2))
    assert m.guardado(carpeta) == ([], _dia(2), set())


def test_sin_ninguna_suma_solo_esperan_los_sitios_con_dos_aparatos(mundo):
    """Las sumas son lo único que dice de cuál de los dos es cada valor. Los demás siguen, porque se les conoce por su lugar."""
    m, carpeta = mundo
    for n in range(1, NOCHES + 1):
        _corre(carpeta, _dia(n), _sin_sumas(range(1, 17))(m, n))
    sitios = [s.punto.sitio for s in m.red]
    con_dato = {k for d, k in archivo.lluvia(carpeta, _dia(NOCHES), _dia(NOCHES))}
    assert m.guardado(carpeta)[0] == [] and {s.clave for s in m.red if sitios.count(s.punto.sitio) == 1} <= con_dato


@pytest.mark.parametrize("sumas", [range(0), range(1, 2)], ids=["con sumas", "sin la más reciente"])
def test_un_dia_publicado_dos_veces_no_detiene_el_archivo(mundo, sumas):
    """Se tomaba por una capa de ayer: durante dos semanas no entraba nada, y después todo entraba con un día de menos."""
    m, carpeta = mundo
    m.mm[_dia(3)] = m.mm[_dia(2)]
    for n in range(1, NOCHES + 1):
        _corre(carpeta, _dia(n), _sin_sumas(sumas)(m, n))
        mal, ultimo, _ = m.guardado(carpeta)
        assert mal == [] and (_dia(n) - ultimo).days <= (n == 3), n
    _corre(carpeta, _dia(NOCHES + 1), _buena(m, NOCHES + 1))
    assert m.guardado(carpeta) == ([], _dia(NOCHES + 1), set())


@pytest.mark.parametrize("pierde", range(1, 6))
def test_tras_noches_sin_corrida_y_sin_la_suma_mas_reciente_la_capa_nueva_espera(mundo, pierde):
    """Solo la suma más reciente mira la capa 1. El 28 de diciembre faltó de verdad, después de cuatro noches sin corrida."""
    m, carpeta = mundo
    n = pierde + 1
    _corre(carpeta, _dia(n), _sin_sumas(range(1, 2), _mezcla(lambda i: i == 1, False))(m, n))
    assert m.guardado(carpeta)[:2] == ([], _dia(n - 2))
    _corre(carpeta, _dia(n + 1), _buena(m, n + 1))
    assert m.guardado(carpeta) == ([], _dia(n + 1), set())


def test_si_el_senamhi_suma_de_otra_forma_se_espera_a_corregir_el_lector_y_no_se_pierde_ningun_dia(mundo, monkeypatch):
    """No se puede saber si cambió la fuente o si se leyó a medias. Las capas crudas duran 90 días: se corrige y se releen."""
    m, carpeta = mundo
    m.suma = lambda siete: 1.1 * siete + 0.5
    crudas = {n: _buena(m, n) for n in range(1, NOCHES + 1)}
    for n, capas in crudas.items():
        assert {"sumas_no_cuadran", "capas_a_medias"} <= _corre(carpeta, _dia(n), capas)
        assert m.guardado(carpeta)[:2] == ([], INICIO)
    lee = lluvia.lee_sumas
    monkeypatch.setattr(lluvia, "lee_sumas", lambda r: {s: {c: round((v - 0.5) / 1.1, 1) for c, v in x.items()} for s, x in lee(r).items()})
    for n, capas in crudas.items():
        _corre(carpeta, _dia(n), capas)
    assert m.guardado(carpeta) == ([], _dia(NOCHES), set())


@pytest.mark.parametrize("sumas, avanza", [(range(0), True), (range(1, 17), False)], ids=["con sumas", "sin sumas"])
def test_si_el_senamhi_publica_con_dos_dias_de_atraso(mundo, sumas, avanza):
    """La capa 1 ya no es la de ayer. Con las sumas se sabe que se leyó entera; sin ellas, podría ser una noche a medias."""
    m, carpeta = mundo
    for n in range(1, 6):
        _corre(carpeta, _dia(n), _sin_sumas(sumas)(m, n), atraso=2)
        assert m.guardado(carpeta)[:2] == ([], _dia(n) if avanza else INICIO)


@pytest.mark.parametrize("noche, quedan", [(_mezcla(lambda i: i == 1, False), 14), (_mezcla(lambda i: True, False), 15), (_buena, 15)],
                         ids=["la capa 1 es de hoy", "las sumas son de ayer", "todo bien"])
def test_la_primera_noche_tampoco_guarda_la_capa_que_es_de_otro_dia(red, tmp_path, monkeypatch, noche, quedan):
    """Si no cuadra ninguna, se guardan todas: esperar dejaría la red vacía para siempre, y la fecha la puso el satélite."""
    m = Mundo(red)
    monkeypatch.setattr(revisa, "documento", lambda *a: {})
    monkeypatch.setattr(revisa, "fecha_por_satelite", lambda lectura, carpeta, hoy: m.satelite(lectura, hoy))
    _corre(tmp_path, _dia(5), noche(m, 5))
    dias = {d for d, _ in archivo.lluvia(tmp_path, _dia(-30), _dia(30))}
    assert m.guardado(tmp_path)[0] == [] and len(dias) == quedan
