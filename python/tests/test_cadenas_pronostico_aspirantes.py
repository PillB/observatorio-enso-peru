"""El sello de los modelos que todavía no salen: qué se guarda, quién calla y cuándo se niega. Datos y modelos inventados; los pesos de verdad no se bajan."""

from __future__ import annotations

import csv
import gzip
import json
import math
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_aspirantes as aspirantes  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas.pronostico_cuestiones import ARCHIVOS, pregunta  # noqa: E402
from enso.cadenas.pronostico_finalistas import DEL_EXAMEN  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402
from tools import cadenas_aspirantes  # noqa: E402

UN_DIA, INICIO, LUNES = timedelta(days=1), date(2025, 6, 2), date(2027, 1, 4)
AHORA = datetime(2027, 1, 4, 11, tzinfo=timezone.utc)
PIC, P = "chronos-2-synth-PIC", "chronos-2-synth-P"
COLUMNAS = ["serie", "lugar", "fecha", "valor", "publicado"]


def _filas(grupo, hasta=LUNES):
    return [[serie, lugar, dia, 100 + 20 * math.sin(n / 17 + k), dia + UN_DIA]
            for k, (serie, lugar) in enumerate(pregunta(grupo).objetivos) for n in range((hasta - INICIO).days) for dia in [INICIO + n * UN_DIA]]


def _guarda(ruta, filas):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([COLUMNAS, *filas])


def _dice(soles):
    """Un modelo que siempre contesta alrededor de la misma cifra."""
    return lambda vista, p: soles * np.exp(np.broadcast_to(np.array(p.niveles) - 0.5, (len(p.objetivos), len(p.horizontes), len(p.niveles))))


def _calla(vista, p):
    raise DatosNoSirven("hoy no")


@pytest.fixture
def modelos(monkeypatch):
    return {"arima": _dice(90), "ultimo-dia": _dice(91), P: _dice(100), PIC: _dice(110)}


@pytest.fixture
def carpeta(monkeypatch, tmp_path, modelos):
    monkeypatch.setattr(rivales, "modelos", lambda grupo: modelos)
    monkeypatch.setattr(aspirantes, "DEL_EXAMEN", DEL_EXAMEN._replace(previo=LUNES - timedelta(weeks=8)))
    monkeypatch.setattr(aspirantes, "con_que", lambda: {"huella": "abc"})
    monkeypatch.setattr(aspirantes, "PROCESOS", 1)
    monkeypatch.setattr(aspirantes, "codigo", lambda: "abc123")
    for grupo, archivo in ARCHIVOS.items():
        _guarda(tmp_path / archivo, _filas(grupo))
    return tmp_path


def _con_causas(carpeta, monkeypatch):
    for a in aspirantes.DE_CAUSAS:
        if a not in ARCHIVOS.values():
            _guarda(carpeta / a, [])
    sale = [("causa.diesel", "lima-mayor", LUNES, 1.0, LUNES + UN_DIA)]  # la semana que empieza: no es un precio de esa semana
    monkeypatch.setattr(rivales, "filas", lambda d: [*(tuple(x) for g in ARCHIVOS for x in _filas(g)), *sale])


def _quienes(sello):
    return {(r["grupo"], r["regla"]) for r in sello["respuestas"]}


def _sella(carpeta):
    return aspirantes.sella(carpeta, LUNES, AHORA, "abc123")


DE_TONELADAS = {("ingreso", "arima+propio"), ("ingreso", f"{P}+propio")}
DE_PRECIO = {("precio-mayor", "ultimo-dia+corrige"), ("precio-mayor", f"{P}+corrige")}


def test_cada_aspirante_queda_al_lado_de_la_regla_a_la_que_tiene_que_ganarle(carpeta, monkeypatch):
    _con_causas(carpeta, monkeypatch)
    s = _sella(carpeta)
    assert _quienes(s) == DE_TONELADAS | DE_PRECIO | {("precio-mayor", f"{PIC}+corrige")} and s["calla"] == {}
    medio = {r["regla"]: r["semanas"][0][3] for r in s["respuestas"]}
    assert medio == {"arima+propio": 90, f"{P}+propio": 100, "ultimo-dia+corrige": 91, f"{P}+corrige": 100, f"{PIC}+corrige": 110}
    assert {*s["datos"]} == {a for a in (*ARCHIVOS.values(), *aspirantes.DE_CAUSAS) if a.endswith(".gz")}


def _no_se_llama(vista, p):
    raise AssertionError("se corrió un modelo al que le faltan sus archivos")


def test_sin_las_causas_calla_solo_el_que_las_mira_y_no_se_corre(carpeta, modelos):
    modelos[PIC] = _no_se_llama
    s = _sella(carpeta)
    assert _quienes(s) == DE_TONELADAS | DE_PRECIO and {*s["datos"]} == {*ARCHIVOS.values()}
    assert {*s["calla"]} == {f"precio-mayor:{PIC}+corrige"} and "via-provias.csv.gz" in s["calla"][f"precio-mayor:{PIC}+corrige"]


def test_el_que_no_responde_ese_lunes_no_se_sella_con_la_cifra_de_la_regla(carpeta, modelos):
    modelos[P] = _calla
    with pytest.raises(DatosNoSirven, match="ningún aspirante"):
        _sella(carpeta)
    modelos[P] = lambda vista, p: _dice(100)(vista, p) if vista.origen < LUNES or "ingreso" in p.objetivos[0][0] else _calla(vista, p)
    s = _sella(carpeta)
    assert _quienes(s) == DE_TONELADAS | {("precio-mayor", "ultimo-dia+corrige")} and s["calla"][f"precio-mayor:{P}+corrige"] == "DatosNoSirven: hoy no"


def test_haber_callado_un_lunes_de_antes_no_le_quita_el_de_hoy(carpeta, modelos):
    modelos[P] = lambda vista, p: _calla(vista, p) if vista.origen == LUNES - timedelta(weeks=3) else _dice(100)(vista, p)
    assert _quienes(_sella(carpeta)) == DE_TONELADAS | DE_PRECIO


def test_sin_la_regla_simple_no_hay_con_quien_comparar(carpeta, modelos):
    modelos["arima"] = lambda vista, p: _dice(90)(vista, p) if vista.origen < LUNES else _calla(vista, p)
    with pytest.raises(DatosNoSirven, match="arima no responde"):
        _sella(carpeta)


def test_el_ancho_aprende_desde_el_mismo_lunes_que_en_el_examen(carpeta, modelos, monkeypatch):
    vistos = []
    modelos["arima"] = lambda vista, p: vistos.append(vista.origen) or _dice(90)(vista, p)
    _sella(carpeta)
    assert min(vistos) == aspirantes.DEL_EXAMEN.previo and max(vistos) == LUNES and len(vistos) == 9


def test_con_un_dia_de_esa_semana_se_niega(carpeta):
    _guarda(carpeta / ARCHIVOS["ingreso"], _filas("ingreso", LUNES + UN_DIA))
    with pytest.raises(DatosNoSirven, match="ya traen el 2027-01-04"):
        _sella(carpeta)


def test_correrlo_dos_veces_no_cambia_nada_y_uno_tocado_no_vale(carpeta, tmp_path, modelos):
    rama = tmp_path / "rama"
    assert aspirantes.deja(carpeta, rama, LUNES, AHORA) is False
    ruta = rama / "sellos-aspirantes" / "2027-01-04.json"
    antes = ruta.read_bytes()
    modelos[P] = _dice(500)
    assert aspirantes.deja(carpeta, rama, LUNES, AHORA) is True and ruta.read_bytes() == antes
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("2027-01-04T11", "2027-01-04T10"), encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="su huella no corresponde"):
        aspirantes.deja(carpeta, rama, LUNES, AHORA)


def test_con_otros_pesos_se_niega(monkeypatch, tmp_path):
    """La huella de los de verdad está escrita en el código, y un archivo que no la tenga no es el modelo que se examinó."""
    (tmp_path / "model.safetensors").write_bytes(b"otros")
    monkeypatch.setattr(aspirantes, "_baja_pesos", lambda: tmp_path / "model.safetensors")
    with pytest.raises(DatosNoSirven, match="tienen la huella 5fb51880"):
        aspirantes.con_que()


def _rama(carpeta, rama):
    for grupo, archivo in ARCHIVOS.items():
        destino = rama / "historia" / archivo.removesuffix(".csv.gz")
        destino.mkdir(parents=True)
        for anio in (2025, 2026, 2027):
            with open(destino / f"{anio}.csv", "w", encoding="utf-8", newline="") as f:
                csv.writer(f, lineterminator="\n").writerows([COLUMNAS, *(x for x in _filas(grupo) if x[2].year == anio)])
    return rama


@pytest.mark.parametrize("ahora", [AHORA, datetime(2027, 1, 6, 1, tzinfo=timezone.utc)], ids=["lunes", "martes de noche en Lima"])
def test_con_la_historia_que_guardo_la_ronda_sella_este_lunes(carpeta, tmp_path, ahora):
    rama = _rama(carpeta, tmp_path / "rama")
    assert cadenas_aspirantes.main(["--rama", str(rama)], ahora) == 0
    s = json.loads((rama / "sellos-aspirantes" / "2027-01-04.json").read_text(encoding="utf-8"))
    assert _quienes(s) == DE_TONELADAS | DE_PRECIO


@pytest.mark.parametrize("ahora, lunes", [(AHORA, LUNES), (datetime(2027, 1, 4, 3, tzinfo=timezone.utc), date(2026, 12, 28)), (datetime(2027, 1, 11, 4, tzinfo=timezone.utc), LUNES)])
def test_el_lunes_es_el_de_lima_y_no_el_de_la_maquina(ahora, lunes):
    """A las diez de la noche del domingo, en la máquina que corre ya es lunes."""
    assert cadenas_aspirantes.este_lunes(ahora) == lunes


def test_el_miercoles_o_sin_historia_no_sella_y_dice_por_que(carpeta, tmp_path, capsys):
    rama = _rama(carpeta, tmp_path / "rama")
    assert cadenas_aspirantes.main(["--rama", str(rama)], AHORA + 2 * UN_DIA) == 1 and "solo se sella ese lunes o el martes" in capsys.readouterr().out
    assert cadenas_aspirantes.main(["--rama", str(tmp_path / "otra")], AHORA) == 1 and "no trae la historia de siea-ingreso" in capsys.readouterr().out.replace("siea-precio-lima, ", "")
    assert not (rama / "sellos-aspirantes").exists()
