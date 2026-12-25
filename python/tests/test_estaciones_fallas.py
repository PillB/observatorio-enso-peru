"""Lo que el control de pluviómetros hace cuando algo falla: el satélite, el servidor, un valor imposible o un nombre raro.

Cada prueba repite una falla que la primera revisión del control encontró. Lo esperado se cuenta aparte, sobre los datos
crudos, o es la falla que la prueba misma provoca.
"""

from __future__ import annotations

import gzip
import json
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("h5py")
import estaciones_base as B  # noqa: E402
import httpx  # noqa: E402
from estaciones_base import corrida  # noqa: E402, F401
from jsonschema import Draft202012Validator  # noqa: E402

from enso.estaciones import archivo, lluvia, modelo, revisa, salida, satelite, veredicto  # noqa: E402

DOCS = Path(__file__).resolve().parents[2] / "docs/estaciones"
MODELO = json.loads(revisa.MODELO.read_text(encoding="utf-8"))
DIAS = [date(2026, 11, 1) + timedelta(days=k) for k in range(40)]


def _estados(doc: dict) -> dict[tuple, str]:
    return {(e["codigo"], e["nombre"], e["lat"], e["lon"]): e["estado"] for e in doc["estaciones"]}


def _con_estado(doc: dict, estado: str) -> set[tuple]:
    return {k for k, e in _estados(doc).items() if e == estado}


def _codigos(doc: dict) -> list[str]:
    return [a.split(":")[0] for a in doc["avisos"]]


# --- El satélite falla ---------------------------------------------------------------------------------------------------

def _con_satelite_fijo(carpeta: Path, dias: list[date], mm: float) -> dict:
    for d in dias:
        satelite.guarda(carpeta, d, np.full(satelite.PERU.forma, mm))
    return revisa.documento(carpeta, B.ULTIMO, B.AHORA, [], [])


def test_un_satelite_en_cero_cinco_dias_no_hace_callar_a_nadie(tmp_path, corrida):
    """Antes, esos días se borraban enteros: quien solo había marcado lluvia en ellos parecía llevar semanas en cero."""
    dias = [B.ULTIMO - timedelta(days=k) for k in range(5)]
    doc = _con_satelite_fijo(shutil.copytree(corrida[0], tmp_path / "a"), dias, 0.0)
    assert _con_estado(corrida[1], "mide_lluvia") <= _con_estado(doc, "mide_lluvia")
    assert _con_estado(doc, "cero_dudoso") <= _con_estado(corrida[1], "cero_dudoso")
    dichos = [a[24:34] for a in (*doc["avisos"], *doc["notas"]) if a.startswith("dia_contra_satelite")]
    assert dichos == ["2026-12-22", "2026-12-23", "2026-12-19", "2026-12-20"]     # el 21, más seco, no basta para saberlo
    assert "dia_contra_satelite" not in str(corrida[1]["avisos"] + corrida[1]["notas"])


def test_un_dia_malo_tampoco_vale_contra_la_gemela():
    """Dos días con la gemela mojada: con los dos válidos hay duda; con uno de ellos malo, no."""
    mm = np.zeros((2, 10))
    mm[1, 4:6] = 5.0
    p, juntos, s = np.full((2, 10), 0.3), np.zeros((2, 2)), np.full((2, 10), veredicto.S_OBSERVACION)
    assert veredicto.juzga(mm, p, s, juntos, DIAS[:10])[0].estado == "cero_dudoso"
    p[:, 5] = np.nan
    caso = veredicto.juzga(mm, p, s, juntos, DIAS[:10])[0]
    assert (caso.estado, caso.dias_gemela) == ("en_observacion", [4])


def test_el_texto_no_dice_que_la_lluvia_era_probable_cuando_solo_lo_dice_la_gemela():
    mm = np.zeros((2, 10))
    mm[1, 4:7] = 5.0
    caso = veredicto.juzga(mm, np.full((2, 10), 0.3), np.full((2, 10), 9.0), np.zeros((2, 2)), DIAS[:10])[0]
    texto = veredicto.explica(caso, [], DIAS[0])
    assert "En 3 días de ese tiempo, el otro aparato del mismo sitio sí midió lluvia." in texto and "probable" not in texto


def test_un_dia_malo_viejo_queda_como_nota_y_no_avisa_cuatro_meses(tmp_path, corrida):
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    satelite.guarda(carpeta, B.ULTIMO - timedelta(days=revisa.ATRASO_DIAS), np.zeros(satelite.PERU.forma))
    avisos: list[str] = []
    notas: list[str] = []
    revisa.documento(carpeta, B.ULTIMO, B.AHORA, avisos, notas)
    assert [n[:35] for n in notas] == ["dia_contra_satelite: el 2026-12-20 "] and avisos == []


def test_un_dia_seco_en_casi_todo_el_pais_no_es_un_dia_malo():
    """En la estación seca el satélite da lluvia probable en pocos sitios. Con el corte viejo, esos días se apartaban."""
    n = 400
    sat = {"s1": np.zeros((n, 2)), "s3": np.zeros((n, 2))}
    for x in sat.values():
        x[:15, 0], x[:60, 1] = np.log1p(12.0), np.log1p(12.0)       # llueve en 15 sitios un día y en 60 el otro
    mm = np.zeros((n, 2))                                            # y ninguna estación lo registra
    avisos: list[str] = []
    malos = revisa.dias_malos(mm, sat, MODELO, DIAS[-2:], avisos, [])
    assert malos.tolist() == [False, True]


def test_un_dia_en_que_el_satelite_ve_lluvia_donde_no_la_hay_tampoco_cuenta():
    """Llueve claro en 60 sitios según el satélite y ninguno lo registra; sí lo registran otros 60. En total cuadra."""
    s = np.zeros((400, 1))
    s[:60] = np.log1p(12.0)
    mm = np.zeros((400, 1))
    mm[60:120] = 5.0
    avisos: list[str] = []
    assert revisa.dias_malos(mm, {"s1": s, "s3": s}, MODELO, DIAS[-1:], avisos, []).tolist() == [True]
    assert "registraron lluvia 0 estaciones" in avisos[0]


def test_un_satelite_en_cero_toda_la_quincena_se_dice(tmp_path, corrida):
    dias = [B.ULTIMO - timedelta(days=k) for k in range(15)]
    doc = _con_satelite_fijo(shutil.copytree(corrida[0], tmp_path / "a"), dias, 0.0)
    assert "red_contra_satelite" in _codigos(doc) and "red_contra_satelite" not in _codigos(corrida[1])


def test_si_ningun_dia_sirve_el_documento_sale_lo_dice_y_es_json(tmp_path, corrida):
    """El satélite ve 30 mm en todo el país cada día y ninguna estación registra nada: o uno o los otros mienten."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    p = carpeta / "lluvia" / "2026-12.csv"
    archivo._escribe(p, archivo.CAMPOS_LLUVIA, [(f["dia"], f["clave"], "0") for f in archivo._lee(p, archivo.CAMPOS_LLUVIA)])
    doc = _con_satelite_fijo(carpeta, [B.ULTIMO - timedelta(days=k) for k in range(20)], 30.0)
    destino = tmp_path / "p.json"
    salida.escribe(destino, doc)
    leido = json.loads(destino.read_text(encoding="utf-8"))
    assert leido["perdida"] is None and "sin_dias_validos" in _codigos(doc)
    assert not {"cero_dudoso", "en_observacion"} & set(doc["resumen"])
    esquema = json.loads((DOCS / "pluviometros.schema.json").read_text(encoding="utf-8"))
    assert list(Draft202012Validator(esquema).iter_errors(leido)) == []


def test_un_numero_que_no_es_json_no_pisa_el_documento_anterior(tmp_path):
    destino = tmp_path / "p.json"
    salida.escribe(destino, {"perdida": 0.4})
    with pytest.raises(ValueError, match="JSON"):
        salida.escribe(destino, {"perdida": float("nan")})
    assert json.loads(destino.read_text(encoding="utf-8")) == {"perdida": 0.4}


def test_la_lluvia_queda_guardada_aunque_el_satelite_tumbe_la_corrida(tmp_path, corrida):
    """El satélite se puede volver a bajar. La lluvia de hace 15 días, mañana ya no está."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    p = carpeta / "lluvia" / "2026-12.csv"
    completo = p.read_bytes()
    filas = [tuple(f.values()) for f in archivo._lee(p, archivo.CAMPOS_LLUVIA) if f["dia"] != "2026-12-23"]
    archivo._escribe(p, archivo.CAMPOS_LLUVIA, filas)
    (carpeta / "satelite" / "2026-12-23.npz").unlink()

    def cuelga(url: str) -> bytes | None:
        raise TimeoutError("el trabajo se quedó sin tiempo")
    with pytest.raises(TimeoutError):
        revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas()), cuelga)
    assert p.read_bytes() == completo


def test_un_archivo_del_satelite_danado_no_tumba_la_corrida():
    """h5py lanza tipos distintos según dónde se corte el archivo. Todos deben salir como el mismo error."""
    bueno = (B.FIX / "cmorph2-media-hora.nc").read_bytes()
    azar = np.random.default_rng(4)
    for corte in (0, 8, 600, len(bueno) // 2, len(bueno) - 1):
        with pytest.raises(satelite.SateliteError):
            satelite.recorta(bueno[:corte])
    for _ in range(40):                                              # y con bytes cambiados: o lee, o el mismo error
        roto = bytearray(bueno)
        for i in azar.integers(0, 4000, 30):
            roto[i] = int(azar.integers(0, 256))
        try:
            satelite.recorta(bytes(roto))
        except satelite.SateliteError:
            pass


# --- Un aparato en la costa seca -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("p, estado", [(0.2, "sin_prueba"), (0.49, "sin_prueba"), (0.6, "cero_dudoso")])
def test_ciento_veinte_dias_secos_no_acusan_a_nadie(p, estado):
    """Con p = 0,2 la sorpresa sumaría 27 en 120 días: mucho más que el corte, sin un solo día en que debiera llover."""
    mm, pp = np.zeros((2, 120)), np.full((2, 120), p)
    fechas = [date(2026, 8, 1) + timedelta(days=k) for k in range(120)]
    lejos = np.array([[0.0, 300.0], [300.0, 0.0]])
    assert -120 * np.log(1 - 0.2) > 1.9 * veredicto.S_DUDOSO
    caso = veredicto.juzga(mm, pp, modelo.sorpresas(pp, mm), lejos, fechas)[0]
    assert caso.estado == estado


# --- Lo que pasó después -------------------------------------------------------------------------------------------------

def test_el_seguimiento_cuenta_a_quien_paso_antes_por_observacion():
    """Casi todos llegan a dudoso pasando por en observación. Antes, esos no se contaban."""
    ap = [archivo.Aparato("a", "a", "a", "", "", "", -5, -80)]
    mm, p = np.zeros((1, 40)), np.full((1, 40), 0.5)
    p[0, 23:25] = 1.0                                                # los dos últimos de los 14 días que siguen al día 10
    filas = [{"hasta": DIAS[d].isoformat(), "clave": "a", "estado": e, "s": "9"}
             for d, e in ((8, "en_observacion"), (9, "en_observacion"), (10, "cero_dudoso"), (11, "cero_dudoso"))]
    assert revisa.seguimiento(filas, ap, DIAS, mm, p) == {
        "dias": 14, "episodios": 1, "diasConLluviaEsperados": 8.0, "diasConLluviaObservados": 0}


# --- La fuente trae algo imposible ---------------------------------------------------------------------------------------

def _mueve(prec: dict[int, list], capa: int, nombre: str, lugar: list[float]) -> dict[int, list]:
    for r in prec[capa]:
        if r["properties"]["estacion"].strip() == nombre:
            r["geometry"]["coordinates"] = lugar
    return prec


def test_una_estacion_en_el_mar_de_guinea_no_se_archiva_ni_estorba_a_las_demas(tmp_path, corrida):
    """Un punto en (0, 0) archivado un solo día dejaba sin documento a los 120 siguientes."""
    carpeta = shutil.copytree(corrida[0], tmp_path / "a")
    (carpeta / "aparatos.csv").unlink()
    shutil.rmtree(carpeta / "lluvia")
    prec, suma = B.capas()
    nombre = prec[1][0]["properties"]["estacion"].strip()
    malo = revisa.corre(carpeta, B.AHORA, B.servidor(_mueve(prec, 1, nombre, [0.0, 0.0]), suma), B.sin_red)
    assert f"fuera_del_pais: capa 1, 1 estaciones sin guardar: '{nombre}' en (0.0, 0.0)" in malo["avisos"]
    bueno = revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas()), B.sin_red)
    assert bueno["avisos"] == corrida[1]["avisos"] and _estados(bueno) == _estados(corrida[1])


def test_un_nombre_con_salto_de_linea_no_escribe_ordenes_en_la_bitacora(tmp_path, monkeypatch, capsys):
    aviso = "valor_imposible: capa 1, 1 estaciones: 'X\n::error::y 100%'=-1"
    monkeypatch.setattr(revisa, "corre", lambda *_: {"hasta": "2026-12-23", "resumen": {}, "avisos": [aviso]})
    assert revisa.main(["--archivo", str(tmp_path), "--salida", str(tmp_path / "p.json")]) == 1
    lineas = capsys.readouterr().out.splitlines()
    assert [x for x in lineas if x.startswith("::")] == ["::warning::valor_imposible: capa 1, 1 estaciones: 'X%0A::error::y 100%25'=-1"]


# --- La red --------------------------------------------------------------------------------------------------------------

def _red(contesta) -> tuple[list[str], revisa.Trae]:
    pedidos: list[str] = []

    def responde(r: httpx.Request) -> httpx.Response:
        pedidos.append(str(r.url))
        return httpx.Response(contesta(len(pedidos)), content=b"cuerpo")
    return pedidos, revisa.red(httpx.Client(transport=httpx.MockTransport(responde)), espera=lambda s: None)


def test_ante_una_negativa_no_insiste_y_ante_una_falla_pasajera_si():
    negado, trae = _red(lambda n: 403)
    assert trae("https://s.test/a") is None and len(negado) == 1
    cojo, trae = _red(lambda n: 503 if n == 1 else 200)
    assert trae("https://s.test/a") == b"cuerpo" and len(cojo) == 2


def test_un_servidor_caido_no_se_come_el_tiempo_de_la_corrida():
    pedidos, trae = _red(lambda n: 403)
    assert [trae(f"https://s.test/{k}") for k in range(50)] == [None] * 50
    assert len(pedidos) == revisa.MAX_FALLAS


def test_una_respuesta_buena_vuelve_a_empezar_la_cuenta():
    pedidos, trae = _red(lambda n: 200 if n % revisa.MAX_FALLAS == 0 else 403)
    assert sum(trae(f"https://s.test/{k}") is not None for k in range(30)) == 5 and len(pedidos) == 30


def test_los_archivos_que_todavia_no_estan_no_cuentan_como_caida():
    """La NOAA contesta 404 por cada media hora que aún no publica: seis seguidas son lo normal."""
    pedidos, trae = _red(lambda n: 200 if n % 10 == 0 else 404)
    assert sum(trae(f"https://s.test/{k}") is not None for k in range(50)) == 5 and len(pedidos) == 50


def test_la_copia_cruda_es_lo_que_llego_y_no_cambia_lo_leido(tmp_path):
    cuerpos = {revisa.WFS + "monitoreo_meteorologico:prec_1_all_points": "{\"ñ\": 1}".encode(), revisa.WFS + "x:prec_2_all_points": None}
    trae = revisa.con_copia(cuerpos.get, tmp_path / "crudo")
    assert {u: trae(u) for u in cuerpos} == cuerpos
    assert {p.name: gzip.decompress(p.read_bytes()) for p in (tmp_path / "crudo").iterdir()} == {
        "prec_1_all_points.json.gz": "{\"ñ\": 1}".encode()}


def test_el_comando_guarda_la_copia_cruda_solo_de_la_lluvia(tmp_path, monkeypatch):
    def corre(carpeta, ahora, trae, trae_satelite):
        trae("https://s.test/x:lluvia"), trae_satelite("https://s.test/x:satelite")
        return {"hasta": "2026-12-23", "resumen": {}, "avisos": []}
    monkeypatch.setattr(revisa, "corre", corre)
    monkeypatch.setattr(revisa, "red", lambda cliente: lambda url: b"{}")
    argv = ["--archivo", str(tmp_path / "a"), "--salida", str(tmp_path / "p.json")]
    assert revisa.main([*argv, "--crudo", str(tmp_path / "crudo")]) == 0
    assert [p.name for p in (tmp_path / "crudo").iterdir()] == ["lluvia.json.gz"]
    assert revisa.main(argv) == 0


# --- Las capas de sumas dicen de qué aparato es cada valor ----------------------------------------------------------------

def _segunda_noche(tmp_path, faltan: range) -> tuple[Path, list[str]]:
    """Una noche completa y otra, un día después, en que no llegan las sumas `faltan`. Devuelve la carpeta y los avisos."""
    carpeta = B.con_satelite(tmp_path)
    prec, suma = B.capas()
    revisa.corre(carpeta, B.AHORA - timedelta(days=1), B.servidor(*B.corre_un_dia_antes(prec, suma), COMPLETA), B.sin_red)
    roto = {lluvia.CAPA_SUMA.format(i=i): None for i in faltan}
    return carpeta, revisa.corre(carpeta, B.AHORA, B.servidor(prec, suma, roto), B.sin_red)["avisos"]


#: Lo que el servidor habría dado un día antes no trae la capa que ya salió: se repite la última que hay.
COMPLETA = {m.format(i=n): json.dumps({"features": f[n]}).encode()
            for m, f, n in ((lluvia.CAPA_DIA, B.capas()[0], lluvia.DIAS), (lluvia.CAPA_SUMA, B.capas()[1], lluvia.SUMAS))}


def _leido(carpeta: Path) -> dict[str, str]:
    return {str(p.relative_to(carpeta)): p.read_text(encoding="utf-8") for p in [carpeta / "aparatos.csv", *carpeta.glob("lluvia/*.csv")]}


def test_una_noche_sin_las_capas_de_sumas_no_toca_el_archivo_y_falla_en_voz_alta(tmp_path):
    """Con el nombre en vez del código, cada pluviómetro se guardaba otra vez y su copia, a 0 km, le daba la razón."""
    carpeta, _ = _segunda_noche(tmp_path, range(0))
    antes = _leido(carpeta)
    roto = {lluvia.CAPA_SUMA.format(i=i): None for i in range(1, lluvia.SUMAS + 1)}
    with pytest.raises(revisa.SinDatos, match="llegaron 0 de 16 capas de sumas"):
        revisa.corre(carpeta, B.AHORA, B.servidor(*B.capas(), roto), B.sin_red)
    assert _leido(carpeta) == antes


@pytest.mark.parametrize("faltan", [range(1, 2), range(1, 7), range(5, 13)])
def test_si_faltan_algunas_sumas_se_guarda_lo_que_se_sabe_y_no_aparece_ningun_aparato_nuevo(tmp_path, faltan):
    completa, _ = _segunda_noche(tmp_path / "completa", range(0))
    parcial, avisos = _segunda_noche(tmp_path / "parcial", faltan)
    claves = [archivo.aparatos(c) for c in (completa, parcial)]
    assert set(claves[1]) <= set(claves[0]) and len(claves[1]) > 0.98 * len(claves[0])
    valores = [archivo.lluvia(c, B.ULTIMO - timedelta(days=20), B.ULTIMO) for c in (completa, parcial)]
    assert valores[1].items() <= valores[0].items() and len(valores[1]) > 0.98 * len(valores[0])
    assert any(a.startswith(f"faltan_sumas: llegaron {16 - len(faltan)} de 16") for a in avisos)


def test_una_suma_o_un_dia_que_no_llegan_no_borran_a_los_sitios_con_dos_aparatos():
    prec, suma = B.capas()
    dobles = {s.codigo for s in lluvia.arma(prec, suma).series} & {"4725E206", "47E2F720"}
    assert len(dobles) == 2                                                       # San Marcos y Tinajones, con gemela
    for falta in ({"suma": 3}, {"prec": 3}):
        capas = {"prec": dict(prec), "suma": dict(suma)}
        for cual, i in falta.items():
            del capas[cual][i]
        series = {s.codigo: s for s in lluvia.arma(capas["prec"], capas["suma"]).series}
        assert all(sum(v is not None for v in series[c].mm.values()) >= 10 for c in dobles), falta


def test_volver_a_leer_la_copia_cruda_rehace_el_mismo_archivo(tmp_path, monkeypatch, corrida):
    crudo, otra = tmp_path / "crudo", tmp_path / "otra"
    trae = revisa.con_copia(B.servidor(*B.capas()), crudo)
    for familia, n in ((lluvia.CAPA_DIA, lluvia.DIAS), (lluvia.CAPA_SUMA, lluvia.SUMAS)):
        assert all(trae(revisa.WFS + familia.format(i=i)) for i in range(1, n + 1))
    B.con_satelite(otra)
    monkeypatch.setattr(revisa, "red", lambda cliente: B.sin_red)
    argv = ["--archivo", str(otra), "--salida", str(tmp_path / "p.json"), "--capas", str(crudo)]
    assert revisa.main([*argv, "--ahora", B.AHORA.isoformat()]) == 0
    assert _leido(otra) == _leido(corrida[0]) and json.loads((tmp_path / "p.json").read_text())["estaciones"] == corrida[1]["estaciones"]
    with pytest.raises(SystemExit):
        revisa.main([*argv, "--ahora", "2026-12-25T02:15"])                       # sin zona no se sabe qué noche es


# --- Una falla pequeña que se repite ---------------------------------------------------------------------------------------

def test_un_aviso_pasajero_que_sale_tres_de_cinco_noches_se_dice(tmp_path):
    noches = [{"a"}, {"a", "b"}, set(), {"a"}, {"b"}, {"b"}, set(), set()]
    dicho = [archivo.se_repiten(tmp_path, DIAS[k], n) for k, n in enumerate(noches)]
    assert dicho == [{}, {}, {}, {"a": 3}, {"a": 3}, {"b": 3}, {}, {}]
    assert archivo.se_repiten(tmp_path, DIAS[7], {"b"}) == {"b": 3}               # la misma noche otra vez: cuenta una
    assert archivo.se_repiten(tmp_path, DIAS[20], {"b"}) == {}


def test_si_el_satelite_desaparece_la_tercera_noche_lo_dice_y_abre_el_issue(tmp_path):
    carpeta, avisos = tmp_path / "a", []
    B.con_satelite(carpeta)
    for k in range(1, 4):                                                          # las mismas capas, noche tras noche
        for d in (B.ULTIMO, B.ULTIMO - timedelta(days=1)):
            satelite.ruta(carpeta, d).unlink(missing_ok=True)
        avisos.append(revisa.corre(carpeta, B.AHORA + timedelta(days=k - 1), B.servidor(*B.capas()), B.sin_red)["avisos"])
    repite = [[a for a in noche if a.startswith("se_repite")] for noche in avisos]
    assert repite == [[], [], ["se_repite: satelite_incompleto salió en 3 de las últimas 5 noches"]]


CODIGO = re.compile(r"""f?"([a-z]+(?:_[a-z]+)+): """)


def test_cada_aviso_esta_explicado_en_operaciones_y_el_vigilante_solo_calla_los_que_existen():
    codigos = {c for m in (revisa, lluvia) for c in CODIGO.findall(Path(m.__file__).read_text(encoding="utf-8"))}
    assert {"capa_sin_respuesta", "faltan_sumas", "se_repite", "fuera_del_pais", "sin_codigo"} <= codigos
    operaciones = (DOCS.parent / "operaciones.md").read_text(encoding="utf-8")
    assert {c for c in codigos if f"`{c}`" not in operaciones} == set()
    vigila = (DOCS.parents[1] / ".github/scripts/estaciones-vigila.cjs").read_text(encoding="utf-8")
    pasajeros = set(re.findall(r"'(\w+)'", re.search(r"PASAJEROS = \[(.*?)\]", vigila)[1]))
    assert pasajeros <= codigos and "se_repite" not in pasajeros


# --- La puerta del esquema -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize("cambia, dice", [
    (lambda t: t.replace('"perdida": 0.', '"perdida": NaN, "x": 0.'), "trae NaN, que no es JSON"),
    (lambda t: t.replace('"cero_dudoso"', '"malogrado\\n::error::otro"', 1), "malogrado"),
    (lambda t: t, "cumple")])
def test_el_validador_rechaza_lo_que_un_navegador_no_lee(tmp_path, corrida, cambia, dice):
    p = tmp_path / "p.json"
    salida.escribe(p, corrida[1])
    p.write_text(cambia(p.read_text(encoding="utf-8")), encoding="utf-8")
    r = subprocess.run([sys.executable, str(DOCS / "validar.py"), "pluviometros", str(p)], capture_output=True, text=True, timeout=60)
    assert dice in r.stdout and r.returncode == (0 if dice == "cumple" else 1), r.stdout + r.stderr
    assert all(x.startswith(("::error::pluviometros: ", "pluviometros: ")) for x in r.stdout.splitlines())


@pytest.mark.parametrize("argumentos", [[], ["pluviometros"], ["pluviometros", "a.json", "b.json"]])
def test_el_validador_sin_sus_dos_datos_dice_como_se_usa(argumentos):
    r = subprocess.run([sys.executable, str(DOCS / "validar.py"), *argumentos], capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "Uso: python docs/estaciones/validar.py" in r.stderr and "Traceback" not in r.stderr


def test_el_documento_da_los_limites_que_usa_el_codigo():
    texto = " ".join((DOCS.parent / "estaciones-y-rios.md").read_text(encoding="utf-8").split())
    coma = lambda x: f"{x:g}".replace(".", ",")  # noqa: E731
    for frase in (f"día fuera de {coma(revisa.MENOS_DIA)} a {coma(revisa.MAS_DIA)} no cuenta",
                  f"si la quincena sale de {coma(revisa.MENOS_QUINCENA)} a {coma(revisa.MAS_QUINCENA)} se avisa",
                  f"(probabilidad de {coma(modelo.P_MINIMA)} o más)",
                  f"La suma pasó de {coma(veredicto.S_DUDOSO)}, o", f"| La suma pasó de {coma(veredicto.S_OBSERVACION)} |",
                  f"midió {coma(veredicto.GEMELA_MM)} mm o más"):
        assert frase in texto, frase
