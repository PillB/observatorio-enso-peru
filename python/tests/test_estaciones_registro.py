"""De quién es cada valor cuando el SENAMHI cambia, corta o deja de mandar los códigos.

Cada caso parte de las capas reales del 24-12-2026 y rompe una cosa. La vara es siempre la misma y no usa el código que se
prueba: tras una noche mala y una buena, el archivo tiene que ser igual al de dos noches buenas.
"""

from __future__ import annotations

import contextlib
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

import pytest

np = pytest.importorskip("numpy")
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


def _junta(*fallas):
    return lambda prec, suma: [falla(prec, suma) for falla in fallas]


def _redondeo_y_un_codigo_de_cada_par(prec, suma):
    """Dos fallas a la vez. Con las coordenadas redondeadas, el sitio de los dos aparatos ya no está donde se conocía."""
    for i, v in suma.items():
        veces = Counter(lluvia._sitio(r) for r in v)
        suma[i] = [r for r in v if veces[lluvia._sitio(r)] == 1 or len(r["properties"]["codigo"]) == 7]
    _lugar("todo", 4)(prec, suma)


def _red_nueva(prec, suma):
    """Otro inventario: todo a 300 metros y con otros códigos. Sin mirar qué falta, son 650 pluviómetros nuevos."""
    _lugar("todo", 5, 0.003)(prec, suma)
    _codigo(lambda c: "9" + c.lstrip("#"))(prec, suma)


NUEVOS = 539             # valores que trae de nuevo una noche buena
ESTRENOS = 3             # pluviómetros que se vieron por primera vez el 22 de diciembre: OTORA, CACAO y PUENTE PEREZ
#: Qué se rompe, qué avisa la noche mala y cuántos de los valores nuevos se guardan esa misma noche. `None`: ninguno, y la
#: corrida falla.
CASOS = {
    "sin código": (_codigo(lambda c: ""), {"faltan_codigos", "sin_dueno"}, 511),
    "con prefijo": (_codigo(lambda c: "#SENAMHI-" + c.lstrip("#")), {"codigos_cambiados"}, None),
    "en minúsculas": (_codigo(str.lower), {"codigos_cambiados"}, 408),
    "código cortado a cuatro": (_codigo(lambda c: c[:5]), {"faltan_codigos", "sin_dueno"}, 284),
    "códigos corridos siete filas": (_corre_codigos, {"codigos_cambiados"}, None),
    "sumas cortadas a 300 filas": (_sumas(lambda v: v[:300]), {"faltan_codigos", "sumas_no_cuadran"}, 528),
    "sumas sin el sur": (_sumas(lambda v: [r for r in v if r["geometry"]["coordinates"][1] > -12]), {"faltan_codigos"}, 532),
    "sumas sin los automáticos": (_sumas(lambda v: [r for r in v if len(r["properties"]["codigo"]) == 7]), {"faltan_codigos"}, 532),
    "ninguna suma": (_sin_capas(range(1, 17)), {"capa_sin_respuesta", "faltan_codigos", "sin_dueno"}, 511),
    "sin las sumas 1 a 6": (_sin_capas(range(1, 7)), {"capa_sin_respuesta"}, 514),
    "sin las sumas 5 a 12": (_sin_capas(range(5, 13)), {"capa_sin_respuesta"}, 539),
    "sumas a 4 decimales": (_lugar("sumas", 4), {"faltan_codigos", "sin_dueno"}, 506),
    "días a 4 decimales": (_lugar("dias", 4), {"faltan_codigos", "sin_dueno"}, 457),
    "todo a 4 decimales": (_lugar("todo", 4), {"faltan_codigos"}, 534),
    "todo a 4 decimales y un código de cada par": (_redondeo_y_un_codigo_de_cada_par, {"faltan_codigos"}, 527),
    "todo a 4 decimales y sin código": (_junta(_lugar("todo", 4), _codigo(lambda c: "")), {"faltan_codigos", "sin_dueno"}, 446),
    "todo a 4 decimales y ninguna suma": (_junta(_lugar("todo", 4), _sin_capas(range(1, 17))), {"capa_sin_respuesta", "faltan_codigos", "sin_dueno"}, 446),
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
def buenas(tmp_path_factory) -> dict[int, Path]:
    """El archivo tras cada noche sin tropiezos, de la de hace tres días a la de hoy. La llave es cuántos días hace."""
    raiz = tmp_path_factory.mktemp("noches")
    salida, antes = {}, B.con_satelite(raiz / "vacia")
    for n in (3, 2, 1, 0):
        antes = salida[n] = shutil.copytree(antes, raiz / str(n))
        assert _noche(antes, n) == set()
    return salida


@pytest.mark.parametrize("caso", CASOS)
def test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre(tmp_path, buenas, caso):
    rompe, avisos, salva = CASOS[caso]
    una, dos, tres = buenas[2], buenas[1], buenas[0]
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


@pytest.mark.parametrize("caso", CASOS)
def test_da_lo_mismo_que_la_noche_mala_sea_la_del_estreno_de_un_aparato(tmp_path, buenas, caso):
    """El 22 llegaron tres pluviómetros que no estaban el 21. Si esa noche la fuente cambia, no entran con el código cambiado."""
    carpeta = shutil.copytree(buenas[3], tmp_path / "a")
    assert len(_red(buenas[2])) == len(_red(buenas[3])) + ESTRENOS
    with contextlib.suppress(revisa.SinDatos):
        _noche(carpeta, 2, CASOS[caso][0])
    assert sorted(_valores(carpeta).items() - _valores(buenas[2]).items())[:5] == []
    _noche(carpeta, 1)
    assert _distinto(_valores(carpeta), _valores(buenas[1])) == _distinto(_red(carpeta), _red(buenas[1])) == []


@pytest.mark.parametrize("viejas", range(1, 14))
def test_si_las_primeras_capas_se_leyeron_antes_del_cambio_de_dia_no_se_guarda_un_dia_por_otro(tmp_path, buenas, viejas):
    """El programa pide de la 1 a la 15. Si el SENAMHI corre las capas en medio, las primeras traen los días de ayer."""
    carpeta = shutil.copytree(buenas[2], tmp_path / "a")
    ayer, _ = _hace(2)

    def rompe(prec, suma):
        prec.update({i: ayer[i] for i in range(1, viejas + 1)})
    assert "capas_a_medias" in _noche(carpeta, 1, rompe)
    assert _distinto(_valores(carpeta), _valores(buenas[2])) == []
    _noche(carpeta, 0)
    assert _distinto(_valores(carpeta), _valores(buenas[0])) == []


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
    return lluvia.Serie(codigo, lluvia.Punto((float(lat), float(lon)), f"E{codigo}", "", "", "", mm), {i: mm for i in range(1, 16)})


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
    ("otro", -10.01, -75.0),           # a un kilómetro del que falta puede ser el mismo, mudado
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


def _noches_de_otro(carpeta: Path, noches: range, atraso: int, viejo_en: set[int]) -> set[date]:
    """Los días que se guardan con el código nuevo. La capa 1 es de `atraso` días antes de cada noche."""
    for n in noches:
        series = [_serie(*c) for c in CONOCIDOS[n not in viejo_en:]] + [_serie("otro", -10.0, -75.0, 2.0)]
        archivo.guarda(carpeta, registro.identifica(series, carpeta, HOY + timedelta(days=n), lluvia.Dichos([], [])),
                       HOY + timedelta(days=n - atraso))
    return _dias_con(archivo.lluvia(carpeta, HOY - timedelta(days=60), HOY + timedelta(days=60)), "otro", 2.0)


@pytest.mark.parametrize("noches, atraso, viejo_en", [(range(15, 18), 6, set()), (range(1, 4), 1, {3})],
                         ids=["faltaba hace 16 días y el SENAMHI va atrasado", "el viejo vuelve la noche en que entra"])
def test_los_dias_ya_guardados_en_su_lugar_no_se_guardan_otra_vez_con_el_codigo_nuevo(tmp_path, noches, atraso, viejo_en):
    """El último día guardado del viejo se recuerda aunque sea de hace más de 15 días, y aunque esta noche no falte."""
    assert min(_noches_de_otro(_con_registro(tmp_path), noches, atraso, viejo_en)) == HOY


def _seis_noches(carpeta: Path, series) -> list[str]:
    """Guarda seis noches seguidas lo que reconoce de `series()`. Devuelve lo que se anotó cada una."""
    notas = []
    for n in range(6):
        dichos = lluvia.Dichos([], [])
        archivo.guarda(carpeta, registro.identifica(series(), carpeta, HOY + timedelta(days=n), dichos), HOY + timedelta(days=n - 1))
        notas += [x.split(":")[0] for x in dichos.notas]
    return notas


@pytest.mark.parametrize("quien, propio, queda", [("1000", (-10.0, -75.0), {1.0}), ("nadie", (-1, -70), set())])
def test_un_codigo_en_dos_lugares_no_mezcla_dos_aparatos(tmp_path, quien, propio, queda):
    """A la cuarta noche la segunda serie pisaba los valores y el lugar de la verdadera. Ahora espera, y entra sin ese código."""
    carpeta = _con_registro(tmp_path)
    notas = _seis_noches(carpeta, lambda: [_serie(*c) for c in CONOCIDOS[1:]] + [_serie(quien, *propio), _serie(quien, -3, -72, 9.0)])
    assert notas == ["codigos_cambiados"] * 3          # desde que entra se le sigue por su lugar, como a los que nunca traen código
    guardado = archivo.lluvia(carpeta, HOY - timedelta(days=60), HOY + timedelta(days=9))
    assert {v for (_, k), v in guardado.items() if k == quien} == queda
    assert len({d for (d, _), v in guardado.items() if v == 9.0}) == 18        # los 15 días de la tercera noche y los tres que siguen


@pytest.mark.parametrize("repetidas, quedan", [(2, 98), (3, None)])
def test_la_primera_noche_un_codigo_en_dos_lugares_no_entra(tmp_path, repetidas, quedan):
    """Mañana, con su código bueno, entran con sus 15 días. Si son muchas, cambió la fuente y la noche falla."""
    series, dichos = [_serie(c if k >= repetidas else "nadie", *lugar) for k, (c, *lugar) in enumerate(CONOCIDOS)], lluvia.Dichos([], [])
    if quedan is None:
        with pytest.raises(registro.CodigosPerdidos, match="3 de 100 series llegaron sin código de aparato, o con uno repetido"):
            registro.identifica(series, tmp_path, HOY, dichos)
    else:
        assert len(registro.identifica(series, tmp_path, HOY, dichos)) == quedan
        assert [x.split(":")[0] for x in dichos.notas] == ["codigo_repetido"]


def _verdad(semilla):
    """Lluvia inventada por día (0 es HOY) y aparato."""
    azar = np.random.default_rng(semilla)
    return {(d, k): round(float(azar.uniform(1, 60)), 1) for d in range(-35, 30) for k in range(100)}


def _capas(verdad, dia, vieja=False):
    """Lo que publica el SENAMHI ese día. Con `vieja`, la capa 1 sigue siendo la del día anterior."""
    return [lluvia.Serie(c[0], lluvia.Punto(c[1:], c[0], "", "", "", 0.0),
                         {i: verdad[dia - i + 1 - (vieja and i == 1), k] for i in range(1, 16)}) for k, c in enumerate(CONOCIDOS)]


def _quita(series, malas):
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
        _quita(series, malas)
        archivo.guarda(tmp_path, series, ultimo)
    todo = archivo.lluvia(tmp_path, HOY - timedelta(days=30), HOY + timedelta(days=5))
    assert todo == {(HOY + timedelta(days=d), CONOCIDOS[k][0]): v for (d, k), v in verdad.items() if -14 <= d <= 2}


def test_la_capa_1_de_ayer_se_ve_aunque_falte_una_noche_o_la_capa_2(tmp_path):
    """Sin la noche anterior solo la delata la capa 2, que es igual; sin la capa 2, solo el archivo."""
    verdad = _verdad(1)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    assert archivo.capas_repetidas(_capas(verdad, 2, vieja=True)) == [1] and archivo.capas_repetidas(_capas(verdad, 2)) == []
    series = _capas(verdad, 1, vieja=True)
    _quita(series, [2])
    assert archivo.capas_repetidas(series) == [] and archivo.capas_corridas(series, tmp_path, HOY + timedelta(days=1)) == [1]


@pytest.mark.parametrize("con_archivo", [False, True])
def test_si_las_sumas_no_cuadran_la_primera_noche_se_guarda_igual(tmp_path, con_archivo):
    """Sin archivo no hay con qué comprobar ninguna capa: rechazarlas todas dejaría la red vacía para siempre."""
    if con_archivo:
        archivo.guarda(tmp_path, _capas(_verdad(1), -20), HOY - timedelta(days=20))
    lectura = lluvia.Lectura(_capas(_verdad(1), 0), [], [], malas=set(range(1, 10)))
    revisa.archiva(lectura, tmp_path, HOY, HOY + timedelta(days=1), [])
    assert ((HOY, CONOCIDOS[0][0]) in archivo.lluvia(tmp_path, HOY, HOY)) is not con_archivo


@pytest.mark.parametrize("viejas", [4, 11])
def test_con_las_sumas_de_ayer_no_se_reparte_entre_los_dos_aparatos_de_un_sitio(tmp_path, buenas, viejas):
    """Guardaba de tres a cinco ceros a nombre del aparato equivocado, y las noches buenas no los quitaban."""
    carpeta = shutil.copytree(buenas[3], tmp_path / "a")
    ayer, sumas = _hace(3)

    def rompe(prec, suma):
        prec.update({i: ayer[i] for i in range(1, viejas + 1)})
        suma.clear()
        suma.update(sumas)
    assert {"capas_a_medias", "sumas_no_cuadran"} <= _noche(carpeta, 2, rompe)
    assert sorted(_valores(carpeta).items() - _valores(buenas[2]).items()) == []


def _dias_malos(carpeta: Path, verdad) -> tuple[set[int], set[int]]:
    """(los días con algún valor que no es el suyo, todos los guardados)."""
    todo = {((d - HOY).days, c): v for (d, c), v in archivo.lluvia(carpeta, HOY - timedelta(days=30), HOY + timedelta(days=30)).items()}
    return {d for (d, c), v in todo.items() if v != verdad[d, _fila(c)]}, {d for d, _ in todo}


@pytest.mark.parametrize("sumas", [range(1, 10), ()], ids=["con sumas", "sin sumas"])
def test_un_dia_mal_guardado_se_corrige_y_no_corre_el_archivo_entero(tmp_path, sumas):
    """El malo se parece al de al lado todas las noches: se rechazaban cada vez más capas buenas, hasta correr un día todo. Luego
    esperaba solo la capa que lo contradecía, y el día quedaba mal para siempre."""
    verdad = _verdad(3)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    corrida = [lluvia.Serie(s.clave, s.punto, {1: verdad[2, k]}) for k, s in enumerate(_capas(verdad, 0))]
    archivo.guarda(tmp_path, corrida, HOY + timedelta(days=1))                     # la lluvia del día 2, guardada como del 1
    for dia in range(3, 25):
        ultimo, series = archivo.fecha_por_archivo(_capas(verdad, dia), tmp_path, HOY + timedelta(days=dia + 1)), _capas(verdad, dia)
        assert ultimo == HOY + timedelta(days=dia)
        # Sin sumas, la primera noche el día 2 es igual al que está mal guardado, que es más viejo. Ese se corrige, y a la otra entra.
        malas = archivo.capas_corridas(series, tmp_path, ultimo, firmes=sumas)
        assert malas == ([1, 2] if dia == 3 and not sumas else [])
        _quita(series, malas)
        archivo.guarda(tmp_path, series, ultimo)
        assert _dias_malos(tmp_path, verdad) == (set(), set(range(-14, dia + 1 - len(malas))))


def test_la_capa_nueva_con_las_demas_de_ayer_no_entra_con_la_fecha_de_ayer(tmp_path):
    """Tras una noche perdida nada la contradecía: 241 de 372 valores quedaban en el día equivocado. Las sumas no cuadran."""
    carpeta = B.con_satelite(tmp_path)
    _noche(carpeta, 2)
    prec, suma = _hace(1)
    prec[1] = B.capas()[0][1]
    doc = revisa.corre(carpeta, B.AHORA, _servidor(prec, suma)[0], B.sin_red)
    assert any(a.startswith("capas_a_medias: las capas [1] ") for a in doc["avisos"])
    assert not {k for k in _valores(carpeta) if k[0] == B.ULTIMO - timedelta(days=1)}


def test_tras_dos_semanas_sin_corrida_la_fecha_la_da_el_satelite(tmp_path):
    verdad = _verdad(2)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    assert archivo.fecha_por_archivo(_capas(verdad, 5), tmp_path, HOY + timedelta(days=6)) == HOY + timedelta(days=5)
    assert archivo.fecha_por_archivo(_capas(verdad, 15), tmp_path, HOY + timedelta(days=16)) is None


def _esperan(carpeta: Path, clave: str, desde: date, noches: int) -> dict:
    """Los que deberían venir si `clave` se vio `noches` noches y en su lugar ya había datos hasta `desde`."""
    vistas = " ".join((HOY - timedelta(days=n)).isoformat() for n in range(noches))
    archivo.escribe_tabla(carpeta / "espera.csv", archivo.CAMPOS_ESPERA, [(clave, desde.isoformat(), vistas)])
    return registro.vigentes(carpeta, HOY)


def _con_vecino(carpeta: Path) -> Path:
    """El registro y uno más, a un kilómetro del 1000. Los dos tienen datos hasta ayer."""
    archivo.guarda(_con_registro(carpeta), [_serie("vecino", -10.01, -75.0)], HOY - timedelta(days=1))
    return carpeta


@pytest.mark.parametrize("noches, hace, sigue", [(3, 1, False), (2, 1, True), (3, 2, True)],
                         ids=["lo reemplazó", "el otro aún no entra", "dio un dato después"])
def test_a_uno_lo_reemplaza_solo_quien_ya_entro_y_si_no_volvio_a_dar_un_dato(tmp_path, noches, hace, sigue):
    vigentes = _esperan(_con_vecino(tmp_path), "vecino", HOY - timedelta(days=hace), noches)
    assert ("1000" in vigentes) == sigue
    assert "vecino" in vigentes, "nadie se reemplaza a sí mismo"


def test_lo_que_se_espero_hace_mas_de_dos_semanas_se_borra_de_la_lista(tmp_path):
    carpeta, serie = _con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS[2:]]
    _reconoce(carpeta, serie + [_serie("uno", -10.0, -75.0)], 0)
    _reconoce(carpeta, serie + [_serie("dos", CONOCIDOS[1][1], CONOCIDOS[1][2])], 17)
    assert [f["clave"] for f in archivo.lee_tabla(carpeta / "espera.csv", archivo.CAMPOS_ESPERA)] == ["dos"]


@pytest.mark.parametrize("dias", [10, 11])
def test_un_archivo_de_hasta_diez_dias_que_contradice_todo_detiene_la_noche(tmp_path, dias):
    """Más viejo que eso ya casi no tiene con qué compararse, y la fecha la da el satélite."""
    archivo.guarda(tmp_path, _capas(_verdad(4), 0), HOY)
    otra = lambda: archivo.fecha_por_archivo(_capas(_verdad(5), 5), tmp_path, HOY + timedelta(days=dias))
    if dias == 10:
        with pytest.raises(archivo.FechaDudosa, match="ningún corrimiento coincide"):
            otra()
    else:
        assert otra() is None


@pytest.mark.parametrize("lluvias, repetidas", [([1.0, 2.0, 3.0, 4.0, 5.0], []), ([9.0] * 5, [1])], ids=["otro día", "el mismo"])
def test_dos_dias_casi_secos_no_son_el_mismo_por_sus_ceros(lluvias, repetidas):
    """95 ceros iguales no dicen nada: solo cuentan los aparatos con lluvia en los dos."""
    series = [_serie(str(k), -10, -75, 0.0) for k in range(100)]
    for s, mm in zip(series, lluvias):
        s.mm[1], s.mm[2] = 9.0, mm
    assert archivo.capas_repetidas(series) == repetidas


def test_la_capa_1_no_puede_ser_la_de_hoy(tmp_path):
    """El día pluviométrico de hoy cierra mañana a las 07:00, aunque el archivo diga que coincide."""
    verdad = _verdad(3)
    archivo.guarda(tmp_path, _capas(verdad, 0), HOY)
    with pytest.raises(archivo.FechaDudosa, match="ningún corrimiento coincide"):
        archivo.fecha_por_archivo(_capas(verdad, 0), tmp_path, HOY)
    assert archivo.fecha_por_archivo(_capas(verdad, 0), tmp_path, HOY + timedelta(days=1)) == HOY


@pytest.mark.parametrize("atraso", range(8))
def test_el_satelite_halla_la_fecha_de_ayer_a_seis_dias_atras_y_no_dice_hoy(atraso):
    llueve = np.random.default_rng(5).gamma(0.7, 9.0, (40, 60))              # por día hacia atrás y aparato
    satelite, mm = {HOY - timedelta(days=k): llueve[k] for k in range(40)}, llueve[atraso:atraso + 15].T
    if 1 <= atraso <= 6:
        assert archivo.fecha_por_satelite(mm, satelite, HOY)[0] == HOY - timedelta(days=atraso)
    else:
        with pytest.raises(archivo.FechaDudosa, match="no distingue la fecha"):
            archivo.fecha_por_satelite(mm, satelite, HOY)


@pytest.mark.parametrize("cuantas", [7, 8])
def test_sin_archivo_la_fecha_vale_para_el_tramo_con_mas_de_la_mitad_de_los_dias(cuantas):
    tramo = set(range(1, cuantas + 1))
    assert archivo._atadas([tramo], set(), set()) == (tramo if cuantas == 8 else set())


@pytest.mark.parametrize("mal, firme", [(2, True), (3, False)])
def test_una_semana_es_firme_si_falla_en_cinco_de_cada_mil_o_menos(mal, firme):
    series = [_serie(str(k), -10, -75) for k in range(400)]
    for s in series[:mal]:
        s.semanas_mal = frozenset({1})
    assert lluvia.Lectura(series, [], [], {1}).firmes == ({1} if firme else set())


def test_un_codigo_solo_se_da_por_viejo_si_se_leyeron_las_nueve_semanas_y_no_esta_en_ninguna():
    """La suma 9 va del día 9 al 15: el que está en ella midió en los quince días. Si faltó una, pudo estar en esa."""
    sitio = (-10.0, -75.0)
    codigos = {"a": {1: 7.0}, "en la 9": {9: 7.0}, "viejo": {10: 7.0}}
    assert set(lluvia._al_dia({sitio: codigos}, set(range(1, 10)))[sitio]) == {"a", "en la 9"}
    assert lluvia._al_dia({sitio: codigos}, set(range(1, 9)))[sitio] == codigos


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


def test_dos_aparatos_de_un_sitio_que_ningun_reparto_explica_se_dicen():
    prec, suma = B.capas()
    dos = next(s for s, c in lluvia._sumas_por_sitio(suma).items() if len(c) == 2 and all(1 in v for v in c.values()))
    veces = lambda p, t: sum(int(n.split()[1]) for n in lluvia.arma(p, t).notas if n.startswith("sumas_no_cuadran"))
    antes = veces(prec, suma)
    for r in (r for r in suma[1] if lluvia._sitio(r) == dos):
        r["properties"]["precacd"] += 50
    assert veces(prec, suma) == antes + 2


def _reporta(carpeta: Path) -> dict[str, list[float]]:
    """Lo guardado de cada aparato que estaba solo en su sitio."""
    sitios = Counter((a.lat, a.lon) for a in archivo.aparatos(carpeta).values())
    solos = {k for k, a in archivo.aparatos(carpeta).items() if sitios[a.lat, a.lon] == 1 and a.codigo}
    salida: dict[str, list[float]] = {}
    for (_, k), v in _valores(carpeta).items():
        if k in solos:
            salida.setdefault(k, []).append(v)
    return salida


def _ocho(carpeta: Path) -> set[str]:
    """Tres que solo marcaron ceros y cinco repartidos por la lista."""
    reporta = _reporta(carpeta)
    return {*list(reporta)[::90][:5], *[k for k, v in reporta.items() if not any(v)][:3]}


def _pega(valores: dict[tuple[date, str], float]) -> dict[tuple[date, str], list[float]]:
    """Los valores de cada aparato con su código nuevo y con el anterior, juntos: un día con dos quedó guardado dos veces."""
    juntos: dict[tuple[date, str], list[float]] = {}
    for (d, k), v in valores.items():
        juntos.setdefault((d, k.removeprefix("Z")), []).append(v)
    return juntos


def test_ocho_que_cambian_de_codigo_para_siempre_no_se_guardan_dos_veces_ni_pierden_un_dia(tmp_path):
    """Seis noches seguidas con las capas reales. Los que solo marcaron ceros tampoco se quedan sin dueño."""
    seguida, cambiada = (B.con_satelite(tmp_path / x) for x in "ab")
    _noche(seguida, 5)
    _noche(cambiada, 5)
    otros = _ocho(seguida)
    rompe = _codigo(lambda c: "#Z" + c.lstrip("#") if c.lstrip("#") in otros else c)
    for n in (4, 3, 2, 1, 0):
        _noche(seguida, n)
        assert _noche(cambiada, n, rompe) == set()
    assert _distinto(_pega(_valores(cambiada)), {k: [v] for k, v in _valores(seguida).items()}) == []
    assert len(otros) == 8 and set(archivo.aparatos(cambiada)) - set(archivo.aparatos(seguida)) == {f"Z{k}" for k in otros}


def test_un_codigo_en_dos_lugares_no_pisa_al_que_ya_se_conoce(tmp_path, buenas):
    """Cuatro noches con un pluviómetro que trae el código de otro, a cientos de kilómetros. Cada uno conserva lo suyo."""
    uno, otro = list(_reporta(buenas[3]))[::200][:2]
    carpeta = B.con_satelite(tmp_path / "a")

    rompe = _codigo(lambda c: "#" + uno if c.lstrip("#") == otro else c)
    _noche(carpeta, 4)
    for n in (3, 2, 1, 0):
        assert _noche(carpeta, n, rompe) == set()
    seguida = B.con_satelite(tmp_path / "b")
    for n in (4, 3, 2, 1, 0):
        _noche(seguida, n)
    assert _distinto(_valores(carpeta), _valores(seguida)) == _distinto(_red(carpeta), _red(seguida)) == []


def test_el_codigo_de_uno_que_se_reconocio_por_su_lugar_no_entra_en_otra_parte(tmp_path):
    carpeta = _con_registro(tmp_path)
    series = [("" if c == "1000" else c, lat, lon) for c, lat, lon in CONOCIDOS] + [("1000", -3, -75)]
    for n in range(5):
        salen, _ = _reconoce(carpeta, [_serie(*c) for c in series], n)
        assert salen["1000"] == 15 and len(salen) == 100 + (n >= 2)      # el otro espera, y entra sin ese código


def test_uno_que_se_muda_con_su_codigo_no_pierde_dias_ni_los_repite(tmp_path):
    """Se va a dos kilómetros. Tres noches espera, y a la tercera entra con los días que faltaban."""
    seguida, mudada = (B.con_satelite(tmp_path / x) for x in "ab")
    _noche(seguida, 5)
    _noche(mudada, 5)
    otros = _ocho(seguida)

    def rompe(prec, suma):
        sitios = {(a.lat, a.lon) for k, a in archivo.aparatos(seguida).items() if k in otros}
        for r in itertools.chain(*prec.values(), *suma.values()):
            if lluvia._sitio(r) in sitios:
                r["geometry"]["coordinates"][1] += 0.02
    for n in (4, 3, 2, 1, 0):
        _noche(seguida, n)
        assert _noche(mudada, n, rompe) == set()
    assert _distinto(_valores(mudada), _valores(seguida)) == []
    lugar = {k: (a.lat, archivo.aparatos(mudada)[k].lat) for k, a in archivo.aparatos(seguida).items()}
    assert {k for k, (antes, ahora) in lugar.items() if antes != ahora} == otros


@pytest.mark.parametrize("falta, lat, entra", [(True, -10.01, False), (False, -10.01, True), (True, -10.05, True)])
def test_un_codigo_nuevo_a_un_kilometro_de_uno_que_hoy_falta_espera(tmp_path, falta, lat, entra):
    """Pueden haberlo mudado y cambiado de código a la vez. Si el de siempre también vino, o queda a cinco kilómetros, es otro y entra."""
    carpeta = _con_registro(tmp_path)
    salen, _ = _reconoce(carpeta, [_serie(*c) for c in CONOCIDOS[falta:]] + [_serie("nuevo", lat, -75.0)])
    assert ("nuevo" in salen) == entra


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


def test_un_codigo_en_dos_lugares_no_se_cuenta_dos_veces_al_mirar_si_cambio_la_red(tmp_path):
    """Son dos series raras, no cuatro: el nuevo entra la misma noche."""
    raras = [_serie("nadie", -1, -70), _serie("nadie", -3, -72)]
    salen, _ = _reconoce(_con_registro(tmp_path), [_serie(*c) for c in CONOCIDOS] + raras + [_serie("nuevo", -5, -80)])
    assert salen["nuevo"] == 15 and len(salen) == 101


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


def test_dos_series_sin_codigo_a_los_dos_lados_de_un_aparato_no_se_eligen(tmp_path):
    """Cada una está a 100 metros del que se conoce y a 200 de la otra: las dos podrían ser él."""
    archivo.guarda(tmp_path, [_serie("a", -10, -75), _serie("c", -11, -75)], HOY - timedelta(days=1))
    salen, dichos = _reconoce(tmp_path, [_serie("", -10.0009, -75), _serie("", -9.9991, -75), _serie("c", -11, -75)])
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
