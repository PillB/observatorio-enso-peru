"""Lo que se baja una vez al año para el dengue: los libros del Observatorio del CDC, el cierre del año que terminó y el censo.

``tools.dengue_fuentes``. Cada prueba dice qué cambio del código la hace fallar.
"""

from __future__ import annotations

import io
import json
import zipfile
from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace
from xml.etree.ElementTree import ParseError

import pytest

from enso.tablero import den_archivo, den_modelo as dm
from enso.tablero.ext_base import FuenteCaida
from tools import dengue_fuentes as df

ACTUALIZADO = '<small>Actualización: </small>\n <div id="f" class="shiny-text-output"> 16-01-2027 </div>'


# --- El Observatorio y el cierre del año ---------------------------------------------------------------------------------------

def test_la_fecha_del_observatorio_sale_de_su_pagina():
    """Falla si se toma la fecha de hoy: una semana a medias quedaría como cerrada."""
    assert df.fecha_de(ACTUALIZADO) == date(2027, 1, 16)
    with pytest.raises(FuenteCaida, match="cuándo se actualizó"):
        df.fecha_de(ACTUALIZADO.replace("Actualización", "Versión"))


def test_un_libro_se_lee_por_el_nombre_de_sus_columnas(tmp_path):
    """Falla si se confía en el orden de las columnas, o si una que ya no está se lee como vacía."""
    openpyxl = pytest.importorskip("openpyxl")
    w = openpyxl.Workbook()
    w.active.title = "Distrito"
    for fila in (("Casos", "UBIGEO", "Otra", " Semana", "Ano"), (7, 200101, "x", 3, 2026)):
        w.active.append(fila)
    w.save(tmp_path / "PIURA_TOTAL.xlsx")
    assert df.libro(tmp_path / "PIURA_TOTAL.xlsx", ("UBIGEO", "Ano", "Semana", "Casos")) == [(200101, 2026, 3, 7)]
    with pytest.raises(FuenteCaida, match="PIURA_TOTAL.xlsx.*ya no trae tmean_clima"):
        df.libro(tmp_path / "PIURA_TOTAL.xlsx", ("UBIGEO", "tmean_clima"))
    w.active.delete_rows(1, 2)
    w.save(tmp_path / "PUNO_TOTAL.xlsx")
    with pytest.raises(FuenteCaida, match="PUNO_TOTAL.xlsx.*ya no trae UBIGEO, Casos"):
        df.libro(tmp_path / "PUNO_TOTAL.xlsx", ("UBIGEO", "Casos"))


def test_un_libro_que_llego_cortado_no_cuenta_como_libro():
    """Falla si basta con que empiece como un archivo de Excel: se guardaría la nota y esa edición, que está bien, no se pediría más."""
    caja = io.BytesIO()
    with zipfile.ZipFile(caja, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/workbook.xml", "<workbook/>" * 500)
    bien = caja.getvalue()
    datos = 30 + len("xl/workbook.xml")  # donde empieza lo comprimido
    roto = bien[:datos] + bytes([bien[datos] ^ 0xFF]) + bien[datos + 1:]
    sesion = object.__new__(df.Observatorio)
    sesion._llega = lambda: None
    for contenido, llega in ((bien, True), (bien[:-30], False)):
        sesion.fetcher = SimpleNamespace(client=SimpleNamespace(get=lambda *_, contenido=contenido, **__: SimpleNamespace(content=contenido, status_code=200)))
        with nullcontext() if llega else pytest.raises(FuenteCaida, match="HTTP 200 y no llegó un libro de Excel entero"):
            assert sesion._escucha_mientras("https://ejemplo.invalid") == bien
    assert [df.entero(x) for x in (bien, bien[:-30], roto, b"PK", b"<html>")] == [True, False, False, False, False]


@pytest.fixture
def tres(monkeypatch):
    """Un país de tres distritos."""
    monkeypatch.setattr(df, "distritos", lambda: dm.distritos()[:3])
    return [d.codigo for d in dm.distritos()[:3]]


def test_un_hueco_en_los_libros_no_es_un_cero(tres):
    """Falla si una casilla vacía o un distrito que falta pasan por «sin casos»."""
    filas = [(int(c), 2026, s, 40) for c in tres for s in range(1, 53)]
    casos = df.por_semana([*filas, (int(tres[0]), 2025, 1, 999)], 2026)
    assert casos == {c: [40] * 52 for c in tres}  # con su cero delante: 010101
    for malas, dice in ((filas[1:], "1 distritos con huecos y 0"), (filas[52:], "0 distritos con huecos y 1"), ([*filas[1:], (int(tres[0]), 2026, 1, None)], "1 distritos con huecos")):
        with pytest.raises(FuenteCaida, match=dice):
            df.por_semana(malas, 2026)


class Baja:
    """El Observatorio de mentira: anota si se le pidieron los libros y deja uno con las 52 semanas de los tres distritos."""

    def __init__(self, codigos, monkeypatch, fecha=date(2027, 1, 20)):
        self.fecha, self.pedidos, self.casos = fecha, 0, 40
        monkeypatch.setattr(df, "libro", lambda _ruta, _col: [(c, 2026, s, self.casos) for c in codigos for s in range(1, 53)])

    def __call__(self, carpeta, desde, hasta, sirve):
        assert (desde, hasta) == (2026, 2026)
        if not sirve(self.fecha):
            return None
        self.pedidos += 1
        (carpeta / "PIURA_TOTAL.xlsx").touch()
        return self.fecha


def _archivo(carpeta, corte: str, semanas: int, codigos) -> None:
    den_archivo.escribe(carpeta / "casos/2026.json", {"corte": corte, "semanas": semanas, "casos": {c: [40] * semanas for c in codigos},
                                                      "pais": [40 * len(codigos)] * semanas})


@pytest.mark.parametrize("hoy, corte, semanas, pide, dice", [
    (date(2027, 1, 15), "2026-12-31", 51, 0, "se cierra desde el 2027-01-16"),
    (date(2027, 1, 21), "2026-12-31", 51, 1, "2026 guardado con el Observatorio del 2027-01-20: 6240 casos"),
    (date(2027, 1, 21), "2027-01-20", 52, 0, "ya está cerrado"),
    (date(2027, 1, 21), "2027-01-20", 51, 0, "no es más nuevo que lo ya visto (2027-01-20)"),
    (date(2027, 1, 5), "2026-12-31", 50, 0, "se cierra desde el 2027-01-16"),
    (date(2027, 1, 5), "2026-12-24", 49, 1, "2026 guardado"),
    (date(2027, 1, 13), "2026-12-22", 50, 1, "2026 guardado"),  # la 50 había terminado hacía tres días: el modelo no la usa
    (date(2027, 1, 13), "2026-12-23", 50, 0, "se cierra desde el 2027-01-16"),
    (date(2027, 7, 3), "2026-12-31", 51, 1, "2026 guardado"),
    (date(2027, 7, 4), "2026-12-31", 51, 0, "ya no se necesita"),
    (date(2027, 1, 5), None, 0, 1, "2026 guardado")])
def test_el_anio_se_cierra_solo_cuando_falta_y_ya_se_puede(tres, tmp_path, monkeypatch, hoy, corte, semanas, pide, dice):
    """Sin archivo, o si le faltan más de dos semanas, se baja en cuanto empieza el año: sin él no hay lista. Falla si se piden 25
    libros cada día sin necesidad, si se cierra antes de que terminen de llegar los casos o si se deja de intentar antes de julio."""
    if corte:
        _archivo(tmp_path, corte, semanas, tres)
    baja = Baja(tres, monkeypatch)
    assert dice in df.cierre(tmp_path, hoy, baja) and baja.pedidos == pide
    if pide:
        d = json.loads((tmp_path / "casos/2026.json").read_text())
        assert d["corte"] == "2027-01-20" and d["semanas"] == 52 and not den_archivo.sin_cerrar(tmp_path, 2026)


def test_un_observatorio_que_no_sirve_no_se_baja_otra_vez_hasta_que_cambie(tres, tmp_path, monkeypatch):
    """Son 25 libros de un servidor lento y dos corridas al día. Falla si el mismo Observatorio rechazado se pide de nuevo, si uno
    más nuevo ya no se mira o si la nota queda después de cerrar el año."""
    _archivo(tmp_path, "2026-12-31", 51, tres)
    baja, hoy, nota = Baja(tres, monkeypatch), date(2027, 1, 21), tmp_path / "cierre-rechazado.json"
    baja.casos = 400  # diez veces lo que decía el archivo
    with pytest.raises(den_archivo.Rechazada):
        df.cierre(tmp_path, hoy, baja)
    assert json.loads(nota.read_text())["fecha"] == "2027-01-20" and "el archivo tenía" in json.loads(nota.read_text())["motivo"]
    assert "no es más nuevo que lo ya visto (2027-01-20)" in df.cierre(tmp_path, hoy, baja) and baja.pedidos == 1
    baja.fecha, baja.casos = date(2027, 1, 22), 40
    assert "2026 guardado" in df.cierre(tmp_path, date(2027, 1, 23), baja) and baja.pedidos == 2 and not nota.exists()


def test_si_el_errado_es_el_archivo_se_acepta_al_observatorio_a_mano(tres, tmp_path, monkeypatch):
    """Lo que dice docs/operaciones.md en ``den-anio-sin-cerrar``. Falla si después de borrar los dos archivos el año sigue sin poder cerrarse."""
    _archivo(tmp_path, "2026-12-31", 51, tres)
    baja, hoy = Baja(tres, monkeypatch), date(2027, 1, 21)
    baja.casos = 400
    with pytest.raises(den_archivo.Rechazada):
        df.cierre(tmp_path, hoy, baja)
    for borra in ("casos/2026.json", "cierre-rechazado.json"):
        (tmp_path / borra).unlink()
    assert "2026 guardado" in df.cierre(tmp_path, hoy, baja) and not den_archivo.sin_cerrar(tmp_path, 2026)


ORDEN = "HTTP 500\n::set-output name=x::1\r\n  ##[stop-commands]zz"


def test_lo_que_diga_la_fuente_no_da_ordenes_a_la_corrida(tmp_path, monkeypatch, capsys):
    """Falla si un texto de fuera llega como vino al registro de Actions, al cerrar el año o al bajar un libro: ahí un renglón que empieza
    con «::», o un «##[» en cualquier parte, es una orden."""
    def cae(*_):
        raise FuenteCaida(ORDEN)
    monkeypatch.setattr(df, "cierre", cae)
    df.main(["cierre", "--archivo", str(tmp_path)])
    monkeypatch.setattr(df, "Observatorio", cae)
    monkeypatch.setattr(df, "Fetcher", lambda **_: SimpleNamespace(get=lambda *_, **__: SimpleNamespace(text=ACTUALIZADO)))
    monkeypatch.setattr(df.time, "sleep", lambda _: None)
    with pytest.raises(FuenteCaida, match="12 fallas"):
        df.observatorio(tmp_path, 2026, 2026)
    c = capsys.readouterr()
    dicho = [x for x in (c.out + c.err).splitlines() if x]
    assert len(dicho) == 13 and all("HTTP 500 ::set-output name=x::1" in x and "##[" not in x for x in dicho)
    assert [x for x in dicho if x.startswith("::")] == ["::error::den-cierre-caido: FuenteCaida: HTTP 500 ::set-output name=x::1 ## [stop-commands]zz"]


@pytest.mark.parametrize("error", [KeyError("Worksheet Distrito does not exist."), ParseError("no element found"),
                                   RuntimeError("generator raised StopIteration")])
def test_un_libro_que_cambio_de_forma_tampoco_se_baja_dos_veces(tres, tmp_path, monkeypatch, error):
    """Falla si el tropiezo sale como un error del programa: no quedaría la nota, y los 25 libros se pedirían dos veces al día."""
    def roto(*_):
        raise error
    baja, hoy = Baja(tres, monkeypatch), date(2027, 1, 21)
    monkeypatch.setattr(df, "libro", roto)
    with pytest.raises(FuenteCaida, match=f"los libros de 2026 no tienen la forma esperada .{type(error).__name__}"):
        df.cierre(tmp_path, hoy, baja)
    assert "no es más nuevo" in df.cierre(tmp_path, hoy, baja) and baja.pedidos == 1


def test_si_falta_openpyxl_no_se_culpa_a_los_libros(tres, tmp_path, monkeypatch):
    """Falla si queda la nota: después de instalarlo, esa edición ya no se pediría."""
    def falta(*_):
        raise ModuleNotFoundError("No module named 'openpyxl'")
    baja, hoy = Baja(tres, monkeypatch), date(2027, 1, 21)
    monkeypatch.setattr(df, "libro", falta)
    with pytest.raises(ModuleNotFoundError):
        df.cierre(tmp_path, hoy, baja)
    assert not (tmp_path / "cierre-rechazado.json").exists()


def test_si_el_observatorio_no_responde_el_cierre_sale_con_su_codigo(tmp_path, monkeypatch, capsys):
    """Falla si la caída sale con 0 o con otro nombre: el flujo sigue, pero en el registro tiene que verse por qué."""
    def cae(*_):
        raise FuenteCaida("12 fallas: faltan PIURA, PUNO")
    monkeypatch.setattr(df, "cierre", cae)
    assert df.main(["cierre", "--archivo", str(tmp_path)]) == 2
    assert capsys.readouterr().err.startswith("::error::den-cierre-caido: FuenteCaida: 12 fallas: faltan PIURA")


# --- El censo ---------------------------------------------------------------------------------------------------------------

def _tabla_inei(filas, total):
    celdas = "".join(f"<tr><td></td>{''.join(f'<td>{c}</td>' for c in f)}<td></td></tr>" for f in filas)
    return f"<table><tr><td></td><td>C&oacute;digo</td><td>Distrito:</td><td>S&iacute;</td><td>No</td><td></td></tr>{celdas}" \
           f"<tr><td></td><td>TOTAL</td><td></td>{''.join(f'<td>{c}</td>' for c in total)}<td></td></tr></table>"


def test_la_tabla_del_censo_tiene_que_sumar_su_total():
    filas = [("270101", "Lima", "1&nbsp;200", "3"), ("260201", "Barranca", "10", "-")]
    assert df.lee_tabla(_tabla_inei(filas, ("1 210", "3"))) == {"270101": {"Sí": 1200, "No": 3}, "260201": {"Sí": 10, "No": 0}}
    with pytest.raises(FuenteCaida, match="«No».*no suman"):
        df.lee_tabla(_tabla_inei(filas, ("1 210", "4")))


def test_los_codigos_de_lima_del_censo_vuelven_a_los_de_siempre():
    """El censo 2025 usa 27 para la provincia de Lima y 26 para el resto. Falla si Barranca se confunde con un distrito de Lima."""
    assert [df.codigo_inei(c) for c in ("270132", "260201", "200101")] == ["150132", "150201", "200101"]
    assert dm.al_codigo_de_la_serie("120307") == "120302"


def test_las_viviendas_que_guardan_agua_no_se_cuentan_dos_veces():
    """Sin red ni pilón (10), con cisterna (20), con red pero no todos los días (10) o seis horas o menos (5), de 100. El pilón que da agua a diario no suma."""
    agua = {"Red pública": 60, "Pilón o pileta de uso público": 10, "Camión - cisterna u otro similar": 20, "Río": 10}
    horas = {f"{h} hora{'s' * (h > 1)}": int(h in (6, 7)) * 5 for h in range(1, 25)}
    d = {"agua": agua, "diario": {"No tiene servicio de agua todos los días de la semana": 10}, "horas": horas, "area": {"Urbana": 300, "Rural": 40}}
    r = df.resume({k: {"200101": v} for k, v in d.items()})["200101"]
    assert r == {"poblacion": 340, "viviendas": 100, "sinRed": 10.0, "cisterna": 20.0, "noDiario": 10.0, "pocasHoras": 5.0, "guarda": 45.0,
                 "pilon": 10.0}
