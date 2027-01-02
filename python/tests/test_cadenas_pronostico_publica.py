"""Del archivo de datos al pronóstico de la pantalla: qué se elige, qué se puede publicar y qué dice. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import calor, documento  # noqa: E402
from enso.cadenas import pronostico_fase as fase  # noqa: E402
from enso.cadenas import pronostico_prueba as prueba  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas.pronostico_banco import Corrida, Fila  # noqa: E402
from enso.cadenas.pronostico_bases import Pregunta  # noqa: E402
from enso.cadenas.pronostico_cuestiones import pregunta  # noqa: E402
from enso.cadenas.pronostico_firma import FIRMA, con_firma, movido  # noqa: E402
from enso.cadenas.pronostico_notas import NIVELES  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Tabla, Uso  # noqa: E402
from enso.cadenas.pronostico_publica import examenes  # noqa: E402
from enso.cadenas.pronostico_rango import lo_que_se_mueve  # noqa: E402

LUNES, UN_DIA = date(2026, 12, 28), timedelta(days=1)
BIEN = {"juntos": {"en50": 50.0, "en80": 79.0, "en90": 90.0}, "cada": {a: 80.0 for a in documento.ALIMENTOS}, "cumple": True}


def _hecha(**cambia) -> dict:
    uno = {"origenes": 104, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 80.0}
    return {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": None, "rangos": BIEN, "acierto": {a: uno for a in documento.ALIMENTOS}, **cambia}


def _clima(d) -> list[list]:
    """Una semana de noches en los valles de Lima, y las hectáreas con que pesan: el documento no se arma sin ellas."""
    (d / calor.HECTAREAS).write_text("lugar,alimento,hectareas_2012\n" + "".join(f"{v},papa,1\n" for v in calor.VALLES), encoding="utf-8")
    return [[calor.SERIE, v, LUNES - 7 * UN_DIA, 20.0, LUNES] for v in calor.VALLES]


def _puesto(dias) -> list[list]:
    """Lo que se paga en el puesto, quieto: aquí no se prueba, pero el documento lo pide."""
    return [[f"precio-consumidor.{v}", "15", x, 5.0, x] for v, _ in documento.DE_CONSUMO.values() for x in dias]


IPC = [["ipc.lima", "15", f"{anio}-{mes:02}-01", 100, anio] for anio in range(2018, 2027) for mes in range(1, 13)]


@pytest.fixture(scope="module")
def carpeta(tmp_path_factory):
    """Ocho años de precios que caminan al azar y de toneladas parejas, hasta el miércoles 30. El limón salta al triple ese miércoles."""
    d, azar = tmp_path_factory.mktemp("siea"), np.random.default_rng(6)
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((date(2026, 12, 30) - date(2018, 12, 31)).days + 1)]
    precio, ingreso = [], []
    for a in documento.ALIMENTOS:
        camina = np.exp(np.cumsum(azar.normal(0, 0.02, len(dias))))
        camina[-1] *= 3 if a == "limon" else 1
        for s in {a, documento.VARIEDAD[a][0], documento.MAYOR_DE[a]}:
            precio += [[f"precio-mayor.{s}", "lima-mayor", x, f"{v:.4f}", x + UN_DIA] for x, v in zip(dias, camina) if x.weekday() < 6]
        ingreso += [[f"ingreso.{a}", "lima-mayor", x, 100 + x.weekday(), x + 2 * UN_DIA] for x in dias]
    origen = [[f"origen.{f[0].split('.')[1]}", "12", *f[2:]] for f in ingreso]  # todo de un departamento
    for nombre, filas in (("siea-precio-lima.csv.gz", precio), ("siea-precio-ciudad.csv.gz", _puesto(dias[-60:])), ("bcrp-ipc.csv.gz", IPC), ("siea-ingreso.csv.gz", ingreso), ("siea-origen.csv.gz", origen), (calor.TEMPERATURA, _clima(d))):
        with gzip.open(d / nombre, "wt", encoding="utf-8", newline="") as f:
            csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])
    return d


def _pronostica(carpeta, **cambia) -> list[dict]:
    return publica.pronostica(publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, _hecha(**cambia))


def test_lo_que_sale_pasa_la_revision_de_la_pagina(carpeta, tmp_path):
    if not shutil.which("node"):
        pytest.skip("sin Node no corre la revisión de la página")
    (tmp_path / "partes").mkdir()
    (tmp_path / "partes" / "pronosticos.json").write_text(json.dumps({"pronosticos": _pronostica(carpeta)}), encoding="utf-8")
    doc = documento.con_partes(documento.arma(carpeta, date(2026, 12, 30), datetime(2026, 12, 31, 15, tzinfo=timezone.utc)), tmp_path / "partes")
    (tmp_path / "doc.json").write_text(json.dumps(doc), encoding="utf-8")
    assert len(doc["pronosticos"]) == 5 and documento.revisa(tmp_path / "doc.json") == ""


def test_parte_de_lo_que_se_sabia_el_lunes_y_no_del_salto_de_dos_dias_despues(carpeta):
    papa, limon = _pronostica(carpeta)[:2]
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f:
        sabado = next(float(x["valor"]) for x in csv.DictReader(f) if x["serie"] == "precio-mayor.limon" and x["fecha"] == "2026-12-26")
    assert limon["semanas"][0]["base"] == round(sabado, 2) == limon["semanas"][3]["p50"]
    assert [s["fecha"] for s in papa["semanas"]] == ["2027-01-03", "2027-01-10", "2027-01-17", "2027-01-24"] and papa["corte"] == "2026-12-27"


def _avisan(salen) -> set[str]:
    return {p["nodo"] for p in salen if "subiendo" in p["acierto"]}


def _que_suben(carpeta) -> set[str]:
    vista = publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR).vista(LUNES)
    return {f"precio-{a}" for a in documento.ALIMENTOS if fase.cuanto_viene(vista, f"precio-mayor.{a}", "lima-mayor") > 1}


def test_el_que_viene_subiendo_dice_cuanto_contuvo_ahi_su_rango_y_el_que_calla_no(carpeta, monkeypatch):
    """Aquí se mide en el mayorista, que de verdad cumple también subiendo: es donde esta carpeta tiene precios que se mueven."""
    medido, firmada = {"cobertura80": 71.4}, {"firma": "revisión aparte", "freno": 99, "dibuja": [80]}
    monkeypatch.setattr(fase, "_medido", lambda: {"precio-mayor": {"ultimo-dia+corrige": medido}})
    suben, salen = _que_suben(carpeta), _pronostica(carpeta, **firmada, sinFirma={"cebolla": "no se firmó"})
    assert "precio-cebolla" in suben and 1 < len(suben) < 5
    assert _avisan(salen) == suben - {"precio-cebolla"} and {p["acierto"]["subiendo"]["cobertura80"] for p in salen if p["nodo"] in _avisan(salen)} == {71.4}
    monkeypatch.setattr(fase, "_medido", lambda: {"precio-mayor": {"otra regla": medido}})
    assert _avisan(_pronostica(carpeta, **firmada, sinFirma={})) == set()


def test_la_probabilidad_de_subir_a_mano():
    q = np.exp(np.linspace(-0.18, 0.18, 19))  # el de 50 % en 1, y cada 5 % un paso de 0,02 en logaritmo
    # Subir 5 % es 0,0488: 2,44 pasos sobre la mitad, así que quedan arriba 50 - 12,2. Subir 10 % es 0,0953: 50 - 23,8.
    assert publica.pasa(q, 1.0) == {"5": 0.38, "10": 0.26}
    assert publica.pasa(q, 0.5) == {"5": 0.95, "10": 0.95} and len(NIVELES) == 19  # más allá del último cuantil no se inventa


def test_las_toneladas_se_comparan_con_la_ultima_semana_entera(carpeta):
    vista = publica.tabla(carpeta, "ingreso", Uso.PUBLICAR).vista(LUNES)
    assert publica.partida(vista, "ingreso.papa", "lima-mayor") == (date(2026, 12, 20), 7 * 100 + 21)  # la del 14, no la del 21, que el lunes venía a medias


@pytest.mark.parametrize("cambia, sale", [
    ({}, {"publicable": False, "motivo": publica.SIN_FIRMA}),
    ({"rechazo": "salió muy ancho"}, {"publicable": False, "motivo": "salió muy ancho"}),
    ({"firma": "validación", "dibuja": [80], "freno": 1.6, "sinFirma": {"papa": "otro"}}, {"publicable": True, "firma": "validación", "rangos": [80]}),
    ({"firma": "validación", "dibuja": [80], "freno": 1.6, "sinFirma": {"limon": "no se probó"}}, {"publicable": False, "motivo": "no se probó"}),
    ({"firma": "validación", "rangos": {**BIEN, "juntos": {**BIEN["juntos"], "en80": 73.1}, "cumple": False}},
     {"publicable": False, "motivo": "no cumplió los rangos pedidos: el de 80 % contuvo 73,1 de cada 100 en la prueba"}),
])
def test_sin_firma_o_sin_cumplir_no_se_publica_y_una_firma_no_lo_salva(cambia, sale):
    assert publica.firma_de(_hecha(**cambia), "limon", 5.0, 1.0) == {"modelo": "ultimo-dia+corrige", "acierto": _hecha()["acierto"]["limon"], **sale}


ANCHA = {"modelo": "reciente+corrige", "firma": "la segunda", "masDe": 1.6, "hasta": 2.5, "casos": 72, "alimentos": 23, "rangos": {"en80": 77.4}, "dibuja": [50, 80]}


@pytest.mark.parametrize("veces, con_ancha, sin_ancha", [
    (1.6, "ultimo-dia+corrige", "ultimo-dia+corrige"), (1.61, "reciente+corrige", None), (2.0, "reciente+corrige", None), (2.5, "reciente+corrige", None), (2.51, None, None), (2.9, None, None),
])
def test_cada_alimento_va_con_la_regla_que_se_probo_para_lo_que_se_mueve(veces, con_ancha, sin_ancha):
    """Hasta 1,6, la de siempre; de ahí a 2,5, la de rango más ancho; por encima, ninguna. Sin esa segunda firma, el freno de 1,6 es el final."""
    for ancha, regla in ((ANCHA, con_ancha), (None, sin_ancha)):
        sale = publica.firma_de({**con_firma(_hecha(), _firma(), LUNES), "ancha": ancha}, "papa", 36.3, veces)
        assert (sale["modelo"] if sale["publicable"] else None) == regla and sale.get("rangoAncho", False) is (regla == "reciente+corrige")
        assert regla or sale["motivo"] == "su precio cambió 36 % por semana en el último mes, más de lo que se ha podido probar"


def test_el_rango_ancho_lleva_su_propio_acierto_y_no_presume_lo_que_no_se_midio():
    sale = publica.firma_de(con_firma(_hecha(), _firma(movidas=ANCHA), LUNES), "papa", 20.0, 2.0)
    assert sale["acierto"] == {"origenes": 72, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 77.4, "alimentos": 23}
    assert sale["firma"] == "la segunda" and sale["rangos"] == [50, 80]


def _cinco_lunes(precios, medio_rango) -> Corrida:
    """Un pronóstico por lunes: el centro en cada precio y el rango de 80 % a esa distancia, en logaritmo. El de dos semanas es diez veces más ancho."""
    de80 = np.log(precios)[:, None] + medio_rango * (np.array(NIVELES) - 0.5) / 0.4
    q = np.exp(np.stack([de80, 10 * de80], axis=1))
    return Corrida(["m"], [LUNES] * len(precios), Pregunta((("precio-mayor.papa", "lima-mayor"),), (1, 2)), q[None, :, None], np.ones((len(precios), 1)), [])


def test_cuanto_se_mueve_a_mano():
    """Duplicarse y volver, cuatro veces: 0,693 por semana en logaritmo, 100 % de cambio. El primer salto, de hace cinco semanas, ya no cuenta."""
    cambio, veces = lo_que_se_mueve(_cinco_lunes(np.array([90.0, 1, 2, 1, 2, 1]), 0.5))
    assert cambio == pytest.approx([100]) and veces == pytest.approx([np.log(2) / 0.5])
    with pytest.raises(ValueError, match="hacen falta 5 lunes seguidos, y hay 4"):
        lo_que_se_mueve(_cinco_lunes(np.ones(4), 0.5))


@pytest.mark.parametrize("veces, sale", [(0.4567, 0.46), (1.5999, 1.6), (1.6, 1.6), (1.604, 1.61), (1.607, 1.61), (2.5, 2.5), (2.5001, 2.51), (2.8589, 2.86)])
def test_lo_movido_se_redondea_sin_cruzar_un_limite(veces, sale):
    firmada = con_firma(_hecha(), _firma(movidas=ANCHA), LUNES)
    assert movido(firmada, veces) == sale
    assert publica.firma_de(firmada, "papa", 1.0, veces).get("rangoAncho", False) is (1.6 < sale <= 2.5)


def _saltando(fila: list[str], veces: float) -> list[str]:
    """El limón a tantas ``veces`` su precio en la semana del 30 de noviembre, la del 14 de diciembre y la del 28."""
    semana = (date.fromisoformat(fila[2]) - date(2026, 11, 30)).days // 7
    return [*fila[:3], f"{veces * float(fila[3])}", fila[4]] if fila[0] == "precio-mayor.limon" and semana in (0, 2, 4) else fila


@pytest.mark.parametrize("sube, regla", [(1.10, "reciente+corrige"), (1.16, None)], ids=["2,0 veces", "2,9 veces"])
def test_el_limon_que_viene_saltando_sale_con_rango_ancho_o_sin_rango_y_los_demas_igual(carpeta, tmp_path, sube, regla):
    """Con los mismos archivos, el limón sube y vuelve, una semana sí y otra no. Nada más cambia."""
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f, gzip.open(tmp_path / "siea-precio-lima.csv.gz", "wt", encoding="utf-8", newline="") as g:
        encabezado, *filas = csv.reader(f)
        csv.writer(g).writerows([encabezado, *(_saltando(x, sube) for x in filas)])
    t, firmada = publica.tabla(tmp_path, "precio-mayor", Uso.PUBLICAR), con_firma(_hecha(), _firma(movidas=ANCHA), LUNES)
    listos = publica.pronostica(t, "precio-mayor", LUNES, firmada)
    salen = {p["nodo"]: p["modelo"] if p["publicable"] else None for p in listos}
    assert salen.pop("precio-limon") == regla and set(salen.values()) == {"ultimo-dia+corrige"}
    assert [p["movido"] > 1.6 for p in listos] == [a == "limon" for a in documento.ALIMENTOS]


def _con_el_sabado(carpeta, donde, sube):
    """Los mismos archivos, con el limón a tantas veces su precio el sábado 26, el último día antes de ese lunes."""
    def cambia(x):
        return [*x[:3], f"{sube * float(x[3])}", x[4]] if (x[0], x[2]) == ("precio-mayor.limon", "2026-12-26") else x
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f, gzip.open(donde / "siea-precio-lima.csv.gz", "wt", encoding="utf-8", newline="") as g:
        csv.writer(g).writerows(map(cambia, csv.reader(f)))
    return {p["nodo"]: p for p in publica.pronostica(publica.tabla(donde, "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, con_firma(_hecha(), _firma(), LUNES))}


@pytest.mark.parametrize("sube, calla", [(1.0, False), (1.15, True)])
def test_el_que_salto_solo_el_ultimo_dia_pasa_el_freno_y_aun_asi_calla(carpeta, tmp_path, sube, calla):
    """Nada más cambia, y los otros cuatro salen igual."""
    salen = _con_el_sabado(carpeta, tmp_path, sube)
    limon = salen.pop("precio-limon")
    assert limon["movido"] <= 1.6 and (limon["salto"] > 2) is calla
    assert (limon["publicable"], limon.get("motivo", "")[:35], "firma" in limon) == ((False, "su precio saltó en los últimos días", False) if calla else (True, "", True))
    assert all(p["publicable"] for p in salen.values())


def test_el_rango_que_se_dibuja_es_el_de_la_regla_que_se_nombra(carpeta):
    """Con el freno en cero, todos van con la ancha: sus semanas son las de esa regla y no las de la firmada."""
    t = publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR)
    firmada = con_firma(_hecha(), _firma(freno=0, movidas={**ANCHA, "masDe": 0, "hasta": 99}), LUNES)
    ancha, sola = publica.pronostica(t, "precio-mayor", LUNES, firmada), publica.pronostica(t, "precio-mayor", LUNES, _hecha(modelo="reciente+corrige"))
    assert [p["semanas"] for p in ancha] == [p["semanas"] for p in sola] != [p["semanas"] for p in _pronostica(carpeta)]


def _firma(**cambia) -> dict:
    cada = {a: 70.0 + n for n, a in enumerate(documento.ALIMENTOS)}
    return {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": "quien valida", "rangos": {"juntos": {"en80": 81.0}, "cada": cada, "cumple": True}, "origenes": 150,
            "crisis": {"episodios": 5, "cobertura80": 74.1}, "finDeAnio": {"cobertura80": 83.1}, "dibuja": [80, 90], "vence": "2027-01-25", "freno": 1.6,
            "ahora": {a: {"desde": "2026-11-30", "casos": 14, "cobertura80": 29.0 + n} for n, a in enumerate(documento.ALIMENTOS)}, **cambia}


def test_la_firma_trae_la_nota_del_examen_y_no_la_de_la_eleccion():
    assert con_firma(_hecha(), _firma(sinFirma={"papa": "no"}), LUNES)["sinFirma"] == {"papa": "no"}
    sale = con_firma(_hecha(), _firma(), LUNES)
    assert sale["firma"] == "quien valida" and sale["dibuja"] == [80, 90] and sale["rangos"]["juntos"]["en80"] == 81.0
    assert sale["acierto"]["limon"] == {"origenes": 150, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 71.0, "crisis": {"episodios": 5, "cobertura80": 74.1},
                                        "finDeAnio": {"cobertura80": 83.1}, "ahora": {"desde": "2026-11-30", "casos": 14, "cobertura80": 30.0}}


def test_el_examen_dice_las_tres_preguntas_y_con_la_firma_vencida_ninguna():
    """La pantalla exige las tres: la que responde una regla simple, o nadie, va con ``None`` y no en silencio."""
    vale, vencida = examenes(date(2027, 1, 18)), examenes(date(2027, 1, 25))
    assert set(vale) == {"precio", "abasto", "consumo"} and [k for k, v in vale.items() if v] == ["consumo"]
    assert vale["consumo"]["emergencia"]["cobertura80"] == 72.0 and vencida == dict.fromkeys(vale)


def test_la_firma_de_un_modelo_dice_cuanto_gana_en_cada_alimento_aunque_el_rango_incluya_el_cero():
    gana = {a: {"mejora": 5.4, "li95": -1.1, "ls95": 12.2, "cobertura80": 1} for a in documento.ALIMENTOS}
    sale = con_firma(_hecha(clase="modelo"), _firma(clase="modelo", acierto=gana), LUNES)["acierto"]["limon"]
    assert (sale["mejora"], sale["li95"], sale["ls95"], sale["cobertura80"]) == (5.4, -1.1, 12.2, 71.0)
    with pytest.raises(ValueError, match="no trae acierto"):
        con_firma(_hecha(clase="modelo"), _firma(clase="modelo"), LUNES)


@pytest.mark.parametrize("firma, origen", [
    (_firma(modelo="otra"), LUNES), (_firma(clase="modelo", acierto={}), LUNES), (_firma(), date(2027, 1, 25)), (None, LUNES),
], ids=["otra regla", "otra clase", "vencida", "sin firma"])
def test_una_firma_de_otra_cosa_o_vencida_no_vale(firma, origen):
    assert con_firma(_hecha(), firma, origen) == _hecha()
    assert con_firma(_hecha(), _firma(), date(2027, 1, 24))["firma"] == "quien valida"


def test_lo_rechazado_sale_con_su_motivo_y_otro_modelo_no_lo_hereda():
    no = {"firma": None, "rechazados": [{"modelo": "otro", "motivo": "falló"}, {"modelo": "ultimo-dia+corrige", "motivo": "salió muy ancho"}]}
    assert con_firma(_hecha(), no, LUNES) == {**_hecha(), "rechazo": "salió muy ancho"}
    assert con_firma(_hecha(modelo="un tercero"), no, LUNES) == _hecha(modelo="un tercero")


# --- La firma que se renueva sola ------------------------------------------------------------------------------------------

def _viva(tmp_path, **grupos):
    (tmp_path / "firma.json").write_text(json.dumps(grupos), encoding="utf-8")
    return publica.firmas_de(tmp_path / "firma.json", LUNES)


def _bajada() -> dict:
    """Lo que deja ``firma_viva.py`` al bajar el modelo del puesto: la misma firma con lo de su regla simple encima. Aquí, sin decir que esa no tiene examen: el del
    modelo queda debajo."""
    base = json.loads(FIRMA.read_text(encoding="utf-8"))["precio-consumidor"]
    return {**base, **{k: v for k, v in base["simple"].items() if k != "examen"}, "viva": {"es": "bajada"}}


def test_bajado_el_modelo_se_publica_la_regla_simple_con_su_examen_y_no_el_del_modelo(tmp_path):
    firmas = _viva(tmp_path, **{"precio-consumidor": _bajada()})
    va = publica.prueba_de("precio-consumidor", LUNES, firmas)
    assert (va["modelo"], va["clase"], va["acierto"]["papa"]["mejora"], va["acierto"]["papa"]["cobertura80"]) == ("reciente+corrige", "simple", 0, 78.1)
    assert va["firma"] and examenes(LUNES, firmas)["consumo"] is None
    assert publica.prueba_de("precio-consumidor", LUNES)["modelo"] == "junta+corrige"


def test_una_bajada_a_otro_modelo_o_ya_vencida_no_vale(tmp_path):
    elegida = publica.prueba_de("precio-consumidor", date(2027, 1, 25))
    assert elegida["firma"] is None and elegida["modelo"] == "junta+corrige"
    for cambia in ({"clase": "modelo"}, {"vence": str(LUNES)}):
        assert publica.prueba_de("precio-consumidor", LUNES, _viva(tmp_path, **{"precio-consumidor": {**_bajada(), **cambia}})) == elegida


@pytest.mark.parametrize("regla", ["junta+corrige", "reciente+corrige"], ids=["el modelo", "la simple a la que bajó"])
def test_retirada_no_se_publica_y_dice_por_que(tmp_path, regla):
    firmas = _viva(tmp_path, **{"precio-consumidor": {"modelo": "junta+corrige", "firma": None, "rechazados": [{"modelo": regla, "motivo": "contuvo 60"}], "viva": {"es": "retirada"}}})
    va = publica.prueba_de("precio-consumidor", LUNES, firmas)
    assert publica.firma_de(va, "papa", 1.0, 0.5)["motivo"] == "contuvo 60" and examenes(LUNES, firmas)["consumo"] is None


def test_la_pregunta_que_no_esta_en_el_archivo_y_el_archivo_que_no_esta_usan_la_primera_firma(tmp_path):
    primeras = publica.firmas_de(None, LUNES)
    assert publica.firmas_de(tmp_path / "no-hay.json", LUNES) == primeras == _viva(tmp_path)
    firmas = _viva(tmp_path, **{"precio-mayor": {"firma": None}})
    assert firmas["precio-mayor"] == {"firma": None} and firmas["precio-consumidor"] == primeras["precio-consumidor"]


@pytest.mark.parametrize("dice", ["{", "[]", '{"precio-mayor": {"modelo": "ultimo-dia+corrige", "clase": "simple", "firma": "x"}}', '{"precio-mayor": [1]}'], ids=["a medias", "lista", "incompleta", "otra forma"])
def test_un_archivo_de_firmas_roto_no_se_cambia_por_el_del_codigo(tmp_path, dice):
    (tmp_path / "firma.json").write_text(dice, encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="firma.json no se puede leer"):
        publica.firmas_de(tmp_path / "firma.json", LUNES)


#: Lo que respondía el código que examinó la validación (1315b6f0 y 76fff5d5), para la primera y la última semana: p05, p10, p50, p90 y p95.
FIRMADOS = {"ultimo-dia+corrige": [[1178.79, 1189.68, 1253.85, 1321.49, 1333.69], [1095.92, 1109.62, 1253.85, 1416.84, 1434.55]],
            "reciente+corrige": [[1170.62, 1187.48, 1253.85, 1323.93, 1343.01], [1060.36, 1091.45, 1253.85, 1440.42, 1482.66]]}


def _fija() -> Tabla:
    """Precios de unos mil soles que no salen del azar: los mismos en cualquier máquina."""
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((LUNES - date(2018, 12, 31)).days)]
    return Tabla([(f"precio-mayor.{a}", "lima-mayor", x, 1000 * float(v), x + UN_DIA) for k, a in enumerate(documento.ALIMENTOS, start=1)
                  for x, v in zip(dias, np.exp(np.cumsum([0.03 * np.sin(k * n * n) for n in range(len(dias))]))) if x.weekday() < 6], Uso.PUBLICAR)


def test_lo_movido_se_mide_contra_el_rango_que_se_firmo_y_no_contra_el_de_antes_de_corregir():
    """A mano: el cambio medio entre los cinco últimos sábados, sobre la mitad del rango de una semana que sale publicado."""
    t = _fija()
    vista = t.vista(LUNES)
    for p, (serie, lugar) in zip(publica.pronostica(t, "precio-mayor", LUNES, _hecha()), pregunta("precio-mayor").objetivos):
        cambio, semana = np.abs(np.diff(np.log(vista.dias(serie, lugar)[-5:, 5]))).mean(), p["semanas"][0]
        assert p["movido"] == pytest.approx(cambio / (np.log(semana["p90"] / semana["p10"]) / 2), abs=0.006)


@pytest.mark.parametrize("modelo", FIRMADOS)
def test_el_pronostico_firmado_sigue_siendo_el_que_se_firmo(modelo):
    """Si falla, cambió la regla o su paso, y la firma del 1 de enero de 2027 ya no vale: vacíe ``pronostico_firma.json`` y pida otra. Copiar aquí los números
    nuevos sin esa firma es publicar algo que nadie revisó."""
    papa = publica.pronostica(_fija(), "precio-mayor", LUNES, _hecha(modelo=modelo))[0]["semanas"]
    assert [[s[k] for k in ("p05", "p10", "p50", "p90", "p95")] for s in papa[::3]] == [pytest.approx(x, abs=0.02) for x in FIRMADOS[modelo]]


def test_una_firma_incompleta_es_un_error_y_dice_que_le_falta():
    firma = _firma()
    del firma["ahora"]
    with pytest.raises(ValueError, match="la firma de ultimo-dia.corrige no trae ahora"):
        con_firma(_hecha(), firma, LUNES)


@pytest.mark.skipif(not shutil.which("node"), reason="la revisión de la página corre en Node")
def test_firmado_se_publica_menos_el_que_ya_se_salio(carpeta, tmp_path):
    """El limón saltó al triple el miércoles: con firma y todo, ese no va."""
    listos = publica.pronostica(publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, con_firma(_hecha(), _firma(), LUNES))
    (tmp_path / "partes").mkdir()
    (tmp_path / "partes" / "p.json").write_text(json.dumps({"pronosticos": listos}), encoding="utf-8")
    doc = documento.con_partes(documento.arma(carpeta, date(2026, 12, 30), datetime(2026, 12, 31, 15, tzinfo=timezone.utc)), tmp_path / "partes")
    (tmp_path / "doc.json").write_text(json.dumps(doc), encoding="utf-8")
    assert documento.revisa(tmp_path / "doc.json") == ""
    assert {p["nodo"]: p["publicable"] for p in doc["pronosticos"]} == {f"precio-{a}": a != "limon" for a in documento.ALIMENTOS}


def test_un_archivo_sin_uno_de_los_cinco_se_dice_por_su_nombre(carpeta, tmp_path):
    with gzip.open(carpeta / "siea-precio-lima.csv.gz", "rt", encoding="utf-8") as f, gzip.open(tmp_path / "siea-precio-lima.csv.gz", "wt", encoding="utf-8") as g:
        g.writelines(x for x in f if "tomate" not in x)
    with pytest.raises(DatosNoSirven, match="siea-precio-lima.csv.gz no trae precio-mayor.tomate"):
        publica.tabla(tmp_path, "precio-mayor", Uso.PUBLICAR)


def test_se_elige_el_de_menos_perdida_entre_los_que_cumplen():
    filas = [Fila(m, p, "x", None, 0, 0, 0, 1, 0) for m, p in (("rival", 0.01), ("a", 0.02), ("b", 0.03), ("c", 0.04))]
    def medidos(*cumplen):
        return {m: {"cumple": m in cumplen} for m in ("rival", "a", "b", "c")}
    assert prueba.elige(("c", "b", "a"), filas, medidos("rival", "b", "c")) == "b"
    assert prueba.elige(("c", "b", "a"), filas, medidos("rival")) == "a"
