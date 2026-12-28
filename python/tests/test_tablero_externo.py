"""Documento externo del tablero: contrato, armazón y corte de la mañana. Los valores esperados se contaron a mano sobre
las respuestas archivadas del 24 de diciembre de 2026 (``docs/tablero/externo.md``)."""

from __future__ import annotations

import gzip
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso.tablero import ext_corte, ext_mtc, externo
from enso.tablero.ext_base import PERU, Contexto, FuenteCaida, Lectura, desde_iso, indicador, nivel, pedir_de

AQUI = Path(__file__).resolve().parent
FIXTURES = AQUI / "fixtures/tablero/externo"
CONTRATO = AQUI.parents[1] / "docs/tablero/contrato"
CORTE = "2026-12-24T15:00:00Z"

spec = importlib.util.spec_from_file_location("validar_contrato", CONTRATO / "validar.py")
validar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validar)


def corre(tmp_path, carpeta=FIXTURES, *extra) -> tuple[int, dict]:
    out = tmp_path / "doc.json"
    salida = externo.main(["--fixtures", str(carpeta), "--corte", CORTE, "--out", str(out),
                           "--estado", str(tmp_path / "estado.json"), *extra])
    return salida, json.loads(out.read_text(encoding="utf-8")) if out.exists() else {}


def por_id(doc: dict) -> dict[str, dict]:
    return {i["id"]: i for i in doc["indicadores"]}


# --- 1.0.1 ---------------------------------------------------------------------------------------------------------------

def test_el_validador_del_contrato_detecta_cada_dano():
    p = subprocess.run([sys.executable, str(CONTRATO / "validar.py"), "--prueba"], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout
    assert "58 de 58 comprobaciones bien" in p.stdout


# --- 1.0.2 ---------------------------------------------------------------------------------------------------------------

def test_documento_completo_cumple_el_contrato_y_cabe(tmp_path):
    reloj = time.monotonic()
    salida, doc = corre(tmp_path)
    assert salida == 0
    assert time.monotonic() - reloj < 20
    assert validar.validar("externo", doc) == []
    # La meta era 300 kB. Sin los distritos cuyo aviso difiere del de su provincia (519 ese día) se cumple a 6 kB; con
    # ellos pesa más, y sin ellos una agencia en amarillo saldría en rojo (docs/tablero/externo.md).
    assert (tmp_path / "doc.json").stat().st_size < 600_000


def test_un_documento_que_no_cabe_pierde_los_distritos_y_lo_dice(tmp_path, monkeypatch):
    _, entero = corre(tmp_path)
    monkeypatch.setattr(externo, "TOPE_BYTES", 400_000)
    reporte = tmp_path / "r.json"
    salida, corto = corre(tmp_path, FIXTURES, "--reporte", str(reporte))
    assert salida == 0
    fuera = set(por_id(entero)) - set(por_id(corto))
    assert len(fuera) == 519
    assert all(len(i) == len("aviso-lluvia:140101") for i in fuera)
    assert por_id(corto)["aviso-lluvia:1401"] == por_id(entero)["aviso-lluvia:1401"]
    assert validar.validar("externo", corto) == []
    assert [e["code"] for e in json.loads(reporte.read_text())["events"]] == [
        "tablero-fuente-caida",  # quebradas: el 24 de diciembre regía un aviso más nuevo que el que traía su capa
        "tablero-fuente-caida",  # vías: su tabla empezó el 27 de diciembre; el 24 solo estaba el libro
        "tablero-recortado"]


def _sin_dato(i: dict) -> bool:
    return i["estado"] == "sin_dato" and i["valor"] is None and bool(i["motivo"])


def _compara(antes: dict, despues: dict, fuente: str) -> None:
    a, d = por_id(antes), por_id(despues)
    assert set(a) == set(d)
    suyos = {k for k, i in a.items() if i["fuente"] == fuente}
    assert suyos
    assert all(_sin_dato(d[k]) for k in suyos)
    assert all(d[k] == a[k] for k in set(a) - suyos)


@pytest.mark.parametrize("archivo, fuente", [("umbrales", "senamhi-umbrales"), ("estaciones", "senamhi-rios"),
                                             ("avisos", "senamhi-avisos"), ("sonics-vial-2", "senamhi-sonics-vias")])
def test_sin_una_fuente_sus_indicadores_quedan_sin_dato_y_los_demas_no_cambian(tmp_path, archivo, fuente):
    _, antes = corre(tmp_path)
    copia = tmp_path / "copia"
    shutil.copytree(FIXTURES, copia)
    ruta = copia / archivo
    shutil.rmtree(ruta) if ruta.is_dir() else (copia / f"{archivo}.json.gz").unlink()
    salida, despues = corre(tmp_path, copia)
    assert salida == 0
    assert validar.validar("externo", despues) == []
    _compara(antes, despues, fuente)
    assert {f["id"]: f["estado"] for f in despues["fuentes"]}[fuente] == "error"


def test_sin_ninguna_fuente_sale_con_1_y_el_documento_lo_dice(tmp_path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    salida, doc = corre(tmp_path, vacia)
    assert salida == 1
    assert validar.validar("externo", doc) == []
    assert {i["estado"] for i in doc["indicadores"]} == {"sin_dato"}


def test_lo_que_no_puede_correr_sale_con_2(tmp_path):
    out = ["--out", str(tmp_path / "x.json")]
    assert externo.main(["--fixtures", str(tmp_path / "no-existe"), "--corte", CORTE, *out]) == 2
    assert externo.main(["--fixtures", str(FIXTURES), "--corte", "2026-12-24T15:00:00", *out]) == 2  # sin zona
    assert not (tmp_path / "x.json").exists()


def test_un_lector_que_se_rompe_no_tumba_el_documento(tmp_path):
    copia = tmp_path / "copia"
    shutil.copytree(FIXTURES, copia)
    datos = json.loads(gzip.decompress((copia / "embalses.json.gz").read_bytes()))
    datos["features"][0]["properties"]["nom_reservorio"] = None  # .title() sobre None: un error que nadie previó
    (copia / "embalses.json.gz").write_bytes(gzip.compress(json.dumps(datos).encode()))
    salida, doc = corre(tmp_path, copia, "--reporte", str(tmp_path / "r.json"))
    assert salida == 0
    assert validar.validar("externo", doc) == []
    eventos = json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["events"]
    assert ("tablero-lector-roto", "senamhi-embalses") in {(e["code"], e["source"]) for e in eventos}


# --- 1.0.3 ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("escala, original, rango", [
    ("sonics", "Nivel 1", 1), ("sonics", "Nivel 2", 2), ("sonics", "Nivel 3", 3),
    ("aviso", "Nivel 1", 0), ("aviso", "Nivel 2", 1), ("aviso", "Nivel 3", 2), ("aviso", "Nivel 4", 3), ("aviso", 4, 3),
    ("estacion", -1, None), ("estacion", 0, 0), ("estacion", 1, 1), ("estacion", 2, 2), ("estacion", 3, 3)])
def test_cada_escala_llega_al_mismo_rango(escala, original, rango):
    n = nivel(escala, original)
    assert n["rango"] == rango
    assert n["original"] == original


@pytest.mark.parametrize("escala, original", [("sonics", "Nivel 4"), ("sonics", "Nivel 0"), ("aviso", "Nivel 5"),
                                              ("aviso", 0), ("estacion", 4), ("estacion", None), ("estacion", True),
                                              ("aviso", "ORANGE")])
def test_un_nivel_fuera_de_la_escala_no_se_adivina(escala, original):
    with pytest.raises(FuenteCaida):
        nivel(escala, original)


# --- 1.5.1 ---------------------------------------------------------------------------------------------------------------

def _utc(s: str) -> datetime:
    return desde_iso(s)


def test_el_corte_de_la_manana_cambia_a_las_07_00_de_lima():
    assert ext_corte.dia_vigente(_utc("2026-12-25T11:59:59Z")) == "2026-12-24"  # 06:59:59
    assert ext_corte.dia_vigente(_utc("2026-12-25T12:00:00Z")) == "2026-12-25"  # 07:00:00
    assert ext_corte.dia_vigente(_utc("2026-12-26T03:00:00Z")) == "2026-12-25"  # 22:00 del mismo día


def _uno(valor, hasta="2026-12-24T12:00:00Z") -> dict:
    return {"id": "x:PE", "valor": valor, "datosHasta": hasta if valor is not None else None}


def test_anterior_es_el_amanecer_de_ayer_y_queda_congelado():
    estado: dict = {}
    dia = _utc("2026-12-24T12:05:00Z")  # 07:05 del 24
    assert ext_corte.congela(estado, [_uno(3)], dia) is True
    assert ext_corte.congela(estado, [_uno(9)], dia + timedelta(hours=1)) is False  # las 08:05 no lo pisan
    antes, despues = _uno(5), _uno(5)
    ext_corte.compara(estado, [antes], _utc("2026-12-25T11:59:00Z"))  # 06:59: el corte vigente aún es el del 24
    assert antes["anterior"] is None  # y del 23 no hay
    ext_corte.compara(estado, [despues], _utc("2026-12-25T12:00:00Z"))
    assert despues["anterior"] == {"valor": 3, "datosHasta": "2026-12-24T12:00:00Z"}


def test_un_dia_sin_corte_no_se_reemplaza_con_otro():
    estado: dict = {}
    assert ext_corte.congela(estado, [_uno(3)], _utc("2026-12-24T14:59:59Z")) is True  # 09:59:59: aún vale
    assert ext_corte.congela({}, [_uno(3)], _utc("2026-12-24T15:00:00Z")) is False  # 10:00
    fila = _uno(5)
    ext_corte.compara(estado, [fila], _utc("2026-12-26T13:00:00Z"))  # el 25 no hubo corte: el del 24 no es «ayer»
    assert fila["anterior"] is None


def test_un_hueco_no_se_congela_como_cero():
    estado: dict = {}
    ext_corte.congela(estado, [_uno(None)], _utc("2026-12-24T12:05:00Z"))
    assert estado["cortes"] == {"2026-12-24": {}}


def test_la_memoria_rota_no_detiene_la_corrida(tmp_path):
    (tmp_path / "estado.json").write_text('{"cortes": {"2026-', encoding="utf-8")
    salida, doc = corre(tmp_path)
    assert salida == 0 and validar.validar("externo", doc) == []


def contexto(ahora: str, carpeta: Path = FIXTURES, estado: dict | None = None) -> Contexto:
    if estado is None:
        estado = json.loads((FIXTURES / "estado-inicial.json").read_text(encoding="utf-8"))
    return Contexto(_utc(ahora).astimezone(timezone.utc), pedir_de(carpeta), estado)


@pytest.mark.parametrize("minutos, estado", [(15, "ok"), (16, "error")])
def test_ninguna_fuente_manda_una_hora_futura(minutos, estado):
    """El contrato rechaza el documento entero por una sola hora futura: se acota aquí, fuente por fuente."""
    ahora = desde_iso("2026-12-24T12:00:00Z")
    fuente, hasta = ext_mtc.MTC, ahora + timedelta(minutes=minutos)

    def lector(_):
        return Lectura([indicador("x:PE", "transporte", "X", "u", fuente, dict(PERU), 1, hasta)], hasta)
    ficha, filas, _ = externo.lee_fuente(fuente, lector, contexto("2026-12-24T12:00:00Z"))
    assert ficha["estado"] == estado
    assert {ficha["datosHasta"], *(i["datosHasta"] for i in filas)} == {"2026-12-24T12:00:00Z" if estado == "ok" else None}
