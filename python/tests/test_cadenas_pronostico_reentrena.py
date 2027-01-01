"""La competencia de cada semana: que las notas salgan de semanas que nadie vio, que se puedan rehacer con otro código y que no abra un examen pendiente."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from test_cadenas_pronostico_sello import _escribe  # noqa: E402

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import documento  # noqa: E402
from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_cuestiones as cuestiones  # noqa: E402
from enso.cadenas import pronostico_reentrena as r  # noqa: E402
from enso.cadenas import pronostico_sello as s  # noqa: E402
from enso.cadenas.pronostico_cuestiones import tabla  # noqa: E402
from enso.cadenas.pronostico_firma import FIRMA  # noqa: E402
from enso.cadenas.pronostico_panel import Uso  # noqa: E402

UN_DIA, LUNES = timedelta(days=1), date(2027, 1, 25)
NIVELES = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)


@pytest.fixture(scope="module", autouse=True)
def corto():
    """Anchos con pocos lunes de antes, diez lunes de notas, y en el puesto una receta escrita ayer y sin árboles."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(banco, "PREVIO", date(2026, 9, 7))
        m.setattr(r, "LUNES", 10)
        m.setattr(r, "codigo", lambda: "abc123")
        m.setitem(r.COMPITEN, "precio-consumidor", r.COMPITEN["precio-consumidor"]._replace(desde=date(2027, 1, 4), modelos=("reciente+corrige", "brecha+corrige")))
        del_puesto = cuestiones.CUESTIONES["precio-consumidor"]
        m.setitem(cuestiones.CUESTIONES, "precio-consumidor", del_puesto._replace(medias={"junta": ("brecha", "lineal"), "junta-sin-mayorista": ("brecha-sin-mayorista", "lineal-sin-mayorista")}))
        yield


@pytest.fixture(scope="module")
def hecha(tmp_path_factory):
    """Con datos hasta mucho después: lo que se publicó desde ese lunes está en el archivo y no debe contar."""
    d = tmp_path_factory.mktemp("siea")
    _escribe(d, LUNES + 20 * UN_DIA)
    assert r.main([str(d), str(d / "sale"), str(LUNES)]) == 0
    return d, json.loads((d / "sale" / "notas.json").read_text(encoding="utf-8"))["preguntas"]


def _detalle(carpeta, grupo: str, modelo: str) -> list[dict]:
    with open(carpeta / "sale" / f"detalle-{grupo}.csv", encoding="utf-8", newline="") as f:
        return [x for x in csv.DictReader(f) if x["modelo"] == modelo and x["real"] != "nan"]


def _perdida(x: dict) -> float:
    """La de siete cuantiles, escrita otra vez: lo que falta o sobra, pesado por su lado, y sobre la referencia."""
    real, q = float(x["real"]), [float(x[f"p{round(100 * t):02d}"]) for t in NIVELES]
    return sum((t if real >= v else 1 - t) * abs(real - v) for t, v in zip(NIVELES, q)) / 7 / float(x["referencia"])


@pytest.mark.parametrize("grupo, modelo", [("precio-mayor", "ultimo-dia+corrige"), ("precio-mayor", "reciente+corrige"), ("ingreso", "arima")])
def test_con_el_detalle_se_rehace_cada_nota(hecha, grupo, modelo):
    carpeta, preguntas = hecha
    filas, suyas = _detalle(carpeta, grupo, modelo), preguntas[grupo]["modelos"][modelo]
    por = {lunes: [_perdida(x) for x in filas if x["origen"] == lunes] for lunes in preguntas[grupo]["lunes"]}
    assert suyas["perdidas"] == pytest.approx([sum(v) / len(v) for v in por.values()], rel=1e-3) and suyas["casos"] == len(filas)
    dentro = [float(x["p10"]) <= float(x["real"]) <= float(x["p90"]) for x in filas]
    assert suyas["en80"] == pytest.approx(sum(dentro) / len(dentro), abs=1e-3) and suyas["en80PorAlimento"].keys() == documento.ALIMENTOS.keys()


def test_compiten_el_que_esta_en_uso_el_ultimo_precio_y_los_candidatos_en_los_mismos_lunes(hecha):
    precio, puesto = hecha[1]["precio-mayor"], hecha[1]["precio-consumidor"]
    assert hecha[1]["ingreso"]["enUso"] is None and precio["ultimo"] == "ultimo-dia+corrige"
    assert set(precio["modelos"]) == {"ultimo-dia+corrige", "reciente+corrige"}
    assert all(len(m["perdidas"]) == len(x["lunes"]) for x in (precio, puesto) for m in x["modelos"].values())
    assert len(precio["lunes"]) == 10


def test_en_uso_esta_el_firmado_y_al_vencer_su_firma_ninguno():
    firma = json.loads(FIRMA.read_text(encoding="utf-8"))["precio-mayor"]
    vence = date.fromisoformat(firma["vence"])
    assert [r.en_uso("precio-mayor", d) for d in (vence - UN_DIA, vence)] == [firma["modelo"], None] and r.en_uso("ingreso", vence - UN_DIA) is None
    assert r.en_uso("precio-mayor", vence - UN_DIA, {"precio-mayor": {"firma": None}}) is None


def test_con_la_firma_de_la_rama_rota_no_hay_competencia(hecha, tmp_path, capsys):
    (tmp_path / "firma.json").write_text("{", encoding="utf-8")
    assert r.main([str(hecha[0]), str(tmp_path / "sale"), str(LUNES), str(tmp_path)]) == 4
    assert "firma.json no se puede leer" in capsys.readouterr().out and not (tmp_path / "sale").exists()


def test_la_ultima_semana_que_cuenta_es_la_que_ya_se_conocia_entera(hecha):
    """El precio del sábado sale el domingo: la semana del 18 ya está. Las toneladas del domingo salen el martes: la del 18 todavía no."""
    assert [hecha[1][g]["lunes"][-1] for g in ("precio-mayor", "ingreso")] == ["2027-01-18", "2027-01-11"]


def test_lo_publicado_desde_ese_lunes_no_cambia_ninguna_nota(hecha, tmp_path):
    """La misma competencia con el archivo cortado el domingo de antes."""
    _escribe(tmp_path, LUNES - UN_DIA)
    assert r.main([str(tmp_path), str(tmp_path / "sale"), str(LUNES)]) == 0
    for nombre in ("notas.json", "detalle-precio-mayor.csv", "detalle-precio-consumidor.csv"):
        assert (tmp_path / "sale" / nombre).read_bytes() == (hecha[0] / "sale" / nombre).read_bytes()


def test_una_receta_nueva_no_se_califica_con_semanas_de_antes_de_escribirla(hecha):
    """Esta cuenta desde el 4 de enero de 2027. Ese mismo lunes todavía no tiene ninguna semana."""
    assert hecha[1]["precio-consumidor"]["lunes"] == ["2027-01-04", "2027-01-11", "2027-01-18"]
    dice, c, _ = r.compite(tabla(hecha[0], "precio-consumidor", Uso.EXAMEN), "precio-consumidor", date(2027, 1, 4))
    assert dice["lunes"] == [] and dice["modelos"] == {} and c is None


def test_con_la_fuente_atrasada_no_hay_competencia_ni_archivos(tmp_path, capsys):
    _escribe(tmp_path, LUNES - 15 * UN_DIA)
    assert r.main([str(tmp_path), str(tmp_path / "sale"), str(LUNES)]) == 4
    assert "sigue el que está" in capsys.readouterr().out and not (tmp_path / "sale").exists()


def test_si_una_pregunta_viene_atrasada_las_otras_compiten(tmp_path):
    """En enero suele pasar con el precio de los puestos. Aquí, con el mercado mayorista."""
    _escribe(tmp_path, LUNES - UN_DIA, documento.ALIMENTOS)
    assert r.main([str(tmp_path), str(tmp_path / "sale"), str(LUNES)]) == 0
    notas = json.loads((tmp_path / "sale" / "notas.json").read_text(encoding="utf-8"))
    assert notas["calla"].keys() == {"precio-mayor", "ingreso"} and notas["preguntas"].keys() == {"precio-consumidor"}


def test_con_un_alimento_atrasado_la_competencia_sigue_con_los_otros(hecha, tmp_path):
    _escribe(tmp_path, LUNES - UN_DIA, ("papa",))
    assert r.main([str(tmp_path), str(tmp_path / "sale"), str(LUNES)]) == 0
    notas = json.loads((tmp_path / "sale" / "notas.json").read_text(encoding="utf-8"))
    hay = {g: {(f[0], f[1]) for f in x["casos"]["filas"]} for g, x in (("con", hecha[1]["precio-mayor"]), ("sin", notas["preguntas"]["precio-mayor"]))}
    faltan = hay["con"] - hay["sin"]
    assert notas["calla"] == {} and not hay["sin"] - hay["con"] and faltan and {a for _, a in faltan} == {"papa"}


def test_un_sello_sin_un_alimento_pone_nota_a_los_demas(hecha):
    """El que llegó atrasado no se selló: no tiene nota, y no impide las de los otros."""
    lunes = str(LUNES - 14 * UN_DIA)
    sabido = tabla(hecha[0], "ingreso", Uso.EXAMEN).sabida(LUNES)
    de = [{"grupo": "ingreso", "regla": "arima", "serie": f"ingreso.{a}", "lugar": "lima-mayor", "parteDe": {}, "semanas": [[100.0 + n for n in range(7)]] * 4} for a in ("papa", "limon")]
    c = r.del_sello({"lunes": lunes, "respuestas": de}, "ingreso", sabido)
    assert [o[0] for o in c.pregunta.objetivos] == ["ingreso.papa", "ingreso.limon"] and {f[1] for f in r.casos(c, banco.pon_notas(c, sabido), sabido, c.modelos)["filas"]} == {"papa", "limon"}


# --- Caso por caso, y lo que dijo cada sello -------------------------------------------------------------------------------

def _casos(x: dict) -> list[dict]:
    return [dict(zip(x["columnas"], f)) for f in x["filas"]]


def test_los_casos_son_los_del_detalle_y_dan_la_nota_de_cada_regla(hecha):
    carpeta, preguntas = hecha
    suyos = [x for x in _casos(preguntas["precio-mayor"]["casos"]) if x["regla"] == "reciente+corrige"]
    filas = {(x["origen"], x["serie"].split(".")[1], int(x["horizonte"])): x for x in _detalle(carpeta, "precio-mayor", "reciente+corrige")}
    assert len(suyos) == len(filas) == preguntas["precio-mayor"]["modelos"]["reciente+corrige"]["casos"]
    for x in suyos:
        f = filas[x["lunes"], x["alimento"], x["semana"]]
        assert x["real"] == float(f["real"]) and x["perdida"] == pytest.approx(_perdida(f), rel=1e-3) and x["en80"] == (float(f["p10"]) <= x["real"] <= float(f["p90"]))


@pytest.fixture(scope="module")
def sellos(tmp_path_factory):
    """El del 4 de enero, hecho con lo que había ese día."""
    d = tmp_path_factory.mktemp("sellos")
    _escribe(d, date(2027, 1, 3))
    sello = s.sella(d, date(2027, 1, 4), datetime(2027, 1, 4, 10, tzinfo=timezone.utc), "abc123")
    (d / "2027-01-04.json").write_text(json.dumps(sello), encoding="utf-8")
    return d


def test_el_sello_trae_las_cuatro_del_puesto_que_cuenta_la_firma_que_se_renueva(sellos):
    """Con las reglas de verdad. Si falta una, la firma deja de renovarse al tercer lunes."""
    dicen = {(x["regla"], x["serie"]) for x in json.loads((sellos / "2027-01-04.json").read_text(encoding="utf-8"))["respuestas"]}
    pide = ("junta+corrige", "reciente+corrige", "brecha+corrige", "junta-sin-mayorista+corrige")
    assert {(regla, f"precio-consumidor.{a}") for regla in pide for a in documento.ALIMENTOS} <= dicen


def _tabla(carpeta, grupo: str = "precio-mayor"):
    return {grupo: tabla(carpeta, grupo, Uso.EXAMEN).sabida(LUNES)}


@pytest.mark.parametrize("grupo", ["precio-mayor", "ingreso"])
def test_lo_sellado_recibe_la_misma_nota_que_ese_lunes_repetido(hecha, sellos, grupo):
    dicho = r.sellados(sellos, _tabla(hecha[0], grupo), LUNES)[grupo]
    repetido = {(x["alimento"], x["semana"], x["regla"]): x for x in _casos(hecha[1][grupo]["casos"]) if x["lunes"] == "2027-01-04"}
    comunes = [x for x in _casos(dicho) if (x["alimento"], x["semana"], x["regla"]) in repetido]
    assert dicho["lunes"] == ["2027-01-04"] and len(comunes) == len(repetido) > 0
    for x in comunes:
        otro = repetido[x["alimento"], x["semana"], x["regla"]]
        assert (x["real"], x["en50"], x["en80"]) == (otro["real"], otro["en50"], otro["en80"]) and x["perdida"] == pytest.approx(otro["perdida"], rel=1e-3)


def test_el_sello_de_hoy_todavia_no_recibe_nota(hecha, sellos):
    assert r.sellados(sellos, _tabla(hecha[0]), date(2027, 1, 4))["precio-mayor"] == {"lunes": [], "columnas": list(r.CASO), "filas": []}


def test_un_archivo_de_hoy_o_de_despues_ni_se_abre(hecha, tmp_path):
    (tmp_path / f"{LUNES}.json").write_text("a medias", encoding="utf-8")
    assert r.sellados(tmp_path, _tabla(hecha[0]), LUNES)["precio-mayor"]["lunes"] == []


def _con(carpeta, sale, cambia):
    """El archivo de precios de Lima con ``cambia(fila) → valor``."""
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8", newline="") as f, gzip.open(sale / "siea-precio-lima.csv.gz", "wt", encoding="utf-8", newline="") as g:
        filas = list(csv.DictReader(f))
        csv.writer(g).writerows([list(filas[0]), *([*list(x.values())[:3], cambia(x), x["publicado"]] for x in filas)])
    return sale


def test_si_el_indice_cambia_de_nivel_o_la_fuente_corrige_un_dia_la_nota_del_sello_no_se_mueve(hecha, sellos, tmp_path):
    """Todo por tres es otro índice. El último día del que partió el sello, al doble, es una corrección: no cambia lo que se dijo."""
    triple, corregido = tmp_path / "triple", tmp_path / "corregido"
    triple.mkdir(), corregido.mkdir()
    _con(hecha[0], triple, lambda x: 3 * float(x["valor"]))
    _con(hecha[0], corregido, lambda x: (2 if x["fecha"] == "2027-01-02" else 1) * float(x["valor"]))
    notas = [[(x["perdida"], x["en80"]) for x in _casos(r.sellados(sellos, _tabla(d), LUNES)["precio-mayor"])] for d in (hecha[0], triple)]
    assert len(notas[0]) == len(notas[1]) > 0 and np.allclose(*notas, rtol=1e-3)
    de_hoy, otra = (_casos(r.sellados(sellos, _tabla(d), LUNES)["precio-mayor"]) for d in (hecha[0], corregido))
    assert [x["en80"] for x in de_hoy] == [x["en80"] for x in otra]


def test_con_un_sello_tocado_no_hay_competencia(hecha, sellos, tmp_path, capsys):
    sello = json.loads((sellos / "2027-01-04.json").read_text(encoding="utf-8"))
    sello["respuestas"][0]["semanas"][0][0] *= 1.01
    (tmp_path / "sellos").mkdir()
    (tmp_path / "sellos" / "2027-01-04.json").write_text(json.dumps(sello), encoding="utf-8")
    assert r.main([str(hecha[0]), str(tmp_path / "sale"), str(LUNES), str(tmp_path)]) == 4
    assert "su huella no corresponde" in capsys.readouterr().out and not (tmp_path / "sale").exists()
