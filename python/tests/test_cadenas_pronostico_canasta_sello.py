"""El lunes de lo básico por departamento: qué sale, qué calla, y que correrlo dos veces no cambia nada. Los datos son inventados."""

from __future__ import annotations

import csv
import gzip
import json
import math
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas import pronostico_canasta_sello as sello  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402

UN_DIA, INICIO, LUNES = timedelta(days=1), date(2023, 1, 2), date(2027, 1, 4)
AHORA = datetime(2027, 1, 4, 15, tzinfo=timezone.utc)
DEPARTAMENTOS, ALIMENTOS = ("03", "04", "15", "20"), ("papa", "arroz")
FIRMADA = {"modelo": "ultimo+propio", "firma": "Validación", "vence": "2027-02-01", "origenes": 150, "rangos": {"cada": dict.fromkeys(DEPARTAMENTOS, 79.5) | {"04": 82.0}},
           "ventaja": {"contra": "ultimo+propio", "valor": 9.9, "desde": 5.8, "hasta": 13.5}}


def _precios(calla=None):
    """El puesto, lunes y viernes, hasta el 1 de enero. ``calla``: departamento → su último día."""
    for d in DEPARTAMENTOS:
        for a in ALIMENTOS:
            fase = sum(map(ord, d + a))
            for n in range((LUNES - INICIO).days):
                dia = INICIO + n * UN_DIA
                if dia.weekday() in (0, 4) and dia <= (calla or {}).get(d, LUNES):
                    yield f"precio-consumidor.{a}", d, dia, 3 + math.sin(n / 25 + fase) + 0.2 * math.sin(n * 1.7 + fase), dia + UN_DIA


def _guarda(carpeta, filas):
    mayor = [(f"precio-mayor.{a}", "lima-mayor", date(2026, 12, 1), 1.0, date(2026, 12, 2)) for a in ALIMENTOS]
    for nombre, suyas in zip(canasta.ARCHIVOS, (filas, mayor)):
        with gzip.open(carpeta / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *suyas])


@pytest.fixture
def carpeta(monkeypatch, tmp_path):
    todos = banco.origenes
    monkeypatch.setattr(canasta, "pesos", lambda: {d: {"papa": 6.0, "arroz": 4.0} for d in DEPARTAMENTOS})
    monkeypatch.setattr(canasta, "FILAS", 50)
    monkeypatch.setattr(banco, "origenes", lambda hasta: todos(hasta - timedelta(weeks=12), hasta))
    monkeypatch.setattr(sello, "codigo", lambda: "abc123")
    _guarda(tmp_path, _precios())
    return tmp_path


def _calla(vista, p):
    raise DatosNoSirven("hoy no")


def _sella(carpeta, **firma):
    (carpeta / "firma.json").write_text(json.dumps({**FIRMADA, **firma}), encoding="utf-8")
    return sello.sella(carpeta, LUNES, AHORA, "abc123", sello.firma_de(carpeta / "firma.json"), procesos=1)


def _pantalla(s):
    return {d["departamento"]: d for d in s["pantalla"]["basicos"]}


def test_dice_cuanto_cambia_contra_las_cuatro_semanas_que_terminaron(carpeta):
    """La cifra del medio es la de la regla: lo que costaría si cada precio se queda en el último, más el error del medio de antes."""
    s = _sella(carpeta)
    t = canasta.tabla(carpeta, sello.Uso.PUBLICAR)
    q = canasta.MODELOS["ultimo"](t.vista(LUNES), canasta.pregunta())
    medio = list(canasta.pregunta().niveles).index(0.5)
    salen = s["pantalla"]["basicos"]
    assert [d["cambio"]["p50"] for d in salen] == [round(float(x) - 100, 1) for x in q[:, 0, medio]]
    assert {(d["desde"], d["hasta"], d["vale"]) for d in salen} == {("2027-01-04", "2027-01-31", "2027-01-12")}
    assert all(d["publicable"] and d["firma"] == "Validación" and sorted(d["cambio"].values()) == list(d["cambio"].values()) for d in salen)


def test_cada_departamento_lleva_su_examen_y_solo_la_regla_examinada_dice_cuanto_gana(carpeta, monkeypatch):
    """``otra`` es una regla simple: la ventaja del modelo no es suya."""
    monkeypatch.setattr(canasta, "MODELOS", {**canasta.MODELOS, "arboles": canasta.MODELOS["nada"]})
    dice = _pantalla(_sella(carpeta, modelo="arboles+propio", otra={"04": "ultimo+propio"}))
    assert (dice["03"]["nombre"], dice["03"]["clase"], dice["03"]["acierto"]) == ("Apurímac", "modelo", {"origenes": 150, "cobertura80": 79.5, "mejora": 9.9, "li95": 5.8, "contra": "ultimo+propio"})
    assert (dice["04"]["clase"], dice["04"]["acierto"]) == ("simple", {"origenes": 150, "cobertura80": 82.0})


@pytest.mark.parametrize("firma, motivo", [({"firma": None}, sello.SIN_FIRMA), ({"vence": "2027-01-04"}, sello.VENCIDA), ({"vence": None}, sello.SIN_FIRMA)])
def test_sin_firma_que_valga_nada_es_publicable_y_dice_por_que(carpeta, firma, motivo):
    assert {(d["publicable"], d["motivo"]) for d in _pantalla(_sella(carpeta, **firma)).values()} == {(False, motivo)}


def test_un_departamento_lleva_la_regla_que_le_firmaron_y_otro_ninguna(carpeta):
    dice = _pantalla(_sella(carpeta, otra={"04": "nada+propio"}, sinFirma={"20": "su rango quedó corto"}))
    assert {d: (x["modelo"], x["publicable"]) for d, x in dice.items()} == {"03": ("ultimo+propio", True), "04": ("nada+propio", True), "15": ("ultimo+propio", True), "20": ("ultimo+propio", False)}
    assert dice["20"]["motivo"] == "su rango quedó corto" and "motivo" not in dice["03"]
    assert dice["04"]["cambio"] == _pantalla(_sella(carpeta, modelo="nada+propio"))["04"]["cambio"] != _pantalla(_sella(carpeta))["04"]["cambio"]


def test_el_departamento_atrasado_calla_con_su_motivo_y_los_demas_no(carpeta):
    _guarda(carpeta, _precios({"20": date(2026, 12, 18)}))
    s = _sella(carpeta)
    piura = _pantalla(s)["20"]
    assert s["calla"] == {"20": "su último precio es del 2026-12-18"} and (piura["cambio"], piura["publicable"], piura["motivo"]) == (None, False, s["calla"]["20"])
    assert {d for d, x in _pantalla(s).items() if x["publicable"]} == {"03", "04", "15"}


def test_si_la_regla_calla_no_va_otra_con_su_nombre(carpeta, monkeypatch):
    monkeypatch.setattr(canasta, "MODELOS", {**canasta.MODELOS, "lineal": _calla})
    with pytest.raises(DatosNoSirven, match="lineal.propio: DatosNoSirven: hoy no"):
        _sella(carpeta, modelo="lineal+propio")


def test_si_faltan_todos_no_hay_sello(carpeta):
    _guarda(carpeta, _precios(dict.fromkeys(DEPARTAMENTOS, date(2026, 12, 4))))
    with pytest.raises(DatosNoSirven, match="ningún departamento tiene precios de ahora. De 03: su último precio es del 2026-12-04"):
        _sella(carpeta)


@pytest.fixture
def lunes_de_verdad(carpeta, monkeypatch):
    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return AHORA
    monkeypatch.setattr(sello, "datetime", Reloj)
    (carpeta / "firma.json").write_text(json.dumps(FIRMADA), encoding="utf-8")
    monkeypatch.setattr(sello, "FIRMA", carpeta / "firma.json")
    monkeypatch.setattr(sello.sella, "__defaults__", (1,))
    return [str(carpeta), str(carpeta / "rama"), str(LUNES)]


def test_correrlo_dos_veces_no_cambia_nada_aunque_los_datos_cambien(lunes_de_verdad, carpeta):
    assert sello.main(lunes_de_verdad) == 0
    ruta, parte = carpeta / "rama/sellos-canasta/2027-01-04.json", carpeta / "rama/partes/canasta.json"
    antes, dijo = ruta.read_bytes(), parte.read_bytes()
    parte.unlink()
    _guarda(carpeta, [(*f[:3], f[3] * 2, f[4]) for f in _precios()])
    assert sello.main(lunes_de_verdad) == 3 and ruta.read_bytes() == antes and parte.read_bytes() == dijo


def _rige(carpeta, viva):
    (carpeta / "rama").mkdir()
    (carpeta / "rama/firma.json").write_text(viva, encoding="utf-8")
    sello.en_la_rama(carpeta, carpeta / "rama", LUNES)
    return {d["modelo"] for d in json.loads((carpeta / "rama/partes/canasta.json").read_text(encoding="utf-8"))["basicos"]}


def test_la_firma_que_se_renovo_en_la_rama_manda_sobre_la_del_codigo(lunes_de_verdad, carpeta):
    assert _rige(carpeta, json.dumps({"precio-mayor": {}, "canasta": {**FIRMADA, "modelo": "nada+propio"}})) == {"nada+propio"}


def test_si_la_de_la_rama_no_trae_esta_pregunta_rige_la_del_codigo(lunes_de_verdad, carpeta):
    assert _rige(carpeta, json.dumps({"precio-mayor": {"modelo": "x"}})) == {"ultimo+propio"}


@pytest.mark.parametrize("rota", ['{"canasta": ', '{"canasta": {"modelo": "nada+propio", "firma": "x", "vence": "2027-02-01"}}'])
def test_una_firma_rota_o_sin_su_examen_no_deja_sellar_con_la_del_codigo(lunes_de_verdad, carpeta, rota):
    with pytest.raises(DatosNoSirven, match="firma.json no se puede leer"):
        _rige(carpeta, rota)


def test_otro_dia_de_la_semana_no_se_sella(lunes_de_verdad, capsys):
    assert sello.main([*lunes_de_verdad[:2], "2026-12-28"]) == 4 and "solo se sella ese lunes o el martes" in capsys.readouterr().out


def test_un_sello_tocado_no_se_publica(lunes_de_verdad, carpeta, capsys):
    sello.main(lunes_de_verdad)
    ruta = carpeta / "rama/sellos-canasta/2027-01-04.json"
    ruta.write_text(ruta.read_text(encoding="utf-8").replace('"p50"', '"p51"', 1), encoding="utf-8")
    assert sello.main(lunes_de_verdad) == 4 and "alguien lo cambió" in capsys.readouterr().out


def test_con_un_precio_de_esa_semana_se_niega_y_no_deja_nada(lunes_de_verdad, carpeta, capsys):
    _guarda(carpeta, [*_precios(), ("precio-consumidor.papa", "03", LUNES, 3.0, LUNES)])
    assert sello.main(lunes_de_verdad) == 4 and "empezaron a existir" in capsys.readouterr().out and not (carpeta / "rama").exists()
