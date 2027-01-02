"""Las cuentas de GLP que pasan de un año al otro: qué días y provincias guardan, que no dicen nada de un grifo y que no tocan la señal."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, timedelta

import pytest

import glp_muestra as m
from enso.tablero import glp, glp_diario, glp_regla
from test_glp_senal import _baja, _falla

FEB = date(2027, 2, 1)


def _lee(tmp_path, contenido: bytes, dia: date, baja=None, como: str = "entero") -> int:
    return glp.leer(argparse.Namespace(doc=tmp_path / "senal.json", archivo=[], forzar=False), m.ahora(dia), baja or _baja(contenido, como))


def _dias(tmp_path) -> dict:
    return json.loads((tmp_path / "cuentas.json").read_text(encoding="utf-8"))["dias"]


def _a_mano(contenido: bytes, dia: date, lugar: tuple) -> int:
    """La misma cuenta sin el programa: los códigos distintos de las filas de esos dos días."""
    fechas = tuple(f"{d:%Y/%m/%d}" for d in (dia, dia - timedelta(1)))
    filas = [f for f in contenido.decode("utf-8-sig").splitlines()[1:] if f";{lugar[0]};{lugar[1]};" in f and any(f";{x} " in f for x in fechas)]
    return len({f.split(";")[2] for f in filas})


# --- Qué se guarda ---------------------------------------------------------------------------------------------------

def test_cuenta_lo_mismo_que_contando_filas_a_mano(tmp_path):
    """Un grifo que registró los dos días cuenta una vez; el que registró solo uno, también."""
    alterna = lambda lugar, n, dia: lugar == m.AREQUIPA and (n % 3 == 0 and dia.day % 2 == 0 or n % 5 == 0 and dia >= date(2027, 2, 4))
    lista = m.lista(desde=date(2027, 1, 1), hasta=date(2027, 2, 8), callan=alterna)
    assert _lee(tmp_path, lista, date(2027, 2, 8)) == 0
    dias = _dias(tmp_path)
    assert list(dias) == [f"2027-02-0{d}" for d in range(1, 8)]  # el 8 está a medias
    for d, c in dias.items():
        assert {k: c[k] for k in ("0401", "2301", "1501")} == {k: _a_mano(lista, date.fromisoformat(d), p) for k, p in (("0401", m.AREQUIPA), ("2301", m.TACNA), ("1501", m.LIMA_P))}
    assert len({c["0401"] for c in dias.values()}) > 1  # la muestra sí cambia de un día a otro


def test_enero_de_2027_no_se_guarda_antes_de_juzgarlo(tmp_path):
    """La prueba de enero se hace sin haber visto las cuentas de ese mes."""
    _lee(tmp_path, m.lista(hasta=date(2027, 1, 31)), date(2027, 1, 31))
    assert not (tmp_path / "cuentas.json").exists()
    _lee(tmp_path, m.lista(hasta=date(2027, 2, 3)), date(2027, 2, 3))
    assert list(_dias(tmp_path)) == ["2027-02-01", "2027-02-02"]


def test_una_provincia_que_cae_a_cero_se_guarda_con_cero_y_una_chica_nunca_sale(tmp_path):
    _lee(tmp_path, m.lista(desde=date(2027, 1, 20), hasta=date(2027, 2, 10)), date(2027, 2, 10))
    todo = m.lista(desde=date(2027, 2, 9), hasta=date(2027, 2, 14), callan=m.calla(m.TACNA, 1, date(2027, 2, 9), date(2027, 2, 14)))
    _lee(tmp_path, todo, date(2027, 2, 14))  # en esta lectura Tacna no aparece ni una vez
    dias = _dias(tmp_path)
    assert (dias["2027-02-09"]["2301"], dias["2027-02-13"]["2301"]) == (20, 0)
    assert {k for c in dias.values() for k in c} == {"PE", "0401", "0701", "1501", "2301"}  # Puno, con 8, solo va en el total
    assert dias["2027-02-13"]["PE"] == 620 + 40 + 30 + 8


def test_un_dia_que_falta_no_se_guarda_ni_el_siguiente(tmp_path):
    """Un día sin filas es un día sin dato: guardarlo como cero diría que calló todo el país."""
    entera = m.lista(desde=date(2027, 1, 1), hasta=date(2027, 2, 10)).split(b"\r\n")
    _lee(tmp_path, b"\r\n".join(f for f in entera if b"2027/02/05" not in f), date(2027, 2, 10))
    assert list(_dias(tmp_path)) == [f"2027-02-0{d}" for d in (1, 2, 3, 4, 7, 8, 9)]


def test_del_final_del_archivo_no_se_cuenta_el_primer_dia_ni_con_el(tmp_path):
    """El primer día llega cortado: contarlo, solo o junto con el siguiente, daría grifos de menos."""
    _lee(tmp_path, m.lista(desde=date(2027, 2, 5), hasta=date(2027, 2, 10)), date(2027, 2, 10), como="final")
    assert list(_dias(tmp_path)) == [f"2027-02-0{d}" for d in (7, 8, 9)]


def test_lo_que_se_registro_tarde_corrige_el_dia_y_lo_anterior_queda(tmp_path):
    tarde = m.calla(m.AREQUIPA, .5, date(2027, 2, 8), date(2027, 2, 9))
    _lee(tmp_path, m.lista(desde=date(2027, 1, 10), hasta=date(2027, 2, 10), callan=tarde), date(2027, 2, 10))
    assert _dias(tmp_path)["2027-02-09"]["0401"] == 20
    _lee(tmp_path, m.lista(desde=date(2027, 2, 6), hasta=date(2027, 2, 12)), date(2027, 2, 12))
    dias = _dias(tmp_path)
    assert dias["2027-02-09"]["0401"] == 40 and len(dias) == 11


def test_se_guarda_un_ano_y_un_mes():
    dia = date(2027, 2, 1)
    antes = {(dia + timedelta(k)).isoformat(): {"PE": 700} for k in range(450)}
    dias = glp_diario.junta(antes, {(dia + timedelta(450)).toordinal(): glp_diario.Counter(PE=701)})
    assert (len(dias), dias[max(dias)]) == (400, {"PE": 701}) and min(dias) == (dia + timedelta(51)).isoformat()


# --- De un año al otro -----------------------------------------------------------------------------------------------

def test_diciembre_y_enero_quedan_seguidos_aunque_la_lista_empiece_de_nuevo(tmp_path):
    """Lo que hace falta en enero de 2028: los 28 días anteriores, con la lista de enero sola. Faltan el 31, que llegó a medias a la última
    lectura del año, y el 1, que necesita al 31: se ven como días que no están."""
    for dia in (date(2027, 12, 20), date(2027, 12, 31)):
        _lee(tmp_path, m.lista(desde=date(2027, 11, 15), hasta=dia), dia)
    for n in range(1, 6):
        dia = date(2028, 1, n)
        _lee(tmp_path, m.lista(desde=date(2028, 1, 1), hasta=dia, callan=m.calla(m.TACNA, .6, date(2028, 1, 3), dia)), dia)
    dias = _dias(tmp_path)
    previos = [(date(2028, 1, 4) - timedelta(k)).isoformat() for k in range(1, glp_regla.ATRAS + 1)]
    assert [d for d in previos if d not in dias] == ["2028-01-01", "2027-12-31"]
    assert (dias["2027-12-30"]["2301"], dias["2028-01-02"]["2301"], dias["2028-01-04"]["2301"]) == (20, 20, 8)


# --- No toca la señal, y si falla lo dice ----------------------------------------------------------------------------

def test_la_senal_es_la_misma_con_cuentas_o_sin_ellas(tmp_path):
    dia, callan = date(2027, 2, 20), m.calla(m.AREQUIPA, .5, date(2027, 2, 17), date(2027, 2, 20))
    lista = m.lista(desde=date(2027, 1, 1), hasta=dia, callan=callan)
    _lee(tmp_path, lista, dia)
    doc = json.loads((tmp_path / "senal.json").read_text(encoding="utf-8"))
    assert doc == glp.corre(None, m.ahora(dia), [], _baja(lista)) and m.ubigeos(doc) == ["0401"]


@pytest.fixture
def interruptores(tmp_path, monkeypatch):
    """Pone ``config/senal-glp.json`` con lo que se le dé."""
    def pone(**valores) -> None:
        ruta = tmp_path / "config.json"
        ruta.write_text(json.dumps({"schema": "enso-senal-glp/1"} | valores), encoding="utf-8")
        monkeypatch.setattr(glp.encendida, "__defaults__", (ruta,))
    return pone


@pytest.mark.parametrize("senal, cuentas, pide, guarda, sale", [(True, True, 1, True, "bien"), (False, True, 1, True, "apagado"), (True, False, 1, False, "bien"),
                                                                (False, False, 0, False, "apagado"), (False, "true", 0, False, "apagado"), (False, None, 0, False, "apagado")])
def test_cada_interruptor_apaga_lo_suyo(senal, cuentas, pide, guarda, sale, interruptores, tmp_path, capsys):
    """Apagar la señal en febrero no corta las cuentas que hacen falta para 2028, y con los dos apagados no se le pide nada a OSINERGMIN."""
    interruptores(encendida=senal, cuentas=cuentas)
    dia, pedidos = date(2027, 2, 20), []
    trae = _baja(m.lista(desde=date(2027, 1, 1), hasta=dia))
    assert _lee(tmp_path, b"", dia, lambda *a: pedidos.append(1) or trae(*a)) == 0
    assert (len(pedidos), (tmp_path / "cuentas.json").exists()) == (pide, guarda)
    assert ("señal apagada" in capsys.readouterr().out) is not senal
    glp.sitio(argparse.Namespace(doc=tmp_path / "senal.json", salida=tmp_path / "sitio.json"))
    assert json.loads((tmp_path / "sitio.json").read_text(encoding="utf-8"))["estado"] == sale


def test_con_la_senal_apagada_tampoco_se_pide_dos_veces_el_mismo_dia(interruptores, tmp_path):
    interruptores(encendida=False, cuentas=True)
    dia, pedidos = date(2027, 2, 20), []
    trae = _baja(m.lista(desde=date(2027, 1, 1), hasta=dia))
    for _ in range(2):
        _lee(tmp_path, b"", dia, lambda *a: pedidos.append(1) or trae(*a))
    assert pedidos == [1]


def test_hoy_las_cuentas_estan_encendidas():
    assert glp.encendida(que="cuentas")


@pytest.mark.parametrize("roto", ["{", "[]", '{"schema":"otro/1","dias":{}}', '{"schema":"glp-diario/1","dias":{"2027-02-01":{"PE":"700"}}}',
                                  '{"schema":"glp-diario/1","dias":{"2027-02-01":{"1501":5}}}', '{"schema":"glp-diario/1","dias":{"2027-02-01":{"PE":7,"20999999991":1}}}'])
def test_un_archivo_roto_no_se_pisa_la_corrida_sale_en_rojo_y_la_senal_sigue(roto, tmp_path, capsys):
    (tmp_path / "cuentas.json").write_text(roto, encoding="utf-8")
    dia = date(2027, 2, 20)
    assert _lee(tmp_path, m.lista(desde=date(2027, 1, 1), hasta=dia), dia) == 1
    assert (tmp_path / "cuentas.json").read_text(encoding="utf-8") == roto
    assert "::error::GLP: las cuentas para enero no se guardaron" in capsys.readouterr().out
    assert json.loads((tmp_path / "senal.json").read_text(encoding="utf-8"))["estado"] == "bien"


@pytest.mark.parametrize("como", ["no llegó", "otro formato", "más vieja"])
def test_de_una_lectura_que_no_se_cree_no_se_guarda_nada(como, tmp_path):
    dia = date(2027, 2, 20)
    _lee(tmp_path, m.lista(desde=date(2027, 1, 1), hasta=dia), dia)
    antes = (tmp_path / "cuentas.json").read_bytes()
    lista = m.lista(desde=date(2027, 1, 1), hasta=date(2027, 2, 15) if como == "más vieja" else date(2027, 2, 22), callan=m.calla(m.TACNA, .5, FEB, date(2027, 3, 1)))
    lista = lista.replace(b"AREQUIPA", b"MARTE").replace(b";LIMA;LIMA;", b";MARTE;MARTE;") if como == "otro formato" else lista
    assert _lee(tmp_path, lista, date(2027, 2, 22), _falla("red") if como == "no llegó" else None) == 1
    assert (tmp_path / "cuentas.json").read_bytes() == antes


# --- Nada de un grifo ------------------------------------------------------------------------------------------------

@pytest.fixture
def dejo(tmp_path, capsys) -> tuple[str, str]:
    """(el archivo de cuentas, lo que se imprimió) de una corrida entera."""
    dia = date(2027, 2, 20)
    _lee(tmp_path, m.lista(desde=date(2027, 1, 1), hasta=dia, callan=m.calla(m.TACNA, .6, date(2027, 2, 17), dia)), dia)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cuentas.json", "senal.json"]
    return (tmp_path / "cuentas.json").read_text(encoding="utf-8"), capsys.readouterr().out


def test_solo_salen_fechas_provincias_y_cuentas(dejo):
    """Todo el archivo, letra por letra: lo que no es la nota es una fecha, una provincia o una cuenta."""
    cabeza, *filas, final = dejo[0].splitlines()
    assert (cabeza, final) == (f'{{"schema":"glp-diario/1","nota":"{glp_diario.NOTA}","dias":{{', "}}")
    assert len(filas) == 19 and not [f for f in filas if not re.fullmatch(r'"2027-02-\d\d":\{("(PE|\d{4})":\d{1,3},?)+\},?', f)]


def test_ni_el_archivo_ni_lo_que_se_imprime_dicen_de_que_grifo_es(dejo):
    dicho = "".join(dejo)
    assert not [x for x in m.PRIVADO if x in dicho]
    assert not m.codigos_de_grifo() & set(re.findall(r"\d+", dicho))
