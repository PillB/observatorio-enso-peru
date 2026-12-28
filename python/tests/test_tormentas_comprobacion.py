"""Tormentas: guardar lo pronosticado, contar lo que pasó, puntuarlo y corregirlo. Y el ciclo completo con una red de mentira."""

from __future__ import annotations

import importlib.util
import io
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("h5py")

from enso.tablero.pro_red import FuenteError  # noqa: E402
from enso.tormentas import archivo, ciclo, comprueba, documento, goes, malla, rasgos, recalibra  # noqa: E402
from enso.tormentas.intentos import Intentos  # noqa: E402
from tests.test_tormentas_calculo import nube  # noqa: E402
from tests.test_tormentas_fuentes import nc, pixel  # noqa: E402

UTC = timezone.utc
DIA = date(2026, 12, 20)
INICIO = datetime(2026, 12, 20, tzinfo=UTC)
MUESTRA = (250, 190)
IGUAL = np.tile(np.arange(len(documento.PELDANOS), dtype=np.uint8), (4, 1))
PIURA = documento.celda_de_probabilidad(-5.19, -80.63)


def pronostico(imagen=INICIO, peldano=0, publicada=IGUAL, ya=None, version="v1") -> archivo.Pronostico:
    cruda = np.full((4, *MUESTRA), peldano, np.uint8)
    return archivo.Pronostico(imagen, imagen + timedelta(minutes=20), version, cruda, publicada, np.zeros(MUESTRA, bool) if ya is None else ya)


# --- Archivo --------------------------------------------------------------------------------------------------------

def test_se_guarda_y_se_abre_igual_y_no_se_puede_cambiar_despues(tmp_path):
    ya = np.zeros(MUESTRA, bool)
    ya[PIURA] = True
    x = pronostico(peldano=5, ya=ya)
    archivo.guardar(tmp_path, x)
    archivo.guardar(tmp_path, pronostico(peldano=9))  # el mismo momento, con otro número: se queda el primero
    leido = archivo.abrir(archivo.ruta(tmp_path, INICIO))
    assert (leido.imagen, leido.emitido, leido.version) == (x.imagen, x.emitido, "v1")
    assert (leido.cruda == 5).all() and leido.ya[PIURA] and leido.ya.sum() == 1
    assert archivo.ultima_imagen(tmp_path, INICIO + timedelta(hours=30)) == INICIO
    assert archivo.ultima_imagen(tmp_path, INICIO + timedelta(hours=49)) is None


def test_un_nombre_que_no_es_una_hora_no_detiene_al_servicio(tmp_path):
    archivo.guardar(tmp_path, pronostico())
    dia = tmp_path / f"pronosticos/{INICIO:%Y/%m/%d}"
    for malo in (dia / "2430.npz", tmp_path / f"pronosticos/{INICIO:%Y}/02/30/0000.npz"):
        malo.parent.mkdir(parents=True, exist_ok=True)
        malo.write_bytes(b"x")
    dichos = []
    assert archivo.dias(tmp_path) == [INICIO.date()]
    assert archivo.ultima_imagen(tmp_path, INICIO + timedelta(hours=1)) == INICIO
    assert len(archivo.abrir_dia(tmp_path, INICIO.date(), dichos.append)) == 1 and "2430.npz" in dichos[0]


# --- Lo que ocurrió -------------------------------------------------------------------------------------------------

def imagenes(desde, hasta, lluvia=lambda t: None) -> list[goes.Imagen]:
    """Una cada 10 minutos, seca donde no se diga otra cosa."""
    n = int((hasta - desde) / goes.CADA)
    vacia = np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)
    return [goes.Imagen(t, vacia if (r := lluvia(t)) is None else r) for t in (desde + goes.CADA * k for k in range(n + 1))]


def test_la_ventana_no_cuenta_la_imagen_de_su_comienzo_y_si_la_de_su_final():
    """El borde es donde se cuela la trampa: la imagen de las 00:30 ya la conocía quien pronosticó de 00:30 a 01:30."""
    desde, hasta = rasgos.limites(INICIO, 1)
    f, c = malla.celda(-5.19, -80.63)
    for momento, cuenta in ((desde, False), (desde + goes.CADA, True), (hasta, True), (hasta + goes.CADA, False)):
        si, _ = comprueba.ocurrio(imagenes(INICIO, INICIO + timedelta(hours=2), lambda t: nube(f, c) if t == momento else None), desde, hasta)
        assert bool(si[PIURA]) == cuenta, momento


def test_con_huecos_no_se_afirma_que_no_llovio():
    desde, hasta = rasgos.limites(INICIO, 1)  # 6 imágenes
    todas = imagenes(desde + goes.CADA, hasta)
    assert comprueba.ocurrio(todas[1:], desde, hasta) is not None
    assert comprueba.ocurrio(todas[2:], desde, hasta) is None


@pytest.mark.parametrize("sin_dato, se_sabe", [(1, True), (2, False)])
def test_donde_el_satelite_no_vio_no_se_cuenta_como_seco(sin_dato, se_sabe):
    """Un hueco sobre Piura en 1 o en 2 de las 6 imágenes. En Lima, que sí se vio, no cambia nada."""
    desde, hasta = rasgos.limites(INICIO, 1)
    f, c = malla.celda(-5.19, -80.63)
    hueco = np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)
    hueco[f - 8:f + 9, c - 8:c + 9] = np.nan
    todas = [goes.Imagen(i.hora, hueco) if k < sin_dato else i for k, i in enumerate(imagenes(desde + goes.CADA, hasta))]
    si, sabe = comprueba.ocurrio(todas, desde, hasta)
    assert (si[PIURA], sabe[PIURA], sabe[documento.celda_de_probabilidad(-12.05, -77.04)]) == (False, se_sabe, True)
    # Que se la viera llover en otra imagen no cambia si entra: contar solo las que mojaron haría parecer corto al modelo.
    si, sabe = comprueba.ocurrio([*todas[:-1], goes.Imagen(hasta, nube(f, c))], desde, hasta)
    assert (si[PIURA], sabe[PIURA]) == (True, se_sabe)


def test_lo_que_se_publico_sin_dato_o_fuera_del_peru_no_entra_en_la_cuenta():
    x = pronostico(peldano=5)
    x.cruda[:, 100:, :] = documento.SIN_DATO
    x.cruda[:, :, 100:] = documento.FUERA
    linea = comprueba.linea(DIA, [x], imagenes(INICIO, INICIO + timedelta(hours=7)))
    assert np.array(linea["celdas"]).sum() == 4 * int(documento.en_documento(malla.peru())[:100, :100].sum()) > 0


def test_se_cuenta_lo_publicado_y_se_separa_donde_ya_llovia():
    """Un pronóstico de 20 % que la corrección publicó como 30 %; llueve en Piura, donde ya llovía."""
    veinte, treinta = (int(np.searchsorted(documento.PELDANOS, v)) for v in (20, 30))
    publicada, ya = IGUAL.copy(), np.zeros(MUESTRA, bool)
    publicada[:, veinte], ya[PIURA] = treinta, True
    f, c = malla.celda(-5.19, -80.63)
    con_lluvia = imagenes(INICIO, INICIO + timedelta(hours=7), lambda t: nube(f, c, 2, 30))
    linea = comprueba.linea(DIA, [pronostico(peldano=veinte, publicada=publicada, ya=ya)], con_lluvia)
    celdas, crudas = np.array(linea["celdas"]), np.array(linea["crudas"])
    peru = int(documento.en_documento(malla.peru()).sum())
    assert celdas.sum() == 4 * peru and set(np.nonzero(celdas)[3]) == {treinta}
    assert set(np.nonzero(crudas)[2]) == {veinte}
    costa = rasgos.REGIONES.index("costa")
    assert celdas[0, costa, 1, treinta].tolist() == [0, 1]
    assert celdas[0, costa, 0, treinta, 1] > 3  # las de alrededor, donde no llovía, también tuvieron lluvia a 10 km


def test_un_dia_se_cuenta_una_vez_y_solo_cuando_ya_termino(tmp_path):
    archivo.guardar(tmp_path, pronostico())
    cierre = INICIO + timedelta(days=1) + comprueba.CIERRE
    assert comprueba.pendientes(tmp_path, cierre - timedelta(seconds=1)) == []
    assert comprueba.pendientes(tmp_path, cierre) == [DIA]
    pedido = []

    def trae(a, b, _minimo, _parte):
        pedido.append((a, b))
        return imagenes(a, b)

    x = comprueba.comprobar_dia(tmp_path, DIA, trae)
    assert (x["emitidos"], x["esperados"], x["sinSaber"]) == (1, 96, 0)
    assert pedido[0][1] >= rasgos.limites(INICIO + timedelta(hours=23, minutes=50), 4)[1]  # alcanza la última ventana del día
    assert comprueba.pendientes(tmp_path, cierre) == []


def test_con_pocas_imagenes_el_dia_queda_pendiente_en_vez_de_perderse(tmp_path):
    archivo.guardar(tmp_path, pronostico())
    cierre = INICIO + timedelta(days=1) + comprueba.CIERRE
    todas = imagenes(INICIO, cierre)
    faltan = 186 // comprueba.UNA_DE + 1  # 31 horas de imágenes son 186 y la de las 00:00
    with pytest.raises(FuenteError, match="se pudieron leer 154 imágenes de 186"):
        comprueba.comprobar_dia(tmp_path, DIA, lambda *_: todas[faltan + 1:])
    assert comprueba.pendientes(tmp_path, cierre) == [DIA]
    comprueba.comprobar_dia(tmp_path, DIA, lambda *_: todas[faltan:])
    assert comprueba.pendientes(tmp_path, cierre) == []


@pytest.mark.parametrize("intentos, minimo", [(39, 155), (40, 0)])
def test_despues_de_40_intentos_se_cuenta_con_las_imagenes_que_haya(tmp_path, intentos, minimo):
    """Si nunca se anota, un día sin satélite desaparece y los aciertos parecen mejores."""
    archivo.guardar(tmp_path, pronostico())
    pedidos = []

    def ninguna(_a, _b, cuantas, _parte):
        pedidos.append(cuantas)
        return []
    ahora = INICIO + timedelta(days=1, hours=8)
    if minimo:
        with pytest.raises(FuenteError):
            comprueba.comprobar_dia(tmp_path, DIA, ninguna, intentos)
    else:
        x = comprueba.comprobar_dia(tmp_path, DIA, ninguna, intentos)
        assert (x["emitidos"], x["sinSaber"], np.sum(x["celdas"])) == (1, 4, 0)
    assert pedidos == [minimo] and comprueba.pendientes(tmp_path, ahora) == ([DIA] if minimo else [])


def _apagada_el_20(pedidos: list[str]) -> ciclo.Red:
    """La NOAA no publicó nada de 10 a 16 UTC del día 20. En ``pedidos`` queda qué imágenes se bajaron."""
    class Apagada(RedDeMentira):
        def imagen(self, direccion):
            if "list-type" not in direccion:
                pedidos.append(direccion)
                return b""
            callada = any(f"2026/12/20/{h}/" in direccion for h in range(10, 16))
            return b"<ListBucketResult></ListBucketResult>" if callada else super().imagen(direccion)
    return Apagada(ultima=INICIO + timedelta(days=20)).red()


@pytest.fixture
def con_un_dia_apagado(tmp_path, monkeypatch):
    """(la carpeta con 4 días de pronósticos, lo que se bajó, los intentos, cuenta(): tres horas después, una pasada y qué días quedan)."""
    for n in range(4):
        archivo.guardar(tmp_path, pronostico(INICIO + timedelta(days=n, hours=9)))
    lluvia = np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)  # leer 187 archivos por día tardaría un minuto y no se prueba aquí
    monkeypatch.setattr(goes, "leer", lambda contenido, clave: goes.Imagen(goes._hora_de(clave), lluvia))
    pedidos, intentos = [], Intentos()
    red, pasadas = _apagada_el_20(pedidos), iter(range(8, 24, 3))

    def cuenta():
        ciclo.poner_al_dia(tmp_path, red, datetime(2026, 12, 24, next(pasadas), tzinfo=UTC), print, intentos)
        return [x["dia"][-2:] for x in comprueba.leer(tmp_path)]
    return tmp_path, pedidos, intentos, cuenta


def test_un_dia_sin_satelite_no_detiene_la_cuenta_de_los_que_siguen(con_un_dia_apagado):
    _, pedidos, intentos, cuenta = con_un_dia_apagado
    assert cuenta() == ["21"]
    (cual, x), = intentos.deja().items()
    assert (cual, x["van"]) == ("contar 2026-12-20", 1) and "la NOAA publicó 151 imágenes" in x["motivo"]
    assert not [u for u in pedidos if "/2026/12/20/2" in u]  # las del 20 no se bajan si no van a alcanzar


def test_un_dia_sin_satelite_se_termina_anotando(con_un_dia_apagado):
    carpeta, _, intentos, cuenta = con_un_dia_apagado
    assert [cuenta()[-1] for _ in range(4)] == ["21", "22", "23", "23"] and intentos.van("contar 2026-12-20") == 4
    for n in range(36):
        intentos.fallo("contar 2026-12-20", INICIO, "")
    assert cuenta() == ["20", "21", "22", "23"] and intentos.deja() == {}  # en orden, aunque se anotó al final
    assert comprueba.leer(carpeta)[0]["sinSaber"] == 4 and comprueba.pendientes(carpeta, datetime(2026, 12, 24, 8, tzinfo=UTC)) == []


@pytest.fixture
def bajan(tmp_path, monkeypatch):
    """bajan(intentos, falla): una corrida un mes después en que, de las 187 imágenes publicadas, una de cada ``falla`` no se puede bajar."""
    archivo.guardar(tmp_path, pronostico(INICIO + timedelta(hours=9)))
    lluvia = np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)
    monkeypatch.setattr(goes, "leer", lambda contenido, clave: goes.Imagen(goes._hora_de(clave), lluvia))

    def corre(intentos, falla):
        class Cortada(RedDeMentira):
            vez = 0

            def imagen(self, direccion):
                if "list-type" in direccion:
                    return super().imagen(direccion)
                Cortada.vez += 1
                if Cortada.vez % falla == 0:
                    raise FuenteError(f"{direccion}: HTTP 503")
                return b""
        van = Intentos({f"contar {DIA}": {"van": intentos, "ultimo": "2026-12-21T00:00:00Z", "motivo": ""}})
        ciclo.poner_al_dia(tmp_path, Cortada(ultima=INICIO + timedelta(days=40)).red(), INICIO + timedelta(days=30), print, van)
        print(van.deja())
        return {x["dia"]: x["sinSaber"] for x in comprueba.leer(tmp_path)}.get(DIA.isoformat())
    return corre


def test_al_volver_de_un_mes_apagada_una_falla_de_un_rato_no_deja_el_dia_sin_comprobar_para_siempre(bajan, capsys):
    """Que haya pasado un mes no es haberlo intentado un mes. Lo contado ya no se cambia."""
    assert bajan(0, falla=1) is None and "de las 187 imágenes publicadas se pudieron leer 0" in capsys.readouterr().out
    assert bajan(comprueba.PLAZO - 1, falla=5) is None  # 150 de 187
    assert bajan(0, falla=6) == 0                       # 156 de 187


def test_en_el_ultimo_intento_se_cuenta_con_lo_que_se_baje(bajan):
    assert bajan(comprueba.PLAZO, falla=1) == 4


def test_un_dia_en_que_no_se_calculo_nada_tambien_se_anota(tmp_path):
    """Si solo se contaran los días con pronósticos, una semana de silencio no aparecería en ninguna parte."""
    archivo.guardar(tmp_path, pronostico())
    dos_dias = INICIO + timedelta(days=2) + comprueba.CIERRE
    assert comprueba.pendientes(tmp_path, dos_dias) == [DIA, DIA + timedelta(days=1)]  # y no los de antes del primero
    x = comprueba.comprobar_dia(tmp_path, DIA + timedelta(days=1), lambda *_: pytest.fail("no hay nada que comparar"))
    assert (x["emitidos"], x["esperados"]) == (0, 96)
    assert recalibra.puntaje([x])[0]["mejoraPct"] is None  # nada que comparar no es 0 % ni 100 %


@pytest.mark.parametrize("danada, desde", [("", 21), ('{"v": 1, "dia"\n', 22), ('{"v":1,"dia":"2026-12-21","emi\n', 22), ("\0\n\1\n", 23)])
def test_despues_de_dos_meses_apagada_cada_dia_queda_anotado(tmp_path, danada, desde):
    """Lo último guardado es del día 20 y ya se contó y se borró. Los días de las líneas dañadas no estuvieron callados: los primeros que faltan."""
    contado = json.dumps(linea_de({}, dia=DIA.isoformat()))
    (tmp_path / comprueba.NOMBRE).write_text(f"{contado}\n{danada}")
    for _ in range(2):  # y después de apartarlas da lo mismo
        dias = comprueba.pendientes(tmp_path, INICIO + timedelta(days=60, hours=6))  # 6 horas: el día 59 todavía no cierra
        assert dias == [date(2026, 12, 1) + timedelta(days=n - 1) for n in range(desde, 79)]
        assert comprueba.sanea(tmp_path) in (0, danada.count("\n"))


@pytest.mark.parametrize("pasaron, desde", [(5, 1), (22, 1), (23, 2)])
def test_una_linea_danada_solo_tapa_un_dia_del_que_ya_no_se_guardan_los_pronosticos(tmp_path, pasaron, desde):
    """De las últimas tres semanas se guardan: si no hay ninguno, no lo hubo, y la línea dañada es de otro día."""
    (tmp_path / comprueba.NOMBRE).write_text(json.dumps(linea_de({}, dia=DIA.isoformat())) + "\n\0\n")
    dias = comprueba.pendientes(tmp_path, INICIO + timedelta(days=pasaron, hours=8))
    assert dias == [DIA + timedelta(days=n) for n in range(desde, pasaron)]


def _recorta(contenido: bytes) -> bytes:
    return contenido[:len(contenido) // 2]


def _cambia_un_byte(contenido: bytes) -> bytes:
    """Dentro de lo comprimido de la tabla más grande: ahí la falla es de zlib y no de zip."""
    medio = contenido.index(b"cruda.npy") + 60
    return contenido[:medio] + bytes([contenido[medio] ^ 0xFF]) + contenido[medio + 1:]


def _otra_forma(_contenido: bytes) -> bytes:
    return _npz(np.zeros((4, 9, 9), np.uint8), IGUAL, np.zeros((9, 9), bool))


def _peldano_que_no_existe(_contenido: bytes) -> bytes:
    return _npz(np.zeros((4, *MUESTRA), np.uint8), np.full_like(IGUAL, 24), np.zeros(MUESTRA, bool))


def _npz(cruda, publicada, ya) -> bytes:
    buf = io.BytesIO()
    np.savez_compressed(buf, version=1, emitido="2026-12-20T00:30:00+00:00", modelo="v1", cruda=cruda, publicada=publicada, ya=np.packbits(ya, axis=1))
    return buf.getvalue()


@pytest.mark.parametrize("dana", [_recorta, _cambia_un_byte, _otra_forma, _peldano_que_no_existe, lambda _: b"cortado"])
def test_un_pronostico_guardado_que_no_se_lee_se_dice_y_no_detiene(tmp_path, dana):
    bueno = archivo.guardar(tmp_path, pronostico(peldano=5, ya=np.random.default_rng(0).random(MUESTRA) < 0.5))
    rota = archivo.ruta(tmp_path, INICIO + goes.CADA)
    rota.write_bytes(dana(bueno.read_bytes()))
    dicho = []
    x = comprueba.comprobar_dia(tmp_path, DIA, lambda a, b, *_: imagenes(a, b), avisa=dicho.append)
    assert x["emitidos"] == 1 and len(dicho) == 1 and rota.name in dicho[0]
    assert archivo.ultima_imagen(tmp_path, INICIO + timedelta(hours=1)) == INICIO + goes.CADA


def test_las_lineas_de_otra_version_se_guardan_y_no_se_suman(tmp_path):
    archivo.guardar(tmp_path, pronostico())
    vieja = '{"dia":"2026-12-19","celdas":[]}'
    (tmp_path / comprueba.NOMBRE).write_text(vieja + "\n", encoding="utf-8")
    comprueba.comprobar_dia(tmp_path, DIA, lambda a, b, *_: imagenes(a, b))
    assert [x["dia"] for x in comprueba.leer(tmp_path)] == ["2026-12-20"]
    assert (tmp_path / comprueba.NOMBRE).read_text(encoding="utf-8").startswith(vieja + "\n")


@pytest.mark.parametrize("hora, minuto, tramo", [(4, 59, 7), (5, 0, 0), (7, 59, 0), (8, 0, 1)])
def test_el_tramo_del_dia_es_el_de_lima(hora, minuto, tramo):
    """A las 05:00 UTC empieza el día en Lima; a las 04:59 todavía es la última hora del anterior."""
    assert comprueba.franja_local(datetime(2026, 12, 20, hora, minuto, tzinfo=UTC)) == tramo


# --- Puntaje --------------------------------------------------------------------------------------------------------

def linea_de(celdas: dict, version="v1", dia="2026-12-20") -> dict:
    """``celdas``: {(región, ya llovía, probabilidad, tramo): (no llovió, llovió)}, igual en las cuatro ventanas."""
    c = comprueba.Cuenta()
    for (r, ya, p, tramo), cuantas in celdas.items():
        k = int(np.searchsorted(documento.PELDANOS, p))
        c.celdas[:, r, ya, k] += cuantas
        c.franjas[:, r, ya, tramo] += cuantas
        c.crudas[:, r, k] += cuantas
    return {"v": comprueba.VERSION, "dia": dia, "emitidos": 1, "recibidos": 1, "esperados": 96, "sinSaber": 0, "versiones": [version], "celdas": c.celdas.tolist(),
            "franjas": c.franjas.tolist(), "crudas": c.crudas.tolist()}


def test_el_puntaje_sale_como_a_mano():
    """100 celdas, llueve en 20. Decir siempre 20 % cuesta 20·0,64 + 80·0,04 = 16. El pronóstico dijo 80 % en 20 celdas (llovió en
    16) y 5 % en 80 (llovió en 4): 16·0,04 + 4·0,64 + 76·0,0025 + 4·0,9025 = 7. Mejora: 1 − 7/16 = 56,2 %."""
    fila = recalibra.puntaje([linea_de({(1, 0, 80, 3): (4, 16), (1, 0, 5, 3): (76, 4)})])[0]
    assert fila["mejoraPct"] == pytest.approx(56.25, abs=0.06)
    assert fila["casos"] == 100 and fila["diasConLluvia"] == 1
    assert fila["avisos"][0] == {"desdePct": 20, "vistasPct": 80.0, "falsasPct": 20.0}
    assert fila["fiabilidad"] == [[5, 5.0, 80], [80, 80.0, 20]]


def test_acertar_que_sigue_lloviendo_no_cuenta_como_anunciar_lo_que_empieza():
    lineas = [linea_de({(1, 1, 95, 3): (0, 50), (1, 0, 5, 3): (90, 10)})]
    assert recalibra.puntaje(lineas)[0]["avisos"][0]["vistasPct"] == pytest.approx(83.3)
    assert recalibra.puntaje(lineas, solo_secas=True)[0]["avisos"][0]["vistasPct"] == 0


def test_el_intervalo_sortea_dias_y_no_celdas():
    """Diez veces más celdas en los mismos dos días no son diez veces más pruebas: el intervalo queda igual."""
    def dos_dias(veces):
        return [linea_de({(1, 0, 80, 3): (0, 10 * veces), (1, 0, 5, 3): (90 * veces, 0)}, dia="2026-12-01"),
                linea_de({(1, 0, 80, 3): (10 * veces, 0), (1, 0, 5, 3): (85 * veces, 5 * veces)}, dia="2026-12-20")]
    uno, diez = (recalibra.puntaje(dos_dias(v))[0]["mejoraRango"] for v in (1, 10))
    assert uno == diez and uno[1] - uno[0] > 50


@pytest.mark.parametrize("dias, grupos", [
    ([1, 2, 3, 4, 5, 6], [0, 0, 0, 0, 0, 1]),  # cinco seguidos como mucho
    ([1, 3, 6], [0, 0, 1]),                    # a dos días siguen juntos; a tres, no
])
def test_los_dias_seguidos_se_sortean_juntos(dias, grupos):
    dias = [date(2026, 12, d) for d in dias]
    assert recalibra.bloques(dias).tolist() == grupos
    veces = recalibra.sorteo(dias)
    assert all((veces[:, i] == veces[:, j]).all() == (grupos[i] == grupos[j]) for i in range(len(dias)) for j in range(len(dias)))


# --- Corrección -----------------------------------------------------------------------------------------------------

def dias_con(dicho: int, ocurre: float, n: int, version="v1") -> list[dict]:
    """``n`` días en que se dijo ``dicho`` % y llovió en la parte ``ocurre`` de las celdas, más celdas secas bien dichas."""
    return [linea_de({(1, 0, dicho, 3): (round(1000 * (1 - ocurre)), round(1000 * ocurre)), (1, 0, 1, 3): (990, 10)}, version, f"2026-11-{i + 1:02d}") for i in range(n)]


def test_si_dice_40_y_ocurre_20_se_corrige_hacia_abajo():
    corrige = recalibra.publicada(recalibra.correccion(dias_con(40, 0.2, 30), "v1"))
    k = int(np.searchsorted(documento.PELDANOS, 40))
    assert 15 <= documento.PELDANOS[corrige[0, k]] <= 30
    assert (np.diff(corrige.astype(int), axis=1) >= 0).all()  # nunca invierte el orden de dos probabilidades


def test_no_se_corrige_si_una_region_sale_perdiendo():
    """En la sierra (2) decir 40 es demasiado; en la costa (1) es justo lo que ocurre. La corrección que arregla una daña la otra."""
    lineas = dias_con(40, 0.2, 30)
    assert recalibra.correccion(lineas, "v1")[1] != (0.0, 1.0)
    k = int(np.searchsorted(documento.PELDANOS, 40))
    for x in lineas:
        for ventana in x["crudas"]:
            ventana[2], ventana[1] = ventana[1], np.zeros_like(ventana[1]).tolist()
            ventana[1][k] = [60, 40]
    assert recalibra.correccion(lineas, "v1")[1] == (0.0, 1.0)


def _ganancia(lineas) -> np.ndarray:
    """Lo que ganaría la primera ventana cada día, como lo mira ``recalibra._si_mejora``."""
    c = np.array([x["crudas"] for x in lineas], float)
    c *= (recalibra.PESO_DIA / c.sum((2, 3, 4)))[..., None, None, None]
    return recalibra._gana(c[:, 0], recalibra.bloques(recalibra._dias(lineas))).sum(1)


def test_no_se_corrige_si_la_mejora_puede_ser_suerte():
    """30 días bien dichos salvo ocho seguidos en que casi no llovió. Sumando todo, corregir habría ayudado; pero todo viene de una
    sola racha, y en más de uno de cada 10 sorteos sin ella empeora."""
    lineas = dias_con(40, 0.4, 30)
    lineas[10:18] = dias_con(40, 0.05, 30)[10:18]
    gana = _ganancia(lineas)
    assert gana.sum() > 0 and np.quantile(recalibra.sorteo(recalibra._dias(lineas)) @ gana, 0.1) < 0  # decide el sorteo, no la suma
    assert recalibra.correccion(lineas, "v1") == {n: (0.0, 1.0) for n in rasgos.VENTANAS}


def test_cada_dia_se_juzga_con_una_correccion_que_no_lo_vio():
    """Días bien dichos y una racha de cinco en que casi no llovió. Ajustada con esa racha incluida, la corrección la mejora; sin
    haberla visto no la puede anticipar."""
    lineas = dias_con(40, 0.4, 25)
    lineas[10:15] = dias_con(40, 0.05, 25)[10:15]
    c = np.array([x["crudas"] for x in lineas], float)[:, 0]
    c *= (recalibra.PESO_DIA / c.sum((1, 2, 3)))[:, None, None, None]
    racha = c[10:15].sum((0, 1))
    con, sin = recalibra._ajusta(c.sum((0, 1))), recalibra._ajusta(c.sum((0, 1)) - racha)
    assert _ganancia(lineas)[10:15].sum() == pytest.approx(recalibra._perdida(np.array([0, 1.0]), racha) - recalibra._perdida(sin, racha))
    assert recalibra._perdida(con, racha) < recalibra._perdida(sin, racha) - 0.5


def test_la_racha_se_deja_fuera_entera():
    """Rachas de cinco días: en cuatro ocurre el 20 % y en dos el 45 %, siempre diciendo 40. Dejando fuera de a un día, sus vecinos, casi
    iguales, le dan la respuesta y corregir parece seguro. Dejando fuera la racha entera se ve que la siguiente puede ser de las otras."""
    lineas = dias_con(40, 0.2, 30)
    for d in (10, 25):
        lineas[d:d + 5] = dias_con(40, 0.45, 30)[d:d + 5]
    c = np.array([x["crudas"] for x in lineas], float)[:, 0]
    c *= (recalibra.PESO_DIA / c.sum((1, 2, 3)))[:, None, None, None]
    sorteo = recalibra.sorteo(recalibra._dias(lineas))
    assert np.quantile(sorteo @ recalibra._gana(c, np.arange(30)).sum(1), 0.1) > 1
    assert recalibra.correccion(lineas, "v1") == {n: (0.0, 1.0) for n in rasgos.VENTANAS}


def test_el_resumen_es_de_la_ventana_con_tiempo_y_solo_de_donde_no_llovia():
    """La mejora publicada es la de la ventana 4 en celdas secas, 56 % (la cuenta está en ``test_el_puntaje_sale_como_a_mano``).
    Las otras ventanas y las celdas donde ya llovía aciertan siempre: si entrara cualquiera de las dos, saldría más."""
    lineas = []
    for d in range(1, 5):
        secas = linea_de({(1, 0, 80, 3): (4, 16), (1, 0, 5, 3): (76, 4)}, dia=f"2026-12-{d:02d}")
        faciles = linea_de({(1, 0, 95, 3): (0, 20), (1, 0, 0, 3): (80, 0)})
        llovia = linea_de({(1, 1, 95, 3): (0, 500), (1, 1, 0, 3): (500, 0)})
        for tabla in ("celdas", "franjas"):
            suma = np.array(secas[tabla]) + np.array(llovia[tabla])
            suma[:3] = np.array(faciles[tabla])[:3]
            secas[tabla] = suma.tolist()
        lineas.append(secas)
    x = ciclo.resumen(lineas, datetime(2026, 12, 6, tzinfo=UTC))
    assert (x["desde"], x["hasta"], x["emitidos"], x["esperados"], x["diasConLluvia"]) == ("2026-12-01", "2026-12-04", 4, 384, 4)
    assert x["mejoraPct"] == pytest.approx(56.2, abs=0.1)


def test_lo_publicado_dice_cuantos_llegaron_y_empieza_el_dia_en_que_llego_el_primero():
    """Los días 1 y 2 todavía no había tablero; el 4 estuvo caído todo el día, y eso sí cuenta."""
    lineas = [{**linea_de({(1, 0, 80, 3): (4, 16)}, dia=f"2026-12-0{d}"), "emitidos": 90, "recibidos": n} for d, n in ((1, 0), (2, 0), (3, 50), (4, 0))]
    x = ciclo.resumen(lineas, datetime(2026, 12, 6, tzinfo=UTC))
    assert (x["desde"], x["hasta"], x["emitidos"], x["esperados"], x["diasConLluvia"]) == ("2026-12-03", "2026-12-04", 50, 192, 2)
    assert ciclo.resumen(lineas[:2], datetime(2026, 12, 6, tzinfo=UTC)) is None


@pytest.mark.parametrize("dias, cuantos", [(60, 1), (61, 0)])
def test_el_resumen_mira_60_dias(dias, cuantos):
    x = ciclo.resumen([linea_de({(1, 0, 80, 3): (4, 16)}, dia="2026-10-01")], datetime(2026, 10, 1, 5, tzinfo=UTC) + timedelta(days=dias))
    assert (x is not None) == bool(cuantos)


def test_no_se_corrige_con_pocos_dias_ni_con_los_de_otro_modelo_ni_si_ya_acierta():
    nada = {n: (0.0, 1.0) for n in rasgos.VENTANAS}
    assert recalibra.correccion(dias_con(40, 0.2, recalibra.MINIMO_DIAS - 1), "v1") == nada
    assert recalibra.correccion(dias_con(40, 0.2, recalibra.MINIMO_DIAS), "v1") != nada
    assert recalibra.correccion(dias_con(40, 0.2, 30, "v0"), "v1") == nada
    np.testing.assert_array_equal(recalibra.publicada(recalibra.correccion(dias_con(40, 0.4, 30), "v1")), IGUAL)


# --- Ciclo ----------------------------------------------------------------------------------------------------------

AHORA = datetime(2026, 12, 24, 22, 31, tzinfo=UTC)


HUANUCO = pixel(-9, -76)


class RedDeMentira:
    """El balde de la NOAA con una tormenta sobre Huánuco que va al oeste. ``malas`` son imágenes que llegan rotas; los modelos del tiempo no están."""

    def __init__(self, ultima=datetime(2026, 12, 24, 22, 10, tzinfo=UTC), malas=()):
        self.ultima, self.malas, self.pedidos = ultima, malas, []

    def imagen(self, direccion: str) -> bytes:
        self.pedidos.append(direccion)
        if "list-type" in direccion:
            hora = datetime.strptime("".join(direccion.rstrip("/").split("/")[-4:]), "%Y%m%d%H").replace(tzinfo=UTC)
            claves = [self.clave(hora + timedelta(minutes=m)) for m in range(0, 60, 10) if hora + timedelta(minutes=m) <= self.ultima]
            return f"<ListBucketResult>{''.join(f'<Key>{k}</Key>' for k in claves)}</ListBucketResult>".encode()
        hora = goes._hora_de(direccion)
        if hora in self.malas:
            return b"roto"
        paso = int((self.ultima - hora) / goes.CADA)

        def pinta(h):
            h["RRQPE"][HUANUCO[0] - 20:HUANUCO[0] + 20, HUANUCO[1] - 20 + 2 * paso:HUANUCO[1] + 20 + 2 * paso] = 300
            self.pinta_mas(h, hora)
        return nc(pinta, inicio=f"{hora:%Y-%m-%dT%H:%M}:22Z")

    def pinta_mas(self, h, hora):
        """Lo que cambia una prueba en cada imagen."""

    @staticmethod
    def clave(t: datetime) -> str:
        return f"{goes.CARPETA}/{t:%Y/%m/%d/%H}/RRQPEF_v3r0_g19_s{t:%Y%m%d%H%M}221_e{t:%Y%m%d%H%M}529_c{t:%Y%m%d%H%M}590.nc"

    def modelo(self, direccion, rango):
        raise FuenteError(f"{direccion}: HTTP 503")

    def red(self) -> ciclo.Red:
        return ciclo.Red(self.imagen, self.modelo)


@pytest.fixture
def un_ciclo(tmp_path):
    """(la red, el documento, la carpeta del archivo) de un cálculo sin modelos del tiempo."""
    red = RedDeMentira()
    return red, ciclo.correr(tmp_path, red.red(), AHORA), tmp_path


def test_sin_modelos_del_tiempo_se_dice_y_se_calcula_igual(tmp_path, capsys):
    doc = ciclo.correr(tmp_path, RedDeMentira().red(), AHORA)
    assert doc["imagen"]["hora"] == "2026-12-24T22:10:00Z" and doc["venceEn"] == "2026-12-24T23:40:00Z"
    assert _sin_modelos(doc) and "modelos del tiempo que llegaron: ninguno" in capsys.readouterr().out


def test_la_tormenta_sale_donde_esta(un_ciclo):
    doc = un_ciclo[1]
    assert not any(c["sinDato"] for c in doc["capitales"].values())
    tormenta, = doc["tormentas"]
    assert tormenta["rumbo"] == "oeste" and len(tormenta["pasado"]) == 6
    # Donde está la tormenta es más probable, y cada vez se sabe menos.
    p = _porcentajes(doc, *tormenta["centro"])
    assert p[0] >= 60 and p[0] > p[1] >= p[2]


def _sin_modelos(doc) -> bool:
    return [a["corrida"] for a in doc["ambiente"]] == [None, None]


def _porcentajes(doc, lat, lon):
    donde = documento.celda_de_probabilidad(lat, lon)
    return [documento.descomprime(v["malla"]["datos"], 250, 190)[donde] for v in doc["ventanas"]]


def test_se_guarda_lo_mismo_que_se_publica(un_ciclo):
    red, doc, carpeta = un_ciclo
    guardado = archivo.abrir(archivo.ruta(carpeta, red.ultima))
    lat, lon = doc["tormentas"][0]["centro"]
    donde = documento.celda_de_probabilidad(lat, lon)
    publicado = [documento.descomprime(v["malla"]["datos"], 250, 190)[donde] for v in doc["ventanas"]]
    assert [documento.PELDANOS[guardado.cruda[k][donde]] for k in range(4)] == publicado and guardado.ya[donde]


def test_un_hueco_en_la_imagen_sale_sin_dato_y_no_en_cero(tmp_path):
    """La NOAA no da dato en un cuadro de unos 160 km alrededor de Piura. Ahí la probabilidad es «no se sabe», en el mapa y en la lista."""
    class ConHueco(RedDeMentira):
        def pinta_mas(self, h, hora):
            y, x = pixel(-5.19, -80.63)
            h["DQF"][y - 40:y + 41, x - 40:x + 41] = 1
    doc = ciclo.correr(tmp_path, ConHueco().red(), AHORA)
    assert _porcentajes(doc, -5.19, -80.63) == [documento.SIN_DATO] * 4
    assert max(_porcentajes(doc, -16.4, -71.5)) < documento.FUERA  # Arequipa se ve
    assert sum(doc["capitales"]["20"]["sinDato"].values()) > 10 and doc["capitales"]["04"]["sinDato"] == {} and "200101" not in [d["ubigeo"] for d in doc["distritos"]]


@pytest.mark.parametrize("alto, ancho, ultima", [(45, 45, True), (45, 45, False), (4, 240, True), (4, 240, False)])
def test_cerca_de_un_hueco_no_se_da_un_numero_bajo_que_sale_de_no_haber_visto(tmp_path, alto, ancho, ultima):
    """La tormenta de Huánuco cae en un hueco de unos 180 km, o la cruza una franja de 16 km, en todas las imágenes o solo en las
    anteriores a la última. Alrededor, lo que se publique tiene que ser casi lo mismo que con la tormenta a la vista, o «sin dato».
    Con el hueco leído como seco, hasta a 96 km bajaba (aquí, 25 puntos en la peor celda)."""
    class Tapada(RedDeMentira):
        def pinta_mas(self, h, hora):
            if ultima or hora != self.ultima:
                h["DQF"][HUANUCO[0] - alto:HUANUCO[0] + alto, HUANUCO[1] - ancho:HUANUCO[1] + ancho] = 1
    visto, tapado = tmp_path / "visto", tmp_path / "tapado"
    ciclo.correr(visto, RedDeMentira().red(), AHORA)
    ciclo.correr(tapado, Tapada().red(), AHORA)
    a, b = (archivo.abrir(archivo.ruta(c, RedDeMentira().ultima)).cruda.astype(int) for c in (visto, tapado))
    con_numero = (a < documento.FUERA) & (b < documento.FUERA)
    baja = documento.PELDANOS[a[con_numero]] - documento.PELDANOS[b[con_numero]]
    assert baja.max() < (5 if ultima else 10)
    # Y no por taparlo todo: lejos de ahí se sigue diciendo.
    lejos = documento.celda_de_probabilidad(-16.4, -71.5)
    assert (b[:, *lejos] == a[:, *lejos]).all() and 0.02 < (b == documento.SIN_DATO)[a < documento.FUERA].mean() < 0.25


@pytest.mark.parametrize("cual", [None, 0, 1, 2, 3])
def test_un_hueco_en_cualquiera_de_las_imagenes_que_se_usan_pide_las_dos_cuentas(monkeypatch, cual):
    hechas = []
    monkeypatch.setattr(ciclo, "_probabilidades", lambda usa, _a, _m, a_ciegas: (hechas.append(a_ciegas) or np.zeros((*usa[0].lluvia.shape, 2), np.float32), np.zeros((4, *MUESTRA), np.uint8)))
    todas = [goes.Imagen(INICIO + n * goes.CADA, np.zeros((malla.FILAS, malla.COLUMNAS), np.float32)) for n in range(4)]
    if cual is not None:
        todas[cual].lluvia[100:110, 100:110] = np.nan
    ciclo.calcular(todas, {}, None)
    assert hechas == ([0.0] if cual is None else [0.0, rasgos.SI_LLOVIERA])


def test_solo_se_da_el_numero_donde_las_dos_cuentas_coinciden():
    una, otra = np.array([5, 5, 5, 0, 255, 254, 9], np.uint8), np.array([5, 6, 7, 3, 255, 254, 255], np.uint8)
    assert documento.donde_coinciden(una, otra).tolist() == [5, 5, 255, 255, 255, 254, 255]


def test_fuera_del_peru_no_se_da_ninguna_probabilidad(un_ciclo):
    assert _porcentajes(un_ciclo[1], -0.22, -78.51) == [documento.FUERA] * 4  # Quito
    assert _porcentajes(un_ciclo[1], -3.57, -80.46)[0] < documento.FUERA      # Tumbes, a menos de 30 km de la frontera


def test_el_documento_de_un_ciclo_cumple_el_contrato(un_ciclo):
    ruta = Path(__file__).resolve().parents[2] / "docs/tablero/contrato/validar.py"
    spec = importlib.util.spec_from_file_location("validar", ruta)
    validar = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validar)
    assert validar.validar("tormentas", json.loads(documento.escribe(un_ciclo[1]))) == []


def test_sin_imagen_nueva_no_se_baja_ni_se_calcula_nada(un_ciclo):
    red, _, carpeta = un_ciclo
    red.pedidos.clear()
    assert ciclo.correr(carpeta, red.red(), AHORA + timedelta(minutes=4)) is None
    assert not [u for u in red.pedidos if u.endswith(".nc")]  # sin imagen nueva no se baja nada


def test_la_imagen_vieja_no_se_presenta_como_ahora(tmp_path):
    ultima = AHORA - ciclo.EDAD_MAXIMA
    assert ciclo.elegir({ultima: "a"}, AHORA) == ["a"]
    with pytest.raises(FuenteError, match="hace 46 minutos .máximo 45."):
        ciclo.elegir({ultima - timedelta(minutes=1): "a"}, AHORA)
    with pytest.raises(FuenteError, match="ninguna imagen"):
        ciclo.elegir({}, AHORA)


def test_con_una_imagen_rota_en_medio_sigue_y_con_dos_se_detiene(tmp_path):
    ultima = RedDeMentira().ultima
    una = RedDeMentira(malas={ultima - timedelta(minutes=10)})
    assert ciclo.correr(tmp_path / "a", una.red(), AHORA)["demo"] is False
    dos = RedDeMentira(malas={ultima - timedelta(minutes=10), ultima - timedelta(minutes=20)})
    with pytest.raises(FuenteError, match="solo se pudieron leer 2 imágenes de 4"):
        ciclo.correr(tmp_path / "b", dos.red(), AHORA)
    with pytest.raises(FuenteError, match="no se pudo leer la imagen de las 22:10"):
        ciclo.correr(tmp_path / "c", RedDeMentira(malas={ultima}).red(), AHORA)
    assert not (tmp_path / "b").exists() and not (tmp_path / "c").exists()  # lo que no se pudo calcular no se archiva


def test_si_no_se_puede_comprobar_un_dia_queda_dicho_y_sigue_pendiente(tmp_path):
    archivo.guardar(tmp_path, pronostico())

    def cae(direccion):
        raise FuenteError(f"{direccion}: HTTP 500")
    intentos = Intentos()
    ciclo.poner_al_dia(tmp_path, ciclo.Red(cae, cae), INICIO + timedelta(days=2), print, intentos)
    assert "HTTP 500" in intentos.deja()["contar 2026-12-20"]["motivo"]
    assert comprueba.pendientes(tmp_path, INICIO + timedelta(days=2)) == [DIA]
