"""La comparación con otros métodos y con pluviómetros: que compare lo mismo con lo mismo y que la regla sea la escrita."""

from __future__ import annotations

import ast
import importlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("sklearn")
pytest.importorskip("h5py")

from enso.tormentas import malla, rasgos  # noqa: E402
from tools import tormentas_ajuste as ajuste  # noqa: E402
from tools import tormentas_rivales as rivales  # noqa: E402

PYTHON = Path(__file__).resolve().parents[1]


# --- Lo que se rompió y nadie vio -----------------------------------------------------------------------------------

def _suyos(arbol: ast.Module) -> dict[str, str]:
    """Lo importado de este repositorio con ``from … import …``: cómo se llama en el archivo y de dónde viene."""
    de_aca = [n for n in arbol.body if isinstance(n, ast.ImportFrom) and str(n.module).split(".")[0] in ("enso", "tools")]
    return {a.asname or a.name: f"{n.module}.{a.name}" for n in de_aca for a in n.names}


def _lo_que_piden(ruta: Path) -> list[tuple[str, str, int]]:
    """Cada ``modulo.nombre`` de un archivo cuyo ``modulo`` es de este repositorio."""
    arbol = ast.parse(ruta.read_text(encoding="utf-8"))
    suyos, usos = _suyos(arbol), [n for n in ast.walk(arbol) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name)]
    return [(suyos[n.value.id], n.attr, n.lineno) for n in usos if n.value.id in suyos]


@pytest.mark.parametrize("ruta", sorted((PYTHON / "tools").glob("tormentas_*.py")), ids=lambda r: r.stem)
def test_las_herramientas_piden_solo_funciones_que_existen(ruta):
    """``archivo.escribe`` pasó a ``disco`` el 28 de diciembre de 2026 y dos herramientas que nadie corre a diario siguieron pidiéndola: el modelo no
    se podía volver a ajustar, y se habría sabido el día que hiciera falta."""
    faltan = []
    for nombre, atributo, linea in _lo_que_piden(ruta):
        try:
            modulo = importlib.import_module(nombre)
        except ModuleNotFoundError:  # no es un módulo sino algo de adentro de uno
            continue
        if not hasattr(modulo, atributo):
            faltan.append(f"{ruta.name}:{linea} {nombre}.{atributo}")
    assert faltan == []


# --- pySTEPS --------------------------------------------------------------------------------------------------------

def test_cada_ventana_usa_sus_minutos_y_cuenta_miembros():
    """39 pasos de 10 minutos. A los 90 llueve fuerte en 1 de 4 miembros: es el último minuto de la ventana 1, y no de la 2. A los 220, en 3 de 4."""
    m = np.zeros((4, 39, malla.FILAS, malla.COLUMNAS), np.float32)
    f, c = 300, 200
    m[0, 8, f, c] = 5.0   # el paso 8 es a los 90 minutos
    m[1:, 21, f, c] = 9.0  # el 21, a los 220
    m[:, 2, f, c] = 50.0  # a los 30: todavía no se cuenta
    m[:, 30, f, c + 40] = 4.9
    p = rivales.probabilidad_de(m)
    assert p[:, f, c].tolist() == [0.25, 0, 0, 0.75]
    assert p[3, f, c + 2] == 0.75 and p[3, f, c + 4] == 0  # a 8,8 km sí; a 17,6, no
    assert p[3, f, c + 40] == 0


# --- Pluviómetros ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("sello, utc", [
    ("2026-07-23T23:50:00", "2026-07-23T23:50:00"),  # hasta el 23 de julio de 2026, la fecha ya era UTC
    ("2026-07-24T00:00:00", None),                   # ese día trae lo de 19 días juntos
    ("2026-08-11T23:50:00", None),
    ("2026-08-12T00:00:00", "2026-08-12T05:00:00"),  # desde el 12 de agosto, hora de Colombia
])
def test_el_reloj_del_ideam_cambio_en_2026(sello, utc):
    """Se vio comparando cada 10 minutos con la lluvia del GOES-19 en las mismas estaciones: antes, la coincidencia es mayor leyendo UTC (0,19 contra
    0,07); después, leyendo hora de Colombia (0,22 a 0,33 contra 0,05 o menos)."""
    assert rivales.a_utc(datetime.fromisoformat(sello)) == (utc and datetime.fromisoformat(utc))


def _lectura(sello: str, mm: str, estacion: str = "a", lat: str = "1.2") -> dict:
    return {"codigoestacion": estacion, "latitud": lat, "longitud": "-77.3", "fechaobservacion": sello, "valorobservado": mm}


def test_las_lecturas_se_suman_por_tramo_y_las_repetidas_cuentan_una_vez():
    filas = [_lectura("2025-12-16T00:02:00.000", "0.4"), _lectura("2025-12-16T00:02:00.000", "0.4"), _lectura("2025-12-16T00:10:00.000", "0.2"),
             _lectura("2025-12-16T00:11:00.000", "1.0"), _lectura("2025-12-16T00:20:00.000", "-99"), _lectura("2025-12-16T00:10:00.000", "3", "b", "4.6")]
    assert rivales.lee_pluvios(filas, datetime(2025, 12, 16)) == {"a": [1.2, -77.3, {"10": 0.6, "20": 1.0}]}


def test_una_respuesta_cortada_en_el_tope_no_pasa_por_completa(tmp_path, monkeypatch):
    monkeypatch.setattr(rivales, "TOPE", 2)
    monkeypatch.setattr(rivales, "pide", lambda *_: json.dumps([_lectura("2025-12-16T00:10:00.000", "1")] * 2).encode())
    with pytest.raises(ValueError, match="tope"):
        rivales.bajar_pluvios(date(2025, 12, 16), tmp_path)
    assert not (tmp_path / "pluvios").exists()


def test_se_quitan_el_tapado_y_el_descompuesto_pero_no_el_mas_lluvioso():
    normales = {str(i): (1 + i / 100, -77.0, 0.1) for i in range(10)}
    otros = {"tapado": (1.05, -77.01, 0.0), "descompuesto": (1.02, -77.01, 2.0), "lluvioso": (1.08, -77.01, 0.4)}
    assert set(rivales.fiables(normales | otros)) == {*normales, "lluvioso"}
    assert rivales.fiables({k: (*v[:2], 0.0) for k, v in normales.items()}) == []  # todas en cero: ninguna dice nada


SECO = {str(m): 0.0 for m in range(0, 600, 10)}
#: Seis lecturas de 1 mm, de los minutos 100 a 150.
LLUEVE = SECO | {str(m): 1.0 for m in range(100, 151, 10)}


@pytest.mark.parametrize("lecturas, desde, hasta, mm", [
    (LLUEVE, 90, 150, 6.0),   # caben las seis
    (LLUEVE, 110, 210, 4.0),  # solo de 120 a 150
    (SECO | {"100": 2.5, "160": 2.5}, 90, 210, 2.5),  # 5 mm repartidos en 70 minutos no son 5 mm en una hora
])
def test_la_hora_mas_lluviosa_no_mira_fuera_de_la_ventana(lecturas, desde, hasta, mm):
    assert rivales.maxima_en_una_hora(lecturas, desde, hasta) == mm


def test_si_faltan_mas_de_dos_de_cada_diez_lecturas_no_se_sabe():
    def sin(*minutos):
        return {k: v for k, v in LLUEVE.items() if k not in minutos}
    assert rivales.maxima_en_una_hora(sin("100"), 90, 150) == 5.0
    assert rivales.maxima_en_una_hora(sin("100", "110"), 90, 150) is None  # faltan 2 de 6


def test_lo_que_vio_el_satelite_es_el_de_la_misma_ventana():
    """La emisión 0 sale con la imagen de las 00:00. A las 01:30 (minuto 90) es la ventana 1; a las 01:40, la 2."""
    lluvia = np.zeros((ajuste.IMAGENES, malla.FILAS, malla.COLUMNAS), np.float32)
    lluvia[ajuste.PRIMERA + 9, 100, 100] = 5.0
    lluvia[ajuste.PRIMERA + 10, 200, 200] = 5.0
    x = rivales.vio_el_satelite(lluvia, [(100, 101), (200, 200), (300, 300)])
    assert x[0].T.tolist() == [[True, False, False, False], [False, True, False, False], [False] * 4]


# --- Los del Perú, por día ---

def test_el_dia_de_lluvia_empieza_a_las_7_de_lima(monkeypatch):
    """Las 07:00 de Lima son las 12:00 UTC: esa imagen todavía es del día anterior, y la de las 12:00 del siguiente ya no pasa."""
    dias = {d: np.zeros((ajuste.IMAGENES, malla.FILAS, malla.COLUMNAS), np.float32) for d in ("2026-12-20", "2026-12-21")}
    for d, hora, f in (("2026-12-20", 12 * 6, 50), ("2026-12-20", 12 * 6 + 1, 100), ("2026-12-21", 12 * 6, 150), ("2026-12-21", 12 * 6 + 1, 200)):
        dias[d][ajuste.PRIMERA + hora, f, 50] = 9.0
    monkeypatch.setattr(rivales, "_rutas_de", lambda _: [Path(f"{d}.npz") for d in dias])
    monkeypatch.setattr(ajuste, "abrir_dia", lambda r: (dias[r.stem], {}))
    x = rivales.maxima_del_dia(Path(), date(2026, 12, 20))
    assert [bool(x[f, 50]) for f in (50, 100, 150, 200)] == [False, True, True, False]
    assert rivales.maxima_del_dia(Path(), date(2026, 12, 21)) is None


def test_lo_anunciado_cuenta_solo_las_ventanas_que_caen_en_el_dia():
    """La de 3 a 6 horas de las 08:00 UTC empieza a las 11:30, antes del día; la de las 05:00 del siguiente acaba a las 11:30."""
    hoy, manana = np.zeros((24, 2)), np.zeros((24, 2))
    hoy[8], hoy[9, 0], manana[5, 1], manana[6] = 0.9, 0.3, 0.4, 0.8
    assert rivales.mayor_del_dia(hoy, manana).tolist() == [0.3, 0.4]


def test_con_los_del_senamhi_a_mano():
    """Dos pluviómetros de la costa y uno de la selva, dos días. En la costa hubo 20 mm o más tres veces y el satélite vio dos; seco, ninguna."""
    mm = np.array([[20.0, 19.9], [35.0, 50.0], [0.0, np.nan]])
    vio = np.array([[True, True], [True, False], [True, True]])
    x = rivales.contra_senamhi(mm, vio, np.array([1, 1, 3]), [date(2026, 12, 20), date(2026, 12, 21)])
    assert (x["costa"]["fuertes"], x["costa"]["vistasPct"], x["costa"]["secos"]) == (3, 67, 0)
    assert (x["costa"]["marcas"], x["costa"]["cumplePct"]) == (3, 67)  # la de 19,9 mm se marcó y no llegó
    assert (x["selva"]["fuertes"], x["selva"]["secos"], x["selva"]["vioEnSecoPct"]) == (0, 1, 100)


# --- Puntajes -------------------------------------------------------------------------------------------------------

def test_las_partes_del_brier_a_mano():
    """Dijo 0,2 dos veces (no, no) y 0,6 dos veces (sí, no). Brier: (0,04 + 0,04 + 0,16 + 0,36) / 4 = 0,15. Corregido, 0 y 0,5:
    (0 + 0 + 0,25 + 0,25) / 4 = 0,125. Sin saber nada, 1 de 4: 0,1875."""
    x = rivales.partes_del_brier(np.array([0.2, 0.2, 0.6, 0.6]), np.array([0.0, 0.0, 1.0, 0.0]))
    assert {k: round(float(v), 6) for k, v in x.items()} == {"brier": 0.15, "descalibra": 0.025, "distingue": 0.0625, "incertidumbre": 0.1875}


def _casos(dias: int, por_dia: int):
    return SimpleNamespace(dias=[date(2026, 1, 1) + timedelta(days=10 * d) for d in range(dias)], dia=np.repeat(np.arange(dias), por_dia))


def test_la_diferencia_dice_quien_gana_y_solo_en_los_casos_pedidos():
    """La vara falla por 1 en cada caso; el rival, por raíz de 0,5, y los árboles, por raíz de 0,8: 50 %, 20 % y 30 puntos."""
    c = _casos(6, 4)
    c.y = np.zeros(24)
    donde = np.arange(24) % 4 != 3
    malo = np.where(donde, 0, 9)
    x = rivales.compara(c, np.full(24, 0.5 ** 0.5) + malo, np.full(24, 0.8 ** 0.5), np.ones(24), donde)
    assert (x["casos"], x["dias"]) == (18, 6)
    assert x["rival"] == [50.0] * 3 and x["arboles"] == [20.0] * 3 and x["gana"] == [30.0] * 3


@pytest.mark.parametrize("peru, costa, si", [
    ([2.0, 0.1, 4], [-0.5, -3, 2], True),
    ([1.9, 0.1, 4], [5, 1, 9], False),    # no llega a 2 puntos
    ([5.0, 0.0, 9], [5, 1, 9], False),    # puede ser azar
    ([5.0, 1.0, 9], [-0.6, -3, 2], False),  # empeora la costa
])
def test_la_vara_es_la_escrita(peru, costa, si):
    assert rivales.se_adopta({"gana": peru}, {"gana": costa}) is si


def test_los_dias_apartados_no_son_vecinos_de_los_de_ajuste():
    dias = [date(2026, 1, 1) + timedelta(days=d) for d in (0, 1, 2, 9, 10, 20, 30, 31, 40, 50, 52)]
    ve, vigila = rivales.aparta(dias)
    assert sorted(ve + vigila) == dias and vigila
    assert min(abs((a - b).days) for a in ve for b in vigila) > 2


def test_lo_de_cada_rival_cae_en_su_celda_su_hora_y_su_ventana():
    c = SimpleNamespace(y=np.zeros(3), dias=[date(2026, 1, 1), date(2026, 1, 2)], dia=np.array([0, 1, 1]), cuenta=np.array([True, True, False]),
                        celda=np.array([10 * malla.COLUMNAS + 6] * 3), emision=np.array([4, 4, 4]), ventana=np.array([3, 3, 3]))
    campo = np.zeros((ajuste.EMISIONES, 4, malla.FILAS // 2, malla.COLUMNAS // 2))
    campo[4, 2, 5, 3] = 0.7
    p = rivales.en_los_casos(c, lambda d: campo if d.day == 2 else None)
    assert np.isnan(p[0]) and p[1] == 0.7 and np.isnan(p[2])


# --- La red ---------------------------------------------------------------------------------------------------------

def test_los_canales_quedan_en_una_escala_parecida_y_con_su_sentido():
    lejos = rivales.comprime("aqui_a_fuerte", np.array([0, rasgos.LEJOS]))
    assert lejos.tolist() == [0, 1]
    for nombre, maximo in (("fuerte_10", 1), ("maximo", 60), ("gfs_cape", 5000), ("cambio", -30)):
        x = rivales.comprime(nombre, np.array([0.0, maximo / 2, maximo]))
        assert x[0] == 0 and 0.4 < abs(x[2]) < 2 and abs(x[1]) < abs(x[2]) and np.sign(x[2]) == np.sign(maximo), nombre


def test_la_red_no_aprende_de_lo_que_no_se_sabe():
    torch = pytest.importorskip("torch")
    y = torch.tensor([[1, -1, 0]])
    a, b = (rivales._perdida(torch.tensor([[2.0, x, -1.0]]), y) for x in (-50.0, 50.0))
    assert a == b and a > 0
    red = rivales.u_net(rivales.CANALES + rivales.FIJOS, base=8)
    assert red(torch.zeros(1, rivales.CANALES + rivales.FIJOS, 32, 48)).shape == (1, 4, 32, 48)


def test_con_pluviometros_se_califica_solo_lejos_de_lo_que_vio_el_modelo_publicado():
    """El último día de ajuste es el 23 de diciembre de 2026: el 24 y el 25 son vecinos."""
    dias = rivales._dias_de_pluvio()
    assert len(dias) == 28 and dias[-2:] == [date(2026, 12, 26), date(2026, 12, 27)]
