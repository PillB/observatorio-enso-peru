"""La firma de lo básico por departamento, que se renueva sola. Lo que pasó es inventado y cada nota está contada a mano."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import firma_canasta as canasta  # noqa: E402
from enso.cadenas import firma_cuentas as cuentas  # noqa: E402
from enso.cadenas import firma_viva as viva  # noqa: E402
from enso.cadenas.firma_cuentas import PRIMERO, SEMANA  # noqa: E402
from enso.cadenas.pronostico_canasta_sello import SIMPLE, VENCIDA, firma_de  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402
from enso.cadenas.pronostico_sello import _firme  # noqa: E402

REGLA = canasta.primera()["modelo"]
NIVELES = ("p05", "p10", "p25", "p50", "p75", "p90", "p95")
CUARTA = PRIMERO + 3 * SEMANA


def dice(departamento: str, cambios=(-10, -5, -2, 0, 3, 6, 12), reglas=(REGLA,)) -> dict:
    return {"departamento": departamento, "respuestas": [{"regla": r, "cambio": dict(zip(NIVELES, cambios))} for r in reglas]}


def paso(costos: dict[str, dict[date, float]]):
    """Lo que costó, contra 100 antes: un valor por semana y departamento."""
    filas = [(f"canasta.{d}", d, semana, v, semana) for d, suyos in costos.items() for semana, v in suyos.items()]
    return Tabla(filas, Uso.PUBLICAR).verdad()


def test_lo_sellado_el_lunes_se_compara_con_lo_que_costaron_sus_cuatro_semanas():
    una, = canasta.de_sellos({PRIMERO: {"respuestas": [dice("15")]}}, paso({"15": {PRIMERO: 120.0, CUARTA: 104.0}}))
    # Se dijo 98 a 103 en el rango de 50 %, 95 a 106 en el de 80 % y 90 a 112 en el de 90 %. Costó 104.
    assert (una.alimento, una.semana, una.de, una.casos, una.en50, una.en80, una.en90) == ("15", CUARTA, "sello", 1, 0, 1, 1)
    # 14×0,05 + 9×0,1 + 6×0,25 + 4×0,5 + 1×0,75 + 2×0,1 + 8×0,05 = 6,45; entre siete, y en partes de lo que costaba.
    assert una.perdida == pytest.approx(6.45 / 7 / 100)


def test_no_cuenta_lo_que_no_ha_terminado_ni_el_departamento_que_la_fuente_ya_no_trae():
    sello = {"respuestas": [dice("04"), dice("15"), dice("20")]}
    costos = paso({"15": {CUARTA - SEMANA: 101.0}, "20": {CUARTA: 101.0}})
    assert [c.alimento for c in canasta.de_sellos({PRIMERO: sello}, costos)] == ["20"]
    assert canasta.de_sellos({PRIMERO + SEMANA: sello}, costos) == []


def test_un_rango_mas_ancho_que_los_que_se_examinaron_no_cuenta_a_favor():
    """De 20 menos a 20 más son 40 puntos, y cuenta. Con una décima más nadie lo ve: se sabe qué pasó, y son cero casos."""
    sello = {"respuestas": [dice("15", (-30, -20, -5, 0, 5, 20, 30)), dice("20", (-30, -20, -5, 0, 5, 20.1, 30))]}
    salen = canasta.de_sellos({PRIMERO: sello}, paso({d: {CUARTA: 101.0} for d in ("15", "20")}))
    assert {c.alimento: (c.casos, c.en80) for c in salen} == {"15": (1, 1), "20": (0, 0)}


def test_diciembre_llena_justo_lo_que_hay_entre_el_examen_y_el_primer_sello():
    ultima = max(c.semana for c in cuentas.del_examen(canasta.EXAMEN))
    cuartas = [lunes + 3 * SEMANA for lunes in canasta.diciembre()]
    assert cuartas == [ultima + n * SEMANA for n in (1, 2, 3, 4)] and cuartas[-1] + SEMANA == CUARTA


def test_diciembre_trae_la_regla_firmada_y_la_simple_de_cada_departamento_con_precio():
    firmados, lunes = set(canasta.primera()["firmados"]), list(canasta.diciembre().values())
    assert min(len(x["respuestas"]) for x in lunes) >= 13
    dijeron = [(d["departamento"], {x["regla"] for x in d["respuestas"]}) for x in lunes for d in x["respuestas"]]
    assert [x for x in dijeron if x[0] not in firmados or x[1] != {REGLA, SIMPLE}] == []


def test_los_rangos_de_diciembre_van_uno_dentro_de_otro():
    cambios = [x["cambio"] for dijo in canasta.diciembre().values() for d in dijo["respuestas"] for x in d["respuestas"]]
    assert {tuple(c) for c in cambios} == {NIVELES} and [c for c in cambios if list(c.values()) != sorted(c.values())] == []


def test_el_examen_guardado_trae_un_anio_de_las_dos_reglas_y_nada_imposible():
    todas = cuentas.del_examen(canasta.EXAMEN)
    for regla in (REGLA, SIMPLE):
        assert len({c.semana for c in todas if c.regla == regla and c.semana > PRIMERO - 54 * SEMANA}) >= 50
    assert [c for c in todas if not (0 <= c.en50 <= c.en80 <= c.en90 <= c.casos == 1 and c.perdida >= 0)] == []


# --- Los lunes que vienen --------------------------------------------------------------------------------------------------

def _guarda(rama, lunes: date, cambios) -> None:
    s = {"lunes": lunes.isoformat(), "hecho": f"{lunes}T15:00:00Z", "respuestas": [dice(d, cambios, (REGLA, SIMPLE)) for d in canasta.primera()["firmados"]]}
    (rama / canasta.CARPETA / f"{lunes}.json").write_text(json.dumps({**s, "huella": _firme(s)}), encoding="utf-8")


@pytest.fixture
def rama(tmp_path, monkeypatch):
    """Nada cambia de precio en todo 2027: cada costo es 100."""
    (tmp_path / canasta.CARPETA).mkdir()
    monkeypatch.setattr(canasta, "lo_que_paso", lambda carpeta: paso({d: {PRIMERO + n * SEMANA: 100.0 for n in range(-1, 60)} for d in canasta.primera()["firmados"]}))
    return tmp_path


def _lunes(rama, hasta: int) -> list[dict]:
    """La firma de cada lunes. Aquí lo que pasó se conoce entero desde el principio; cada lunes mira solo lo suyo."""
    ultimo = PRIMERO + hasta * SEMANA
    return list(viva.cada_lunes(canasta.primera(), *canasta.todas(rama, rama, ultimo), ultimo))


def test_un_lunes_perdido_en_enero_no_deja_la_pantalla_vacia_en_febrero(rama, monkeypatch):
    for n in (0, 2, 3, 4, 5, 6):
        _guarda(rama, PRIMERO + n * SEMANA, (-3, -2, -1, 0, 1, 2, 3))
    assert [f["viva"]["hizo"] for f in _lunes(rama, 7)] == ["renueva"] * 8
    monkeypatch.setattr(canasta, "diciembre", dict)
    sin = {PRIMERO + n * SEMANA: f for n, f in enumerate(_lunes(rama, 7))}
    assert [lunes for lunes, f in sin.items() if f["vence"] <= lunes.isoformat()] != []


@pytest.mark.parametrize("curado, rige", [(0, False), (30, True)])
def test_si_lo_que_dice_deja_de_cumplirse_se_apaga_sigue_sellando_y_vuelve(rama, monkeypatch, curado, rige):
    """Veinte lunes dice que todo sube de 20 a 26 %, y nada cambia. Después acierta ocho de cada diez."""
    monkeypatch.setattr(viva, "verdades", lambda carpeta, preguntas: {})
    for n in range(20 + curado):
        _guarda(rama, PRIMERO + n * SEMANA, (-3, -2, -1, 0, 1, 2, 3) if n >= 20 and n % 5 else (20, 21, 22, 23, 24, 25, 26))
    lunes = PRIMERO + (20 + curado) * SEMANA
    viva.deja(rama, rama / "sellos", rama / "firma.json", lunes)
    suya = firma_de(rama / "firma.json")
    assert json.loads((rama / "firma.json").read_text(encoding="utf-8"))["canasta"]["anchoMayor"] == 40
    assert suya.regla == REGLA and {not suya.motivo(d, lunes) for d in canasta.primera()["firmados"]} == {rige}


def test_la_firma_de_la_rama_lleva_lo_basico_y_la_lee_quien_sella(tmp_path, monkeypatch):
    """Sin precios de ese lunes, las otras preguntas se renuevan igual."""
    monkeypatch.setattr(viva, "verdades", lambda carpeta, preguntas: {})
    firmas = viva.deja(tmp_path, tmp_path / "sellos", tmp_path / "firma.json", PRIMERO)
    suya = firma_de(tmp_path / "firma.json")
    assert list(firmas) == [*json.loads(viva.FIRMA.read_text(encoding="utf-8")), "canasta"]
    assert (suya.regla, suya.vence, suya.motivo("15", PRIMERO)) == (REGLA, PRIMERO + timedelta(days=14), "")
    assert suya.motivo("15", PRIMERO + 2 * SEMANA) == VENCIDA


def test_los_sellos_se_leen_de_su_carpeta_y_no_se_confunden_con_lo_de_diciembre(rama, monkeypatch):
    """El 1 de febrero se conoce el primero. Las otras 25 semanas vienen del examen y de diciembre."""
    monkeypatch.setattr(viva, "verdades", lambda carpeta, preguntas: {})
    _guarda(rama, PRIMERO, (-3, -2, -1, 0, 1, 2, 3))
    suya = viva.deja(rama, rama / "sellos", rama / "firma.json", CUARTA + SEMANA)["canasta"]
    assert suya["viva"]["semanas"] == {"sello": 1, "examen": 25}
