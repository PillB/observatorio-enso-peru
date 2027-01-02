"""Lo que pagaron las familias en una ciudad bloqueada, con compras inventadas de las que se sabe cuánto subió cada una."""
import json
import math
import sys
import zipfile
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso.cadenas import efectos_lo_pagado as p  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402

CONTRA = ("13", "14")
SIETE = ("papa", "cebolla", "tomate", "ajo", "camote", "yuca", "zapallo")


def _compras(ciudad: str, soles: float, alimentos=SIETE, grupos=("1", "2", "3"), por_grupo: int = 2, sube=None) -> list[p.Compra]:
    """``sube``: cuánto cuesta en cada grupo de manzanas, en veces."""
    return [p.Compra(ciudad, a, p.VARIEDADES[a][0], g, f"{ciudad}-{g}-{n}", math.log(soles * (sube or {}).get(g, 1.0)))
            for a in alimentos for g in grupos for n in range(por_grupo)]


def _octubre(**x) -> list[p.Compra]:
    return [*_compras("08", 2.0, **x), *_compras("13", 3.0), *_compras("14", 5.0)]


def test_cuenta_lo_que_subio_de_mas_y_no_lo_que_subio_en_todas_partes():
    """Todo el país sube 10 % y la ciudad, además, 25 %. Que de entrada sea más barata no cuenta."""
    despues = [*_compras("08", 2.0 * 1.1 * 1.25, grupos=("1", "2", "3", "4")), *_compras("13", 3.0 * 1.1), *_compras("14", 5.0 * 1.1)]
    m = p.mide(_octubre(), despues, "08", contra=CONTRA, veces=20)
    assert m.valor == pytest.approx(25) and (m.li95, m.ls95) == pytest.approx((25, 25))
    assert (m.alimentos, m.hogares) == (7, (6, 8))


def test_cada_ciudad_de_comparacion_pesa_igual_y_cada_alimento_tambien():
    # Trujillo no cambia y Chiclayo sube 21 %: el medio geométrico es 10 %. En la ciudad solo la papa se duplica: un séptimo del logaritmo de 2.
    despues = [*_compras("08", 4.0, ("papa",), por_grupo=9), *_compras("08", 2.0, SIETE[1:]), *_compras("13", 3.0, por_grupo=8), *_compras("14", 5.0 * 1.21)]
    m = p.mide(_octubre(), despues, "08", contra=CONTRA, veces=5)
    assert m.valor == pytest.approx(100 * (2 ** (1 / 7) / 1.1 - 1))


def test_pasar_a_una_variedad_mas_barata_no_es_que_baje_el_precio():
    """En octubre compran papa amarilla a S/ 4 y en enero, blanca a S/ 2, que siempre costó 2. Las otras ciudades compran las dos."""
    def con(variedad: str, soles: float, ciudad: str) -> list[p.Compra]:
        return [c._replace(variedad=variedad) for c in _compras(ciudad, soles, ("papa",))]

    fijas = [c for d in CONTRA for c in (*con("0501", 2, d), *con("0502", 4, d))]
    resto = [*_compras("08", 2.0, SIETE[1:]), *_compras("13", 3.0, SIETE[1:]), *_compras("14", 5.0, SIETE[1:])]
    antes, despues = [*con("0502", 4, "08"), *fijas, *resto], [*con("0501", 2, "08"), *fijas, *resto]
    assert p.mide(antes, despues, "08", contra=CONTRA, veces=5).valor == pytest.approx(0, abs=1e-9)
    nueva = [c for d in ("08", *CONTRA) for c in con("0503", 6, d)]
    assert p.mide(antes, [*despues, *nueva], "08", contra=CONTRA, veces=5).valor == pytest.approx(0, abs=1e-9), "una variedad que en octubre nadie compraba"


def test_el_rango_sale_de_sortear_grupos_de_manzanas_y_no_hogares():
    """Un grupo paga el doble y los otros dos, lo mismo. Con hogares sueltos el rango no llegaría ni a la mitad de ancho; con grupos, a veces salen los tres iguales."""
    despues = [*_compras("08", 2.0, sube={"1": 2.0}, por_grupo=30), *_compras("13", 3.0), *_compras("14", 5.0)]
    m = p.mide(_octubre(por_grupo=30), despues, "08", contra=CONTRA, veces=400)
    assert m.valor == pytest.approx(100 * (2 ** (1 / 3) - 1))
    assert (m.li95, m.ls95) == pytest.approx((0, 100), abs=0.01)


def test_cada_ciudad_sortea_sus_propios_grupos_y_tantos_como_tuvo():
    de = [*_compras("08", 2.0), *_compras("13", 3.0, grupos=("7",))]
    for semilla in range(30):
        otra = p._sortea(de, np.random.default_rng(semilla))
        assert sorted({c.grupo for c in otra if c.ciudad == "13"}) == ["7"]
        assert {c.grupo for c in otra if c.ciudad == "08"} <= {"1", "2", "3"}
        assert len(otra) == len(de)


def test_no_entra_lo_que_la_ciudad_manda_a_lima_ni_en_ella_ni_en_las_otras():
    ocho = (*SIETE, "limon")
    antes = [c for d, s in (("08", 2.0), ("13", 3.0), ("14", 5.0)) for c in _compras(d, s, ocho)]
    despues = [*_compras("08", 2.0, SIETE), *_compras("08", 0.5, ("limon",)), *_compras("13", 3.0, ocho), *_compras("14", 5.0, SIETE[1:]), *_compras("14", 50.0, ("papa",)), *_compras("14", 5.0, ("limon",))]
    m = p.mide(antes, despues, "08", {("limon", "08"), ("papa", "14")}, CONTRA, veces=5)
    assert (m.valor, m.alimentos) == (pytest.approx(0, abs=1e-9), 7)


def test_con_tres_compras_un_alimento_no_cuenta_y_con_seis_alimentos_no_se_dice_nada():
    octubre, enero = _octubre(), [*_compras("08", 2.0, SIETE[1:]), *_compras("08", 9.0, ("papa",), por_grupo=1), *_compras("13", 3.0), *_compras("14", 5.0)]
    with pytest.raises(DatosNoSirven, match="solo 6 alimentos"):
        p.mide(octubre, enero, "08", contra=CONTRA, veces=5)
    cuatro = [*enero, *_compras("08", 9.0, ("papa",), grupos=("4",), por_grupo=1)]
    assert p.mide(octubre, cuatro, "08", contra=CONTRA, veces=5).alimentos == 7


def test_fuera_los_disparates_contra_el_precio_de_en_medio_de_su_variedad():
    buenas = _compras("08", 2.0, ("papa", "ajo"))
    de = lambda soles: buenas[0]._replace(precio=math.log(soles))  # noqa: E731
    assert p.sin_disparates([*buenas, de(7.9), de(0.51), de(8.1), de(0.49)]) == [*buenas, de(7.9), de(0.51)]
    assert p.sin_disparates([*buenas, *[de(2e6)] * 5, de(7.9)]) == [*buenas, de(7.9)], "ni cinco millonarios mueven el de en medio"


# --- El archivo del INEI ---------------------------------------------------------------------------------------------------

CABEZA = "AÑO,MES,CONGLOME,VIVIENDA,HOGAR,UBIGEO,DOMINIO,ESTRATO,P601A,P601X,P601B2,P601B3,P601C"
FILA = {"mes": "01", "ubigeo": "080105", "estrato": "3", "codigo": "3301", "cantidad": "2", "unidad": "9", "soles": "7"}


def _fila(**x) -> str:
    f = {**FILA, **x}
    return f'2023,{f["mes"]},000123,045,11,{f["ubigeo"]},6,{f["estrato"]},{f["codigo"]},"TOMATE, AÑEJO",{f["cantidad"]},{f["unidad"]},{f["soles"]}'


def _zip(carpeta: Path, filas, cabeza: str = CABEZA, nombre: str = "906-Modulo07.zip") -> Path:
    with zipfile.ZipFile(carpeta / nombre, "w") as z:
        z.writestr("906-Modulo07/Diccionario2023.pdf", b"%PDF")
        z.writestr("906-Modulo07/Enaho01-2023-601.csv", "\r\n".join([cabeza, *filas]).encode("latin-1"))
    return carpeta / nombre


def test_lee_las_compras_de_las_ciudades_con_su_precio_por_kilo(tmp_path):
    buena = p.Compra("08", "tomate", "3301", "000123", "000123-045-11", math.log(3.5))
    assert p.compras(_zip(tmp_path, [_fila()]), "01") == [buena]
    assert p.compras(_zip(tmp_path, [_fila(cantidad="500", unidad="2", soles="1.75")]), "01") == [buena._replace(precio=pytest.approx(math.log(3.5)))], "gramos"
    assert p.compras(_zip(tmp_path, [_fila(mes="1", ubigeo="80105")]), "01") == [buena], "sin los ceros de adelante"
    assert p.compras(_zip(tmp_path, [_fila(ubigeo="211101")]), "01")[0].ciudad == "2111", "Juliaca no es Puno"
    assert p.compras(_zip(tmp_path, [_fila(), _fila(), _fila(soles="700")]), "01") == [buena, buena], "a S/ 350 el kilo, es un error de quien anotó"


@pytest.mark.parametrize("mala", [{"mes": "02"}, {"ubigeo": "081301"}, {"estrato": "6"}, {"codigo": "3300"}, {"cantidad": " "}, {"cantidad": "0"}, {"soles": " "}, {"soles": "0"}, {"unidad": "1"}, {"unidad": " "}],
                         ids=["otro mes", "otra provincia", "campo", "el grupo entero", "sin cantidad", "cero kilos", "sin monto", "gratis", "por unidad", "sin unidad"])
def test_no_cuenta_lo_que_no_dice_cuanto_costo_el_kilo_en_esa_ciudad(tmp_path, mala):
    assert len(p.compras(_zip(tmp_path, [_fila(), _fila(**mala)]), "01")) == 1


def test_se_detiene_si_el_inei_cambio_el_archivo_o_el_mes_viene_vacio(tmp_path):
    with pytest.raises(DatosNoSirven, match="P601B3"):
        p.compras(_zip(tmp_path, [_fila()], CABEZA.replace("P601B3", "UNIDAD")), "01")
    with pytest.raises(DatosNoSirven, match="mes 10"):
        p.compras(_zip(tmp_path, [_fila()]), "10")


def test_de_los_dos_archivos_al_resultado(tmp_path, monkeypatch):
    """De punta a punta: octubre de 2022 contra enero de 2023, Cusco contra las ocho del norte y el centro, y lo que cada una manda a Lima, fuera."""
    monkeypatch.setattr(p, "lo_que_manda", lambda datos: {("limon", "08")} if datos == tmp_path else set())
    donde = ["080101", *(f"{p.capital(c)}01" for c in p.DEL_NORTE_Y_EL_CENTRO)]
    codigos = [p.VARIEDADES[a][0] for a in (*SIETE, "limon")]

    def filas(mes: str, cusco: str) -> list[str]:
        return [_fila(mes=mes, ubigeo=u, codigo=c, cantidad="1", soles=cusco if u == "080101" else "2") for u in donde for c in codigos for _ in range(4)]

    _zip(tmp_path, [*filas("10", "2"), *filas("01", "9")], nombre="784-Modulo07.zip")
    _zip(tmp_path, [*filas("01", "3"), *filas("10", "9")])
    assert p.main([str(tmp_path), str(tmp_path), str(tmp_path / "sale.json")]) == 0
    sale = json.loads((tmp_path / "sale.json").read_text(encoding="utf-8"))
    assert list(sale) == ["08"] and sale["08"]["valor"] == pytest.approx(50) and sale["08"]["alimentos"] == 7


def test_sin_sus_tres_datos_dice_como_se_usa(capsys):
    assert p.main(["solo"]) == 2
    assert "ENAHO" in capsys.readouterr().out
