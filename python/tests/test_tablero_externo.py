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

from enso.tablero import ext_corte, ext_mtc, ext_publico, ext_senamhi, externo
from enso.tablero.ext_base import (PERU, Contexto, FuenteCaida, Lectura, ambito, desde_iso, distritos, indicador, nivel, numero,
                                   pedir_de)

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
    assert "108 de 108 comprobaciones bien" in p.stdout


# --- 1.0.2 ---------------------------------------------------------------------------------------------------------------

def test_documento_completo_cumple_el_contrato_y_cabe(tmp_path):
    reloj = time.monotonic()
    salida, doc = corre(tmp_path)
    assert salida == 0
    assert time.monotonic() - reloj < 20
    assert validar.validar("externo", doc) == []
    # La meta era 300 kB. Sin los distritos cuyo aviso difiere del de su provincia (519 ese día) se cumple a 6 kB; con
    # ellos pesa más, y sin ellos una agencia en amarillo saldría en rojo (docs/tablero/externo.md).
    # Eran 599 kB; las muertes por toda causa, con una fila por departamento, suman 13, y lo dicho por autoridades, hasta 15 titulares, 6, y los cortes de luz, 11. El informe del Chira Piura, con 28 filas, suma 15. Sin los campos vacíos son 557 kB. La ingesta acepta 1,5 MB.
    # Sin el nombre de la escala en cada fila, que ninguna pantalla lee, pasa de 580 a 536 kB: el tope baja de 580 a 560, y queda sitio para lo que siga. Las camas de EsSalud, con 26 filas, suman 9.
    assert (tmp_path / "doc.json").stat().st_size < 560_000


def test_un_documento_que_no_cabe_pierde_los_distritos_y_lo_dice(tmp_path, monkeypatch):
    _, entero = corre(tmp_path)
    monkeypatch.setattr(externo, "TOPE_BYTES", 300_000)
    reporte = tmp_path / "r.json"
    salida, corto = corre(tmp_path, FIXTURES, "--reporte", str(reporte))
    assert salida == 0
    fuera = set(por_id(entero)) - set(por_id(corto))
    assert len(fuera) == 519
    assert all(len(i) == len("aviso-lluvia:140101") for i in fuera)
    assert por_id(corto)["aviso-lluvia:1401"] == por_id(entero)["aviso-lluvia:1401"]
    assert validar.validar("externo", corto) == []
    assert [e["code"] for e in json.loads(reporte.read_text())["events"]] == [
        "tablero-fuente-caida",  # lo sumado desde noviembre: el 24 no existían las tablas de luz ni de vías
        "tablero-fuente-caida",  # quebradas: el 24 de diciembre regía un aviso más nuevo que el que traía su capa
        "tablero-edicion-pendiente",  # el PECHP: sus informes viejos no están en las capturas
        "tablero-fuente-caida",  # vías: su tabla empezó el 27 de diciembre; el 24 solo estaba el libro
        "tablero-fuente-caida",  # vías: la página de los reportes de la noche se lee desde el 29
        "tablero-fuente-caida",  # los precios diarios tienen sus propias respuestas archivadas, del 28
        *["tablero-fuente-caida"] * 5,  # las cuatro salas del CDC y las camas se leen desde el 28: aquí, sus boletines
        "tablero-primera-lectura",
        "tablero-fuente-caida",  # los reportes del COEN tienen sus propias respuestas archivadas
        *["tablero-fuente-caida"] * 3,  # la ayuda en alimentos y el satélite, también
        "tablero-fuente-caida",  # las camas de las clínicas tienen sus propias filas: el equipo del Perú todavía no traía su archivo
        "tablero-fuente-caida",  # las lagunas tienen sus propias respuestas archivadas, del 29
        "tablero-fila-ilegible",  # la 221 termina una emergencia de gas natural que la búsqueda del MINEM nunca mostró empezar
        "tablero-fuente-caida",  # las notas de abastecimiento de OSINERGMIN y del MINEM no están en las capturas
        "tablero-recortado"]


def _con_quebradas(entero: dict, cuantos: int) -> dict:
    """El mismo documento con un aviso de quebradas en ``cuantos`` distritos: el 28 de diciembre fueron 733."""
    doc = json.loads(json.dumps(entero))
    doc["indicadores"] += [
        indicador(f"aviso-quebradas:{c}", "quebradas", "Aviso de quebradas", "nivel", ext_senamhi.QUEBRADAS, ambito(c), 2 + n % 3,
                  desde_iso("2026-12-24T05:00:00Z"), nivel_=nivel("aviso", f"Nivel {2 + n % 3}")) for n, c in enumerate(distritos()[:cuantos])]
    return doc


def _peor_por_provincia(ids) -> dict[str, int]:
    out: dict[str, int] = {}
    for i, f in ids.items():
        if i.startswith("aviso-lluvia:") and len(i) == len("aviso-lluvia:010101"):
            out[i[:-2]] = max(out.get(i[:-2], 0), f["valor"])
    return out


def _pesan_sus_distritos(ids: dict, provincia: str) -> int:
    return externo._pesa([f for i, f in ids.items() if i.startswith(provincia) and len(i) == len(provincia) + 2])


def test_solo_se_quitan_las_provincias_que_hagan_falta_y_las_de_aviso_mas_bajo(tmp_path, monkeypatch):
    monkeypatch.setattr(externo, "TOPE_BYTES", 1_000_000)
    _, entero = corre(tmp_path)
    doc = _con_quebradas(entero, 1500)
    lleno = por_id(doc)
    externo.recorta(doc, [])
    assert externo._pesa(doc) <= externo.TOPE_BYTES
    antes, quedan = _peor_por_provincia(por_id(entero)), _peor_por_provincia(por_id(doc))
    perdidas = {p: v for p, v in antes.items() if p not in quedan}
    assert perdidas and quedan and all(antes[p] == v for p, v in quedan.items()), "una provincia se quita entera o no se toca"
    assert max(perdidas.values()) <= min(quedan.values())
    ultima = max(perdidas, key=lambda p: (perdidas[p], p))
    justo = externo.TOPE_BYTES - 400  # ``recorta`` guarda 400 para decir lo que quitó
    assert externo._pesa(doc) + _pesan_sus_distritos(lleno, ultima) > justo, "se quita lo justo: con la última provincia ya no cabía"


def test_con_quebradas_en_todo_el_pais_ninguna_sede_se_queda_sin_aviso(tmp_path, monkeypatch):
    monkeypatch.setattr(externo, "TOPE_BYTES", 1_000_000)
    doc = _con_quebradas(corre(tmp_path)[1], 1800)
    antes = {i: f["valor"] for i, f in por_id(doc).items() if i.startswith("aviso-quebradas:")}
    externo.recorta(doc, [])
    assert externo._pesa(doc) <= externo.TOPE_BYTES
    assert validar.validar("externo", doc) == []
    ids = por_id(doc)
    assert any(len(i) == len("aviso-quebradas:0101") for i in ids)
    for i, valor in antes.items():
        assert (ids.get(i) or ids[i[:-2]])["valor"] >= valor, i


@pytest.mark.parametrize("familia", ["aviso-lluvia", "aviso-quebradas"])
def test_un_aviso_que_no_llego_tambien_se_recorta(tmp_path, monkeypatch, familia):
    """Si la fuente falla, sus distritos siguen en la lista sin dato: ordenar por nivel detenía la corrida entera."""
    monkeypatch.setattr(externo, "TOPE_BYTES", 1_000_000)
    doc = _con_quebradas(corre(tmp_path)[1], 1800)
    for i in doc["indicadores"]:
        if i["id"].startswith(familia + ":"):
            i |= {"valor": None, "nivel": None, "datosHasta": None, "estado": "sin_dato", "motivo": "SENAMHI: no respondió a tiempo"}
    externo.recorta(doc, [])
    assert externo._pesa(doc) <= externo.TOPE_BYTES and validar.validar("externo", doc) == []
    suyos = [i for i in doc["indicadores"] if i["id"].startswith(familia + ":")]
    assert suyos and all(i["estado"] == "sin_dato" for i in suyos), "sin dato no se vuelve «sin aviso»"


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


def test_las_muertes_no_se_comparan_con_ayer():
    """Las de los últimos días siempre están incompletas, y al cambiar de mes la misma fila habla de otro."""
    estado: dict = {}
    muertes = {"id": "defunciones-cambio:PE", "valor": 20, "datosHasta": "2026-12-01T05:00:00Z"}
    ext_corte.congela(estado, [_uno(3), muertes], _utc("2026-12-24T12:05:00Z"))
    assert list(estado["cortes"]["2026-12-24"]) == ["x:PE"]
    ext_corte.compara(estado, [muertes], _utc("2026-12-25T12:05:00Z"))
    assert muertes["anterior"] is None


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


@pytest.mark.parametrize("malo", [float("inf"), float("-inf"), float("nan"), 1e15, -1e15, 10**400, True, "12", None])
def test_lo_que_no_es_un_numero_de_verdad_no_entra(malo):
    """``json`` de Python lee ``Infinity`` y lo escribiría igual: la ingesta rechazaría el documento entero."""
    with pytest.raises(FuenteCaida):
        numero(malo, "casos")
    assert numero(999_999_999_999_999, "casos") == 999_999_999_999_999 and numero(-0.5, "casos") == -0.5


def test_un_motivo_enorme_no_pasa_al_documento():
    """El motivo se repite en cada indicador de la fuente: lo que mandó ella no decide cuánto pesa el tablero."""
    fuente = ext_mtc.MTC

    def lector(_):
        raise FuenteCaida("llegó\n\n  " + "x" * 40_000)
    ctx = contexto("2026-12-24T12:00:00Z")
    ctx.estado["catalogo"] = {fuente.id: [["x:PE", "transporte", "X", "u", dict(PERU), "https://ejemplo.pe"]]}
    ficha, filas, eventos = externo.lee_fuente(fuente, lector, ctx)
    assert ficha["detalle"] == "llegó " + "x" * 394
    assert len(filas) == 1 and len(eventos) == 1
    textos = [ficha["detalle"], eventos[0]["message"], *(str(v) for v in filas[0].values())]
    assert max(map(len, textos)) < 500 and not any("\n" in t for t in textos)


def test_un_aviso_enorme_de_un_lector_tampoco():
    ahora = desde_iso("2026-12-24T12:00:00Z")

    def lector(_):
        fila = indicador("x:PE", "transporte", "X", "u", ext_mtc.MTC, dict(PERU), 1, ahora)
        return Lectura([fila], ahora, avisos=[("raro", "a\n" * 9_000)])
    _, _, eventos = externo.lee_fuente(ext_mtc.MTC, lector, contexto("2026-12-24T12:00:00Z"))
    assert [e["message"] for e in eventos] == ["a " * 200]


def test_si_el_enfen_no_responde_se_sigue_sabiendo_que_comunicado_era():
    """Solo a las muertes se les quitan las cifras del nombre: aquí el paréntesis dice de qué documento se habla."""
    def lector(_):
        raise FuenteCaida("no respondió a tiempo")
    ctx = contexto("2026-12-24T15:00:00Z")
    [(fuente, lee)] = [(f, lee) for f, lee in externo.LECTORES if f.id == "enfen"]
    [antes] = externo.lee_fuente(fuente, lee, ctx)[1]
    [hueco] = externo.lee_fuente(fuente, lector, ctx)[1]
    assert hueco["valor"] is None and hueco["nombre"] == antes["nombre"] and "(comunicado N.° 22-2026)" in hueco["nombre"]


def test_un_caracter_que_no_se_puede_escribir_no_borra_la_memoria(tmp_path):
    """``"\\ud800"`` es JSON válido y no existe en UTF-8: al guardar la memoria se perdía la de todas las fuentes."""
    ctx = contexto("2026-12-24T15:00:00Z")

    def lector(_):
        ctx.estado["defunciones"] = {"falla": [str(exc := FuenteCaida("no se sabe leer", "ValueError: \ud800")), exc.tecnico]}
        raise exc
    _, _, eventos = externo.lee_fuente(ext_mtc.MTC, lector, ctx)
    for escrito in (ctx.estado, eventos):
        (tmp_path / "e.json").write_text(json.dumps(escrito, ensure_ascii=False), encoding="utf-8")
        assert "\\\\ud800" in (tmp_path / "e.json").read_text(encoding="utf-8")


def test_las_muertes_se_piden_despues_del_dengue():
    """El dengue hace falta cada semana en la misma fila; las muertes cambian una vez al día y pueden esperar."""
    orden = [f.id for f, _ in externo.LECTORES]
    assert orden.index("defunciones") > orden.index("cdc-dengue")


def _corto(doc: dict) -> dict:
    """``tablero-externo/2``: el mismo documento sin sus campos vacíos ni el nombre de cada escala, escrito aparte del código."""
    vacios = {"denominador", "nivel", "motivo", "anterior", "enlace"}
    filas = json.loads(json.dumps(doc["indicadores"]))
    for i in filas:
        (i.get("nivel") or {}).pop("escala", None)
    return {**doc, "schema": "tablero-externo/2", "indicadores": [{k: v for k, v in i.items() if v is not None or k not in vacios} for i in filas]}


def test_la_forma_corta_cumple_el_contrato_y_deja_igual_la_parte_publica():
    doc = json.loads((CONTRATO / "ejemplos/externo.json").read_text(encoding="utf-8"))
    corto = _corto(doc)
    assert validar.validar("externo", corto) == [] and any("motivo" not in i for i in corto["indicadores"])
    assert validar.validar("externo", {**corto, "schema": "tablero-externo/1"})[0].startswith("ESQUEMA"), "la larga sigue pidiéndolos todos"
    assert ext_publico.parte(corto) == ext_publico.parte(doc)


def test_en_la_forma_corta_un_hueco_sin_motivo_se_rechaza():
    corto = _corto(json.loads((CONTRATO / "ejemplos/externo.json").read_text(encoding="utf-8")))
    roto = next(i for i in corto["indicadores"] if i["estado"] != "vigente")
    del roto["motivo"]
    assert [f[:2] for f in validar.validar("externo", corto)] == ["E2"]
    sin_valor = {**corto, "indicadores": [{k: v for k, v in i.items() if k != "valor"} for i in corto["indicadores"]]}
    assert validar.validar("externo", sin_valor)[0].startswith("ESQUEMA")


def test_el_robot_no_escribe_los_campos_vacios_y_no_pierde_nada_mas(tmp_path, monkeypatch):
    _, doc = corre(tmp_path)
    monkeypatch.setattr(externo, "_sin_vacios", lambda filas: filas)
    _, con_vacios = corre(tmp_path / "otro")
    assert doc["schema"] == "tablero-externo/2" and doc == _corto(con_vacios)
    assert any(i["valor"] is None for i in doc["indicadores"]), "que falte un dato se escribe"


def test_el_tope_se_mide_sin_los_campos_vacios(tmp_path, monkeypatch):
    """Midiendo los vacíos se quitaban distritos que sí cabían."""
    _, doc = corre(tmp_path)
    monkeypatch.setattr(externo, "TOPE_BYTES", externo._pesa(doc) + 100)
    assert corre(tmp_path / "otro")[1] == doc
