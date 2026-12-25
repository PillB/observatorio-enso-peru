"""Desbordes frente al umbral rojo (enso/estaciones/rios.py y tools/backtest_rios.py, docs/estaciones-y-rios.md).

Los datos publicados se revisan contra sus propias reglas, y el estudio de 45 años se rehace con el caudal real de El
Tigre (CAMELS-PE, CC BY 4.0) y contado además por otro camino.
"""

from __future__ import annotations

import csv
import gzip
import json
import math
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
from jsonschema import Draft202012Validator  # noqa: E402

from enso.estaciones import rios  # noqa: E402
from tools import backtest_rios as bt  # noqa: E402

FIX = Path(__file__).parent / "fixtures" / "estaciones"
ESQUEMA = Path(__file__).resolve().parents[2] / "docs/estaciones/desbordes.schema.json"


def _estacion(**k):
    return {"codigo": "x", "nombre": "X", "rio": "R", "departamento": "D", "unidad": "m³/s", "enVivo": True, "cauce": None,
            "rojo": {"valor": 100, "publicado": "2026-01", "fuente": "https://a.pe/x"}, **k}


def _caso(valor, desborde="si", **k):
    si = desborde == "si"
    return {"id": f"c{valor}{desborde}{k.get('fecha', '')}", "estacion": "x", "fecha": "2025-03-01", "valor": valor, "unidad": "m³/s",
            "rojoEntonces": 100, "desborde": desborde, "lugar": "Allí" if si else None, "tramo": "mismo" if si else None,
            "alcance": "cultivos" if si else None, "confianza": "alta", "nota": None, "fuenteValor": "https://a.pe/v",
            "fuenteDesborde": None if desborde == "sin_dato" else "https://a.pe/d", **k}


def _aparte(*casos):
    """Un caso por mes, para que cada uno sea una crecida distinta."""
    return [{**c, "fecha": f"2025-{k:02d}-01"} for k, c in enumerate(casos, 1)]


# --- Los datos que se publican -------------------------------------------------------------------------------------------

def test_el_documento_cumple_el_esquema_y_no_depende_de_la_hora():
    doc = rios.documento()
    esquema = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    assert list(Draft202012Validator(esquema).iter_errors(doc)) == []
    assert rios.documento() == doc and len(doc["estaciones"]) >= 50


def test_cada_desborde_afirmado_o_negado_tiene_fuente_propia():
    _, casos, _ = rios.lee()
    dicho = [c for c in casos if c["desborde"] != "sin_dato"]
    assert len(dicho) >= 60
    assert all(c["fuenteDesborde"] for c in dicho)
    # la misma página puede dar el caudal y el desborde, pero no debería ser lo normal
    assert sum(c["fuenteDesborde"] == c["fuenteValor"] for c in dicho) < 0.5 * len(dicho)


@pytest.mark.parametrize("cambio, dice", [
    ({"fuenteDesborde": None}, "falta la fuente"), ({"lugar": ""}, "falta lugar"), ({"estacion": "y"}, "desconocida"),
    ({"unidad": "m"}, "unidad"), ({"valor": 0}, "valor y fuente"), ({"fuenteValor": "http://a.pe"}, "valor y fuente"),
    ({"desborde": "quizás"}, "fuera de lista"), ({"desborde": "sin_dato"}, "lo que no se sabe"),
    ({"desborde": "sin_dato", "lugar": None}, "lo que no se sabe"), ({"fecha": "1999-05"}, "isoformat")])
def test_un_caso_mal_escrito_no_se_publica(cambio, dice):
    with pytest.raises(ValueError, match=dice):
        rios.revisa_caso({**_caso(120), **cambio}, {"x": _estacion()})


@pytest.mark.parametrize("cambio", [{"valor": 0}, {"valor": -5}, {"fuente": "http://a.pe"}])
def test_un_rojo_sin_valor_o_sin_fuente_no_se_publica(cambio):
    with pytest.raises(rios.DatoMalo, match="el rojo necesita valor y fuente"):
        rios.revisa_estacion(_estacion(rojo={**_estacion()["rojo"], **cambio}))


def test_una_estacion_repetida_no_pisa_a_la_otra(tmp_path):
    e = json.dumps({"estaciones": [_estacion(), _estacion(rio="Otro")]})
    (tmp_path / "estaciones.json").write_text(e, encoding="utf-8")
    with pytest.raises(rios.DatoMalo, match="códigos repetidos"):
        rios.lee(tmp_path)


def test_con_un_dato_malo_el_comando_falla_y_no_escribe(tmp_path, monkeypatch, capsys):
    for n in ("estaciones.json", "historial.json", "casos.json"):
        (tmp_path / n).write_bytes((rios.DATOS / n).read_bytes())
    d = json.loads((tmp_path / "casos.json").read_text(encoding="utf-8"))
    d["casos"].append(d["casos"][0])
    (tmp_path / "casos.json").write_text(json.dumps(d), encoding="utf-8")
    bueno = rios.documento
    monkeypatch.setattr(rios, "documento", lambda: bueno(tmp_path))
    assert rios.main(["--salida", str(tmp_path / "s.json")]) == 2 and not (tmp_path / "s.json").exists()
    assert "::error::ríos: DatoMalo: casos.json: hay casos repetidos" in capsys.readouterr().err


# --- Qué se dice ---------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("casos, lectura, cual", [
    ([_caso(99.9), _caso(150)], "bajo_el_rojo", 99.9),
    ([_caso(100), _caso(150)], "desde_el_rojo", 100),
    ([_caso(150), _caso(80, "sin_dato")], "desde_el_rojo", 150),                   # el silencio no pone el número
    ([_caso(150), _caso(80, tramo="lejos"), _caso(70, tramo="arriba")], "desde_el_rojo", 150),
    ([_caso(150), _caso(80, confianza="baja")], "desde_el_rojo", 150),
    ([_caso(130, "no"), _caso(120, "sin_dato")], "sin_desborde_confirmado", None)])
def test_el_numero_sale_del_desborde_confirmado_mas_bajo_del_mismo_tramo(casos, lectura, cual):
    f = rios.ficha(_estacion(), _aparte(*casos), None)
    assert f["lectura"] == lectura
    assert next((c["valor"] for c in f["casos"] if c["id"] == f["desbordeDesde"]), None) == cual


def test_las_crecidas_en_rojo_se_cuentan_con_tres_respuestas():
    casos = _aparte(_caso(100), _caso(120, tramo="lejos"), _caso(130, "no"), _caso(140, "sin_dato"), _caso(99, "sin_dato"))
    f = rios.ficha(_estacion(), casos, None)
    assert f["enRojo"] == {"total": 4, "conDesborde": 1, "sinDesborde": 1, "sinSaberse": 2}
    assert "4 crecidas revisadas: 1 con desborde confirmado, 1 sin desborde según la autoridad, 2 sin saberse" in f["texto"]


def test_si_de_ninguna_crecida_en_rojo_se_sabe_no_se_cuenta_como_sin_desborde():
    f = rios.ficha(_estacion(), _aparte(_caso(130, "sin_dato"), _caso(140, "sin_dato")), None)
    assert f["texto"].endswith("Llegó al rojo en 2 crecidas revisadas, y no se sabe si desbordó.")


def test_el_historial_separa_lo_que_paso_el_rojo_de_lo_que_no():
    """5 + 3 crecidas desde el rojo, con 2 + 1 registros; de los 7 registros, los otros 4 fueron sin llegar."""
    h = {"conRegistro": 7, "tramos": [{"desde": 0.85, "crecidas": 9, "conRegistro": 4}, {"desde": 1.0, "crecidas": 5, "conRegistro": 2},
                                      {"desde": 1.25, "crecidas": 3, "conRegistro": 1}]}
    texto = rios.ficha(_estacion(), [_caso(120)], h)["texto"]
    assert "pasó el rojo en 8 crecidas y 3 dejaron registro de desborde; otras 4 lo dejaron sin llegar al rojo." in texto


def test_los_casos_van_del_mas_nuevo_al_mas_viejo_y_la_frase_no_repite_el_punto():
    casos = [_caso(120, fecha=f, unidad="m s.n.m.") for f in ("2024-02-01", "2026-02-01", "2025-02-01")]
    f = rios.ficha(_estacion(unidad="m s.n.m."), casos, None)
    assert [c["fecha"][:4] for c in f["casos"]] == ["2026", "2025", "2024"]
    assert "El rojo publicado es 100 m s.n.m. Llegó" in f["texto"]


def test_si_ya_se_desbordo_con_menos_que_el_rojo_eso_va_primero():
    assert rios.ficha(_estacion(), [_caso(80), _caso(150)], None)["texto"].startswith("Ya se desbordó con menos que el rojo: 80 m³/s")


@pytest.mark.parametrize("dias, cual, total", [((2, 7, 10), 145, 1), ((2, 7, 14), 145, 1), ((2, 7, 15), 95, 1), ((2, 10, 18), 95, 2)])
def test_un_desborde_despues_de_otro_mayor_no_dice_con_cuanta_agua_empieza(dias, cual, total):
    """Como en Puchaca en diciembre de 2026: llega al rojo, se desborda con 145 y tres días después sigue afuera con 95."""
    casos = [_caso(v, d, fecha=f"2025-03-{k:02d}") for v, d, k in zip((100, 145, 95), ("sin_dato", "si", "si"), dias)]
    f = rios.ficha(_estacion(), casos, None)
    assert next(c["valor"] for c in f["casos"] if c["id"] == f["desbordeDesde"]) == cual
    assert f["enRojo"]["total"] == total and f["enRojo"]["conDesborde"] == 1


def test_una_crecida_con_un_no_y_un_silencio_queda_sin_saberse():
    casos = [_caso(120, "no", fecha="2025-03-01"), _caso(130, "sin_dato", fecha="2025-03-04")]
    assert rios.ficha(_estacion(), casos, None)["enRojo"] == {"total": 1, "conDesborde": 0, "sinDesborde": 0, "sinSaberse": 1}


def test_un_cauce_cambiado_se_dice_solo_si_el_caso_es_anterior():
    e = _estacion(cauce={"desde": "2025-06-01", "nota": "Se dragó.", "fuente": "https://a.pe/c"})
    antes, despues = (rios.ficha(e, [_caso(120, fecha=f)], None)["texto"] for f in ("2025-05-31", "2025-06-01"))
    assert antes.endswith("Se dragó. Hoy el valor puede ser otro.") and "dragó" not in despues


def test_ningun_texto_invita_a_confiarse():
    doc = rios.documento()
    todo = (doc["aviso"] + " ".join(e["texto"] for e in doc["estaciones"])).lower()
    for p in ("falsa alarma", "seguro por debajo", "sin peligro", "no hay peligro", "ignorar", "nivel real", "no se desborda"):
        assert p not in todo
    assert all("no prueba que no se desborde" in e["texto"] for e in doc["estaciones"] if e["desbordeDesde"] is None)


def test_los_numeros_se_escriben_con_coma_decimal():
    assert [rios._n(x) for x in (1000, 953.99, 27.45, 3.5, 4.0, 1016.61, 100)] == ["1.000", "953,99", "27,45", "3,5", "4", "1.017", "100"]


# --- 45 años de caudal ---------------------------------------------------------------------------------------------------

def _el_tigre() -> bt.Rio:
    with gzip.open(FIX / "camels-el-tigre.csv.gz", "rt") as f:
        q = np.array([float(r["flow_obs"] or "nan") if r["flow_obs"] != "NA" else np.nan for r in csv.DictReader(f)])
    e = {"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}
    dias = bt.separa([(d - bt.INICIO).days for d in bt.lee_desbordes(FIX / "desbordes-tumbes.csv", [e])["t"] if d >= bt.INICIO])
    publicado = next(e for e in json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"] if e["codigo"] == "4724A3F6")
    return bt.Rio("4724A3F6", "El Tigre", 1000, publicado["areaKm2"], q * publicado["areaKm2"] / 86.4, dias)


def test_lo_publicado_de_el_tigre_se_rehace_desde_los_datos():
    publicado = next(e for e in json.loads(bt.SALIDA.read_text(encoding="utf-8"))["estaciones"] if e["codigo"] == "4724A3F6")
    assert bt.estudia(_el_tigre()) == publicado


def test_las_crecidas_sobre_el_rojo_contadas_por_otro_camino():
    """Sin elegir picos: se juntan los días en rojo separados por menos de la distancia mínima. Da el mismo orden de cuenta."""
    r = _el_tigre()
    dias = np.flatnonzero(np.nan_to_num(r.q) >= r.rojo)
    grupos = 1 + int((np.diff(dias) >= 5 + math.log(r.area / 2.59)).sum())
    picos, x = bt.crecidas(r)
    assert grupos <= int((x >= 1).sum()) <= 1.5 * grupos      # una racha larga puede tener dos picos independientes
    assert np.diff(picos).min() >= 5 + math.log(r.area / 2.59)


def test_solo_cuentan_los_desbordes_del_rio_de_la_estacion():
    """En el archivo hay desbordes del Zarumilla y de quebradas: contados a mano, no entran."""
    with (FIX / "desbordes-tumbes.csv").open(encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    a_mano = {f["Date"][:10] for f in filas if f["CuerpoAgua"].endswith("Río Tumbes") and len(f["Date"]) >= 10
              and f["DangerType"] in ("Desborde de rio", "Inundacion fluvial")}
    e = {"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}
    leidos = {str(d) for d in bt.lee_desbordes(FIX / "desbordes-tumbes.csv", [e])["t"]}
    assert leidos == a_mano and len(leidos) < len({f["Date"] for f in filas})


def _rio(q, desbordes, rojo=100.0):
    return bt.Rio("s", "S", rojo, 2590.0, np.asarray(q, float), desbordes)


def test_el_placebo_distingue_un_rio_que_manda_de_uno_que_no():
    """Desbordes puestos en los días de más caudal, y los mismos desbordes en fechas al azar."""
    azar = np.random.default_rng(0)
    q = azar.gamma(1.5, 30, 365 * 30)
    altos = bt.separa(sorted(np.argsort(-q)[:12].tolist()))
    al_azar = bt.separa(sorted(azar.choice(len(q), 12, replace=False).tolist()))
    si, no = bt.placebo(_rio(q, altos)), bt.placebo(_rio(q, al_azar))
    assert si["percentil"] > 0.9 and si["p"] < 0.001 and no["p"] > 0.05
    assert bt.estudia(_rio(q, al_azar))["explica"] is False


def test_dos_picos_cercanos_son_una_sola_crecida():
    q = np.full(400, 10.0)
    aparte = 5 + math.log(1000)                               # 2.590 km2 son 1.000 millas cuadradas: 11,9 días
    q[[100, 111, 200, 212]] = [150, 140, 120, 130]
    picos, x = bt.crecidas(_rio(q, []))
    assert aparte == pytest.approx(11.9, abs=0.01)
    assert picos.tolist() == [100, 200, 212] and x.tolist() == [1.5, 1.2, 1.3]


def test_el_registro_cuenta_de_tres_dias_antes_a_cinco_despues():
    picos = np.array([100])
    assert [bool(bt.con_registro(picos, [d])[0]) for d in (96, 97, 105, 106)] == [False, True, True, False]


def _suma(filas: list[dict], campo: str) -> int:
    return sum(f[campo] for f in filas)


def test_los_tramos_no_pierden_ni_repiten_crecidas():
    d = json.loads(bt.SALIDA.read_text(encoding="utf-8"))
    buenas = [e for e in d["estaciones"] if e["explica"]]
    for e in buenas:
        assert (_suma(e["tramos"], "crecidas"), _suma(e["tramos"], "conRegistro")) == (e["crecidas"], e["conRegistro"])
    assert _suma(d["juntas"], "crecidas") == _suma(buenas, "crecidas")


def test_el_documento_dice_las_cifras_de_los_datos():
    doc = (ESQUEMA.parents[1] / "estaciones-y-rios.md").read_text(encoding="utf-8")
    juntas = json.loads(bt.SALIDA.read_text(encoding="utf-8"))["juntas"]
    filas = re.findall(r"^\| .* del rojo \| (\d+) \| (\d+) \(", doc, re.M)
    assert [tuple(map(int, f)) for f in filas] == [(t["crecidas"], t["conRegistro"]) for t in juntas]
    alto = [t for t in juntas if t["desde"] >= 1]
    n, k, todos = _suma(alto, "crecidas"), _suma(alto, "conRegistro"), _suma(juntas, "conRegistro")
    assert f"{todos - k} de los {todos} desbordes registrados" in doc and f"Lo dejaron {k} de {n}." in doc


def test_el_documento_nombra_las_estaciones_que_desbordaron_bajo_el_rojo():
    doc = (ESQUEMA.parents[1] / "estaciones-y-rios.md").read_text(encoding="utf-8")
    tabla = re.findall(r"^  \| (\S.*?) \| ([\d.,]+) m³/s, .*? \| ([\d.]+) \|", doc, re.M)
    d = {e["nombre"]: (next(rios._medida(c["valor"], "") for c in e["casos"] if c["id"] == e["desbordeDesde"]).strip(),
                       rios._n(e["rojo"]["valor"])) for e in rios.documento()["estaciones"] if e["lectura"] == "bajo_el_rojo"}
    assert {n: (v, r) for n, v, r in tabla} == d and len(d) == 3


def test_la_curva_recupera_la_que_genero_los_datos():
    azar = np.random.default_rng(2)
    x = np.exp(azar.normal(0, 0.5, 4000))
    y = azar.random(4000) < 1 / (1 + np.exp(-(-1.5 + 3 * np.log(x))))
    assert bt.ajusta_curva(x, y.astype(float)) == pytest.approx((-1.5, 3), abs=0.2)


def test_un_archivo_de_caudal_con_dias_saltados_no_se_usa(tmp_path):
    p = tmp_path / "03_timeseries/by_catchment/PE_x.csv"
    p.parent.mkdir(parents=True)
    dias = [bt.INICIO + timedelta(days=k) for k in (0, 1, 3)]
    p.write_text('"date","flow_obs"\n' + "".join(f"{d},1.0\n" for d in dias), encoding="utf-8")
    with pytest.raises(ValueError, match="días seguidos"):
        bt.lee_caudal(tmp_path, "x", 100)
    assert date(1981, 1, 1) == bt.INICIO


def test_el_caudal_pasa_de_lamina_a_metros_cubicos(tmp_path):
    """1 mm en un día sobre 86,4 km² son 86.400 m³ en 86.400 segundos: 1 m³/s."""
    p = tmp_path / "03_timeseries/by_catchment"
    p.mkdir(parents=True)
    (p / "PE_x.csv").write_text("date,flow_obs\n1981-01-01,1\n1981-01-02,NA\n1981-01-03,2.5\n")
    q = bt.lee_caudal(tmp_path, "x", 86.4)
    assert q[0] == pytest.approx(1) and np.isnan(q[1]) and q[2] == pytest.approx(2.5)


def test_un_desborde_por_semana():
    assert bt.separa([10, 12, 17, 18, 25, 26]) == [10, 18, 26]        # 17 y 25 están a 7 días justos: el mismo episodio


def test_el_rojo_justo_cuenta_como_pasado():
    x, y = np.array([0.3, 0.999, 1.0, 1.25, 9.0]), np.array([False, True, True, False, True])
    t = {f["desde"]: (f["crecidas"], f["conRegistro"]) for f in bt.por_tramo(x, y)}
    assert t == {0.3: (1, 0), 0.5: (0, 0), 0.7: (0, 0), 0.85: (1, 1), 1.0: (1, 1), 1.25: (1, 0), 1.5: (1, 1)}


def test_se_suman_solo_las_estaciones_que_explican_sus_desbordes():
    t = [{"desde": 1.0, "hasta": None, "crecidas": 4, "conRegistro": 1}]
    estudios = [{"explica": True, "tramos": t}, {"explica": False, "tramos": t}, {"explica": True, "tramos": t}]
    assert bt.junta(estudios) == [{"desde": 1.0, "hasta": None, "crecidas": 8, "conRegistro": 2}]


def test_con_pocos_registros_no_se_publica_por_estacion_ni_se_prueba_hacia_adelante():
    r = _el_tigre()
    pocos = bt.estudia(bt.Rio(r.codigo, r.nombre, r.rojo, r.area, r.q, r.desbordes[::3]))
    assert pocos["explica"] and not pocos["publicable"] and 4 <= pocos["conRegistro"] < 20
    picos = bt.crecidas(r)[0]
    dias = picos[bt.con_registro(picos, r.desbordes[::3])] / 365.25 + bt.INICIO.year
    alcanzan = [c for c in bt.CORTES if min(np.sum(dias < c), np.sum(dias >= c)) >= 5]
    assert [a["corte"] for a in pocos["adelante"]] == alcanzan and len(alcanzan) < len(bt.CORTES)


def test_un_desborde_sin_caudal_ese_dia_no_entra_al_placebo():
    r = _el_tigre()
    q = r.q.copy()
    for d in r.desbordes[:5]:
        q[d - 2:d + 2] = np.nan
    assert bt.placebo(bt.Rio(r.codigo, r.nombre, r.rojo, r.area, q, r.desbordes))["n"] == bt.placebo(r)["n"] - 5


def test_un_rio_del_mismo_nombre_en_otra_region_y_una_fecha_sin_dia_no_cuentan(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("Date,DangerType,Departamento,CuerpoAgua,Origen\n2001-03-05,Desborde de rio,Tumbes,Río Tumbes,a\n"
                 "2002-03-05,Desborde de rio,Áncash,Río Tumbes,a\n2003-03,Desborde de rio,Tumbes,Río Tumbes,a\n"
                 "2004-03-05,Sequia,Tumbes,Río Tumbes,a\n2005-03-05,Desborde de rio,Tumbes,Quebrada Tumbes,a\n", encoding="utf-8")
    e = [{"codigo": "t", "cuerpos": ["tumbes"], "departamentos": ["TUMBES"]}, {"codigo": "a", "cuerpos": ["tumbes"], "departamentos": ["ANCASH"]}]
    assert bt.lee_desbordes(p, e) == {"t": [date(2001, 3, 5)], "a": [date(2002, 3, 5)]}
