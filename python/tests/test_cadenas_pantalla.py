"""La lista ``limites`` del documento, y los archivos que van con el código para que la ronda la arme sin una persona."""

from __future__ import annotations

import csv
import gzip
import json
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
pytest.importorskip("numpy")

from enso.cadenas import calor  # noqa: E402
from enso.cadenas import cultivos_abasto as abasto  # noqa: E402
from enso.cadenas import cultivos_casos as casos  # noqa: E402
from enso.cadenas import cultivos_diario as diario  # noqa: E402
from enso.cadenas import cultivos_limites as lim  # noqa: E402
from enso.cadenas import cultivos_pantalla as pantalla  # noqa: E402
from enso.cadenas.cultivos_siembras import siguiente  # noqa: E402
from enso.cadenas.datos_base import Fila  # noqa: E402
from enso.cadenas.documento import REVISION  # noqa: E402

JUEVES = date(2026, 12, 31)


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """Los archivos fijos y las semanas ya leídas, como los arma la ronda: un ``.csv.gz`` por archivo."""
    d = tmp_path_factory.mktemp("datos")
    for f in filter(Path.is_file, diario.FIJOS.iterdir()):
        shutil.copy(f, d / f.name)
    por_archivo = defaultdict(list)
    for fila in diario.lee_inicio(diario.FIJOS / diario.INICIO):
        por_archivo[diario.archivo(fila.serie)].append(fila)
    for nombre, filas in por_archivo.items():
        with gzip.open(d / f"{nombre}.csv.gz", "wt", encoding="utf-8", newline="") as g:
            csv.writer(g, lineterminator="\n").writerows([Fila._fields, *filas])
    return d


def _de(lista, regla):
    return next(x for x in lista if x["regla"] == regla)


def _donde(lista, lugar):
    return next(x for x in lista if x["lugar"] == lugar)


# --- con los archivos del repositorio -------------------------------------------------------------------------------------------

def test_con_los_archivos_fijos_sale_la_cosecha_que_se_sello_antes(carpeta):
    """La cosecha de enero de 2027 se escribió y selló el 1 de enero, antes de este programa: 30 % menos en los tres valles juntos, con noches de 19,3 contra 13,8."""
    enero = [c for c in _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["cosechas"] if c["cosecha"] == "2027-01" and c["lugar"] in ("1502", "1505", "1506")]
    assert [sum(c[k] for c in enero) / 3 for k in ("valor", "usual", "pct")] == pytest.approx([19.3, 13.8, -30.4], abs=0.11)
    assert {(c["siembra"], c["desde"], c["hasta"]) for c in enero} == {("2026-08", "2026-09-07", "2026-10-11")}, "sembrada en agosto: esas noches ya pasaron, no son las de hoy"


def test_salen_todas_las_reglas_y_el_nodo_del_calor_sin_una_semana_en_blanco(carpeta):
    assert [x["regla"] for x in pantalla.arma(carpeta, JUEVES)] == [r.regla for r in lim.reglas()]
    noches = calor.noches(carpeta)
    assert max(noches) == date(2026, 12, 21) and min(noches) == date(2018, 12, 31) and len(noches) == (max(noches) - min(noches)).days / 7 + 1


def test_la_receta_y_el_inicio_traen_lo_mismo(carpeta):
    """Una serie que esté en un lado y no en el otro dejaría la historia cortada el día en que empieza la red."""
    receta = diario._receta(diario.FIJOS / diario.RECETA)
    de_la_receta = {(s, p) for que in ("lluvia", "temperatura") for s, lugares in receta[que].items() for p in lugares}
    semanas = defaultdict(set)
    for f in diario.lee_inicio(diario.FIJOS / diario.INICIO):
        semanas[f.serie, f.lugar].add(f.fecha)
    assert set(semanas) == de_la_receta and len({frozenset(s) for s in semanas.values()}) == 1


def test_la_lluvia_sale_donde_se_juzgo_que_sirve(carpeta):
    with open(carpeta / "clima-provincias-servibles.csv", encoding="utf-8", newline="") as f:
        sirven = {(f"lluvia.total.imerg-{x['alimento']}", x["lugar"]) for x in csv.DictReader(f) if x["pisco"] in ("sirve", "duda")}
    pesos = {(s, p): sum(celdas.values()) for s, lugares in diario._receta(diario.FIJOS / diario.RECETA)["lluvia"].items() for p, celdas in lugares.items()}
    assert len(sirven) == 19 and sirven == set(pesos)
    assert list(pesos.values()) == pytest.approx([1] * len(pesos), abs=0.01), "los pesos de una provincia suman uno"


# --- qué dice y qué calla ------------------------------------------------------------------------------------------------------

def test_solo_la_papa_de_la_costa_lleva_cuanto_se_pierde(carpeta):
    limites = pantalla.arma(carpeta, JUEVES)
    assert [x["regla"] for x in limites if x["pierde"]] == ["papa-noche"]
    assert _de(limites, "papa-noche")["pierde"] == {"pct": -7.0, "menos": -4.0, "mas": -13.0, "por": "°C de noche sobre el límite"}
    assert all(not x["cosechas"] and not {"pct", "menos", "mas"} & set().union(*x["lugares"]) for x in limites if not x["pierde"])


def test_si_la_cifra_de_la_papa_deja_de_sostenerse_basta_con_marcarlo_en_la_tabla(carpeta, tmp_path):
    tabla = lim.REGLAS.read_text("utf-8")
    (tmp_path / "reglas.csv").write_text(tabla.replace(",media,si,", ",media,no,"), "utf-8")
    papa = _de(pantalla.arma(carpeta, JUEVES, tmp_path / "reglas.csv"), "papa-noche")
    assert papa["pierde"] is None and papa["cosechas"] == [] and papa["lugares"]


def test_lo_que_los_estudios_esperaban_de_cada_temporada(carpeta):
    """Solo 2023 y 2026 tuvieron noches calurosas mientras se formaba la papa que Lima cosecha de setiembre a diciembre. Lo de 2026 se selló el 1 de enero: 21, 26 y 25 % en octubre, noviembre y diciembre."""
    sale = pantalla._esperaba(pantalla.lee(carpeta, JUEVES), lim.reglas()[0])
    assert list(sale) == list(range(2019, 2027)) and {a for a, v in sale.items() if v <= -15} == {2023, 2026} and min(v for a, v in sale.items() if a not in (2023, 2026)) > -1
    assert sale[2026] == pytest.approx(-25, abs=1)


def _con_lima(carpeta, tmp_path, rinde):
    """La misma carpeta, con noviembre y diciembre de 2026 cosechados: 1 000 ha cada mes en Lima, a ``rinde`` toneladas. En Ica y Arequipa, lo usual."""
    shutil.copytree(carpeta, tmp_path, dirs_exist_ok=True)
    filas = [Fila._fields, *(x.values() for x in pantalla.filas(carpeta, "midagri-papa.csv.gz"))]
    filas += [(f"{que}.papa", lugar, f"2026-{m}-01", v, "2027-03-01") for m in (11, 12) for lugar, t in (("15", rinde), ("11", 36), ("04", 36)) for que, v in (("cosecha", 1000), ("produccion", 1000 * t))]
    with gzip.open(tmp_path / "midagri-papa.csv.gz", "wt", encoding="utf-8", newline="") as g:
        csv.writer(g, lineterminator="\n").writerows(filas)
    return _de(pantalla.arma(tmp_path, JUEVES), "papa-noche")


def test_si_la_cosecha_desmiente_la_cifra_se_va_sola_y_se_dice_por_que(carpeta, con_firma, tmp_path):
    """Nadie tiene que estar mirando el día que salga la cosecha de diciembre."""
    bien, mal = _con_lima(carpeta, tmp_path / "a", 22), _con_lima(carpeta, tmp_path / "b", 31)
    assert bien["pierde"] and bien["cosechas"] and bien["casos"]["cosechas"] and "de setiembre a diciembre, la región Lima rindió por hectárea 2" in bien["enElPeru"]
    assert mal["pierde"] is None and mal["cosechas"] == [] and "cosechas" not in mal["casos"] and "la cosecha no lo confirmó" in mal["enElPeru"]


def test_una_semana_entra_cuando_paso_su_domingo(carpeta):
    def hasta(corte):
        return {x["hasta"] for x in pantalla.arma(carpeta, corte)}
    assert hasta(date(2026, 12, 27)) == {"2026-12-27", None} and hasta(date(2026, 12, 26)) == {"2026-12-20", None}
    with pytest.raises(ValueError, match="ninguna semana de temperatura hasta el 2018-12-31"):
        pantalla.arma(carpeta, date(2018, 12, 31))


def test_una_regla_que_no_se_mide_no_dice_hasta_cuando_ni_de_donde(carpeta):
    agua = _de(pantalla.arma(carpeta, JUEVES), "papa-agua")
    assert (agua["lugares"], agua["cosechas"], agua["hasta"], agua["fuente"]) == ([], [], None, None) and agua["estudio"]["url"].startswith("https://")


def test_el_tomate_de_ica_pasa_y_su_papa_no_cuenta(carpeta):
    """En diciembre Ica tiene tomate en flor con 25 °C pasados. Sus noches también pasan los 15, y no hay papa formando tubérculos: no daña nada."""
    limites = pantalla.arma(carpeta, JUEVES)
    tomate, papa = (_donde(_de(limites, r)["lugares"], "1101") for r in ("tomate-cuajado", "papa-noche"))
    assert (tomate["nombre"], tomate["estado"], tomate["cuenta"]) == ("Ica", "pasa", True) and tomate["enEtapa"] > 2
    assert (papa["estado"], papa["cuenta"], papa["enEtapa"]) == ("pasa", False, 0.0)


def test_las_provincias_frescas_que_mandan_a_lima_se_dicen_y_las_de_campos_tibios_y_frios_no(carpeta):
    """Huancayo pone dos de cada tres kilos de zanahoria y el límite le queda lejos. La papa de Huánuco va de un valle tibio a la sierra alta: su promedio está fresco y no se dice."""
    limites = pantalla.arma(carpeta, JUEVES)
    papa, zanahoria = (_de(limites, r) for r in ("papa-noche", "zanahoria-calor"))
    assert {"Huancayo", "Tarma", "Huamanga"} <= {x["nombre"] for x in papa["frescas"]} and papa["sinDecir"] == ["Huánuco", "Ambo"]
    assert _donde(papa["frescas"], "1201")["valor"] == pytest.approx(8.1, abs=0.11) and _donde(zanahoria["frescas"], "1201")["valor"] < zanahoria["limite"] - 5
    assert [x["regla"] for x in limites if "frescas" in x] == ["papa-noche", "tomate-cuajado", "zanahoria-calor", "cebolla-bulbo"], "las que mandan limón ya están en su regla"


def _sin_semanas(carpeta, tmp_path, quita):
    """La misma carpeta, sin las filas de las que ``quita`` dice que sí."""
    shutil.copytree(carpeta, tmp_path, dirs_exist_ok=True)
    for nombre in pantalla.TEMPERATURA:
        filas = [x for x in pantalla.filas(carpeta, nombre) if not quita(x)]
        with gzip.open(tmp_path / nombre, "wt", encoding="utf-8", newline="") as g:
            csv.writer(g).writerows([filas[0].keys(), *(x.values() for x in filas)])
    return tmp_path


ULTIMA = "2026-12-21"


def _donde_estan(limites):
    return {x["regla"]: {y["lugar"] for y in x["lugares"]} for x in limites}


def _con_cosecha(limites):
    return {c["lugar"] for x in limites for c in x["cosechas"]}


def test_un_lugar_que_calla_sale_de_la_lista_y_los_demas_siguen_al_dia(carpeta, tmp_path):
    """Sin la última semana de un lugar se mostraba la lista entera de antes, o la página rechazaba el documento con los precios dentro."""
    todos = pantalla.arma(carpeta, JUEVES)
    primero, *resto = _de(todos, "papa-noche")["lugares"]
    callado = primero["lugar"]
    sin, callan = pantalla.arma_con_los_que_hay(_sin_semanas(carpeta, tmp_path / "x", lambda x: (x["lugar"], x["fecha"]) == (callado, ULTIMA)), JUEVES)
    assert (callan, _de(sin, "papa-noche")["lugares"]) == ([primero["nombre"]], resto)
    assert _donde_estan(sin) == {k: v - {callado} for k, v in _donde_estan(todos).items()}
    assert callado not in _con_cosecha(sin)


def test_si_a_todos_les_falta_una_semana_la_lista_es_la_de_la_anterior(carpeta, tmp_path):
    """Cuatro semanas con una menos serían tres que dicen ser cuatro."""
    sin, callan = pantalla.arma_con_los_que_hay(_sin_semanas(carpeta, tmp_path / "x", lambda x: x["fecha"] == "2026-12-14"), JUEVES)
    assert callan == [] and sin == pantalla.arma(carpeta, date(2026, 12, 13))


def test_uno_que_se_adelanta_no_saca_a_los_demas(carpeta, tmp_path):
    primero = _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["lugares"][0]["lugar"]
    solo, callan = pantalla.arma_con_los_que_hay(_sin_semanas(carpeta, tmp_path / "x", lambda x: x["lugar"] != primero and x["fecha"] == ULTIMA), JUEVES)
    assert callan == [] and solo == pantalla.arma(carpeta, date(2026, 12, 20))



def test_un_lugar_que_entra_con_la_ronda_andando_trae_su_historia(carpeta, tmp_path):
    """La ronda solo relee cinco semanas: sin esto, sumar Islay detendría la lista entera durante medio año."""
    nuevo = _sin_semanas(carpeta, tmp_path, lambda x: x["lugar"] == "0407" and x["fecha"] < "2026-11-23")
    assert pantalla.arma(nuevo, JUEVES) == pantalla.arma(carpeta, JUEVES)


def test_islay_va_aparte_de_la_provincia_de_arequipa(carpeta):
    """Las dos son de la misma región. En las noches de la cosecha de enero, ni el valle de la provincia de Arequipa pasa de 15 °C, e Islay sí."""
    enero = {c["lugar"]: c for c in _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["cosechas"] if c["cosecha"] == "2027-01"}
    assert (enero["0407"]["nombre"], enero["0401"]["nombre"]) == ("Islay", "Arequipa")
    assert 10 < enero["0401"]["valor"] < 14 and enero["0401"]["pct"] == 0 and enero["0407"]["valor"] > 17 and enero["0407"]["pct"] < -10


def test_la_tabla_de_reglas_no_tiene_una_coma_de_mas():
    """Pasó el 1 de enero de 2027: un texto con coma y sin comillas dejó su segunda mitad fuera de la tabla."""
    for nombre in ("cultivos_limites.csv", "cultivos_limites_estudios.csv"):
        with open(lim.AQUI / nombre, encoding="utf-8", newline="") as f:
            assert len({len(x) for x in csv.reader(f)}) == 1, nombre


def test_ocho_meses_de_siembras_y_ninguna_ya_cosechada(carpeta):
    """La papa se cosecha cinco meses después: lo sembrado en abril se cosechó en setiembre, y todavía es noticia."""
    siembras = {c["siembra"] for c in _de(pantalla.arma(carpeta, JUEVES), "papa-noche")["cosechas"]}
    assert siembras == {f"2026-{m:02d}" for m in range(4, 10)}


# --- el último medio año ---------------------------------------------------------------------------------------------------------

def test_cada_domingo_de_atras_dice_lo_que_la_pantalla_dijo_ese_dia(carpeta):
    """La lista armada con el corte en cada domingo es la prueba: lo que se ve atrás no puede ser distinto de lo que se vio entonces."""
    hoy = pantalla.arma(carpeta, JUEVES)
    for atras in (0, 1, 9, 25):
        domingo = date(2026, 12, 27) - atras * lim.SEMANA
        for x, antes in zip(hoy, pantalla.arma(carpeta, domingo), strict=True):
            assert x["semanas26"][-1 - atras:][:1] == ([domingo.isoformat()] if x["lugares"] else []), x["regla"]
            vistos = [(a["lugar"], a["serie"][-1 - atras], a["usuales"][-1 - atras], a["etapas"][-1 - atras]) for a in x["lugares"]]
            assert vistos == [(a["lugar"], a["valor"], a["usual"], a["enEtapa"]) for a in antes["lugares"]], (x["regla"], domingo)


def test_son_veintiseis_semanas_seguidas(carpeta):
    limites = pantalla.arma(carpeta, JUEVES)
    domingos = [(date(2026, 7, 5) + i * lim.SEMANA).isoformat() for i in range(26)]
    sin_medida = ("papa-sierra", "papa-agua", "tomate-agua", "cebolla-agua")
    assert {x["regla"]: x["semanas26"] for x in limites} == {x["regla"]: [] if x["regla"] in sin_medida else domingos for x in limites}


def test_ningun_lugar_trae_menos_semanas_ni_una_linea_plana(carpeta):
    lugares = [a for x in pantalla.arma(carpeta, JUEVES) for a in x["lugares"]]
    assert {len(a["serie"]) for a in lugares} == {len(a["usuales"]) for a in lugares} == {26} and min(len(set(a["serie"])) for a in lugares) > 5


def test_una_semana_que_no_se_leyo_deja_cuatro_en_blanco(carpeta):
    """El promedio es de cuatro semanas: sin la del 7 de setiembre no se saben las que la usan, y las demás siguen."""
    leido = pantalla.lee(carpeta, JUEVES)
    papa = next(r for r in lim.reglas() if r.regla == "papa-noche")
    hueco = {c: {d: v for d, v in x.items() if d != date(2026, 9, 7)} for c, x in leido.semanal.items()}
    lunes = [date(2026, 8, 31) + i * lim.SEMANA for i in range(6)]
    con, sin = (lim.historia(t, leido.normales, papa, "1501", lunes) for t in (leido.semanal, hueco))
    assert sin[0] == [con[0][0], None, None, None, None, con[0][5]] and sin[1] == con[1]


def test_lo_usual_de_una_semana_es_el_de_sus_cuatro_y_no_el_de_su_mes():
    """La que empieza el 7 de setiembre usa tres semanas de agosto: con 10 °C en agosto y 14 en setiembre, lo usual es 11."""
    papa = next(r for r in lim.reglas() if r.regla == "papa-noche")
    dias = {date(2026, 8, 3) + i * lim.SEMANA: 16.04 for i in range(6)}
    clave = ("minima", "papa", "1501")
    assert lim.historia({clave: dias}, {clave: {8: 10.0, 9: 14.0}}, papa, "1501", [date(2026, 9, 7)]) == ([16.0], [11.0])


def test_lo_que_se_lee_en_pantalla_no_habla_de_nuestro_trabajo(carpeta):
    """P pidió que en la pantalla no se vea qué leímos, qué probamos ni qué no pudimos."""
    de_trabajo = re.compile(r"le[ií]d[oa]|probar|prueba|regla|sin dato|no se pudo", re.I)
    for x in pantalla.arma(carpeta, JUEVES):
        assert "{" not in x["enElPeru"], x["regla"]
        assert not [t for k in ("etapa", "quePasa", "enElPeru", "cuidado") if (t := de_trabajo.search(x[k]))], x["regla"]


# --- once años seguidos ---------------------------------------------------------------------------------------------------------

#: 2018 a 2026 otra vez, a continuación: 417 semanas después. Los años que vienen no se conocen, y estos traen un Niño, años frescos y uno usual.
OTRA_VEZ = timedelta(weeks=417)
REVISA = """import { readFileSync } from 'node:fs'; const { revisa } = await import(process.argv[1]);
const nodo = { id: 'calor', nombre: 'Calor', unidad: '°C', lugar: 'la costa', grupo: 'clima', fuente: null, hoy: { valor: null, motivo: 'no viene al caso' }, serie: [] };
const listas = Object.fromEntries(['origenes', 'caminos', 'enlaces', 'juntos', 'aportes', 'pronosticos', 'respuestas'].map((l) => [l, []]));
for (const { dia, hasta, limites } of JSON.parse(readFileSync(0, 'utf8'))) {
  try { revisa({ schema: 'tablero-cadenas/1', demo: false, examen: null, generado: `${dia}T15:00:00Z`, datosHasta: hasta, nodos: [nodo], ...listas, limites }); } catch (e) { console.log(dia, e.message); }
}"""


#: Cada tres meses, de 2020 a 2030, y agosto, cuando las últimas cuatro semanas empiezan en julio.
CORTES = [date(a, m, 18) for a in range(2020, 2031) for m in (1, 4, 7, 8, 10)]


@pytest.fixture(scope="module")
def con_firma(tmp_path_factory):
    """La de los tres casos la pone quien valida, y puede quitarla. Aquí va una de mentira, para probar el camino entero."""
    ruta = tmp_path_factory.mktemp("firma") / casos.FIRMA.name
    ruta.write_text('{"firma": "la prueba", "hecha": "2027-01-01", "alimentos": ["papa", "tomate", "zanahoria", "cebolla", "limon", "choclo", "camote"]}', encoding="utf-8")
    antes = casos.lee(ruta)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(casos, "lee", lambda: antes)
        yield


@pytest.fixture(scope="module")
def once_anios(carpeta, con_firma, tmp_path_factory):
    """Lo que la ronda armaría en cada corte, con los tres casos."""
    d = shutil.copytree(carpeta, tmp_path_factory.mktemp("once") / "datos")
    for nombre in pantalla.TEMPERATURA:
        filas = list(pantalla.filas(d, nombre))
        corridas = [{**x, **{k: (date.fromisoformat(x[k]) + OTRA_VEZ).isoformat() for k in ("fecha", "publicado")}} for x in filas]
        with gzip.open(d / nombre, "wt", encoding="utf-8", newline="") as g:
            w = csv.DictWriter(g, Fila._fields, lineterminator="\n")
            w.writeheader()
            w.writerows(filas + corridas)
    dias = [(date(2014, 1, 1) + timedelta(days=n)).isoformat() for n in range(365 * 17)]
    de = {("origen.papa", lugar): t for lugar, t in (("15", 420), ("1502", 140), ("1508", 70), ("12", 280), ("1201", 280))}  # de Lima 420 t cada miércoles, y de ellas 1502 manda 140 y 1508 manda 70; de Junín, 280
    for nombre, cargas, cuando in ((abasto.ORIGEN, de, dias[::7]), ("siea-ingreso.csv.gz", {("ingreso.papa", "lima-mayor"): 100}, dias)):
        with gzip.open(d / nombre, "wt", encoding="utf-8", newline="") as g:
            csv.writer(g, lineterminator="\n").writerows([Fila._fields, *((*que, x, t, x) for x in cuando for que, t in cargas.items())])
    return {corte: pantalla.arma(d, corte) for corte in CORTES}


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
def test_la_pagina_acepta_los_limites_de_cualquier_anio(once_anios):
    """Un año fresco después de uno caliente detenía la página entera: la cuenta daba más cosecha que lo usual, y la revisión solo admite pérdidas."""
    docs = [{"dia": (c + timedelta(days=1)).isoformat(), "hasta": c.isoformat(), "limites": x} for c, x in once_anios.items()]
    r = subprocess.run(["node", "--input-type=module", "-e", REVISA, REVISION.as_uri()], input=json.dumps(docs), capture_output=True, text=True, timeout=60, check=True)
    assert r.stdout.splitlines() == []


def _de_abril(lista):
    """Año → % de la papa que Lima sembró en abril, con su etapa ya completa."""
    return {c["siembra"][:4]: c["pct"] for c in _de(lista, "papa-noche")["cosechas"] if (c["lugar"], c["siembra"][5:], c["completa"]) == ("1501", "04", True)}


def test_en_once_anios_hay_cosechas_con_perdida_y_sin_ella(once_anios):
    """Para que la de arriba pruebe algo: la papa de Lima pierde en los años calientes, y en los frescos sale 0."""
    sale = {a: pct for lista in once_anios.values() for a, pct in _de_abril(lista).items()}
    assert max(sale[a] for a in ("2023", "2026")) < -15
    assert {sale[a] for a in ("2021", "2022", "2024", "2029", "2030")} == {0}


def _empezadas(lista):
    """De cuántas cosechas de los tres casos ya pasó alguna semana."""
    hasta, tres = _de(lista, "papa-noche")["hasta"], _de(lista, "papa-noche")["casos"]["cosechas"]
    return sum(c["desde"] <= hasta for c in tres), len(tres)


def test_los_tres_casos_de_once_anios_traen_cosechas_sin_empezar_y_a_medias(once_anios):
    """Para que la revisión de la página vea las dos clases. Nunca falta qué decir: siempre hay algo que se cosecha de ahí a un año."""
    a_medias, todas = zip(*map(_empezadas, once_anios.values()))
    assert 0 < sum(a_medias) < sum(todas) and min(todas) > 0
    assert all(_de(lista, r.regla)["casos"] for lista in once_anios.values() for r in lim.reglas() if r.se_calcula)


def test_en_cada_corte_se_dice_cuanto_llega_a_lima_de_esos_valles(once_anios):
    """30 de cada 100 toneladas, en cuatro temporadas que ya terminaron y de los mismos meses que las cosechas que vienen."""
    for corte, lista in once_anios.items():
        tres = _de(lista, "papa-noche")["casos"]
        assert tres["abasto"]["pct"] == [30] * 4 and max(m for t in tres["abasto"]["temporadas"] for m in t) < f"{corte:%Y-%m}", corte
        assert {m[5:] for t in tres["abasto"]["temporadas"] for m in t} == {x["cosecha"][5:] for x in tres["cosechas"]}, corte


def test_lo_que_faltaria_en_lima_va_con_los_tres_casos(once_anios):
    """Lo que revisa la página está en ``cadenas-documento.test.mjs``. Aquí, que salga siempre, de los mismos meses, y que en algún corte no sea un cero."""
    de = [_de(lista, "papa-noche")["casos"] for lista in once_anios.values()]
    assert all(x["lima"]["meses"] == sorted({c["cosecha"] for c in x["cosechas"]}) and "lima" not in x["abasto"] for x in de)
    assert max(x["lima"]["da"][2][1] for x in de) > 5


def test_lo_que_mandaron_esos_valles_sale_de_la_ultima_temporada(once_anios):
    """La papa inventada llega pareja: lo que cambia entre cortes es qué temporada es."""
    pasos = [(x["lima"]["paso"], x["abasto"]["temporadas"][-1]) for x in (_de(lista, "papa-noche")["casos"] for lista in once_anios.values()) if "paso" in x["lima"]]
    assert len(pasos) > 2 and all(paso["meses"] == ultima and paso["hasta"][:7] == ultima[-1] for paso, ultima in pasos)


@pytest.fixture
def con_cargas(tmp_path):
    """Cada miércoles desde 2019, en t: Barranca 20, Huaura 20, el resto de Lima 0 y Junín 60. En diciembre de 2026, Barranca manda 2 y Huaura no cambia."""
    dias = [date(2019, 1, 2) + timedelta(days=7 * n) for n in range(417)]
    barranca = {d: 2 if d >= date(2026, 11, 30) else 20 for d in dias}
    origen = [("origen.papa", lugar, d, t, d) for d in dias for lugar, t in (("15", 20 + barranca[d]), ("1502", barranca[d]), ("1508", 20), ("12", 60))]
    ingreso = [("ingreso.papa", "lima-mayor", d + timedelta(days=k), (80 + barranca[d]) / 7, d) for d in dias for k in range(-2, 5)]
    for nombre, filas in ((abasto.ORIGEN, origen), ("siea-ingreso.csv.gz", ingreso)):
        with gzip.open(tmp_path / nombre, "wt", encoding="utf-8", newline="") as g:
            csv.writer(g, lineterminator="\n").writerows([Fila._fields, *filas])
    return tmp_path


def test_lo_que_mandaron_es_de_los_lugares_que_podrian_perder(con_cargas, monkeypatch):
    """Huaura no pierde en ningún caso: diciembre es 92 % menos de Barranca, no 56 de las dos. Y lo que quita el calor es lo de la regla en esa cosecha, no en la que viene. El mercado creció 25 %: lo usual también."""
    pedidas = []
    monkeypatch.setattr(lim, "cosechas", lambda t, n, s, rs, desde: pedidas.append(desde) or [SimpleNamespace(lugar="1502", cosecha=m, pierde_menos=menos, pierde_mas=mas) for m, menos, mas in (("2026-12", -14.0, -47.0), ("2027-01", -1.0, -2.0))])
    monkeypatch.setattr(pantalla.crecimiento, "carga", lambda carpeta: {date(2018, 12, 31) + timedelta(days=7 * n): 1.25 for n in range(417)})
    caso = lambda mas: {"pct": mas / 2, "menos": 0.0, "mas": mas, "alMenos": False}  # noqa: E731
    cosechas = [{"lugar": x, "nombre": n, "cosecha": m, "da": [caso(0.0), caso(0.0), caso(mas)]} for x, n, mas in (("1502", "Barranca", -9.0), ("1508", "Huaura", 0.0)) for m in ("2027-11", "2027-12")]
    regla = lim.reglas()[0]
    leido = pantalla.Leido({}, {}, {}, {})
    paso = pantalla._con_abasto(con_cargas, {"cosechas": cosechas}, leido, regla, date(2026, 12, 31))["lima"]["paso"]
    assert (paso["porMes"], paso["demas"], paso["hasta"]) == ([-20, -34], -20, "2026-12-27")
    assert (paso["calor"]["mandaron"], paso["calor"]["quita"], pedidas) == (-92, [14, 47], [siguiente("2026-11", -regla.cosecha)])


def test_una_semana_que_ya_paso_y_nadie_ha_leido_todavia_no_decide_una_cosecha(carpeta, con_firma):
    """La última de la papa de julio de 2026 empieza el 7 de setiembre y se lee cuando pasa su domingo. Con ella, la cosecha deja de estar en los tres casos."""
    def de_julio(corte):
        return [x["lugar"] for x in _de(pantalla.arma(carpeta, corte), "papa-noche")["casos"]["cosechas"] if x["siembra"] == "2026-07"]
    assert len(de_julio(date(2026, 9, 11))) == 9 and de_julio(date(2026, 9, 14)) == []


def test_sin_la_firma_de_quien_valida_la_lista_sale_igual_y_sin_los_tres_casos(carpeta, con_firma, monkeypatch, tmp_path):
    con, sin = pantalla.arma(carpeta, JUEVES), casos.lee()._replace(firma=None)
    monkeypatch.setattr(casos, "lee", lambda: sin)
    assert pantalla.arma(carpeta, JUEVES) == [{k: v for k, v in x.items() if k != "casos"} for x in con]
