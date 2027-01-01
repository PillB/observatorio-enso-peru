"""Camas de los privados (``ext_clinicas``). Las filas de ``clinicas-muestra.csv`` son del archivo de SUSALUD de noviembre de 2026, tal cual; las demás
hasta llegar a su tamaño son de relleno, de puestos sin camas. Lo esperado se sumó a mano."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from enso import registry
from enso.tablero import ext_clinicas, ext_essalud, externo
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo_servicios import con
from tools import peru_collector

MUESTRA = (Path(__file__).resolve().parent / "fixtures/tablero/clinicas-muestra.csv").read_bytes()
AHORA = "2027-01-01T05:00:00Z"
URL = "http://datos.susalud.gob.pe/sites/default/files/Consulta_A_Recursos_Salud_{}_{}.csv"
CAMPOS = MUESTRA.split(b"\r\n")[0].count(b";") + 1


def fila(codigo: int, sector: str = "GOBIERNO REGIONAL", camas: str = "0", dep: str = "PIURA", mes: str = "11") -> bytes:
    cabeza = ["2026", mes, "200101", dep, dep, dep, sector, "I-1", f"{codigo:08d}", "RELLENO", "1", "1", camas]
    return ";".join(cabeza + ["0"] * (CAMPOS - len(cabeza))).encode() + b"\r\n"


def archivo(*mas: bytes, cambia=lambda b: b) -> bytes:
    return cambia(MUESTRA + b"".join(mas) + b"".join(fila(90_000_000 + n, "PRIVADO" if n < 450 else "MINSA") for n in range(4200)))


def rama(cuerpo: bytes, anio: int = 2026, mes: int = 11, **mas) -> dict:
    sha = hashlib.sha256(cuerpo).hexdigest()
    entrada = {"url": URL.format(anio, mes), "file": f"files/{sha[:16]}.txt", "sha256": sha, **mas}
    return {"peru-indice": json.dumps({"entries": [{"url": "https://otra.pe/"}, entrada]}), "clinicas-camas.csv": cuerpo}


def lee(cuerpo: bytes | None = None, ahora: str = AHORA, estado: dict | None = None, **mas):
    return con(ext_clinicas.camas, rama(cuerpo or archivo(), **mas), ahora, estado)


def test_suma_las_camas_de_los_privados_sin_los_dos_de_essalud():
    ids, lectura, _ = lee()
    assert {k.split(":")[1]: i["valor"] for k, i in ids.items()} == {"PE": 43 + 30 + 147 + 186 + 3, "15": 147 + 186 + 3, "20": 43 + 30}
    assert ids["clinicas-camas:PE"]["nombre"] == "Camas en 5 establecimientos privados, noviembre de 2026"
    assert ids["clinicas-camas:20"]["datosHasta"] == "2026-12-01T04:59:59Z" and ids["clinicas-camas:20"]["estado"] == "vigente"
    assert lectura.avisos == [] and lectura.detalle == "5 establecimientos privados, noviembre de 2026"


def test_los_dos_que_no_cuentan_estan_en_el_libro_de_essalud():
    hospitales = [h for red in ext_essalud.MIXTAS.values() for h in red]
    for nombre in ext_clinicas.DE_ESSALUD.values():
        assert any(nombre.split()[-1].lower() in h for h in hospitales)


@pytest.mark.parametrize("camas, cuenta", [("300", True), ("301", False), ("220601", False), ("-5", False), ("", False), ("1.5", False)])
def test_una_cantidad_imposible_no_se_cuenta_y_se_avisa(camas, cuenta):
    ids, lectura, _ = lee(archivo(fila(7, "PRIVADO", camas)))
    assert ids["clinicas-camas:20"]["valor"] == 73 + (300 if cuenta else 0)
    assert [a[0] for a in lectura.avisos] == ([] if cuenta else ["tablero-fila-ilegible"])
    assert cuenta or "00000007" in lectura.avisos[0][1]


@pytest.mark.parametrize("cuerpo, dice", [
    (MUESTRA, "incompleto"),
    (MUESTRA + b"".join(fila(n, "PRIVADO") for n in range(90, 590)), "incompleto"),
    (archivo(cambia=lambda b: b.replace(b"PRIVADO", b"PARTICULAR")), "incompleto"),
    (archivo(cambia=lambda b: b.replace(b"CA_CAMAS", b"CAMAS")), "la columna CA_CAMAS"),
    (archivo(fila(7, mes="10")), "de otro mes"),
    (archivo(fila(7, "PRIVADO"), fila(7, "PRIVADO")), "repite"),
    (archivo(b"2026;11;cortada\r\n"), "columnas de más o de menos"),
    (archivo(fila(7, "PRIVADO", "5", dep="ATLANTIDA")), "departamento desconocido"),
    (archivo(cambia=lambda b: b.decode().encode("latin-1")), "no se pudo leer"),
])
def test_un_archivo_que_cambio_no_da_camas(cuerpo, dice):
    with pytest.raises(FuenteCaida, match=dice):
        lee(cuerpo)


def test_el_mes_con_cero_delante_es_el_mismo():
    agosto = archivo(cambia=lambda b: b.replace(b"2026;11;", b"2026;08;"))
    assert lee(agosto, mes=8)[0]["clinicas-camas:PE"]["nombre"].endswith("agosto de 2026")


def test_se_toma_el_mes_mas_nuevo_que_llego():
    respuestas = rama(archivo())
    entradas = json.loads(respuestas["peru-indice"])["entries"]
    vieja = {"url": URL.format(2026, 9), "file": "files/otro.txt", "sha256": "x"}
    sin_archivo = {"url": URL.format(2026, 12), "error": "HTTP 503"}
    respuestas["peru-indice"] = json.dumps({"entries": [vieja, *entradas, sin_archivo]})
    assert "noviembre" in con(ext_clinicas.camas, respuestas, AHORA)[1].detalle


def test_el_archivo_se_baja_una_vez_y_si_falla_sigue_el_mes_anterior():
    estado: dict = {}
    lee(estado=estado)
    assert lee(estado=estado, ahora="2027-01-01T10:59:00Z")[2] == []
    assert lee(estado=estado, ahora="2027-01-01T11:00:00Z")[2] == ["peru-indice"]
    for ahora, pide in (("2027-01-20T05:00:00Z", ["peru-indice", "clinicas-camas.csv"]), ("2027-01-20T05:15:00Z", [])):
        ids, lectura, pedidos = lee(MUESTRA, ahora, estado, mes=12)
        assert pedidos == pide and ids["clinicas-camas:PE"]["valor"] == 409 and [a[0] for a in lectura.avisos] == ["tablero-fuente-caida"]
    _, lectura, _ = lee(archivo(fila(8)), "2027-01-20T12:00:00Z", estado, mes=10)
    assert "de un mes anterior" in lectura.avisos[0][1]


def test_si_el_recolector_conservo_una_copia_de_otra_noche_se_avisa():
    """La marca es la de ``peru_collector.carry_forward``. Se avisa en la primera lectura y con el archivo ya leído, y se calla cuando vuelve a bajar."""
    vieja = {"carried": True, "last_attempt": {"status": 503}}
    estado: dict = {}
    for ahora, mas, avisos in ((AHORA, vieja, 1), ("2027-01-01T12:00:00Z", {}, 0), ("2027-01-01T19:00:00Z", vieja, 1), ("2027-01-01T19:15:00Z", {}, 1)):
        ids, lectura, _ = lee(ahora=ahora, estado=estado, **mas)
        assert ids["clinicas-camas:PE"]["valor"] == 409 and ids["clinicas-camas:PE"]["estado"] == "vigente"
        assert [a[0] for a in lectura.avisos] == ["tablero-fuente-caida"] * avisos
        assert not avisos or "HTTP 503" in lectura.avisos[0][1]


def test_si_cambia_el_lector_se_vuelve_a_leer(monkeypatch):
    estado: dict = {}
    lee(estado=estado)
    monkeypatch.setattr(ext_clinicas, "lector", lambda: "otro")
    assert "clinicas-camas.csv" in lee(estado=estado)[2]


def test_no_mezcla_el_indice_de_una_noche_con_el_archivo_de_otra():
    with pytest.raises(FuenteCaida, match="misma noche"):
        con(ext_clinicas.camas, {**rama(archivo()), "clinicas-camas.csv": MUESTRA}, AHORA)
    with pytest.raises(FuenteCaida, match="no llegó"):
        con(ext_clinicas.camas, {"peru-indice": '{"entries": []}'}, AHORA)


@pytest.mark.parametrize("ahora, estado", [("2027-02-14T04:59:59Z", "vigente"), ("2027-02-14T05:00:01Z", "atrasado")])
def test_vence_a_los_75_dias(ahora, estado):
    assert lee(ahora=ahora)[0]["clinicas-camas:PE"]["estado"] == estado


def test_el_registro_le_dice_al_equipo_del_peru_que_baje_el_ultimo_mes(monkeypatch):
    """La regla pasa por el programa de allá: de la página toma el mes mayor, no el diccionario ni el mes 9."""
    fuente = next(s for s in registry.build()["sources"] if s["id"] == "susalud-recursos-2026")
    enlaces = "".join(f'<a href="{URL.format(2026, n)}">x</a>' for n in range(1, 12)) + '<a href="http://datos.susalud.gob.pe/sites/default/files/DICCIONARIO_TABLA_A_2026.pdf">'
    monkeypatch.setattr(peru_collector, "fetch", lambda cliente, url, espera: {"url": url, "espera": espera})
    salen = peru_collector.follow_links(None, {"url": fuente["url"], "status": 200, "body": enlaces.encode()}, fuente["follow"], set())
    assert [e["url"] for e in salen] == [URL.format(2026, 11)] and ext_clinicas._ARCHIVO.search(salen[0]["url"])


def test_el_robot_la_lee():
    assert ext_clinicas.LECTORES[0] in externo.LECTORES
