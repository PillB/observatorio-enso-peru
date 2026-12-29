"""¿Acertó el pronóstico? Los puntajes esperados se calcularon a mano."""

import json
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.tablero.pro_ecmwf import UMBRALES, Corrida  # noqa: E402
from enso.tablero.pro_lluvia import celda  # noqa: E402
from enso.tablero.pro_ecmwf import ejes  # noqa: E402
from enso.tablero import pro_archivo, pro_correccion  # noqa: E402
from enso.tablero.prospectiva import comprobacion  # noqa: E402
from enso.tablero.verificacion import Medida, brier, casos, climatologia, confiabilidad, medidas, resumen  # noqa: E402

PIURA = (-5.1525, -80.6578)
SALIDA = date(2026, 12, 23)  # la corrida de las 12z del 23, 07:00 de Lima


def _corrida(por_dia: dict[int, int]) -> Corrida:
    """Una corrida con ``porcentaje`` de pasar de 20 mm en la celda de Piura y 99 % en todas las demás."""
    lats, lons = ejes()
    dias = [SALIDA + timedelta(days=h) for h in por_dia]
    p = np.full((len(dias), len(UMBRALES), len(lats), len(lons)), 99, dtype="uint8")
    for n, valor in enumerate(por_dia.values()):
        p[n, UMBRALES.index(20), *celda(*PIURA)] = valor
    return Corrida(datetime(2026, 12, 23, 12, tzinfo=timezone.utc), dias, p)


def _midio(h: int, mm, estacion="A") -> Medida:
    return Medida(estacion, *PIURA, SALIDA + timedelta(days=h), mm)


def _de_20(l):
    return [(c.tramo, c.p, c.paso) for c in l if c.evento == "lluvia24h>20mm"]


def test_un_hueco_no_es_un_dia_sin_lluvia():
    l = casos([_corrida({1: 30, 2: 40, 3: 50})], [_midio(1, 25.0), _midio(2, None)])
    assert _de_20(l) == [("1-3", 0.3, True)]


def test_llover_justo_el_umbral_no_es_pasarlo():
    assert _de_20(casos([_corrida({1: 30})], [_midio(1, 20.0)])) == [("1-3", 0.3, False)]


def test_el_tramo_se_cuenta_desde_la_corrida_y_el_dia_en_que_salio_no_vale():
    l = casos([_corrida({0: 90, 3: 10, 4: 20, 7: 30, 8: 40, 14: 50, 15: 60})], [_midio(h, 0.0) for h in (0, 3, 4, 7, 8, 14, 15)])
    assert [(t, p) for t, p, _ in _de_20(l)] == [("1-3", 0.1), ("4-7", 0.2), ("4-7", 0.3), ("8-14", 0.4), ("8-14", 0.5)]


def test_brier_y_climatologia_a_mano():
    pares = [(0.9, True), (0.6, False), (0.2, False), (0.0, False)]
    assert brier(pares) == pytest.approx(0.1025)  # (0,01 + 0,36 + 0,04 + 0) / 4
    assert climatologia(pares) == pytest.approx(0.1875)  # pasó 1 de 4: 0,25 × 0,75


@pytest.mark.parametrize("n, brier_, clima", [(29, None, None), (30, 0.09, 0.0)])
def test_con_menos_de_30_casos_no_hay_puntaje(n, brier_, clima):
    fila = next(f for f in resumen(casos([_corrida({1: 30})], [_midio(1, 0.0, f"E{k}") for k in range(n)])) if f["evento"] == "lluvia24h>20mm")
    assert fila == {"evento": "lluvia24h>20mm", "tramo": "1-3", "casos": n, "brier": brier_, "brierClimatologia": clima,
                    "desde": "2026-12-24", "hasta": "2026-12-24", "dias": 1, "altas": None}


def test_la_confiabilidad_calla_en_la_banda_con_29_y_habla_con_30():
    pares = [(0.25, k < 6) for k in range(30)] + [(0.3, True)] * 29 + [(1.0, True)] * 30
    assert [(b["desde"], b["casos"], b["ocurrio"]) for b in confiabilidad(pares)] == [(0.2, 30, 0.2), (0.3, 29, None), (0.9, 30, 1.0)]


# --- «De cada 100 veces que dijo Probable» -------------------------------------------------------------------------

def _altas(por_dia: dict[int, int], mide, estaciones: int):
    """La fila de más de 20 mm a 1-3 días. ``mide(h, k)`` son los mm del día ``h`` en la estación ``k``."""
    corridas = [Corrida(c.corrida + timedelta(days=d), [x + timedelta(days=d) for x in c.dias], c.p) for d in range(6) for c in [_corrida(por_dia)]]
    m = [Medida(f"E{k}", *PIURA, SALIDA + timedelta(days=h), mide(h, k)) for h in range(1, 8) for k in range(estaciones)]
    return next(f["altas"] for f in resumen(casos(corridas, m)) if (f["evento"], f["tramo"]) == ("lluvia24h>20mm", "1-3"))


def test_la_cifra_de_lo_probable_a_mano():
    # Seis corridas, cada una con 60 % para el día siguiente: 6 días y 8 estaciones, 48 casos. Llueve en 2 de 8: 12 de 48.
    # El 10 % del otro día no entra: ahí también llovió, y sumarlo haría parecer que acierta más.
    assert _altas({1: 60, 2: 10}, lambda h, k: 30.0 if k < 2 else 0.0, 8) == {"desde": 0.6, "casos": 48, "dias": 6, "dicho": 0.6, "ocurrio": 0.25}


def test_un_59_no_es_probable():
    assert _altas({1: 59}, lambda h, k: 30.0, 8) is None


@pytest.mark.parametrize("dias, sale", [(4, False), (5, True)])
def test_una_sola_tormenta_no_da_la_cifra(dias, sale):
    """Con 30 estaciones un solo día ya da 30 casos, pero todos son la misma tormenta."""
    assert (_altas({1: 60}, lambda h, k: 30.0 if h <= dias else None, 30) is not None) is sale


# --- La lluvia guardada en data-estaciones ---------------------------------------------------------------------------

APARATOS = """clave,codigo,nombre,departamento,provincia,distrito,lat,lon
105,105,PIURA,PIURA,PIURA,PIURA,-5.1525,-80.6578
"RARA, SUR@-5.2,-80.6",,"RARA, SUR",PIURA,PIURA,PIURA,-5.2,-80.6
106,106,TRABADO,PIURA,PIURA,PIURA,-5.1525,-80.6578
SANA@-5.3,,SANA,PIURA,PIURA,PIURA,-5.3,-80.6
"""


def _archivo(carpeta, meses: dict[str, str], estados=()):
    (carpeta / "lluvia").mkdir(parents=True)
    (carpeta / "aparatos.csv").write_text(APARATOS, encoding="utf-8")
    for mes, filas in meses.items():
        (carpeta / "lluvia" / f"{mes}.csv").write_text("dia,clave,mm\n" + filas, encoding="utf-8")
    if estados:
        filas = [{"codigo": c, "nombre": n, "lat": la, "lon": lo, "estado": e} for c, n, la, lo, e in estados]
        (carpeta / "pluviometros.json").write_text(json.dumps({"estaciones": filas}), encoding="utf-8")
    return carpeta


def test_lee_los_ultimos_30_dias_tambien_del_mes_anterior(tmp_path):
    a = _archivo(tmp_path, {"2026-12": "2026-12-05,105,1\n2026-12-06,105,2\n2026-12-31,105,3.5\n", "2027-01": "2027-01-04,105,4\n2027-01-05,105,5\n"})
    # El 5 de enero, 30 días atrás es el 6 de diciembre. El día de hoy no ha cerrado.
    assert [(m.dia.isoformat(), m.mm) for m in medidas(a, date(2027, 1, 5))] == [("2026-12-06", 2.0), ("2026-12-31", 3.5), ("2027-01-04", 4.0)]


def test_un_pluviometro_que_marca_cero_en_duda_no_cuenta_como_pronostico_errado(tmp_path):
    lluvia = {"2026-12": "2026-12-24,105,25\n2026-12-24,106,0\n2026-12-24,\"RARA, SUR@-5.2,-80.6\",0\n2026-12-24,SANA@-5.3,7\n"}
    estados = [("106", "TRABADO", -5.1525, -80.6578, "cero_dudoso"), ("", "RARA, SUR", -5.2, -80.6, "en_observacion"), ("105", "PIURA", -5.1525, -80.6578, "mide_lluvia")]
    assert [m.estacion for m in medidas(_archivo(tmp_path / "a", lluvia, estados), date(2026, 12, 28))] == ["105", "SANA@-5.3"]
    assert len(medidas(_archivo(tmp_path / "b", lluvia), date(2026, 12, 28))) == 4


def test_la_corrida_guardada_se_compara_con_lo_que_midio_el_pluviometro(tmp_path):
    corridas = tmp_path / "ecmwf"
    c = _corrida({5: 30})  # el 28: los días hasta el 27 ajustaron la corrección y no la prueban
    pro_archivo.guardar(corridas, c)
    estaciones = _archivo(tmp_path / "e", {"2026-12": "2026-12-28,105,25\n"})
    filas, _ = comprobacion(corridas, estaciones, datetime(2026, 12, 29, 12, tzinfo=timezone.utc))
    fila = next(f for f in filas if f["evento"] == "lluvia24h>20mm")
    assert (fila["casos"], fila["dias"], fila["desde"], fila["brier"]) == (1, 1, "2026-12-28", None)


@pytest.mark.parametrize("rompe", ["sin rama", "columnas", "número", "documento"])
def test_sin_lluvia_medida_o_con_otra_forma_el_pronostico_sale_igual(tmp_path, capsys, rompe):
    corridas, e = tmp_path / "ecmwf", tmp_path / "e"
    pro_archivo.guardar(corridas, _corrida({1: 30}))
    if rompe != "sin rama":
        _archivo(e, {"2026-12": "2026-12-24,105,mucha\n" if rompe == "número" else "2026-12-24,105,25\n"})
    if rompe == "columnas":
        (e / "aparatos.csv").write_text("id,lat,lon\n105,-5,-80\n", encoding="utf-8")
    if rompe == "documento":
        (e / "pluviometros.json").write_text('{"estaciones": [{"codigo": "105"}]}', encoding="utf-8")
    assert comprobacion(corridas, e, datetime(2026, 12, 28, 12, tzinfo=timezone.utc)) == ([], pro_correccion.vigente())
    err = capsys.readouterr().err
    assert "::warning::" in err, "la rama ya existe: que falte también se avisa"
    assert ("data-estaciones" in err) is (rompe == "sin rama")
    assert ("se esperaban" in err) is (rompe == "columnas"), "el aviso dice qué columnas faltan"
