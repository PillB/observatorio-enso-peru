"""La papa que se cosecha cada mes, del boletín del MIDAGRI, y qué dice de la cifra de los estudios. La página y los Excel son de mentira; las cifras de la última parte, las del repositorio."""

from __future__ import annotations

import csv
import io
import re
import zipfile
from datetime import date

import pytest

pytest.importorskip("numpy")
openpyxl = pytest.importorskip("openpyxl")

from enso.cadenas import cultivos_cosecha as c  # noqa: E402
from enso.cadenas import cultivos_diario as diario  # noqa: E402
from enso.cadenas import cultivos_limites as limites  # noqa: E402
from enso.cadenas import cultivos_rinde as r  # noqa: E402
from enso.cadenas.refresco import Clave, Dato, FuenteCambio, lee  # noqa: E402

HOY = date(2027, 3, 5)
CDN = "https://cdn.www.gob.pe/uploads/document/file"
REGIONES = {"Ica": "11", "Lima": "15", "Lima Metropolitana": "1501", "Arequipa": "04", "Junín": "12"}
TITULOS = {"cosecha": "C.16 PERÚ: SUPERFICIE COSECHADA DE PRINCIPALES CULTIVOS TRANSITORIOS POR REGIÓN", "produccion": "C.18 PERÚ: PRODUCCIÓN DE PRINCIPALES CULTIVOS POR REGIÓN",
           "siembra": "C.13 PERÚ: SUPERFICIE SEMBRADA DE PRINCIPALES CULTIVOS TRANSITORIOS, POR REGIÓN"}


def _zip(acumulado, nombre="1.- AGRÍCOLA - OCTUBRE 2026.xlsx"):
    """``acumulado``: variable → región → (un año antes, ahora). Seis libros, como el de verdad; el bueno no es el primero."""
    libro = openpyxl.Workbook()
    for variable, titulo in TITULOS.items():
        hoja = libro.create_sheet(variable)
        for fila in ([titulo], [None], ["Región", "Año", "Papa"]):
            hoja.append(fila)
        for region, (antes, ahora) in acumulado.get(variable, {}).items():
            hoja.append([region, "2025p", antes])
            hoja.append([None, "2026p", ahora])
    dentro, fuera = io.BytesIO(), io.BytesIO()
    libro.save(dentro)
    with zipfile.ZipFile(fuera, "w") as z:
        z.writestr("3.- AGROINDUSTRIA 2026.xlsx", b"otro")
        z.writestr("6.- INSUMOS Y SERVICIOS AGROPECUARIOS.xlsx", b"otro")
        z.writestr(nombre, dentro.getvalue())
    return fuera.getvalue()


def _pagina(anio, *meses):
    return "".join(f'<a href="{CDN}/1{i}/79-boletin-mensual-el-agro-en-cifras-{m}-{anio}.pdf?v=1">PDF</a><a href="{CDN}/2{i}/79-cuadros-en-excel-del-boletin-el-agro-en-cifras-{m}-{anio}{x}.zip?v=9">x</a>'
                   for i, (m, x) in enumerate((m.partition("*")[0], "%282%29" if "*" in m else "") for m in meses))


def _red(paginas, libros=None):
    """Las tres páginas y, por mes, su zip. ``pedidos``: qué se bajó."""
    coleccion = "".join(f'<a href="/institucion/midagri/informes-publicaciones/{i}-boletin-estadistico-mensual-el-agro-en-cifras-{a}">{a}</a>' for i, a in enumerate(paginas))
    pedidos = []

    def trae(url):
        pedidos.append(url)
        if url == c.COLECCION:
            return coleccion.encode()
        if url.startswith(c.PORTAL):
            return paginas[int(url[-4:])].encode()
        return next(z for que, z in (libros or {}).items() if que in url)
    return trae, pedidos


def _papa(lima, capital=(0, 0), ica=(7, 7), t_por_ha=30):
    """Hectáreas acumuladas; las toneladas, a ``t_por_ha``."""
    ha = {"Ica": ica, "Lima": lima, "Lima Metropolitana": capital, "Arequipa": (5, 5), "Junín": (900, 900)}
    return {"siembra": ha, "cosecha": ha, "produccion": {k: tuple(t_por_ha * x for x in v) for k, v in ha.items()}}


ANTES = {Clave(f"{que}.papa", "15", f"2026-{m}-01"): Dato(v, "2026-12-31") for que, v in (("cosecha", 100.0), ("produccion", 3000.0)) for m in ("09", "10")}


# --- la página ------------------------------------------------------------------------------------------------------------------

def test_las_ediciones_salen_de_los_dos_ultimos_anos_y_solo_los_cuadros():
    trae, pedidos = _red({2027: _pagina(2027, "enero"), 2026: _pagina(2026, "diciembre*", "setiembre"), 2025: _pagina(2025, "diciembre")})
    hay = c.ediciones(trae)
    assert sorted(hay) == ["2026-09", "2026-12", "2027-01"] and all("cuadros-en-excel" in u and u.endswith(".zip") for u in hay.values()) and len(pedidos) == 3


def test_la_marca_cambia_con_una_edicion_nueva_o_si_la_suben_otra_vez_y_no_con_la_hora():
    una = c.marca(_red({2026: _pagina(2026, "octubre")})[0])
    assert una.startswith("2026-10 ") and una == c.marca(_red({2026: _pagina(2026, "octubre").replace("?v=9", "?v=10")})[0])
    assert una != c.marca(_red({2026: _pagina(2026, "octubre*")})[0]) and c.marca(_red({2026: _pagina(2026, "noviembre", "octubre")})[0]).startswith("2026-11")


def test_si_la_pagina_ya_no_lista_los_cuadros_se_dice():
    with pytest.raises(FuenteCambio, match="ya no lista"):
        c.ediciones(_red({2026: "<p>Cambiamos de página</p>"})[0])


# --- un mes nuevo ---------------------------------------------------------------------------------------------------------------

def _de_noviembre():
    """La región Lima iba en 640 y va en 700; la capital, en 10 y 12. Hace un año: 500 y 590, 8 y 8."""
    trae, pedidos = _red({2026: _pagina(2026, "noviembre", "octubre", "setiembre")}, {"octubre": _zip(_papa((500, 640), (8, 10))), "noviembre": _zip(_papa((590, 700), (8, 12)))})
    sale = c.lee(trae, ANTES, HOY)
    assert ANTES.items() <= sale.items(), "lo que ya se sabía no cambia"
    return {(k.serie, k.lugar, k.fecha[:7]): d for k, d in sale.items() if k not in ANTES}, [u for u in pedidos if ".zip" in u]


def test_un_mes_es_lo_acumulado_menos_lo_de_la_edicion_anterior_y_trae_el_cierre_de_hace_un_ano():
    nuevas, _ = _de_noviembre()
    assert nuevas["cosecha.papa", "15", "2026-11"] == Dato(62, "2027-03-05") and nuevas["produccion.papa", "15", "2026-11"] == Dato(1860, "2027-03-05")
    assert nuevas["cosecha-cierre.papa", "15", "2025-11"] == Dato(90, "2027-03-05")


def test_entran_las_tres_regiones_y_se_bajan_dos_ediciones():
    nuevas, bajados = _de_noviembre()
    assert {k[1] for k in nuevas} == {"15", "11", "04"} and {(k[0].partition(".")[0], k[2]) for k in nuevas} == {
        ("cosecha", "2026-11"), ("produccion", "2026-11"), ("cosecha-cierre", "2025-11"), ("produccion-cierre", "2025-11")}
    assert len(nuevas) == 12 and len(bajados) == 2 and not [u for u in bajados if "setiembre" in u]


def test_sin_edicion_nueva_no_se_baja_ningun_libro():
    trae, pedidos = _red({2026: _pagina(2026, "octubre", "setiembre")})
    assert c.lee(trae, ANTES, HOY) is ANTES and not [u for u in pedidos if ".zip" in u]


def test_si_la_ronda_estuvo_parada_dos_meses_entran_los_dos():
    trae, _ = _red({2026: _pagina(2026, "diciembre", "noviembre", "octubre")}, {m: _zip(_papa((500, ha))) for m, ha in (("octubre", 640), ("noviembre", 700), ("diciembre", 790))})
    sale = c.lee(trae, ANTES, HOY)
    assert [sale[Clave("cosecha.papa", "15", f"2026-{m}-01")].valor for m in ("11", "12")] == [60, 90]


def test_enero_no_le_resta_nada_a_diciembre():
    trae, _ = _red({2027: _pagina(2027, "enero"), 2026: _pagina(2026, "diciembre")}, {"enero": _zip(_papa((30, 40))), "diciembre": _zip(_papa((500, 790)))})
    diciembre = {k._replace(fecha="2026-12-01"): d for k, d in ANTES.items()}
    assert c.lee(trae, diciembre, HOY)[Clave("cosecha.papa", "15", "2027-01-01")].valor == 40


@pytest.mark.parametrize("noviembre, dice", [
    (_zip(_papa((590, 700), t_por_ha=30000)), "sale a 3.* t por hectárea"), (_zip({}), "no trae la papa"), (_zip(_papa((590, 700)), nombre="1.- CULTIVOS.xlsx"), "no trae el libro de cultivos")])
def test_lo_que_no_se_entiende_no_entra(noviembre, dice):
    """Toneladas que vienen en kilos, un cuadro vacío y un libro que cambió de nombre."""
    trae, _ = _red({2026: _pagina(2026, "noviembre", "octubre")}, {"octubre": _zip(_papa((500, 640))), "noviembre": noviembre})
    with pytest.raises(FuenteCambio, match=dice):
        c.lee(trae, ANTES, HOY)


# --- cuánto rindió ------------------------------------------------------------------------------------------

def _rinden(anio, lima, ica=36.0, arequipa=36.0, hasta=12, cierre=None):
    """Los años usuales rinden 30 en Lima y 36 en las otras dos. Cada mes, 100 ha."""
    f = {}
    for a, de in [*((y, {"15": 30.0, "11": 36.0, "04": 36.0}) for y in r.USUALES), (anio, {"15": lima, "11": ica, "04": arequipa})]:
        for lugar, t in de.items():
            for m in range(9, (hasta if a == anio else 12) + 1):
                for sufijo, rinde in (("", t), *((("-cierre", cierre if a == anio and lugar == "15" else t),) if cierre else ())):
                    f |= {Clave(f"cosecha{sufijo}.papa", lugar, f"{a}-{m:02}-01"): Dato(100.0, ""), Clave(f"produccion{sufijo}.papa", lugar, f"{a}-{m:02}-01"): Dato(100.0 * rinde, "")}
    return f


def test_la_frase_lleva_los_meses_que_hay_y_cada_region_con_su_signo():
    assert r.frase(_rinden(2026, 24.0, 37.8, 30.6, hasta=10)) == "En 2026, de setiembre a octubre, la región Lima rindió por hectárea 20 % menos que en esos meses de 2019 a 2022; Ica, 5 % más, y Arequipa, 15 % menos."
    assert r.frase(_rinden(2026, 30.0, hasta=9)).startswith("En 2026, en setiembre, la región Lima rindió por hectárea lo mismo que") and r.frase({}) == ""


def test_cada_hectarea_pesa_lo_mismo():
    """Octubre con 300 ha a 20 y setiembre con 100 a 28: 22 por hectárea, contra 30. No es el promedio de los dos meses, 24."""
    f = _rinden(2026, 28.0, hasta=10)
    f |= {Clave("cosecha.papa", "15", "2026-10-01"): Dato(300.0, ""), Clave("produccion.papa", "15", "2026-10-01"): Dato(6000.0, "")}
    assert r.cambio(f, "15", 2026, (9, 10)) == pytest.approx(100 * (22 / 30 - 1))


def test_un_mes_que_falta_en_medio_corta_la_cuenta_ahi():
    f = {k: d for k, d in _rinden(2026, 24.0).items() if k.fecha != "2026-10-01"}
    assert r.frase(f).startswith("En 2026, en setiembre, ")


# --- con las cifras del repositorio ------------------------------------------------------------------------------------------------

def test_con_las_cifras_del_ministerio_2026_va_por_octubre():
    """Validación repitió la de 2026 aparte: 23,5 contra 28,6 t por hectárea. La primera cifra de 2024 caía 28 % y la de cierre sube 16: por eso lo de 2023 se dice con la de cierre."""
    f = lee(diario.FIJOS / f"{c.ARCHIVO}.csv.gz")
    assert "de setiembre a octubre, la región Lima rindió por hectárea 18 % menos" in r.frase(f)
    assert round(r.cambio(f, "15", 2024, r.TEMPORADA)) == -28 and round(r.cambio(f, "15", 2024, r.TEMPORADA, "-cierre")) == 16


def _llega_a_lima(en_2023):
    """Cada mes llegan 100 t, 40 de Lima y 60 de Junín, y en 2023 las de Lima son ``en_2023``. Las provincias ya están dentro de su región."""
    de = {"15": lambda a: en_2023 if a == r.AQUEL else 40.0, "12": lambda a: 60.0, "1506": lambda a: 999.0}
    return {lugar: {f"{a}-{m:02}": t(a) for a in range(2019, 2025) for m in range(1, 13)} for lugar, t in de.items()}


def test_lo_que_se_cosecho_en_2023_es_lo_que_dicen_las_cifras_de_cierre_del_ministerio():
    """Las dos frases las firmó quien valida, con sus cifras: −33,99, −12,92 y −4,14 %."""
    f = r.filas(diario.FIJOS)
    assert r.aquel_ano(f, _llega_a_lima(46.0)) == f"{r.RINDIO[0]} {r.ENTRO[0]}"
    for lugar, dice in ((r.LIMA, "34 % menos en la región Lima"), (r.AREQUIPA, "13 % menos en Arequipa"), (r.ICA, "4 % menos en Ica")):
        assert f"{-r.cambio(f, lugar, 2023, r.TEMPORADA, '-cierre'):.0f} % menos en" in dice and dice in r.RINDIO[0]


@pytest.mark.parametrize("en_2023, sale", [(46.4, True), (46.6, False), (45.4, False), (34.0, False)])
def test_que_a_lima_entro_mas_papa_se_dice_solo_mientras_sea_lo_firmado(en_2023, sale):
    """Con 46,4 en vez de 40 entra 6,4 % más, que se dice 6; con 46,6, 7."""
    assert r.aquel_ano(r.filas(diario.FIJOS), _llega_a_lima(en_2023)).endswith(r.ENTRO[0]) == sale


def test_si_el_ministerio_corrige_2023_la_frase_se_va_entera():
    """Y vuelve cuando quien valida firme la nueva: 6 % más papa sin decir antes lo que se cosechó no se entiende."""
    f = r.filas(diario.FIJOS)
    clave = Clave("produccion-cierre.papa", r.LIMA, "2023-09-01")
    corrige = {**f, clave: f[clave]._replace(valor=f[clave].valor * 2)}
    assert r.aquel_ano(f, {}) == r.RINDIO[0] and r.aquel_ano(corrige, _llega_a_lima(46.0)) == ""


def test_nada_de_lo_que_se_lee_de_la_papa_dice_por_que_bajo_2023():
    """La orden es «nunca fue el calor»: 2024 también bajó en la primera cifra, sin calor."""
    with open(limites.REGLAS, encoding="utf-8", newline="") as x:
        papa, = (x for x in csv.DictReader(x) if x["regla"] == "papa-noche")
    en_2017 = f"{-r.cambio(r.filas(diario.FIJOS), r.LIMA, 2017, r.TEMPORADA, '-cierre'):.0f} % menos"
    assert "2023" not in papa["en_el_peru"] + papa["que_pasa"] and "{rinde}" in papa["en_el_peru"] and f"Con noches normales, en 2017, la región Lima también rindió {en_2017}." in papa["en_el_peru"]
    firmado = f"{r.RINDIO[0]} {r.ENTRO[0]}"
    assert not re.search("calor|noche|por culpa", firmado)
