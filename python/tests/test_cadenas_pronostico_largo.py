"""Las toneladas desde 2012: qué días valen, con qué nombre entran y qué feriados tuvieron. Los feriados, contra el calendario y contra el archivo que trae cada uno con su norma."""

from __future__ import annotations

import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_largo as largo  # noqa: E402
from enso.cadenas import pronostico_rivales as rivales  # noqa: E402
from enso.cadenas.datos_feriados import feriados  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, lunes_de  # noqa: E402
from enso.cadenas.pronostico_rasgos import feriados_de  # noqa: E402

UN_DIA = timedelta(days=1)


def _escribe(ruta, serie_desde_hasta_valor):
    with gzip.open(ruta, "wt", encoding="utf-8") as f:
        f.write("serie,lugar,fecha,valor,publicado\n")
        for serie, desde, hasta, valor in serie_desde_hasta_valor:
            f.writelines(f"{serie},lima-mayor,{d},{valor},{d + UN_DIA}\n" for d in (desde + n * UN_DIA for n in range((hasta - desde).days + 1)))


@pytest.fixture
def carpeta(tmp_path):
    _escribe(tmp_path / "siea-ingreso.csv.gz", [(f"ingreso.{a}", date(2019, 1, 1), date(2019, 1, 20), 20) for a in ("papa", "maracuya", "quinua")])
    _escribe(tmp_path / largo.ARCHIVO, [
        ("emmsa-ingreso.papa", date(2012, 10, 20), date(2012, 11, 4), 7), ("emmsa-ingreso.papa", date(2018, 12, 17), date(2018, 12, 31), 10),
        ("emmsa-ingreso.papa.yungay", date(2018, 12, 17), date(2018, 12, 31), 4), ("emmsa-precio.papa.yungay", date(2018, 12, 17), date(2018, 12, 31), 1),
        ("emmsa-ingreso.maracuya", date(2018, 12, 17), date(2018, 12, 31), 3), ("emmsa-ingreso.brocoli", date(2018, 12, 17), date(2018, 12, 31), 5)])
    return tmp_path


def test_las_dos_fuentes_hacen_una_sola_serie(carpeta):
    """La semana del 31 de diciembre de 2018 tiene un día de una y seis de la otra. Antes del 29 de octubre de 2012 era otro mercado."""
    v = rivales.tabla_larga(carpeta).vista(date(2019, 1, 21))
    assert (v.claves, lunes_de(v.primera)) == ([(f"ingreso.{a}", "lima-mayor") for a in ("maracuya", "papa", "quinua")], date(2012, 10, 29))
    papa = np.nan_to_num(v.dias("ingreso.papa", "lima-mayor"))
    assert papa[[0, 1, -6, -5, -4, -3]].tolist() == [[7] * 7, [0] * 7, [0] * 7, [10] * 7, [10] * 7, [10] + [20] * 6]


def test_lo_que_no_cuenta_igual_no_se_pega(carpeta):
    """El SIEA cuenta también la maracuyá del mercado de frutas. Del 20 de enero, domingo, todavía no se sabe."""
    maracuya = rivales.tabla_larga(carpeta).vista(date(2019, 1, 21)).dias("ingreso.maracuya", "lima-mayor")
    assert np.isfinite(maracuya).sum() == 19 and np.isnan(maracuya[-3, 0])


def test_sin_el_archivo_de_antes_se_detiene(carpeta):
    (carpeta / largo.ARCHIVO).unlink()
    with pytest.raises(FileNotFoundError, match="emmsa"):
        rivales.tabla_larga(carpeta)
    _escribe(carpeta / largo.ARCHIVO, [("emmsa-ingreso.papa.yungay", date(2018, 12, 17), date(2018, 12, 31), 4)])
    with pytest.raises(DatosNoSirven, match="no trae emmsa-ingreso.papa"):
        largo.toneladas(carpeta, {"ingreso.papa"})


def test_los_viernes_santos_y_los_doce_de_cada_anio():
    de = {a: largo.de_ley(date(a, 1, 1), date(a, 12, 31)) for a in range(2012, 2019)}
    assert {len(d) for d in de.values()} == {12}
    assert {date(2012, 4, 6), date(2013, 3, 29), date(2014, 4, 18), date(2015, 4, 3), date(2016, 3, 25), date(2017, 4, 14), date(2018, 3, 30)} <= set().union(*de.values())
    assert {date(2016, 3, 24), date(2016, 7, 28), date(2016, 7, 29), date(2016, 12, 8)} <= de[2016] and largo.de_ley(date(2019, 1, 1), date(2019, 12, 31)) == set()


def test_la_cuenta_de_la_ley_da_los_mismos_dias_que_el_archivo_con_sus_normas(monkeypatch):
    """De 2019 a 2021 la ley todavía era la misma."""
    desde, hasta = date(2019, 1, 1), date(2021, 12, 31)
    monkeypatch.setattr(largo, "CON_ARCHIVO", date(2022, 1, 1))
    assert largo.de_ley(desde, hasta) == {f.fecha for f in feriados(desde, hasta) if f.tipo == "feriado"}


def test_donde_se_juntan_la_ley_y_el_archivo_cada_feriado_cuenta_una_vez():
    """De la semana del 24 de diciembre de 2018 a la del 7 de enero de 2019, y la de Fiestas Patrias de 2018, que cayeron sábado y domingo."""
    assert feriados_de(date(2018, 12, 24), 3).tolist() == [[1, 1], [1, 1], [0, 0]]
    assert feriados_de(date(2018, 7, 23), 1).tolist() == [[2, 0]]
    assert feriados_de(date(2012, 10, 29), 1).tolist() == [[1, 0]]


def test_solo_los_largos_ven_lo_de_antes_y_solo_en_las_toneladas(tmp_path, monkeypatch):
    vistos = []
    monkeypatch.setattr(rivales, "tabla", lambda _: "de 2019")
    monkeypatch.setattr(rivales, "tabla_larga", lambda _: "de 2012")
    monkeypatch.setattr(banco, "repite", lambda t, m, *_: vistos.append((t, *m)))
    monkeypatch.setattr(rivales, "guarda", lambda *_: None)
    rivales.corre(tmp_path, tmp_path, "ingreso", ["lineal-P", "lineal-largo", "arima-largo", "arima"])
    assert vistos == [("de 2019", "lineal-P"), ("de 2012", "lineal-largo"), ("de 2012", "arima-largo"), ("de 2019", "arima")]
    assert set(rivales.modelos("ingreso")) - set(rivales.modelos("precio-mayor")) == {"lineal-largo", "arboles-largo", "arima-largo"}
