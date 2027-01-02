"""Las toneladas que llegarán, de lo que selló su modelo a la pantalla. Sellos y firmas inventados."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import pronostico_abasto as abasto  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas import ronda  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402
from enso.cadenas.pronostico_sello import _firme  # noqa: E402

LUNES, MODELO = date(2027, 1, 11), "chronos-2-synth-P+propio"
#: El miércoles de esa semana, en Lima.
AHORA = datetime(2027, 1, 13, 15, tzinfo=timezone.utc)
ALIMENTOS = list(documento.ALIMENTOS)
NIVELES = [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]


def _nota():
    return {"mejora": 9, "li95": 4, "ls95": 15, "cobertura80": 80.0}


def _firma(**cambia):
    return {"modelo": MODELO, "clase": "modelo", "firma": "Validación", "rangos": {"juntos": {"en80": 80.5}, "cada": dict.fromkeys(ALIMENTOS, 80.0), "cumple": True}, "origenes": 150,
            "crisis": {"episodios": 5, "cobertura80": 79}, "finDeAnio": {"cobertura80": 81}, "ahora": dict.fromkeys(ALIMENTOS, {"casos": 20}), "dibuja": [50, 80, 90], "vence": "2027-04-05",
            "freno": None, "acierto": {a: _nota() for a in ALIMENTOS}, **cambia}


def _respuesta(alimento, regla=MODELO, toneladas=1000.0):
    return {"grupo": "ingreso", "regla": regla, "serie": f"ingreso.{alimento}", "lugar": "lima-mayor", "parteDe": {"fecha": "2027-01-10", "valor": 950.4, "ultimos": []}, "niveles": NIVELES,
            "semanas": [[toneladas * (1 + t + n / 10) for t in NIVELES] for n in range(4)]}


def _sella(rama, lunes, toneladas=1000.0, **cambia):
    sello = {"lunes": lunes.isoformat(), "calla": {}, **{"respuestas": [_respuesta(a, r, toneladas) for a in ALIMENTOS for r in ("arima+propio", MODELO)], **cambia}}
    ruta = rama / "sellos-aspirantes" / f"{lunes}.json"
    ruta.parent.mkdir(exist_ok=True)
    ruta.write_text(json.dumps({**sello, "huella": _firme(sello)}), encoding="utf-8")
    return ruta


@pytest.fixture
def rama(tmp_path, monkeypatch):
    """Con el modelo elegido y firmado."""
    acierto = json.loads(publica.ACIERTO.read_text(encoding="utf-8"))
    acierto["ingreso"] = {**acierto["ingreso"], "modelo": MODELO, "clase": "modelo"}
    (tmp_path / "acierto.json").write_text(json.dumps(acierto), encoding="utf-8")
    for donde in (publica, abasto):
        monkeypatch.setattr(donde, "ACIERTO", tmp_path / "acierto.json")
    _pon_firma(tmp_path, _firma())
    return tmp_path


def _pon_firma(rama, firma):
    (rama / "firma.json").write_text(json.dumps({"ingreso": firma}), encoding="utf-8")


def _parte(rama):
    return json.loads((rama / "partes" / "abasto.json").read_text(encoding="utf-8"))["pronosticos"]


def test_sale_lo_que_dijo_el_modelo_y_no_la_regla_simple_que_va_a_su_lado(rama):
    _sella(rama, LUNES)
    salen, de = abasto.del_dia(rama, AHORA)
    assert de == "2027-01-11" and [p["nodo"] for p in salen] == [f"abasto-{a}" for a in ALIMENTOS]
    p = salen[0]
    assert (p["modelo"], p["clase"], p["corte"], p["publicable"], p["rangos"], p["firma"]) == (MODELO, "modelo", "2027-01-10", True, [50, 80, 90], "Validación") and "movido" not in p
    assert [s["fecha"] for s in p["semanas"]] == ["2027-01-17", "2027-01-24", "2027-01-31", "2027-02-07"]
    assert p["semanas"][0] == {"fecha": "2027-01-17", "p05": 1050, "p10": 1100, "p25": 1250, "p50": 1500, "p75": 1750, "p90": 1900, "p95": 1950, "base": 950}


def test_hasta_que_llegue_el_de_este_lunes_sigue_el_anterior_con_su_fecha(rama):
    _sella(rama, LUNES - timedelta(weeks=1), 500.0)
    salen, de = abasto.del_dia(rama, AHORA)
    assert de == "2027-01-04" and salen[0]["corte"] == "2027-01-03" and salen[0]["semanas"][0]["p50"] == 750
    _sella(rama, LUNES)
    assert abasto.del_dia(rama, AHORA)[0][0]["semanas"][0]["p50"] == 1500


def test_lo_de_hace_dos_lunes_no_se_queda_en_la_pantalla_y_se_dice(rama):
    _sella(rama, LUNES - timedelta(weeks=1))
    assert ronda._deja_abasto(rama, rama, AHORA) == "2027-01-04" and len(_parte(rama)) == 5
    with pytest.raises(DatosNoSirven, match="no selló ni el 2027-01-18 ni el lunes anterior"):
        ronda._deja_abasto(rama, rama, AHORA + timedelta(weeks=1))
    assert _parte(rama) == []


def test_un_sello_roto_no_se_reemplaza_por_el_anterior(rama):
    _sella(rama, LUNES - timedelta(weeks=1))
    ruta = _sella(rama, LUNES)
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("950.4", "900.4"), encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="su huella no corresponde"):
        abasto.del_dia(rama, AHORA)


def test_si_el_modelo_callo_dice_su_motivo_y_no_sale_la_regla_simple(rama):
    _sella(rama, LUNES, respuestas=[_respuesta("papa", "arima+propio")], calla={f"ingreso:{MODELO}": "DatosNoSirven: hoy no"})
    with pytest.raises(DatosNoSirven, match=r"chronos-2-synth-P\+propio calló el 2027-01-11: DatosNoSirven: hoy no"):
        abasto.del_dia(rama, AHORA)


@pytest.mark.parametrize("firma, motivo", [({"firma": None}, "todavía no lo revisa quien valida"), (_firma(vence="2027-01-11"), "todavía no lo revisa quien valida"),
                                           (_firma(sinFirma=dict.fromkeys(ALIMENTOS, "no se ve ganancia")), "no se ve ganancia")])
def test_sin_firma_o_vencida_sale_con_su_motivo_y_sin_publicarse(rama, firma, motivo):
    _pon_firma(rama, firma)
    _sella(rama, LUNES)
    assert {(p["publicable"], p["motivo"]) for p in abasto.del_dia(rama, AHORA)[0]} == {(False, motivo)}


def test_si_la_validacion_lo_baja_a_la_simple_aqui_no_sale_nada(rama):
    """La simple la corre la ronda y va con los precios: dos pronósticos de lo mismo en la pantalla serían un error."""
    _pon_firma(rama, _firma(modelo="arima", clase="simple", viva={"es": "bajada"}))
    assert abasto.del_dia(rama, AHORA) == ([], "2027-01-11")


def test_hoy_esta_apagado_y_se_prende_con_el_archivo_de_la_regla_elegida(rama, monkeypatch):
    assert abasto.prendido()
    monkeypatch.undo()
    assert not abasto.prendido() and "abasto" not in {x[0] for x in ronda.CADA_RONDA}


@pytest.mark.parametrize("modelo, la_corre", [("arima", True), ("arima+propio", True), ("junta+corrige", False), (MODELO, False)])
def test_que_modelos_corre_la_ronda(modelo, la_corre):
    assert publica.la_corre_la_ronda("ingreso", modelo) is la_corre
    assert publica.la_corre_la_ronda("precio-consumidor", "junta+corrige")
