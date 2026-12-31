"""El archivo de radar: leer el dibujo, empacar sin perder un punto, no pasar del tope y mudar los paquetes a un disco externo."""
from __future__ import annotations

import contextlib
import itertools
import lzma
import os
import random
import shutil
import stat
import types
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import disco
from tests import radar_mentira as mentira
from tools import equipo, radar_archivo as ra, radar_dibujo as dibujo, radar_plan as plan, radar_senamhi as rs

DIA = datetime(2026, 12, 22, tzinfo=timezone.utc)
DESPUES = DIA + timedelta(days=4)
PIURA = plan.RADARES["PIU"]


# --- El dibujo --------------------------------------------------------------------------------------------------------

def _codifica(fila: bytes, arriba: bytes, filtro: int, k: int) -> bytes:
    """Los cinco filtros como los define la norma del PNG (sección 9). Que estén bien lo dice OpenCV al abrirlos."""
    def predice(x: int) -> int:
        a, b, c = (fila[x - k] if x >= k else 0), arriba[x], (arriba[x - k] if x >= k else 0)
        paeth = min((abs(b - c), 0, a), (abs(a - c), 1, b), (abs(a + b - 2 * c), 2, c))[2]
        return (0, a, b, (a + b) // 2, paeth)[filtro]
    return bytes([filtro]) + bytes((v - predice(x)) & 255 for x, v in enumerate(fila))


@pytest.mark.parametrize("k, color", [(3, 2), (4, 6)])
def test_los_puntos_salen_iguales_a_los_de_otro_programa_con_los_cinco_filtros(k, color):
    cv2, np = pytest.importorskip("cv2"), pytest.importorskip("numpy")
    azar, ancho = random.Random(5), 23
    bruto = [bytes(azar.choice((0, 7, 200, 255, azar.randrange(256))) for _ in range(ancho * k)) for _ in range(20)]
    filas = [_codifica(f, bruto[y - 1] if y else bytes(ancho * k), y % 5, k) for y, f in enumerate(bruto)]
    png = mentira.png(filas, ancho, color)
    partes = dibujo.abre(png)
    assert list(dibujo.puntos(partes)) == bruto
    otro = cv2.cvtColor(cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED), cv2.COLOR_BGR2RGB if k == 3 else cv2.COLOR_BGRA2RGBA)
    assert otro.tobytes() == b"".join(bruto)
    assert dibujo.abre(dibujo.arma(partes)) == partes


BUENO = mentira.png([b"\0" + b"\1\2\3\4" * 5] * 4, 5)


@pytest.mark.parametrize("malo, dice", [
    (b"", "no es un PNG"), (b"<html>", "no es un PNG"), (BUENO[:-1], "cortado o dañado"), (BUENO[:-12], "cortado o dañado"),
    (BUENO[:-1] + b"x", "cortado o dañado"), (BUENO.replace(b"IDAT", b"IDAX"), "cortado o dañado"),
    (mentira.png([b"\0" * 6] * 4, 5, color=0), "otro tipo de PNG"), (mentira.png([b"\0" * 41] * 4, 5, prof=16), "otro tipo de PNG"),
    (mentira.png([b"\0" + b"\1\2\3\4" * 5] * 4, 6), "faltan filas")])
def test_un_png_malo_no_pasa_por_bueno(malo, dice):
    with pytest.raises(dibujo.Roto, match=dice):
        dibujo.abre(malo)
    if "otro tipo" not in dice and "filas" not in dice:
        with pytest.raises(dibujo.Roto, match=dice):
            dibujo.medidas(malo)


def test_cuenta_la_lluvia_del_mapa_a_su_tamano_y_no_la_de_la_barra_ni_la_de_los_costados():
    """Una imagen de las medidas de verdad: manchas de 3 mm/h y de 40 mm/h, y otra fuera del mapa que no se cuenta."""
    ancho, alto = PIURA.medidas
    fila, fuera = 500, 1100
    png = mentira.imagen("PIU", [(fila, 300, 50, 3), (fila + 100, 1050, 40, 9), (fila, fuera, 30, 9), (100, 300, 30, 9)], ancho=ancho, alto=alto - 34)
    # La barra va en la fila 1260 de 1296: la de mentira la pone en la penúltima.
    partes = dibujo.abre(png)
    x = dibujo.lluvia(partes, PIURA.escala, PIURA.ancho_mapa)
    assert x.cuenta[2] == 50 * 50 and x.cuenta[8] == 40 * (PIURA.ancho_mapa - 1050) and sum(x.cuenta) == x.cuenta[2] + x.cuenta[8]
    assert len(x.casillas) == PIURA.ancho_mapa * 1080 and x.casillas[(fila - 168) * PIURA.ancho_mapa + 300] == 3


@pytest.mark.parametrize("barra, dice", [
    (("ffffff", *dibujo.MM_H.colores[1:]), "cambió la barra de colores.*0.1: #ffffff y antes #d9f0ff"),
    (dibujo.MM_H.colores[1:] + dibujo.MM_H.colores[:1], "cambió la barra")])
def test_si_cambia_la_barra_de_colores_no_se_inventan_milimetros(monkeypatch, barra, dice):
    mentira.achica(monkeypatch)
    with pytest.raises(dibujo.Roto, match=dice):
        dibujo.lluvia(dibujo.abre(mentira.imagen("PIU", barra=barra)), dibujo.MM_H, mentira.MAPA)


def test_en_lima_una_barra_con_colores_repetidos_no_sirve(monkeypatch):
    mentira.achica(monkeypatch)
    repetida = (*mentira.BARRA_DBZ[:-1], mentira.BARRA_DBZ[-2])
    dibujo.lluvia(dibujo.abre(mentira.imagen("LIM")), dibujo.DBZ, mentira.MAPA)
    with pytest.raises(dibujo.Roto, match="colores repetidos"):
        dibujo.lluvia(dibujo.abre(mentira.imagen("LIM", barra=repetida)), dibujo.DBZ, mentira.MAPA)


def test_el_eco_de_los_cerros_deja_de_contar_en_un_dia_y_la_lluvia_que_pasa_no():
    """100 puntos: los 10 primeros siempre marcan; por los demás pasa una lluvia de 20 que avanza 20 cada hora."""
    def mapa(hora: int) -> bytes:
        return bytes(5 if x < 10 or 10 + 20 * (hora % 4) <= x < 30 + 20 * (hora % 4) else 1 for x in range(100))
    fijos = None
    mueve = []
    for hora in range(60):
        mueve.append(dibujo.se_mueve(mapa(hora), fijos, 2))
        fijos = dibujo.aprende(fijos, mapa(hora), 2)
    assert set(mueve[:24]) == {30} and set(mueve[24:]) == {20}


@pytest.mark.parametrize("antes", [None, bytes(1), bytes(7)])  # recién instalado, sin cerros ahí, o cambió el tamaño del mapa
def test_una_lluvia_que_no_se_mueve_tarda_un_dia_en_parecer_un_cerro(antes):
    fijos, horas = antes, 0
    while dibujo.se_mueve(bytes([5]), fijos, 2):
        fijos, horas = dibujo.aprende(fijos, bytes([5]), 2), horas + 1
    assert horas == 24


def test_dos_horas_de_lluvia_quieta_vista_cada_5_minutos_no_pasan_por_cerro(archivo):
    """Se aprende con una imagen por hora aunque lleguen doce: 24 imágenes no son 24 horas."""
    pone(archivo, DIA - timedelta(hours=1), manchas=[(20, 0, 1, 4)])
    for h in horas(DIA, 30, cada=5):
        pone(archivo, h, manchas=[(5, 5, 8, 4)])
    assert archivo.conocidas("PIU", DIA, DESPUES)[DIA + timedelta(minutes=145)] == (True, 64)


# --- Los paquetes -----------------------------------------------------------------------------------------------------

@pytest.fixture
def archivo(tmp_path, monkeypatch):
    mentira.achica(monkeypatch)
    a = ra.Archivo(tmp_path / "radar")
    yield a
    a.cierra()


def pone(a: ra.Archivo, hora: datetime, radar: str = "PIU", manchas=(), bajada: datetime = None) -> bytes:
    png = mentira.imagen(radar, manchas or [(5, (hora.hour * 12 + hora.minute // 5) % 30, 8, 4)])
    r = plan.RADARES[radar]
    a.pone(radar, hora, png, bajada or hora + timedelta(minutes=7), r.escala, r.ancho_mapa)
    return png


def horas(desde: datetime, cuantas: int, cada: int = 30) -> list[datetime]:
    return [desde + timedelta(minutes=cada * k) for k in range(cuantas)]


def todo_empacado(a: ra.Archivo, ahora: datetime = DESPUES) -> list[str]:
    return list(iter(lambda: a.empaca(ahora), None))


def test_lo_que_sale_del_paquete_es_punto_por_punto_lo_que_entro(archivo):
    puestas = {h: pone(archivo, h) for h in horas(DIA, 48)}
    assert todo_empacado(archivo) == ["PIU/2026-12-22_00.xz", "PIU/2026-12-22_06.xz", "PIU/2026-12-22_12.xz", "PIU/2026-12-22_18.xz"]
    assert not list((archivo.raiz / "imagenes").rglob("*.png")) and archivo.cuantas() == 48
    sacadas = dict(archivo.saca("PIU", "2026-12-22"))
    assert sorted(sacadas) == sorted(puestas)
    assert all(dibujo.abre(sacadas[h]) == dibujo.abre(png) for h, png in puestas.items())


@pytest.mark.parametrize("hora_ultima, bajada, empaca", [
    (DIA + timedelta(hours=5), DIA + timedelta(hours=5), True),
    (DIA + timedelta(hours=5), DIA + timedelta(days=2, hours=0), False),  # una recuperada hace menos de un día: pueden llegar más
    (DIA + timedelta(hours=5), DIA + timedelta(days=40), True)])  # con el reloj adelantado
def test_se_empaca_a_los_dos_dias_y_cuando_dejaron_de_llegar(archivo, hora_ultima, bajada, empaca):
    pone(archivo, DIA)
    pone(archivo, hora_ultima, bajada=bajada)
    assert archivo.empaca(hora_ultima + ra.REPOSO) is None
    assert (archivo.empaca(hora_ultima + ra.REPOSO + timedelta(minutes=1)) is not None) == empaca


def test_las_que_llegan_despues_van_en_otro_paquete_y_no_pisan_al_primero(archivo):
    for desde in (DIA, DIA + timedelta(minutes=5), DIA + timedelta(minutes=10)):
        for h in horas(desde, 3):
            pone(archivo, h)
        todo_empacado(archivo)
    assert archivo.paquetes("aquí") == ["PIU/2026-12-22_00-2.xz", "PIU/2026-12-22_00-3.xz", "PIU/2026-12-22_00.xz"]
    assert len(list(archivo.saca("PIU", "2026-12-22"))) == 9


def test_si_el_paquete_no_devuelve_lo_que_se_guardo_no_se_borra_nada(archivo, monkeypatch):
    for h in horas(DIA, 3):
        pone(archivo, h)
    sirve = dibujo.desempaca
    monkeypatch.setattr(dibujo, "desempaca", lambda p: list(sirve(p))[:-1])
    with pytest.raises(dibujo.Roto, match="no devuelve lo que se guardó"):
        archivo.empaca(DESPUES)
    assert len(list((archivo.raiz / "imagenes").rglob("*.png"))) == 3 and not list((archivo.raiz / "paquetes").rglob("*.*"))


def test_un_paquete_danado_se_nota_y_no_da_otra_imagen(archivo):
    for h in horas(DIA, 4):
        pone(archivo, h)
    (nombre,) = todo_empacado(archivo)
    p = archivo.raiz / "paquetes" / nombre
    bueno = p.read_bytes()
    for lugar in (10, len(bueno) // 2, len(bueno) - 10):
        p.write_bytes(bueno[:lugar] + bytes([bueno[lugar] ^ 1]) + bueno[lugar + 1:])
        with pytest.raises(dibujo.Roto):
            list(archivo.saca("PIU", "2026-12-22"))
    p.write_bytes(bueno[:-20])
    with pytest.raises(dibujo.Roto, match="está dañado"):
        list(archivo.saca("PIU", "2026-12-22"))


def test_un_paquete_bien_cerrado_con_un_punto_cambiado_tampoco_pasa(archivo):
    """El .xz trae su propia suma y dice que está bien: la que se da cuenta es la huella del dibujo."""
    pone(archivo, DIA)
    p = archivo.raiz / "paquetes" / todo_empacado(archivo)[0]
    dentro = lzma.decompress(p.read_bytes())
    p.write_bytes(lzma.compress(dentro[:-1] + bytes([dentro[-1] ^ 1])))
    with pytest.raises(dibujo.Roto, match="la imagen de las 0000 no es la que se guardó"):
        list(archivo.saca("PIU", "2026-12-22"))


@pytest.mark.parametrize("dano", ["borrada", "cambiada"])
def test_una_imagen_que_falta_no_traba_a_las_demas(archivo, dano):
    puestas = [pone(archivo, h) for h in horas(DIA, 3)]
    p = archivo.png("PIU", DIA)
    p.unlink() if dano == "borrada" else p.write_bytes(puestas[0][:-1] + b"x")
    assert len(todo_empacado(archivo)) == 1 and len(list(archivo.saca("PIU", "2026-12-22"))) == 2
    solas = archivo.png("PIU", DIA + timedelta(hours=8))
    pone(archivo, DIA + timedelta(hours=8))
    solas.unlink()
    assert todo_empacado(archivo) == []


def test_una_imagen_que_no_se_puede_leer_se_guarda_y_no_se_empaca(archivo):
    raro = mentira.png([b"\0" * 6] * 4, 5, color=0)
    leida = archivo.pone("PIU", DIA, raro, DIA, PIURA.escala, mentira.MAPA)
    assert "otro tipo de PNG" in leida.aviso and leida.mueve is None
    assert todo_empacado(archivo) == [] and dict(archivo.saca("PIU", "2026-12-22")) == {DIA: raro}


# --- Cortes de luz: lo que está en la carpeta y no en el índice, o al revés ----------------------------------------------------

def test_sin_indice_se_rehace_leyendo_los_archivos(archivo):
    for h in horas(DIA, 6):
        pone(archivo, h)
    todo_empacado(archivo)
    pone(archivo, DIA + timedelta(hours=7))
    archivo.cierra()
    (archivo.raiz / "indice.sqlite").unlink()
    otro = ra.Archivo(archivo.raiz)
    assert otro.rehace() == 1 and otro.rehace() == 0 and len(list(otro.saca("PIU", "2026-12-22"))) == 6
    assert [h for _, h, _ in otro.sueltas_sin_anotar()] == [DIA + timedelta(hours=7)]
    otro.cierra()


def test_un_indice_rehecho_no_inventa_cuando_llego_cada_imagen(archivo):
    for h in horas(DIA, 6):
        pone(archivo, h)
    archivo.no_esta("PIU", DIA + timedelta(minutes=5), DESPUES)
    sabia = {h: h + timedelta(minutes=7) for h in horas(DIA, 6)}
    assert archivo.bajadas("PIU") == sabia
    todo_empacado(archivo)
    assert archivo.bajadas("PIU") == sabia, "empacar no olvida la hora"
    archivo.cierra()
    (archivo.raiz / "indice.sqlite").unlink()
    otro = ra.Archivo(archivo.raiz)
    assert otro.rehace() == 1
    pone(otro, DIA + timedelta(hours=7))
    assert otro.bajadas("PIU") == {DIA + timedelta(hours=7): DIA + timedelta(hours=7, minutes=7)}
    otro.cierra()


def test_un_corte_despues_de_empacar_no_deja_la_imagen_dos_veces(archivo):
    png = pone(archivo, DIA)
    todo_empacado(archivo)
    equipo.escribe(archivo.png("PIU", DIA), png)  # el corte llegó antes de borrarla
    assert list(archivo.sueltas_sin_anotar()) == [] and not archivo.png("PIU", DIA).exists()
    assert len(list(archivo.saca("PIU", "2026-12-22"))) == 1


# --- El tope ----------------------------------------------------------------------------------------------------------

def test_al_pasar_el_tope_se_va_lo_mas_viejo_y_nada_ajeno(archivo):
    for h in (DIA, DIA + timedelta(hours=7), DIA + timedelta(days=5)):
        pone(archivo, h)
    todo_empacado(archivo)
    ajeno = archivo.raiz / "imagenes/PIU/nota.txt"
    ajeno.write_text("mía")
    todo = archivo.ocupa()
    assert archivo.hace_lugar(todo) == 0
    assert archivo.hace_lugar(todo - 1) == 1 and archivo.paquetes("aquí") == ["PIU/2026-12-22_06.xz"]
    assert archivo.hace_lugar(ajeno.stat().st_size) == 2 and ajeno.exists() and archivo.cuantas() == 0
    assert len(archivo.conocidas("PIU", DIA, DESPUES)) == 3, "el índice las recuerda: no se vuelven a bajar"


# --- El disco externo ---------------------------------------------------------------------------------------------------

@pytest.fixture
def con_disco(archivo, tmp_path):
    for h in horas(DIA, 30):
        pone(archivo, h)
    todo_empacado(archivo)
    volumen = tmp_path / "MI DISCO"
    volumen.mkdir()
    return archivo, volumen, disco.elige(volumen, "Radar SENAMHI")


def test_los_paquetes_pasan_al_disco_y_de_ahi_se_vuelven_a_leer(con_disco):
    archivo, volumen, elegido = con_disco
    antes = dict(archivo.saca("PIU", "2026-12-22"))
    assert archivo.muda(elegido) == 0 and archivo.cuantas() == 30, "la primera vez solo se copian"
    assert archivo.muda(elegido) == 3 and archivo.paquetes("disco") == [f"PIU/2026-12-22_{h}.xz" for h in ("00", "06", "12")]
    assert archivo.ocupa() == 0 and archivo.cuantas() == 0
    assert dict(archivo.saca("PIU", "2026-12-22")) == antes
    volumen.rename(volumen.with_name("guardado"))
    assert disco.puesto(elegido) is None
    with pytest.raises(LookupError, match="hay que conectarlo"):
        list(archivo.saca("PIU", "2026-12-22"))


def test_un_disco_que_guarda_mal_o_se_desconecta_no_hace_borrar_nada(con_disco, monkeypatch):
    archivo, volumen, elegido = con_disco
    sirve = disco.sha256
    monkeypatch.setattr(disco, "sha256", lambda p: "otra" if volumen in p.parents else sirve(p))
    with pytest.raises(OSError, match="sigue en esta computadora"):
        archivo.muda(elegido)
    monkeypatch.setattr(disco, "sha256", sirve)
    monkeypatch.setattr(disco, "al_disco", lambda _: (_ for _ in ()).throw(OSError(6, "Device not configured")))
    with pytest.raises(OSError, match="not configured"):
        archivo.muda(elegido)
    assert len(archivo.paquetes("aquí")) == 3 and [p.name for p in volumen.rglob("*") if p.is_file()] == [disco.MARCA]


def test_otro_disco_con_el_mismo_nombre_no_es_el_elegido(tmp_path):
    volumen = tmp_path / "DISCO"
    with pytest.raises(RuntimeError, match="está conectado"):
        disco.elige(volumen, "Radar SENAMHI")
    volumen.mkdir()
    elegido = disco.elige(volumen, "Radar SENAMHI")
    assert disco.elige(volumen, "Radar SENAMHI") == elegido, "elegirlo otra vez no le cambia la marca"
    shutil.rmtree(volumen)
    volumen.mkdir()
    assert disco.puesto(elegido) is None
    disco.elige(volumen, "Radar SENAMHI")
    assert disco.puesto(elegido) is None and disco.puesto(None) is None


def test_un_corte_a_mitad_de_la_escritura_no_deja_un_archivo_a_medias(tmp_path, monkeypatch):
    donde = tmp_path / "a/0415.png"
    equipo.escribe(donde, b"lo de antes")
    monkeypatch.setattr(disco.os, "replace", lambda *_: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    with pytest.raises(OSError, match="No space"):
        equipo.escribe(donde, b"x")
    assert [p.name for p in donde.parent.iterdir()] == ["0415.png"] and donde.read_bytes() == b"lo de antes"


def test_un_disco_que_no_se_deja_leer_no_es_un_disco_desconectado(tmp_path):
    (tmp_path / "DISCO").mkdir()
    elegido = disco.elige(tmp_path / "DISCO", "Radar SENAMHI")
    (Path(elegido["ruta"]) / disco.MARCA).write_text("{")
    with pytest.raises(OSError, match="está conectado y no se puede leer su marca"):
        disco.puesto(elegido)
    assert "con problemas" in equipo.del_disco(elegido, 3)


@pytest.mark.parametrize("danado", [False, True])
def test_un_paquete_no_pisa_a_otro_ni_aqui_ni_en_el_disco(archivo, tmp_path, danado):
    """Dos aquí para las mismas seis horas, y en el disco otro con el nombre del primero. El segundo, sano o dañado, también cuenta."""
    for desde in (DIA, DIA + timedelta(minutes=5)):
        for h in horas(desde, 3):
            pone(archivo, h)
        todo_empacado(archivo)
    (tmp_path / "DISCO").mkdir()
    elegido = disco.elige(tmp_path / "DISCO", "Radar SENAMHI")
    disco.escribe(Path(elegido["ruta"]) / "PIU/2026-12-22_00.xz", b"de otra computadora")
    if danado:
        archivo.paquete("PIU/2026-12-22_00-2.xz").write_bytes(b"roto")
    quedan = [*horas(DIA, 3), *([] if danado else horas(DIA + timedelta(minutes=5), 3))]
    archivo.muda(elegido)
    assert archivo.cuantas() == len(quedan)
    archivo.muda(elegido)
    assert sorted(h for h, _ in archivo.saca("PIU", "2026-12-22")) == sorted(quedan) and archivo.cuantas() == 0
    assert archivo.paquetes("disco") == ["PIU/2026-12-22_00-2.xz", "PIU/2026-12-22_00-3.xz"][danado:]


def test_un_paquete_que_no_se_pudo_anotar_no_se_pisa(archivo):
    raro = archivo.paquete("PIU/2026-12-22_00.xz")
    disco.escribe(raro, b"no se pudo leer")
    pone(archivo, DIA)
    assert todo_empacado(archivo) == ["PIU/2026-12-22_00-2.xz"] and raro.read_bytes() == b"no se pudo leer"


def test_un_paquete_que_ya_no_esta_en_la_carpeta_se_olvida(archivo):
    pone(archivo, DIA)
    archivo.paquete(todo_empacado(archivo)[0]).unlink()
    archivo.rehace()
    assert archivo.cuantas() == 0 and archivo.conocidas("PIU", DIA, DESPUES) == {} and "ya no está (1 imágenes)" in archivo.avisos[0]


@pytest.fixture
def relecturas(archivo, monkeypatch):
    """Hace esas vueltas, una cada 5 minutos, y dice qué paquetes leyó."""
    leidos, suma = [], ra.disco.sha256
    monkeypatch.setattr(ra.disco, "sha256", lambda p: leidos.append(f"PIU/{p.name}") or suma(p))

    def lee(desde: int, hasta: int) -> list[str]:
        leidos.clear()
        for k in range(desde, hasta):
            archivo.relee(DESPUES + timedelta(minutes=5 * k))
        return list(leidos)
    return lee


def _un_dia_empacado(archivo) -> list[str]:
    for h in horas(DIA, 48):
        pone(archivo, h)
    return todo_empacado(archivo)


def test_los_paquetes_se_releen_de_a_uno_del_mas_nuevo_al_mas_viejo_y_otra_vez(archivo, relecturas):
    seis = _un_dia_empacado(archivo)
    assert relecturas(0, 5) == [*reversed(seis), seis[3]] and archivo.avisos == []


def test_el_paquete_que_cambio_se_dice_se_olvida_y_no_se_lee_mas(archivo, relecturas):
    seis = _un_dia_empacado(archivo)
    roto = archivo.paquete(seis[2])
    roto.write_bytes(roto.read_bytes()[:-1] + b"x")
    assert relecturas(0, 6) == [seis[3], seis[2], seis[1], seis[0], seis[3], seis[1]]
    assert archivo.avisos == [f"el paquete {seis[2]} está dañado o ya no está (12 imágenes): lo que el SENAMHI todavía tenga se vuelve a pedir"]
    assert set(archivo.conocidas("PIU", DIA, DESPUES)) == set(horas(DIA, 24)) | set(horas(DIA + timedelta(hours=18), 12)), "las otras siguen"


def test_un_paquete_que_no_se_deja_leer_no_tapa_a_los_demas(archivo, monkeypatch):
    seis, leidos = _un_dia_empacado(archivo), []
    monkeypatch.setattr(ra.disco, "sha256", lambda p: leidos.append(f"PIU/{p.name}") or p.with_name("no está").read_bytes())
    for k in range(5):
        with pytest.raises(OSError):
            archivo.relee(DESPUES + timedelta(minutes=5 * k))
    assert leidos == [*reversed(seis), seis[3]] and archivo.cuantas() == 48, "puede ser pasajero: no se olvida nada"


def test_lo_leido_con_el_reloj_adelantado_se_lee_otra_vez(archivo, relecturas):
    seis = _un_dia_empacado(archivo)
    assert relecturas(100_000, 100_001) + relecturas(0, 4) == [seis[3], *reversed(seis)]


# --- Que llegue al disco de verdad, y en qué orden ----------------------------------------------------------------------------

@pytest.fixture(params=["macOS", "los demás"])
def pasos(monkeypatch, request):
    """Lo que se hizo con los archivos, en orden: ``guarda``, ``nombra`` o ``borra`` y el nombre. Los dos caminos se prueban en cualquier sistema."""
    hechos, sincroniza, nombra, borra = [], os.fsync, os.replace, Path.unlink

    def fsync(f, *_):
        carpeta = stat.S_ISDIR(os.fstat(f).st_mode)
        hechos.append("guarda " + ("la carpeta" if carpeta else "el archivo"))
        sincroniza(f)
    monkeypatch.setattr(os, "fsync", fsync)
    monkeypatch.setattr(disco, "fcntl", types.SimpleNamespace(F_FULLFSYNC=51, fcntl=fsync) if request.param == "macOS" else types.SimpleNamespace())
    monkeypatch.setattr(os, "replace", lambda a, b: hechos.append(f"nombra {Path(b).name}") or nombra(a, b))
    monkeypatch.setattr(Path, "unlink", lambda p, **k: hechos.append(f"borra {p.name}") if p.exists() else None or borra(p, **k))
    return hechos


def test_el_paquete_esta_guardado_y_con_su_nombre_antes_de_borrar_las_imagenes(archivo, pasos):
    pone(archivo, DIA)
    pasos.clear()
    todo_empacado(archivo)
    assert pasos == ["guarda el archivo", "nombra 2026-12-22_00.xz", "guarda la carpeta", "borra 0000.png"]


def test_nada_se_borra_antes_de_anotar_donde_quedo(con_disco, monkeypatch):
    archivo, _, elegido = con_disco
    pone(archivo, DIA + timedelta(hours=20))
    borra, dicho = ra._borra, {}

    def con_testigo(p):
        dicho[p.name] = dict(archivo._pregunta("SELECT nombre, lugar FROM paquetes"))
        borra(p)
    monkeypatch.setattr(ra, "_borra", con_testigo)
    todo_empacado(archivo)
    archivo.muda(elegido), archivo.muda(elegido)
    assert dicho["2000.png"]["PIU/2026-12-22_18.xz"] == "aquí" and dicho["2026-12-22_18.xz"]["PIU/2026-12-22_18.xz"] == "disco"


def test_en_el_disco_externo_se_guarda_otra_vez_con_su_nombre(con_disco, pasos):
    archivo, volumen, elegido = con_disco
    disco.copia(archivo.paquete("PIU/2026-12-22_00.xz"), volumen / "x.xz", disco.sha256(archivo.paquete("PIU/2026-12-22_00.xz")))
    assert pasos == ["guarda el archivo", "nombra x.xz", "guarda la carpeta", "guarda el archivo"]


def test_en_macos_se_pide_que_llegue_hasta_el_plato(tmp_path, monkeypatch):
    """Ahí ``fsync`` termina cuando el disco lo tiene en su memoria, que un corte borra."""
    pedidos = []
    monkeypatch.setattr(disco, "fcntl", types.SimpleNamespace(F_FULLFSYNC=51, fcntl=lambda f, que: pedidos.append(que)))
    disco.escribe(tmp_path / "x", b"x")
    assert pedidos == [51]


class Corte(BaseException):
    """Se apagó la computadora."""


def _con_corte(monkeypatch, cuando: int, antes: bool) -> list[int]:
    """Al cambio número ``cuando`` en los archivos se corta la luz, antes o después de hacerlo. Lo que sigue ya no pasa."""
    cuenta, nombra, borra = [0], os.replace, Path.unlink

    def quizas(hace):
        def con_corte(*a, **k):
            cuenta[0] += 1
            if cuenta[0] > cuando:
                return None
            if cuenta[0] == cuando and antes:
                raise Corte
            hace(*a, **k)
            if cuenta[0] == cuando:
                raise Corte
        return con_corte
    monkeypatch.setattr(os, "replace", quizas(nombra))
    monkeypatch.setattr(Path, "unlink", quizas(borra))
    return cuenta


def _vuelta_sin_red(raiz: Path, elegido: dict) -> None:
    a = ra.abre(raiz)
    try:
        v = rs.Vuelta(a, {}, reloj=lambda: DESPUES.timestamp())
        rs.revisa(v, raiz)
        rs.ordena(v, {"disco": elegido})
        assert v.fallas == []
    finally:
        a.cierra()


def _corre_y_se_corta(monkeypatch, raiz: Path, elegido: dict, cuando: int, antes: bool) -> bool:
    with monkeypatch.context() as m:
        cuenta = _con_corte(m, cuando, antes)
        with contextlib.suppress(Corte):
            for _ in range(3):
                _vuelta_sin_red(raiz, elegido)
    return cuenta[0] >= cuando


@pytest.mark.parametrize("antes", [True, False])
def test_un_corte_en_cualquier_momento_no_pierde_ni_repite_ninguna_imagen(tmp_path, monkeypatch, antes):
    """Tres imágenes, dos paquetes, y en el disco ya hay otro con uno de esos nombres. Se corta en cada cambio de nombre y en cada
    borrado, uno por vez, y después sigue."""
    mentira.achica(monkeypatch)
    puestas = [DIA, DIA + timedelta(hours=1), DIA + timedelta(hours=7)]
    for cuando in itertools.count(1):
        raiz, volumen = tmp_path / f"{cuando}/radar", tmp_path / f"{cuando}/DISCO"
        volumen.mkdir(parents=True)
        elegido = disco.elige(volumen, "Radar SENAMHI")
        ajeno = Path(elegido["ruta"]) / "PIU/2026-12-22_00.xz"
        disco.escribe(ajeno, b"de otra computadora")
        mentira.deja(raiz, "PIU", puestas)
        se_corto = _corre_y_se_corta(monkeypatch, raiz, elegido, cuando, antes)
        for _ in range(4):
            _vuelta_sin_red(raiz, elegido)
        a = ra.Archivo(raiz)
        assert sorted(h for h, _ in a.saca("PIU", "2026-12-22")) == puestas, cuando
        assert (ajeno.read_bytes(), a.ocupa(), len(a.paquetes("disco"))) == (b"de otra computadora", 0, 2)
        a.cierra()
        if not se_corto:
            break
    assert cuando > 10
