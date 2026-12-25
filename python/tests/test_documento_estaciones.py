"""docs/estaciones-y-rios.md dice lo mismo que los datos que describe.

Las tablas se arman aquí desde los JSON y se buscan enteras en el documento. Si una prueba falla, el mensaje trae la tabla
que corresponde: se copia al documento y se vuelve a leer el párrafo que la explica.
"""

from __future__ import annotations

import csv
import json
import re
import unicodedata
from pathlib import Path

import pytest

from enso.estaciones import rios

RAIZ = Path(__file__).resolve().parents[2]
DOC = RAIZ / "docs" / "estaciones-y-rios.md"
PRUEBA = RAIZ / "docs" / "estaciones" / "prueba-pluviometros.json"


@pytest.fixture(scope="module")
def texto() -> str:
    """El documento en una sola línea por párrafo: el corte de línea no cambia lo que dice."""
    return re.sub(r"(?<=[^\n|])\n(?=[^\n|*#-])", " ", DOC.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def prueba() -> dict:
    return json.loads(PRUEBA.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def ficha() -> dict[str, dict]:
    return {e["nombre"]: e for e in rios.documento()["estaciones"]}


def _coma(x: float) -> str:
    return f"{x:g}".replace(".", ",")


def _con_intervalo(t: list[float]) -> str:
    return f"{_coma(t[0])} % ({_coma(t[1])} a {_coma(t[2])})"


def tabla_cortes(grupo: dict) -> str:
    dias = ("7", "15", "30", "50")
    filas = ["| Corte | Sanos señalados en 75 días | " + " | ".join(f"Hallados a los {d} días" for d in dias) + " |", "|---|---|---|---|---|---|"]
    for c in grupo["cortes"]:
        hallados = " | ".join(_con_intervalo(c["hallados"][d]) for d in dias)
        filas.append(f"| {_coma(c['corte'])} | {_con_intervalo(c['sanosSenalados'])} | {hallados} |")
    return "\n".join(filas)


def _tramo(t: dict) -> str:
    a, b = round(100 * t["desde"]), t["hasta"] and round(100 * t["hasta"])
    return f"{a} a {b} % del rojo" if b else f"Más de {a} % del rojo"


def tabla_juntas(juntas: list[dict]) -> str:
    return "\n".join(f"| {_tramo(t)} | {rios._n(t['crecidas'])} | {t['conRegistro']} ({100 * t['conRegistro'] / t['crecidas']:.0f} %) |" for t in juntas)


def _desde(e: dict) -> str:
    """La medida del desborde y su fecha; o, si es menor, lo que dijo la autoridad sin dar el día."""
    m = next((c for c in e["casos"] if c["id"] == e["desbordeDesde"]), None)
    dicho = e["dicho"]
    if dicho and (m is None or dicho["valor"] < m["valor"]):
        return f"{rios._medida(dicho['valor'], e['unidad'])}, en {dicho['cuando'].split(',')[0]}, según {rios.EMISOR[dicho['quien']]}"
    return f"{rios._medida(m['valor'], e['unidad'])}, {rios._fecha(m['fecha'])}: {m['lugar']}"


def tabla_bajo(fichas: dict[str, dict]) -> str:
    filas = ["| Estación | Se desbordó con | Rojo |", "|---|---|---|"]
    bajo = sorted((e for e in fichas.values() if e["lectura"] == rios.BAJO), key=lambda e: e["nombre"])
    return "\n".join(filas + [f"| {e['nombre']} ({e['rio']}) | {_desde(e)} | {rios._un_rojo(e['rojo'], e['unidad'])} |" for e in bajo])


@pytest.mark.parametrize("grupo", ["conLluviaCadaQuincena", "normalEnTodoElPeriodo"])
def test_las_tablas_de_los_cortes_son_las_de_la_prueba(texto, prueba, grupo):
    g, t = prueba[grupo], tabla_cortes(prueba[grupo])
    assert t in texto, t
    assert f"{rios._n(g['tramosSanos'])} tramos sanos de {g['aparatosSanos']} aparatos y {g['fallas']} fallas" in texto


def test_las_reglas_publicadas_llevan_su_medida(texto, prueba):
    devos, gsdr = prueba["reglasPublicadas"].values()
    tres, seis = devos["cortes"]
    for c in (tres, seis, gsdr["cortes"][0]):
        fila = " | ".join([_con_intervalo(c["sanosSenalados"]), *(f"{_coma(c['hallados'][d][0])} %" for d in ("15", "30", "50"))])
        assert f"| {fila} |" in texto, fila


def test_lo_que_paso_despues_de_senalar(texto, prueba):
    ocho, catorce = prueba["adelante"]
    n = rios._n
    assert (f"Hubo {catorce['episodios']} rachas de {catorce['aparatos']} aparatos que pasaron de 14." in texto
            and f"{n(catorce['lluviaEsperada'])} veces y la registraron {catorce['lluviaObservada']}. El {catorce['volvieronAMedirPct']} %" in texto)
    assert (f"fueron {ocho['episodios']} rachas, {n(ocho['lluviaEsperada'])} esperadas, {ocho['lluviaObservada']} registradas y "
            f"{ocho['volvieronAMedirPct']} %") in texto
    assert f"los señalados dieron {_coma(round(catorce['lluviaObservada'] / catorce['lluviaEsperada'], 2))}" in texto


def test_el_traslado_y_la_red_contra_el_satelite(texto, prueba):
    t, claras = prueba["traslado"], prueba["redContraSatelite"]["colombia"]["claras"]
    assert f"pierden {_coma(t['conLosDeColombia'])} en el Perú; los propios, {_coma(t['conLosPropios'])}" in texto
    dia, quincena = ([_coma(x) for x in claras[k]] for k in ("porDia", "porQuincena"))
    assert f"fue de {dia[0]} a {dia[1]} por día y de {quincena[0]} a {quincena[1]} por quincena" in texto


def _suma(filas: list[dict], campo: str) -> int:
    return sum(f[campo] for f in filas)


def test_las_crecidas_de_45_anos(texto):
    juntas = json.loads((RAIZ / "data/rios/historial.json").read_text(encoding="utf-8"))["juntas"]
    assert tabla_juntas(juntas) in texto, tabla_juntas(juntas)
    alto = [t for t in juntas if t["desde"] >= 1]
    n, k, todos = _suma(alto, "crecidas"), _suma(alto, "conRegistro"), _suma(juntas, "conRegistro")
    assert f"{rios._n(_suma(juntas, 'crecidas'))} crecidas independientes" in texto
    assert f"{todos - k} de los {todos} desbordes registrados" in texto and f"Lo dejaron {k} de {n}." in texto
    assert f"en las otras {n - k} el río" in texto


def _estudios(responde: bool | None) -> list[dict]:
    """Las estaciones del estudio que pasan el placebo (`True`), que no lo pasan, o que tienen pocos desbordes (`None`)."""
    todas = json.loads((RAIZ / "data/rios/historial.json").read_text(encoding="utf-8"))["estaciones"]
    return [e for e in todas if rios.responde(e) is responde]


def test_las_estaciones_que_no_pasan_el_placebo_se_nombran_con_su_numero(texto):
    nombres = {k: v["nombre"] for k, v in rios.lee()[0].items()}
    faltan = [x for x in _estudios(False) if f"{nombres[x['codigo']]} ({_coma(round(x['placebo']['percentil'], 2))}" not in texto]
    assert _estudios(False) and faltan == []


def test_cuantas_estaciones_pasan_el_placebo(texto):
    assert [len(_estudios(r)) for r in (True, False, None)] == [12, 4, 8]
    for frase in ("Doce estaciones pasan la prueba. Cuatro no:", "Ocho tienen menos de cuatro desbordes con caudal"):
        assert frase in texto


def test_los_rios_que_se_desbordaron_con_menos_que_el_rojo(texto, ficha):
    t = tabla_bajo(ficha)
    assert t in texto, t
    assert f"Pasó en {t.count(chr(10)) - 1} estaciones" in texto


def test_cuantos_casos_y_cuantos_rojos_distintos(texto):
    estaciones, casos, _ = rios.lee()
    con = [e for e in estaciones.values() if e["rojo"]]
    assert f"reúne {len(casos)} crecidas" in texto
    assert f"En {sum(bool(e['rojo']['otros']) for e in con)} de las {len(con)} estaciones con rojo" in texto


def _llave(nombre: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFD", nombre.lower()) if unicodedata.category(c) != "Mn")
    return s.removeprefix("puente ").removesuffix(" gore")          # SENAMHI y ANA escriben «Yonán Gore»


def _tabla_ana() -> dict[tuple[str, str], float]:
    """Rojo de crecida por estación y unidad. Si el rojo es menor que el naranja, es el umbral de río bajo (San Regis)."""
    with (RAIZ / "data/tablero/fen-2026-12-24/tablas/rios.csv").open(encoding="utf-8-sig") as f:
        filas = [x for x in csv.DictReader(f) if x["umbral_rojo"] and x["umbral_naranja"]]
    return {(_llave(x["estacion"]), x["unidad"].replace("s. n. m.", "s.n.m.")): float(x["umbral_rojo"]) for x in filas
            if float(x["umbral_rojo"]) >= float(x["umbral_naranja"])}


def _rojos(e: dict) -> list[dict]:
    return [e["rojo"], *e["rojo"]["otros"]] if e["rojo"] else []


def test_los_rojos_coinciden_con_la_tabla_guardada_de_la_ana():
    """Segunda fuente, leída por otro camino: el sitio guarda la tabla de la ANA del 24 de diciembre de 2026. El rojo de
    cada estación que está en las dos tiene que estar entre los publicados, y todo rojo «de la ANA» sale de ahí."""
    ana, vistas = _tabla_ana(), 0
    for e in rios.lee()[0].values():
        suyo, valores = ana.get((_llave(e["nombre"]), e["unidad"])), {r["valor"] for r in _rojos(e)}
        vistas += suyo is not None
        assert suyo is None or suyo in valores, (e["nombre"], suyo, valores)
        assert all(r["valor"] == suyo for r in _rojos(e) if r["emisor"] == "ANA"), (e["nombre"], suyo)
    assert vistas >= 35
