"""Lo que un radar marca y no es lluvia: no cuenta, no se anuncia, y si se cuela el examen se da cuenta comparando con el satélite."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy", reason="necesita requirements-tormentas.txt")
pytest.importorskip("cv2", reason="necesita requirements-tormentas.txt")

from enso.radar import documento as dc, pronostico as pr, rejilla as rj  # noqa: E402
from enso.tormentas import malla  # noqa: E402
from tests.radar_de_mentira import Mancha, lluvia, png  # noqa: E402
from tools import radar_archivo, radar_dibujo as dibujo, radar_ecos as ec, radar_examen as ex, radar_plan as plan, radar_vivo  # noqa: E402

HORA = datetime(2026, 12, 27, 18, 0, tzinfo=timezone.utc)
MINUTO = timedelta(minutes=1)
LIMA = rj.REJILLAS["LIM"]
FIXTURES = Path(__file__).parent / "fixtures"


def ecos(semilla: int, km2: float, cuantos: int = 40, mm: float = 3.0) -> np.ndarray:
    """Cuadraditos de ese tamaño que no se tocan, repartidos en lo que ve el radar de Lima y en otros sitios en cada imagen."""
    azar, lado, campo = np.random.default_rng(semilla), round(np.sqrt(km2) / LIMA.km), lluvia("LIM", [], 0)
    sitios = np.zeros(campo.shape, bool)
    sitios[::lado + 2, ::lado + 2] = True
    for celda in azar.choice(np.flatnonzero(sitios & rj.alcanza("LIM")), cuantos, replace=False):
        f, c = np.unravel_index(celda, campo.shape)
        campo[f:f + lado, c:c + lado] = np.where(np.isnan(campo[f:f + lado, c:c + lado]), np.nan, mm)
    return campo


def serie(campos) -> ex.Serie:
    """Una imagen cada 5 minutos."""
    campos = list(campos)
    return ex.Serie("LIM", [HORA + 5 * k * MINUTO for k in range(len(campos))], campos, [False] * len(campos))


def satelite(mm: float, horas: int = 5) -> ec.Satelite:
    """La misma lluvia en todas partes, desde una hora antes."""
    cuando = [HORA - timedelta(hours=1) + 10 * k * MINUTO for k in range(6 * horas + 1)]
    return ec.Satelite(cuando, np.stack([ec._recorta("LIM", np.full((malla.FILAS, malla.COLUMNAS), mm))] * len(cuando)))


# --- El eco chico no es lluvia --------------------------------------------------------------------------------------

@pytest.mark.parametrize("km2, queda", [(1.0, False), (2.25, False), (4.0, True), (9.0, True)])
def test_un_eco_cuenta_desde_los_cuatro_kilometros_cuadrados(km2, queda):
    campo = lluvia("LIM", [], 0)
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    lado = round(np.sqrt(km2) / LIMA.km)
    campo[f:f + lado, c + 8:c + 8 + lado] = 30
    limpio = pr.sin_sueltos(campo, LIMA.celdas_de(LIMA.minimo))
    assert np.nanmax(limpio) == (30 if queda else 0)
    assert np.array_equal(np.isnan(limpio), np.isnan(campo)), "lo que no se ve sigue sin saberse"


def test_un_centro_chico_dentro_de_una_lluvia_debil_no_se_borra():
    """Lo fuerte de una tormenta puede medir medio kilómetro. Lo que se mide es el eco entero."""
    campo = lluvia("LIM", [Mancha(15, 0, mm=0.6, km=4)], 0)
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    campo[f, c + round(15 / LIMA.km)] = 25
    assert np.nanmax(pr.sin_sueltos(campo, LIMA.celdas_de(LIMA.minimo))) == 25


@pytest.mark.parametrize("clave", ["PIU", "ICA"])
def test_en_piura_y_en_ica_una_celda_ya_mide_lo_minimo_y_no_se_borra_nada(clave):
    campo = lluvia(clave, [], 0)
    f, c = rj.REJILLAS[clave].celda(*rj.REJILLAS[clave].ciudad[1:])
    campo[f, c + 20] = 8
    r = rj.REJILLAS[clave]
    assert np.array_equal(pr.sin_sueltos(campo, r.celdas_de(r.minimo)), campo, equal_nan=True)


def test_el_examen_ya_no_llama_lluvia_a_los_ecos_sueltos():
    """Con los ecos sueltos «llovía» en casi todas partes, como en la Mac el 29 de diciembre de 2026; sin ellos, en ninguna."""
    s = serie(ecos(k, 1.0, 150) for k in range(45))
    con, sin = (ex.casos(x)["lluvia", 1].si for x in (s, ex.sin_sueltos(s)))
    assert con.mean() > 0.4 and sin.size > 1000 and not sin.any()


def test_la_pagina_no_anuncia_ecos_sueltos_y_si_una_tormenta_entre_ellos(tmp_path):
    """De la imagen al documento, por el camino del programa de la Mac."""
    def sale(manchas: list[Mancha]) -> dict:
        rutas = {}
        for k, m in enumerate((-20, -10, 0)):
            campo = np.fmax(ecos(k, 1.0, 60, 8.0), lluvia("LIM", manchas, m))
            rutas[HORA + m * MINUTO] = tmp_path / f"{len(manchas)}-{k}.png"
            rutas[HORA + m * MINUTO].write_bytes(png("LIM", campo))
        return dc.de_un_radar("LIM", radar_vivo.lee(tmp_path, "LIM", rutas, []))
    nada, tormenta = sale([]), sale([Mancha(20, 0, -15, 0, 15, 3)])
    assert nada["distritos"] == [] and nada["manchas"] == [] and nada["ciudad"]["lluvia"] is None
    assert len(tormenta["manchas"]) == 1 and tormenta["ciudad"]["lluvia"]["hora"] and tormenta["distritos"]


# --- El satélite hace de árbitro ------------------------------------------------------------------------------------

def test_con_el_cielo_seco_se_elige_el_eco_mas_chico_que_ya_no_marca_lluvia():
    """Los ecos miden 1 km²: contar desde 1 todavía los deja pasar; desde 2 ya no."""
    s = serie(ecos(k, 1.0, 150) for k in range(45))
    tabla = {km2: ec.compara(ex.sin_sueltos(s, km2), satelite(0)) for km2 in ec.MINIMOS}
    assert tabla[0.0]["ciudad"]["secos"] > 300 and tabla[1.0]["ciudad"]["marcaEnSecoPct"] > 30 and tabla[2.0]["ciudad"]["marcaEnSecoPct"] == 0
    assert ec.elige("LIM", tabla) == 2.0


def test_si_ni_asi_se_le_puede_creer_no_hay_examen():
    """Ecos anchos, donde el satélite no ve nada: no se arregla con el tamaño y no se da ninguna nota."""
    dice = ec.informe(serie(ecos(k, 25.0, 12) for k in range(30)), satelite(0))
    assert dice["minimoKm2"] is None and "examen" not in dice
    assert dice["segunElMinimo"]["16.0"]["ciudad"]["marcaEnSecoPct"] > 30 and dice["ecos"]["km2"][1] >= 20


def test_la_lluvia_de_verdad_pasa_y_se_examina():
    s = serie(lluvia("LIM", [Mancha(12, 0, -10, 0, 12, 5)], 5 * k) for k in range(40))
    dice = ec.informe(s, satelite(4))
    ciudad = dice["segunElMinimo"]["4.0"]["ciudad"]
    assert ciudad["conLluvia"] > 100 and ciudad["secos"] == 0 and ciudad["marcaConLluviaPct"] == dice["segunElMinimo"]["0.0"]["ciudad"]["marcaConLluviaPct"] > 20
    assert dice["ecos"]["siguenPct"] > 90, "una tormenta sigue ahí a los 5 minutos"


def test_sin_un_solo_caso_seco_no_se_da_por_bueno():
    """Que el satélite vea lluvia en todas partes no dice nada de los ecos falsos."""
    s = serie(ecos(k, 1.0, 150) for k in range(30))
    assert ec.elige("LIM", {km2: ec.compara(ex.sin_sueltos(s, km2), satelite(4)) for km2 in ec.MINIMOS}) is None


def test_en_piura_la_cuenta_sale_y_no_cambia_nada_sola():
    malo = {"ciudad": {"secos": 100, "marcaEnSecoPct": 50.0}}
    assert ec.elige("PIU", {km2: malo for km2 in ec.MINIMOS}) == rj.MINIMO_KM2


@pytest.mark.parametrize("quita, sabe", [((), True), ((7,), True), ((7, 8), False), (range(8), False)])
def test_un_hueco_del_satelite_no_es_un_cielo_seco(quita, sabe):
    """Entre dos imágenes hay 10 minutos: con una menos todavía se sabe, con dos ya no; ni si falta el comienzo."""
    s = satelite(0)
    queda = [k for k in range(len(s.horas)) if k not in quita]
    vio = ec.que_vio("LIM", ec.Satelite([s.horas[k] for k in queda], s.clases[queda]), HORA, HORA + 30 * MINUTO)
    assert (vio is not None) is sabe


def test_donde_el_satelite_no_tiene_dato_no_dice_que_esta_seco():
    s = satelite(0)
    s.clases[8] = ec.SIN_DATO
    seco, llueve = ec.que_vio("LIM", s, HORA, HORA + 30 * MINUTO)
    assert not seco.any() and not llueve.any()


def test_en_los_dias_del_primer_examen_el_satelite_no_vio_lluvia_cerca_de_lima():
    """Lo que publicó la NOAA del 25 al 29 de diciembre de 2026. Llovía en la sierra, así que no es que el satélite estuviera ciego."""
    sat = ec.abre(FIXTURES / "tormentas-satelite-lima-2026-12.npz")
    ciudad, ve = ex._junto_a_la_ciudad("LIM"), rj.alcanza("LIM")
    vistos = [ec.que_vio("LIM", sat, HORA + 30 * k * MINUTO, HORA + 30 * (k + 1) * MINUTO) for k in range(-126, 69)]
    assert len(vistos) == 195 and None not in vistos
    assert not any(llueve[ciudad & ve].any() for _, llueve in vistos)
    assert np.mean([seco[ciudad & ve].mean() for seco, _ in vistos]) > 0.95 and np.mean([llueve[ve].any() for _, llueve in vistos]) > 0.02


def test_el_satelite_se_guarda_en_poco_y_sigue_desde_donde_quedo(tmp_path):
    """Lo que no se pudo ver queda como no visto, y lo que llueve en una celda cae en la celda del radar que le toca."""
    pedidos, ahora = [], HORA + timedelta(hours=14)
    f, c = (int(x) for x in malla.celda(*LIMA.ciudad[1:]))

    def trae(desde, hasta):
        pedidos.append((desde - HORA) // MINUTO)
        cuando = [HORA + 10 * k * MINUTO for k in range(200) if desde <= HORA + 10 * k * MINUTO <= hasta]
        todo = np.zeros((malla.FILAS, malla.COLUMNAS))
        todo[f, c], todo[:, 0] = 7, np.nan
        return [SimpleNamespace(hora=h, lluvia=todo) for h in cuando]
    uno = ec.baja(tmp_path / "s.npz", "LIM", HORA, ahora, trae)
    dos = ec.baja(tmp_path / "s.npz", "LIM", HORA, ahora + timedelta(hours=1), trae)
    assert pedidos == [0, 721, 841] and [len(x.horas) for x in (uno, dos)] == [85, 91] and len(set(dos.horas)) == 91
    assert (tmp_path / "s.npz").stat().st_size < 10_000 and (dos.clases == 3).sum() == 91
    _, llueve = ec.que_vio("LIM", dos, HORA + 60 * MINUTO, HORA + 90 * MINUTO)
    assert llueve[LIMA.celda(*LIMA.ciudad[1:])] and 0.001 < llueve.mean() < 0.02


def test_las_dos_ordenes_de_las_imagenes_guardadas_a_la_cuenta(tmp_path, capsys):
    """Hora y media de ecos sueltos guardada como la guarda la Mac: ninguna de las dos los toma por lluvia, y la segunda dice cuántas veces engañaban."""
    archivo, radar = radar_archivo.Archivo(tmp_path), plan.RADARES["LIM"]
    for k in range(19):
        h = HORA + 5 * k * MINUTO
        archivo.pone("LIM", h, png("LIM", ecos(k, 1.0, 150)), h, radar.escala, radar.ancho_mapa)
    archivo.cierra()
    ec.baja(tmp_path / "s.npz", "LIM", HORA - timedelta(hours=1), HORA + timedelta(hours=3), lambda desde, hasta: [
        SimpleNamespace(hora=desde + 10 * k * MINUTO, lluvia=np.zeros((malla.FILAS, malla.COLUMNAS))) for k in range(25)])
    con = ["juzga", "--archivo", str(tmp_path), "--radar", "LIM", "--dias", "1", "--hasta", str(HORA.date()), "--procesos", "1"]
    assert ex.main(con) == 0
    solo = json.loads(capsys.readouterr().out)
    assert ec.main([*con, "--satelite", str(tmp_path / "s.npz")]) == 0
    dice = json.loads(capsys.readouterr().out)
    assert solo["imagenes"] == dice["examen"]["imagenes"] == 19 and dice["minimoKm2"] == 2 and dice["segunElMinimo"]["0.0"]["ciudad"]["marcaEnSecoPct"] > 40
    for nota in (solo, dice["examen"]):
        assert nota["lluvia"]["ventanas"]["1"]["casos"] > 50 and nota["lluvia"]["ventanas"]["1"]["llovio"] == 0


def test_la_casilla_de_un_milimetro_en_lima_es_la_de_23_dbz():
    """Si cambia la escala, «desde cuándo es lluvia» tiene que seguir siendo lo mismo en el programa que baja y en el que calcula."""
    from tools import radar_malla as rm
    assert rm.DE_DBZ[dibujo.DBZ.desde] >= pr.UMBRALES["lluvia"] > rm.DE_DBZ[dibujo.DBZ.desde - 1]
