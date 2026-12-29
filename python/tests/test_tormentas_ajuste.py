"""El ajuste: que lo que se reporta como acierto sea acierto, y que lo que se prueba no se haya visto al ajustar."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("cv2")
pytest.importorskip("sklearn")

from enso.tormentas import ambiente, malla, modelo, rasgos  # noqa: E402
from tools import tormentas_ajuste as ajuste  # noqa: E402

COSTA = rasgos.REGIONES.index("costa")


def casos(llueve: dict[int, list[float]], avisa: dict[int, list[float]], dias: int = 1, cada: int = 1) -> SimpleNamespace:
    """Una celda por día. ``llueve[d][s]``: si llovió fuerte en la primera hora de la emisión ``s``; ``avisa[d][s]``: lo que
    decía en la emisión ``s`` la ventana de 3 a 6 horas, que cubre la primera hora de las emisiones ``s+3`` a ``s+5``."""
    filas = []
    for d in range(dias):
        n = len(llueve[d])
        for s in range(n):
            filas.append((d, s, 1, llueve[d][s], 0.0))
            if s + 5 < n:
                filas.append((d, s, rasgos.CON_TIEMPO, max(llueve[d][s + 3:s + 6]), avisa[d][s]))
    t = np.array(filas)
    c = SimpleNamespace(dias=[date(2026, 12, 1 + cada * d) for d in range(dias)], dia=t[:, 0], emision=t[:, 1].astype(int), ventana=t[:, 2], y=t[:, 3],
                        celda=np.zeros(len(t), int), region=np.full(len(t), COSTA))
    return c, t[:, 4]


def cuenta(c, p, umbral=0.2):
    return ajuste.con_tiempo(c, p, (COSTA,), umbral)


def test_cuenta_a_mano_las_que_empiezan_y_las_que_se_anunciaron_a_tiempo():
    """Llueve en las horas 8 y 9 y otra vez en la 14. La 9 no «empieza»: ya llovía. La 8 se podía anunciar en las emisiones
    3, 4 y 5; la 14, en las 9, 10 y 11. Solo la 4 y la 12 avisaron: la 12 llega con 2 horas, que no es a tiempo."""
    llueve = [0.0] * 20
    llueve[8] = llueve[9] = llueve[14] = 1.0
    avisa = [0.0] * 20
    avisa[4] = avisa[12] = 0.5
    x = cuenta(*casos({0: llueve}, {0: avisa}))
    assert (x["empiezan"], x["vistasPct"], x["diasConLluvia"]) == (2, 50.0, 1)
    # De los dos avisos, el de la 4 cubre las horas 7 a 9 (llovió) y el de la 12, de la 15 a la 17 (no llovió).
    assert x["falsasPct"] == x["falsasSueltasPct"] == 50.0 and x["tiempoAvisadoPct"] == round(100 * 2 / 15, 1)


def test_las_marcas_seguidas_son_una_sola_y_es_falsa_si_en_ninguna_llovio():
    """Marcado en las emisiones 1, 2 y 3 (la 3 cubre las horas 6 a 8, y a las 8 llovió) y, aparte, en la 11 y la 12."""
    llueve, avisa = [0.0] * 20, [0.0] * 20
    llueve[8] = 1.0
    avisa[1] = avisa[2] = avisa[3] = avisa[11] = avisa[12] = 0.5
    x = cuenta(*casos({0: llueve}, {0: avisa}))
    assert x["falsasPct"] == 50.0  # dos tramos: el primero alcanzó la lluvia; el segundo, no
    assert x["falsasSueltasPct"] == 80.0  # hora por hora: de las cinco, solo la 3 cubre la lluvia de la 8


@pytest.mark.parametrize("otra, empiezan", [(9, 1), (11, 1), (12, 2)])
def test_empieza_solo_tras_tres_horas_secas(otra, empiezan):
    llueve = [0.0] * 20
    llueve[8] = llueve[otra] = 1.0
    assert cuenta(*casos({0: llueve}, {0: [0.0] * 20}))["empiezan"] == empiezan


@pytest.mark.parametrize("emision, vista", [(2, 0.0), (3, 100.0), (5, 100.0), (6, 0.0)])
def test_un_aviso_de_mas_de_6_horas_o_de_menos_de_3_no_cuenta(emision, vista):
    llueve, avisa = [0.0] * 20, [0.0] * 20
    llueve[8], avisa[emision] = 1.0, 0.2  # justo en el umbral cuenta
    assert cuenta(*casos({0: llueve}, {0: avisa}))["vistasPct"] == vista


def test_el_intervalo_sortea_dias_y_no_celdas():
    """Un día con todo visto y otro con nada: según qué días salgan, de 0 a 100. Con dos días iguales no hay nada que variar."""
    llueve, si, no = [0.0] * 20, [0.0] * 20, [0.0] * 20
    llueve[8], si[4] = 1.0, 0.9
    assert cuenta(*casos({0: llueve, 1: llueve}, {0: si, 1: no}, 2, cada=9))["vistasRango"] == [0, 100]
    assert cuenta(*casos({0: llueve, 1: llueve}, {0: si, 1: si}, 2, cada=9))["vistasRango"] == [100, 100]


def test_los_dias_de_una_misma_racha_se_sortean_juntos():
    """Cinco días con todo visto y cinco con nada. Seguidos son dos rachas, dos pruebas: el acierto puede ser cualquiera. A tres días
    uno de otro son diez pruebas, y el intervalo se angosta."""
    llueve, si, no = [0.0] * 20, [0.0] * 20, [0.0] * 20
    llueve[8], si[4] = 1.0, 0.9
    seguidos, sueltos = (cuenta(*casos(dict.fromkeys(range(10), llueve), {d: si if d < 5 else no for d in range(10)}, 10, cada)) for cada in (1, 3))
    assert seguidos["vistasPct"] == sueltos["vistasPct"] == 50 and seguidos["vistasRango"] == [0, 100]
    assert 20 <= sueltos["vistasRango"][0] < 50 < sueltos["vistasRango"][1] <= 80


# --- La curva -------------------------------------------------------------------------------------------------------

def test_la_curva_lleva_lo_dicho_a_lo_que_ocurrio_y_nunca_baja():
    """Dice 50 y ocurre 30; dice 20 y ocurre 25. A cada lado, lo que ocurrió; en medio, entre los dos."""
    p = np.repeat([0.2, 0.5], 2000)
    y = np.concatenate([np.arange(2000) % 4 == 0, np.arange(2000) % 10 < 3]).astype(float)
    k = ajuste.curva(p, y)
    np.testing.assert_allclose(np.interp([0.1, 0.2, 0.35, 0.5, 0.9], *k), [0.25, 0.25, 0.275, 0.3, 0.3], atol=1e-9)
    al_reves = ajuste.curva(p, np.concatenate([y[2000:], y[:2000]]))  # al que dice 20 le ocurre 30, y al que dice 50, 25
    np.testing.assert_allclose(al_reves[1], [0.275, 0.275], atol=1e-9)


@pytest.mark.parametrize("casos_altos, mayor", [(ajuste.CASOS_CURVA - 1, 0.5), (ajuste.CASOS_CURVA, 0.8)])
def test_no_se_publica_un_numero_que_casi_nunca_se_pudo_comprobar(casos_altos, mayor):
    p = np.concatenate([np.full(9000, 0.5), np.full(casos_altos, 0.8)])
    y = np.concatenate([np.arange(9000) % 2, np.arange(casos_altos) % 5 > 0]).astype(float)
    assert ajuste.curva(p, y)[1].max() == pytest.approx(mayor, abs=0.04)


def test_el_examen_no_acepta_dias_de_ajuste_ni_pegados_a_ellos():
    """Lo decide la lista que guarda el modelo. La carpeta no sirve: si los días de examen se bajaron ahí, se ajustó con ellos y no se nota."""
    c, m = SimpleNamespace(dias=[date(2026, 1, 3), date(2026, 1, 9)]), SimpleNamespace(ficha={"diasDeAjuste": ["2026-01-01", "2026-01-09"]})
    with pytest.raises(ValueError, match="no son días nuevos.*2026-01-03.*2026-01-09"):
        ajuste.examen(c, m, [date(2026, 1, 3), date(2026, 1, 9)])


def test_no_se_ajusta_si_en_la_carpeta_hay_dias_de_examen(tmp_path, monkeypatch):
    (tmp_path / "pistas.json").write_text('{"peru": {}}', encoding="utf-8")
    de_ajuste, de_examen = ajuste._dias("ajuste")[0], ajuste._dias("examen")[0]
    monkeypatch.setattr(ajuste, "Casos", lambda *a: SimpleNamespace(dias=[de_ajuste, de_examen]))
    monkeypatch.setattr(ajuste, "ajustar", lambda *a: pytest.fail("ajustó con un día de examen"))
    with pytest.raises(SystemExit, match=str(de_examen)):
        ajuste.main(["ajustar", "--cache", str(tmp_path)])


def test_los_dias_del_modelo_que_se_usa_son_los_de_la_lista_y_ninguno_del_examen():
    ficha = modelo.cargar().ficha
    dias = [date.fromisoformat(x) for x in ficha["diasDeAjuste"]]
    assert len(dias) == ficha["dias"] and set(dias) <= set(ajuste._dias("ajuste")) and not set(dias) & set(ajuste._dias("examen"))


def test_los_dias_de_examen_estan_lejos_de_los_de_ajuste():
    a, e = ajuste._dias("ajuste"), ajuste._dias("examen")
    assert len(a) == 111 and len(e) == 26 and min(abs((x - y).days) for x in a for y in e) > 2


def test_los_dias_que_se_prueban_y_sus_vecinos_no_se_ven_al_ajustar():
    """Una ruta que solo recuerda qué días vio: ninguno de los que ajustan está a dos días o menos de los que se prueban."""
    dias = [date(2026, 11, 1) + timedelta(days=int(d)) for d in (0, 1, 3, 6, 7, 12, 15, 16, 20, 25, 26, 30, 34, 38)]
    c = object.__new__(ajuste.Casos)
    c.dias, c.dia, c.y = dias, np.repeat(np.arange(len(dias)), 4), np.zeros(4 * len(dias))
    c.cuenta, c.ventana = np.ones(len(c.y), bool), np.full(len(c.y), 1)
    probados = []

    def espia(ajusta, prueba):
        if not len(prueba):  # las otras ventanas, que aquí no tienen casos
            return np.zeros(0)
        a, b = ({dias[k] for k in c.dia[x]} for x in (ajusta, prueba))
        assert a and b and min(abs((x - y).days) for x in a for y in b) > 2
        probados.extend(b)
        return np.zeros(len(prueba))
    ajuste.dejar_fuera(c, espia)
    assert sorted(probados) == dias  # y todos se prueban una vez


def test_hacia_adelante_deja_una_semana_entre_lo_que_ajusta_y_lo_que_prueba():
    dias = [ajuste.CORTE + timedelta(days=d) for d in (-20, -1, 0, 6, 7, 30)]
    c = object.__new__(ajuste.Casos)
    c.dias, c.dia, c.y = dias, np.arange(6), np.zeros(6)
    c.cuenta, c.ventana = np.ones(6, bool), np.full(6, 1)

    def espia(ajusta, prueba):
        if not len(prueba):
            return np.zeros(0)
        assert min(dias[k] for k in c.dia[prueba]) - max(dias[k] for k in c.dia[ajusta]) > timedelta(days=7)
        return np.full(len(prueba), 0.5)
    p = ajuste.hacia_adelante(c, espia)
    assert np.isnan(p[:4]).all() and (p[4:] == 0.5).all()


def test_en_el_ajuste_solo_entran_corridas_que_ya_se_habian_publicado():
    """Mirar la corrida de las 12 en un pronóstico de las 13 sería ver el futuro. Lo que tardan sale de las fechas de sus
    archivos: el ECMWF, hasta 7 h 34 min en las corridas que se miraron; el GFS, 3 h 39 min (su hora 18)."""
    dia = date(2026, 12, 14)
    tarda = {"ec": timedelta(hours=7, minutes=34), "gfs": timedelta(hours=3, minutes=39)}
    for nombre, fuente in ambiente.FUENTES.items():
        corridas = ajuste.corridas_de(dia, nombre)
        for k in range(ajuste.EMISIONES):
            sale = datetime(2026, 12, 14, tzinfo=timezone.utc) + timedelta(hours=k, minutes=rasgos.DEMORA_MIN)
            usa = fuente.corrida_para(sale)
            assert sale - usa >= tarda[nombre] and usa in corridas, (nombre, sale)


@pytest.mark.parametrize("imagenes_ciegas, se_sabe", [(1, True), (2, False), (6, False)])
def test_un_lugar_que_el_satelite_no_vio_no_entra_al_ajuste_como_seco(tmp_path, monkeypatch, imagenes_ciegas, se_sabe):
    """Con una imagen de cada seis a ciegas todavía se sabe. Es la regla con que se cuenta en vivo (``comprueba.ocurrio``)."""
    lluvia = np.zeros((ajuste.IMAGENES, malla.FILAS, malla.COLUMNAS), np.float32)
    k, (f, c) = ajuste.PRIMERA, malla.celda(-5.2, -80.6)
    hueco = np.s_[f - 20:f + 20, c - 20:c + 20]
    primera = k + 4  # la primera imagen de la ventana 1, que son seis
    lluvia[(slice(primera, primera + imagenes_ciegas), *hueco)] = np.nan
    monkeypatch.setattr(ajuste, "abrir_dia", lambda _: (lluvia, {}))
    monkeypatch.setattr(ajuste, "_emisiones", lambda: range(k, k + 1))
    monkeypatch.setattr(ajuste.ambiente, "FUENTES", {})
    monkeypatch.setattr(ajuste.modelo, "matriz", lambda campos, _: np.zeros((len(campos["region"]), 1), np.float32))
    t = ajuste.tabla(tmp_path / "2026-12-05.npz")
    en_el_hueco = (abs(t[:, 2] - f) < 10) & (abs(t[:, 3] - c) < 10)
    primera_ventana, otras = t[en_el_hueco & (t[:, 0] == 1)], t[en_el_hueco & (t[:, 0] == 4)]
    assert len(otras) > 5, "en las ventanas que sí se vieron, el lugar entra"
    assert len(primera_ventana) == (len(otras) if se_sabe else 0)


def test_lo_que_dice_la_documentacion_es_lo_que_dice_la_ficha():
    texto = ajuste.INFORME.read_text(encoding="utf-8")
    dentro = texto.split(ajuste.MARCAS[0])[1].split(ajuste.MARCAS[1])[0]
    assert dentro == ajuste.informe(modelo.cargar().ficha), "correr python -m tools.tormentas_ajuste informe"


def test_el_informe_dice_que_orden_falta_en_vez_de_romperse(monkeypatch):
    """Tras volver a ajustar los árboles, la ficha no trae la ruta que se publica hasta que corre la red."""
    ficha = {"adelante": {"rutas": {"árboles": {}}}, "examen": {}}
    monkeypatch.setattr(ajuste.modelo, "cargar", lambda: modelo.Modelo({}, ficha))
    with pytest.raises(SystemExit, match="tormentas_red anotar"):
        ajuste._orden_informe(None)
