"""El sello de cada lunes: qué guarda, cuándo se niega y que después no se pueda cambiar sin que se note. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import pronostico_sello as s  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402

LUNES, UN_DIA = date(2027, 1, 4), timedelta(days=1)
#: La una de la madrugada del lunes en Lima.
AHORA = datetime(2027, 1, 4, 6, tzinfo=timezone.utc)


def _camina(k: int, hasta: date) -> list[tuple]:
    """Un valor por día desde 2019, sin azar: el mismo en cualquier máquina."""
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((hasta - date(2018, 12, 31)).days + 1)]
    return list(zip(dias, np.exp(np.cumsum([0.03 * np.sin(k * n * n) for n in range(len(dias))]))))


def _escribe(carpeta, hasta: date, menos: str = "") -> None:
    """Precios de lunes a sábado y toneladas de todos los días, hasta ``hasta``. ``menos`` deja de informar dos semanas antes."""
    precio, ingreso = [], []
    for k, a in enumerate(documento.ALIMENTOS, start=1):
        suyos = _camina(k, hasta - 15 * UN_DIA if a == menos else hasta)
        precio += [[f"precio-mayor.{a}", "lima-mayor", x, f"{v:.5f}", x + UN_DIA] for x, v in suyos if x.weekday() < 6]
        ingreso += [[f"ingreso.{a}", "lima-mayor", x, f"{100 * v:.2f}", x + 2 * UN_DIA] for x, v in suyos]
    for nombre, filas in (("siea-precio-lima.csv.gz", precio), ("siea-ingreso.csv.gz", ingreso)):
        with gzip.open(carpeta / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


@pytest.fixture(scope="module")
def sellado(tmp_path_factory):
    d = tmp_path_factory.mktemp("siea")
    _escribe(d, date(2027, 1, 3))
    return d, *s.sella(d, LUNES, AHORA, "abc123")


def test_guarda_lo_que_respondio_cada_regla_en_cada_alimento_publicada_o_no(sellado):
    _, sello, listos = sellado
    reglas = ["ultimo-dia+corrige"] * 5 + ["reciente+corrige"] * 5 + ["arima"] * 5
    assert [r["regla"] for r in sello["respuestas"]] == reglas
    assert [r["serie"].split(".")[1] for r in sello["respuestas"]] == list(documento.ALIMENTOS) * 3
    assert sello["publicados"] == {p["nodo"]: p["modelo"] if p["publicable"] else None for p in listos} and len(listos) == 10


def test_dice_de_que_dia_y_de_que_precio_parte(sellado):
    _, sello, _ = sellado
    dia, sabado = _camina(1, date(2027, 1, 2))[-1]
    papa = sello["respuestas"][0]
    assert papa["parteDe"] == {"fecha": str(dia), "valor": pytest.approx(sabado, rel=1e-4)}
    assert [len(x) for x in papa["semanas"]] == [7] * 4 and papa["semanas"] == [sorted(x) for x in papa["semanas"]]
    assert papa["semanas"][0][3] == papa["parteDe"]["valor"] and papa["niveles"][3] == 0.5
    assert (sello["lunes"], sello["hecho"], sello["commit"]) == ("2027-01-04", "2027-01-04T06:00:00Z", "abc123")


def test_lo_sellado_de_la_regla_publicada_es_lo_que_sale_en_la_pantalla(sellado):
    _, sello, listos = sellado
    suyo = {(r["regla"], r["serie"].split(".")[1]): r["semanas"] for r in sello["respuestas"] if r["serie"].startswith("precio")}
    for p in (p for p in listos if p["nodo"].startswith("precio")):
        assert [x["p90"] for x in p["semanas"]] == pytest.approx([x[5] for x in suyo[p["modelo"], p["nodo"].split("-")[1]]], abs=0.0051)


def test_un_sello_tocado_se_nota(sellado):
    _, sello, _ = sellado
    assert s.intacto(json.loads(json.dumps(sello)))
    otro = json.loads(json.dumps(sello))
    otro["respuestas"][3]["semanas"][0][0] += 0.01
    assert not s.intacto(otro) and not s.intacto({k: v for k, v in sello.items() if k != "huella"})


def test_la_huella_de_los_datos_no_depende_de_como_se_comprimio(sellado, tmp_path):
    carpeta, sello, _ = sellado
    dice = gzip.decompress((carpeta / "siea-ingreso.csv.gz").read_bytes())
    (tmp_path / "igual.gz").write_bytes(gzip.compress(dice, compresslevel=1, mtime=5))
    (tmp_path / "otro.gz").write_bytes(gzip.compress(dice.replace(b"100", b"101", 1)))
    assert s._de_datos(tmp_path / "igual.gz") == sello["datos"]["siea-ingreso.csv.gz"] != s._de_datos(tmp_path / "otro.gz")


@pytest.mark.parametrize("ahora, hasta, menos, motivo", [
    (AHORA - timedelta(hours=2), date(2027, 1, 3), "", "en Lima es 2027-01-03 y se pide sellar el 2027-01-04"),  # en Londres ya es lunes
    (AHORA + timedelta(hours=23), date(2027, 1, 3), "", "en Lima es 2027-01-05"),
    (AHORA, date(2027, 1, 4), "", "los datos ya traen el 2027-01-04"),
    (AHORA, date(2027, 1, 3), "tomate", "precio-mayor.tomate es del 2026-12-19: la fuente viene atrasada"),
])
def test_se_niega_y_dice_por_que(tmp_path, ahora, hasta, menos, motivo):
    _escribe(tmp_path, hasta, menos)
    with pytest.raises(DatosNoSirven, match=motivo):
        s.sella(tmp_path, LUNES, ahora, "abc123")


def test_hasta_el_ultimo_minuto_del_lunes_en_lima_vale(sellado):
    from enso.cadenas.pronostico_panel import Uso
    t = s.tabla(sellado[0], "precio-mayor", Uso.PUBLICAR)
    assert s.a_tiempo(LUNES, AHORA + timedelta(hours=22, minutes=59), t) is None


def test_un_sello_no_se_vuelve_a_escribir(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(s, "codigo", lambda: "abc123")
    monkeypatch.setattr(s, "sella", lambda *_: ({"respuestas": [], "huella": "nueva"}, []))
    orden = [str(tmp_path), str(tmp_path / "sellos"), str(tmp_path / "salida.json"), "2027-01-04"]
    assert s.main(orden) == 0
    ruta = tmp_path / "sellos" / "2027-01-04.json"
    ruta.write_text("el primero", encoding="utf-8")
    assert s.main(orden) == 1 and ruta.read_text(encoding="utf-8") == "el primero"
    assert "ya está sellado" in capsys.readouterr().out


def test_con_el_codigo_cambiado_no_sella(tmp_path, monkeypatch):
    import subprocess
    def git(*orden):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *orden], cwd=tmp_path, check=True, capture_output=True)
    git("init")
    (tmp_path / "regla.py").write_text("PASO = 0.10", encoding="utf-8")
    git("add", "."), git("-c", "commit.gpgsign=false", "commit", "-m", "x")
    monkeypatch.setattr(s, "AQUI", tmp_path)
    assert len(s.codigo()) == 40
    (tmp_path / "regla.py").write_text("PASO = 0.11", encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="cambios sin guardar en el código: .*regla.py"):
        s.codigo()
