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
    return ex.Serie("LIM", [HORA + 5 * k * MINUTO for k in range(len(campos))], campos, [False] * len(campos), np.zeros(campos[0].shape))


def satelite(mm: float, horas: int = 5) -> ec.Satelite:
    """La misma lluvia en todas partes, desde una hora antes."""
    cuando = [HORA - timedelta(hours=1) + 10 * k * MINUTO for k in range(6 * horas + 1)]
    return ec.Satelite(cuando, np.stack([ec._recorta("LIM", np.full((malla.FILAS, malla.COLUMNAS), mm))] * len(cuando)))


#: A 46 km de la ciudad, donde ya no cuenta como cerca, y a la vista del radar.
SIERRA = Mancha(46, 7.5, mm=12, km=4)


def en_la_sierra(campo: np.ndarray) -> np.ndarray:
    """Con una tormenta de verdad que no se mueve: sin ninguna, nada diría que ese radar ve la lluvia."""
    return np.fmax(campo, lluvia("LIM", [SIERRA], 0))


def mm_en_la_sierra() -> np.ndarray:
    """Lo mismo como lo publica el satélite: ahí llueve, y en todo lo demás nada."""
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    fila, columna = malla.celda(*LIMA.punto(f - SIERRA.norte / LIMA.km, c + SIERRA.este / LIMA.km))
    mm = np.zeros((malla.FILAS, malla.COLUMNAS))
    mm[fila - 2:fila + 3, columna - 2:columna + 3] = 4  # unos 20 km de lado
    return mm


def satelite_en_la_sierra(horas: int = 5) -> ec.Satelite:
    seco = satelite(0, horas)
    return seco._replace(clases=np.stack([ec._recorta("LIM", mm_en_la_sierra())] * len(seco.horas)))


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

def por_tamano(s: ex.Serie, sat: ec.Satelite) -> dict:
    return {ec.Filtro(km2): {**ec.compara(ex.sin_sueltos(s, km2), sat), "aCiegasPct": 0, "aCiegasCiudadPct": 0} for km2 in ec.MINIMOS}


def test_se_elige_el_eco_mas_chico_que_ya_no_marca_donde_no_llueve():
    """Los falsos miden 6,25 km²: contar desde 4 todavía los deja pasar; desde 8 ya no. La tormenta de la sierra queda igual."""
    s = serie(en_la_sierra(ecos(k, 6.25, 60)) for k in range(45))
    tabla = por_tamano(s, satelite_en_la_sierra())
    nada, cuatro, ocho = (tabla[ec.Filtro(km2)]["ciudad"] for km2 in (0, 4, 8))
    assert nada["secos"] > 300 and cuatro["marcaEnSecoPct"] > 30 and cuatro["marcasEnSecoPct"] > 50 and ocho["marcaEnSecoPct"] == 0
    assert ec.elige("LIM", tabla) == ec.Filtro(8)


def test_con_un_cielo_del_todo_seco_no_se_da_por_bueno_a_ninguno():
    """Un radar que no marca nunca tampoco se equivoca."""
    assert ec.elige("LIM", por_tamano(serie(lluvia("LIM", [], 0) for _ in range(30)), satelite(0))) is None


def _de_la_mac(clave: str) -> dict[ec.Filtro, dict]:
    """Lo que salió con las imágenes de verdad. Ese día todavía no se contaba aparte lo que queda a ciegas cerca de la ciudad: va lo de todo el alcance."""
    hay = json.loads((FIXTURES / "radar-ecos-2026-12.json").read_text(encoding="utf-8"))[clave]
    tabla = {}
    for fila in hay["filas"]:
        x = dict(zip(hay["columnas"], fila))
        partes = {parte: hay["iguales"][parte] | {k.split(".")[1]: v for k, v in x.items() if k.startswith(f"{parte}.")} for parte in ("todo", "ciudad")}
        tabla[ec.Filtro(x["km2"], x["imagenes"], x["seguidoPct"] / 100 or None)] = {**partes, "aCiegasPct": x["aCiegasPct"], "aCiegasCiudadPct": x["aCiegasPct"]}
    return tabla


def test_con_las_imagenes_de_verdad_ningun_filtro_hace_creible_al_radar_de_lima():
    tabla = _de_la_mac("LIM")
    assert set(tabla) == set(ec.FILTROS) and ec.elige("LIM", tabla) is None
    solo_la_primera = [f for f in ec.FILTROS if tabla[f]["ciudad"]["marcaEnSecoPct"] < ec.FALSA]
    assert len(solo_la_primera) == 13, "con la primera regla sola pasaban"
    assert min(tabla[f]["todo"]["marcasEnSecoPct"] for f in solo_la_primera if tabla[f]["todo"]["marcaConLluviaPct"] > 10) > 50, "y más de la mitad de lo que marcaban era falso"


def test_el_radar_de_piura_no_se_equivoca_como_el_de_lima():
    """Sin filtrar nada, de cada 100 marcas 15 caen donde el satélite no ve lluvia; en Lima, 85."""
    piura, lima = (_de_la_mac(clave)[ec.Filtro(0)]["todo"]["marcasEnSecoPct"] for clave in ("PIU", "LIM"))
    assert piura < ec.ENGANA < 80 < lima


def test_si_ni_asi_se_le_puede_creer_no_hay_examen():
    """Ecos anchos, donde el satélite no ve nada: no se arregla con el tamaño y no se da ninguna nota."""
    dice = ec.informe(serie(ecos(k, 25.0, 12) for k in range(30)), satelite(0))
    assert dice["filtro"] is None and "examen" not in dice
    assert dice["segunElFiltro"]["16 km²"]["ciudad"]["marcaEnSecoPct"] > 30 and dice["ecos"]["km2"][1] >= 20


def test_la_lluvia_de_verdad_pasa_y_se_examina():
    s = serie(lluvia("LIM", [Mancha(12, 0, -10, 0, 12, 5)], 5 * k) for k in range(40))
    dice = ec.informe(s, satelite(4))
    ciudad = dice["segunElFiltro"]["4 km²"]["ciudad"]
    assert ciudad["conLluvia"] > 100 and ciudad["secos"] == 0 and ciudad["marcaConLluviaPct"] == dice["segunElFiltro"]["0 km²"]["ciudad"]["marcaConLluviaPct"] > 20
    assert max(p for _, p in dice["ratos"]) > 50 and [m for m, _ in dice["ratos"]][:3] == [0, 30, 60]
    assert dice["ecos"]["siguenPct"] > 90, "una tormenta sigue ahí a los 5 minutos"


def test_sin_un_solo_caso_seco_no_se_da_por_bueno():
    """Que el satélite vea lluvia en todas partes no dice nada de los ecos falsos."""
    s = serie(ecos(k, 1.0, 150) for k in range(30))
    assert ec.elige("LIM", por_tamano(s, satelite(4))) is None


def test_en_piura_la_cuenta_sale_y_no_cambia_nada_sola():
    malo = {"ciudad": {"secos": 100, "marcaEnSecoPct": 50.0}}
    assert ec.elige("PIU", {f: malo for f in ec.FILTROS}) == ec.Filtro(rj.MINIMO_KM2)


def _tres_dias(titila: float, llueve_el: int = -1) -> tuple[ex.Serie, ec.Satelite, tuple[int, int]]:
    """Tres días, tres horas de cada uno. Al este de la ciudad hay un sitio de 25 km² que marca en una de cada tantas imágenes; un día, además, llueve de verdad ahí. En la sierra
    llueve siempre."""
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    horas, campos, cuando, clases = [], [], [], []
    for d in range(3):
        for k in range(37):
            campo = en_la_sierra(lluvia("LIM", [], 0))
            if d == llueve_el or k % round(1 / titila) == 0:
                campo[f - 5:f + 5, c + 10:c + 20] = 12 if d == llueve_el else 3
            horas.append(HORA + timedelta(days=d, minutes=5 * k)), campos.append(campo)
        dia = satelite(4, 6) if d == llueve_el else satelite_en_la_sierra(6)
        cuando += [h + timedelta(days=d) for h in dia.horas]
        clases.append(dia.clases)
    return ex.Serie("LIM", horas, campos, [False] * len(horas), np.zeros(campos[0].shape)), ec.Satelite(cuando, np.concatenate(clases)), (f, c + 15)


@pytest.mark.parametrize("titila, elige", [(1 / 18, ec.Filtro(0, 1, 0.05)), (1 / 4, ec.Filtro(0, 1, 0.1))])
def test_un_sitio_que_marca_seguido_sin_lluvia_se_deja_de_usar(titila, elige, monkeypatch):
    """Es ancho, así que el tamaño no lo quita. Con el filtro ese sitio queda sin saberse, no seco."""
    monkeypatch.setattr(ec, "FILTROS", tuple(f for f in ec.FILTROS if f.km2 in (0, 16) and f.imagenes == 1))
    s, sat, sitio = _tres_dias(titila)
    dice = ec.informe(s, sat)
    assert dice["filtro"] == str(elige) and dice["segunElFiltro"]["16 km²"]["ciudad"]["marcaEnSecoPct"] > 5
    sin, ciego = ec.sin_seguidos(s, ec._secas(s, sat), elige.seguido)
    assert all(np.isnan(x[sitio]) for x in sin.lluvia) and 0 < ciego["aCiegasPct"] < 3 < ciego["aCiegasCiudadPct"] < 25


def test_lo_que_se_dejo_a_ciegas_no_cuenta_como_acierto():
    """El radar no marca nada ahí porque se le quitó: contarlo como seco y bien sería premiar que se calle."""
    s = serie(en_la_sierra(lluvia("LIM", [], 0)) for _ in range(20))
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    tapada = [x.copy() for x in s.lluvia]
    for x in tapada:
        x[f - 6:f + 7, c + 4:c + 17] = np.nan
    todos, menos = (ec.compara(x, satelite_en_la_sierra())["ciudad"] for x in (s, s._replace(lluvia=tapada)))
    assert todos["marcaEnSecoPct"] == menos["marcaEnSecoPct"] == 0 and todos["secos"] - menos["secos"] > 10 and menos["dudosos"] == todos["dudosos"]


def _con_uno_del_este(desde_km: float, paso_km: float, imagenes=range(12)) -> ex.Serie:
    """Un eco de 4 km² al este de la ciudad, que en cada imagen está ``paso_km`` más allá. En las demás no hay nada."""
    f, c = LIMA.celda(*LIMA.ciudad[1:])
    campos = [lluvia("LIM", [], 0) for _ in range(12)]
    for k in imagenes:
        este = c + round((desde_km + paso_km * k) / LIMA.km)
        campos[k][f:f + 4, este:este + 4] = 5
    return serie(campos)


def marcadas(s: ex.Serie) -> list[int]:
    return [k for k, x in enumerate(s.lluvia) if np.nanmax(x) > 0]


def test_la_lluvia_que_avanza_dura_y_lo_que_titila_no():
    avanza = _con_uno_del_este(3, 2.5)
    assert marcadas(ec.que_duran(avanza, 1)) == list(range(12)) and marcadas(ec.que_duran(avanza, 3)) == list(range(12)), "de las primeras no se sabe qué había antes"
    titila = _con_uno_del_este(3, 0, imagenes=(3, 5, 6, 8, 9, 10))
    assert marcadas(ec.que_duran(titila, 2)) == [6, 9, 10] and marcadas(ec.que_duran(titila, 3)) == [10]
    assert marcadas(ec.que_duran(_con_uno_del_este(3, 6), 2)) == [0], "seis kilómetros más allá, cinco minutos después, es otro eco"


def _da_vueltas(k: int) -> np.ndarray:
    """Un eco de 25 km² a 10 km de la ciudad: en cada imagen, a un tercio de vuelta de donde estaba en la anterior."""
    campo, (f, c), rumbo = lluvia("LIM", [], 0), LIMA.celda(*LIMA.ciudad[1:]), 2 * np.pi * k / 3
    f, c = f + round(10 * np.cos(rumbo) / LIMA.km), c + round(10 * np.sin(rumbo) / LIMA.km)
    campo[f - 5:f + 5, c - 5:c + 5] = 4
    return campo


def test_ecos_anchos_que_cambian_de_sitio_se_quitan_porque_no_duran(monkeypatch):
    """El tamaño no los quita, y con un solo día tampoco hay de dónde aprender los sitios. Lo que se examina ya va sin ellos."""
    monkeypatch.setattr(ec, "FILTROS", tuple(f for f in ec.FILTROS if f.km2 in (0, 16) and f.seguido in (None, 0.02)))
    dice = ec.informe(serie(en_la_sierra(_da_vueltas(k)) for k in range(45)), satelite_en_la_sierra())
    assert [dice["segunElFiltro"][f]["ciudad"]["marcaEnSecoPct"] > 20 for f in ("0 km²", "16 km²", "0 km², 2 imágenes")] == [True, True, False]
    assert dice["filtro"] == "0 km², 2 imágenes" and dice["examen"]["lluvia"]["ventanas"][1]["ciudad"]["llovio"] == 0


def test_despues_de_un_hueco_no_se_borra_lo_que_no_se_pudo_comparar():
    s = _con_uno_del_este(3, 0, imagenes=(3, 6))
    con_hueco = s._replace(horas=[h + (k >= 6) * 10 * MINUTO for k, h in enumerate(s.horas)])
    assert marcadas(ec.que_duran(s, 2)) == [] and marcadas(ec.que_duran(con_hueco, 2)) == [6]
    assert np.array_equal(np.isnan(ec.que_duran(s, 2).lluvia[4]), np.isnan(s.lluvia[4]))


def test_la_lluvia_debil_de_alrededor_no_se_borra():
    """Si se borrara, una tormenta ancha con un centro chico pasaría por eco suelto."""
    debil = [lluvia("LIM", [Mancha(15, 0, mm=0.6, km=4)], 0) for _ in range(4)]
    assert all(np.array_equal(a, b, equal_nan=True) for a, b in zip(ec.que_duran(serie(debil), 3).lluvia, debil))


def test_un_dia_no_se_limpia_con_lo_que_se_aprendio_de_el():
    """Dos días secos y limpios, y uno en que el sitio marca siempre con el satélite seco: ese día no sabe que es falso, y los otros sí."""
    s, sat, sitio = _tres_dias(1 / 40)
    for k in range(74, 111):
        s.lluvia[k][sitio] = 9
    sin, _ = ec.sin_seguidos(s, ec._secas(s, sat), 0.1)
    assert [bool(np.isnan(sin.lluvia[k][sitio])) for k in (5, 42, 79)] == [True, True, False]


def test_la_lluvia_de_un_dia_no_vuelve_sospechoso_al_sitio():
    """El satélite la vio: esas imágenes no cuentan para decir que ahí se marca sin lluvia."""
    s, sat, sitio = _tres_dias(1 / 40, llueve_el=0)
    sin, ciego = ec.sin_seguidos(s, ec._secas(s, sat), 0.05)
    assert ciego == {"aCiegasPct": 0, "aCiegasCiudadPct": 0} and sin.lluvia[3][sitio] == 12


BUENO = {"ciudad": {"secos": 100, "marcaEnSecoPct": 0.5}, "todo": {"marcasEnSecoPct": 10.0, "marcaConLluviaPct": 50.0}, "aCiegasPct": 10.0, "aCiegasCiudadPct": 10.0}


@pytest.mark.parametrize("cambia", [{"ciudad": {"secos": 0, "marcaEnSecoPct": None}}, {"ciudad": {"secos": 100, "marcaEnSecoPct": 2.0}},
                                    {"todo": {"marcasEnSecoPct": 20.0, "marcaConLluviaPct": 50.0}}, {"todo": {"marcasEnSecoPct": 10.0, "marcaConLluviaPct": 29.0}},
                                    {"todo": {"marcasEnSecoPct": None, "marcaConLluviaPct": 0.0}}, {"aCiegasPct": 26.0}, {"aCiegasCiudadPct": 26.0}],
                         ids=["sin casos secos", "marca en seco", "casi todo falso", "se calla", "no marca nunca", "a ciegas", "la ciudad a ciegas"])
def test_cada_condicion_alcanza_para_descartar_un_filtro(cambia):
    f, sin = ec.Filtro(8), {**BUENO, "todo": {"marcasEnSecoPct": 80.0, "marcaConLluviaPct": 60.0}, "ciudad": {"secos": 100, "marcaEnSecoPct": 50.0}}
    assert ec.elige("LIM", {ec.Filtro(0): sin, f: BUENO}) == f and ec.elige("LIM", {ec.Filtro(0): sin, f: {**BUENO, **cambia}}) is None


def test_de_los_que_sirven_queda_el_que_mas_lluvia_conserva():
    mejor = {**BUENO, "todo": {**BUENO["todo"], "marcaConLluviaPct": 55.0}}
    sin = {**BUENO, "todo": {"marcasEnSecoPct": 80.0, "marcaConLluviaPct": 60.0}}
    assert ec.elige("LIM", {ec.Filtro(0): sin, ec.Filtro(4, 3, 0.02): BUENO, ec.Filtro(16, 2): mejor, ec.Filtro(16, 3): mejor}) == ec.Filtro(16, 2)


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


def test_en_piura_esos_mismos_dias_si_llovio_y_ahi_se_ve_cuanta_lluvia_borra_un_filtro():
    """La misma cuenta, con una imagen cada 20 minutos: alcanza para que ningún rato quede sin saberse."""
    sat, ciudad = ec.abre(FIXTURES / "tormentas-satelite-piura-2026-12.npz"), ex._junto_a_la_ciudad("PIU") & rj.alcanza("PIU")
    vistos = [ec.que_vio("PIU", sat, HORA + 30 * k * MINUTO, HORA + 30 * (k + 1) * MINUTO) for k in range(-126, 69)]
    assert None not in vistos and 0.15 < np.mean([llueve[ciudad].mean() for _, llueve in vistos]) < 0.4
    assert np.mean([seco[ciudad].mean() for seco, _ in vistos]) > 0.2, "y hubo ratos secos con los que comparar"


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
    """Hora y media de ecos sueltos, y una tormenta en la sierra, guardada como la guarda la Mac: ninguna de las dos los toma por lluvia, y la segunda dice cuántas veces engañaban."""
    archivo, radar = radar_archivo.Archivo(tmp_path), plan.RADARES["LIM"]
    for k in range(19):
        h = HORA + 5 * k * MINUTO
        archivo.pone("LIM", h, png("LIM", en_la_sierra(ecos(k, 1.0, 150))), h, radar.escala, radar.ancho_mapa)
    archivo.cierra()
    ec.baja(tmp_path / "s.npz", "LIM", HORA - timedelta(hours=1), HORA + timedelta(hours=3), lambda desde, hasta: [
        SimpleNamespace(hora=desde + 10 * k * MINUTO, lluvia=mm_en_la_sierra()) for k in range(25)])
    con = ["juzga", "--archivo", str(tmp_path), "--radar", "LIM", "--dias", "1", "--hasta", str(HORA.date()), "--procesos", "1"]
    assert ex.main(con) == 0
    solo = json.loads(capsys.readouterr().out)
    assert ec.main([*con, "--satelite", str(tmp_path / "s.npz")]) == 0
    dice = json.loads(capsys.readouterr().out)
    assert solo["imagenes"] == dice["examen"]["imagenes"] == 19 and dice["filtro"] == "4 km²" and dice["segunElFiltro"]["0 km²"]["ciudad"]["marcaEnSecoPct"] > 40
    for nota in (solo, dice["examen"]):
        ventana = nota["lluvia"]["ventanas"]["1"]
        assert ventana["ciudad"]["casos"] > 50 and ventana["ciudad"]["llovio"] == 0 < ventana["llovio"]


def test_la_casilla_de_un_milimetro_en_lima_es_la_de_23_dbz():
    """Si cambia la escala, «desde cuándo es lluvia» tiene que seguir siendo lo mismo en el programa que baja y en el que calcula."""
    from tools import radar_malla as rm
    assert rm.DE_DBZ[dibujo.DBZ.desde] >= pr.UMBRALES["lluvia"] > rm.DE_DBZ[dibujo.DBZ.desde - 1]
