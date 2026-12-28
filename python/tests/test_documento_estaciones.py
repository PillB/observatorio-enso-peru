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

np = pytest.importorskip("numpy")
import estaciones_base as B  # noqa: E402
from estaciones_base import corrida  # noqa: E402, F401
from test_estaciones_registro import CASOS, NUEVOS  # noqa: E402

from enso.estaciones import archivo, modelo, revisa, rios, veredicto  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
DOC = RAIZ / "docs" / "estaciones-y-rios.md"
PRUEBA = RAIZ / "docs" / "estaciones" / "prueba-pluviometros.json"


@pytest.fixture(scope="module")
def texto() -> str:
    """El documento en una sola línea por párrafo: el corte de línea no cambia lo que dice."""
    return re.sub(r"(?<=[^\n|])\n *(?=[^\n|*# -])", " ", DOC.read_text(encoding="utf-8"))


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


def _desde(e: dict) -> tuple[str, str]:
    """La medida del desborde con su fecha, y el color de ese día; o, si es menor, lo que dijo la autoridad sin dar el día."""
    m = next((c for c in e["casos"] if c["id"] == e["desbordeDesde"]), None)
    dicho = e["dicho"]
    if dicho and (m is None or dicho["valor"] < m["valor"]):
        return f"{rios._medida(dicho['valor'], e['unidad'])}, en {dicho['cuando'].split(',')[0]}, según {rios.EMISOR[dicho['quien']]}", "No consta"
    color = m["declarado"]
    return (f"{rios._medida(m['valor'], m['unidad'])}, {rios._fecha(m['fecha'])}: {m['lugar']}",
            f"{color['color'].capitalize()}, según {rios.DECLARA[color['quien']]}" if color else "No consta")


def tabla_bajo(fichas: dict[str, dict]) -> str:
    """Un rojo que subió después explica por qué una crecida en rojo ese día aparece hoy por debajo: por eso va el color."""
    filas = ["| Estación | Se desbordó con | Rojo de hoy | Color que tenía ese día |", "|---|---|---|---|"]
    for e in sorted((e for e in fichas.values() if e["lectura"] == rios.BAJO), key=lambda e: e["nombre"]):
        con, color = _desde(e)
        filas.append(f"| {e['nombre']} ({e['rio']}) | {con} | {rios._un_rojo(e['rojo'], e['unidad'])} | {color} |")
    return "\n".join(filas)


def cuantos_sanos(g: dict) -> str:
    return f"{rios._n(g['tramosSanos'])} tramos sanos de {g['aparatosSanos']} aparatos y {g['fallas']} fallas"


GRUPOS = ("conLluviaCadaQuincena", "normalEnTodoElPeriodo", "todosLosQueReportan")


@pytest.mark.parametrize("grupo", GRUPOS)
def test_las_tablas_de_los_cortes_son_las_de_la_prueba(texto, prueba, grupo):
    t = tabla_cortes(prueba[grupo])
    assert t in texto, t
    assert cuantos_sanos(prueba[grupo]) in texto


def _sanos(prueba: dict, grupo: str, corte: float) -> list[float]:
    return next(c["sanosSenalados"] for c in prueba[grupo]["cortes"] if c["corte"] == corte)


def test_el_resumen_de_las_tablas_y_el_corte_elegido_a_ciegas(texto, prueba):
    bajo, medio, techo = (_coma(_sanos(prueba, g, 14)[0]) for g in GRUPOS)
    assert f"entre {bajo} % y {medio} % de los aparatos que miden bien, y en total {techo} % de los que reportan" in texto
    ciego = prueba["corteACiegas"]
    a, b = _coma(min(ciego["cortes"])), _coma(max(ciego["cortes"]))
    assert f"no pasar de {_coma(ciego['meta'])} %" in texto
    assert f"Salieron cortes de {a} a {b}, y en el tramo que no se había usado señalaron {_con_intervalo(ciego['sanosSenalados'])}." in texto
    assert max(ciego["cortes"]) < 14 and all(0.75 <= c["hallados"]["30"][0] / 100 <= 0.85 for g in GRUPOS for c in prueba[g]["cortes"] if c["corte"] == 14)


def test_las_reglas_publicadas_llevan_su_medida(texto, prueba):
    devos, gsdr = prueba["reglasPublicadas"].values()
    tres, seis = devos["cortes"]
    for c in (tres, seis, gsdr["cortes"][0]):
        fila = " | ".join([_con_intervalo(c["sanosSenalados"]), *(f"{_coma(c['hallados'][d][0])} %" for d in ("15", "30", "50"))])
        assert f"| {fila} |" in texto, fila


def frase_adelante(prueba: dict) -> str:
    ocho, catorce = prueba["adelante"]
    n = rios._n
    return (f"Hubo {catorce['episodios']} rachas de {catorce['aparatos']} aparatos que pasaron de 14 y en las que después se esperaba "
            f"lluvia; otras {catorce['sinLluviaEsperada']} no se pueden juzgar. En los 14 días siguientes debieron registrarla "
            f"{n(catorce['lluviaEsperada'])} veces y lo hicieron {catorce['lluviaObservada']}. El {_con_intervalo(catorce['volvieronAMedirPct'])} "
            f"volvió a medir con normalidad. Con el corte de 8 fueron {ocho['episodios']} rachas y {ocho['sinLluviaEsperada']} sin juzgar, "
            f"{n(ocho['lluviaEsperada'])} esperadas y {ocho['lluviaObservada']} registradas, y volvió el {_con_intervalo(ocho['volvieronAMedirPct'])}.")


def frase_secos(prueba: dict) -> str:
    s = prueba["secos"]
    ocho, catorce = s["algunaVez"]
    return (f"Son {s['aparatos']} aparatos que miden bien donde llueve menos: tuvieron lluvia el {s['diasConLluviaPct']} % de los días. En 14 "
            f"meses, {ocho['aparatos']} pasaron alguna vez de 8, el {_con_intervalo(ocho['pct'])}, y {catorce['aparatos']} pasó de 14, el "
            f"{_con_intervalo(catorce['pct'])}. La costa peruana es mucho más seca que esos sitios: ahí esta prueba no dice nada.")


def test_los_limites_contra_el_satelite_son_los_del_programa(texto):
    assert f"Un día fuera de {_coma(revisa.MENOS_DIA)} a {_coma(revisa.MAS_DIA)} no cuenta (de menos," in texto
    assert f"si la quincena sale de {_coma(revisa.MENOS_QUINCENA)} a {_coma(revisa.MAS_QUINCENA)} se avisa" in texto


def gemelas(carpeta: Path) -> tuple[int, int]:
    """(días en que un aparato midió 1 mm o más y su gemelo informó, de esos, en cuántos el gemelo marcó cero)."""
    ap, _, mm = archivo.matriz(carpeta, B.ULTIMO, 15)
    dist = modelo.distancias_km(np.array([a.lat for a in ap]), np.array([a.lon for a in ap]))
    np.fill_diagonal(dist, np.inf)
    pares = [(i, int(np.argmin(d))) for i, d in enumerate(dist) if d.min() < veredicto.GEMELA_KM]
    del_otro = np.concatenate([mm[i][mm[j] >= 1] for i, j in pares])
    informo = del_otro[~np.isnan(del_otro)]
    return len(informo), int((informo < modelo.MOJADO_MM).sum())


def test_lo_que_paso_despues_de_senalar(texto, prueba):
    ocho, catorce = prueba["adelante"]
    assert frase_adelante(prueba) in texto, frase_adelante(prueba)
    assert f"los señalados dieron {_coma(catorce['razon'][0])} ({_coma(catorce['razon'][1])} a {_coma(catorce['razon'][2])})." in texto
    assert ocho["corte"] == 8 and catorce["razon"][0] == round(catorce["lluviaObservada"] / catorce["lluviaEsperada"], 2)


def test_los_mas_secos(texto, prueba):
    assert frase_secos(prueba) in texto, frase_secos(prueba)


def test_cuantas_noches_malas_se_simularon_y_cuanto_se_guarda_en_cada_una(texto):
    guardan = [n for *_, n in CASOS.values() if n is not None]
    assert f"Se simularon {len(CASOS)} noches malas:" in texto and f"En las {len(CASOS)}, tras una noche mala y una buena" in texto
    assert (f"En {len(guardan)} se sigue a cada aparato por su lugar, y la misma noche se guardan de {min(guardan)} a {max(guardan)} de los "
            f"{NUEVOS} valores nuevos. En las otras {len(CASOS) - len(guardan)} no se guarda ninguno y la corrida falla") in texto
    assert f"0 de {NUEVOS} valores nuevos en vez de {min(guardan)} a {max(guardan)}." in texto and f"{len(CASOS)} noches malas)." in texto


def test_dos_dias_con_la_gemela_mojada_son_comunes(texto, corrida):
    """Contado en las capas guardadas del SENAMHI, sin el satélite ni el modelo."""
    total, cero = gemelas(corrida[0])
    assert f"de {total} días en que un gemelo midió 1 mm o más, el otro marcó cero {cero} ({100 * cero / total:.0f} %)" in texto
    assert cero > 0.1 * total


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


def _estudios() -> tuple[list[dict], list[dict], list[dict]]:
    """Las estaciones del estudio que pasan el placebo, las que no lo pasan y las que tienen muy pocos desbordes para probarlo."""
    todas = json.loads((RAIZ / "data/rios/historial.json").read_text(encoding="utf-8"))["estaciones"]
    probadas = [e for e in todas if e["placebo"]["p"] is not None]
    return ([e for e in probadas if e["explica"]], [e for e in probadas if not e["explica"]], [e for e in todas if e not in probadas])


def test_las_estaciones_que_no_pasan_el_placebo_se_nombran_con_su_numero_y_cuantos_desbordes_tienen(texto):
    nombres, no = {k: v["nombre"] for k, v in rios.lee()[0].items()}, _estudios()[1]
    dichos = [f"{nombres[x['codigo']]} ({_coma(round(x['placebo']['percentil'], 2))}, con {x['placebo']['n']})" for x in no]
    assert dichos and [d for d in dichos if d not in texto] == []


def test_cuantas_estaciones_pasan_el_placebo(texto):
    assert [len(e) for e in _estudios()] == [12, 4, 8]
    for frase in ("Doce estaciones pasan la prueba. Cuatro no:", "Ocho tienen menos de cuatro desbordes con caudal"):
        assert frase in texto


def frase_el_tigre() -> str:
    """Lo que el caudal ordena mejor que el rojo, corte por corte, con cuántas crecidas y qué tan ancho es el intervalo."""
    a = json.loads((RAIZ / "data/rios/historial.json").read_text(encoding="utf-8"))["estaciones"]
    a = next(e for e in a if e["codigo"] == "4724A3F6")["adelante"]
    de = {k: f"{_coma(min(c[k] for c in a))} a {_coma(max(c[k] for c in a))}" for k in ("aucCaudal", "aucRojo", "crecidas", "conRegistro")}
    ic = sorted(x for c in a for x in c["ventajaAuc"]["ic95"])
    return (f"{de['aucCaudal']} contra {de['aucRojo']}. Cada corte se probó con {de['crecidas']} crecidas y solo {de['conRegistro']} registros, "
            f"así que la ventaja es incierta: sus intervalos van de {_coma(ic[0])} a {_coma(ic[-1])}")


def test_el_tigre_lleva_cuantas_crecidas_y_que_tan_incierto_es(texto):
    assert frase_el_tigre() in texto, frase_el_tigre()


def test_los_rios_que_se_desbordaron_con_menos_que_el_rojo(texto, ficha):
    t = tabla_bajo(ficha)
    assert t in texto, t
    assert f"Pasó en {t.count(chr(10)) - 1} estaciones" in texto


def frase_pasa_en(fichas: dict[str, dict], lectura: str) -> str:
    nombres = sorted(e["nombre"] for e in fichas.values() if e["lectura"] == lectura)
    return f"Pasa en {len(nombres)} estaciones: {', '.join(nombres[:-1])} y {nombres[-1]}."


@pytest.mark.parametrize("lectura", rios.OTRO_MOMENTO.values())
def test_donde_la_medida_no_es_de_cuando_salio_el_agua(texto, ficha, lectura):
    parrafo = next(p for p in texto.split("\n- ") if f"(`{lectura}`)" in p)
    assert frase_pasa_en(ficha, lectura) in parrafo, frase_pasa_en(ficha, lectura)


def test_en_cuantas_el_rojo_sale_de_un_boletin_que_lo_llama_critico(texto, ficha):
    con = [e["rojo"] for e in rios.lee()[0].values() if e["rojo"]]
    assert f"En {sum(r['critico'] for r in con)} de las {len(con)} estaciones el rojo sale de uno de ellos." in texto
    assert all(("crítico de inundación" in e["texto"]) == any(r["critico"] for r in _rojos(e)) for e in ficha.values())


def test_en_cuantas_la_diferencia_con_el_rojo_puede_ser_error_de_medida(texto, ficha):
    n = sum("puede ser error de medir el caudal" in e["texto"] for e in ficha.values())
    assert n >= 5 and f"el texto lo dice: pasa en {n} estaciones" in texto


def _menos_que_el_rojo(e: dict) -> float:
    """Cuánto menos que el rojo tenía el río en el desborde que pone el número, en %."""
    m = next(c for c in e["casos"] if c["id"] == e["desbordeDesde"])
    return 100 * (1 - m["valor"] / e["rojo"]["valor"])


def test_las_que_quedan_poco_debajo_del_rojo_se_nombran(texto, ficha):
    """Entre 10 y 20 % por debajo: el texto de la estación ya no duda de la medida, y el documento tiene que decirlo."""
    cerca = sorted((e["nombre"], round(_menos_que_el_rojo(e))) for e in ficha.values() if e["lectura"] == rios.BAJO)
    cerca = [f"{nombre} ({pct} %)" for nombre, pct in cerca if rios.EMPATE_PCT <= pct <= 20]
    assert cerca and f"Las diferencias de {' y '.join(cerca)} también caben en el error de muchas estaciones." in texto


def test_los_rojos_que_dejaron_de_valer(texto, ficha):
    """La tabla: cada estación, el valor que ya no vale, y el que se usa hoy."""
    tabla = texto.split("| Estación | Ya no vale |")[1].split("\n\n")[0].splitlines()[2:]
    assert f"Pasó en {('cero', 'una', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete')[len(tabla)]}:" in texto
    for fila in tabla:
        nombre, viejo, _, usa = (x.strip() for x in fila.strip("|").split("|"))
        rojo = ficha[nombre]["rojo"]
        assert usa.startswith(f"{rios._medida(rojo['valor'], ficha[nombre]['unidad']).split()[0]} (" if rojo else "Ninguno"), fila
        assert not rojo or viejo.split()[0] in [rios._medida(o["valor"], "").split()[0] for o in rojo["otros"]], fila


def _de_la_ana_con_otro_del_senamhi() -> dict[str, tuple[float, float]]:
    """Las estaciones que se comparan con el rojo de la ANA aunque el SENAMHI publicó uno: (el de la ANA, el del SENAMHI)."""
    rojos = {e["nombre"]: e["rojo"] for e in rios.lee()[0].values() if e["rojo"] and e["rojo"]["emisor"] == "ANA"}
    return {n: (r["valor"], o["valor"]) for n, r in rojos.items() for o in r["otros"] if o["emisor"] == "SENAMHI"}


def test_si_se_usa_el_de_la_ana_y_el_senamhi_publico_uno_se_dice_por_que(texto):
    """El SENAMHI va primero. Donde no, el documento lo explica: en la tabla de los que ya no valen, o aparte con los tres números."""
    tabla = texto.split("| Estación | Ya no vale |")[1].split("\n\n")[0]
    aparte = texto.split("**En tres se usa el de la ANA aunque")[1].split("\n\n")[0]
    faltan = {n: v for n, v in _de_la_ana_con_otro_del_senamhi().items() if f"| {n} |" not in tabla}
    assert len(faltan) == 3
    for nombre, (ana, senamhi) in faltan.items():
        assert senamhi < ana, f"{nombre}: «uno más bajo»"
        assert [x for x in (nombre, _coma(ana), _coma(senamhi)) if x not in aparte] == [], nombre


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
