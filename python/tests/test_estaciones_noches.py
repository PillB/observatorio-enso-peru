"""Tres semanas de noches seguidas: que ninguna deje un valor en el día o en el aparato que no es, y que el archivo no se detenga.

Los sitios y los códigos son los del SENAMHI; la lluvia es inventada, así que se sabe qué midió cada aparato cada día. Las capas
se arman con ella y pasan por la corrida entera. La vara es esa lluvia, no lo que diga el programa.
"""

from __future__ import annotations

import datetime as dt
import os
import shutil
from collections.abc import Callable, Iterator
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
            return sum(v == self.mm[ultimo - dt.timedelta(days=i - 1)][k] for k, s in list(enumerate(self.red))[200:] for i, v in de.get(s.clave, {}).items())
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


#: Qué meses inventados. La prueba larga: `MESES=500:540 python -m pytest tests/test_estaciones_noches.py -k "mes_seco or mes_con_todo"`.
#: Con los de antes del 500, y el 1030, se eligió la regla. Los del 500 al 539 no se miraron hasta tenerla.
MESES = range(*map(int, os.environ.get("MESES", "0:2").split(":")))


@pytest.mark.parametrize("clima", ["siempre seco", "seco a ratos"])
@pytest.mark.parametrize("semilla", MESES)
def test_un_mes_seco_de_noches_a_medias_no_deja_un_dia_por_otro(red_comun, tmp_path, monkeypatch, clima, semilla):
    """En seco casi todo es cero, también lo del día de al lado. Al terminar, y no cada noche: una mala puede costar un dato
    mientras dura (T309), pero dos noches buenas tienen que dejar el archivo como si no hubiera pasado."""
    m, azar = Mundo(red_comun), np.random.default_rng(semilla)
    m.llueve(_a_ratos(semilla) if clima == "seco a ratos" else lambda n: 0.02, semilla)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    for n in range(1, 31):
        with suppress(archivo.FechaDudosa):
            _corre(carpeta, _dia(n), _al_azar(azar)(m, n))
    for n in (31, 32):
        _corre(carpeta, _dia(n), _buena(m, n))
    assert m.guardado(carpeta) == ([], _dia(32), set())


def _en_linea(dia: int) -> set[dt.date]:
    return {_dia(d) for d in range(dia - archivo.DIAS + 1, dia + 1)}


class MesConTodo:
    """Un SENAMHI que falla de todas las formas en un mes: sube un día en cero y lo corrige, publica dos iguales, se detiene unos días y
    los corre de golpe, se queda a medio camino, y le faltan archivos o todas las sumas."""

    def __init__(self, m: Mundo, azar: np.random.Generator) -> None:
        repetido = int(azar.integers(1, 28))
        m.mm[_dia(repetido)] = m.mm[_dia(repetido - 1)]
        self.m, self.azar, self.verdad = m, azar, m.mm
        self.en_linea: set[dt.date] = set()
        self.en_cero = {d: (self._en_cero(d), d + int(azar.integers(1, 4))) for d in range(1, 31) if azar.random() < 0.08}

    def _en_cero(self, d: int) -> np.ndarray:
        return np.where(self.azar.random(len(self.m.red)) < self.azar.choice([1, 0.3, 0.1]), 0.0, self.verdad[_dia(d)])

    def publica(self, noche: int, dia: int) -> Capas:
        """Lo que esa noche habría si la capa 1 es `dia`: un día en cero sigue así hasta que lo corrige."""
        self.m.mm = {**self.verdad, **{_dia(d): mm for d, (mm, hasta) in self.en_cero.items() if noche < hasta}}
        capas = self.m.publica(_dia(dia))
        self.m.mm = self.verdad
        return capas

    def _a_medias(self, nuevas: dict[int, list], viejas: dict[int, list]) -> dict[int, list]:
        ya = _ya_cambiadas(int(self.azar.integers(0, len(nuevas) + 1)), len(nuevas), self.azar.random() < 0.5)
        return {i: (nuevas if i in ya else viejas)[i] for i in nuevas}

    def _con_huecos(self, capas: dict[int, list]) -> dict[int, list]:
        fuera = self.azar.choice(sorted(capas), self.azar.integers(1, 4), replace=False) if self.azar.random() < 0.2 else ()
        return {i: v for i, v in capas.items() if i not in fuera}

    def noches(self) -> Iterator[tuple[int, Capas]]:
        """Las noches en que se corre la revisión, con lo que encuentra. Una de cada doce no se corre."""
        antes, dia, vuelve = self.publica(0, 0), 0, 0
        for n in range(1, 31):
            if n > vuelve and self.azar.random() < 0.1:
                vuelve = n + int(self.azar.integers(1, 5))
            corrio, dia = n > vuelve, n if n > vuelve else dia
            ahora = self.publica(n, dia)
            capas = [self._a_medias(*c) for c in zip(ahora, antes)] if corrio and self.azar.random() < 0.5 else ahora
            antes, (prec, suma) = ahora, map(self._con_huecos, capas)
            if self.azar.random() >= 1 / 12:
                self.en_linea |= _en_linea(dia)
                yield n, (prec, suma if self.azar.random() >= 0.1 else {})


@pytest.mark.parametrize("clima", ["lluvioso", "siempre seco", "seco a ratos"])
@pytest.mark.parametrize("semilla", MESES)
def test_un_mes_con_todo_lo_que_puede_fallar_no_deja_nada_mal(red_comun, tmp_path, monkeypatch, clima, semilla):
    """Cada falla tiene su prueba. Aquí van juntas y al azar, que es como se hallan las que nadie pensó. Solo se perdona el día que
    no estuvo en línea ninguna noche: en el mes 224 el SENAMHI pasa del 16 al 33 sin publicar, y al volver ya no están dos."""
    m = Mundo(red_comun, semilla)
    if clima != "lluvioso":
        m.llueve(_a_ratos(semilla) if clima == "seco a ratos" else lambda n: 0.02, semilla)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    senamhi = MesConTodo(m, np.random.default_rng(semilla))
    for n, capas in senamhi.noches():
        with suppress(archivo.FechaDudosa):
            _corre(carpeta, _dia(n), capas)
    for n in (33, 34):
        _corre(carpeta, _dia(n), senamhi.publica(n, n))
    mal, ultimo, a_medias = m.guardado(carpeta)
    assert (mal, ultimo, a_medias & (senamhi.en_linea | _en_linea(33) | _en_linea(34))) == ([], _dia(34), set())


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


def _en_cero(parte: float) -> Callable[[Mundo], np.ndarray]:
    return lambda m: np.where(np.random.default_rng(1).random(len(m.red)) < parte, 0.0, m.mm[_dia(1)])


@pytest.mark.parametrize("sumas", [range(0), range(1, 2)], ids=["con sumas", "sin la más reciente"])
@pytest.mark.parametrize("llovio, guardado", [(0.4, _en_cero(1)), (0.4, _en_cero(0.3)), (0.4, _en_cero(0.1)), (0.0, lambda m: m.mm[INICIO])],
                         ids=["todo en cero", "3 de cada 10 en cero", "1 de cada 10 en cero", "fue seco y quedó la lluvia de al lado"])
def test_un_dia_que_quedo_mal_se_corrige_en_la_primera_noche_buena(red_comun, tmp_path, monkeypatch, sumas, llovio, guardado):
    """El SENAMHI sube un día a medias y lo corrige después, o una noche mala dejó la lluvia del de al lado. Como la capa ya no
    decía lo mismo que el archivo, se apartaba todas las noches y el día quedaba mal para siempre."""
    m = Mundo(red_comun)
    m.llueve(lambda n: llovio if n == 1 else 0.4)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    _corre(carpeta, _dia(1), _buena(m, 1))
    malo = guardado(m)
    archivo.guarda(carpeta, [lluvia.Serie(s.clave, s.punto, {1: float(malo[k])}) for k, s in enumerate(m.red)], _dia(1))
    assert m.guardado(carpeta)[0] != []
    assert "capas_a_medias" not in _corre(carpeta, _dia(2), _sin_sumas(sumas)(m, 2))
    assert m.guardado(carpeta)[:2] == ([], _dia(2))


@pytest.mark.parametrize("atraso", [1, 3], ids=["al día", "detenido"])
@pytest.mark.parametrize("sumas, entra", [(range(0), True), (range(1, 17), False)], ids=["con sumas", "sin sumas"])
def test_si_el_archivo_contradice_a_tantas_como_confirma_deciden_las_sumas(red_comun, tmp_path, monkeypatch, sumas, entra, atraso):
    """El día 1 quedó en cero y no se corrió en doce noches: de lo guardado solo siguen en línea el 0, que coincide, y el 1 ya corregido.
    Se rechazaba todo, y a la noche siguiente el día 1 ya no se podía corregir."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    bien, m.mm = m.mm, {**m.mm, _dia(1): np.zeros(len(m.red))}
    _corre(carpeta, _dia(1), _buena(m, 1))
    m.mm = bien
    antes = archivo.lluvia(carpeta, INICIO, _dia(20))
    _corre(carpeta, _dia(14), _sin_sumas(sumas)(m, 14), atraso)
    assert m.guardado(carpeta) == ([], _dia(14), set()) if entra else archivo.lluvia(carpeta, INICIO, _dia(20)) == antes


@pytest.mark.parametrize("sumas", ["faltan las de esas capas", "sin sumas"])
@pytest.mark.parametrize("viejas", [1, 2, 3])
@pytest.mark.parametrize("paro, noche", [(1, 3), (2, 4), (1, 5)])
def test_una_capa_vieja_se_reconoce_en_la_misma_lectura(red_comun, tmp_path, monkeypatch, paro, noche, viejas, sumas):
    """Dos noches sin guardar, y las primeras capas siguen siendo las de antes. Ese día no está en el archivo, sí más atrás en la
    misma lectura: bastaba que faltara la suma más reciente para que entrara con otra fecha, aun con mucha lluvia."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    (hoy, suma), (antes, _) = _buena(m, noche), _buena(m, paro)
    faltan = range(1, viejas + 1) if sumas != "sin sumas" else range(1, 17)
    capas = {i: (antes if i <= viejas else hoy)[i] for i in hoy}, {i: v for i, v in suma.items() if i not in faltan}
    assert "capas_a_medias" in _corre(carpeta, _dia(noche), capas)
    assert m.guardado(carpeta)[0] == []
    _corre(carpeta, _dia(noche + 1), _buena(m, noche + 1))
    assert m.guardado(carpeta) == ([], _dia(noche + 1), set())


def test_una_capa_casi_seca_no_corrige_a_un_dia_con_lluvia_por_una_sola_semana(red_comun, tmp_path, monkeypatch):
    """Las sumas ya son de hoy, y de los días solo el de la capa 15. Llovió en siete aparatos el día viejo, y en uno o ninguno
    los otros que cambian: tan pocos no alcanzan a descuadrar la semana, y los siete quedaban en cero para siempre. Salió del mes 437."""
    m, azar = Mundo(red_comun), np.random.default_rng(1)
    for n in range(-20, 3):
        mojados = {-6: 0, -12: 1}.get(n, 7)
        m.mm[_dia(n)] = np.zeros(len(m.red))
        m.mm[_dia(n)][azar.choice(len(m.red), mojados, replace=False)] = azar.uniform(1, 60, mojados).round(1)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    _corre(carpeta, _dia(1), _buena(m, 1))
    (hoy, suma), (ayer, _) = _buena(m, 2), _buena(m, 1)
    _corre(carpeta, _dia(2), ({**ayer, 15: hoy[15]}, suma))
    assert m.guardado(carpeta)[0] == []


@pytest.mark.parametrize("mojados, mal", [(4, set()), (5, {1})])
def test_una_capa_se_juzga_desde_cinco_aparatos_con_lluvia(mojados, mal):
    leido = {(1, str(k)): 0.0 for k in range(9)}
    guardado = {(INICIO, str(k)): float(k < mojados) for k in range(9)}
    assert archivo._compara(leido, INICIO, guardado) == (set(), mal)
    capa = {(1, str(k)): float(k < mojados) for k in range(9)}
    assert archivo._casi_secas(capa) == {1} - mal


def test_un_dia_seco_atado_por_las_sumas_entra_aunque_otra_capa_quede_a_medias(red_comun, tmp_path, monkeypatch):
    """La 15 sigue siendo la de ayer y su semana no cuadra. El día nuevo casi no llovió: el archivo no lo contradice y sus sumas sí
    cuadran, así que no tiene por qué esperar."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.0 if n == 1 else 0.4)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    prec, suma = _buena(m, 1)
    assert "capas_a_medias" in _corre(carpeta, _dia(1), ({**prec, 15: _buena(m, 0)[0][15]}, suma))
    assert m.guardado(carpeta) == ([], _dia(1), set())


def test_sin_la_ultima_semana_no_se_da_por_buena_la_lectura_entera(red_comun, tmp_path, monkeypatch):
    """Cuadran las semanas 1 a 8, que no miran la capa 15. Esa sigue siendo la de ayer."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    prec, suma = _sin_sumas(range(9, 10))(m, 1)
    assert "capas_a_medias" in _corre(carpeta, _dia(1), ({**prec, 15: _buena(m, 0)[0][15]}, suma))
    assert m.guardado(carpeta) == ([], _dia(1), set())


def test_si_falta_la_capa_de_detras_se_mira_el_archivo(red_comun, tmp_path, monkeypatch):
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    prec, _ = _buena(m, 1)
    _corre(carpeta, _dia(1), ({i: v for i, v in prec.items() if i != 2}, {}))
    assert m.guardado(carpeta)[:2] == ([], _dia(1))


def test_la_capa_mas_vieja_se_reconoce_aunque_su_dia_ya_no_este_en_linea(red_comun, tmp_path, monkeypatch):
    """El SENAMHI paró cuatro días y la capa 15 no se corrió: trae un día de hace más de quince, que solo está en el archivo."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    _corre(carpeta, _dia(1), _buena(m, 1))
    assert "capas_a_medias" in _corre(carpeta, _dia(5), ({**_buena(m, 5)[0], 15: _buena(m, 1)[0][15]}, {}))
    assert m.guardado(carpeta)[0] == []


def test_sin_sumas_un_dia_seco_detiene_el_archivo_y_al_volver_las_sumas_no_falta_ninguno(red_comun, tmp_path, monkeypatch):
    """El costo de pedir prueba (T309): un día seco no se distingue de una capa vieja, y los de encima se comparan con él. Se avisa
    cada noche, nada queda mal, y con las sumas entra todo lo que esperaba."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.0 if n == 2 else 0.4)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    for n in range(1, 13):
        avisos = _corre(carpeta, _dia(n), _sin_sumas(range(1, 17))(m, n))
        assert m.guardado(carpeta)[:2] == ([], _dia(min(n, 1))) and ("capas_a_medias" in avisos) == (n > 1), n
    _corre(carpeta, _dia(13), _buena(m, 13))
    assert m.guardado(carpeta) == ([], _dia(13), set())


def test_un_dia_subido_en_cero_no_entra_como_el_siguiente(red_comun, tmp_path, monkeypatch):
    """El SENAMHI subió el día 1 en cero, lo corrigió al otro día y dejó la capa 1 sin correr. Falta la suma más reciente."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    prec, suma = _sin_sumas(range(1, 2))(m, 2)
    en_cero = [{**f, "properties": {**f["properties"], "prec": 0.0}} for f in prec[1]]
    assert "capas_a_medias" in _corre(carpeta, _dia(2), ({**prec, 1: en_cero}, suma))
    assert m.guardado(carpeta)[0] == []
    _corre(carpeta, _dia(3), _buena(m, 3))
    assert m.guardado(carpeta) == ([], _dia(3), set())


def test_la_correccion_entra_aunque_el_senamhi_se_haya_detenido(red_comun, tmp_path, monkeypatch):
    """La capa 1 no es de ayer, pero cuadran todas las sumas y las demás coinciden: es una sola lectura. Se apartaba cada noche, y a
    los 15 días la corrección ya no estaba en línea."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    m.mm = {**m.mm, _dia(-3): _en_cero(0.3)(m)}
    corregida = _buena(m, 0)
    assert "capas_a_medias" not in _corre(carpeta, INICIO, corregida, atraso=4)
    assert m.guardado(carpeta) == ([], INICIO, set())


@pytest.mark.parametrize("sumas", [range(1, 2), range(1, 17)], ids=["sin la suma más reciente", "sin sumas"])
def test_la_capa_de_ayer_no_entra_como_de_hoy_aunque_ayer_casi_no_llovio(red_comun, tmp_path, monkeypatch, sumas):
    """Con tres aparatos mojados no se veía que la capa 1 repite a la 2, y sin la suma más reciente nada más la mira."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.0 if n == 0 else 0.4)
    m.mm[INICIO][:3] = 5.0
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    _corre(carpeta, _dia(1), _sin_sumas(sumas, _mezcla(lambda i: i > 1, True))(m, 1))
    assert m.guardado(carpeta)[:2] == ([], INICIO)
    _corre(carpeta, _dia(2), _buena(m, 2))
    assert m.guardado(carpeta) == ([], _dia(2), set())


@pytest.mark.parametrize("sumas_nuevas", [lambda i, b: True, lambda i, b: i > b], ids=["sumas de hoy", "sumas a la par"])
@pytest.mark.parametrize("b", [1, 4])
def test_si_falta_el_dia_de_detras_y_no_esta_guardado_la_capa_nueva_espera(red_comun, tmp_path, monkeypatch, b, sumas_nuevas):
    """El SENAMHI corre las capas de la última a la primera y se detuvo al rehacer una, que falta. La noche anterior no corrió."""
    m, carpeta = _empieza(Mundo(red_comun), tmp_path, monkeypatch)
    (hoy, suma), (ayer, suma_ayer) = _buena(m, 2), _buena(m, 1)
    prec = {i: (ayer if i <= b else hoy)[i] for i in hoy if i != b + 1}
    _corre(carpeta, _dia(2), (prec, {i: (suma if sumas_nuevas(i, b) else suma_ayer)[i] for i in suma}))
    assert m.guardado(carpeta)[0] == []
    _corre(carpeta, _dia(3), _buena(m, 3))
    assert m.guardado(carpeta) == ([], _dia(3), set())


@pytest.mark.parametrize("clima", ["lluvioso", "seco a ratos"])
@pytest.mark.parametrize("sumas", [range(0), range(1, 17)], ids=["con sumas", "sin sumas"])
def test_si_el_senamhi_para_dos_dias_y_al_volver_se_queda_a_medio_camino(red_comun, tmp_path, monkeypatch, clima, sumas):
    """Lo que queda sin correr es de hace tres días, no de ayer. Sin sumas, cada capa se distinguía de la de detrás y entraba con la
    fecha de otro día: quedaba tanto mal que la noche siguiente ya no se reconocía el archivo."""
    m = Mundo(red_comun)
    if clima == "seco a ratos":
        m.llueve(_a_ratos(3), 3)
    m, carpeta = _empieza(m, tmp_path / "a", monkeypatch)
    (hoy, suma), (viejas, _) = _buena(m, 3), _buena(m, 0)
    for k in range(1, 15):
        copia = shutil.copytree(carpeta, tmp_path / str(k))
        with suppress(archivo.FechaDudosa):
            _corre(copia, _dia(3), _sin_sumas(sumas, lambda *_, k=k: ({i: (hoy if i > k else viejas)[i] for i in hoy}, suma))(m, 3))
        mal = m.guardado(copia)[0]
        assert mal == [] or clima == "seco a ratos" and sumas, "en seco y sin ninguna suma puede quedar mal una noche (T309)"
        _corre(copia, _dia(4), _buena(m, 4))
        assert m.guardado(copia) == ([], _dia(4), set()), k


@pytest.mark.parametrize("sumas", [range(0), range(1, 8), range(1, 17)], ids=["con sumas", "faltan siete sumas", "sin sumas"])
def test_si_lo_guardado_contradice_la_fecha_no_entra_ninguna_capa(red_comun, tmp_path, monkeypatch, sumas):
    """En seco, y con el SENAMHI detenido nueve días, el archivo no alcanza para poner la fecha. Si el satélite se equivoca, la capa más
    vieja entraba sin mirar que lo guardado decía otra cosa."""
    m, azar = Mundo(red_comun), np.random.default_rng(1)
    m.llueve(lambda n: 0.0)
    for n in range(-13, 1):                                          # seis mojados al día; la capa más vieja, la del -14, viene en cero
        m.mm[_dia(n)][azar.choice(len(m.red), 6, replace=False)] = azar.uniform(1, 60, 6).round(1)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    monkeypatch.setattr(m, "satelite", lambda lectura, hoy: hoy - dt.timedelta(days=1))
    _corre(carpeta, _dia(9), _sin_sumas(sumas)(m, 0))
    assert m.guardado(carpeta)[:2] == ([], INICIO)


def test_un_dia_repetido_justo_donde_se_detuvo_el_cambio_no_une_las_dos_partes(red_comun, tmp_path, monkeypatch):
    """Las capas 1 a 8 son de hoy y las demás de ayer. Los dos días del borde llovió igual, así que la semana que los junta cuadra y
    unía las nuevas con las viejas: siete días nuevos entraban con un día de menos. Las semanas de al lado no cuadran."""
    m = Mundo(red_comun)
    m.mm[INICIO] = m.mm[_dia(-1)]
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    hoy, ayer = _buena(m, 8), _buena(m, 7)                           # tras siete noches sin corrida
    _corre(carpeta, _dia(8), tuple({i: (h if i <= 8 else a)[i] for i in h} for h, a in zip(hoy, ayer)))
    assert m.guardado(carpeta)[0] == []


def test_una_capa_seca_de_hace_dias_no_borra_la_mas_vieja_de_las_guardadas(red_comun, tmp_path, monkeypatch):
    """El SENAMHI paró cuatro días y le quedó la capa 15 sin correr; ese día viejo fue seco. Mañana ese día ya no está en línea, así
    que los ceros quedaban para siempre."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.0 if n == -14 else 0.4)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    (hoy, _), (viejas, _) = _buena(m, 5), _buena(m, 0)
    _corre(carpeta, _dia(5), ({**hoy, 15: viejas[15]}, {}))
    assert m.guardado(carpeta)[0] == []


@pytest.mark.parametrize("sumas, atraso", [(range(0), 0), (range(1, 2), 1), (range(1, 17), 9)], ids=["con sumas", "sin la más reciente", "sin sumas"])
def test_en_seco_el_archivo_sigue_con_un_dia_de_atraso_a_lo_mas(red_comun, tmp_path, monkeypatch, sumas, atraso):
    """Lo que cuesta pedir una prueba de la fecha: con casi todo en cero, la capa 1 espera a la noche siguiente."""
    m = Mundo(red_comun)
    m.llueve(lambda n: 0.5 if n < -5 else 0.005)
    m, carpeta = _empieza(m, tmp_path, monkeypatch)
    for n in range(1, 9):
        _corre(carpeta, _dia(n), _sin_sumas(sumas)(m, n))
        mal, ultimo, _ = m.guardado(carpeta)
        assert mal == [] and (_dia(n) - ultimo).days <= atraso, n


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
