"""La mediana par y el Excel de OSINERGMIN: cuentas hechas a mano, sin el archivo de 15 000 filas.

El archivo público no lleva RUC ni dirección. El 5 % no cuenta las filas que OSINERGMIN ya marcó NO.
"""

from __future__ import annotations

import importlib.util
import zipfile
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from enso.tablero import combustibles_precios as precios
from tools import combustibles_precios as herramienta

UTC = timezone.utc
AHORA = datetime(2026, 12, 31, 9, 0, tzinfo=UTC)
RAIZ = Path(__file__).resolve().parents[2]
_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


def fila(**cambia) -> precios.Fila:
    base = dict(departamento="LIMA", provincia="LIMA", cuando=AHORA, producto="GASOHOL REGULAR", precio=Decimal("18.99"), grifo="1", ultimo="SI")
    base.update(cambia)
    return precios.Fila(**base)


def muchas(n: int, precio: str, ultimo: str = "SI", desde: int = 0) -> list[precios.Fila]:
    return [fila(grifo=str(desde + i), precio=Decimal(precio), ultimo=ultimo) for i in range(n)]


def busca(departamento: str, provincia: str) -> str:
    return {"LIMA": "1501", "HUARAL": "1508"}[provincia]


def _validar():
    spec = importlib.util.spec_from_file_location("validar_combustibles", RAIZ / "docs/tablero/contrato/validar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def test_la_mediana_par_promedia_los_dos_del_medio_y_el_cinco_sube():
    """10,10 y 10,11 son 10,105: half-up da 10,11. El banquero, con el 0 par, dejaría 10,10. 10,12 y 10,13, 10,13 y no 10,12."""
    assert precios.mediana([Decimal("10.10"), Decimal("10.11")]) == 10.11
    assert precios.mediana([Decimal("10.12"), Decimal("10.13")]) == 10.13
    assert precios.mediana([Decimal("10.10"), Decimal("10.20"), Decimal("10.30")]) == 10.20


def test_el_percentil_es_un_precio_de_la_lista_en_el_lugar_escrito():
    """n=11: lugar ⌊0,1·10⌋ = 1 (el 2) y ⌊0,9·10+0,5⌋ = 9 (el 10). Con 10 no se publica el extremo: sería el más barato."""
    assert precios.cifras([Decimal(i) for i in range(1, 12)]) == [6.0, 11, 2.0, 10.0]
    assert precios.cifras([Decimal(i) for i in range(1, 11)]) == [5.5, 10]
    assert precios.cifras([Decimal("21")]) == [None, 1]


def test_la_hora_del_excel_no_tiene_zona_y_el_medio_segundo_sube():
    """46387 días desde 1899-12-30 son el 31-12-2026. Medio segundo sube a 1; el redondeo par lo bajaría a 0."""
    assert precios.instante("46387.375") == datetime(2026, 12, 31, 9, 0, tzinfo=UTC)
    medio = Decimal("46387.375") + Decimal("0.5") / Decimal(86400)
    assert precios.instante(format(medio, "f")) == datetime(2026, 12, 31, 9, 0, 1, tzinfo=UTC)


def test_un_precio_de_hace_30_dias_entra_y_uno_de_un_segundo_mas_no():
    filas = [fila(grifo="1", cuando=AHORA, precio=Decimal("20")), fila(grifo="2", cuando=AHORA - timedelta(days=30), precio=Decimal("22")),
             fila(grifo="3", cuando=AHORA - timedelta(days=30, seconds=1), precio=Decimal("30"))]
    buenos, hasta, info = precios.listos(filas)
    assert hasta == AHORA and {f.grifo for f in buenos} == {"1", "2"} and info.fuera == 1


def test_el_cinco_por_ciento_cuenta_los_increibles_y_no_los_marcados_no():
    with pytest.raises(precios.LecturaCaida, match="creíbles"):
        precios.listos([*muchas(10, "1"), *muchas(10, "20", desde=100)])
    buenos, _, info = precios.listos([*muchas(10, "1"), *muchas(190, "20", desde=100)])
    assert len(buenos) == 190 and info.incredibles == 10  # 10 de 200 es el 5 % justo: no detiene
    buenos, _, info = precios.listos([*muchas(9, "1"), *muchas(1, "20", desde=100)])
    assert len(buenos) == 1 and info.incredibles == 9  # 90 %, pero son 9: el mínimo es 10
    buenos, _, info = precios.listos([*muchas(100, "1", "NO"), *muchas(10, "20", desde=100)])
    assert len(buenos) == 10 and info.no_ultimo == 100 and info.incredibles == 0


def test_un_producto_desconocido_con_20_filas_detiene_y_la_84_no():
    raros = [fila(producto="Cilindros de 10 Kg de GLP", grifo=str(i)) for i in range(20)]
    with pytest.raises(precios.LecturaCaida, match="no está en la lista"):
        precios.listos([*raros, fila(grifo="z")])
    diecinueve = [fila(producto="Cilindros de 10 Kg de GLP", grifo=str(i)) for i in range(19)]
    ochenta = [fila(producto="GASOLINA 84", grifo=str(100 + i)) for i in range(30)]
    buenos, _, info = precios.listos([*diecinueve, *ochenta, fila(grifo="z")])
    assert [f.grifo for f in buenos] == ["z"] and info.otros == 49


def test_si_declara_gasohol_y_gasolina_a_la_vez_queda_el_gasohol():
    """S/ 2 al lado de un gasohol de 23,69 es un precio que no se cree, no un empate. Dos grados creíbles: gana el gasohol, y en diésel el S-50."""
    buenos, _, info = precios.listos([fila(producto="GASOLINA REGULAR", precio=Decimal("2"), grifo="9"), fila(producto="GASOHOL REGULAR", precio=Decimal("23.69"), grifo="9")])
    assert [f.precio for f in buenos] == [Decimal("23.69")] and info.incredibles == 1
    buenos, _, _ = precios.listos([fila(producto="GASOLINA REGULAR", precio=Decimal("20.5"), grifo="9"), fila(producto="GASOHOL REGULAR", precio=Decimal("21.5"), grifo="9")])
    assert [f.precio for f in buenos] == [Decimal("21.5")]
    buenos, _, _ = precios.listos([fila(producto="DIESEL B5 UV", precio=Decimal("21"), grifo="9"), fila(producto="Diesel B5 S-50 UV", precio=Decimal("25.5"), grifo="9")])
    assert [f.precio for f in buenos] == [Decimal("25.5")]

    antes = AHORA - timedelta(days=1)
    buenos, _, _ = precios.listos([fila(grifo="9", cuando=antes, precio=Decimal("10")), fila(grifo="9", cuando=AHORA, precio=Decimal("12"))])
    assert [f.precio for f in buenos] == [Decimal("12")]
    with pytest.raises(precios.LecturaCaida, match="dos precios"):
        precios.listos([fila(grifo="9", precio=Decimal("10")), fila(grifo="9", precio=Decimal("12"))])


def test_el_unico_grifo_no_lleva_precio_y_el_pais_si_lo_cuenta():
    """Callao tiene uno a S/ 30: la provincia no lo dice. El país, de 10,10, 10,12 y 30, queda en 10,12 y no en 10,11."""
    otros = (("GASOHOL PREMIUM", "20"), ("GLP - G", "8"), ("GAS NATURAL VEHICULAR COMPRIMIDO", "1.80"))
    filas = [fila(producto="Diesel B5 S-50 UV", precio=Decimal("10.10"), grifo="a"),
             fila(producto="Diesel B5 S-50 UV", precio=Decimal("10.12"), grifo="b"),
             fila(producto="Diesel B5 S-50 UV", precio=Decimal("30"), grifo="c", provincia="HUARAL"),
             fila(producto="GASOHOL REGULAR", precio=Decimal("18"), grifo="r1"), fila(producto="GASOHOL REGULAR", precio=Decimal("19"), grifo="r2")]
    filas += [fila(producto=p, precio=Decimal(v), grifo=f"{p[:4]}-{i}") for p, v in otros for i in range(2)]
    doc, _ = precios.documento(filas, AHORA, busca)
    por_ubi = {p["ubigeo"]: p["precios"] for p in doc["provincias"]}
    assert por_ubi["1508"]["diesel"] == [None, 1]
    assert por_ubi["1501"]["diesel"] == [10.11, 2]
    assert doc["pais"]["diesel"] == [10.12, 3]
    assert "20100000000" not in str(doc)


def test_callao_y_fitzcarrald_encuentran_su_codigo():
    indice = precios.indice_ubigeo((RAIZ / "python/enso/data/ubigeo.json").read_text(encoding="utf-8"))
    assert indice("PROV. CONST. DEL CALLAO", "PROV. CONST. DEL CALLAO") == "0701"
    assert indice("ANCASH", "CARLOS F. FITZCARRALD") == "0207"
    with pytest.raises(precios.LecturaCaida, match="ubigeo"):
        indice("LIMA", "ATLANTIDA")


def test_los_limites_son_los_del_contrato():
    assert {k: (float(a), float(b)) for k, (a, b) in precios.SOLES.items()} == _validar().SOLES


def _libro(ruta: Path) -> None:
    """Una hoja mínima, con el RUC en la primera columna y la fecha en otra: el lector mira el nombre, no la letra."""
    cabecera = ["RUC", "DIRECCION", "ULT_PRECIO_DIF_CERO", "CODIGO_OSINERG", "PRECIO_VENTA", "PRODUCTO", "FCHA_REGISTRO", "PROVINCIA", "DEPARTAMENTO"]
    valores = ["20100000001", "Av. Falsa 123", "SI", "100010", "20.5", "GASOHOL REGULAR", "46387.375", "LIMA", "LIMA"]

    def celda(col: int, fila: int, texto: str | None = None, numero: str | None = None) -> str:
        ref = f"{chr(64 + col)}{fila}"
        if numero is not None:
            return f'<c r="{ref}"><v>{numero}</v></c>'
        return f'<c r="{ref}" t="inlineStr"><is><t>{texto}</t></is></c>'

    celdas = "".join(celda(i, 1, texto=nombre) for i, nombre in enumerate(cabecera, start=1))
    datos = "".join(celda(i, 2, numero=v if i in (5, 7) else None, texto=None if i in (5, 7) else v) for i, v in enumerate(valores, start=1))
    hoja = (f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<worksheet xmlns="{_NS}"><sheetData><row r="1">{celdas}</row><row r="2">{datos}</row></sheetData></worksheet>')
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", hoja)


def test_la_hoja_no_copia_el_ruc_ni_la_direccion(tmp_path):
    ruta = tmp_path / "evpc.xlsx"
    _libro(ruta)
    filas = herramienta.lee_hoja(ruta)
    assert len(filas) == 1 and filas[0].grifo == "100010" and filas[0].precio == Decimal("20.5")
    assert filas[0].cuando == datetime(2026, 12, 31, 9, 0, tzinfo=UTC)
    assert "20100000001" not in str(filas) and "Av. Falsa" not in str(filas)


def test_una_hoja_sin_la_columna_del_precio_no_se_publica(tmp_path):
    ruta = tmp_path / "malo.xlsx"
    hoja = f'<?xml version="1.0"?><worksheet xmlns="{_NS}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>PRODUCTO</t></is></c></row></sheetData></worksheet>'
    with zipfile.ZipFile(ruta, "w") as z:
        z.writestr("xl/worksheets/sheet1.xml", hoja)
    with pytest.raises(precios.LecturaCaida, match="falta una columna"):
        herramienta.lee_hoja(ruta)

