"""De quién es cada valor cuando el SENAMHI cambia, corta o deja de mandar los códigos.

Cada caso parte de las capas reales del 24-12-2026 y rompe una cosa. La vara es siempre la misma y no usa el código que se
prueba: tras una noche mala y una buena, el archivo tiene que ser igual al de dos noches buenas.
"""

from __future__ import annotations

import copy
import itertools
import json
import random
import shutil
import time
from collections import Counter
from collections.abc import Iterable
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("numpy")
pytest.importorskip("h5py")
import estaciones_base as B  # noqa: E402

from enso.estaciones import archivo, lluvia, registro, revisa  # noqa: E402

DESDE = B.ULTIMO - timedelta(days=30)


# --- Lo que puede cambiar en la fuente -------------------------------------------------------------------------------------

def _codigo(cambia):
    def rompe(prec, suma):
        for r in (r for v in suma.values() for r in v):
            r["properties"]["codigo"] = cambia(r["properties"]["codigo"])
    return rompe


def _lugar(que: str, decimales: int, mueve: float = 0.0):
    def rompe(prec, suma):
        for r in (r for familia in {"dias": [prec], "sumas": [suma], "todo": [prec, suma]}[que] for v in familia.values() for r in v):
            r["geometry"]["coordinates"] = [round(x + mueve, decimales) for x in r["geometry"]["coordinates"][:2]]
    return rompe


def _sumas(filtra):
    def rompe(prec, suma):
        suma.update({i: filtra(v) for i, v in suma.items()})
    return rompe


def _corre_codigos(prec, suma):
    """El código de una fila en la séptima siguiente, como una tabla mal pegada."""
    for v in suma.values():
        codigos = [r["properties"]["codigo"] for r in v]
        for r, c in zip(v, codigos[7:] + codigos[:7]):
            r["properties"]["codigo"] = c


def _sin_capas(cuales: range):
    return lambda prec, suma: [suma.pop(i, None) for i in cuales]


def _red_nueva(prec, suma):
    """Otro inventario: todo a 300 metros y con otros códigos. Sin mirar qué falta, son 650 pluviómetros nuevos."""
    _lugar("todo", 5, 0.003)(prec, suma)
    _codigo(lambda c: "9" + c.lstrip("#"))(prec, suma)


NUEVOS = 539             # valores que trae de nuevo una noche buena
#: Qué se rompe, qué avisa la noche mala y cuántos de los valores nuevos se guardan esa misma noche. `None`: ninguno, y la
#: corrida falla.
CASOS = {
    "sin código": (_codigo(lambda c: ""), {"faltan_codigos", "sin_dueno"}, 511),
    "con prefijo": (_codigo(lambda c: "#SENAMHI-" + c.lstrip("#")), {"codigos_cambiados"}, None),
    "en minúsculas": (_codigo(str.lower), {"codigos_cambiados"}, 410),
    "código cortado a cuatro": (_codigo(lambda c: c[:5]), {"codigo_repetido"}, None),
    "códigos corridos siete filas": (_corre_codigos, {"codigos_cambiados"}, None),
    "sumas cortadas a 300 filas": (_sumas(lambda v: v[:300]), {"faltan_codigos"}, 528),
    "sumas sin el sur": (_sumas(lambda v: [r for r in v if r["geometry"]["coordinates"][1] > -12]), {"faltan_codigos"}, 532),
    "sumas sin los automáticos": (_sumas(lambda v: [r for r in v if len(r["properties"]["codigo"]) == 7]), {"faltan_codigos"}, 532),
    "ninguna suma": (_sin_capas(range(1, 17)), {"capa_sin_respuesta", "faltan_codigos", "sin_dueno"}, 511),
    "sin las sumas 1 a 6": (_sin_capas(range(1, 7)), {"capa_sin_respuesta"}, 514),
    "sin las sumas 5 a 12": (_sin_capas(range(5, 13)), {"capa_sin_respuesta"}, 539),
    "sumas a 4 decimales": (_lugar("sumas", 4), {"faltan_codigos", "sin_dueno"}, 506),
    "días a 4 decimales": (_lugar("dias", 4), {"faltan_codigos", "sin_dueno"}, 458),
    "todo a 4 decimales": (_lugar("todo", 4), {"faltan_codigos"}, 535),
    "todo movido 300 metros": (_lugar("todo", 5, 0.003), {"codigos_cambiados"}, None),
    "otro inventario": (_red_nueva, {"codigos_cambiados"}, None),
}


def _hace(antes: int) -> tuple[dict[int, list], dict[int, list]]:
    """Las capas que el servidor mostraba `antes` días atrás, sin las que a esa altura ya no se pueden rehacer."""
    prec, suma = B.capas()
    for _ in range(antes):
        prec, suma = B.corre_un_dia_antes(prec, suma)
    return prec, suma


def _servidor(prec: dict[int, list], suma: dict[int, list]) -> tuple[revisa.Trae, set[str]]:
    """El servidor con esas capas y sin las demás, y el aviso que saldrá por cada una que falta."""
    familias = ((lluvia.CAPA_DIA, prec, lluvia.DIAS), (lluvia.CAPA_SUMA, suma, lluvia.SUMAS))
    faltan = {m.format(i=i) for m, f, n in familias for i in range(1, n + 1) if i not in f}
    return B.servidor(prec, suma, dict.fromkeys(faltan)), {f"capa_sin_respuesta: {x}" for x in faltan}


def _noche(carpeta: Path, antes: int, rompe=None) -> set[str]:
    """La corrida de `antes` días atrás. Devuelve sus avisos, sin contar los de las capas que ya no se pueden rehacer."""
    prec, suma = _hace(antes)
    _, normales = _servidor(prec, suma)
    if rompe:
        rompe(prec, suma)
    doc = revisa.corre(carpeta, B.AHORA - timedelta(days=antes), _servidor(prec, suma)[0], B.sin_red)
    return {a.split(":")[0] for a in doc["avisos"] if a not in normales and not a.startswith(("satelite", "se_repite"))}


def _valores(carpeta: Path) -> dict[tuple[date, str], float]:
    return archivo.lluvia(carpeta, DESDE, B.ULTIMO)


def _distinto(uno: dict, otro: dict) -> list[tuple]:
    """Las primeras diferencias. Comparar los 6.000 valores con un solo `==` deja a pytest minutos dibujando la diferencia."""
    return [(k, uno.get(k), otro.get(k)) for k in sorted(set(uno) | set(otro)) if uno.get(k) != otro.get(k)][:5]


def _red(carpeta: Path) -> dict[str, tuple]:
    """Los aparatos con su lugar a tres decimales: el que se estrena una noche de 4 decimales queda a 5 metros."""
    return {k: (a.nombre, round(a.lat, 3), round(a.lon, 3)) for k, a in archivo.aparatos(carpeta).items()}


@pytest.fixture(scope="module")
def dos_noches(tmp_path_factory):
    """El archivo tras la primera noche, tras la segunda y tras la tercera, sin ningún tropiezo."""
    raiz = tmp_path_factory.mktemp("noches")
    una = B.con_satelite(raiz / "una")
    assert _noche(una, 2) == set()
    dos = shutil.copytree(una, raiz / "dos")
    assert _noche(dos, 1) == set()
    tres = shutil.copytree(dos, raiz / "tres")
    assert _noche(tres, 0) == set()
    return una, dos, tres


@pytest.mark.parametrize("caso", CASOS)
def test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre(tmp_path, dos_noches, caso):
    rompe, avisos, salva = CASOS[caso]
    una, dos, tres = dos_noches
    carpeta = shutil.copytree(una, tmp_path / "a")
    if salva is None:
        with pytest.raises(revisa.SinDatos, match="solo se sabe de qué aparato son .*" + "".join(avisos)):
            _noche(carpeta, 1, rompe)
        assert _distinto(_valores(carpeta), _valores(una)) == _distinto(_red(carpeta), _red(una)) == []
    else:
        assert _noche(carpeta, 1, rompe) == avisos
        nuevos, buenos = (_valores(c).items() - _valores(una).items() for c in (carpeta, dos))
        assert sorted(nuevos - buenos)[:5] == [] and (len(nuevos), len(buenos)) == (salva, NUEVOS)       # nada inventado
        assert sorted(_red(carpeta).items() - _red(dos).items())[:5] == []
    _noche(carpeta, 0)
    assert _distinto(_valores(carpeta), _valores(tres)) == _distinto(_red(carpeta), _red(tres)) == []


# --- La primera noche, sin registro ---------------------------------------------------------------------------------------

def test_la_primera_noche_sin_codigos_falla_y_no_empieza_un_archivo_por_nombres(tmp_path, monkeypatch, capsys):
    carpeta = B.con_satelite(tmp_path / "a")
    prec, suma = B.capas()
    CASOS["sin código"][0](prec, suma)
    monkeypatch.setattr(revisa, "red", lambda cliente: B.servidor(prec, suma))
    assert revisa.main(["--archivo", str(carpeta), "--salida", str(tmp_path / "p.json")]) == 2
    assert "CodigosPerdidos: la primera noche 652 de 652 series llegaron sin código" in capsys.readouterr().err
    assert not (carpeta / "aparatos.csv").exists() and not (tmp_path / "p.json").exists()


# --- Lo que espera tres noches ---------------------------------------------------------------------------------------------

def _serie(codigo: str, lat: float, lon: float, mm: float = 1.0) -> lluvia.Serie:
    return lluvia.Serie(codigo, lluvia.Punto((lat, lon), f"E{codigo}", "", "", "", mm), {i: mm for i in range(1, 16)})


HOY = date(2026, 12, 24)
CONOCIDOS = [(f"1{k:03d}", -10.0, -75.0 - k / 10) for k in range(100)]


def _con_registro(carpeta: Path) -> Path:
    archivo.guarda(carpeta, [_serie(*c) for c in CONOCIDOS], HOY - timedelta(days=1))
    return carpeta


def _reconoce(carpeta: Path, series: list[lluvia.Serie], noche: int = 0) -> tuple[dict[str, int], lluvia.Dichos]:
    """Clave y cuántos días se guardan de cada serie reconocida."""
    dichos = lluvia.Dichos([], [])
    salen = registro.identifica(series, carpeta, HOY + timedelta(days=noche), dichos)
    return {s.clave: len(s.mm) for s in salen}, dichos


def test_un_aparato_nuevo_en_un_lugar_nuevo_entra_la_misma_noche_con_sus_quince_dias(tmp_path):
    carpeta = _con_registro(tmp_path)
    salen, dichos = _reconoce(carpeta, [_serie(*c) for c in CONOCIDOS] + [_serie("nuevo", -5, -80)])
    assert salen["nuevo"] == 15 and len(salen) == 101 and dichos == lluvia.Dichos([], [])


def _dias_con(guardado, quien, mm):
    return {d for (d, k), v in guardado.items() if (k, v) == (quien, mm)}


@pytest.mark.parametrize("quien, lat, lon", [
    ("otro", -10.0, -75.0),            # otro código en el lugar del 1000
    ("otro", -10.0009, -75.0),         # a 100 metros sigue siendo su lugar
    ("1000", -10.05, -75.0)])          # el 1000, a 5 kilómetros
def test_un_codigo_que_no_calza_espera_tres_noches_y_trae_solo_los_dias_que_no_estaban(tmp_path, quien, lat, lon):
    """La cuarta noche entraban los 15 días, también los ya guardados en ese lugar con el código anterior."""
    carpeta, demas = _con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS[1:]]
    antes = archivo.lluvia(carpeta, HOY - timedelta(days=60), HOY)
    noches = []
    for n in (0, 0, 1, 4, 5, 6):                                           # la primera se repite: cuenta una vez
        ultimo, dichos = HOY + timedelta(days=n - 1), lluvia.Dichos([], [])
        salen = registro.identifica(demas + [_serie(quien, lat, lon, 2.0)], carpeta, HOY + timedelta(days=n), dichos)
        noches.append(quien in {s.clave for s in salen})
        assert dichos.avisos == [] and len(salen) >= 99
        archivo.guarda(carpeta, salen, ultimo)
    assert noches == [False, False, False, True, True, True]
    suyos = _dias_con(archivo.lluvia(carpeta, HOY - timedelta(days=60), ultimo), quien, 2.0)
    assert suyos == {HOY + timedelta(days=k) for k in range(6)}            # del día siguiente al último guardado en adelante
    assert antes.items() <= archivo.lluvia(carpeta, HOY - timedelta(days=60), ultimo).items()


@pytest.mark.parametrize("viejo_tambien", [{1}, {1, 2}, {2}])
def test_si_el_codigo_viejo_sale_mientras_el_nuevo_espera_no_se_guarda_un_dia_dos_veces(tmp_path, viejo_tambien):
    """La primera noche salían los dos y el tope quedaba vacío: a la tercera entraban 12 días ya guardados con el código viejo."""
    carpeta, demas = _con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS[1:]]
    for n in range(1, 8):
        viejo = [_serie("1000", -10.0, -75.0)] if n in viejo_tambien else []
        nuevo = [_serie("otro", -10.0, -75.0, 2.0)] if n != 2 or viejo_tambien != {2} else []
        salen = registro.identifica(demas + viejo + nuevo, carpeta, HOY + timedelta(days=n), lluvia.Dichos([], []))
        archivo.guarda(carpeta, salen, HOY + timedelta(days=n - 1))
    dias = Counter(d for d, k in archivo.lluvia(carpeta, HOY - timedelta(days=60), HOY + timedelta(days=9)) if k in ("1000", "otro"))
    assert set(dias.values()) == {1} and max(dias) == HOY + timedelta(days=6)


@pytest.mark.parametrize("quien, queda", [("1000", 1.0), ("nadie", None)])
def test_un_codigo_en_dos_lugares_no_mezcla_dos_aparatos(tmp_path, quien, queda):
    """A la cuarta noche la segunda serie pisaba los valores y el lugar de la verdadera."""
    carpeta = _con_registro(tmp_path)
    propio = [_serie("1000", -10.0, -75.0)] if queda else [_serie(quien, -1, -70)]
    for n in range(6):
        series = [_serie(*c) for c in CONOCIDOS[1:]] + propio + [_serie(quien, -3, -72, 9.0)]
        dichos = lluvia.Dichos([], [])
        salen = registro.identifica(series, carpeta, HOY + timedelta(days=n), dichos)
        assert [x.split(":")[0] for x in dichos.notas] == ["codigo_repetido"]
        archivo.guarda(carpeta, salen, HOY + timedelta(days=n - 1))
    assert {v for (_, k), v in archivo.lluvia(carpeta, HOY - timedelta(days=60), HOY + timedelta(days=9)).items() if k == quien} == ({queda} - {None})
    vacia = tmp_path / "primera"
    assert len(registro.identifica(series, vacia, HOY, lluvia.Dichos([], []))) == 99


def _verdad(semilla):
    """Lluvia inventada por día (0 es HOY) y aparato."""
    azar = np.random.default_rng(semilla)
    return {(d, k): round(float(azar.uniform(1, 60)), 1) for d in range(-35, 30) for k in range(100)}


def _capas(verdad, dia, vieja=False):
    """Lo que publica el SENAMHI ese día. Con `vieja`, la capa 1 sigue siendo la del día anterior."""
    return [lluvia.Serie(c[0], lluvia.Punto(c[1:], c[0], "", "", "", 0.0),
                         {i: verdad[dia - i + 1 - (vieja and i == 1), k] for i in range(1, 16)}) for k, c in enumerate(CONOCIDOS)]


def _sin_capas(series, malas):
    for s in series:
        for i in malas:
            del s.mm[i]


def _fila(codigo):
    return next(k for k, c in enumerate(CONOCIDOS) if lluvia.Serie(c[0], lluvia.Punto(c[1:], c[0], "", "", "", 0.0), {}).clave == codigo)


def test_la_capa_de_ayer_con_la_fecha_de_hoy_no_se_queda_en_el_archivo(tmp_path):
    """Una noche leída cuando solo faltaba renovar la capa 1: entraba como el día nuevo, y la buena ya no entraba nunca."""
    verdad = _verdad(1)
    for dia, vieja in ((0, False), (1, True), (2, False)):
        ultimo, series = HOY + timedelta(days=dia), _capas(verdad, dia, vieja)
        malas = archivo.capas_corridas(series, tmp_path, ultimo)
        assert malas == ([1] if vieja else [])
        _sin_capas(series, malas)
        archivo.guarda(tmp_path, series, ultimo)
    todo = archivo.lluvia(tmp_path, HOY - timedelta(days=30), HOY + timedelta(days=5))
    assert todo == {(HOY + timedelta(days=d), CONOCIDOS[k][0]): v for (d, k), v in verdad.items() if -14 <= d <= 2}


@pytest.mark.parametrize("dias, sin_la_2", [(2, False), (1, True)])
def test_la_capa_1_de_ayer_se_ve_aunque_falte_una_noche_o_la_capa_2(tmp_path, dias, sin_la_2):
    """Sin la noche anterior solo la delata la capa 2, que es igual; sin la capa 2, solo el archivo."""
    verdad = _verdad(1)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    series = _capas(verdad, dias, vieja=True)
    _sin_capas(series, [2] if sin_la_2 else [])
    assert 1 in archivo.capas_corridas(series, tmp_path, HOY + timedelta(days=dias))


@pytest.mark.parametrize("con_archivo", [False, True])
def test_si_las_sumas_no_cuadran_la_primera_noche_se_guarda_igual(tmp_path, con_archivo):
    """Sin archivo no hay con qué comprobar ninguna capa: rechazarlas todas dejaría la red vacía para siempre."""
    if con_archivo:
        archivo.guarda(tmp_path, _capas(_verdad(1), -20), HOY - timedelta(days=20))
    lectura, avisos = lluvia.Lectura(_capas(_verdad(1), 0), ["sumas_no_cuadran: 90 aparatos"], []), []
    revisa.archiva(lectura, tmp_path, HOY, HOY + timedelta(days=1), avisos)
    assert ((HOY, CONOCIDOS[0][0]) in archivo.lluvia(tmp_path, HOY, HOY)) is not con_archivo


def test_un_dia_mal_guardado_no_corre_el_archivo_entero(tmp_path):
    """El malo se parece al de al lado todas las noches: se rechazaban cada vez más capas buenas, hasta correr un día todo."""
    verdad = _verdad(3)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    corrida = [lluvia.Serie(s.clave, s.punto, {1: verdad[2, k]}) for k, s in enumerate(_capas(verdad, 0))]
    archivo.guarda(tmp_path, corrida, HOY + timedelta(days=1))                     # la lluvia del día 2, guardada como del 1
    for dia in range(3, 25):
        ultimo, series = archivo.fecha_por_archivo(_capas(verdad, dia), tmp_path, HOY + timedelta(days=dia + 1)), _capas(verdad, dia)
        assert ultimo == HOY + timedelta(days=dia)
        malas = archivo.capas_corridas(series, tmp_path, ultimo)
        assert malas == ([dia] if dia <= 15 else [])                               # solo la capa que contradice al día malo
        _sin_capas(series, malas)
        archivo.guarda(tmp_path, series, ultimo)
    todo = archivo.lluvia(tmp_path, HOY - timedelta(days=30), HOY + timedelta(days=30))
    assert {(d - HOY).days for (d, c), v in todo.items() if v != verdad[(d - HOY).days, _fila(c)]} == {1}


def test_la_capa_nueva_con_las_demas_de_ayer_no_entra_con_la_fecha_de_ayer(tmp_path):
    """Tras una noche perdida nada la contradecía: 241 de 372 valores quedaban en el día equivocado. Las sumas no cuadran."""
    carpeta = B.con_satelite(tmp_path)
    _noche(carpeta, 2)
    prec, suma = _hace(1)
    prec[1] = B.capas()[0][1]
    doc = revisa.corre(carpeta, B.AHORA, _servidor(prec, suma)[0], B.sin_red)
    assert any(a.startswith("capas_a_medias: las capas [1, 15] ") for a in doc["avisos"])
    assert not {k for k in _valores(carpeta) if k[0] == B.ULTIMO - timedelta(days=1)}


def test_tras_dos_semanas_sin_corrida_la_fecha_la_da_el_satelite(tmp_path):
    verdad = _verdad(2)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    assert archivo.fecha_por_archivo(_capas(verdad, 5), tmp_path, HOY + timedelta(days=6)) == HOY + timedelta(days=5)
    assert archivo.fecha_por_archivo(_capas(verdad, 15), tmp_path, HOY + timedelta(days=16)) is None


def test_con_tres_codigos_en_un_sitio_solo_cuentan_los_que_midieron_en_los_quince_dias():
    semanas = lambda desde, hasta: {i: 7.0 for i in range(desde, hasta + 1)}
    tres = {"a": semanas(1, 16), "nuevo": semanas(1, 4), "viejo": semanas(10, 16)}
    assert set(lluvia._con_dias(tres)) == {"a", "nuevo"} and lluvia._con_dias(dict(list(tres.items())[1:])).keys() == {"nuevo", "viejo"}


def _del_sitio(prec, suma, sitio):
    return {s.clave: s.mm for s in lluvia.arma(prec, suma).series if s.punto.sitio == sitio}


def test_un_codigo_viejo_que_solo_queda_en_sumas_viejas_no_deja_sin_dato_a_los_dos_aparatos():
    """Con tres códigos en un sitio no se guardaba nada por unas 16 noches."""
    prec, suma = B.capas()
    dos = next(s for s, c in lluvia._sumas_por_sitio(suma).items() if len(c) == 2)
    limpio = _del_sitio(prec, suma, dos)
    for i in range(10, 17):
        otra = next(copy.deepcopy(r) for r in suma[i] if lluvia._sitio(r) == dos)
        otra["properties"]["codigo"] = "#viejo"
        suma[i].append(otra)
    suma[1].append(copy.deepcopy(suma[1][0]))
    suma[1][-1]["properties"]["codigo"] = None  # un código nulo tumbaba la noche entera
    assert len(limpio) == 2 and _del_sitio(prec, suma, dos) == limpio


def test_a_las_dos_semanas_se_olvida_la_noche_en_que_se_vio(tmp_path):
    carpeta, serie = _con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS[1:]]
    for n in (0, 1, 17):
        assert "otro" not in _reconoce(carpeta, serie + [_serie("otro", -10.0, -75.0)], n)[0]


@pytest.mark.parametrize("cuantos, entran", [(2, True), (3, False)])
def test_si_cambian_muchos_a_la_vez_no_entra_ninguno_aunque_pasen_las_noches(tmp_path, cuantos, entran):
    carpeta = _con_registro(tmp_path)
    series = [("z" + c if k < cuantos else c, lat, lon) for k, (c, lat, lon) in enumerate(CONOCIDOS)]
    for n in range(6):
        salen, dichos = _reconoce(carpeta, [_serie(*c) for c in series], n)
    assert ("z1000" in salen, len(dichos.avisos)) == (entran, 0 if entran else 1)


def test_muchos_nuevos_entran_si_los_de_siempre_siguen_y_no_si_faltan_otros_tantos(tmp_path):
    carpeta = _con_registro(tmp_path)
    nuevos = [_serie(f"n{k}", -5, -80 + k / 10) for k in range(10)]
    todos, dichos = _reconoce(carpeta, [_serie(*c) for c in CONOCIDOS] + nuevos)
    assert len(todos) == 110 and dichos.avisos == []
    otros, dichos = _reconoce(carpeta, [_serie(*c) for c in CONOCIDOS[10:]] + nuevos)
    assert len(otros) == 90 and dichos.avisos[0].startswith("codigos_cambiados: 10 aparatos con otro código")


def test_uno_nuevo_entra_la_misma_noche_aunque_muchos_no_hayan_reportado(tmp_path):
    """Que falten diez no dice nada del nuevo: solo son sospechosos si llegan otros tantos."""
    salen, dichos = _reconoce(_con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS[10:]] + [_serie("nuevo", -5, -80)])
    assert salen["nuevo"] == 15 and dichos == lluvia.Dichos([], [])


def test_los_que_dejaron_de_reportar_hace_semanas_no_hacen_sospechar_de_los_nuevos(tmp_path):
    """Diez que se fueron en noviembre siguen en el registro, y no son los diez que llegan hoy."""
    archivo.guarda(tmp_path, [_serie(f"v{k}", -3, -75 - k / 10) for k in range(10)], HOY - timedelta(days=40))
    nuevos = [_serie(f"n{k}", -5, -80 + k / 10) for k in range(10)]
    salen, dichos = _reconoce(_con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS] + nuevos)
    assert len(salen) == 110 and dichos.avisos == []


def test_dos_series_sin_codigo_donde_solo_se_conoce_un_aparato_no_se_eligen(tmp_path):
    archivo.guarda(tmp_path, [_serie("a", -10, -75), _serie("c", -11, -75)], HOY - timedelta(days=1))
    salen, dichos = _reconoce(tmp_path, [_serie("", -10.0002, -75), _serie("", -10.0003, -75), _serie("c", -11, -75)])
    assert salen == {"c": 15} and [x.split(":")[0] for x in dichos.avisos] == ["sin_dueno"]


def test_sin_codigo_en_un_lugar_con_dos_aparatos_no_se_elige(tmp_path):
    archivo.guarda(tmp_path, [_serie("a", -10, -75), _serie("b", -10.0005, -75), _serie("c", -11, -75)], HOY - timedelta(days=1))
    sin = [_serie("", -10.0002, -75), _serie("", -11.0002, -75)]
    salen, dichos = _reconoce(tmp_path, sin)
    assert salen == {"c": 15} and [x.split(":")[0] for x in dichos.avisos] == ["faltan_codigos", "sin_dueno"]


# --- Dos aparatos en un sitio y un solo código -----------------------------------------------------------------------------

def _dobles() -> dict[lluvia.Sitio, list[lluvia.Serie]]:
    """Los sitios reales con dos códigos."""
    series = [s for s in lluvia.arma(*B.capas()).series if s.codigo]
    veces = Counter(s.punto.sitio for s in series)
    return {k: [s for s in series if s.punto.sitio == k] for k, n in veces.items() if n == 2}


def _con_dato(series: Iterable[lluvia.Serie]) -> dict[tuple[str, int], float]:
    return {(s.codigo, d): v for s in series for d, v in s.mm.items() if v is not None}


def _con_un_codigo(se_conocen: bool) -> tuple[set, set]:
    """Lo leído en los sitios con dos aparatos cuando de cada par llega un solo código, y la verdad: el reparto con los dos."""
    dobles, (prec, suma) = _dobles(), B.capas()
    quedan, callan = (list(x) for x in zip(*dobles.values()))
    fuera = {"#" + s.codigo for s in callan}
    _sumas(lambda v: [r for r in v if r["properties"]["codigo"] not in fuera])(prec, suma)
    conocidos = {s.punto.sitio: {s.codigo} for s in callan} if se_conocen else None
    ahora = _con_dato(s for s in lluvia.arma(prec, suma, conocidos).series if s.punto.sitio in dobles)
    assert len(dobles) >= 15 and len(ahora) >= 50
    return set(ahora.items()), set(_con_dato(quedan).items())


def test_con_el_codigo_de_uno_solo_no_se_le_dan_los_valores_del_que_se_conoce():
    ahora, verdad = _con_un_codigo(True)
    assert sorted(ahora - verdad) == []


def test_al_otro_que_no_se_conocia_lo_delatan_las_sumas_y_solo_un_cero_puede_pasar():
    ahora, verdad = _con_un_codigo(False)
    assert {v for _, v in ahora - verdad} == {0.0}


def _un_sitio(por_dia: dict[int, list[float]], sumas: dict[str, dict[int, float]]) -> lluvia.Lectura:
    """Un solo sitio, con sus valores de cada día y la suma de siete días de cada código, como llegan del SENAMHI."""
    def rasgo(**k):
        return {"geometry": {"coordinates": [-75.0, -10.0]}, "properties": {"estacion": "E", "departamen": "D", "provincia": "P", "distrito": "T", **k}}
    prec = {d: [rasgo(prec=v) for v in por_dia[d]] for d in range(1, 16)}
    return lluvia.arma(prec, {i: [rasgo(codigo=f"#{c}", precacd=s[i]) for c, s in sumas.items()] for i in range(1, 10)})


def test_dos_valores_el_mismo_dia_delatan_a_otro_aparato_aunque_la_suma_cuadre_con_los_demas_dias():
    """El día 8 llegan 0 y 5. La suma dice que el 0 es del único código: no queda en blanco ni se le da el 5."""
    por_dia = {d: [2.0] for d in range(1, 16)} | {8: [0.0, 5.0]}
    suma = {i: sum(0.0 if d == 8 else 2.0 for d in range(i, i + 7)) for i in range(1, 10)}
    suyo = {s.codigo: s.mm for s in _un_sitio(por_dia, {"100": suma}).series}["100"]
    assert suyo[8] == 0.0 and [suyo[d] for d in range(1, 8)] == [2.0] * 7


def test_tres_codigos_en_un_sitio_se_dicen_y_no_se_reparten():
    lectura = _un_sitio({d: [1.0, 2.0, 3.0] for d in range(1, 16)}, {c: {i: 7.0 * k for i in range(1, 10)} for k, c in enumerate("abc", 1)})
    assert [n.split(":")[0] for n in lectura.notas] == ["varios_codigos"] and "3 en el mismo sitio" in lectura.notas[0]
    assert [(s.codigo, set(s.mm.values())) for s in lectura.series] == [("", {None})]


@pytest.mark.parametrize("cual, i, quedan", [("suma", 1, 0.9), ("suma", 3, 0.95), ("prec", 3, 0.75), ("prec", 7, 0.6)])
def test_una_capa_que_no_llega_no_borra_ni_cruza_a_los_que_comparten_sitio(cual, i, quedan):
    """Sin el día 7 no cierra ninguna de siete semanas: es el peor caso, y esos días ya estaban archivados."""
    antes = _con_dato(s for par in _dobles().values() for s in par)
    capas = dict(zip(("prec", "suma"), B.capas()))
    del capas[cual][i]
    ahora = _con_dato(s for s in lluvia.arma(capas["prec"], capas["suma"]).series if s.codigo in {c for c, _ in antes})
    assert len(antes) > 250 and sorted(ahora.items() - antes.items())[:5] == [] and len(ahora) > quedan * len(antes)


def _suma_a_mano(dias: list[float | None]) -> dict[int, float]:
    """La suma de cada semana en que el aparato reportó algo, como la publica el SENAMHI."""
    semanas = {i: [v for v in dias[i - 1:i + 6] if v is not None] for i in range(1, 10)}
    return {i: round(sum(v), 1) for i, v in semanas.items() if v}


def _a_mano(por_dia: dict[int, list[float]], sumas: list[dict[int, float]]) -> list[tuple] | None:
    """Los repartos uno por uno, sin atajos: lento y a la vista."""
    formas = [{(v[0], v[1]), (v[1], v[0])} if len(v) == 2 else {(v[0], None), (None, v[0])} for v in por_dia.values()]
    buenos = [c for c in itertools.product(*formas) if [_suma_a_mano(list(x)) for x in zip(*c)] == sumas]
    return [dia.pop() if len(dia) == 1 else (None, None) for dia in map(set, zip(*buenos))] or None


def _dos_con_huecos(semilla: int) -> list[list[float | None]]:
    azar = random.Random(semilla)
    dos: list[list[float | None]] = [[azar.choice([0.0, 0.0, 1.2, 3.4, 5.0]) for _ in range(15)] for _ in "ab"]
    for d in azar.sample(range(15), 6):
        dos[azar.randrange(2)][d] = None
    return dos


@pytest.mark.parametrize("semilla", range(5))
def test_reparte_da_lo_mismo_que_probar_todos_los_repartos(semilla):
    dos = _dos_con_huecos(semilla)
    por_dia = {d: [v for v in par if v is not None] for d, par in enumerate(zip(*dos), 1)}
    sumas = [_suma_a_mano(x) for x in dos]
    esperado = _a_mano(por_dia, sumas)
    assert esperado and lluvia.reparte(por_dia, tuple(sumas)) == esperado
    sumas[0][3] += 40
    assert _a_mano(por_dia, sumas) is None and lluvia.reparte(por_dia, tuple(sumas)) is None


def test_leer_una_red_de_sitios_dobles_y_sin_sumas_no_se_come_la_noche():
    """Probando los repartos uno por uno eran 32.768 por sitio, y la corrida no terminaba."""
    prec, suma = B.capas()
    dobles = {lluvia._sitio(r): {"a", "b"} for v in prec.values() for r in v}
    empieza = time.process_time()
    lluvia.arma(prec, {1: suma[1]}, dobles)
    assert time.process_time() - empieza < 10


def test_si_las_sumas_son_de_otro_dia_se_guardan_los_dias_y_se_dice():
    """Leer mientras el SENAMHI corre las capas: las sumas son las de ayer y ninguna semana lluviosa cuadra."""
    prec, suma = B.capas()
    bien = {s.clave: s.mm for s in lluvia.arma(prec, suma).series}
    corridas = {i: suma[max(i - 1, 1)] for i in suma}
    lectura = lluvia.arma(prec, corridas)
    dobles = _dobles()
    solos = {s.clave: s.mm for s in lectura.series if s.punto.sitio not in dobles}
    assert [a.split(":")[0] for a in lectura.avisos] == ["sumas_no_cuadran"]
    assert sum(solos[k] == bien[k] for k in solos) > 0.95 * len(solos)


def test_la_fila_repetida_de_un_pluviometro_no_es_otro_pluviometro():
    """El 22-12-2026 el SENAMHI repitió la fila de 9 sitios. Se comprueba con la suma, que la cuenta una vez."""
    prec, suma = B.capas()
    filas = Counter(json.dumps(r, sort_keys=True) for r in prec[2])
    iguales = {lluvia._sitio(json.loads(f)) for f, n in filas.items() if n == 2}
    repetidos = iguales - set(_dobles())                                           # en uno sí hay dos, y marcaron lo mismo
    series = {s.punto.sitio: s for s in lluvia.arma(prec, suma).series}
    assert len(repetidos) == 9 and all(series[s].mm[2] is not None and series[s].cuadra for s in repetidos)
