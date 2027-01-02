"""Los datos de «Alimentos» cada 15 minutos (``alimentos_refresco``, ``alimentos_bcrp`` y ``tools/alimentos_refresca.py``).

La respuesta del BCRP y la capa del SENAMHI son las verdaderas del 31 y del 30 de diciembre de 2026. Las fallas se simulan en la red
(``httpx.MockTransport``), no en las funciones: lo que se prueba es lo que queda guardado y lo que se le dice a quien mira."""

from __future__ import annotations

import copy
import gzip
import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import yaml

from enso.nombre import UA
from enso.tablero import alimentos_bcrp as bcrp
from enso.tablero import alimentos_generales as generales
from enso.tablero import alimentos_refresco as refresco
from enso.tablero.ext_base import FuenteCaida, desde_iso
from tools import alimentos_refresca as cli

RAIZ = Path(__file__).resolve().parents[2]
FIJOS = RAIZ / "python/tests/fixtures/tablero"
BCRP = json.loads((FIJOS / "alimentos-refresco/bcrp.json").read_text(encoding="utf-8"))
PALTA = gzip.decompress((FIJOS / "alimentos-diario/senamhi-palta-2026-12.csv.gz").read_bytes()).decode()
T0 = datetime(2026, 12, 31, 20, 0, tzinfo=UTC)
CUARTO = timedelta(minutes=15)


# --- El BCRP -------------------------------------------------------------------------------------------------------------------

def test_el_servicio_del_bcrp_da_lo_mismo_que_se_habia_copiado_a_mano():
    """Se comparan dos lecturas independientes: la copiada de su página el 30 de diciembre y la de su servicio de datos."""
    a_mano, leido = json.loads(generales.LEIDO.read_text(encoding="utf-8")), bcrp.lee(BCRP)
    assert leido["promedio2025"]["PN39445PM"] == pytest.approx(a_mano["promedio2025"]["PN39445PM"], abs=1e-3)
    for codigo, serie in a_mano["series"].items():
        for mes, v in serie.items():
            assert leido["series"][codigo][mes] == pytest.approx(v, abs=0.01), (codigo, mes)  # a mano, con dos decimales


def _reves(d):
    d["config"]["series"].reverse()
    for m in d["periods"]:
        m["values"].reverse()


def test_si_el_bcrp_cambia_el_orden_de_las_series_cada_una_sigue_con_su_valor():
    al_reves = copy.deepcopy(BCRP)
    _reves(al_reves)
    assert bcrp.lee(al_reves) == bcrp.lee(BCRP)


def _otra_base(d):
    k = next(i for i, s in enumerate(d["config"]["series"]) if s["name"] == bcrp.NOMBRES["PN39445PM"])
    for m in d["periods"]:
        m["values"][k] = str(float(m["values"][k]) / 1.5) if m["values"][k] != "n.d." else "n.d."


@pytest.mark.parametrize(("cambia", "dice"), [
    (lambda d: d["config"]["series"][0].update(name="Otra serie"), "cambió el nombre"),
    (lambda d: d["config"]["series"].pop(), "cambió el nombre"),
    (_otra_base, "no es creíble"),  # el INEI cambia la base del índice cada tanto: la canasta saldría un tercio más barata
    (lambda d: d["periods"].pop(3), "faltan meses de 2025"),
])
def test_un_bcrp_que_cambio_se_detiene_en_vez_de_dar_otra_cifra(cambia, dice):
    otro = copy.deepcopy(BCRP)
    cambia(otro)
    with pytest.raises(FuenteCaida, match=dice):
        bcrp.lee(otro)


def test_un_mes_sin_dato_no_es_un_cero():
    con_hueco = copy.deepcopy(BCRP)
    con_hueco["periods"][-1]["values"] = ["n.d."] * 5
    mes = con_hueco["periods"][-1]["name"]
    assert all(mes not in s for s in bcrp.lee(con_hueco)["series"].values())


# --- Por qué falló ---------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("codigo", "cuerpo", "causa"), [
    (403, b"x", "rechaza"), (401, b"x", "rechaza"), (429, b"x", "rechaza"), (404, b"x", "direccion"), (410, b"x", "direccion"), (500, b"x", "caida"), (503, b"x", "caida"),
    (200, b"", "caida"), (200, b"  \n", "caida"),
    (200, b'<html><script src="/_Incapsula_Resource?x=1"></script>', "comprobacion"), (403, b"<title>Just a moment...</title>", "comprobacion"),
])
def test_cada_falla_se_nombra_por_lo_que_hay_que_hacer(codigo, cuerpo, causa):
    r = httpx.Response(codigo, content=cuerpo, request=httpx.Request("GET", "https://fuente.test/x?y=1"))
    with pytest.raises(refresco.Falla) as e:
        refresco.revisa_respuesta(r)
    assert e.value.causa == causa
    assert causa in refresco.CAUSAS


# --- Una fuente, en el tiempo ------------------------------------------------------------------------------------------------------

class DeMentira:
    """Una fuente con su marca y su dato; cuenta cuántas veces se la leyó entera."""

    def __init__(self):
        self.marca, self.dato, self.leidas = "a", {"hasta": "2026-12-30", "n": 100}, 0

    def lee(self):
        self.leidas += 1
        if isinstance(self.dato, Exception):
            raise self.dato
        return self.dato

    def pregunta(self):
        if isinstance(self.marca, Exception):
            raise self.marca
        return self.marca

    @property
    def fuente(self):
        return refresco.Fuente("f", "La fuente", "una vez al día", self.pregunta, self.lee, lambda d: d["hasta"], lambda d: d["n"])


class Mundo:
    def __init__(self):
        self.f, self.estado, self.datos, self.ahora = DeMentira(), None, {}, T0

    def pasa(self, veces=1):
        for _ in range(veces):
            r = refresco.todas([self.f.fuente], self.estado, self.datos, self.ahora)
            self.estado, self.datos, self.ahora = json.loads(json.dumps(r.estado)), r.datos, self.ahora + CUARTO
        return r

    @property
    def renglon(self):
        return self.estado["fuentes"][0]


def test_en_un_dia_se_pregunta_96_veces_y_se_lee_entera_una_si_no_cambio():
    m = Mundo()
    m.pasa(96)
    assert m.f.leidas == 1
    assert desde_iso(m.renglon["revisado"]) == T0 + 95 * CUARTO
    m.pasa()  # a las 24 horas se relee: una corrección que no mueve la fecha de la fuente entra al día siguiente
    assert m.f.leidas == 2


def test_lo_nuevo_entra_en_la_corrida_siguiente():
    m = Mundo()
    m.pasa(3)
    m.f.marca, m.f.dato = "b", {"hasta": "2026-12-31", "n": 101}
    r = m.pasa()
    assert (r.nuevos, m.datos["f"]["n"], m.renglon["hasta"], m.f.leidas) == (["f"], 101, "2026-12-31", 2)


@pytest.mark.parametrize("falla", [refresco.Falla("rechaza", "HTTP 403"), httpx.ConnectTimeout("x"), KeyError("models")])
def test_una_falla_no_borra_lo_ultimo_bueno_ni_adelanta_la_hora_y_dice_desde_cuando(falla):
    m = Mundo()
    m.pasa()
    m.f.marca = falla
    m.pasa(8)
    assert m.datos["f"]["n"] == 100
    assert desde_iso(m.renglon["revisado"]) == T0  # decir «revisado hace 5 min» sería falso: nadie respondió
    assert desde_iso(m.renglon["falla"]["desde"]) == T0 + CUARTO
    m.f.marca = "a"
    m.pasa()
    assert (m.renglon["falla"], m.f.leidas) == (None, 1)


@pytest.mark.parametrize("malo", [{"hasta": "2026-12-29", "n": 100}, {"hasta": "2026-12-31", "n": 79}, FuenteCaida("cambió")])
def test_lo_que_no_es_creible_se_retiene_y_no_se_baja_otra_vez_cada_15_minutos(malo):
    m = Mundo()
    m.pasa()
    bueno, m.f.marca, m.f.dato = m.datos["f"], "b", malo
    m.pasa(8)
    assert (m.datos["f"], m.renglon["marca"], m.f.leidas) == (bueno, "a", 2)
    assert m.renglon["falla"]["causa"] == ("forma" if isinstance(malo, Exception) else "retenida")
    m.pasa()  # a las dos horas insiste
    assert m.f.leidas == 3
    m.f.marca, m.f.dato = "c", {"hasta": "2026-12-31", "n": 100}  # y si la fuente publica otra vez, en la corrida siguiente
    m.pasa()
    assert (m.renglon["falla"], m.datos["f"]["hasta"]) == (None, "2026-12-31")


def test_perder_el_archivo_o_el_estado_hace_leer_otra_vez():
    m = Mundo()
    m.pasa()
    m.datos = {}
    m.pasa()
    m.estado = None
    m.pasa()
    assert m.f.leidas == 3


def test_un_error_de_este_programa_no_se_disfraza_de_falla_de_la_fuente():
    m = Mundo()
    m.f.marca = AttributeError("x")
    with pytest.raises(AttributeError):
        m.pasa()


# --- Con la red de mentira y los lectores de verdad ----------------------------------------------------------------------------------

#: Las ediciones que listan las páginas del MIDAGRI, con la forma que tenían el 31 de diciembre de 2026.
PAGINA = {"7645562": "".join(f"<h3>Reporte alertivo - N.&deg; {n:02d}</h3>" for n in range(1, 9)), "8748807": "".join(f"<h3>Alerta N.°{n:02d}</h3>" for n in range(1, 6))}


class Red:
    def __init__(self):
        self.cambia, self.pedidos, self.siea = {}, [], "2026-12-31T14:33:36"

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.pedidos.append(r)
        for parte, respuesta in self.cambia.items():
            if parte in str(r.url):
                return respuesta(r) if callable(respuesta) else respuesta
        return self._de(r)

    def _de(self, r):
        url = str(r.url)
        if "bcrp" in url:
            return httpx.Response(200, json=BCRP)
        if "modelsAndExploration" in url:
            return httpx.Response(200, json={"models": [{"LastRefreshTime": self.siea}]})
        if "hits" in url:
            return httpx.Response(200, text='<wfs:FeatureCollection numberOfFeatures="2444">')
        if "senamhi" in url:
            return httpx.Response(200, text="\n".join(PALTA.splitlines()[:2]) if "maxFeatures" in url else PALTA)
        return httpx.Response(200, text=next(v for k, v in PAGINA.items() if k in url))


@pytest.fixture
def corre(tmp_path, monkeypatch):
    """Una corrida entera sobre una carpeta. La lectura del SIEA (176 000 filas) da lo publicado; su pregunta corta sí pasa por la red."""
    red, bajadas = Red(), []
    monkeypatch.setattr(cli, "_filas_siea", lambda _c, _h: bajadas.append(1) or {})
    monkeypatch.setattr(cli, "_siea", lambda _f, _h: cli._publicado("periodos.json"))
    monkeypatch.setattr(cli, "_mes", lambda _c, _f, _h: cli._publicado("precios.json"))

    def _corre(ahora=T0, hoy=date(2026, 12, 31)):
        with httpx.Client(transport=httpx.MockTransport(red), headers={"User-Agent": UA}) as c:
            r = refresco.todas(cli.fuentes(c, hoy), cli._json(tmp_path / "estado.json"), cli.guardado(tmp_path), ahora)
        cli.deja(tmp_path, r, hoy)
        return r
    _corre.red, _corre.carpeta, _corre.bajadas = red, tmp_path, bajadas
    return _corre


def fallas(r) -> dict[str, str]:
    return {x["id"]: x["falla"]["causa"] for x in r.fallas}


def test_todos_los_indicadores_salen_de_una_fuente_que_se_revisa(corre):
    """Un indicador nuevo que nadie renueve haría fallar esta prueba. El del INEI es de 2025: no hay otro hasta que publique el siguiente año."""
    r = corre()
    assert fallas(r) == {}
    doc = json.loads((corre.carpeta / "generales.json").read_text(encoding="utf-8"))
    de = ("bcrp", "senamhi", *(e[1] for e in generales.EDICIONES.values()))
    sueltos = [x["id"] for x in doc["indicadores"] if not x.get("estimado") and not any(d in x["url"] for d in de)]
    assert sueltos == ["inseguridad"]
    assert {x["id"] for x in r.estado["fuentes"]} == {"siea", "mes", "bcrp", "senamhi", *generales.EDICIONES}


def test_los_dos_cuadros_del_siea_salen_de_una_sola_bajada_y_una_sola_pregunta(corre):
    corre()
    preguntas = [p for p in corre.red.pedidos if "modelsAndExploration" in str(p.url)]
    assert (len(corre.bajadas), len(preguntas)) == (1, 1)
    corre.red.siea = "2027-01-01T14:33:36"
    marcas = {x["id"]: x["marca"] for x in corre(T0 + CUARTO).estado["fuentes"]}
    assert [marcas[x].split(", ")[0] for x in ("siea", "mes")] == [corre.red.siea] * 2 and len(corre.bajadas) == 2


def test_si_cambia_la_cuenta_se_rehace_aunque_la_fuente_siga_igual(corre, monkeypatch):
    """Si no, lo guardado con el promedio de antes seguiría en la página hasta un día después de publicar el nuevo."""
    corre()
    assert len(corre.bajadas) == 1 and corre(T0 + CUARTO) and len(corre.bajadas) == 1
    monkeypatch.setattr(cli.periodos, "CUENTA", cli.periodos.CUENTA + 1)
    corre(T0 + 2 * CUARTO)
    assert len(corre.bajadas) == 2


def test_si_solo_falla_el_cuadro_del_mes_los_otros_periodos_se_renuevan_igual(corre, monkeypatch):
    corre()
    antes, corre.red.siea = (corre.carpeta / "precios.json").read_bytes(), "2027-01-01T14:33:36"
    monkeypatch.setattr(cli, "_mes", lambda *_: (_ for _ in ()).throw(FuenteCaida("el origen vino de otra forma")))
    r = corre(T0 + CUARTO)
    assert fallas(r) == {"mes": "forma"}
    assert next(x["marca"] for x in r.estado["fuentes"] if x["id"] == "siea").startswith(corre.red.siea)
    assert (corre.carpeta / "precios.json").read_bytes() == antes


def test_un_cuadro_del_mes_con_menos_alimentos_o_mas_viejo_se_retiene(corre, monkeypatch):
    corre()
    corto = cli._publicado("precios.json")
    corto["alimentos"] = corto["alimentos"][:15]
    corre.red.siea = "2027-01-01T14:33:36"
    monkeypatch.setattr(cli, "_mes", lambda *_: corto)
    assert fallas(corre(T0 + CUARTO)) == {"mes": "retenida"}
    assert len(json.loads((corre.carpeta / "precios.json").read_text(encoding="utf-8"))["alimentos"]) == 26


def test_el_origen_se_pide_hasta_el_ultimo_dia_inclusive(monkeypatch):
    """La consulta no incluye su día final: sin sumarle uno, faltaría el último día en lo que mandó cada departamento."""
    pedido = []

    def responde(r):
        pedido.append(json.loads(r.content)["queries"][0]["Query"]["Commands"][0]["SemanticQueryDataShapeCommand"]["Query"])
        return httpx.Response(500)
    with httpx.Client(transport=httpx.MockTransport(responde)) as c, pytest.raises(refresco.Falla):
        cli._de_donde(c, cli.periodos.Tramo(date(2026, 12, 1), date(2026, 12, 29)))
    limites = [x["Condition"]["Comparison"]["Right"]["Literal"]["Value"] for x in pedido[0]["Where"]]
    assert ["2026-12-01" in limites[0], "2026-12-30" in limites[1]] == [True, True]
    assert [s["Column"]["Property"] for s in pedido[0]["Select"][:2]] == ["DEPARTAMENTO", "TXT_DSCGENERO"]


def test_cada_pedido_lleva_solo_el_nombre_generico(corre):
    corre()
    assert len(corre.red.pedidos) > 10
    for p in corre.red.pedidos:
        assert p.headers["User-Agent"] == UA == "proyecto-datos-abiertos/1.0 (programa automatico)"
        assert not {"from", "referer", "cookie", "authorization"} & set(p.headers)


def test_la_segunda_revision_no_baja_nada_entero_ni_reescribe_los_datos(corre):
    corre()
    antes, corre.red.pedidos = {p.name: p.read_bytes() for p in corre.carpeta.iterdir()}, []
    r = corre(T0 + CUARTO, date(2027, 1, 1))  # ya es otro día en Lima, y eso solo no es un dato nuevo
    assert (r.nuevos, fallas(r)) == ([], {})
    assert not [p for p in corre.red.pedidos if "nivel" in str(p.url)], "bajó una capa entera"
    assert {p.name for p in corre.carpeta.iterdir() if p.read_bytes() != antes[p.name]} == {"estado.json"}


@pytest.mark.parametrize(("parte", "respuesta", "sale"), [
    ("bcrp", httpx.Response(200, text='<html><iframe src="/_Incapsula_Resource?SWUDNSAI=31"></iframe>'), {"bcrp": "comprobacion"}),
    ("bcrp", httpx.Response(200, text='{"config": {"series": ['), {"bcrp": "forma"}),
    ("modelsAndExploration", httpx.Response(403), {"siea": "rechaza", "mes": "rechaza"}),
    ("modelsAndExploration", httpx.Response(200, json={"modelos": []}), {"siea": "forma", "mes": "forma"}),
    ("hits", httpx.Response(200, text="<ows:ExceptionReport/>"), {"senamhi": "forma"}),
    ("g_11_01/", httpx.Response(200, text="nivel,fecha\n"), {"senamhi": "forma"}),
    ("gob.pe/institucion", httpx.Response(200, text="<h1>Página nueva</h1>"), {"midagri-siembras": "forma", "midagri-alerta": "forma"}),
    ("8748807", httpx.Response(200, text=PAGINA["8748807"] + "<h3>Alerta N.°06</h3>"), {"midagri-alerta": "edicion"}),
])
def test_si_una_fuente_cambia_solo_ella_falla_y_todo_sigue_con_lo_ultimo_bueno(corre, parte, respuesta, sale):
    corre()
    antes = {n: (corre.carpeta / n).read_bytes() for n in ("periodos.json", "precios.json", "generales.json")}
    corre.red.cambia[parte] = respuesta
    r = corre(T0 + CUARTO)
    assert fallas(r) == sale
    assert {n: (corre.carpeta / n).read_bytes() for n in antes} == antes
    assert {x["id"] for x in r.estado["fuentes"] if x["revisado"] == refresco.iso(T0 + CUARTO)} == {x["id"] for x in r.estado["fuentes"]} - set(sale)


def _sin_departamentos(d):
    d["hasta"] = dict(list(d["hasta"].items())[:5])


@pytest.mark.parametrize(("recorta", "dice"), [
    (_sin_departamentos, "departamentos con precio: 5, y ya se tenía 25"),
    (lambda d: d["hasta"].popitem(), "departamentos con precio: 24, y ya se tenía 25"),
    (lambda d: d.update(limaHasta="2026-12-10"), "lo que llega a Lima hasta: 2026-12-10"),
    (lambda d: d.update(datosHasta="2026-12-01"), "precios en las ciudades hasta: 2026-12-01"),
])
def test_una_respuesta_a_medias_del_siea_se_retiene_aunque_traiga_el_mismo_dia_al_por_mayor(corre, monkeypatch, recorta, dice):
    """Tenía los 25 alimentos y el mismo ``mayorHasta``: con mirar solo eso, se publicaba."""
    corre()
    antes = (corre.carpeta / "periodos.json").read_bytes()
    parcial = json.loads(antes)
    recorta(parcial)
    monkeypatch.setattr(cli, "_siea", lambda _c, _h: parcial)
    corre.red.siea = "2026-12-31T20:10:00"
    r = corre(T0 + CUARTO)
    falla = next(x["falla"] for x in r.fallas)
    assert fallas(r) == {"siea": "retenida"} and dice in falla["detalle"]
    assert (corre.carpeta / "periodos.json").read_bytes() == antes


def test_con_la_primera_corrida_sin_red_queda_lo_publicado_y_la_salida_es_1(corre, monkeypatch, tmp_path, capsys):
    corre.red.cambia[""] = httpx.Response(503)
    real = httpx.Client
    monkeypatch.setattr(cli.httpx, "Client", lambda **k: real(transport=httpx.MockTransport(corre.red), headers=k["headers"]))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert cli.main(["--carpeta", str(tmp_path)]) == 1
    salida = capsys.readouterr().out
    assert salida.count("::warning title=Alimentos::") == 6 and "(caida: " in salida and "Nadie: se vuelve a intentar" in salida
    publicado = json.loads((cli.PUBLICADO / "generales.json").read_text(encoding="utf-8"))
    assert json.loads((tmp_path / "generales.json").read_text(encoding="utf-8"))["riesgo"] == publicado["riesgo"]
    assert all(x["revisado"] is None for x in json.loads((tmp_path / "estado.json").read_text(encoding="utf-8"))["fuentes"])


# --- El trabajo de Actions, contra un repositorio de mentira -------------------------------------------------------------------------

def _trabajo() -> dict:
    return yaml.safe_load((RAIZ / ".github/workflows/tablero.yml").read_text(encoding="utf-8"))["jobs"]["alimentos"]


def test_el_trabajo_no_espera_al_turno_y_la_llave_solo_esta_en_el_ultimo_paso():
    t = _trabajo()
    assert "needs" not in t and "if" not in t
    assert t["permissions"] == {"contents": "write"}
    con_llave = [p.get("name") for p in t["steps"] if "github.token" in json.dumps(p) or "secrets." in json.dumps(p)]
    assert con_llave == ["Save it for the page"] == [t["steps"][-1]["name"]]
    assert t["steps"][0]["with"]["persist-credentials"] is False
    assert "refs/heads/main" in t["steps"][-1]["if"]


@pytest.mark.skipif(sys.platform != "linux", reason="los pasos se ejecutan con bash y timeout, como en Actions")
def test_la_primera_vez_crea_la_rama_y_despues_cada_revision_tiene_su_padre(tmp_path):
    git = shutil.which("git")

    def g(donde, *args) -> str:
        return subprocess.run([git, "-c", "user.name=p", "-c", "user.email=p@example.org", *args], cwd=donde, check=True, capture_output=True, text=True).stdout.strip()

    origen = tmp_path / "origen"
    shutil.copytree(RAIZ / "scripts/ci", origen / "scripts/ci")
    g(origen, "init", "-q", "-b", "main")
    g(origen, "add", "-A")
    g(origen, "commit", "-qm", "main")
    pasos = {p.get("name"): p["run"] for p in _trabajo()["steps"] if "run" in p}

    def corrida(n: int, escribe: str) -> subprocess.CompletedProcess:
        repo, temp = tmp_path / f"repo{n}", tmp_path / f"temp{n}"
        temp.mkdir()
        g(tmp_path, "clone", "-q", "--depth=1", "--branch=main", f"file://{origen}", str(repo))
        env = {**os.environ, "RUNNER_TEMP": str(temp), "TOKEN": "x", "TRAE_RAMA_PAUSA": "0", "SUBE_RAMA_PAUSA": "0"}
        guion = f"{pasos['Fetch what was read before']}\n{escribe}\n{pasos['Save it for the page']}"
        return subprocess.run(["bash", "-e", "-c", guion], cwd=repo, env=env, capture_output=True, text=True)

    for n, texto in enumerate(("uno", "dos", "dos")):  # la tercera no trae nada nuevo: no deja un commit vacío
        r = corrida(n, f'echo {texto} > "$RUNNER_TEMP/alimentos/estado.json"')
        assert r.returncode == 0, r.stderr
    assert g(origen, "log", "--format=%s", "data-alimentos").splitlines() == ["data(alimentos): revisión de las fuentes"] * 2
    assert g(origen, "ls-tree", "-r", "--name-only", "data-alimentos") == "estado.json"  # nada del código
    ajena = f'(cd {origen} && git checkout -q data-alimentos && echo ajena > otra.json && git add -A && git -c user.name=p -c user.email=p@e.org commit -qm ajena && git checkout -q main)'
    r = corrida(9, f'echo tres > "$RUNNER_TEMP/alimentos/estado.json"\n{ajena}')
    assert r.returncode == 1 and "::error::No se pudo subir" in r.stdout
    assert g(origen, "log", "-1", "--format=%s", "data-alimentos") == "ajena", "se pisó lo que subió otra corrida"


@pytest.mark.parametrize("archivo", ["alimentos-datos.test.mjs", "alimentos-vigila.test.mjs"])
def test_con_node(archivo):
    node = shutil.which("node")
    if not node:
        pytest.fail("requiere Node") if os.environ.get("CI") else pytest.skip("requiere Node")
    r = subprocess.run([node, "--test", "--test-reporter=tap", str(Path(__file__).parent / "js" / archivo)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "# fail 0" in r.stdout, r.stdout[-4000:]
