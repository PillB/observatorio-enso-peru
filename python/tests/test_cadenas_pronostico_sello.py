"""El sello de cada lunes: qué guarda, cuándo se niega y que después no se pueda cambiar sin que se note. Datos sintéticos."""

from __future__ import annotations

import csv
import gzip
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("statsforecast")

from enso.cadenas import documento  # noqa: E402
from enso.cadenas import pronostico_banco as banco  # noqa: E402
from enso.cadenas import pronostico_consumo as consumo  # noqa: E402
from enso.cadenas import pronostico_cuestiones as cuestiones  # noqa: E402
from enso.cadenas import pronostico_publica as publica  # noqa: E402
from enso.cadenas import pronostico_repite as repite  # noqa: E402
from enso.cadenas import pronostico_sello as s  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven, Uso  # noqa: E402
from enso.cadenas.pronostico_firma import FIRMA  # noqa: E402
from enso.cadenas.pronostico_publica import examenes  # noqa: E402

LUNES, UN_DIA = date(2027, 1, 4), timedelta(days=1)
#: La una de la madrugada del lunes en Lima.
AHORA = datetime(2027, 1, 4, 6, tzinfo=timezone.utc)


def _camina(k: int, hasta: date) -> list[tuple]:
    """Un valor por día desde 2019, sin azar: el mismo en cualquier máquina."""
    dias = [date(2018, 12, 31) + n * UN_DIA for n in range((hasta - date(2018, 12, 31)).days + 1)]
    return list(zip(dias, np.exp(np.cumsum([0.03 * np.sin(k * n * n) for n in range(len(dias))]))))


def _archivo(ruta, filas) -> None:
    with gzip.open(ruta, "wt", encoding="utf-8", newline="") as f:
        csv.writer(f).writerows([["serie", "lugar", "fecha", "valor", "publicado"], *filas])


def _del_puesto(hasta: date) -> tuple[list, list]:
    """Lo que pide el precio en el puesto: los dos precios de los cinco, y una fila de los alimentos que solo enseñan."""
    puesto, mayor = [], []
    for k, (a, (suyo, del_mayor)) in enumerate(consumo.PARES.items(), start=1):
        dias = _camina(k, hasta) if a in consumo.PAREJAS else _camina(k, date(2018, 12, 31))
        puesto += [[f"precio-consumidor.{suyo}", "15", x, f"{1.5 + v:.5f}", x + UN_DIA] for x, v in dias if x.weekday() in (0, 2, 4)]
        mayor += [[f"precio-mayor.{del_mayor}", "lima-mayor", x, f"{v:.5f}", x + UN_DIA] for x, v in dias if x.weekday() < 6 and del_mayor not in documento.ALIMENTOS]
    return puesto, mayor


def _escribe(carpeta, hasta: date, menos: tuple[str, ...] = ()) -> None:
    """Precios de lunes a sábado y toneladas de todos los días, hasta ``hasta``. Los de ``menos`` dejan de informar dos semanas antes."""
    precio, ingreso = [], []
    for k, a in enumerate(documento.ALIMENTOS, start=1):
        suyos = _camina(k, hasta - 15 * UN_DIA if a in menos else hasta)
        precio += [[f"precio-mayor.{a}", "lima-mayor", x, f"{v:.5f}", x + UN_DIA] for x, v in suyos if x.weekday() < 6]
        ingreso += [[f"ingreso.{a}", "lima-mayor", x, f"{100 * v:.2f}", x + 2 * UN_DIA] for x, v in suyos]
    puesto, mayor = _del_puesto(hasta)
    _archivo(carpeta / "siea-precio-lima.csv.gz", [*precio, *mayor])
    _archivo(carpeta / "siea-ingreso.csv.gz", ingreso)
    _archivo(carpeta / "siea-precio-ciudad.csv.gz", puesto)


DEL_PUESTO = ("reciente+corrige", "junta+corrige", "brecha+corrige")


@pytest.fixture(scope="module", autouse=True)
def sin_los_lentos():
    """En el puesto, una junta sin árboles: aprenden otra vez en cada lunes y tardan minutos. Y los anchos, con menos lunes de antes.
    La lista de los que subirían va sin firma: con esta historia tan corta no hay con qué ver si todavía sirve, y se callaría con un aviso en cada sello."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(s.alza, "FIRMA", s.AQUI / "no-esta.json")
        m.setattr(banco, "PREVIO", date(2026, 6, 1))
        m.setattr(cuestiones, "DESDE", date(2026, 6, 1))
        m.setitem(s.REGLAS, "precio-consumidor", DEL_PUESTO)
        del_puesto = cuestiones.CUESTIONES["precio-consumidor"]
        m.setitem(cuestiones.CUESTIONES, "precio-consumidor", del_puesto._replace(medias={"junta": ("brecha", "lineal")}))
        yield


@pytest.fixture(scope="module")
def sellado(tmp_path_factory):
    d = tmp_path_factory.mktemp("siea")
    _escribe(d, date(2027, 1, 3))
    return d, s.sella(d, LUNES, AHORA, "abc123")


def test_guarda_lo_que_respondio_cada_regla_en_cada_alimento_publicada_o_no(sellado):
    sello = sellado[1]
    van = {(r["grupo"], r["regla"]): [] for r in sello["respuestas"]}
    for r in sello["respuestas"]:
        van[r["grupo"], r["regla"]].append(r["serie"].split(".")[1])
    del_mercado, del_puesto = list(documento.ALIMENTOS), list(consumo.PAREJAS)
    assert van == {**{("precio-mayor", regla): del_mercado for regla in ("ultimo-dia+corrige", "reciente+corrige", "ultimo-dia+salto")},
                   ("ingreso", "ultimo"): del_mercado, ("ingreso", "arima"): del_mercado,
                   **{("precio-consumidor", regla): del_puesto for regla in DEL_PUESTO}}
    assert sello["calla"] == {} and sello["tarde"] == 0


def test_van_a_la_pantalla_las_tres_preguntas_y_el_examen_de_la_que_lleva_modelo(sellado):
    pantalla = sellado[1]["pantalla"]["pronosticos"]
    assert sellado[1]["publicados"] == {p["nodo"]: p["modelo"] if p["publicable"] else None for p in pantalla}
    assert sorted(p["nodo"] for p in pantalla) == sorted(f"{g}-{a}" for g in ("precio", "abasto", "consumo") for a in documento.ALIMENTOS)
    assert sellado[1]["pantalla"]["examen"] == examenes(LUNES)


def _a_mano(k: int, semana: list[float]) -> float:
    viernes = [1.5 + v for d, v in _camina(k, date(2027, 1, 3)) if d.weekday() == 4][-5:]
    return np.abs(np.diff(np.log(viernes))).mean() / (np.log(semana[5] / semana[1]) / 2)


def test_cuanto_se_mueve_el_puesto_sale_de_sus_precios_y_no_de_lo_que_pronostica_el_modelo(sellado):
    """A mano: el cambio medio entre el último precio conocido de cada uno de los cinco lunes, sobre la mitad del rango de una semana que sale publicado."""
    sello = sellado[1]
    semanas = {r["serie"].split(".")[1]: r["semanas"][0] for r in sello["respuestas"] if r["regla"] == "junta+corrige"}
    suyos = [p for p in sello["pantalla"]["pronosticos"] if p["nodo"].startswith("consumo")]
    assert [p["movido"] for p in suyos] == [pytest.approx(_a_mano(k, semanas[a]), abs=0.011) for k, a in enumerate(consumo.PAREJAS, start=1)]
    assert {(p["clase"], p["modelo"]) for p in suyos} == {("modelo", "junta+corrige")}


def test_dos_corridas_con_los_mismos_datos_sellan_lo_mismo(sellado):
    otra = s.sella(sellado[0], LUNES, AHORA, "abc123")
    assert otra == sellado[1]


def test_dice_de_que_dia_y_de_que_precio_parte(sellado):
    sello = sellado[1]
    dia, sabado = _camina(1, date(2027, 1, 2))[-1]
    papa = sello["respuestas"][0]
    dias = [[str(d), pytest.approx(v, rel=1e-4)] for d, v in _camina(1, date(2027, 1, 2)) if d.weekday() < 6][-10:]
    assert papa["parteDe"] == {"fecha": str(dia), "valor": pytest.approx(sabado, rel=1e-4), "ultimos": dias}
    assert papa["semanas"][0][3] == papa["parteDe"]["valor"] and papa["niveles"][3] == 0.5


def test_dice_de_que_lunes_es_cuando_se_hizo_y_con_que_codigo(sellado):
    assert [sellado[1][k] for k in ("lunes", "hecho", "commit")] == ["2027-01-04", "2027-01-04T06:00:00Z", "abc123"]


NODOS = {"precio-mayor": "precio", "ingreso": "abasto", "precio-consumidor": "consumo"}


def _nodo(r: dict) -> str:
    grupo, alimento = r["serie"].split(".")
    return f"{NODOS[grupo]}-{alimento}"


def test_cada_respuesta_de_un_precio_dice_cuanto_se_mueve_igual_que_la_pantalla(sellado):
    """Por encima del freno nadie vio ese pronóstico, y la firma que se renueva sola no lo cuenta. Lo mismo si saltó en los últimos días."""
    de_la_pantalla = {(p["nodo"], p.get("movido"), p.get("salto")) for p in sellado[1]["pantalla"]["pronosticos"]}
    dicen = {(_nodo(r), r.get("movido"), r.get("salto")) for r in sellado[1]["respuestas"]}
    assert dicen == de_la_pantalla and len(dicen) == 15
    assert [nodo for nodo, *cuanto in dicen if None in cuanto and not nodo.startswith("abasto")] == []


def test_cada_respuesta_trae_cuatro_semanas_con_sus_siete_niveles_en_orden(sellado):
    for r in sellado[1]["respuestas"]:
        assert [len(x) for x in r["semanas"]] == [7] * 4 and r["semanas"] == [sorted(x) for x in r["semanas"]]


def test_lo_sellado_de_la_regla_publicada_es_lo_que_sale_en_la_pantalla(sellado):
    sello = sellado[1]
    suyo = {(r["regla"], r["serie"].split(".")[1]): r["semanas"] for r in sello["respuestas"] if r["grupo"] == "precio-mayor"}
    for p in (p for p in sello["pantalla"]["pronosticos"] if p["nodo"].startswith("precio")):
        assert [x["p90"] for x in p["semanas"]] == pytest.approx([x[5] for x in suyo[p["modelo"], p["nodo"].split("-")[1]]], abs=0.0051)


def test_un_sello_tocado_se_nota(sellado):
    sello = sellado[1]
    assert s.intacto(json.loads(json.dumps(sello)))
    otro = json.loads(json.dumps(sello))
    otro["respuestas"][3]["semanas"][0][0] += 0.01
    assert not s.intacto(otro) and not s.intacto({k: v for k, v in sello.items() if k != "huella"})


def test_la_huella_de_los_datos_no_depende_de_como_se_comprimio(sellado, tmp_path):
    carpeta, sello = sellado
    dice = gzip.decompress((carpeta / "siea-ingreso.csv.gz").read_bytes())
    (tmp_path / "igual.gz").write_bytes(gzip.compress(dice, compresslevel=1, mtime=5))
    (tmp_path / "otro.gz").write_bytes(gzip.compress(dice.replace(b"100", b"101", 1)))
    assert s._de_datos(tmp_path / "igual.gz") == sello["datos"]["siea-ingreso.csv.gz"] != s._de_datos(tmp_path / "otro.gz")


@pytest.mark.parametrize("ahora, hasta, menos, motivo", [
    (AHORA - timedelta(hours=2), date(2027, 1, 3), (), "en Lima es 2027-01-03 y el 2027-01-04 solo se sella ese lunes o el martes"),  # en Londres ya es lunes
    (AHORA + timedelta(hours=47), date(2027, 1, 3), (), "en Lima es 2027-01-06"),
    (AHORA, date(2027, 1, 4), (), "los datos ya traen el 2027-01-04"),
    (AHORA, date(2026, 12, 19), (), "ninguna pregunta puede responder.*precio-mayor.papa es del 2026-12-19: la fuente viene atrasada"),
])
def test_se_niega_y_dice_por_que(tmp_path, ahora, hasta, menos, motivo):
    _escribe(tmp_path, hasta, menos)
    with pytest.raises(DatosNoSirven, match=motivo):
        s.sella(tmp_path, LUNES, ahora, "abc123")


def test_el_lunes_y_el_martes_valen_y_el_sello_dice_cuanto_tarde_fue():
    """De la primera hora del lunes en Lima a la última del martes."""
    assert [s.a_tiempo(LUNES, AHORA + timedelta(hours=h)) for h in (-1, 22.9, 23, 46.9)] == [0, 0, 1, 1]


#: Las seis de la tarde del lunes en Lima: se deja de esperar por la que falta.
YA_NO_ESPERA = datetime(2027, 1, 4, 23, tzinfo=timezone.utc)


def _sin_lightgbm(t, grupo, *_, **__):
    raise ImportError("falta lightgbm")


@pytest.mark.parametrize("quita, motivo", [("siea-precio-ciudad.csv.gz", "FileNotFoundError"), (None, "ImportError: falta lightgbm")])
def test_si_una_no_puede_se_espera_hasta_la_tarde_y_despues_se_sellan_las_otras(sellado, tmp_path, monkeypatch, quita, motivo):
    for ruta in (x for x in sellado[0].iterdir() if x.name != quita):
        (tmp_path / ruta.name).write_bytes(ruta.read_bytes())
    de_verdad = s.corridas
    monkeypatch.setattr(s, "corridas", lambda t, grupo, *a, **k: (_sin_lightgbm if grupo == "precio-consumidor" and not quita else de_verdad)(t, grupo, *a, **k))
    with pytest.raises(DatosNoSirven, match=f"precio-consumidor no puede responder. {motivo}"):
        s.sella(tmp_path, LUNES, YA_NO_ESPERA - timedelta(minutes=1), "abc123")
    sello = s.sella(tmp_path, LUNES, YA_NO_ESPERA, "abc123")
    assert sello["calla"].keys() == {"precio-consumidor"} and motivo in sello["calla"]["precio-consumidor"]
    assert sello["pantalla"]["pronosticos"] == sellado[1]["pantalla"]["pronosticos"][:10]


def test_si_ninguna_puede_no_hay_sello_ni_de_tarde(tmp_path):
    with pytest.raises(DatosNoSirven, match="ninguna pregunta puede responder"):
        s.sella(tmp_path, LUNES, YA_NO_ESPERA, "abc123")


def test_si_se_niega_termina_con_cuatro_y_no_deja_nada(sellado, tmp_path, monkeypatch, capsys):
    (tmp_path / "siea-precio-lima.csv.gz").write_bytes((sellado[0] / "siea-precio-lima.csv.gz").read_bytes())
    monkeypatch.setattr(s, "codigo", lambda: "abc123")
    monkeypatch.setattr(s, "a_tiempo", lambda *_: 0)
    monkeypatch.setattr(s, "espera", lambda *_: True)
    assert s.main([str(tmp_path), str(tmp_path / "sellos"), str(tmp_path / "salida.json"), "2027-01-04"]) == s.SE_NIEGA == 4
    assert "siea-ingreso.csv.gz" in capsys.readouterr().out and not (tmp_path / "sellos").exists() and not (tmp_path / "salida.json").exists()


def _calla(vista, p):
    raise ValueError("faltan semanas")


def test_una_regla_que_no_respondio_no_sale_con_el_pronostico_de_su_rival(sellado, monkeypatch):
    """Al poner notas, donde una calla va la del rival. En la pantalla no: sería firmar con un nombre lo que dijo otro."""
    de_verdad = cuestiones.CUESTIONES["precio-mayor"]
    monkeypatch.setitem(cuestiones.CUESTIONES, "precio-mayor", de_verdad._replace(modelos={**de_verdad.modelos, "reciente": _calla}))
    with pytest.raises(DatosNoSirven, match="precio-mayor, 2027-01-04: ValueError: faltan semanas"):
        cuestiones.corridas(s.tabla(sellado[0], "precio-mayor", Uso.PUBLICAR), "precio-mayor", LUNES, ["reciente"])


def test_una_regla_que_no_va_a_la_pantalla_y_calla_no_detiene_el_sello(sellado, monkeypatch):
    """El puesto publica ``junta``. Si calla ``reciente``, falta en el sello, con su motivo, y lo demás no cambia en nada."""
    del_puesto = cuestiones.CUESTIONES["precio-consumidor"]
    monkeypatch.setitem(cuestiones.CUESTIONES, "precio-consumidor", del_puesto._replace(modelos={**del_puesto.modelos, "reciente": _calla}))
    sello, callada = s.sella(sellado[0], LUNES, AHORA, "abc123"), ("precio-consumidor", "reciente+corrige")
    assert sello["calla"] == {"precio-consumidor:reciente+corrige": "ValueError: faltan semanas"} and sello["pantalla"] == sellado[1]["pantalla"]
    assert sello["respuestas"] == [r for r in sellado[1]["respuestas"] if (r["grupo"], r["regla"]) != callada]


def test_lo_que_dice_el_otro_sello_no_se_corre_ni_se_pone_en_la_pantalla_y_lo_demas_no_cambia(sellado, tmp_path, monkeypatch):
    """El modelo de toneladas pide una biblioteca grande: la ronda sigue sellando las simples, a las que se le compara, y las otras preguntas salen igual."""
    acierto = json.loads(publica.ACIERTO.read_text(encoding="utf-8"))
    (tmp_path / "acierto.json").write_text(json.dumps({**acierto, "ingreso": {**acierto["ingreso"], "modelo": "chronos-2-synth-P+propio", "clase": "modelo"}}), encoding="utf-8")
    monkeypatch.setattr(publica, "ACIERTO", tmp_path / "acierto.json")
    sello = s.sella(sellado[0], LUNES, AHORA, "abc123")
    assert sello["calla"] == {} and sello["respuestas"] == sellado[1]["respuestas"]
    assert sello["pantalla"]["pronosticos"] == [p for p in sellado[1]["pantalla"]["pronosticos"] if not p["nodo"].startswith("abasto")]


# --- Con qué firma ---------------------------------------------------------------------------------------------------------

def _bajada(tmp_path):
    base = json.loads(FIRMA.read_text(encoding="utf-8"))["precio-consumidor"]
    (tmp_path / "firma.json").write_text(json.dumps({"precio-consumidor": {**base, **base["simple"], "viva": {"es": "bajada"}}}), encoding="utf-8")
    return tmp_path / "firma.json"


def test_con_el_modelo_bajado_se_publica_la_simple_y_se_sella_lo_mismo(sellado, tmp_path):
    """Lo sellado no cambia, salvo cuánto se mueve cada uno: se mide con el rango de la regla firmada."""
    otro, de_antes = s.sella(sellado[0], LUNES, AHORA, "abc123", _bajada(tmp_path)), sellado[1]
    assert {v for k, v in otro["publicados"].items() if k.startswith("consumo") and v} == {"reciente+corrige"} and otro["pantalla"]["examen"]["consumo"] is None
    assert [r["semanas"] for r in otro["respuestas"]] == [r["semanas"] for r in de_antes["respuestas"]]
    assert otro["pantalla"]["pronosticos"][:10] == de_antes["pantalla"]["pronosticos"][:10]


def test_con_las_firmas_rotas_se_espera_y_despues_se_sella_sin_publicar(sellado, tmp_path):
    (tmp_path / "firma.json").write_text("{", encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="firma.json no se puede leer"):
        s.sella(sellado[0], LUNES, YA_NO_ESPERA - timedelta(minutes=1), "abc123", tmp_path / "firma.json")
    sello = s.sella(sellado[0], LUNES, YA_NO_ESPERA, "abc123", tmp_path / "firma.json")
    assert sello["calla"].keys() == {"firma"} and not any(sello["publicados"].values()) and not any(sello["pantalla"]["examen"].values())
    assert [r["semanas"] for r in sello["respuestas"]] == [r["semanas"] for r in sellado[1]["respuestas"]]


# --- Cuando una fuente calla ------------------------------------------------------------------------------------------------

def _sin_alza(pronosticos):
    return [{k: v for k, v in p.items() if k != "alza"} for p in pronosticos]


@pytest.fixture
def con_alzas(sellado, tmp_path, monkeypatch):
    """Sella el mismo lunes con la firma de las alzas. ``apagada``: por qué dejó de servir, o vacío."""
    (tmp_path / "f.json").write_text(json.dumps({"firma": "quien valida", "acierto": {"lunes": 150, "casos": 90, "paso": 44, "usual": 17}}), encoding="utf-8")
    monkeypatch.setattr(s.alza, "FIRMA", tmp_path / "f.json")

    def con(apagada):
        monkeypatch.setattr(s.alza, "ya_no_sirve", lambda a: apagada)
        return s.sella(sellado[0], LUNES, AHORA, "abc123")
    return con


def test_con_la_firma_de_las_alzas_el_sello_las_lleva_y_sin_ella_no(sellado, con_alzas):
    """Solo cambian los del puesto que se publican: ganan ``alza`` y nada más."""
    de_antes, ahora = (x["pantalla"]["pronosticos"] for x in (sellado[1], con_alzas("")))
    les_toca = {p["nodo"] for p in de_antes if p["nodo"].startswith("consumo") and p["publicable"] and not p.get("rangoAncho")}
    assert {p["nodo"] for p in ahora if "alza" in p} == les_toca != set()
    assert _sin_alza(ahora) == de_antes == _sin_alza(de_antes)


def test_se_nombra_con_la_probabilidad_que_ya_iba(con_alzas):
    llevan = [p for p in con_alzas("")["pantalla"]["pronosticos"] if "alza" in p]
    assert [p["alza"]["destaca"] for p in llevan] == [p["semanas"][0]["pasa"]["5"] >= p["alza"]["usual"] + 0.1 - 1e-9 for p in llevan] and {p["alza"]["vale"] for p in llevan} == {"2027-01-12"}


def test_si_la_lista_dejo_de_servir_el_sello_dice_por_que_y_los_pronosticos_salen_igual(sellado, con_alzas):
    sin, apagada = sellado[1], con_alzas("ya no alcanza")
    assert apagada["pantalla"] == sin["pantalla"] and apagada["calla"] == {**sin["calla"], "alza": "ya no alcanza"}


def test_lo_que_sigue_del_lunes_pasado_va_sin_su_probabilidad_de_subir(sellado):
    """Hablaba de la semana que ya terminó."""
    _, sello = sellado
    p = next(p for p in sello["pantalla"]["pronosticos"] if p["nodo"].startswith("consumo") and p["publicable"])
    antes = {**sello, "pantalla": {**sello["pantalla"], "pronosticos": [{**p, "alza": {"vale": "2027-01-12"}}]}}
    assert s.los_de_antes(antes, [f"precio-consumidor.{p['nodo'].split('-')[1]}"], LUNES + 7 * UN_DIA, None) == [p]


@pytest.fixture(scope="module")
def sin_tomate(sellado, tmp_path_factory):
    """El mayorista del tomate deja de informar el 19 de diciembre. Las toneladas, no."""
    d = tmp_path_factory.mktemp("sin-tomate")
    _escribe(d, date(2027, 1, 3), ("tomate",))
    (d / "siea-ingreso.csv.gz").write_bytes((sellado[0] / "siea-ingreso.csv.gz").read_bytes())
    return d, s.sella(d, LUNES, AHORA, "abc123")


def _respuestas(sello: dict) -> dict:
    return {(r["serie"], r["regla"]): np.array(r["semanas"]) for r in sello["respuestas"]}


def _cuanto_cambia(uno: dict, otro: dict, grupo: str) -> np.ndarray:
    """(respuesta, semana, nivel), en partes, de lo que está en los dos."""
    a, b = _respuestas(uno), _respuestas(otro)
    return np.abs(np.array([b[k] / a[k] for k in b if k[0].startswith(grupo)]) - 1)


def test_un_alimento_atrasado_no_se_lleva_a_los_otros_cuatro(sellado, sin_tomate):
    """Calla el tomate en el mayorista y, con él, en el puesto, que lo mira. Repetido, calla lo mismo."""
    carpeta, sello = sin_tomate
    assert sello["calla"] == dict.fromkeys(("precio-mayor.tomate", "precio-consumidor.tomate"), "lo último que se sabe de precio-mayor.tomate es del 2026-12-19: la fuente viene atrasada")
    salen = {p["nodo"] for p in sello["pantalla"]["pronosticos"]}
    assert {p["nodo"] for p in sellado[1]["pantalla"]["pronosticos"]} - salen == {"precio-tomate", "consumo-tomate"} and len(salen) == 13
    (dice,) = repite.repite(carpeta, [LUNES], procesos=1)
    assert dice["calla"] == sello["calla"] and dice["pantalla"] == sello["pantalla"] and dice["respuestas"] == sello["respuestas"]


def test_a_los_otros_cuatro_solo_les_cambia_lo_que_se_aprende_de_los_cinco_juntos(sellado, sin_tomate):
    """Las toneladas salen iguales. En el mayorista, el centro es el mismo y el ancho, que corrigen los cinco con sus aciertos, cambia apenas. En el puesto el
    modelo aprende de los cinco: cambia, y poco."""
    assert {k[0] for k in _respuestas(sellado[1]).keys() - _respuestas(sin_tomate[1]).keys()} == {"precio-mayor.tomate", "precio-consumidor.tomate"}
    toneladas, mayor, puesto = (_cuanto_cambia(sellado[1], sin_tomate[1], grupo) for grupo in ("ingreso", "precio-mayor", "precio-consumidor"))
    assert toneladas.max() == 0 and mayor[..., 3].max() == 0
    assert 0 < mayor.max() < 0.05 and 0 < puesto.max() < 0.05


def test_del_alimento_atrasado_sigue_lo_que_se_dijo_el_lunes_anterior(sellado):
    assert _quedan(_del_lunes_pasado(sellado[1]), faltan=("precio-consumidor.tomate", "precio-consumidor:reciente+corrige")) == ["consumo-tomate"]


def _del_lunes_pasado(sello: dict, **cambia) -> dict:
    """El mismo sello, como si fuera del 28 de diciembre."""
    pronosticos = [{**p, "corte": "2026-12-27", "motivo": "el de antes"} for p in sello["pantalla"]["pronosticos"]]
    return {"lunes": "2026-12-28", "pantalla": {"pronosticos": pronosticos, "examen": sello["pantalla"]["examen"], **cambia}}


def test_en_la_pausa_de_enero_el_puesto_calla_y_sigue_lo_que_se_dijo_el_lunes_anterior(sellado, tmp_path):
    """En enero de 2023, 2025 y 2026 casi no hubo precios de los puestos hasta la tercera semana. Los otros dos salen a su hora."""
    _escribe(tmp_path, date(2027, 1, 3))
    _archivo(tmp_path / "siea-precio-ciudad.csv.gz", _del_puesto(date(2026, 12, 27))[0])
    sello, antes = s.sella(tmp_path, LUNES, AHORA, "abc123", anterior=_del_lunes_pasado(sellado[1])), sellado[1]["pantalla"]["pronosticos"]
    assert sello["calla"].keys() == {"precio-consumidor"} and "es del 2026-12-25" in sello["calla"]["precio-consumidor"]
    hoy, siguen = sello["pantalla"]["pronosticos"][:10], sello["pantalla"]["pronosticos"][10:]
    assert hoy == antes[:10] and siguen == [{**p, "corte": "2026-12-27", "motivo": "el de antes"} for p in antes[10:]]
    assert len(sello["publicados"]) == 10 and not [r for r in sello["respuestas"] if r["grupo"] == "precio-consumidor"]


def _quedan(anterior, faltan=("precio-consumidor",), lunes=LUNES, **firma) -> list[str]:
    firmas = s.firmas_de(None, lunes)
    firmas["precio-consumidor"] = {**firmas["precio-consumidor"], **firma}
    return [p["nodo"] for p in s.los_de_antes(anterior, faltan, lunes, firmas)]


def test_lo_del_lunes_pasado_sigue_solo_si_hoy_calla_y_vale_la_misma_firma(sellado):
    antes, simple = _del_lunes_pasado(sellado[1]), json.loads(FIRMA.read_text(encoding="utf-8"))["precio-consumidor"]["simple"]
    los_cinco = [f"consumo-{a}" for a in consumo.PAREJAS]
    assert _quedan(antes) == los_cinco and _quedan(antes, sinFirma={"limon": "contuvo 40"}) == [x for x in los_cinco if x != "consumo-limon"]
    assert _quedan(antes, faltan=()) == _quedan(None) == _quedan(antes, lunes=LUNES + 7 * UN_DIA) == []
    for firma in ({"firma": None}, {"vence": str(LUNES)}, {"examen": {"modelo": "otro"}}, {**simple, "viva": {"es": "bajada"}}):
        assert _quedan(antes, **firma) == []


def test_lo_que_iba_con_el_rango_ancho_no_sigue_si_ese_rango_se_retiro(sellado):
    antes = _del_lunes_pasado(sellado[1])
    papa = next(p for p in antes["pantalla"]["pronosticos"] if p["nodo"] == "precio-papa")
    papa["modelo"] = "reciente+corrige"
    firmas = s.firmas_de(None, LUNES)
    assert papa in s.los_de_antes(antes, ["precio-mayor"], LUNES, firmas)
    firmas["precio-mayor"] = {**firmas["precio-mayor"], "movidas": None}
    quedan = s.los_de_antes(antes, ["precio-mayor"], LUNES, firmas)
    assert papa not in quedan and len(quedan) == 4


def test_del_lunes_pasado_se_lee_su_sello_y_uno_roto_no_detiene_el_de_hoy(tmp_path, monkeypatch, orden, sellado):
    llegan = []
    monkeypatch.setattr(s, "sella", lambda *a: llegan.append(a[-1]) or sellado[1])
    ruta = tmp_path / "sellos" / "2026-12-28.json"
    ruta.parent.mkdir()
    for dice in (json.dumps(sellado[1]), "{"):
        ruta.write_text(dice, encoding="utf-8")
        assert s.main(orden) == s.SELLADO
        (tmp_path / "sellos" / "2027-01-04.json").unlink()
    assert llegan == [sellado[1], None]


@pytest.fixture
def orden(tmp_path, monkeypatch, sellado) -> list[str]:
    monkeypatch.setattr(s, "codigo", lambda: "abc123")
    monkeypatch.setattr(s, "sella", lambda *_: sellado[1])
    return [str(tmp_path), str(tmp_path / "sellos"), str(tmp_path / "salida.json"), "2027-01-04"]


def test_correrlo_otra_vez_no_cambia_el_sello_y_vuelve_a_dar_la_pantalla(tmp_path, monkeypatch, capsys, orden):
    assert s.main(orden) == s.SELLADO == 0
    ruta, salida = tmp_path / "sellos" / "2027-01-04.json", tmp_path / "salida.json"
    primero, pantalla = ruta.read_bytes(), salida.read_bytes()
    salida.unlink()
    monkeypatch.setattr(s, "sella", lambda *_: pytest.fail("ya estaba sellado"))
    assert s.main(orden) == s.YA_SELLADO == 3
    assert (ruta.read_bytes(), salida.read_bytes()) == (primero, pantalla) and len(json.loads(pantalla)["pronosticos"]) == 15
    assert "ya estaba sellado" in capsys.readouterr().out


def test_la_ronda_deja_el_sello_y_la_parte_en_la_rama(tmp_path, monkeypatch, orden):
    """Como la llama ``ronda.py``: (datos, rama, lunes). Sin poder, el motivo y ningún archivo."""
    s.en_la_rama(tmp_path, tmp_path / "rama", LUNES)
    sello, parte = (json.loads((tmp_path / "rama" / x).read_text(encoding="utf-8")) for x in ("sellos/2027-01-04.json", "partes/pronosticos.json"))
    assert parte == sello["pantalla"] and s.intacto(sello)
    monkeypatch.undo()
    monkeypatch.setattr(s, "codigo", lambda: "abc123")
    with pytest.raises(DatosNoSirven, match="solo se sella ese lunes o el martes"):
        s.en_la_rama(tmp_path, tmp_path / "otra", LUNES - 7 * UN_DIA)
    assert not (tmp_path / "otra").exists()


def test_la_ronda_y_la_orden_usan_la_firma_de_la_rama(tmp_path, monkeypatch, orden, sellado):
    usa = []
    monkeypatch.setattr(s, "sella", lambda *a: usa.append(a[-2]) or sellado[1])
    s.en_la_rama(tmp_path, tmp_path / "rama", LUNES)
    assert s.main(orden) == s.main([*orden[:1], str(tmp_path / "otros"), *orden[2:], "firma.json"]) == 0
    assert usa == [tmp_path / "rama" / "firma.json", None, Path("firma.json")]


@pytest.mark.parametrize("cambia", [lambda x: x.replace('"tarde": 0', '"tarde": 1'), lambda x: x[:200]], ids=["cambiado", "a medias"])
def test_con_un_sello_que_alguien_toco_se_niega(tmp_path, capsys, orden, cambia):
    s.main(orden)
    ruta = tmp_path / "sellos" / "2027-01-04.json"
    ruta.write_text(tocado := cambia(ruta.read_text(encoding="utf-8")), encoding="utf-8")
    assert s.main(orden) == s.SE_NIEGA and ruta.read_text(encoding="utf-8") == tocado
    assert "su huella no corresponde" in capsys.readouterr().out


def test_con_el_codigo_cambiado_no_sella(tmp_path, monkeypatch):
    import subprocess
    def git(*orden):
        subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", *orden], cwd=tmp_path, check=True, capture_output=True)
    git("init")
    (tmp_path / "regla.py").write_text("PASO = 0.10", encoding="utf-8")
    git("add", "."), git("-c", "commit.gpgsign=false", "commit", "-m", "x")
    monkeypatch.setattr(s, "AQUI", tmp_path)
    assert len(s.codigo()) == 40
    (tmp_path / "regla.py").write_text("PASO = 0.11", encoding="utf-8")
    with pytest.raises(DatosNoSirven, match="cambios sin guardar en el código: .*regla.py"):
        s.codigo()


# --- Repetir un lunes ------------------------------------------------------------------------------------------------------

def test_el_lunes_repetido_dice_lo_mismo_que_su_sello(sellado):
    (dice,) = repite.repite(sellado[0], [LUNES], procesos=1)
    assert dice["respuestas"] == sellado[1]["respuestas"] and dice["pantalla"] == sellado[1]["pantalla"]


def test_repetir_un_tramo_es_igual_que_repetir_cada_lunes_y_no_mira_lo_que_vino_despues(sellado, tmp_path):
    """El de tres semanas antes, sacado del tramo con todos los datos y solo, con los datos cortados ese domingo."""
    antes = LUNES - 21 * UN_DIA
    _escribe(tmp_path, antes - UN_DIA)
    del_tramo, *_, ultimo = repite.repite(sellado[0], [antes + 7 * n * UN_DIA for n in range(4)], procesos=1)
    (solo,) = repite.repite(tmp_path, [antes], procesos=1)
    assert del_tramo == solo and ultimo["respuestas"] == sellado[1]["respuestas"]


def test_un_lunes_con_la_fuente_atrasada_dice_que_se_habria_negado_y_los_demas_salen(tmp_path, capsys):
    """Todo deja de informar el 19 de diciembre: el 21 todavía se puede y el 28 no."""
    _escribe(tmp_path, date(2026, 12, 19))
    assert repite.main([str(tmp_path), str(tmp_path / "sale"), "2026-12-21", "2026-12-28"]) == 4
    bien, mal = (json.loads((tmp_path / "sale" / f"repite-2026-12-{d}.json").read_text(encoding="utf-8")) for d in (21, 28))
    assert bien["calla"] == {} and len(bien["pantalla"]["pronosticos"]) == 15 and "respuestas" not in mal
    assert "papa es del 2026-12-19: la fuente viene atrasada" in mal["motivo"] and "en 1 se habría negado" in capsys.readouterr().out
    assert repite.main([str(tmp_path), str(tmp_path / "sale"), "2026-12-22"]) == 2
