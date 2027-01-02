"""Lluvia, caminos, diésel y feriados, tal como los recibe un modelo. Los datos son inventados, y cada caso dice qué número tiene que salir."""

from __future__ import annotations

import csv
import gzip
from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_bases as bases  # noqa: E402
from enso.cadenas import pronostico_causas as causas  # noqa: E402
from enso.cadenas import pronostico_rango as rango  # noqa: E402
from enso.cadenas.pronostico_lineal import lineal  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla  # noqa: E402
from enso.cadenas.pronostico_rasgos import filas  # noqa: E402
from enso.cadenas.pronostico_var import var  # noqa: E402

UN_DIA, SEMANA = timedelta(days=1), timedelta(weeks=1)
COLUMNAS = ["serie", "lugar", "fecha", "valor", "publicado"]
TONELADAS = bases.Pregunta((("ingreso.papa", "lima-mayor"), ("ingreso.limon", "lima-mayor")))
PRECIOS = bases.Pregunta((("precio-mayor.papa", "lima-mayor"), ("precio-mayor.limon", "lima-mayor")))


def _guarda(ruta, filas_):
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([COLUMNAS, *filas_])


def _origen(carpeta, *mandan):
    """(alimento, provincia, año, toneladas)."""
    _guarda(carpeta / causas.ORIGEN, [(f"origen.{a}", p, date(anio, 6, 1), t, date(anio, 6, 2)) for a, p, anio, t in mandan])


# --- De dónde viene --------------------------------------------------------------------------------------------------------

def test_de_donde_viene_se_sabe_con_2019_a_2021_y_sin_las_provincias_que_mandan_casi_nada(tmp_path):
    _origen(tmp_path, ("papa", "1201", 2019, 60), ("papa", "1001", 2021, 39), ("papa", "0801", 2020, 1), ("papa", "0401", 2022, 900), ("papa", "0401", 2018, 900), ("papa", "12", 2020, 500))
    assert causas.partes(tmp_path) == {"papa": {"1201": pytest.approx(60 / 99), "1001": pytest.approx(39 / 99)}}


# --- Lluvia ----------------------------------------------------------------------------------------------------------------

def _llueve(carpeta, cuanto):
    """Cada semana de 1998 a 2022 con la lluvia que diga ``cuanto(provincia, lunes)``."""
    lunes = [date(1998, 1, 5) + n * SEMANA for n in range(1300)]
    _guarda(carpeta / causas.LLUVIAS[causas.LLUVIA], [("lluvia.total.pisco", p, d, cuanto(p, d), date(2026, 11, 14)) for p in ("1201", "1001") for d in lunes])


def test_la_fila_de_una_semana_lleva_la_lluvia_de_la_anterior_contra_lo_usual(tmp_path):
    """Ese lunes, la lluvia de la semana que acaba de terminar todavía no se sabe."""
    llovio = date(2022, 3, 7)
    _llueve(tmp_path, lambda p, d: {"1201": 10, "1001": 30}[p] + (40 if (p, d) == ("1201", llovio) else 0))
    salen = {f[2]: f[3:] for f in causas.lluvia(tmp_path, {"papa": {"1201": 0.25, "1001": 0.75}})}
    assert salen[llovio + SEMANA] == (pytest.approx(0.25 * 40), llovio + SEMANA + UN_DIA)
    assert salen[llovio] == (pytest.approx(0), llovio + UN_DIA) and salen[llovio + 2 * SEMANA][0] == pytest.approx(0)


def test_la_lluvia_de_cada_anio_en_su_epoca_no_es_novedad(tmp_path):
    """Si siempre llueve en enero, un enero con la lluvia de siempre no dice nada. En abril, con esa lluvia, sí."""
    def cuanto(_, d):
        return 50.0 if d.month <= 3 or (d.year == 2022 and d.month == 7) else 0.0
    _llueve(tmp_path, cuanto)
    fuera = {f[2] - SEMANA: f[3] for f in causas.lluvia(tmp_path, {"papa": {"1201": 1.0}}) if f[2].year == 2022}
    assert abs(fuera[date(2022, 2, 7)]) < 1e-9 and fuera[date(2022, 7, 11)] == pytest.approx(50)


def test_una_semana_sin_la_lluvia_de_una_provincia_no_lleva_numero(tmp_path):
    _llueve(tmp_path, lambda p, d: 10)
    with gzip.open(tmp_path / causas.LLUVIAS[causas.LLUVIA], "rt", encoding="utf-8") as f:
        todas = [x for x in csv.reader(f) if x[1:3] != ["1001", "2022-03-07"]][1:]
    _guarda(tmp_path / causas.LLUVIAS[causas.LLUVIA], todas)
    hay = {f[2] for f in causas.lluvia(tmp_path, {"papa": {"1201": 0.25, "1001": 0.75}})}
    assert date(2022, 3, 14) not in hay and {date(2022, 3, 7), date(2022, 3, 21)} <= hay


# --- Caminos ---------------------------------------------------------------------------------------------------------------

def test_los_cierres_se_suman_en_los_departamentos_del_camino_usual_y_el_del_domingo_no_se_sabe_el_lunes(tmp_path):
    (tmp_path / causas.RUTAS).write_text("origen,ruta,orden,provincia\n1001,1,1,1001\n1001,1,2,1501\n1001,2,1,1201\n1201,1,1,1201\n1201,1,2,1501\n", encoding="utf-8")
    lunes, cierres = date(2022, 3, 7), {}
    for lugar, dia, cuantos in (("10", 0, 2), ("12", 1, 4), ("15", 5, 1), ("15", 6, 100), ("20", 2, 50)):
        cierres[lugar, lunes + dia * UN_DIA] = cuantos
    _guarda(tmp_path / causas.CORTES, [(f"via.cortes-nuevos-provias.{c}", lugar, d, n / 2, d + UN_DIA) for c in ("naturaleza", "protesta") for (lugar, d), n in cierres.items()])
    de = {"papa": {"1001": 0.5, "1201": 0.5}, "limon": {"1001": 1.0}}
    salen = {(f[1], f[2]): f[3:] for f in causas.cortes(tmp_path, de)}
    # Por Huánuco, 2 más 1 en Lima. Por Junín, 4 más 1. La otra ruta de Huánuco pasa por Junín y no cuenta.
    assert salen["limon", lunes] == (3, lunes + 6 * UN_DIA) and salen["papa", lunes] == (pytest.approx(0.5 * 3 + 0.5 * 5), lunes + 6 * UN_DIA)


# --- Diésel ----------------------------------------------------------------------------------------------------------------

def test_del_diesel_vale_el_ultimo_mes_publicado_y_no_el_semanal_que_empieza_despues(tmp_path):
    meses = [("precio-combustible.diesel.mensual", "15", date(2022, m, 28), float(m), date(2022, m + 1, 7)) for m in range(1, 11)]
    _guarda(tmp_path / causas.DIESEL, [*meses, ("precio-combustible.diesel.semanal", "15", date(2022, 3, 7), 99.0, date(2022, 3, 8))])
    salen = {f[2]: f[3:] for f in causas.diesel(tmp_path)}
    # El de febrero sale el lunes 7 de marzo. La semana del 28 de febrero termina sin él.
    assert salen[date(2022, 2, 28)] == (1.0, date(2022, 3, 6)) and salen[date(2022, 3, 7)] == (2.0, date(2022, 3, 13))


# --- Ya dentro de un modelo ------------------------------------------------------------------------------------------------

def _mercado(por_lluvia: float = 0.0, feriado: float = 0.0, alimentos: int = 8) -> list[tuple]:
    """Toneladas que van y vuelven. Con ``por_lluvia``, lo que llovió de más donde crece un alimento baja lo que llega la semana siguiente. Con ``feriado``, cada
    25 de diciembre y 1 de enero quita esa parte de la semana."""
    azar, salen, primero = np.random.default_rng(5), [], date(2018, 12, 31)
    for a in ("papa", "limon", *(f"otro-{n}" for n in range(alimentos - 2))):
        llueve = azar.normal(0, 10, 266)
        for s in range(265):
            lunes = primero + s * SEMANA
            salen.append(("causa.lluvia", a, lunes, llueve[s], lunes + UN_DIA))
            fiesta = any((lunes + d * UN_DIA).timetuple().tm_yday in (1, 359) for d in range(7))
            nivel = azar.normal(0, 0.05) - por_lluvia * llueve[s - 1] / 10 * (s > 0) - feriado * fiesta
            for d in range(7):
                dia = lunes + d * UN_DIA
                salen += [(f"ingreso.{a}", "lima-mayor", dia, float(100 * np.exp(nivel + azar.normal(0, 0.02))), dia + UN_DIA),
                          (f"precio-mayor.{a}", "lima-mayor", dia, float(np.exp(azar.normal(0, 0.05))), dia + UN_DIA)]
    return salen


LLUVIA = (causas.CAUSAS[0],)


def _perdidas(t: Tabla, modelos: dict, fechas) -> dict:
    c = banco.repite(t, modelos, fechas, TONELADAS)
    assert not c.fallas
    return dict(zip(c.modelos, np.nanmean(banco.pon_notas(c, t).perdida[:, :, :, 0], axis=(1, 2))))


def test_una_lluvia_que_mueve_lo_que_llega_se_aprende_y_una_que_no_mueve_nada_no_ayuda():
    modelos = {"PI": lineal("PI"), "PIC": lineal("PIC", LLUVIA)}
    fechas = banco.origenes(banco.DESDE)[::8]
    con, sin = (_perdidas(Tabla(_mercado(por_lluvia=x)), modelos, fechas) for x in (0.10, 0.0))
    assert con["PIC"] < 0.75 * con["PI"] and sin["PIC"] > 0.98 * sin["PI"]


def test_lo_que_llueve_despues_no_cambia_el_pronostico():
    lunes, antes = date(2022, 9, 5), _mercado(por_lluvia=0.1)
    despues = [(*f[:3], f[3] if f[4] < lunes else 7.0, f[4]) for f in antes]
    uno, dos = (lineal("PIC", LLUVIA)(Tabla(x).vista(lunes), TONELADAS) for x in (antes, despues))
    assert np.array_equal(uno, dos)


def test_a_uno_de_los_alimentos_que_ensenan_le_puede_faltar_la_lluvia_y_va_vacia():
    f = filas(Tabla([x for x in _mercado() if x[:2] != ("causa.lluvia", "otro-3")]).vista(date(2022, 9, 5)), TONELADAS, "PIC", LLUVIA)
    llovio = dict(zip(f.alimentos, f.x[:, -1, 0, f.nombres.index("causa.lluvia-1")]))
    assert np.isnan(llovio.pop("otro-3")) and np.isfinite([*llovio.values()]).all()


@pytest.mark.parametrize("modelo", [lineal, var])
def test_si_la_lluvia_dejo_de_llegar_el_modelo_que_la_pide_no_contesta(modelo):
    """Con tres semanas de atraso, sí. Con cuatro, no: una lluvia vacía pasaría por «llovió lo de siempre»."""
    lunes = date(2022, 9, 5)
    def hasta(semanas):
        return Tabla([x for x in _mercado() if x[:2] != ("causa.lluvia", "limon") or x[2] < lunes - semanas * SEMANA]).vista(lunes)
    assert np.isfinite(modelo("PIC", LLUVIA)(hasta(3), TONELADAS)).all() and np.isfinite(modelo("PI")(hasta(4), TONELADAS)).all()
    with pytest.raises(DatosNoSirven, match="de «causa.lluvia» para ingreso.limon no hay nada en las últimas 4 semanas"):
        modelo("PIC", LLUVIA)(hasta(4), TONELADAS)


# --- Feriados --------------------------------------------------------------------------------------------------------------

def test_cada_semana_de_las_toneladas_sabe_los_feriados_de_la_que_se_pronostica():
    f = filas(Tabla(_mercado()).vista(date(2022, 12, 12)), TONELADAS, "P")
    # La última semana conocida es la del 5 de diciembre de 2022. Las que siguen: 12, 19 (Navidad, domingo 25), 26 (Año Nuevo, domingo 1) y 2 de enero.
    assert f.x[0, -1, :, f.nombres.index("feriados")].tolist() == [0, 1, 1, 0] and f.x[0, -1, :, f.nombres.index("fiestas")].tolist() == [0, 1, 1, 0]
    # La anterior a la de Fiestas Patrias, a una semana: 28 y 29 de julio.
    patrias = (date(2022, 7, 18) - date(2018, 12, 31)).days // 7
    assert f.x[0, patrias, 0, [f.nombres.index("feriados"), f.nombres.index("fiestas")]].tolist() == [2, 0]


def test_los_precios_no_reciben_el_calendario_porque_el_modelo_firmado_no_lo_tiene():
    nombres = filas(Tabla(_mercado()).vista(date(2022, 12, 12)), PRECIOS, "PI").nombres
    assert nombres[-1] == "epoca" and not {"feriados", "fiestas"} & set(nombres)


def test_si_las_fiestas_cortan_lo_que_llega_el_pronostico_de_esa_semana_baja():
    t = Tabla(_mercado(feriado=0.5))
    q = lineal("P")(t.vista(date(2022, 12, 12)), TONELADAS)[:, :, list(TONELADAS.niveles).index(0.5)]
    assert (q[:, 1:3] < 0.85 * q[:, [0, 0]]).all() and np.allclose(q[:, 3], q[:, 0], rtol=0.1)


# --- Un ancho para cada alimento -------------------------------------------------------------------------------------------

def _corrida(ancho_papa: float, ancho_limon: float) -> tuple[banco.Corrida, Tabla]:
    """Dos alimentos que llegan al azar alrededor de 100 toneladas por semana, y un modelo que dice 100 con el rango que se le pida."""
    azar, primero = np.random.default_rng(2), date(2021, 1, 4)
    salen = [(s, "lima-mayor", primero + (7 * n + d) * UN_DIA, float(v) / 7, primero + (7 * n + d + 1) * UN_DIA)
             for s in ("ingreso.papa", "ingreso.limon") for n, v in enumerate(100 * np.exp(azar.normal(0, 0.1, 160))) for d in range(7)]
    t, niveles = Tabla(salen), np.array(TONELADAS.niveles)
    def fijo(vista, p):
        return 100 * np.exp(np.stack([np.tile(a * (niveles - 0.5), (len(p.horizontes), 1)) for a in (ancho_papa, ancho_limon)]))
    return banco.repite(t, {"fijo": fijo}, banco.origenes(date(2021, 7, 5), date(2023, 10, 2)), TONELADAS), t


def _ultimo_ancho(c: banco.Corrida) -> np.ndarray:
    return np.log(c.cuantiles[0, -1, :, 0, -1] / c.cuantiles[0, -1, :, 0, 0])


def test_con_ancho_propio_el_que_sobra_se_angosta_y_el_que_falta_se_abre():
    c, t = _corrida(ancho_papa=2.0, ancho_limon=0.1)
    junto, propio = rango.que_corrige(c, t), rango.que_corrige_lo_propio(c, t)
    papa, limon = _ultimo_ancho(propio) / _ultimo_ancho(c)
    assert papa < 0.5 and limon > 1.5
    assert np.allclose(propio.cuantiles[0, 0], c.cuantiles[0, 0])  # el primer lunes, cada uno con el suyo, sin tocar
    juntos = _ultimo_ancho(junto) / _ultimo_ancho(c)
    assert juntos[0] == pytest.approx(juntos[1]) and propio.modelos == ["fijo+propio"]


def test_el_ancho_propio_de_uno_no_depende_de_lo_que_le_pase_al_otro():
    (uno, t), (otro, _) = _corrida(2.0, 0.1), _corrida(2.0, 3.0)
    a, b = (rango.que_corrige_lo_propio(c, t).cuantiles[0, :, 0] for c in (uno, otro))
    assert np.array_equal(a, b)


def test_un_modelo_con_ancho_propio_se_mide_con_el_rival_con_ancho_propio(tmp_path):
    c, t = _corrida(1.0, 1.0)
    c = banco.une(c, c._replace(modelos=["rival"]))
    todo = banco.une(c, rango.que_corrige(c, t), rango.que_corrige_lo_propio(c, t))
    contra = {f.modelo: f.contra for f in banco.resultados(todo, t, "rival", banco.Registro(tmp_path, "prueba", "x", "y"))}
    assert (contra["fijo+propio"], contra["fijo+corrige"], contra["fijo"]) == ("rival+propio", "rival+corrige", "rival")


# --- El que calla y el que sigue -------------------------------------------------------------------------------------------

def _flojo_al_empezar_la_semana() -> list[tuple]:
    """El lunes solo se sabe de lunes a miércoles. Antes esos días pesaban 24 % de la semana, menos que el mínimo; en el último año y medio, 36 %."""
    azar, salen, primero = np.random.default_rng(4), [], date(2018, 12, 31)
    for a in ("papa", "limon"):
        for s in range(170):
            total = 700 * np.exp(azar.normal(0, 0.1))
            flojo = 0.08 if s < 90 else 0.12
            for d, parte in enumerate([flojo] * 3 + [(1 - 3 * flojo) / 4] * 4):
                dia = primero + (7 * s + d) * UN_DIA
                salen.append((f"ingreso.{a}", "lima-mayor", dia, float(total * parte), dia + (2 if d < 3 else 5) * UN_DIA))
    return salen


def test_si_recortar_la_historia_la_deja_con_huecos_el_var_que_sigue_contesta_y_el_firmado_calla():
    vista = Tabla(_flojo_al_empezar_la_semana()).vista(date(2022, 3, 7))
    with pytest.raises(DatosNoSirven, match="tiene solo"):
        var("P")(vista, TONELADAS)
    q = var("P", sigue=True)(vista, TONELADAS)
    assert (np.abs(q[..., list(TONELADAS.niveles).index(0.5)] / 700 - 1) < 0.15).all()


def test_con_dos_semanas_de_atraso_tampoco_contesta_el_que_sigue():
    lunes = date(2022, 9, 5)
    def hasta(semanas):
        return Tabla([f for f in _mercado() if f[2] < lunes - semanas * SEMANA]).vista(lunes)
    assert np.isfinite(var("P", sigue=True)(hasta(1), TONELADAS)).all()
    with pytest.raises(DatosNoSirven, match="hace 3 semanas"):
        var("P", sigue=True)(hasta(2), TONELADAS)


# --- La comparación --------------------------------------------------------------------------------------------------------

def test_la_tabla_de_cinco_alimentos_ve_de_ellos_lo_mismo_que_la_grande():
    grande, lunes = Tabla(_mercado()), date(2022, 9, 5)
    chica = grande.solo_de(TONELADAS.objetivos)
    assert chica.claves == sorted(TONELADAS.objetivos) and chica.vista(lunes).claves == chica.claves
    for o in TONELADAS.objetivos:
        assert np.array_equal(chica.vista(lunes).dias(*o), grande.vista(lunes).dias(*o), equal_nan=True) and np.array_equal(chica.verdad().de(*o), grande.verdad().de(*o), equal_nan=True)


def test_la_junta_de_cada_juego_lleva_solo_los_que_corrieron_con_el():
    pytest.importorskip("statsforecast")
    from enso.cadenas import pronostico_rivales as rivales
    sale = rivales.medias(["ultimo", *(f"{m}-{j}" for m in ("lineal", "var", "arboles", "red", "tabpfn") for j in ("P", "PIC")), "lineal-PI"])
    assert {*sale} == {"promedio-4", "junta-P", "junta-PIC"}
    assert all(m.endswith("-PIC") for m in sale["junta-PIC"][:5]) and all(m.endswith("-P") for m in sale["junta-P"][:5])


def test_lo_que_aporta_una_causa_se_mide_contra_el_mismo_modelo_sin_ella():
    """``lineal`` pierde la mitad con las causas y ``var`` lo mismo: cada uno contra sí mismo, aunque otro sea mejor."""
    pytest.importorskip("statsforecast")
    from enso.cadenas import pronostico_rivales as rivales
    c, _ = _corrida(1.0, 1.0)
    nombres, pierde = ["lineal-PI+propio", "lineal-PIC+propio", "var-PI+propio", "var-PIC+propio"], (2.0, 1.0, 0.5, 0.5)
    notas = banco.Notas(*[np.multiply.outer(pierde, np.ones((len(c.origenes), 2, 4)))] * 5)
    salen = {(a.modelo, a.con, a.sin): round(a.ventaja.valor, 9) for a in rivales.aportes(c._replace(modelos=nombres), notas)}
    assert salen == {("lineal", "PIC", "PI"): 0.5, ("var", "PIC", "PI"): 0.0}
