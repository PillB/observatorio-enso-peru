"""El agua de Arequipa y de Piura: qué se publica, qué se quita y de qué día es. Con pedazos reales de lo que dan la AUTODEMA y el PECHP; las cifras esperadas, leídas a mano."""
from __future__ import annotations

import copy
import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from enso.cadenas import datos_agua as a
from enso.cadenas.datos_base import lee
from enso.cadenas.refresco import FuenteCambio
from enso.tablero.ext_base import FuenteCaida
from tools import cadenas_agua as t

FIX = Path(__file__).parent / "fixtures" / "cadenas"
REPORTES = json.loads(gzip.decompress((FIX / "agua-autodema.json.gz").read_bytes()))
INFORMES = {date.fromisoformat(d): texto.encode() for d, texto in json.loads(gzip.decompress((FIX / "agua-pechp.json.gz").read_bytes())).items()}
POECHOS = {date.fromisoformat(d): texto.encode() for d, texto in json.loads(gzip.decompress((FIX / "agua-poechos.json.gz").read_bytes())).items()}
LUNES, MARTES, MIERCOLES = (date(2026, 12, d) for d in (28, 29, 30))
UN_DIA = timedelta(days=1)


def dias(*valores, desde=date(2026, 1, 1)):
    """Uno por día; ``None`` es un hueco."""
    return {desde + UN_DIA * n: v for n, v in enumerate(valores) if v is not None}


def por_serie(filas):
    salen = {}
    for f in filas:
        salen.setdefault(f.serie, {})[f.fecha] = f
    return salen


@pytest.fixture(scope="module")
def arequipa():
    return por_serie(a.arequipa(a.lecturas(REPORTES)))


# --- Arequipa -----------------------------------------------------------------------------------------------------------------

def test_el_volumen_va_en_millones_de_metros_cubicos_y_el_caudal_como_viene(arequipa):
    dia = date(2026, 10, 1)
    assert [round(arequipa[s][dia].valor, 2) for s in ("embalse.condoroma", "embalse.el-frayle", "embalse.aguada-blanca")] == [157.62, 56.22, 18.88]
    assert arequipa["riego.majes"][dia].valor == 10.083 and {f.lugar for f in arequipa["riego.majes"].values()} == {"04"}


def test_el_dia_en_que_cambiaron_dos_represas_entre_si_no_sale_de_ninguna(arequipa):
    """El 30 de septiembre de 2026 Bamputañe trae los 16,49 de Chalhuanca y Chalhuanca los 18,41 de Bamputañe."""
    for represa, antes, sigue in (("bamputane", 18.448, 18.407), ("chalhuanca", 16.525, 16.488)):
        suya = arequipa[f"embalse.{represa}"]
        assert date(2026, 9, 30) not in suya and (suya[date(2026, 9, 29)].valor, suya[date(2026, 10, 1)].valor) == (antes, sigue)


def test_el_chili_es_la_suma_de_las_tres_salidas(arequipa):
    """Del 26 al 28 de diciembre de 2006 la central dice cero y por la compuerta salieron 14,5."""
    chili = {d.day: f.valor for d, f in arequipa["rio.chili"].items() if d.year == 2006}
    assert chili == {23: 14.5, 24: 14.5, 25: 20.46, 26: 14.5, 27: 14.45, 28: 14.48, 29: 11.641, 30: 14.53, 31: 14.53}


def _inviernos(dias):
    """año → cuántos días de junio a agosto hay y en cuántos llovió."""
    return {anio: (len(suyos), sum(v > 0 for v in suyos)) for anio in (2005, 2008)
            if (suyos := [v for d, v in dias.items() if d.year == anio and d.month in (6, 7, 8)])}


def test_la_lluvia_del_anio_en_que_llovio_todo_el_invierno_no_es_lluvia(arequipa):
    """Condoroma: en 2005 anota lluvia los 92 días de junio a agosto; en 2008, ninguno. Cero es un dato."""
    assert _inviernos(a.lecturas(REPORTES)[1, 79]) == {2005: (92, 92), 2008: (92, 0)}
    assert _inviernos({d: f.valor for d, f in arequipa["lluvia-represa.condoroma"].items()}) == {2008: (92, 0)}


def test_la_lluvia_a_la_que_le_falta_la_coma_no_sale(arequipa):
    """Bamputañe, 10 de marzo de 2025: dice 86,1 mm."""
    assert {d.day for d in arequipa["lluvia-represa.bamputane"] if d.year == 2025} == {8, 9, 11, 12}


def test_cada_cifra_lleva_el_dia_en_que_se_pudo_leer(arequipa):
    dia = date(2026, 10, 2)
    assert [arequipa[s][dia].publicado for s in ("embalse.condoroma", "riego.majes", "lluvia-represa.tuti")] == [dia + UN_DIA, dia + 2 * UN_DIA, dia + 2 * UN_DIA]


def test_sin_una_de_las_salidas_del_chili_ese_dia_no_se_sabe(arequipa):
    """De 2009 a 2011 faltan 868 días de la compuerta: la central sola no es el río."""
    def sin_compuerta(d):
        return None if (d["tipolectura"], d["fecha"]) == (22, "2006-12-27") else {**d, "lectura": 5.0} if (d["tipolectura"], d["fecha"]) == (13, "2006-12-26") else d
    chili = por_serie(a.arequipa(a.lecturas(_cambiado(sin_compuerta))))["rio.chili"]
    assert sorted(set(arequipa["rio.chili"]) - set(chili)) == [date(2006, 12, 27)] and chili[date(2006, 12, 26)].valor == 19.5, "con 5 por el aliviadero"


def _cambiado(hace):
    reportes = copy.deepcopy(REPORTES)
    for r in reportes:
        r["detalles"] = [x for d in r["detalles"] if (x := hace(d))]
    return reportes


def test_una_casilla_vacia_es_un_hueco_y_no_un_cero():
    def vacia(d):
        return {**d, "lectura": None} if (d["estructura"], d["fecha"]) == (3, "2026-10-02") else d
    majes = por_serie(a.arequipa(a.lecturas([{"detalles": None}, *_cambiado(vacia)])))["riego.majes"]
    assert date(2026, 10, 2) not in majes and len(majes) == 12


@pytest.mark.parametrize("hace, dice", [
    (lambda d: {**d, "medida_unidad": "l/s"} if d["estructura"] == 3 else d, r"cambió la unidad de \(3, 9\): dice l/s y era m3/s"),
    (lambda d: d if d["estructura"] != 3 else None, r"ya no trae \[\(3, 9\)\], de donde sale riego.majes"),
])
def test_si_cambia_la_unidad_o_desaparece_una_casilla_no_sale_nada(hace, dice):
    with pytest.raises(FuenteCambio, match=dice):
        list(a.arequipa(a.lecturas(_cambiado(hace))))


# --- Lo que no puede ser ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("valores, quita", [
    ((100, 100, 80, 100, 100), [3]),               # cae y vuelve
    ((100, 100, 120, 101, 100), [3]),              # sube y vuelve
    ((100, 97, 80, 78, 77), []),                   # bajó de verdad: no volvió
    ((40, 55, 90, 92, 91), []),                    # una creciente
    ((100, 100, 97, 100, 100), []),                # 3 de 100 pueden ser de verdad
    ((100, 100, 80, 92, 100), []),                 # volvió a medias: el salto más corto, 12, no llega al doble de lo que difieren los vecinos, 8
    ((100, 92, 80, 100, 100), []),                 # lo mismo al revés
    ((100, 100, 75, 92, 100), [3]),                # 17 sí
    ((100, 100, 80, None, None, 100, 100), []),    # entre los dos vecinos pasaron cuatro días: no se sabe
    ((100, 100, 80, None, 100, 100), [3]),
])
def test_solo_se_quita_el_dia_que_salta_y_vuelve(valores, quita):
    con = dias(*valores)
    assert [d.day for d in con if d not in a.sin_saltos(con, 4)] == quita


def test_mas_de_sesenta_dias_con_el_mismo_volumen_nadie_los_midio_salvo_que_este_vacia():
    """Chalhuanca, 184 días iguales; El Frayle, vacío 109 días de 2001; Condoroma, llena 54 días de 2000."""
    for valor, cuantos, quedan in ((25.6, 184, 1), (25.6, 61, 1), (25.6, 60, 60), (0.0, 109, 109), (259.0, 54, 54)):
        con = dias(20.0, *[valor] * cuantos, 21.0)
        assert sorted(a.sin_congelados(con)) == [*sorted(con)[:quedan + 1], max(con)], "queda el primero, el único que se sabe que alguien miró"


def test_un_dia_suelto_a_mas_de_un_mes_de_los_demas_tiene_mal_la_fecha():
    con = {date(2001, 12, 16): 5.0, **dias(1.0, 2.0, 3.0), date(2026, 2, 2): 4.0, date(2026, 3, 5): 5.0}
    assert sorted(set(con) - set(a.sin_islas(con))) == [date(2001, 12, 16), date(2026, 3, 5)], "el 2 de febrero está a 30 días del 3 de enero; el 5 de marzo, a 31"
    assert date(2001, 12, 16) not in a.lluvia(con) and date(2001, 12, 16) not in a.volumen(con)


def test_un_invierno_con_la_mitad_de_los_dias_de_lluvia_todavia_es_lluvia():
    """46 de 92 días es la mitad justa."""
    for llueve, quedan in ((46, 92), (47, 0)):
        assert len(a.lluvia(dias(*[1.0] * llueve, *[0.0] * (92 - llueve), desde=date(2026, 6, 1)))) == quedan


# --- Piura --------------------------------------------------------------------------------------------------------------------

def test_el_volumen_es_de_esa_manana_y_los_caudales_del_dia_de_antes():
    dia, dice = a.informe(INFORMES[MIERCOLES], MIERCOLES)
    assert dia == MIERCOLES and dice["embalse.poechos"] == (MIERCOLES, 143.7) and dice["rio.piura-tambogrande"] == (MARTES, 1141.67)
    assert (dice["rio-maximo.quiroz"], dice["riego.canal-norte"], dice["entra.poechos"]) == ((MARTES, 223.0), (MARTES, 5.0), (MARTES, 2522.89))


def test_un_canal_en_blanco_no_es_un_canal_en_cero():
    """El informe dejó de dar el canal Miguel Checa el 17 de diciembre de 2026. No dice que esté cerrado."""
    assert "riego.miguel-checa" not in a.informe(INFORMES[MIERCOLES], MIERCOLES)[1]


def test_el_canal_cerrado_se_ve_en_el_kilometro_29():
    """Desde el 7 de diciembre de 2026 la toma de Poechos está tapada con barro y ramas. La salida viene en blanco; el kilómetro 29,9 dice 1,86 m³/s y Curumuy, 3,79."""
    dice = a.informe(INFORMES[MIERCOLES], MIERCOLES)[1]
    assert "riego.derivacion" not in dice and [dice[f"riego.derivacion-{x}"] for x in ("km29", "curumuy")] == [(MARTES, 1.86), (MARTES, 3.79)]


def test_lo_que_entro_a_poechos_no_sale_si_las_cuentas_del_operador_no_cuadran():
    """28 de diciembre: entraron 1208,54 y salieron 1111,18 m³/s, que son 8,4 hm³, y dice que subió 1,5. El 30: 22,2 y 22,2."""
    lunes, abril = a.informe(INFORMES[LUNES], LUNES)[1], a.informe(INFORMES[date(2024, 4, 29)], date(2024, 4, 29))[1]
    assert "entra.poechos" not in lunes and lunes["embalse.poechos"] == (LUNES, 68.4)
    assert abril["entra.poechos"][1] == 79.15, "sin el cambio de volumen no hay cómo comprobarlo, y eso no dice que esté mal"


def test_si_el_promedio_pasa_al_maximo_no_sale_ninguno_de_los_dos():
    """Quiroz, 29 de abril de 2024: promedio 12,10 y máximo 1,64. Un promedio 5 % mayor es redondeo."""
    abril = date(2024, 4, 29)
    dice = a.informe(INFORMES[abril], abril)[1]
    assert not {"rio.quiroz", "rio-maximo.quiroz"} & set(dice) and dice["rio.piura-tambogrande"][1] == dice["rio-maximo.piura-tambogrande"][1] == 16.0
    casi = INFORMES[abril].replace(b"7.70,12.10,1.64", b"7.70,10.50,10.00")
    assert casi != INFORMES[abril] and a.informe(casi, abril)[1]["rio.quiroz"][1] == 10.5


def test_si_un_canal_lleva_mas_agua_de_la_que_le_cabe_no_sale_ninguno_de_ese_informe():
    """1 de marzo de 2024: 123 m³/s en el Miguel Checa, que lleva 20, y en el canal norte los 89,61 del río Chira. El 2 de marzo todo vuelve a su sitio."""
    corrido, bien = (a.informe(INFORMES[date(2024, 3, d)], date(2024, 3, d))[1] for d in (1, 2))
    assert not [s for s in corrido if s.startswith("riego.")] and corrido["rio.chira-sullana"][1] == 89.61
    assert {s: v for s, (_, v) in bien.items() if s.startswith("riego.")} == {"riego.miguel-checa": 12.77, "riego.derivacion": 60.0,
                                                                                   "riego.derivacion-km29": 51.1, "riego.derivacion-curumuy": 39.42, "riego.canal-norte": 22.9, "riego.bajo-piura": 35.5}


@pytest.mark.parametrize("canal, lleva, cabe", [(b"C. MIGUEL CHECA", b"12.77", 30), ("C. DERIVACIÓN".encode(), b"60.00", 100), (b"CHECK(KM 29+900)", b"51.10", 100), (b"CURUMUY", b"39.42", 100), (b"CANAL NORTE", b"22.90", 40)])
def test_lo_que_cabe_en_cada_canal(canal, lleva, cabe):
    dia = date(2024, 3, 2)
    def con(cuanto):
        fila = next(f for f in INFORMES[dia].splitlines() if canal in f)
        assert lleva in fila
        return [s for s in a.informe(INFORMES[dia].replace(fila, fila.replace(lleva, str(cuanto).encode())), dia)[1] if s.startswith("riego.")]
    assert len(con(cabe)) == 6 and con(cabe + 1) == []


@pytest.mark.parametrize("antes, despues, falla, dice", [
    (b"", b"", FuenteCaida, "otro día"),
    ("\"RÍO QUIROZ\",\"PARAJE GRANDE\",m3/s".encode(), "\"RÍO QUIROZ\",\"PARAJE GRANDE\",l/s".encode(), FuenteCambio, "cambió la unidad de PARAJE GRANDE"),
])
def test_un_informe_de_otro_dia_o_con_otra_unidad_no_entra(antes, despues, falla, dice):
    cuerpo = INFORMES[MIERCOLES].replace(antes, despues) if antes else INFORMES[MIERCOLES]
    assert cuerpo != INFORMES[MIERCOLES] or not antes
    with pytest.raises(falla, match=dice):
        a.informe(cuerpo, MIERCOLES if antes else MARTES)


def test_una_cifra_que_no_puede_ser_es_un_hueco():
    cuerpo = INFORMES[MIERCOLES].replace(b"143.70", b"14370.0").replace(b"111.00,128.20,223.00", b"111.00,-128.20,223.00")
    dice = a.informe(cuerpo, MIERCOLES)[1]
    assert not {"embalse.poechos", "rio.quiroz"} & set(dice) and dice["rio-maximo.quiroz"][1] == 223.0


def test_las_series_de_piura_y_el_dia_en_que_se_supo():
    series = por_serie(a.piura(a.informe(c, d) for d, c in sorted(INFORMES.items()) if d.year == 2026))
    assert {d.day: f.valor for d, f in series["embalse.poechos"].items()} == {28: 68.4, 29: 121.5, 30: 143.7}
    assert {d.day: f.publicado.day for d, f in series["rio.piura-tambogrande"].items()} == {27: 29, 28: 30, 29: 31}, "el promedio del 27 salió en el informe del 28"
    assert {f.lugar for s in series.values() for f in s.values()} == {"20"}


def test_un_salto_de_un_dia_se_quita_de_la_represa_y_no_del_rio():
    """Un río sí sube y baja de un día para otro."""
    informes = [(d, {"embalse.poechos": (d, v), "rio.quiroz": (d, v)}) for d, v in dias(300.0, 301.0, 30.0, 302.0, 303.0).items()]
    series = por_serie(a.piura(informes))
    assert [f.valor for f in series["embalse.poechos"].values()] == [300, 301, 302, 303] and len(series["rio.quiroz"]) == 5


@pytest.mark.parametrize(("anio", "quedan"), [(2026, {5: 102.0, 6: 102.2, 7: 34.0, 8: 86.0, 9: 89.1}), (2022, {16: 216.9, 17: 219.9, 19: 220.5, 20: 219.9})])
def test_el_salto_que_el_operador_explica_se_queda_y_el_mal_escrito_no(anio, quedan):
    """El 7 de diciembre de 2026 Poechos bajó 68,2 hm³ y el informe dice 68,2. El 18 de febrero de 2022 dice 120,1, cien menos que la víspera, y que cambió 2,4."""
    series = por_serie(a.piura(a.informe(c, d) for d, c in sorted(POECHOS.items()) if d.year == anio))
    assert {d.day: f.valor for d, f in series["embalse.poechos"].items()} == quedan and a.CAMBIA not in series


def test_sin_el_renglon_del_cambio_el_informe_se_lee_y_el_salto_se_quita():
    sin = {d: b"".join(x for x in c.splitlines(True) if b"INCREMENTO VOL" not in x) for d, c in POECHOS.items() if d.year == 2026}
    series = por_serie(a.piura(a.informe(c, d) for d, c in sorted(sin.items())))
    assert sorted(d.day for d in series["embalse.poechos"]) == [5, 6, 8, 9]


@pytest.mark.parametrize(("cambia", "cuadra"), [(-50, True), (-49, True), (-48.9, False), (50, False)])
def test_cuadra_si_el_volumen_se_movio_lo_que_dice_el_operador(cambia, cuadra):
    dia = date(2026, 1, 2)
    assert (a.que_cuadran(dias(100.0, 50.0, 100.0), {dia: cambia}) == {dia}) is cuadra and a.que_cuadran(dias(100.0, None, 50.0), {date(2026, 1, 3): -50}) == set()


# --- La red -------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def red(monkeypatch):
    """Una red de mentira. ``responde``: dirección o filtro → respuesta; lo demás, 404 sin datos."""
    pedidos, responde = [], {}

    def atiende(r: httpx.Request) -> httpx.Response:
        que = json.loads(r.content)["filtro"] if r.method == "POST" else str(r.url).rsplit("/", 1)[1]
        pedidos.append(que)
        if isinstance(que, dict):
            return responde.get("autodema") or httpx.Response(200, json={"reporte": {"cabecera": [], "detalles": None}})
        return responde.get(que) or httpx.Response(404, text="No hay datos para la fecha solicitada.")
    monkeypatch.setattr(t.time, "sleep", lambda s: None)
    with httpx.Client(transport=httpx.MockTransport(atiende)) as cliente:
        yield cliente, pedidos, responde


def test_de_arequipa_se_vuelven_a_pedir_solo_los_trimestres_que_todavia_cambian(red, tmp_path, monkeypatch):
    cliente, pedidos, _ = red
    monkeypatch.setattr(t, "AREQUIPA_DESDE", date(2026, 1, 1))
    hoy = date(2026, 11, 14)
    assert t.baja_arequipa(cliente, tmp_path, hoy) == 8 and pedidos[-1] == {"fechadesde": "2026-10-01", "fechahasta": "2026-11-14", "cuenca": 2}
    pedidos.clear()
    assert t.baja_arequipa(cliente, tmp_path, hoy) == 4 and {p["fechadesde"] for p in pedidos} == {"2026-07-01", "2026-10-01"}, "el trimestre de julio cerró hace 45 días justos"
    assert t.baja_arequipa(cliente, tmp_path, hoy + UN_DIA) == 2


def test_de_piura_no_se_vuelve_a_pedir_lo_que_ya_esta_y_se_insiste_diez_dias_con_el_que_falta(red, tmp_path, monkeypatch):
    cliente, pedidos, responde = red
    monkeypatch.setattr(t, "PIURA_DESDE", LUNES)
    responde["2026-12-28"] = httpx.Response(200, content=INFORMES[LUNES])
    assert t.baja_piura(cliente, tmp_path, MIERCOLES) == 3 and sorted(x.name for x in tmp_path.iterdir()) == ["2026-12-28.csv", "2026-12-29.no", "2026-12-30.no"]
    pedidos.clear()
    t.baja_piura(cliente, tmp_path, date(2027, 1, 9))
    assert pedidos[:2] == ["2026-12-30", "2026-12-31"], "el 29 quedó a once días"
    responde["2026-12-30"] = httpx.Response(200, content=INFORMES[MIERCOLES])
    t.baja_piura(cliente, tmp_path, date(2027, 1, 9))
    assert (tmp_path / "2026-12-30.csv").read_bytes() == INFORMES[MIERCOLES]


def test_un_rechazo_no_se_insiste_y_un_tropiezo_del_servidor_si(red, tmp_path, monkeypatch):
    cliente, pedidos, responde = red
    monkeypatch.setattr(t, "PIURA_DESDE", MIERCOLES)
    for codigo, veces in ((403, 1), (502, 3)):
        responde["2026-12-30"] = httpx.Response(codigo, text="no")
        pedidos.clear()
        with pytest.raises(FuenteCaida) as e:
            t.baja_piura(cliente, tmp_path, MIERCOLES)
        assert f"HTTP {codigo}" in e.value.tecnico and len(pedidos) == veces and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("responde_, dice", [(httpx.Response(403, text="<html>no</html>"), "HTTP 403, 15 bytes"), (httpx.Response(200, json={"reporte": None}), "HTTP 200, 16 bytes")])
def test_si_la_autodema_rechaza_o_no_trae_reporte_no_se_guarda_nada(red, tmp_path, responde_, dice):
    cliente, pedidos, responde = red
    responde["autodema"] = responde_
    with pytest.raises(FuenteCaida) as e:
        t.baja_arequipa(cliente, tmp_path, date(2026, 11, 14))
    assert e.value.tecnico == dice and len(pedidos) == 1 and list(tmp_path.iterdir()) == []


def _crudos(carpeta):
    for sub in ("autodema", "pechp"):
        (carpeta / sub).mkdir(parents=True)
    for n, r in enumerate(REPORTES):
        (carpeta / "autodema" / f"{n}.json.gz").write_bytes(gzip.compress(json.dumps({"reporte": r}).encode()))
    for dia, cuerpo in INFORMES.items():
        (carpeta / "pechp" / f"{dia}.csv").write_bytes(cuerpo)
    return carpeta


def test_la_serie_se_rehace_entera_y_avisa_de_las_represas_atrasadas(tmp_path, capsys):
    crudos = _crudos(tmp_path / "crudos")
    (crudos / "pechp" / "2026-12-27.csv").write_bytes(INFORMES[LUNES])
    mal = t.rehace(crudos, tmp_path, date(2026, 12, 31))
    series = por_serie(lee(tmp_path / "agua.csv.gz"))
    assert len(mal) == 8 and mal[0] == "embalse.aguada-blanca llega al 2026-10-06" and "embalse.poechos" in series
    assert len([s for s in series if s.startswith("embalse.")]) == 9 and "2026-12-27: dio el informe de otro día" in capsys.readouterr().err


def test_si_una_fuente_rechaza_se_rehace_con_lo_guardado_y_termina_con_error(tmp_path, monkeypatch, capsys):
    def rechaza(*_):
        raise FuenteCaida("la AUTODEMA no dio su reporte", "HTTP 403, 9 bytes")
    monkeypatch.setattr(t, "baja_arequipa", rechaza)
    monkeypatch.setattr(t, "baja_piura", lambda *_: 0)
    assert t.main(["--crudos", str(_crudos(tmp_path / "crudos")), "--sale", str(tmp_path)]) == 1
    assert (tmp_path / "agua.csv.gz").exists() and "AUTODEMA: la AUTODEMA no dio su reporte. HTTP 403, 9 bytes" in capsys.readouterr().err
