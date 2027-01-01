"""La corrección de «más de 20 mm»: qué número sale, contra qué se comprueba y cuándo se deja de usar. Lo esperado se calculó a mano."""

import copy
import importlib.util
import json
import math
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

np = pytest.importorskip("numpy")

from enso.tablero import pro_archivo, pro_correccion, pro_ecmwf, pro_lluvia, pro_red, prospectiva, verificacion  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
ESTUDIO = json.loads((RAIZ / "docs/tablero/prueba-lluvia.json").read_text(encoding="utf-8"))
_ficha = importlib.util.spec_from_file_location("validar_correccion", RAIZ / "docs/tablero/contrato/validar.py")
validar = importlib.util.module_from_spec(_ficha)
_ficha.loader.exec_module(validar)

UTC = timezone.utc
PIURA = (-5.1525, -80.6578)
U20, U50, U100 = (pro_ecmwf.UMBRALES.index(u) for u in (20, 50, 100))
CURVA = pro_correccion.Curva(-4.5, 4.5, date(2026, 12, 27))


def _corrida(salida: date, veinte: int, cincuenta: int = 0, dias: int = 15) -> pro_ecmwf.Corrida:
    """La de las 12z de ``salida``, con los mismos porcentajes en todas las celdas."""
    lats, lons = pro_ecmwf.ejes()
    p = np.zeros((dias, 7, len(lats), len(lons)), dtype="uint8")
    p[:, U20], p[:, U50] = veinte, cincuenta
    return pro_ecmwf.Corrida(datetime(salida.year, salida.month, salida.day, 12, tzinfo=UTC), [salida + timedelta(days=k) for k in range(dias)], p)


def _estaciones(carpeta: Path, mm: dict[date, list[float]]) -> Path:
    n = max(map(len, mm.values()))
    (carpeta / "lluvia").mkdir(parents=True)
    (carpeta / "aparatos.csv").write_text("clave,codigo,nombre,lat,lon\n" + "".join(f"{k},{k},E{k},{PIURA[0]},{PIURA[1]}\n" for k in range(n)), encoding="utf-8")
    for mes in {f"{d:%Y-%m}" for d in mm}:
        filas = [f"{d},{k},{v}\n" for d, l in mm.items() if f"{d:%Y-%m}" == mes for k, v in enumerate(l)]
        (carpeta / "lluvia" / f"{mes}.csv").write_text("dia,clave,mm\n" + "".join(filas), encoding="utf-8")
    return carpeta


# --- El número ----------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("p, esperado", [
    (0.0, 0.01),   # logit −4,5
    (0.25, 0.1),   # −4,5 + 4,5 × 0,5 = −2,25: 1 / (1 + 9,488) = 0,0953
    (0.64, 0.29),  # −4,5 + 4,5 × 0,8 = −0,9: 1 / (1 + 2,460) = 0,2891
    (1.0, 0.5),    # 0
])
def test_la_curva_a_mano(p, esperado):
    assert pro_correccion.dicho(20, p, 0.0, CURVA) == esperado


def test_solo_se_corrige_el_de_20_y_sin_curva_nada():
    assert [pro_correccion.dicho(u, 0.8, 0.1, CURVA) for u in (50, 100)] == [0.8, 0.8]
    assert pro_correccion.dicho(20, 0.8, 0.1, None) == 0.8


def test_pasar_de_50_es_tambien_pasar_de_20():
    c = _corrida(date(2026, 12, 28), 95, 70)
    p = pro_lluvia.pronosticos(c, date(2026, 12, 28), CURVA)[0]["probabilidades"]
    assert [x["p"] for x in p] == [0.7, 0.7, 0.0]  # la curva sola daría 0,47, menos que el 70 % de pasar de 50


def test_el_numero_del_modelo_va_al_lado_solo_si_se_corrigio():
    c, hoy = _corrida(date(2026, 12, 28), 64), date(2026, 12, 28)
    con, sin = (pro_lluvia.pronosticos(c, hoy, x)[1]["probabilidades"] for x in (CURVA, None))
    assert con == [{"evento": "lluvia24h>20mm", "p": 0.29, "pVecindad": 0.29, "pModelo": 0.64},
                   {"evento": "lluvia24h>50mm", "p": 0.0, "pVecindad": 0.0}, {"evento": "lluvia24h>100mm", "p": 0.0, "pVecindad": 0.0}]
    assert sin[0] == {"evento": "lluvia24h>20mm", "p": 0.64, "pVecindad": 0.64}
    assert pro_lluvia.pronosticos(c, hoy, CURVA)[1]["lectura"] == "Posible que pase de 20 mm"


def test_cualquier_corrida_corregida_cumple_el_contrato(tmp_path):
    ahora = datetime(2026, 12, 28, 23, tzinfo=UTC)
    c = _corrida(date(2026, 12, 28), 0)
    azar = np.random.default_rng(3).integers(0, 101, (3, *c.p[:, 0].shape), dtype="uint8")
    c.p[:, U20], c.p[:, U50], c.p[:, U100] = -np.sort(-azar.astype(int), axis=0)  # al azar, y nunca más probable un umbral mayor
    pro_archivo.guardar(tmp_path, c)

    def cae(_):
        raise pro_red.FuenteError("HTTP 503")

    doc = prospectiva.documento(tmp_path, ahora, cae, False, [], pro_correccion.vigente())
    assert sum("pModelo" in q for p in doc["pronosticos"] for q in p["probabilidades"]) == 35 * 15
    assert validar.validar("prospectiva", copy.deepcopy(doc)) == []


# --- Contra qué se comprueba --------------------------------------------------------------------------------------

def test_se_comprueba_el_mismo_numero_que_se_publico():
    c = _corrida(date(2026, 12, 28), 64, 10)
    publicado = next(x for x in pro_lluvia.pronosticos(c, date(2026, 12, 28), CURVA) if x["id"] == "lluvia:200101:2026-12-29")
    casos = verificacion.casos([c], [verificacion.Medida("A", *PIURA, date(2026, 12, 29), 25.0)], CURVA)
    assert [(x.evento, x.p) for x in casos] == [(q["evento"], q["p"]) for q in publicado["probabilidades"]]
    assert casos[0].modelo == 0.64


def test_los_dias_del_ajuste_no_prueban_la_curva_y_los_demas_umbrales_si_los_usan():
    c = _corrida(date(2026, 12, 25), 64)
    midio = [verificacion.Medida("A", *PIURA, date(2026, 12, d), 25.0) for d in (26, 27, 28)]
    casos = verificacion.casos([c], midio, CURVA)
    assert [x.dia.day for x in casos if x.evento == "lluvia24h>20mm"] == [28]
    assert [x.dia.day for x in casos if x.evento == "lluvia24h>50mm"] == [26, 27, 28]


def test_corregido_lo_alto_es_40_y_no_60():
    c = _corrida(date(2026, 12, 28), 90)  # −4,5 + 4,5 × 0,9487 = −0,231: 0,44
    midio = [verificacion.Medida(f"E{k}", *PIURA, date(2026, 12, 29) + timedelta(days=0), 25.0) for k in range(6)]
    corridas = [pro_ecmwf.Corrida(c.corrida + timedelta(days=n), [d + timedelta(days=n) for d in c.dias], c.p) for n in range(5)]
    midio = [m._replace(dia=m.dia + timedelta(days=n), mm=25.0 if n < 2 else 0.0) for m in midio for n in range(5)]
    fila = next(f for f in verificacion.resumen(verificacion.casos(corridas, midio, CURVA), CURVA) if (f["evento"], f["tramo"]) == ("lluvia24h>20mm", "1-3"))
    # 5 días y 6 estaciones; los días 1 a 5 tienen 1, 2, 3, 3 y 3 corridas a 1-3 días: 72 casos, y llovió en los dos primeros (18).
    assert fila["altas"] == {"desde": 0.4, "casos": 72, "dias": 5, "dicho": 0.44, "ocurrio": 0.25}


# --- El freno -----------------------------------------------------------------------------------------------------

def _mundo(tmp_path, dias: int, mm: float, modelo: int = 90):
    """``dias`` después del ajuste, con el modelo siempre en ``modelo`` % y siempre ``mm``."""
    corridas, primero = tmp_path / "c", date(2026, 12, 28)
    pro_archivo.guardar(corridas, _corrida(date(2026, 12, 27), modelo))
    return corridas, _estaciones(tmp_path / "e", {primero + timedelta(days=k): [mm] * 10 for k in range(dias)}), datetime(2027, 1, 12, 12, tzinfo=UTC)


@pytest.mark.parametrize("dias, mm, sigue", [
    (10, 25.0, False),  # el modelo dijo 90 % y siempre pasó: corregirlo a 45 % empeora
    (9, 25.0, True),    # con 9 días una racha todavía no decide
    (10, 0.0, True),    # nunca pasó: corregir ayuda
])
def test_el_freno_pide_diez_dias_y_que_corregir_ya_no_ayude(tmp_path, capsys, dias, mm, sigue):
    filas, curva = prospectiva.comprobacion(*_mundo(tmp_path, dias, mm))
    assert (curva is not None) == sigue
    err = capsys.readouterr().err
    assert ("::warning::La corrección de la lluvia ya no mejora" in err) == (not sigue)
    if not sigue:
        assert "en 10 días" in err and "tools.ajusta_lluvia" in err
        # Lo que se comprueba vuelve a ser lo que se publica: 0,9 siempre acertado da (0,1)² = 0,01.
        fila = next(f for f in filas if f["evento"] == "lluvia24h>20mm" and f["tramo"] == "1-3")
        assert (fila["casos"], fila["brier"]) == (30, 0.01)


def test_cada_dia_pesa_igual_en_el_freno():
    # Un día con 400 pluviómetros en que la curva pierde y diez con uno en que gana: 10 a 1, no 400 a 10.
    lluvioso = [(date(2027, 1, 1), 0.45, 0.9, True)] * 400
    secos = [(date(2027, 1, 2) + timedelta(days=k), 0.45, 0.9, False) for k in range(10)]
    assert not pro_correccion.prueba(lluvioso + secos).frena


def test_frenada_la_ficha_lo_dice(tmp_path):
    pro_archivo.guardar(tmp_path, _corrida(date(2026, 12, 28), 64))
    ahora = datetime(2026, 12, 29, 0, tzinfo=UTC)
    assert prospectiva.lluvia(tmp_path, ahora, None)[0]["detalle"] == prospectiva.SIN_CORREGIR
    assert prospectiva.lluvia(tmp_path, ahora, CURVA)[0]["detalle"] is None


@pytest.mark.parametrize("cambio", [{"b": -4.5}, {"a": 0.0}, {"umbral": 50}, {"b": float("nan")}, {"ajuste": {}}])
def test_una_curva_danada_se_dice_y_sale_el_numero_del_modelo(tmp_path, monkeypatch, capsys, cambio):
    ruta = tmp_path / "curva.json"
    ruta.write_text(json.dumps({"umbral": 20, "a": -4.5, "b": 4.5, "ajuste": {"hasta": "2026-12-27"}, **cambio}), encoding="utf-8")
    monkeypatch.setattr(pro_correccion, "vigente", lambda: pro_correccion.lee(ruta))
    assert prospectiva.comprobacion(tmp_path, None, datetime(2026, 12, 29, tzinfo=UTC)) == ([], None)
    assert "se publica sin corregir" in capsys.readouterr().err


# --- El estudio que la respalda -----------------------------------------------------------------------------------

def test_la_curva_publicada_es_la_del_estudio_y_le_gano_al_modelo():
    curva = pro_correccion.vigente()
    assert (curva.a, curva.b, curva.hasta.isoformat()) == (ESTUDIO["curva"]["a"], ESTUDIO["curva"]["b"], ESTUDIO["curva"]["ajuste"]["hasta"])
    for lugar in ("peru", "colombia"):
        for t in ESTUDIO[lugar]["publicada"].values():
            assert t["intervalo95"][0] > 0 and t["brierCorregido"] < t["brierModelo"], lugar


def test_los_de_50_y_100_van_sin_corregir_porque_ninguna_forma_gano_en_los_tres_tramos():
    formas = [f for u in ESTUDIO["peru"]["otrosUmbrales"].values() for f in u["formas"].values()]
    assert len(formas) == 6 and all(min(t["intervalo95"][0] for t in f.values()) < 0 for f in formas)


def test_lo_que_dice_la_pantalla_es_lo_que_dio_el_estudio():
    js = (RAIZ / "public/assets/js/tablero/pantalla2.js").read_text(encoding="utf-8")
    altas = ESTUDIO["peru"]["publicada"]["1-3"]["altasModelo"]
    limites = " ".join((RAIZ / "docs/tablero/limites-y-pendientes.md").read_text(encoding="utf-8").split())
    assert f"({round(altas['dicho'] * 100)} % en promedio), pasó en el pluviómetro {round(altas['ocurrio'] * 100)} de cada 100 veces" in limites
    assert len(re.findall(rf"pasó {round(altas['ocurrio'] * 100)} de cada 100", js)) == 2
    cincuenta = ESTUDIO["peru"]["otrosUmbrales"]["50 mm"]["altasModelo"]
    assert f"cuando dijo {round(cincuenta['desde'] * 100)} % o más de pasar de 50 mm, pasó {round(cincuenta['ocurrio'] * 100)} de cada 100 veces" in js
    assert (ESTUDIO["curva"]["ajuste"]["desde"], ESTUDIO["curva"]["ajuste"]["hasta"]) == ("2026-12-13", "2026-12-27")


def test_el_aviso_de_que_el_modelo_da_de_mas_empieza_donde_se_midio():
    """El titular dice «el modelo suele dar de más» desde el mismo corte que midió el estudio, y con sus mismas cifras."""
    js = (RAIZ / "public/assets/js/tablero/modelo2.js").read_text(encoding="utf-8")
    altas = ESTUDIO["peru"]["otrosUmbrales"]["50 mm"]["altasModelo"]
    assert float(re.search(r"const DE_MAS = ([\d.]+);", js)[1]) == altas["desde"] and altas["ocurrio"] < altas["dicho"] / 2
    assert f"dijo {round(altas['dicho'] * 100)} % en promedio y pasó {round(altas['ocurrio'] * 100)} de\n * cada 100 veces" in js


@pytest.mark.parametrize("dia, desde", [((2025, 10, 20), "2025-10-20T12:00:00"), ((2026, 7, 22), "2026-07-22T12:00:00"),
                                        ((2026, 8, 12), "2026-08-12T07:00:00"), ((2026, 12, 19), "2026-12-19T07:00:00")])
def test_el_dia_del_ideam_se_pide_en_la_hora_de_su_epoca(dia, desde):
    ajusta = pytest.importorskip("tools.ajusta_lluvia")
    assert f"fechaobservacion >= '{desde}'" in ajusta.consulta_ideam(date(*dia))


@pytest.mark.parametrize("dia", [(2026, 7, 23), (2026, 8, 11)])
def test_los_dias_del_cambio_de_reloj_del_ideam_no_se_usan(dia):
    ajusta = pytest.importorskip("tools.ajusta_lluvia")
    with pytest.raises(pro_red.FuenteError, match="cambió de reloj"):
        ajusta.ventana_ideam(date(*dia))


def test_una_estacion_del_ideam_con_una_lectura_imposible_no_cuenta_ese_dia(monkeypatch):
    ajusta = pytest.importorskip("tools.ajusta_lluvia")
    filas = [{"codigoestacion": c, "menor": a, "mayor": b} for c, a, b in (("bien", "0", "60"), ("negativa", "-1", "2"), ("enorme", "0", "60.1"))]
    monkeypatch.setattr(ajusta, "pide", lambda *_: json.dumps(filas).encode())
    assert [f["codigoestacion"] for f in ajusta._pide_ideam(None, date(2026, 9, 1))] == ["bien"]


def test_el_ajuste_recupera_una_curva_conocida_y_no_mira_el_dia_que_predice():
    ajusta = pytest.importorskip("tools.ajusta_lluvia")
    azar = np.random.default_rng(5)
    dia, p = np.repeat(np.arange(20), 5000), azar.random(100_000).round(2)
    real = 1 / (1 + np.exp(4 - 5 * np.sqrt(p)))
    todos = np.zeros((len(p), 7))
    todos[:, U20] = p
    d = ajusta.Datos(dia, np.ones(len(p)), np.where(azar.random(len(p)) < real, 25.0, 0.0), todos)
    assert ajusta.FORMAS["raiz"][0](*d.de(20)) == pytest.approx([-4, 5], abs=0.15)
    antes = ajusta.sin_ver(d, 20, "raiz")
    volteado = d._replace(mm=np.where(np.abs(dia - 10) <= 1, 25.0 - d.mm, d.mm))
    despues = ajusta.sin_ver(volteado, 20, "raiz")
    assert (antes[dia == 10] == despues[dia == 10]).all() and (antes[dia == 3] != despues[dia == 3]).any()


@pytest.mark.parametrize("bajo, si", [(0.1, True), (0.0, False), (-2.0, False)])
def test_no_se_guarda_una_curva_que_no_gana_en_todos_los_tramos(bajo, si):
    ajusta = pytest.importorskip("tools.ajusta_lluvia")
    assert ajusta.gana({"1-3": {"intervalo95": [20, 30]}, "8-14": {"intervalo95": [bajo, 30]}}) is si


# --- La copia del ECMWF -------------------------------------------------------------------------------------------

def _servidor(monkeypatch, corrida, principal):
    """El ECMWF contesta ``principal`` y su copia, el índice completo. Los mensajes GRIB no se decodifican: aquí se prueba de dónde salen."""
    monkeypatch.setattr(pro_ecmwf, "recortar", lambda *_: np.zeros([len(x) for x in pro_ecmwf.ejes()]))
    monkeypatch.setattr(pro_red.time, "sleep", lambda _: None)
    pasos = [(f"{h}-{h + 24}", "240" if h + 24 <= 240 else "360") for h in range(0, 337, 12)]
    fila = {"date": f"{corrida:%Y%m%d}", "time": f"{corrida:%H%M}", "_offset": 0, "_length": 4}

    def contesta(r):
        u = str(r.url)
        if not u.startswith(pro_ecmwf.ESPEJO):
            return principal
        if u.endswith("grib2"):
            return httpx.Response(206, content=b"GRIB")
        return httpx.Response(200, text="\n".join(json.dumps({**fila, "param": q, "step": s}) for s, parte in pasos if f"-{parte}h-" in u for q in pro_ecmwf.PARAMS))

    return httpx.Client(transport=httpx.MockTransport(contesta))


@pytest.mark.parametrize("principal", [httpx.Response(404), httpx.Response(503), httpx.Response(200, text="<html>One moment, please…</html>"), httpx.Response(200, text='{"param": "tpg20"}')])
def test_si_el_ecmwf_no_entrega_la_corrida_se_toma_de_su_copia(monkeypatch, principal):
    corrida = datetime(2026, 12, 28, 12, tzinfo=UTC)
    with _servidor(monkeypatch, corrida, principal) as cliente:
        c = pro_ecmwf.bajar(corrida, cliente)
    assert (len(c.dias), c.dias[0], c.corrida) == (15, date(2026, 12, 28), corrida)


def test_si_fallan_los_dos_se_dice_por_que_cada_uno(monkeypatch):
    monkeypatch.setattr(pro_ecmwf, "ESPEJO", "https://copia.invalid")
    corrida = datetime(2026, 12, 28, 12, tzinfo=UTC)
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404 if "data.ecmwf" in str(r.url) else 403))) as cliente:
        with pytest.raises(pro_red.FuenteError) as e:
            pro_ecmwf.bajar(corrida, cliente)
    assert re.search(r"data\.ecmwf\.int.*HTTP 404.* \| .*storage\.googleapis\.com.*HTTP 403", str(e.value))


def test_la_curva_nunca_da_mas_que_el_modelo_desde_el_5_por_ciento():
    curva = pro_correccion.vigente()
    q = [curva.corrige(k / 100) for k in range(101)]
    assert all(b > a for a, b in zip(q, q[1:])) and all(q[k] < k / 100 for k in range(5, 101)) and math.isclose(q[100], 0.5, abs_tol=0.01)
