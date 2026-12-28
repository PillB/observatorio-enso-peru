"""Control de pluviómetros (enso/estaciones, docs/estaciones-y-rios.md) con respuestas reales y fallas inyectadas.

Lo esperado sale de los datos crudos, contado aparte, o de una falla que la prueba misma provoca: nunca del código que
se prueba.
"""

from __future__ import annotations

import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
h5py = pytest.importorskip("h5py")
import estaciones_base as B  # noqa: E402
from estaciones_base import corrida  # noqa: E402, F401
from jsonschema import Draft202012Validator  # noqa: E402

from enso.estaciones import archivo, lluvia, modelo, revisa, satelite, veredicto  # noqa: E402
from tools import ajusta_estaciones as ajuste  # noqa: E402
from tools import deriva_tablero  # noqa: E402
from tools import prueba_estaciones as prueba  # noqa: E402

ESQUEMA = Path(__file__).resolve().parents[2] / "docs/estaciones/pluviometros.schema.json"
MODELO = json.loads(revisa.MODELO.read_text(encoding="utf-8"))


# --- Lectura -------------------------------------------------------------------------------------------------------------

def test_cada_valor_publicado_llega_a_una_serie_o_se_dice_por_que_no():
    prec, suma = B.capas()
    lectura = lluvia.arma(prec, suma)
    crudos = sum(len(v) for v in prec.values())
    leidos = sum(v is not None for s in lectura.series for v in s.mm.values())
    assert lectura.avisos == []
    assert 0 < crudos - leidos < 0.01 * crudos            # lo que falta son los sitios con dos aparatos sin reparto único
    assert sum(n.startswith("dos_aparatos") for n in lectura.notas) > 0
    assert len({s.clave for s in lectura.series}) == len(lectura.series)


def _por_codigo(prec, suma) -> dict[str, lluvia.Serie]:
    return {s.codigo: s for s in lluvia.arma(prec, suma).series if s.codigo}


def test_la_estacion_que_no_reporta_es_un_hueco_y_no_un_cero():
    prec, suma = B.capas()
    entera = _por_codigo(prec, suma)
    codigo = next(c for c, s in entera.items() if s.mm.get(3) and s.mm.get(4) is not None)
    sitio = entera[codigo].punto.sitio
    prec[3] = [r for r in prec[3] if lluvia._sitio(r) != sitio]
    sin = _por_codigo(prec, suma)[codigo]
    assert sin.mm.get(3) is None and sin.mm[4] == entera[codigo].mm[4]


def _dos_completas(semilla: int) -> list[list[float]]:
    """Los 15 días de dos estaciones reales que no tienen ningún hueco."""
    todas = [[s.mm.get(d) for d in range(1, 16)] for s in _por_codigo(*B.capas()).values()]
    completas = [m for m in todas if None not in m]
    return [completas[k] for k in np.random.default_rng(semilla).choice(len(completas), 2, replace=False)]


@pytest.mark.parametrize("semilla", range(6))
def test_reparte_recupera_a_quien_pertenece_cada_valor(semilla):
    """Dos estaciones reales distintas puestas en un mismo sitio: se sabe la verdad y se borra el nombre de cada valor."""
    verdad = _dos_completas(semilla)
    mezcla = {d: sorted(x[d - 1] for x in verdad) for d in range(1, 16)}
    sumas = tuple({i: sum(x[i - 1:i + 6]) for i in range(1, 10)} for x in verdad)
    salida = lluvia.reparte(mezcla, sumas)
    assert all(s in ((None, None), tuple(v)) for s, v in zip(salida, zip(*verdad)))
    assert sum(s != (None, None) for s in salida) >= 12


def test_reparte_no_adivina_si_las_sumas_no_alcanzan():
    por_dia = {d: [0.0, 5.0] for d in range(1, 16)}
    iguales = {i: 17.5 for i in range(1, 10)}                 # imposible con valores de 5 en 5
    assert lluvia.reparte(por_dia, (iguales, iguales)) is None
    secos = {i: 0.0 for i in range(1, 10)}                    # un cero al día y dos aparatos: cualquiera pudo marcarlo
    assert set(lluvia.reparte({d: [0.0] for d in range(1, 16)}, (secos, secos))) == {(None, None)}


def test_dos_valores_distintos_con_un_solo_codigo_no_se_eligen():
    prec, suma = B.capas()
    s = next(s for s in _por_codigo(prec, suma).values() if s.mm.get(2) is not None)
    otro = json.loads(json.dumps(next(r for r in prec[2] if lluvia._sitio(r) == s.punto.sitio)))
    otro["properties"]["prec"] += 3
    prec[2].append(otro)
    assert _por_codigo(prec, suma)[s.codigo].mm[2] is None


@pytest.mark.parametrize("valor", [-1, 701, "12", None, True, float("nan")])
def test_un_valor_imposible_queda_como_hueco_y_avisa(valor):
    prec, _ = B.capas()
    prec[1][0]["properties"]["prec"] = valor
    avisos: list[str] = []
    assert len(lluvia.lee_capa(prec[1], 1, avisos)) == len(prec[1]) - 1
    assert len(avisos) == 1 and avisos[0].startswith("valor_imposible: capa 1, 1 estaciones")


# --- Satélite ------------------------------------------------------------------------------------------------------------

def _rompe_nc(tmp_path: Path, cambia) -> bytes:
    p = tmp_path / "x.nc"
    shutil.copy(B.FIX / "cmorph2-media-hora.nc", p)
    with h5py.File(p, "r+") as h:
        cambia(h)
    return p.read_bytes()


def test_recorta_pone_cada_celda_en_su_lugar():
    crudo = (B.FIX / "cmorph2-media-hora.nc").read_bytes()
    z = satelite.recorta(crudo)
    with h5py.File(B.FIX / "cmorph2-media-hora.nc") as h:
        lat, lon, v = h["lat"][:], h["lon"][:] - 360, h["cmorph"][0]
        i, j = np.unravel_index(np.argmax(v), v.shape)
        la, lo, mm = float(lat[i]), float(lon[j]), float(v[i, j]) / 100
    f, c = satelite._celdas(np.array([la]), np.array([lo]), satelite.PERU)
    assert z.shape == (82, 58) and z[f[0], c[0]] == pytest.approx(mm) and mm > 5


def test_el_satelite_con_otra_escala_u_otra_malla_se_rechaza(tmp_path):
    def escala(h): h["cmorph"].attrs["scale_factor"] = np.array([0.1])
    def nombre(h): h.move("cmorph", "precip")
    for cambia in (escala, nombre):
        with pytest.raises(satelite.SateliteError):
            satelite.recorta(_rompe_nc(tmp_path, cambia))
    with pytest.raises(satelite.SateliteError):
        satelite.recorta(b"<html>mantenimiento</html>")


def test_el_dia_suma_sus_medias_horas_y_con_menos_de_40_no_hay_dia():
    crudo = (B.FIX / "cmorph2-media-hora.nc").read_bytes()
    una = satelite.recorta(crudo)

    def con(n):
        pedidas = []
        def trae(url):
            pedidas.append(url)
            return crudo if len(pedidas) <= n else None
        return satelite.del_dia(date(2026, 12, 20), trae), pedidas
    (dia, partes), pedidas = con(48)
    assert partes == 48 and np.nanmax(np.abs(dia - una * 24)) < 1e-9      # mm/h durante 24 horas
    assert "202612201200" in min(pedidas) and "202612211130" in max(pedidas)  # de 07:00 a 07:00 de Lima
    assert con(40)[0][0] is not None and con(39)[0] == (None, 39)


# --- Fecha de las capas --------------------------------------------------------------------------------------------------

def _archivo_de_ayer(tmp_path: Path) -> Path:
    lectura = lluvia.arma(*B.corre_un_dia_antes(*B.capas()))
    archivo.guarda(tmp_path, lectura.series, B.ULTIMO - timedelta(days=1))
    return tmp_path


def test_la_fecha_sale_del_archivo_y_sigue_a_las_capas(tmp_path):
    """Las mismas capas corridas un día deben dar un día menos: si diera lo mismo, no se estaría leyendo la fecha."""
    _archivo_de_ayer(tmp_path)
    hoy = date(2026, 12, 24)
    prec, suma = B.capas()
    assert archivo.fecha_por_archivo(lluvia.arma(prec, suma).series, tmp_path, hoy) == B.ULTIMO
    antes = lluvia.arma(*B.corre_un_dia_antes(prec, suma)).series
    assert archivo.fecha_por_archivo(antes, tmp_path, hoy) == B.ULTIMO - timedelta(days=1)


def test_la_fecha_sale_del_satelite_la_primera_vez_y_sigue_a_las_capas(tmp_path):
    B.con_satelite(tmp_path)
    hoy, (prec, suma) = date(2026, 12, 24), B.capas()
    assert revisa.fecha_por_satelite(lluvia.arma(prec, suma), tmp_path, hoy) == B.ULTIMO
    antes = lluvia.arma(*B.corre_un_dia_antes(prec, suma))
    assert revisa.fecha_por_satelite(antes, tmp_path, hoy) == B.ULTIMO - timedelta(days=1)


def test_si_nada_confirma_la_fecha_no_se_guarda(tmp_path):
    _archivo_de_ayer(tmp_path)
    prec, suma = B.capas()
    azar = np.random.default_rng(0)
    for v in prec.values():                                   # otra lluvia: ni un día se parece a lo archivado
        for r, mm in zip(v, azar.gamma(0.5, 9, len(v)).round(1)):
            r["properties"]["prec"] = float(mm)
    with pytest.raises(archivo.FechaDudosa):
        archivo.fecha_por_archivo(lluvia.arma(prec, suma).series, tmp_path, date(2026, 12, 24))
    with pytest.raises(archivo.FechaDudosa):                  # y sin archivo ni satélite, tampoco
        revisa.fecha_por_satelite(lluvia.arma(*B.capas()), tmp_path / "vacia", date(2026, 12, 24))


def _a_medio_correr(tmp_path: Path, corridas: int):
    """El SENAMHI corre las capas mientras se bajan: las primeras ya son de hoy y las demás todavía son de ayer."""
    prec, _ = B.capas()
    ayer, _ = B.corre_un_dia_antes(prec, {})
    archivo.guarda(tmp_path, lluvia.arma(ayer, {}).series, B.ULTIMO - timedelta(days=1))
    guardado = archivo.lluvia(tmp_path, date(2026, 12, 1), B.ULTIMO)
    avisos: list[str] = []
    mezcla = lluvia.arma({i: prec[i] if i <= corridas else ayer[i] for i in range(1, 15)}, {})
    hoy = date(2026, 12, 24)

    def guarda() -> date:
        ultimo = archivo.fecha_por_archivo(mezcla.series, tmp_path, hoy)
        assert ultimo is not None
        revisa.archiva(mezcla, tmp_path, ultimo, hoy, avisos)
        return ultimo
    return guardado, avisos, guarda


def test_un_satelite_que_repite_el_mismo_mapa_no_fecha_nada():
    """Si el satélite deja de actualizarse, todas las fechas se parecen lo mismo: no hay ventaja y no se elige."""
    mm, lat, lon = revisa._capas_en_matriz(lluvia.arma(*B.capas()).series)
    with np.load(B.FIX / "satelite-diario-2026-12.npz") as z:
        mapa = satelite.rasgos([z["mm"][-1] / 10], lat, lon)["s1"][:, 0]
    hoy = date(2026, 12, 24)
    with pytest.raises(archivo.FechaDudosa, match="no distingue"):
        archivo.fecha_por_satelite(mm, {hoy - timedelta(days=k): mapa for k in range(21)}, hoy)


def test_las_capas_leidas_a_medio_correr_se_apartan(tmp_path):
    guardado, avisos, corre = _a_medio_correr(tmp_path, 12)
    assert corre() == B.ULTIMO
    despues = archivo.lluvia(tmp_path, date(2026, 12, 1), B.ULTIMO)
    assert avisos == ["capas_a_medias: las capas [13, 14] no coinciden con lo archivado o con las sumas y no se guardan"]
    assert guardado.items() <= despues.items() and {d for d, _ in despues.keys() - guardado.keys()} == {B.ULTIMO}


def test_si_la_mitad_de_las_capas_corrio_no_se_guarda_ninguna(tmp_path):
    guardado, _, corre = _a_medio_correr(tmp_path, 7)
    with pytest.raises(archivo.FechaDudosa):
        corre()
    assert archivo.lluvia(tmp_path, date(2026, 12, 1), B.ULTIMO) == guardado


def test_el_archivo_corrige_sin_borrar(tmp_path):
    prec, suma = B.capas()
    series = lluvia.arma(prec, suma).series
    n = sum(len(s.mm) - list(s.mm.values()).count(None) for s in series)
    assert archivo.guarda(tmp_path, series, B.ULTIMO) == (n, 0)
    assert archivo.guarda(tmp_path, series, B.ULTIMO) == (0, 0)
    s = next(s for s in series if s.mm.get(1))
    s.mm[1], s.mm[2] = s.mm[1] + 1, None                      # una corrección y un valor retirado
    antes = archivo.lluvia(tmp_path, B.ULTIMO - timedelta(days=1), B.ULTIMO)
    assert archivo.guarda(tmp_path, series, B.ULTIMO) == (0, 1)
    despues = archivo.lluvia(tmp_path, B.ULTIMO - timedelta(days=1), B.ULTIMO)
    assert antes.keys() == despues.keys() and {k for k, _ in antes.items() ^ despues.items()} == {(B.ULTIMO, s.clave)}


# --- Modelo --------------------------------------------------------------------------------------------------------------

def test_la_suma_de_sorpresas_a_mano():
    """p de 0,5 aporta ln 2; la lluvia propia la borra; el hueco no aporta; 0,999 se corta en 0,95."""
    nan = float("nan")
    p = np.array([[0.5, 0.5, 0.5, 0.5, 0.999, nan]])
    mm = np.array([[0.0, nan, 0.0, 0.1, 0.0, 0.0]])
    assert modelo.sorpresas(p, mm)[0] == pytest.approx([0.6931, 0.6931, 1.3863, 0, 2.9957, 2.9957], abs=1e-4)


def test_ni_su_propio_valor_ni_el_futuro_cambian_lo_que_se_espera():
    red = _colombia()
    dist = modelo.distancias_km(red.lat, red.lon)
    antes = modelo.rasgos_vecinas(red.mm, dist)
    mm = red.mm.copy()
    mm[4, 50] = 0.0 if mm[4, 50] > 0 else 80.0
    mm[:, 60:] = np.random.default_rng(1).permutation(mm[:, 60:])
    despues = modelo.rasgos_vecinas(mm, dist)
    for k in modelo.RASGOS_VECINAS:
        assert np.array_equal(antes[k][:, :50], despues[k][:, :50])
        # el valor propio solo entra en la media de todo el país, con el peso de una estación entre 94
        assert abs(antes[k][4, 50] - despues[k][4, 50]) < 0.05
        assert not np.array_equal(antes[k][:, 60:], despues[k][:, 60:])


def test_un_modelo_mal_escrito_no_se_usa():
    d = json.loads(json.dumps(MODELO["solo_vecinas"]))
    d["coef"].pop()
    with pytest.raises(ValueError, match="mal escrito"):
        modelo.Logistica.de_json(d)


def _colombia() -> ajuste.Red:
    return ajuste.Red.abre(B.FIX / "ideam-valle-del-cauca.npz")


def test_ajustar_de_nuevo_da_un_modelo_que_predice_igual_o_mejor_que_la_tasa_del_dia():
    """El ajuste se prueba en días que no vio, contra lo que haría quien solo sabe qué fracción de la red tuvo lluvia."""
    red = _colombia()
    fuera = np.zeros(red.mm.shape, bool)
    fuera[:, 120:] = True
    m = ajuste.ajusta([red], modelo.RASGOS_VECINAS, [fuera])
    p, o = ajuste._prob(m, red.rasgos())[:, 120:], ~np.isnan(red.mm[:, 120:])
    moja = np.nan_to_num(red.mm[:, 120:]) >= 0.1
    tasa = np.broadcast_to((moja & o).sum(0) / o.sum(0), p.shape)
    assert revisa.perdida(p, red.mm[:, 120:]) < revisa.perdida(tasa, red.mm[:, 120:]) - 0.03


def test_encuentra_pluviometros_trabados_a_proposito_y_deja_en_paz_a_los_sanos():
    red = _colombia()
    x = [prueba.inyecta(red, a, s, prueba.QUINCENA, prueba._entrenado([red], prueba._ajeno(red, a))) for a in (10, 60, 110) for s in (0, 1)]
    sanas, d10, d30 = (np.concatenate([e[k] for e in x]) for k in ("sanas", "d10", "d30"))
    assert len(d30) >= 20 and len(sanas) >= 250
    halladas = (d10 >= veredicto.S_OBSERVACION).mean(), (d30 >= veredicto.S_DUDOSO).mean()
    falsas = (sanas >= veredicto.S_OBSERVACION).mean(), (sanas >= veredicto.S_DUDOSO).mean()
    assert np.all(np.array(halladas) >= (0.5, 0.7)) and np.all(np.array(falsas) <= (0.10, 0.04))


# --- Veredicto -----------------------------------------------------------------------------------------------------------

DIAS = [date(2026, 11, 1) + timedelta(days=k) for k in range(40)]


def _caso(mm, s=0.0, gemela=None, p=None):
    """Un aparato, su gemela a 0 km si se pide, y una vecina a 20 km."""
    propia = np.full(40, np.nan)
    propia[-len(mm):] = mm
    otra = np.full(40, np.nan) if gemela is None else np.r_[np.zeros(40 - len(gemela)), gemela]
    filas = np.stack([propia, otra, np.full(40, 4.0)])
    dist = np.array([[0, 0.0 if gemela is not None else 30, 20], [0, 0, 20], [20, 20, 0]], float)
    suma = np.zeros((3, 40))
    suma[0, -1] = s
    pp = np.full((3, 40), 0.1 if p is None else p)
    return veredicto.juzga(filas, pp, suma, dist, DIAS)[0]


@pytest.mark.parametrize("s, estado", [(7.99, "sin_prueba"), (8.0, "en_observacion"), (13.99, "en_observacion"),
                                       (14.0, "cero_dudoso")])
def test_los_cortes_en_el_borde(s, estado):
    assert _caso([0.0] * 20, s).estado == estado


@pytest.mark.parametrize("gemela, s, estado", [
    ([1.0, 0, 0], 8.0, "en_observacion"), ([1.0, 1.0, 0], 8.0, "cero_dudoso"), ([0.9, 0.9, 0.9], 8.0, "en_observacion"),
    ([1.0, 1.0, 0], 7.99, "sin_prueba"), ([5.0, 5.0, 5.0], 0.7, "sin_prueba")])
def test_la_gemela_pesa_con_dos_dias_y_un_milimetro_y_solo_sobre_quien_ya_esta_en_observacion(gemela, s, estado):
    """El último caso es Bambamarca el 12-12-2026: la gemela midió dos días, este marcó cero, y al día siguiente sí midió."""
    assert _caso([0.0] * 20, s, gemela).estado == estado


def test_si_despues_registro_lluvia_la_gemela_ya_no_pesa():
    caso = _caso([0.0] * 10 + [0.0, 0.0, 2.0, 0.0], 0, [5.0, 5.0, 5.0, 0.0])
    assert caso.estado == "mide_lluvia" and caso.dias_gemela == []


@pytest.mark.parametrize("huecos, s, estado", [(4, 0, "sin_prueba"), (5, 0, "sin_datos"), (5, 14, "cero_dudoso"),
                                               (14, 14, "cero_dudoso"), (15, 14, "sin_datos")])
def test_sin_datos_no_tapa_una_racha_dudosa_reciente(huecos, s, estado):
    assert _caso([0.0] * 10 + [float("nan")] * huecos, s).estado == estado


@pytest.mark.parametrize("hace, estado", [(14, "mide_lluvia"), (15, "sin_prueba")])
def test_la_lluvia_propia_vale_quince_dias(hace, estado):
    assert _caso([3.0] + [0.0] * hace).estado == estado


# --- Corrida completa ----------------------------------------------------------------------------------------------------


def _codigos(doc: dict) -> set[str]:
    return {a.split(":")[0] for a in doc["avisos"]}


def test_la_corrida_real_cumple_el_esquema(corrida):
    _, doc = corrida
    esquema = json.loads(ESQUEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(esquema)
    assert list(Draft202012Validator(esquema).iter_errors(json.loads(json.dumps(doc)))) == []
    assert doc["hasta"] == "2026-12-23" and len(doc["estaciones"]) == sum(doc["resumen"].values()) > 600
    assert doc["avisos"] == [] and "satelite_incompleto: 2026-12-10 trae 0 de 48 medias horas" in doc["notas"]


def _gemela_midio(capa: list[dict]) -> bool:
    """Los dos aparatos de San Marcos informaron ese día: uno cero y el otro 1 mm o más."""
    p = [r["properties"] for r in capa]
    v = sorted(x["prec"] for x in p if (x["estacion"], x["departamen"]) == ("SAN MARCOS", "CAJAMARCA"))
    return len(v) == 2 and v[0] == 0 and v[1] >= 1


def test_san_marcos_sale_dudoso_por_lo_que_midio_su_gemela(corrida):
    """Contado a mano en las capas: el otro aparato de San Marcos (Cajamarca) midió 1 mm o más varios días y este, cero."""
    _, doc = corrida
    e = next(e for e in doc["estaciones"] if e["codigo"] == "4725E206")
    assert e["estado"] == "cero_dudoso" and "el otro aparato del mismo sitio midió" in e["texto"]
    assert sum(map(_gemela_midio, B.capas()[0].values())) >= 2


def _dias_del_texto(e: dict) -> int:
    """Contado aparte, sobre las pruebas publicadas: los días de la gemela si son dos o más; si no, los de lluvia probable."""
    gemela = [q for q in e["pruebas"] if any(v["km"] < 1 and v["mm"] >= 1 for v in q["vecinas"])]
    return len(gemela) if len(gemela) >= 2 else sum(q["probabilidad"] >= 0.5 for q in e["pruebas"])


def _vecinas_medidas(e: dict, prec: dict[int, list]) -> bool:
    """¿Cada vecina citada está, con ese valor, en la capa de ese día?"""
    for q in e["pruebas"]:
        capa = (B.ULTIMO - date.fromisoformat(q["dia"])).days + 1
        medido = {(r["properties"]["estacion"].strip(), round(r["properties"]["prec"], 1)) for r in prec[capa]}
        if not {(v["nombre"], v["mm"]) for v in q["vecinas"]} <= medido:
            return False
    return True


def test_cada_numero_del_texto_esta_en_las_pruebas_y_en_las_capas(corrida):
    _, doc = corrida
    prec, _ = B.capas()
    senalados = [e for e in doc["estaciones"] if e["estado"] in ("cero_dudoso", "en_observacion")]
    assert senalados
    for e in senalados:
        assert f"n {_dias_del_texto(e)} días" in e["texto"].replace("hubo", "n")
        assert _vecinas_medidas(e, prec)


def test_los_textos_dudan_del_cero_y_no_acusan(corrida):
    textos = " ".join(e["texto"] for e in corrida[1]["estaciones"]).lower()
    assert not [p for p in ("malogrado", "averiado", "roto", "falla", "error", "mal mantenid") if p in textos]


def test_repetir_la_corrida_no_cambia_nada(corrida):
    carpeta, doc = corrida
    antes = {p: p.read_bytes() for p in carpeta.rglob("*") if p.is_file()}
    otra = revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas()), B.sin_red)
    assert otra == doc and {p: p.read_bytes() for p in carpeta.rglob("*") if p.is_file()} == antes


def test_sin_satelite_en_todo_el_periodo_la_corrida_sigue_con_las_vecinas(tmp_path, corrida):
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    shutil.rmtree(carpeta / "satelite")
    doc = revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas()), B.sin_red)
    con = {e["codigo"] or e["nombre"]: e["estado"] for e in corrida[1]["estaciones"]}
    sin = {e["codigo"] or e["nombre"]: e["estado"] for e in doc["estaciones"]}
    assert doc["diasConSatelite"] == 0 and "satelite_incompleto" in _codigos(doc)
    assert sin["4725E206"] == "cero_dudoso" and sum(con[k] != sin[k] for k in con) < 0.02 * len(con)


@pytest.mark.parametrize("falta, avisa", [("2026-12-23", True), ("2026-12-22", False)])
def test_un_dia_sin_satelite_avisa_solo_la_primera_noche(tmp_path, corrida, falta, avisa):
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    (carpeta / "satelite" / f"{falta}.npz").unlink()
    doc = revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas()), B.sin_red)
    dicho = f"satelite_incompleto: {falta} trae 0 de 48 medias horas"
    assert (dicho in doc["avisos"], dicho in doc["notas"]) == (avisa, not avisa)


@pytest.mark.parametrize("dias, avisa", [(3, False), (4, True)])
def test_si_el_senamhi_deja_de_publicar_se_dice(tmp_path, corrida, dias, avisa):
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    ahora = B.AHORA + timedelta(days=dias - 1)                # AHORA ya es un día después del último publicado
    doc = revisa.corre(carpeta, ahora, B.servidor(*B.capas()), B.sin_red)
    assert doc["hasta"] == "2026-12-23" and ("capas_sin_renovar" in _codigos(doc)) == avisa


def test_la_primera_vez_baja_satelite_de_sobra_para_fechar_y_despues_solo_lo_que_falta(tmp_path, corrida):
    pedidos: set[str] = set()

    def trae(url: str) -> None:
        pedidos.add(url[-18:-10])
    with pytest.raises(archivo.FechaDudosa):
        revisa.corre(tmp_path / "nueva", B.AHORA, B.servidor(*B.capas()), trae)
    assert len(pedidos) == 21 and min(pedidos) == "20261204"  # 20 días de 07:00 a 07:00 tocan 21 fechas UTC
    pedidos.clear()
    revisa.corre(shutil.copytree(corrida[0], tmp_path / "a"), B.AHORA, B.servidor(*B.capas()), trae)
    assert pedidos == {"20261210", "20261211"}                # el único día que el archivo no tiene


def test_el_ejemplo_del_texto_prefiere_al_aparato_del_mismo_sitio():
    pruebas = [{"dia": "2026-12-20", "vecinas": [{"nombre": "LEJOS", "km": 9.0, "mm": 60.0}, {"nombre": "X", "km": 0.0, "mm": 4.2}]}]
    assert veredicto._ejemplo(pruebas) == " El 20 dic, el otro aparato del mismo sitio midió 4,2 mm."
    pruebas[0]["vecinas"][1]["mm"] = 0.0
    assert veredicto._ejemplo(pruebas) == " El 20 dic, LEJOS, a 9,0 km, midió 60,0 mm."


def _renombra(capas: dict[int, list], de: str, a: str) -> dict[int, list]:
    for v in capas.values():
        for r in v:
            r["properties"][a] = r["properties"].pop(de)
    return capas


@pytest.mark.parametrize("campo", ["prec", "estacion", "departamen", "provincia", "distrito"])
def test_si_el_senamhi_renombra_un_campo_no_sale_documento(tmp_path, campo):
    prec, suma = B.capas()
    with pytest.raises(revisa.SinDatos, match=f"cambiaron de forma: KeyError\\('{campo}'\\)"):
        revisa.corre(B.con_satelite(tmp_path), B.AHORA, B.servidor(_renombra(prec, campo, "otro"), suma), B.sin_red)


#: Lo que contestó el SENAMHI el 28-12-2026 por la capa de sumas más reciente. Con las carpetas de su máquina acortadas.
SIN_ARCHIVO = b"""<?xml version="1.0" ?>
<ServiceExceptionReport
   version="1.2.0"
   xmlns="http://www.opengis.net/ogc">
   <ServiceException>
      java.lang.RuntimeException: java.io.FileNotFoundException: /opt/x/data/prec_1_ac07d_all_points.shp (No existe el fichero o el directorio)
java.io.FileNotFoundException: /opt/x/data/prec_1_ac07d_all_points.shp (No existe el fichero o el directorio)
</ServiceException></ServiceExceptionReport>"""


def test_el_error_del_servidor_se_dice_con_sus_palabras_y_sin_sus_carpetas():
    dicho = revisa._que_dice(SIN_ARCHIVO)
    assert dicho.startswith("el servidor dice: java.lang.RuntimeException: java.io.FileNotFoundException: prec_1_ac07d_all_points.shp (No")
    assert "/opt" not in dicho and "\n" not in dicho
    assert revisa._que_dice(b"<html>mantenimiento</html>") == "empieza con b'<html>mantenimiento</html>'"


@pytest.mark.parametrize("cuerpo, codigo", [(None, "capa_sin_respuesta"), (b"<html>mantenimiento</html>", "capa_ilegible"),
                                            (b'{"features": []}', "capa_corta"), (b'{"otra": 1}', "capa_ilegible"), (SIN_ARCHIVO, "capa_ilegible")])
def test_una_capa_que_falla_deja_hueco_y_se_nombra(tmp_path, corrida, cuerpo, codigo):
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    nombre = lluvia.CAPA_DIA.format(i=5)
    doc = revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas(), {nombre: cuerpo}), B.sin_red)
    assert [a for a in doc["avisos"] if a.startswith(codigo) and nombre in a]
    assert doc["resumen"] == corrida[1]["resumen"]            # ese día ya estaba archivado


def _milimetros_en_centimetros(prec: dict[int, list]) -> dict[int, list]:
    for v in prec.values():
        for r in v:
            r["properties"]["prec"] = round(r["properties"]["prec"] / 10, 1)
    return prec


def test_si_la_fuente_cambia_de_unidad_no_se_archiva(tmp_path, corrida):
    """Lluvia en centímetros: valores creíbles, mismo formato. Solo el archivo propio lo descubre."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    prec, suma = B.capas()
    with pytest.raises(archivo.FechaDudosa):
        revisa.corre(carpeta, B.AHORA, B.servidor(_milimetros_en_centimetros(prec), suma), B.sin_red)


def _cambia_archivo(carpeta: Path, cambia) -> list[str]:
    for p in (carpeta / "lluvia").glob("*.csv"):
        filas = [tuple(f.values()) for f in archivo.lee_tabla(p, archivo.CAMPOS_LLUVIA)]
        archivo.escribe_tabla(p, archivo.CAMPOS_LLUVIA, [(d, k, cambia(d, mm)) for d, k, mm in filas])
    dichos: list[str] = []
    revisa.documento(carpeta, B.ULTIMO, B.AHORA, dichos, dichos)
    return [a.split(":")[0] for a in dichos]


def _por_sitio(doc: dict) -> dict[tuple, dict]:
    return {(e["codigo"], e["nombre"], e["lat"], e["lon"]): e for e in doc["estaciones"]}


def _sin_un_dia(carpeta: Path, dia: str) -> dict:
    p = carpeta / "lluvia" / f"{dia[:7]}.csv"
    archivo.escribe_tabla(p, archivo.CAMPOS_LLUVIA, [tuple(f.values()) for f in archivo.lee_tabla(p, archivo.CAMPOS_LLUVIA) if f["dia"] != dia])
    return revisa.documento(carpeta, B.ULTIMO, B.AHORA, [], [])


def test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice(tmp_path, corrida):
    """Las vecinas no lo ven, porque también están en cero. La pérdida del modelo incluso mejora: lo descubre el satélite."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    un_dia = _cambia_archivo(carpeta, lambda d, mm: "0" if d == "2026-12-20" else mm)
    doc = revisa.documento(carpeta, B.ULTIMO, B.AHORA, [], [])
    todos = _cambia_archivo(shutil.copytree(corrida[0], tmp_path / "b"), lambda d, mm: "0")
    assert un_dia == ["dia_contra_satelite"]
    assert "'dia': '2026-12-20'" in str(corrida[1]["estaciones"])          # sin el corte, ese día era prueba contra alguien
    sin_el_dia = _sin_un_dia(shutil.copytree(corrida[0], tmp_path / "c"), "2026-12-20")
    # nadie carga con él: es como si ese día no se hubiera medido; quien solo midió ese día queda sin prueba en contra
    con, sin = _por_sitio(doc), _por_sitio(sin_el_dia)
    assert {k: con[k] for k in sin} == sin
    assert [(e["ultimoDato"], e["estado"], e["sorpresa"]) for k, e in con.items() if k not in sin] == [("2026-12-20", "sin_prueba", 0)]
    assert set(todos) == {"dia_contra_satelite", "red_contra_satelite"} and todos.count("dia_contra_satelite") == 14


def test_si_la_mitad_de_los_valores_se_vuelve_cero_se_dice(tmp_path, corrida):
    azar = np.random.default_rng(3)
    avisos = _cambia_archivo(shutil.copytree(corrida[0], tmp_path / "a"), lambda d, mm: "0" if azar.random() < 0.5 else mm)
    assert "red_contra_satelite" in avisos


def test_si_las_estaciones_cambian_de_lugar_se_dice(tmp_path, corrida):
    """Coordenadas barajadas: cada valor es creíble y el total también. Lo descubren la pérdida y el satélite."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    filas = [tuple(f.values()) for f in archivo.lee_tabla(carpeta / "aparatos.csv", archivo.CAMPOS_APARATO)]
    orden = np.random.default_rng(5).permutation(len(filas))
    archivo.escribe_tabla(carpeta / "aparatos.csv", archivo.CAMPOS_APARATO, [(*f[:6], *filas[j][6:]) for f, j in zip(filas, orden)])
    avisos: list[str] = []
    revisa.documento(carpeta, B.ULTIMO, B.AHORA, avisos, [])
    assert [a.split(":")[0] for a in avisos] == ["red_contra_satelite", "modelo_fuera_de_rango"]


# --- Predicho contra ocurrido --------------------------------------------------------------------------------------------

def test_el_seguimiento_cuenta_lo_que_paso_despues():
    """Dos señalados el día 10: uno siguió en cero y el otro registró lluvia en los últimos 7 de los 14 días. p es 0,5 todos los días."""
    ap = [archivo.Aparato(k, k, k, "", "", "", -5, -80) for k in "ab"]
    mm, p = np.zeros((2, 40)), np.full((2, 40), 0.5)
    mm[1, 18:25] = 4.0
    filas = [{"hasta": DIAS[d].isoformat(), "clave": k, "estado": e, "s": "15"}
             for d, k, e in ((10, "a", "cero_dudoso"), (10, "b", "cero_dudoso"), (11, "a", "cero_dudoso"),
                             (12, "b", "en_observacion"), (38, "b", "cero_dudoso"))]
    assert revisa.seguimiento(filas, ap, DIAS, mm, p) == {
        "dias": 14, "episodios": 2, "diasConLluviaEsperados": 14.0, "diasConLluviaObservados": 7}


def test_la_bitacora_no_se_reescribe(tmp_path):
    archivo.anota(tmp_path, B.ULTIMO, [("x", "cero_dudoso", 15.0)])
    archivo.anota(tmp_path, B.ULTIMO, [("x", "en_observacion", 9.0)])
    assert archivo.bitacora(tmp_path) == [{"hasta": "2026-12-23", "clave": "x", "estado": "cero_dudoso", "s": "15.0"}]


# --- Salidas del comando -------------------------------------------------------------------------------------------------

def test_el_comando_distingue_completo_con_avisos_y_fallido(tmp_path, monkeypatch, capsys):
    salida = tmp_path / "p.json"
    argv = ["--archivo", str(tmp_path), "--salida", str(salida)]
    doc = {"hasta": "2026-12-23", "resumen": {}, "avisos": []}
    for respuesta, codigo in ((doc, 0), ({**doc, "avisos": ["capa_corta: x"]}, 1), (revisa.SinDatos("nada llegó"), 2)):
        def corre(*_, r=respuesta):
            if isinstance(r, Exception):
                raise r
            return r
        monkeypatch.setattr(revisa, "corre", corre)
        salida.write_text("anterior", encoding="utf-8")
        assert revisa.main(argv) == codigo
        assert (salida.read_text(encoding="utf-8") == "anterior") == (codigo == 2)
    captura = capsys.readouterr()
    assert "::warning::capa_corta: x" in captura.out and "::error::pluviómetros: SinDatos: nada llegó" in captura.err


# --- Deriva de la fuente -------------------------------------------------------------------------------------------------

def _con_cambio(carpeta: Path, familia: str, cambia, base: dict) -> str:
    """Corre con un cambio de formato en todas las capas de una familia y dice si alguien se enteraría."""
    prec, suma = B.capas()
    real = B.servidor(prec, suma)
    molde = getattr(lluvia, familia).split("{i}")[1]

    def trae(url: str) -> bytes | None:
        cuerpo = real(url)
        return cambia(cuerpo) if url.endswith(molde) and cuerpo else cuerpo
    try:
        doc = revisa.corre(carpeta, B.AHORA, trae, B.sin_red)
    except (revisa.SinDatos, archivo.FechaDudosa):
        return deriva_tablero.LOUD
    if doc["avisos"]:
        return deriva_tablero.LOUD
    iguales = all(doc[k] == base[k] for k in ("resumen", "estaciones"))
    return deriva_tablero.BENIGN if iguales else deriva_tablero.SILENT


@pytest.mark.parametrize("familia, minimo", [("CAPA_DIA", 9), ("CAPA_SUMA", 5)])
def test_ningun_cambio_de_formato_pasa_callado(tmp_path, corrida, familia, minimo):
    """Los mismos cambios que `tools.deriva_tablero` le hace a las fuentes del tablero, en las 31 capas."""
    capa = B.servidor(*B.capas())(revisa.WFS + getattr(lluvia, familia).format(i=1))
    veredictos = {}
    for n, (nombre, cambia) in enumerate(deriva_tablero.cambios(capa)):
        veredictos[nombre] = _con_cambio(shutil.copytree(corrida[0], tmp_path / str(n)), familia, cambia, corrida[1])
    assert [k for k, v in veredictos.items() if v == deriva_tablero.SILENT] == []
    assert sum(v == deriva_tablero.LOUD for v in veredictos.values()) >= minimo


def _del_ideam(codigo: str, dia: date, mm: float, lecturas: int) -> dict[str, str]:
    return {"codigoestacion": codigo, "dia": f"{dia}T00:00:00.000", "mm": str(mm), "n": str(lecturas)}


def test_un_dia_con_pocas_lecturas_no_es_lluvia_medida_en_colombia():
    """Tres estaciones escritas a mano: una completa, una con días a medias y pocas fechas, y una sin lugar conocido."""
    dias = [date(2026, 1, 1) + timedelta(days=k) for k in range(ajuste.MIN_DIAS + 2)]
    buena = [_del_ideam("B", d, k % 7, 144) for k, d in enumerate(dias)]
    buena[3], buena[5] = _del_ideam("B", dias[3], 0, 115), _del_ideam("B", dias[5], 700, 144)    # 115 de 144 no llega al 80 %
    corta = [_del_ideam("A", d, 1, n) for d, n in zip(dias, [20] * 3 + [144] * 999)]             # quedan 59 días buenos
    sitios = [{"codigoestacion": c, "latitud": "4.5", "longitud": x} for c, x in (("A", "-75"), ("B", "-76.5"))]
    claves, lat, lon, salen, mm = ajuste.lee_ideam([buena[:30] + corta, buena[30:] + [_del_ideam("C", dias[0], 9, 144)]], sitios)
    assert claves == ["B"] and salen == dias and (lat.tolist(), lon.tolist()) == ([4.5], [-76.5])
    assert np.flatnonzero(np.isnan(mm[0])).tolist() == [3, 5] and mm[0][[0, 1, 6, 8]].tolist() == [0, 1, 6, 1]
