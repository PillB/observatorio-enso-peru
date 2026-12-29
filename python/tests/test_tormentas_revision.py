"""Tormentas en una computadora: lo que encontró quien revisó el programa sin haberlo escrito (docs/ROUNDS.md). Cada prueba repite una falla que
la primera versión tenía: algo dañado, lento o fuera de lugar que detenía el pronóstico, trababa la cuenta o decía lo que no era."""

from __future__ import annotations

import json
import re
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

httpx = pytest.importorskip("httpx")
np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso import disco  # noqa: E402
from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import ambiente, archivo, ciclo, comprueba, ecmwf, gfs, goes, reconstruye, vuelta  # noqa: E402
from enso.tormentas.intentos import Intentos  # noqa: E402
from tests.test_tormentas_apagada import Rapida, _lineas, liviana  # noqa: E402,F401 — ``liviana`` es un fixture
from tests.test_tormentas_comprobacion import AHORA, dias_con, pronostico  # noqa: E402
from tests.test_tormentas_equipo import Mac  # noqa: E402
from tests.test_tormentas_fuentes import nc  # noqa: E402
from tools import tormentas_equipo as te  # noqa: E402

UTC = timezone.utc
AYER = date(2026, 12, 23)
CALIENTE = "2026-12-24T22:10:00Z"  # la última imagen de estas pruebas


@pytest.fixture
def sin_tope(liviana, monkeypatch) -> Mac:  # noqa: F811
    """Contar un día pide 187 imágenes: con el tope de verdad son dos días, y casi nada de esto depende de él."""
    monkeypatch.setattr(reconstruye, "TOPE", 10_000)
    return liviana


def _guarda(mac: Mac, *horas: datetime) -> Path:
    for h in horas:
        archivo.guardar(mac.raiz / "datos", pronostico(h))
    return mac.raiz / "datos"


def _de(dia: int, *horas: int) -> list[datetime]:
    return [datetime(2026, 12, dia, h, tzinfo=UTC) for h in horas]


def _con_disco(mac: Mac) -> Path:
    (mac.raiz / "USB").mkdir()
    mac.estado["disco"] = disco.elige(mac.raiz / "USB", "Tormentas")
    return mac.raiz / "USB/Tormentas"


def _contados(n: int) -> list[str]:
    """``n`` días de noviembre ya contados, como los escribe el programa."""
    return [comprueba.sella(x) for x in dias_con(40, 0.2, n)]


# --- 1. La única copia de los aciertos ---------------------------------------------------------------------------------

DANOS = {"nueva": lambda todos: [], "cortada": lambda todos: [*todos[:9], todos[9][:-40]], "ceros": lambda todos: ["\0" * 60],
         "faltan": lambda todos: todos[:3] + todos[20:]}


@pytest.mark.parametrize("aqui", DANOS)
@pytest.mark.parametrize("cual", [".", reconstruye.CARPETA])
def test_la_cuenta_danada_o_perdida_se_recupera_del_disco_y_nunca_lo_pisa(liviana, aqui, cual):  # noqa: F811
    todos, externo, datos = _contados(29), _con_disco(liviana) / cual, liviana.raiz / "datos" / cual
    for carpeta, lineas in ((externo, todos), (datos, DANOS[aqui](todos))):
        disco.escribe(carpeta / comprueba.NOMBRE, "".join(f"{x}\n" for x in lineas).encode())
    e = liviana.da()
    assert e["fallas"] == [] and "se recuperaron del disco externo" in " ".join(e["avisos"])
    alla = (externo / comprueba.NOMBRE).read_text().splitlines()
    assert (datos / comprueba.NOMBRE).read_text().splitlines() == alla and set(todos) <= set(alla)
    assert {x["dia"] for x in comprueba.leer(datos)} >= {json.loads(x)["dia"] for x in todos}


def test_si_un_dia_no_es_igual_en_los_dos_lados_vale_el_del_disco(tmp_path):
    """Lo contado no se cambia, y el del disco se guardó antes."""
    uno, dos, tres = _contados(3)
    otro = comprueba.sella({**dias_con(40, 0.2, 2)[1], "emitidos": 2})
    disco.escribe(tmp_path / "a" / comprueba.NOMBRE, f"{uno}\n{dos}\n".encode())
    disco.escribe(tmp_path / "b" / comprueba.NOMBRE, f"{tres}\n{otro}\n".encode())
    assert comprueba.respalda(tmp_path / "a", tmp_path / "b") == 1
    for c in ("a", "b"):
        assert (tmp_path / c / comprueba.NOMBRE).read_text().splitlines() == [uno, otro, tres]


@pytest.mark.parametrize("danadas, del_disco, quedan", [
    (["\0"], [2], 0), (["\0", "\1"], [2], 2), (['{"v":1,"dia":"2026-11-02","emi'], [2], 0), (['{"v":1,"dia":"2026-11-04","emi'], [2], 1),
    (["\0", '{"v":1,"dia":"2026-11-02","emi'], [2], 2), (["\0", '{"v":1,"dia":"2026-11-02","emi'], [2, 3], 0)])
def test_las_lineas_danadas_se_apartan_hasta_que_se_recupera_su_dia(tmp_path, danadas, del_disco, quedan):
    """La cuenta queda limpia en los dos lados. Mientras no se sepa qué días eran, no se puede decir que esos estuvo callada."""
    todos = _contados(4)
    disco.escribe(tmp_path / "a" / comprueba.NOMBRE, "\n".join([todos[0], *danadas]).encode())
    disco.escribe(tmp_path / "b" / comprueba.NOMBRE, "\n".join(todos[d - 1] for d in del_disco).encode())
    comprueba.respalda(tmp_path / "a", tmp_path / "b")
    for c in ("a", "b"):
        assert (tmp_path / c / comprueba.NOMBRE).read_text().splitlines() == [todos[0], *(todos[d - 1] for d in del_disco)]
    assert len(comprueba._lineas(tmp_path / "a", comprueba.DANADAS)) == quedan and comprueba._lineas(tmp_path / "b", comprueba.DANADAS) == []


def test_a_lo_que_dejo_la_primera_version_se_le_pone_huella_en_la_primera_vuelta(liviana):  # noqa: F811
    """Sin disco externo también. Lo dañado se aparta en la misma vuelta, y se dice una sola vez."""
    vieja = {k: v for k, v in dias_con(40, 0.2, 1)[0].items() if k != "recibidos"}
    cuenta = liviana.raiz / "datos" / comprueba.NOMBRE
    disco.escribe(cuenta, (json.dumps(vieja) + '\n{"v": 1, "d').encode())
    dicho = "comprobacion.jsonl: 1 líneas dañadas, apartadas en comprobacion.danadas"
    assert dicho in liviana.da()["avisos"]
    assert cuenta.read_text().splitlines()[0] == comprueba.sella({"recibidos": 0, **vieja})
    assert (cuenta.parent / comprueba.DANADAS).read_text() == '{"v": 1, "d\n' and '"v": 1' not in cuenta.read_text()
    assert dicho not in liviana.da(15)["avisos"]
    disco.escribe(cuenta, cuenta.read_bytes() + b"otra\n")
    liviana.da(15)
    assert (cuenta.parent / comprueba.DANADAS).read_text().splitlines() == ['{"v": 1, "d', "otra"]


def test_en_una_vuelta_cada_dia_de_la_cuenta_se_revisa_una_sola_vez(tmp_path, monkeypatch):
    """La vuelta la lee unas trece veces. Con un año de cuenta, revisarla entera cada vez eran segundos de cálculo, cada 15 minutos."""
    aqui, alla, vistas = tmp_path / "aqui", tmp_path / "alla", []
    revisa = comprueba._revisa_forma
    monkeypatch.setattr(comprueba, "_revisa_forma", lambda x: vistas.append(x["dia"]) or revisa(x))
    dias = [f"{date(2025, 12, 1) + timedelta(days=n)}" for n in range(365)]
    for c in (aqui, alla):
        disco.escribe(c / comprueba.NOMBRE, "".join(comprueba.sella({**dias_con(17, 0.3, 1)[0], "dia": d}) + "\n" for d in dias).encode())
    comprueba.respalda(aqui, alla)
    for _ in range(3):
        assert [x["dia"] for x in comprueba.leer(aqui)] == dias
        comprueba.pendientes(aqui, datetime(2026, 12, 2, tzinfo=UTC))
    assert sorted(vistas) == dias


def test_una_linea_de_otra_version_queda_como_esta(tmp_path):
    """Este programa no sabe qué trae: si le pusiera su huella, diría que la revisó."""
    otra = json.dumps({**dias_con(40, 0.2, 1)[0], "v": comprueba.VERSION + 1})
    disco.escribe(tmp_path / comprueba.NOMBRE, otra.encode())
    assert comprueba.sanea(tmp_path) == 0 and (tmp_path / comprueba.NOMBRE).read_text().splitlines() == [otra]


# --- 2. Un día malo no detiene la cuenta de los demás --------------------------------------------------------------------

def test_un_dia_de_imagenes_que_no_se_leen_no_se_baja_mil_veces_ni_traba_a_los_que_siguen(liviana, monkeypatch):  # noqa: F811
    """La NOAA publicó todas las del 23 y ninguna sirve. Ninguna se baja más de dos veces, y no las 40 que se intenta contar ese día."""
    mac, sirve = liviana, goes.leer

    def leer(contenido, clave):
        if "_s20261223" in clave:
            raise FuenteError(f"{clave}: solo 40 % de la malla tiene dato bueno")
        return sirve(contenido, clave)
    monkeypatch.setattr(goes, "leer", leer)
    datos, malas = _guarda(mac, *_de(22, 5), *_de(23, 5)), {}
    for _ in range(24 * 5):
        assert mac.pasa(60)["fallas"] == []
    for u in mac.noaa.pedidos:
        if "_s20261223" in u:
            malas[u] = malas.get(u, 0) + 1
    assert 33 <= len(malas) < 60 and set(malas.values()) <= {1, 2}  # con 33 malas ya no alcanzan, y no se piden las otras
    assert _lineas(datos).keys() == {f"2026-12-{d}" for d in (24, 25, 26, 27, 28)} and mac.estado["intentos"]["contar 2026-12-23"]["van"] > 20


@pytest.mark.parametrize("tarda_s, intentos, pedidas", [(0, 5, 40 * 5), (6, 5, 40 * 5), (100, 5, 8 * 5)])
def test_un_dia_que_la_noaa_lista_y_no_entrega_no_traba_a_los_que_siguen(liviana, tarda_s, intentos, pedidas):  # noqa: F811
    """Las del 23 dan 403, o 503 después de los reintentos, o la conexión se cuelga. No entregar no gasta el cupo del día, y con 33 que fallan ya
    no se piden las otras 111. A las tres horas se intenta otra vez."""
    mac, sirve, negadas = liviana, liviana.noaa.imagen, []

    def imagen(direccion):
        if direccion.endswith(".nc") and "_s20261223" in direccion:
            negadas.append(direccion)
            mac.hora += timedelta(seconds=tarda_s)
            raise FuenteError(f"{direccion}: HTTP 403")
        return sirve(direccion)
    mac.noaa.imagen = imagen
    datos = _guarda(mac, *_de(23, 5))
    fin = datetime(2026, 12, 25, 10, tzinfo=UTC)
    while mac.hora < fin:
        antes = mac.hora
        assert mac.pasa(15)["fallas"] == []
        mac.hora = antes + timedelta(minutes=15)
    assert "2026-12-24" in _lineas(datos) and "2026-12-23" not in _lineas(datos)
    assert intentos - 1 <= mac.estado["intentos"]["contar 2026-12-23"]["van"] <= intentos and len(negadas) <= pedidas


@pytest.mark.parametrize("hasta_las, alcanza", [("0350", True), ("0400", False)])
def test_con_una_de_cada_seis_que_falla_el_dia_se_cuenta_y_con_una_mas_ya_no_se_piden_las_otras(liviana, hasta_las, alcanza):  # noqa: F811
    """Son 144 y fallan las 24 o las 25 primeras. Si con 24 se dejara de pedir, faltarían las 120 que sirven."""
    pedidas, desde = [], datetime(2026, 12, 23, tzinfo=UTC)

    def imagen(direccion):
        if direccion.endswith(".nc"):
            pedidas.append(direccion)
            if re.search(r"_s\d{8}(\d{4})", direccion)[1] <= hasta_las:
                raise FuenteError("HTTP 503")
            time.sleep(0.002)  # una descarga de verdad tarda: así las que fallan se saben antes de pedir todas las demás
        return liviana.noaa.imagen(direccion)
    trae = ciclo.trae_del_pasado(ciclo.Red(imagen, liviana.noaa.modelo), lambda _: None)

    def del_dia():
        return trae(desde, desde + timedelta(hours=23, minutes=50), 144, 1 - 1 / comprueba.UNA_DE)
    if alcanza:
        assert len(del_dia()) == 120 and len(pedidas) == 144
        return
    with pytest.raises(FuenteError, match="de las 144 imágenes publicadas se pudieron leer"):
        del_dia()
    assert len(pedidas) < 60


def test_una_imagen_que_fallo_por_la_conexion_se_vuelve_a_bajar_y_con_otro_programa_tambien(tmp_path, monkeypatch):
    memoria, clave, avisos = goes.Memoria(tmp_path), Rapida.clave(AHORA.replace(minute=0)), []

    def baja(contenido):
        def trae(_):
            bajadas.append(1)
            if contenido is None:
                raise FuenteError("HTTP 503")
            return contenido
        return len(goes.bajar(trae, [clave], avisos.append, memoria=memoria))
    bajadas = []
    for _ in range(5):
        baja(None)  # no contestar no es una imagen mala
    assert len(bajadas) == 5
    for _ in range(3):
        baja(b"roto")
    assert len(bajadas) == 7 and "ya se bajó 2 veces" in avisos[-1]
    monkeypatch.setattr(goes, "_LECTOR", "otro")
    assert baja(nc(inicio=f"{AHORA:%Y-%m-%dT%H}:00:22Z")) == 1 and len(bajadas) == 8
    memoria.olvida(AHORA)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("inicio, sirve", [("2026-12-24T22:10:22.1Z", True), ("ayer", False), ("", False)])
def test_una_hora_escrita_de_otra_forma_es_una_imagen_mala_y_no_un_error_del_programa(inicio, sirve):
    clave = Rapida.clave(datetime(2026, 12, 24, 22, 10, tzinfo=UTC))
    if sirve:
        assert goes.leer(nc(inicio=inicio), clave).hora == datetime(2026, 12, 24, 22, 10, tzinfo=UTC)
    else:
        with pytest.raises(FuenteError, match="no se pudo leer .*ValueError"):
            goes.leer(nc(inicio=inicio), clave)


def test_un_nombre_raro_en_la_lista_no_esconde_a_los_demas(tmp_path):
    buena, raras = Rapida.clave(AHORA.replace(minute=0)), [f"{goes.CARPETA}/RRQPEF_x_g19_s202699992210_e1_c202612242211590.nc", f"{goes.CARPETA}/RRQPEF_nueva.nc"]
    lista = "<ListBucketResult>" + "".join(f"<Key>{k}</Key>" for k in (raras[0], buena, raras[1])) + "</ListBucketResult>"
    assert goes.leer_lista(lista) == {AHORA.replace(minute=0): buena}
    (tmp_path / "copia de algo.nc.npz").write_bytes(b"")
    goes.Memoria(tmp_path).olvida(AHORA)  # tampoco detiene la limpieza
    assert len(list(tmp_path.iterdir())) == 1


def test_un_dia_que_hace_fallar_al_programa_espera_y_los_demas_se_cuentan(sin_tope, monkeypatch):
    datos, sirve = _guarda(sin_tope, *_de(22, 5), *_de(23, 5)), comprueba.comprobar_dia
    monkeypatch.setattr(comprueba, "comprobar_dia", lambda c, dia, *a: {}["no está"] if dia.day == 22 else sirve(c, dia, *a))
    assert sin_tope.da()["contado"]["dia"] == "2026-12-23" and _lineas(datos).keys() == {"2026-12-23"}


@pytest.mark.parametrize("cual, lee", [("0500.npz", "read_bytes"), (archivo.HUELLAS, "read_text")])
def test_cuando_el_disco_no_entrega_un_pronostico_ese_dia_se_cuenta_despues(sin_tope, monkeypatch, cual, lee):
    """Un rato con el disco mal no puede dejar escrito para siempre que ese día no hubo pronósticos. Al final sí se cuenta sin ese."""
    datos, sirve = _guarda(sin_tope, *_de(23, 5, 6)), getattr(Path, lee)

    def falla(ruta, *a, **k):
        if ruta.name == cual and "/23/" in str(ruta):
            raise OSError(5, "Input/output error")
        return sirve(ruta, *a, **k)
    monkeypatch.setattr(Path, lee, falla)
    e = sin_tope.da()
    assert _lineas(datos) == {} and "Input/output error" in e["intentos"]["contar 2026-12-23"]["motivo"]
    dichos = []
    assert len(archivo.abrir_dia(datos, AYER, dichos.append)) == (1 if cual == "0500.npz" else 0) and "el disco no entregó" in dichos[0]
    monkeypatch.setattr(Path, lee, sirve)
    sin_tope.pasa(180)
    assert _lineas(datos)["2026-12-23"] == (2, 96)


# --- 3. Archivos dañados -------------------------------------------------------------------------------------------------

def test_un_bit_cambiado_en_la_cuenta_nunca_da_otro_numero():
    """Sin la huella, 132 de 836 cambios daban otra cuenta sin que nada lo notara, y 24 detenían el pronóstico."""
    (linea,), azar = _contados(1), np.random.default_rng(0)
    bueno, letras = comprueba._dia(linea), linea.encode()
    for lugar, bit in zip(azar.integers(0, len(letras), 1500), azar.integers(0, 8, 1500)):
        rota = bytearray(letras)
        rota[lugar] ^= 1 << int(bit)
        assert comprueba._dia(rota.decode("utf-8", "replace")) is None, (lugar, bit)
    assert bueno["dia"] == "2026-11-01" and comprueba._dia(linea) == bueno


@pytest.mark.parametrize("cambia", [{"emitidos": 1.5}, {"emitidos": -1}, {"dia": "2026-02-30"}, {"celdas": [[1]]}, {"crudas": "x"}, {"versiones": [1]}, {"mas": 1}, {"celdas": None}])
def test_una_linea_sin_huella_se_revisa_por_su_forma(cambia):
    """Las de la primera versión del programa no la llevan."""
    vieja = {k: v for k, v in dias_con(40, 0.2, 1)[0].items() if k != "recibidos"}
    assert comprueba._dia(json.dumps(vieja))["recibidos"] == 0 and comprueba._dia(json.dumps({**vieja, **cambia})) is None


@pytest.mark.parametrize("cual, fallas", [("borrador.json", 0), ("por-enviar.json", 0)])
@pytest.mark.parametrize("dano", ["", '{"imagen": {"ho', "[]", '{"imagen": null}'])
def test_un_documento_danado_en_la_carpeta_no_detiene_el_siguiente(liviana, cual, fallas, dano):  # noqa: F811
    (liviana.raiz / cual).write_text(dano)
    assert len(liviana.da()["fallas"]) == fallas and liviana.enviados == [CALIENTE]


def test_uno_por_enviar_que_no_se_entiende_se_dice_y_se_borra(liviana):  # noqa: F811
    liviana.da()
    (liviana.raiz / "por-enviar.json").write_text("{")
    assert "no se pudo enviar: JSONDecodeError" in liviana.da(minutos=1)["fallas"][0]
    assert liviana.da(minutos=1)["fallas"] == []


def test_sin_poder_guardar_el_estado_igual_calcula_envia_y_ordena(liviana):  # noqa: F811
    """El disco lleno, o algo raro con el nombre del estado."""
    _guarda(liviana, datetime(2026, 11, 20, 5, tzinfo=UTC))
    disco.escribe(liviana.raiz / "datos" / comprueba.NOMBRE, comprueba.sella({**dias_con(0, 0, 1)[0], "dia": "2026-11-20"}).encode())

    def guarda(_):
        raise OSError(28, "No space left on device")
    e = vuelta.Vuelta(liviana.raiz, liviana.red(), liviana.envia, {}, lambda: liviana.hora, liviana.esperas.append, guarda).corre()
    assert e["fallas"] == ["no se pudo guardar el estado: OSError: [Errno 28] No space left on device"] and liviana.enviados == [CALIENTE]
    assert date(2026, 11, 20) not in archivo.dias(liviana.raiz / "datos")


@pytest.mark.parametrize("estado", [{"viejas": {"dia": "2026-12-24", "imagenes": None}}, {"viejas": 3}, {"intentos": {"2026-12-23": 5}}, {"intentos": []},
                                    {"intentos": {"contar 2026-12-23": {"van": 1, "ultimo": "ayer", "motivo": ""}}}])
def test_un_estado_raro_o_de_la_version_anterior_no_detiene_nada(sin_tope, estado):
    _guarda(sin_tope, *_de(23, 5))
    sin_tope.estado = estado
    e = sin_tope.da()
    assert e["fallas"] == [] and sin_tope.enviados == [CALIENTE] and e["contado"]["dia"] == "2026-12-23" and e["intentos"] == {}


def test_si_el_disco_no_entrega_la_cuenta_el_pronostico_sale_y_la_cuenta_no_se_toca(liviana, monkeypatch):  # noqa: F811
    datos, lee = liviana.raiz / "datos", Path.read_text
    disco.escribe(datos / comprueba.NOMBRE, (escrito := "".join(f"{x}\n" for x in _contados(3)).encode()))

    def falla(ruta, *a, **k):
        if ruta.name == comprueba.NOMBRE:
            raise OSError(5, "Input/output error")
        return lee(ruta, *a, **k)
    monkeypatch.setattr(Path, "read_text", falla)
    e = liviana.da()
    assert liviana.enviados == [CALIENTE] and "el disco no entregó la cuenta" in " ".join(e["avisos"]) and all("Input/output" in f for f in e["fallas"])
    assert (datos / comprueba.NOMBRE).read_bytes() == escrito


@pytest.mark.parametrize("cuantos, quedan", [(20, 20), (21, 21), (150, 21)])
def test_cien_avisos_iguales_no_tapan_los_demas(liviana, cuantos, quedan):  # noqa: F811
    v = vuelta.Vuelta(liviana.raiz, liviana.red(), liviana.envia, {}, lambda: AHORA)
    v.avisos = ["imagen descartada"] * cuantos
    dicho = v._como_va()["avisos"]
    assert len(dicho) == quedan and dicho[-1] == ("imagen descartada" if cuantos == 20 else f"y {cuantos - 20} avisos más")


# --- 4. Con mala conexión ------------------------------------------------------------------------------------------------

def test_con_mala_conexion_el_pasado_no_quita_mas_de_cuatro_minutos_y_se_avanza_igual(sin_tope):
    """Cada imagen tarda 15 segundos. Contar un día pide 187: antes la vuelta pasaba de 40 minutos y el programa se mataba solo, sin anotar
    cuántas había bajado."""
    mac, datos, sirve, viejas, anotadas = sin_tope, _guarda(sin_tope, *_de(23, 5)), sin_tope.noaa.imagen, [], []

    def imagen(direccion):
        if direccion.endswith(".nc"):
            mac.hora += timedelta(seconds=15)
            viejas.extend([direccion] if goes._hora_de(direccion) < datetime(2026, 12, 24, 8, tzinfo=UTC) else [])
        return sirve(direccion)
    mac.noaa.imagen, vueltas = imagen, 0
    mac.hora, mac.noaa.ultima = (datetime(2026, 12, 24, 12, m, tzinfo=UTC) for m in (15, 0))  # todo en el mismo día: el tope es por día
    while "contado" not in mac.estado and vueltas < 20:
        antes, vueltas = mac.hora, vueltas + 1
        v = vuelta.Vuelta(mac.raiz, mac.red(), mac.envia, mac.estado, lambda: mac.hora, mac.esperas.append, lambda e: anotadas.append(e["viejas"]["imagenes"]))
        mac.estado = v.corre()
        assert mac.estado["fallas"] == [] and mac.hora - antes <= timedelta(seconds=7 * 15 + 4 * 60 + 4 * 15)
        mac.hora = antes + timedelta(minutes=15)
        mac.noaa.ultima = (mac.hora - timedelta(minutes=11)).replace(minute=(mac.hora - timedelta(minutes=11)).minute // 10 * 10)
    assert 10 <= vueltas <= 13 and _lineas(datos) == {"2026-12-23": (1, 96)} and len(viejas) == len(set(viejas)) >= 187
    assert sorted(set(anotadas)) == list(range(len(viejas) + 1))  # una por una: si la matan, lo bajado ya está anotado


def test_los_modelos_del_pasado_tampoco_se_piden_pasado_el_tiempo_y_no_se_da_por_que_no_estaban(sin_tope, monkeypatch):
    """Sin los modelos sale otro número: una hora que se quedó sin tiempo se deja para después, no se rehace a medias."""
    mac, pedidos = sin_tope, []
    datos = _guarda(mac, *_de(23, *range(23)))
    mac.da()  # cuenta el 23 y empieza a rehacer su última hora
    archivo.borra_dia(datos / reconstruye.CARPETA, AYER)
    (datos / reconstruye.CARPETA / comprueba.NOMBRE).unlink(missing_ok=True)

    def modelo(direccion, _tramo=None):
        pedidos.append(direccion)
        mac.hora += timedelta(minutes=5)
        raise FuenteError("HTTP 503")
    gasto = reconstruye.Gasto.de(None, lambda: mac.hora)
    gasto.empieza()
    assert reconstruye.avanza(datos, ciclo.Red(mac.noaa.imagen, modelo), gasto, Intentos(), print) is None
    assert len(pedidos) <= 6 and archivo.horas(datos / reconstruye.CARPETA, AYER) == []  # los que ya estaban en camino


def test_no_se_mata_una_vuelta_lenta_que_avanza_ni_se_espera_una_hora_a_una_trabada():
    """Lo más que puede durar una que anda: las tres pruebas a cada fuente, un cálculo con mala conexión y los cuatro minutos del pasado."""
    lenta = sum(vuelta.ESPERAS_S) + 15 * 60 + reconstruye.DURA.total_seconds()
    assert lenta + 10 * 60 < te.TRABADA_S < 3600


def test_varios_hilos_a_la_vez_no_pasan_del_tope(tmp_path):
    pedidas = []
    gasto = reconstruye.Gasto.de({"dia": "2026-12-24", "imagenes": 150}, lambda: AHORA)
    red = gasto.anota(ciclo.Red(lambda u: pedidas.append(u) or b"", None))
    with pytest.raises(reconstruye.Lleno):
        goes.bajar(red.imagen, [Rapida.clave(AHORA + goes.CADA * k) for k in range(50)], lambda _: None, hilos=16)
    assert len(pedidas) == 10 and gasto.deja() == {"dia": "2026-12-24", "imagenes": 160}


def test_si_falla_la_ultima_imagen_del_cupo_se_dice_por_que_fallo_y_queda_lugar_para_otra(tmp_path, monkeypatch):
    monkeypatch.setattr(reconstruye, "TOPE", 2)
    gasto, contesta = reconstruye.Gasto.de(None, lambda: AHORA), [b"", FuenteError("HTTP 503"), b""]

    def imagen(_):
        x = contesta.pop(0)
        if isinstance(x, Exception):
            raise x
        return x
    trae = gasto.anota(ciclo.Red(imagen, lambda *_: b"", goes.Memoria(tmp_path))).imagen
    trae("a.nc")
    with pytest.raises(FuenteError, match="HTTP 503"):
        trae("b.nc")
    trae("b.nc")
    with pytest.raises(reconstruye.Lleno):
        trae("c.nc")
    assert gasto.deja()["imagenes"] == 2 and contesta == []


def test_con_el_cupo_gastado_ese_dia_espera_tres_horas_sin_que_cuente_como_un_intento(liviana, monkeypatch):  # noqa: F811
    monkeypatch.setattr(reconstruye, "TOPE", 0)
    _guarda(liviana, *_de(23, 5))
    liviana.da()
    (x,) = liviana.estado["intentos"].values()
    assert x["van"] == 0 and "ya se bajaron las 0 imágenes viejas de hoy" in x["motivo"]
    for minutos, mira in ((15, False), (164, False), (1, True)):
        liviana.noaa.pedidos.clear()
        liviana.pasa(minutos)
        assert any("list-type" in u and "/2026/12/23/" in u for u in liviana.noaa.pedidos) == mira


def test_si_contar_uso_todo_el_tiempo_reconstruir_no_pierde_un_intento(sin_tope):
    datos = _guarda(sin_tope, *_de(23, 5))
    disco.escribe(datos / comprueba.NOMBRE, comprueba.sella({**dias_con(0, 0, 1)[0], "dia": "2026-12-23"}).encode())
    gasto, intentos = reconstruye.Gasto.de(None, lambda: AHORA), Intentos()
    gasto.hasta = AHORA
    assert reconstruye.avanza(datos, sin_tope.red(), gasto, intentos, print) is None and intentos.deja() == {} and sin_tope.noaa.pedidos == []


# --- 5. Calcular no es haber avisado ---------------------------------------------------------------------------------------

def test_lo_que_el_tablero_no_recibio_no_se_dice_como_publicado(liviana):  # noqa: F811
    """El tablero está caído las primeras cuatro horas del 25."""
    mac = liviana
    mac.pasa(30)
    for n in range(32 * 4):
        mac.caido = mac.hora < datetime(2026, 12, 25, 4, tzinfo=UTC)
        mac.pasa(15)
    (linea,) = [x for x in comprueba.leer(mac.raiz / "datos") if x["dia"] == "2026-12-25"]
    assert 90 <= linea["emitidos"] <= 96 and linea["emitidos"] - linea["recibidos"] in (14, 15, 16)
    assert mac.estado["contado"]["recibidos"] == linea["recibidos"] == sum(x.startswith("2026-12-25") for x in mac.enviados)


def test_a_los_21_dias_tambien_queda_cuales_se_recibieron(tmp_path):
    h = datetime(2026, 12, 2, 5, 10, tzinfo=UTC)
    archivo.guardar(tmp_path, pronostico(h))
    archivo.anota_envio(tmp_path, h, h + timedelta(minutes=20))
    archivo.anota_envio(tmp_path, h, h + timedelta(minutes=35))  # un corte lo envió dos veces: vale la primera
    archivo.poda(tmp_path, h + timedelta(days=40), {"2026-12-02"})
    with zipfile.ZipFile(archivo.guardados(tmp_path)[0]) as z:
        assert z.read(archivo.ENVIADOS) == b"0510 2026-12-02T05:30:00Z\n"
    assert not (tmp_path / "pronosticos/2026/12/02").exists()


# --- 6. Un modelo del tiempo que contesta cualquier cosa ---------------------------------------------------------------------

@pytest.mark.parametrize("contesta", [b"<html>Mantenimiento</html>", b"", b"GRIB\0\0\0\2" + bytes(90), b'{"param": "tp"}\n'])
def test_un_modelo_que_contesta_cualquier_cosa_es_como_si_no_estuviera(liviana, contesta):  # noqa: F811
    liviana.noaa.modelo = lambda _direccion, _tramo=None: contesta
    e = liviana.da()
    assert e["fallas"] == [] and liviana.enviados == [CALIENTE] and "modelos del tiempo que llegaron: ninguno" in " ".join(e["avisos"])


# --- 7. El espacio -----------------------------------------------------------------------------------------------------------

def _pesado(ruta: Path, bytes_: int) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("wb") as f:
        f.truncate(bytes_)  # dice que pesa eso y no ocupa nada


def test_la_vuelta_cumple_el_tope_y_antes_pasa_al_disco_lo_que_pueda(liviana, monkeypatch):  # noqa: F811
    datos = liviana.raiz / "datos"
    for d in (1, 2):
        _pesado(datos / f"dias/2026-11-0{d}.zip", 300_000_000)
    e = liviana.da()
    assert [z.name for z in archivo.guardados(datos)] == ["2026-11-02.zip"] and "los 1 días guardados más viejos" in " ".join(e["avisos"])
    externo = _con_disco(liviana)
    monkeypatch.setattr(disco, "copia", lambda de, a, _: a.touch())
    _pesado(datos / "dias/2026-11-03.zip", 300_000_000)
    e = liviana.da(minutos=15)
    assert archivo.guardados(datos) == [] and {z.name for z in externo.glob("*.zip")} == {"2026-11-02.zip", "2026-11-03.zip"}
    assert "se borraron" not in " ".join(e["avisos"])


def test_si_el_archivo_del_dia_no_quedo_bien_escrito_los_sueltos_siguen(tmp_path, monkeypatch):
    h = datetime(2026, 12, 2, 5, 10, tzinfo=UTC)
    archivo.guardar(tmp_path, pronostico(h))
    sirve = disco.al_disco

    def al_disco(f):
        f.seek(200)
        f.write(b"\0" * 9)  # el disco guardó otra cosa
        sirve(f)
    monkeypatch.setattr(disco, "al_disco", al_disco)
    with pytest.raises((OSError, zipfile.BadZipFile)):
        archivo.poda(tmp_path, h + timedelta(days=40), {"2026-12-02"})
    assert archivo.dias(tmp_path) == [h.date()] and archivo.guardados(tmp_path) == []


def test_un_dia_sin_contar_no_se_borra_aunque_sea_viejo(liviana):  # noqa: F811
    """La NOAA no contesta por ese día: se sigue intentando, y para contarlo hace falta el pronóstico."""
    sirve = liviana.noaa.imagen
    liviana.noaa.imagen = lambda u: b"<ListBucketResult></ListBucketResult>" if "/2026/11/2" in u else sirve(u)
    datos = _guarda(liviana, datetime(2026, 11, 20, 5, tzinfo=UTC))
    liviana.da()
    assert date(2026, 11, 20) in archivo.dias(datos) and _lineas(datos).keys() == {"2026-11-21"}


def test_con_el_disco_externo_lleno_se_dice_y_la_cuenta_se_copia_igual(sin_tope, monkeypatch):
    externo, datos = _con_disco(sin_tope), _guarda(sin_tope, *_de(23, 5))
    disco.escribe(datos / "dias/2026-11-01.zip", b"x")

    def llena(*_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(disco, "copia", llena)
    e = sin_tope.da()
    assert e["fallas"] == ["no se pudo pasar los días viejos al disco externo: OSError: [Errno 28] No space left on device"]
    assert (externo / comprueba.NOMBRE).read_bytes() == (datos / comprueba.NOMBRE).read_bytes() and len(archivo.guardados(datos)) == 1


def test_si_sacan_el_disco_en_medio_no_se_borra_lo_de_aqui(tmp_path, monkeypatch):
    """macOS quita la carpeta del disco, y el programa podría crear otra igual en esta computadora y creer que lo pasó."""
    (tmp_path / "USB").mkdir()
    externo = Path(disco.elige(tmp_path / "USB", "Tormentas")["ruta"])
    for d in (1, 2):
        disco.escribe(tmp_path / f"datos/dias/2026-11-0{d}.zip", b"x")
    sirve = disco.copia

    def copia(de, a, suma):
        sirve(de, a, suma)
        if de.stem.endswith("02"):
            (externo / disco.MARCA).unlink()
    monkeypatch.setattr(disco, "copia", copia)
    with pytest.raises(OSError, match="se desconectó el disco externo: 2026-11-02.zip sigue en esta computadora"):
        archivo.muda(tmp_path / "datos", externo)
    assert [z.stem for z in archivo.guardados(tmp_path / "datos")] == ["2026-11-02"]


# --- 8. Lo reconstruido usa solo lo que había -----------------------------------------------------------------------------------

def test_al_rehacer_una_hora_no_se_usa_una_imagen_que_se_creo_despues(liviana):  # noqa: F811
    """La de las 09:30 se creó nueve horas tarde, y la de las 09:40 se rehízo al día siguiente: a las 10:30 había otra."""
    hora, sirve = datetime(2026, 12, 23, 10, tzinfo=UTC), liviana.noaa.imagen

    def creada(clave: str, cuando: str) -> str:
        return re.sub(r"_c\d+", f"_c{cuando}000", clave)
    de_0930, de_0940 = Rapida.clave(hora - timedelta(minutes=30)), Rapida.clave(hora - timedelta(minutes=20))

    def imagen(direccion):
        x = sirve(direccion)
        if direccion.endswith("2026/12/23/09/"):
            x = x.replace(de_0930.encode(), creada(de_0930, "202612231900").encode())
            x = x.replace(b"</ListBucketResult>", f"<Key>{creada(de_0940, '202612241200')}</Key></ListBucketResult>".encode())
        return x
    liviana.noaa.imagen = imagen
    reconstruye.una_hora(liviana.raiz / "datos", liviana.red(), hora, lambda _: None)
    pedidas = [u.rsplit("/", 1)[-1] for u in liviana.noaa.pedidos if u.endswith(".nc")]
    assert len(pedidas) == 6 and de_0940.rsplit("/", 1)[-1] in pedidas and not any("_s202612230930" in u for u in pedidas)


@pytest.mark.parametrize("hora, del_gfs, del_ecmwf", [(16, "12", "06"), (17, "12", "06"), (11, "06", "00")])
def test_al_rehacer_una_hora_se_piden_los_modelos_que_ya_estaban_publicados(liviana, hora, del_gfs, del_ecmwf):  # noqa: F811
    """El GFS sale 5 horas después de su corrida y el IFS, 8; la hora se emite a la media. A las 16:30 ya estaba el GFS de las 06 y no el de las 12."""
    pedidos = []

    def modelo(direccion, _tramo=None):
        pedidos.append(direccion)
        raise FuenteError("HTTP 404")
    red = ciclo.Red(liviana.noaa.imagen, modelo, liviana.red().memoria)
    reconstruye.una_hora(liviana.raiz / "datos", red, datetime(2026, 12, 23, hora, tzinfo=UTC), lambda _: None)
    primero = {base: next(u for u in pedidos if u.startswith(base)) for base in (gfs.BASE, ecmwf.BASE)}
    esperado = "06" if hora == 16 else del_gfs
    assert f"gfs.20261223/{esperado}/" in primero[gfs.BASE] and f"/20261223/{del_ecmwf}z/" in primero[ecmwf.BASE]


def test_un_dia_a_medio_rehacer_no_olvida_cuantas_horas_estuvo_callada(sin_tope, monkeypatch):
    """Diez horas con cálculo y catorce calladas. Empieza a rehacerlo y se apaga 25 días: los pronósticos de entonces ya son viejos."""
    datos, sirve = _guarda(sin_tope, *_de(23, *range(10))), reconstruye.una_hora

    def una_hora(*a):
        sirve(*a)
        sin_tope.hora += timedelta(minutes=3)
    monkeypatch.setattr(reconstruye, "una_hora", una_hora)
    sin_tope.da()
    assert len(archivo.horas(datos / reconstruye.CARPETA, AYER)) == 2
    sin_tope.pasa(25 * 1440)
    assert len(archivo.horas(datos / reconstruye.CARPETA, AYER)) == 4
    for _ in range(8):
        sin_tope.pasa(15)
    assert _lineas(datos / reconstruye.CARPETA)["2026-12-23"] == (14, 14)


# --- 9. El reloj -----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("adelanto, dice", [(timedelta(days=3), "atrasado 4320 minutos"), (-timedelta(minutes=11), "adelantado 11 minutos"),
                                            (timedelta(minutes=10), None), (-timedelta(minutes=10), None), (None, None)])
def test_con_el_reloj_corrido_no_se_calcula_ni_se_cuenta(sin_tope, monkeypatch, adelanto, dice):
    datos = _guarda(sin_tope, *_de(23, 5), AHORA - timedelta(minutes=31))
    red = sin_tope.red()
    monkeypatch.setattr(sin_tope, "red", lambda: ciclo.Red(red.imagen, red.modelo, red.memoria, lambda: adelanto))
    e = sin_tope.da()
    if dice:
        assert len(e["fallas"]) == 1 and dice in e["fallas"][0] and sin_tope.enviados == [] and _lineas(datos) == {}
    else:
        assert e["fallas"] == [] and sin_tope.enviados == [CALIENTE] and _lineas(datos).keys() == {"2026-12-23"}


@pytest.mark.parametrize("fecha, minutos", [("ahora", 0), ("hace una hora", -60), ("no es una fecha", None), (None, None)])
def test_la_hora_se_compara_con_la_que_dice_la_noaa(fecha, minutos):
    escrita = {"ahora": datetime.now(UTC), "hace una hora": datetime.now(UTC) - timedelta(hours=1)}.get(fecha, fecha)
    cabeceras = {"Date": escrita if isinstance(escrita, str) else f"{escrita:%a, %d %b %Y %H:%M:%S GMT}"} if fecha else {}
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, headers=cabeceras, content=b"x"))) as cliente:
        red = ciclo.de_internet(cliente)
        assert red.adelanto() is None and red.imagen(goes.BASE) == b"x"
        assert red.adelanto() is None if minutos is None else round(red.adelanto() / timedelta(minutes=1)) == minutos


# --- 10. Los intentos ------------------------------------------------------------------------------------------------------------

def test_los_intentos_se_separan_tres_horas_aunque_haya_muchos_dias_por_contar(liviana):  # noqa: F811
    """Vuelve después de dos meses: cada vuelta cuenta uno de los días callados, y el que no tiene imágenes no se intenta en todas."""
    sirve = liviana.noaa.imagen
    liviana.noaa.imagen = lambda u: b"<ListBucketResult></ListBucketResult>" if re.search("/2026/10/2[0-2]/", u) else sirve(u)
    _guarda(liviana, datetime(2026, 10, 20, 5, tzinfo=UTC))
    for _ in range(24):
        liviana.pasa(15)
    assert liviana.estado["intentos"]["contar 2026-10-20"]["van"] == 2 and len(_lineas(liviana.raiz / "datos")) == 24


@pytest.mark.parametrize("pasa, toca", [(timedelta(hours=3), True), (timedelta(hours=3, seconds=-1), False), (timedelta(0), False), (timedelta(seconds=-1), True)])
def test_cuando_toca_otra_vez(pasa, toca):
    x = Intentos()
    x.fallo("a", AHORA.replace(microsecond=0), "porque sí")
    assert x.toca("a", AHORA.replace(microsecond=0) + pasa) == toca and x.toca("otro", AHORA) and Intentos(x.deja()).van("a") == 1


def test_de_un_dia_que_ya_no_se_va_a_mirar_no_quedan_los_intentos(sin_tope):
    """Quedarían para siempre en el estado, y ``--estado`` diría que falta contar un día que ya no está."""
    _guarda(sin_tope, *_de(23, 5, 6))
    viejo = {"van": 2, "ultimo": "2026-12-24T22:16:00Z", "motivo": "HTTP 503"}
    sin_tope.estado = {"intentos": {"contar 2026-12-01": viejo, "reconstruir 2026-12-01": viejo, "contar 2026-12-23": viejo}}
    e = sin_tope.da()
    assert list(e["intentos"]) == ["contar 2026-12-23"]


def test_ambiente_dice_que_clase_de_falla_fue(monkeypatch):
    def trae(_nombre, _corrida):
        raise json.JSONDecodeError("Expecting value", "<html>", 0)
    dichos = []
    assert ambiente.recientes(AHORA, trae, dichos.append) == {} and "no sirve: JSONDecodeError: Expecting value" in dichos[0]
