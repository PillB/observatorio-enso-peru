"""Camas de EsSalud (``ext_essalud``). El libro es el de noviembre de 2026 de gob.pe, con solo sus tres hojas de hospitalización; los valores
esperados se leyeron en sus celdas, no en el lector."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from enso.cenepred_escenario import sheets
from enso.tablero import ext_essalud, externo
from enso.tablero.ext_base import FuenteCaida, pedir_de
from tests.test_tablero_externo_servicios import con

CARPETA = Path(__file__).resolve().parent / "fixtures/tablero/externo"
AHORA = "2027-01-01T05:00:00Z"
RESPUESTAS = {k: pedir_de(CARPETA)(k, "") for k in ("essalud-lista.html", "essalud-2026.html", "essalud-camas.xlsx")}
CAMAS, DIAS, PACIENTES = "Camas hospitalarias", "Dias cama disponible", "Pacientes dias"


def lee(cambios: dict | None = None, ahora: str = AHORA, estado: dict | None = None):
    return con(ext_essalud.camas, {**RESPUESTAS, **(cambios or {})}, ahora, estado)


HOJAS = sheets(RESPUESTAS["essalud-camas.xlsx"])


@pytest.fixture
def libro(monkeypatch):
    """El mismo libro con algo cambiado: se cambian las celdas ya leídas."""
    def _libro(cambia):
        hojas = copy.deepcopy(HOJAS)
        cambia(hojas)
        monkeypatch.setattr(ext_essalud, "sheets", lambda _: hojas)
    return _libro


def fila(hoja: list[list], texto: str) -> list:
    return next(f for f in hoja if texto in f)


def columna(hojas: dict, cual: str, mes: str = "11") -> int:
    return fila(hojas[cual], "Red").index(f"Suma de 2026{mes}")


def test_las_camas_de_noviembre():
    """El país: 9156 camas y 240 509 pacientes día entre 30 días, 8017. Piura: 368 y 9169 / 30 = 305,6."""
    ids, lectura, _ = lee()
    vistos = {k.split(":")[1]: (i["valor"], i["denominador"]) for k, i in ids.items()}
    assert vistos["PE"] == (8017, 9156) and vistos["20"] == (306, 368)
    assert len(vistos) == 26 and lectura.avisos == []
    assert sum(todas for k, (_, todas) in vistos.items() if k != "PE") == 9156, "cada hospital está en un departamento, y en uno solo"


def test_la_ficha_dice_de_que_mes_es():
    ids, lectura, _ = lee()
    i = ids["essalud-camas-ocupadas:PE"]
    assert i["datosHasta"] == "2026-12-01T04:59:59Z" and i["estado"] == "vigente" and "noviembre de 2026" in i["nombre"]
    assert lectura.detalle == "102 establecimientos, promedio de noviembre de 2026 (preliminar)"


def test_una_red_que_cruza_departamentos_se_reparte_por_hospital():
    """Lambayeque: 624 de la red, menos Chepén (11), Chota (14) y Cutervo (27). Callao: Barton 170, Sabogal 470 y Negreiros 143.
    Cajamarca: 80, más Jaén (39), Chota y Cutervo. La Libertad: 519 y Chepén."""
    ids, *_ = lee()
    assert {k: ids[f"essalud-camas-ocupadas:{k}"]["denominador"] for k in ("14", "07", "06", "13")} == {"14": 572, "07": 783, "06": 160, "13": 530}


def test_el_mes_se_busca_por_su_titulo(libro):
    """En días cama, diciembre (todo en cero) está antes que noviembre. Otra hoja con enero y noviembre cambiados de lugar da lo mismo."""
    assert columna(HOJAS, DIAS, "12") < columna(HOJAS, DIAS)
    antes = lee()[0]

    def permuta(hojas):
        a, b = columna(hojas, PACIENTES, "01"), columna(hojas, PACIENTES)
        for f in hojas[PACIENTES]:
            if len(f) > b:
                f[a], f[b] = f[b], f[a]
    libro(permuta)
    assert lee()[0] == antes


def renombra(antes: str, despues: str, *cuales: str):
    def cambia(hojas):
        for h in cuales or (CAMAS, DIAS, PACIENTES):
            f = fila(hojas[h], antes)
            f[f.index(antes)] = despues
    return cambia


def pon_en(donde, valor):
    def cambia(hojas):
        fila(hojas[CAMAS], donde)[columna(hojas, CAMAS)] = valor
    return cambia


def test_un_hospital_nuevo_en_lima_cuenta_para_el_pais_y_se_avisa(libro):
    """No se adivina si queda en Lima o en el Callao. Vitarte tenía 60 camas."""
    antes = lee()[0]
    libro(renombra("VITARTE", "HOSPITAL NUEVO"))
    ids, lectura, _ = lee()
    assert ids["essalud-camas-ocupadas:PE"] == antes["essalud-camas-ocupadas:PE"]
    assert antes["essalud-camas-ocupadas:15"]["denominador"] - ids["essalud-camas-ocupadas:15"]["denominador"] == 60
    assert lectura.avisos[0][0] == "tablero-fila-ilegible" and "hospital nuevo" in lectura.avisos[0][1]


def mitad_de_los_dias(hojas):
    """Cada suma sigue cuadrando: se parten también las de las redes y la del país."""
    k, red, pais = columna(hojas, DIAS), None, 0
    desde = hojas[DIAS].index(fila(hojas[DIAS], "Red")) + 1
    for f in hojas[DIAS][desde:]:
        if f[0] == "Total general":
            f[k] = pais
        elif f[0]:
            red, f[k] = f, 0
        elif f[1]:
            f[k] = (f[k] or 0) // 2
            red[k], pais = red[k] + f[k], pais + f[k]


NOVIEMBRE = "DATOS PRELIMINARES AL MES DE NOVIEMBRE 2026"


@pytest.mark.parametrize("cambia, dice", [
    (pon_en("VITARTE", 600), "no suman su total"),
    (pon_en("Total general", 9157), "no suman su total"),
    (pon_en("VITARTE", "60 camas"), "se esperaba un número"),
    (renombra("Suma de 202611", "Noviembre", CAMAS), "ya no trae la columna de noviembre"),
    (renombra("UCAYALI", "RED SELVA"), "una red que no conocemos"),
    (renombra(NOVIEMBRE, NOVIEMBRE.replace("NOVIEMBRE", "OCTUBRE"), DIAS), "no llegan al mismo mes"),
    (renombra(NOVIEMBRE, "DATOS PRELIMINARES"), "ya no dice hasta qué mes llega"),
    (renombra("VITARTE", "VITARTE II", DIAS), "los mismos hospitales"),
    (renombra("VITARTE", "RAMON CASTILLA"), "repite una red o un hospital"),
    (mitad_de_los_dias, "no cuadran con sus días cama"),
    (lambda hojas: hojas.pop(PACIENTES), "ya no trae la hoja"),
])
def test_un_libro_que_cambio_no_da_camas(libro, cambia, dice):
    libro(cambia)
    with pytest.raises(FuenteCaida, match=dice):
        ext_essalud.lee_libro(b"")


def test_el_libro_se_baja_una_vez_y_si_falla_el_nuevo_sigue_el_anterior():
    estado: dict = {}
    lee(estado=estado)
    sin_libro = {"essalud-camas.xlsx": b"no es un libro"}
    ids, lectura, pedidos = lee(sin_libro, "2027-01-02T05:00:00Z", estado)
    assert ids["essalud-camas-ocupadas:PE"]["denominador"] == 9156 and lectura.avisos == [] and "essalud-camas.xlsx" not in pedidos
    otra = RESPUESTAS["essalud-2026.html"].replace(b"preliminar-noviembre", b"preliminar-diciembre")
    ids, lectura, _ = lee({**sin_libro, "essalud-2026.html": otra}, "2027-01-03T05:00:00Z", estado)
    assert ids["essalud-camas-ocupadas:PE"]["denominador"] == 9156 and lectura.avisos[0][0] == "tablero-fuente-caida"
    with pytest.raises(FuenteCaida, match="no se pudo leer"):
        lee(sin_libro)


def test_sus_paginas_se_miran_cada_12_horas():
    estado: dict = {}
    lee(ahora="2026-12-24T15:00:00Z", estado=estado)
    ids, _, pedidos = lee(ahora="2026-12-25T02:59:00Z", estado=estado)
    assert pedidos == [] and ids["essalud-camas-ocupadas:PE"]["valor"] == 8017
    assert lee(ahora="2026-12-25T03:00:00Z", estado=estado)[2] == ["essalud-lista.html", "essalud-2026.html"]


def test_una_falla_se_dice_en_cada_corrida_y_no_se_vuelve_a_pedir_hasta_las_12_horas():
    estado: dict = {}
    lee(ahora="2026-12-24T15:00:00Z", estado=estado)
    caida = {"essalud-lista.html": b""}
    for hora, pide in (("03:00", ["essalud-lista.html"]), ("03:15", [])):
        ids, lectura, pedidos = lee(caida, f"2026-12-25T{hora}:00Z", estado)
        assert pedidos == pide and [a[0] for a in lectura.avisos] == ["tablero-fuente-caida"] and ids["essalud-camas-ocupadas:PE"]["valor"] == 8017
    assert lee(ahora="2026-12-25T15:00:00Z", estado=estado)[1].avisos == []


def test_si_cambia_el_lector_el_libro_se_vuelve_a_leer(monkeypatch):
    estado: dict = {}
    lee(estado=estado)
    monkeypatch.setitem(ext_essalud.REDES, "piura", "24")
    assert "essalud-camas-ocupadas:20" in lee(estado=estado)[0]
    monkeypatch.setattr(ext_essalud, "lector", lambda: "otro")
    sin_libro = {"essalud-camas.xlsx": b"no es un libro"}
    ids, _, pedidos = lee(sin_libro, estado=estado)
    assert "essalud-camas.xlsx" in pedidos and "essalud-camas-ocupadas:20" in ids  # no llegó: sigue lo de antes
    assert lee(sin_libro, estado=estado)[2] == []
    ids, _, pedidos = lee(ahora="2027-01-02T05:00:00Z", estado=estado)
    assert "essalud-camas.xlsx" in pedidos and "essalud-camas-ocupadas:20" not in ids


def test_en_enero_la_pagina_del_anio_nuevo_puede_no_tener_libro():
    lista = RESPUESTAS["essalud-lista.html"]
    vieja = b"/institucion/essalud/informes-publicaciones/7753205-essalud-en-cifras-informativo-mensual-2026"
    nueva = lista + b'<a href="' + vieja.replace(b"7753205", b"8999999").replace(b"2026", b"2027") + b'">'
    ids, lectura, _ = lee({"essalud-lista.html": nueva, "essalud-2027.html": b"<html></html>"})
    assert ids["essalud-camas-ocupadas:PE"]["denominador"] == 9156 and lectura.avisos == []


@pytest.mark.parametrize("ahora, estado", [("2027-02-01T04:59:59Z", "vigente"), ("2027-02-01T05:00:01Z", "atrasado")])
def test_vence_a_los_62_dias(ahora, estado):
    assert lee(ahora=ahora)[0]["essalud-camas-ocupadas:PE"]["estado"] == estado


def test_el_robot_la_lee():
    assert ext_essalud.LECTORES[0] in externo.LECTORES
