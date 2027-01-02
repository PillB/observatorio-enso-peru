"""Una ronda entera sin red: qué se guarda, qué se publica y qué pasa cuando cada pieza falla. La fuente de mentira lee los archivos de la fixture del documento."""
from __future__ import annotations

import csv
import gzip
import json
import shutil
import subprocess
from datetime import date, datetime, timedelta, timezone

import pytest

pytest.importorskip("numpy")

from test_cadenas_documento import AHORA, LUNES, carpeta  # noqa: E402, F401 — fixture

from enso.cadenas import calor, caras_hoy, documento, sustitutos  # noqa: E402
from enso.cadenas import pronostico_canasta_sello as sello  # noqa: E402
from enso.cadenas import ronda as r  # noqa: E402
from enso.cadenas.refresco import Cambio, Clave, Dato  # noqa: E402
from enso.tablero.alimentos_refresco import Falla, Fuente  # noqa: E402
from tools import cadenas_refresca  # noqa: E402

UN_DIA = timedelta(days=1)
#: Las comidas con que se compara la papa: todo lo que se pide del SIEA tiene que estar.
OTRAS = [c for a, c in sustitutos.COMIDAS.items() if a != "papa"]
TEMPERATURA = calor.TEMPERATURA.removesuffix(".csv.gz")
CANAL = f"{r.datos_riego.ARCHIVO}.csv.gz"


def _filas(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return [(s, lugar, date.fromisoformat(dia), float(v), date.fromisoformat(p)) for s, lugar, dia, v, p in list(csv.reader(f))[1:]]


def _como_la_papa(filas, serie, otras, parte):
    """Agrega las demás comidas con una parte de lo que dice la papa."""
    filas += [(f"{serie}.{otra}", lugar, dia, parte * v, p) for s, lugar, dia, v, p in filas if s == f"{serie}.papa" for otra in otras]


PAPA = {"regla": "papa-noche", "alimento": "papa", "unidad": "°C", "etapa": "tuberización", "limite": 15, "quePasa": "Forma menos papas", "pierde": None, "cosechas": [], "hasta": "2026-12-27",
        "estudio": {"cita": "Un estudio", "url": "https://x.pe"}, "fuente": {"institucion": "NASA"},
        "lugares": [{"lugar": "1502", "nombre": "Barranca", "valor": 19.3, "usual": 13.8, "sobre": 4.3, "estado": "pasa", "enEtapa": 12, "cuenta": True}]}


DIESEL = {"id": "diesel", "nombre": "Diésel", "grupo": "combustible", "lugar": "PE", "unidad": "soles por galón", "hoy": {"valor": 21.0, "fecha": "2026-12-30"}, "normal": None, "maxDias": 14,
          "serie": [["2026-02-04", 14.0], ["2026-12-30", 21.0]], "fuente": {"institucion": "OSINERGMIN", "url": "https://x.pe"}}


class Mundo:
    """Las fuentes de mentira y la carpeta de la rama. ``cambia`` toca lo que la fuente dice."""

    def __init__(self, carpeta, tmp):  # noqa: F811
        self.rama, self.fijos, self.firmadas, self.pedidos, self.sellos = tmp / "rama", tmp / "fijos", tmp / "firmadas", [], []
        for x in (self.rama, self.fijos, self.firmadas):
            x.mkdir(parents=True)
        shutil.copyfile(carpeta / calor.HECTAREAS, self.fijos / calor.HECTAREAS)
        shutil.copyfile(cadenas_refresca.FIJOS / CANAL, self.fijos / CANAL)
        (self.fijos / "rutas-a-lima.csv").write_text("origen,ruta,orden,provincia,km\n1502,1,1,1502,200\n1502,2,1,1504,300\n", encoding="utf-8")
        self.diesel = {"nodos": [DIESEL]}
        self.dice = {a: _filas(carpeta / f"{a}.csv.gz") for a in r.SIEA}
        self.ipc = {Clave(s, lugar, str(dia)): Dato(v, str(p)) for s, lugar, dia, v, p in _filas(carpeta / f"{r.IPC}.csv.gz")}
        _como_la_papa(self.dice["siea-ingreso"], "ingreso", [c.llega for c in OTRAS if c.llega], 1)
        _como_la_papa(self.dice["siea-precio-lima"], "precio-mayor", [c.precio for c in OTRAS], 0.25)
        self.noches, self.marca, self.clima = _filas(carpeta / calor.TEMPERATURA), "uno", "uno"

    def lee(self, desde, hoy):
        self.pedidos.append((desde, hoy))
        return {a: [f for f in filas if desde <= f[2] < hoy] for a, filas in self.dice.items()}

    def lee_clima(self, desde, hoy):
        return {TEMPERATURA: [f for f in self.noches if desde <= f[2] < hoy]}

    def piezas(self):
        def sella(datos, rama, lunes):
            self.sellos.append((lunes, sorted(x.name for x in datos.iterdir())))
            (rama / "sellos").mkdir(exist_ok=True)
            (rama / "sellos" / f"{lunes}.json").write_text("{}", encoding="utf-8")
        otras = [Fuente(r.IPC, "BCRP", "una vez al mes", lambda: "x", lambda: {"filas": self.ipc}, lambda d: max(k.fecha for k in d["filas"]), lambda d: len(d["filas"])),
                 r.fuente_parte("diesel", "OSINERGMIN", "una vez al día", lambda: self.marca, lambda: self.diesel, lambda d: "2026-12-30")]
        de_dias = [r.DeDias("siea", "MIDAGRI, SIEA", "una vez al día", lambda: self.marca, lambda *x: self.lee(*x), r.SIEA),
                   r.DeDias("temperatura", "NASA", "una vez al día", lambda: self.clima, self.lee_clima, {TEMPERATURA: lambda k: True}, reescritas=1.0)]
        def sella_canasta(datos, rama, lunes):
            self.sellos.append(("canasta", lunes))
            (rama / "sellos-canasta").mkdir(exist_ok=True)
            (rama / "sellos-canasta" / f"{lunes}.json").write_text("{}", encoding="utf-8")
        return r.Piezas(de_dias, otras, lambda datos, rama, lunes: self.sellos.append(("firma", lunes)), sella, self.fijos, self.firmadas, sella_canasta=sella_canasta)

    def corre(self, ahora=AHORA):
        return {x["id"]: x for x in r.corre(self.rama, self.piezas(), ahora)["fuentes"]}

    def archivos(self):
        return {str(x.relative_to(self.rama)): x.read_bytes() for x in self.rama.rglob("*") if x.is_file() and x.name != "estado.json"}

    def doc(self):
        return json.loads((self.rama / "cadenas.json").read_text(encoding="utf-8"))


@pytest.fixture
def mundo(carpeta, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: ([PAPA], []))
    monkeypatch.setattr(r.caras_hoy, "OTRAS", ())
    monkeypatch.setattr(r.cultivos_calendario, "firmas", dict)
    return Mundo(carpeta, tmp_path / "mundo")


def test_la_primera_ronda_lee_todo_y_deja_lo_que_va_en_la_rama(mundo):
    estado = mundo.corre()
    assert mundo.pedidos == [(r.INICIO, date(2026, 12, 31))] and [x["falla"] for x in estado.values()] == [None] * 13
    assert sorted(mundo.archivos()) == ["cadenas.json", "historia/bcrp-ipc/2026.csv", *(f"historia/{a}/2026.csv" for a in sorted([TEMPERATURA, *r.SIEA])), "partes/alzas.json", "partes/calendario.json", "partes/caras.json", "partes/diesel.json", "partes/flete.json", "partes/limites.json", "partes/limon-lluvia.json", "partes/riego.json", "partes/sustitutos.json"]


def test_el_documento_de_la_ronda_pasa_la_revision_y_el_estado_dice_hasta_cuando_llega_cada_cosa(mundo):
    estado = mundo.corre()
    assert (estado["siea"]["hasta"], estado["documento"]["hasta"], mundo.doc()["datosHasta"]) == ("2026-12-29", "2026-12-27", "2026-12-27")
    assert json.loads((mundo.rama / "estado.json").read_text(encoding="utf-8"))["schema"] == "tablero-cadenas-estado/1" and documento.revisa(mundo.rama / "cadenas.json") == ""


def test_de_los_departamentos_solo_lo_basico_y_del_origen_solo_los_cinco(mundo):
    """El Cusco está en el archivo de la fuente y de ahí no se pronostica nada. De Piura, solo lo que se come a diario: guardarlo todo multiplicaría la rama por ocho."""
    mundo.dice["siea-precio-ciudad"] += [(s, lugar, LUNES, 5.0, LUNES) for s, lugar in (("precio-consumidor.arroz", "20"), ("precio-consumidor.papa", "0302"), ("precio-consumidor.arandano", "20"), ("precio-mayor.arroz", "20"), ("precio-consumidor.arroz", "08"))]
    mundo.dice["siea-origen"].append(("origen.yuca", "15", LUNES, 5.0, LUNES))
    mundo.dice["siea-precio-lima"].append(("precio-mayor.yuca", "lima-mayor", LUNES, 5.0, LUNES))
    mundo.corre()
    assert {(k.serie, k.lugar) for k in r.historia(mundo.rama, "siea-precio-ciudad") if k.lugar != "15"} == {("precio-consumidor.arroz", "20"), ("precio-consumidor.papa", "0302")}
    assert {k.serie.split(".")[1] for k in r.historia(mundo.rama, "siea-origen")} == set(documento.ALIMENTOS)
    assert "precio-mayor.yuca" in {k.serie for k in r.historia(mundo.rama, "siea-precio-lima")}, "las reglas aprenden también de otros alimentos"


def test_lo_que_viene_con_el_codigo_cede_el_sitio_a_lo_que_trajo_la_ronda(mundo, monkeypatch):
    """También días después, cuando la fuente no trae nada nuevo y sus filas salen de la historia de la rama."""
    ident = r.limon_lluvia.COSECHA
    (mundo.fijos / f"{ident}.csv.gz").write_bytes(b"lo del codigo")
    fuente, p, vistas = Fuente(ident, "x", "x", lambda: "x", lambda: {"filas": {Clave("s", "PE", "2026-12-01"): Dato(7.0, "2026-12-11")}}, lambda d: "x", len), mundo.piezas(), []
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: vistas.append(_filas(datos / f"{ident}.csv.gz")) or ([PAPA], []))
    for cuando in (AHORA, AHORA + 2 * UN_DIA):
        r.corre(mundo.rama, p._replace(otras=[*p.otras, fuente]), cuando)
    assert vistas and all(v == [("s", "PE", date(2026, 12, 1), 7.0, date(2026, 12, 11))] for v in vistas)


def test_sin_nada_nuevo_la_segunda_ronda_solo_cambia_la_hora(mundo):
    mundo.corre()
    antes, hecho = mundo.archivos(), mundo.doc()["generado"]
    estado = mundo.corre(AHORA + timedelta(hours=3))
    assert mundo.archivos() == antes and len(mundo.pedidos) == 1 and estado["siea"]["revisado"] == "2026-12-31T18:00:00Z" and mundo.doc()["generado"] == hecho


def test_un_dia_nuevo_entra_con_el_dia_en_que_se_supo_y_lo_corregido_queda_anotado(mundo):
    """La fuente trae el 31, corrige la papa del 29 y deja de dar lo anterior a las cinco semanas, que ya no se le pide."""
    mundo.corre()
    papa = ("precio-mayor.papa", "lima-mayor")
    filas = mundo.dice["siea-precio-lima"]
    i = filas.index((*papa, date(2026, 12, 29), 3.0, date(2026, 12, 29)))
    filas[i] = (*papa, date(2026, 12, 29), 3.3, date(2026, 12, 29))
    filas.append((*papa, date(2026, 12, 31), 3.5, date(2026, 12, 31)))
    mundo.marca = "dos"
    estado = mundo.corre(AHORA + UN_DIA)
    assert mundo.pedidos[-1] == (date(2026, 11, 24), date(2027, 1, 1)) and estado["siea"]["falla"] is None
    guardado = r.historia(mundo.rama, "siea-precio-lima")
    assert guardado[Clave(*papa, "2026-12-31")] == Dato(3.5, "2027-01-01") and guardado[Clave(*papa, "2026-12-29")] == Dato(3.3, "2026-12-29")
    assert (mundo.rama / "revisiones.csv").read_text(encoding="utf-8") == "visto,archivo,serie,lugar,fecha,antes,ahora\n2027-01-01,siea-precio-lima,precio-mayor.papa,lima-mayor,2026-12-29,3,3.3\n"


def test_si_no_corrio_en_diez_dias_pide_desde_donde_se_quedo(mundo):
    mundo.corre()
    mundo.marca = "dos"
    mundo.corre(AHORA + 10 * UN_DIA)
    assert mundo.pedidos[-1][0] == date(2026, 12, 29) - r.REPASA


def test_manda_el_archivo_que_va_mas_atras(mundo):
    """Las ciudades informan tres veces por semana y llegan después que el mayorista."""
    mundo.dice["siea-precio-ciudad"] = [f for f in mundo.dice["siea-precio-ciudad"] if f[2] <= date(2026, 12, 23)]
    assert mundo.corre()["siea"]["hasta"] == "2026-12-23"
    mundo.marca = "dos"
    mundo.corre(AHORA + UN_DIA)
    assert mundo.pedidos[-1][0] == date(2026, 12, 23) - r.REPASA


class _Guarda:
    """El SIEA del mundo de prueba, con los precios de Lima solo de las series que se pidan."""

    def __init__(self, mundo):
        self.mundo, self.series = mundo, sorted({x[0] for x in mundo.dice["siea-precio-lima"]})[:2]

    def corre(self, cuantas, guarda, ahora):
        piezas, solo = self.mundo.piezas(), self.series[:cuantas]
        siea = piezas.de_dias[0]
        nueva = siea._replace(archivos={**siea.archivos, "siea-precio-lima": lambda k: k.serie in solo}, guarda=guarda)
        estado = r.corre(self.mundo.rama, piezas._replace(de_dias=[nueva, *piezas.de_dias[1:]]), ahora)
        return next(x["falla"] for x in estado["fuentes"] if x["id"] == "siea")

    def tiene(self, serie):
        return {k.fecha: d for k, d in r.historia(self.mundo.rama, "siea-precio-lima").items() if k.serie == serie}


def test_lo_que_se_empieza_a_guardar_entra_con_toda_su_historia_y_lo_demas_no_se_toca(mundo):
    """Pasó ensayando el lunes 4 de enero de 2027: los precios de 23 departamentos entraron con cinco semanas, y lo básico por departamento no se pudo sellar."""
    g = _Guarda(mundo)
    una, otra = g.series
    g.corre(1, "a", AHORA)
    antes, dice = g.tiene(una), mundo.dice["siea-precio-lima"]
    mundo.dice["siea-precio-lima"] = [(s, lugar, dia, v, p + int(s == una) * UN_DIA) for s, lugar, dia, v, p in dice]
    assert g.corre(2, "b", AHORA + UN_DIA) is None
    assert {dia: d.publicado for dia, d in g.tiene(otra).items()} == {str(x[2]): str(x[4]) for x in dice if x[0] == otra}, "con el día en que se publicó, y no con el de hoy"
    assert g.tiene(una) == antes


def test_con_la_misma_huella_se_pide_solo_lo_ultimo(mundo):
    g, desde = _Guarda(mundo), []
    for dia, huella in enumerate("abb"):
        mundo.marca = str(dia)
        g.corre(2, huella, AHORA + dia * UN_DIA)
        desde.append(mundo.pedidos[-1][0])
    assert desde[:2] == [r.INICIO] * 2 and desde[2] > r.INICIO


def test_si_la_lectura_entera_falla_queda_lo_que_habia(mundo, monkeypatch):
    g = _Guarda(mundo)
    g.corre(1, "a", AHORA)
    antes = g.tiene(g.series[0])
    monkeypatch.setattr(mundo, "lee", lambda desde, hoy: {})
    assert g.corre(2, "b", AHORA + UN_DIA)["detalle"] and g.tiene(g.series[0]) == antes


def test_la_huella_de_lo_que_se_guarda_cambia_con_los_kilos_de_un_departamento(monkeypatch):
    antes, pesos = r.que_guarda(), r.pronostico_canasta.pesos()
    assert antes == r.que_guarda()
    monkeypatch.setattr(r.pronostico_canasta, "pesos", lambda: {**pesos, "20": {**pesos["20"], "quinua": 1.0}})
    assert r.que_guarda() != antes


def test_se_guardan_los_frescos_que_dicen_si_una_ciudad_actualiza_su_precio_y_cambian_la_huella(monkeypatch):
    """Sin la yuca y el choclo de Pucallpa, que no están en su canasta, la ciudad parece menos quieta de lo que es y Ucayali sale con pronóstico."""
    guarda = {(a, donde) for donde in ("25", "0604", "08") for a in ("yuca", "choclo", "papa", "quinua") if r.SIEA["siea-precio-ciudad"](r.Clave(f"precio-consumidor.{a}", donde, "2026-12-28"))}
    assert guarda == {(a, donde) for donde in ("25", "0604") for a in ("yuca", "choclo", "papa")}, "de Cusco nada: no hay sus kilos"
    antes = r.que_guarda()
    monkeypatch.setattr(r.pronostico_canasta, "FRESCOS", ("papa",))
    assert r.que_guarda() != antes


def test_si_se_pierde_un_archivo_de_la_historia_se_lee_todo_otra_vez_aunque_la_fuente_diga_lo_mismo(mundo):
    mundo.corre()
    antes = mundo.archivos()
    shutil.rmtree(mundo.rama / "historia/siea-origen")
    mundo.corre(AHORA + timedelta(hours=3))
    assert mundo.pedidos[-1] == (r.INICIO, date(2026, 12, 31)) and mundo.archivos() == antes


def test_el_dia_de_hoy_esta_a_medio_informar_y_no_entra(mundo):
    for filas in mundo.dice.values():
        filas += [(s, lugar, date(2026, 12, 30), 9.0, dia) for s, lugar, dia, _, _ in filas if dia == date(2026, 12, 29)]
    mundo.lee = lambda desde, hoy: mundo.dice
    mundo.corre(AHORA - UN_DIA)
    assert {n["reciente"]["fecha"] for n in mundo.doc()["nodos"] if "reciente" in n} == {"2026-12-29"}


def test_lo_que_llega_cada_dia_manda_sobre_lo_que_viene_con_el_codigo(mundo):
    (mundo.firmadas / "diesel.json").write_text(json.dumps({"enlaces": [{"id": "viejo"}]}), encoding="utf-8")
    assert mundo.corre()["documento"]["falla"] is None


def test_las_otras_fuentes_se_leen_con_la_historia_ya_guardada(mundo):
    """Los caminos dicen qué parte de lo usual viene por cada vía: desde la primera ronda, y con lo que acaba de llegar."""
    vistas = []

    def lee():
        vistas.append(max(k.fecha for k in r.historia(mundo.rama, "siea-ingreso")))
        return {"respuestas": []}
    for cuantos in (0, 1):
        mundo.dice["siea-ingreso"] += [(s, lugar, date(2026, 12, 30), v, date(2026, 12, 31)) for s, lugar, dia, v, _ in mundo.dice["siea-ingreso"] if cuantos and dia == date(2026, 12, 29)]
        mundo.marca = str(cuantos)
        p = mundo.piezas()
        r.corre(mundo.rama, p._replace(otras=[p.otras[0], r.fuente_parte("vias", "MTC", "a diario", lambda: mundo.marca, lee, lambda d: "x")]), AHORA + cuantos * UN_DIA)
    assert vistas == ["2026-12-29", "2026-12-30"]


def test_entre_los_archivos_fijos_puede_haber_carpetas(mundo):
    (mundo.fijos / "partes").mkdir()
    assert mundo.corre()["documento"]["falla"] is None


def _falta_un_archivo(mundo):
    del mundo.dice["siea-origen"]


def _otra_unidad(mundo):
    mundo.dice["siea-ingreso"] = [(s, lugar, dia, v * 1000, p) for s, lugar, dia, v, p in mundo.dice["siea-ingreso"]]


def _falta_un_alimento(mundo):
    mundo.dice["siea-precio-lima"] = [f for f in mundo.dice["siea-precio-lima"] if f[0] != "precio-mayor.tomate"]


@pytest.mark.parametrize(("rompe", "dice"), [
    (_falta_un_archivo, "no trajo siea-origen"), (_otra_unidad, "multiplicada por 1000"), (_falta_un_alimento, "dejó de dar precio-mayor.tomate")])
def test_lo_que_no_se_entiende_no_cambia_nada_y_dice_desde_cuando(mundo, rompe, dice):
    mundo.corre()
    antes = mundo.archivos()
    rompe(mundo)
    mundo.marca = "dos"
    estado = mundo.corre(AHORA + UN_DIA)
    cambian = {"cadenas.json", "partes/limon-lluvia.json"}  # esta empieza el 1 de enero con el año nuevo, llegue algo o no
    despues = {k: v for k, v in mundo.archivos().items() if k not in cambian}
    assert despues == {k: v for k, v in antes.items() if k not in cambian} and dice in estado["siea"]["falla"]["detalle"] and estado["siea"]["hasta"] == "2026-12-29"
    assert estado["documento"]["falla"] is None, "con lo de ayer se sigue armando"
    assert mundo.corre(AHORA + 2 * UN_DIA)["siea"]["falla"]["desde"] == "2027-01-01T15:00:00Z"


def test_una_fuente_caida_no_frena_a_las_otras(mundo):
    mundo.corre()

    def no_responde():
        raise Falla("caida", "x, HTTP 503")
    p = mundo.piezas()
    p = p._replace(de_dias=[p.de_dias[0]._replace(marca=no_responde), p.de_dias[1]])
    mundo.marca = "dos"
    estado = {x["id"]: x for x in r.corre(mundo.rama, p, AHORA + UN_DIA)["fuentes"]}
    assert estado["siea"]["falla"]["causa"] == "caida" and estado["diesel"]["leido"] == "2027-01-01T15:00:00Z"


def test_sin_historia_no_hay_documento_y_se_dice_cual_falta(mundo):
    del mundo.dice["siea-origen"]
    estado = mundo.corre()
    assert "todavía no hay historia de siea" in estado["documento"]["falla"]["detalle"] and not (mundo.rama / "cadenas.json").exists()


def test_la_nasa_puede_rehacer_todas_sus_semanas_y_el_midagri_no(mundo):
    mundo.corre()
    mundo.noches, mundo.clima = [(s, lugar, dia, v + 1, p) for s, lugar, dia, v, p in mundo.noches], "dos"
    mundo.dice["siea-ingreso"] = [(s, lugar, dia, v * 1.1, p) for s, lugar, dia, v, p in mundo.dice["siea-ingreso"]]
    mundo.marca = "dos"
    estado = mundo.corre(AHORA + UN_DIA)
    assert estado["temperatura"]["falla"] is None and "corrigió" in estado["siea"]["falla"]["detalle"]
    assert {c.valor for k, c in r.historia(mundo.rama, TEMPERATURA).items() if k.serie == calor.SERIE and k.fecha == "2026-12-21"} == {21.0}


def test_lo_de_hoy_reemplaza_a_lo_que_traia_la_medida_y_solo_en_su_vinculo():
    """La medida se hizo hace meses, con lo que llovía entonces (99)."""
    medida = {"efecto": {}, "hoy": {"parte": 99}}
    enlaces = [{"de": "lluvia", "a": "abasto-papa", **medida}, {"de": "lluvia", "a": "abasto-limon", **medida}, {"de": "vias", "a": "abasto-papa", **medida}, {"de": "lluvia", "a": "precio-papa"}]
    sale = r.con_lo_de_hoy({"enlaces": enlaces}, {"lluvia>abasto-papa": {"parte": 7}, "lluvia>precio-papa": {"parte": 7}})["enlaces"]
    assert [e.get("hoy") for e in sale] == [{"parte": 7}, None, None, None], "sin medida no hay de qué decir lo de hoy"


@pytest.mark.parametrize("falla", [FileNotFoundError("lluvia"), ValueError("ninguna semana con sus 66 lugares")])
def test_si_la_lluvia_no_llega_no_se_dice_la_de_otro_dia(monkeypatch, tmp_path, falla):
    monkeypatch.setattr(r.efectos_hoy, "hoy_de_la_lluvia", lambda datos, corte: {"papa": {"parte": corte.day}})
    assert r._lluvia_de_hoy(tmp_path, date(2026, 12, 30)) == {"lluvia>abasto-papa": {"parte": 30}, "lluvia>precio-papa": {"parte": 30}}

    def no_llega(datos, corte):
        raise falla
    monkeypatch.setattr(r.efectos_hoy, "hoy_de_la_lluvia", no_llega)
    assert r._lluvia_de_hoy(tmp_path, date(2026, 12, 30)) == {}


def test_una_fuente_que_puede_faltar_no_impide_el_documento(mundo, monkeypatch):
    def vacia(desde, hasta):
        return {"lluvia": []}
    monkeypatch.setattr(r, "_lluvia_de_hoy", lambda datos, corte: {"lluvia>abasto-papa": {"parte": corte.day}})
    monkeypatch.setattr(r, "con_lo_de_hoy", lambda doc, hoy: {**doc, "datosHasta": f"{hoy}"})
    monkeypatch.setattr(r, "publica", lambda rama, doc: None)
    p = mundo.piezas()
    p = p._replace(de_dias=[*p.de_dias, r.DeDias("lluvia", "NASA", "a diario", lambda: "x", vacia, {"lluvia": lambda k: True}, hace_falta=False)])
    estado = {x["id"]: x for x in r.corre(mundo.rama, p, AHORA)["fuentes"]}
    assert "vino sin filas" in estado["lluvia"]["falla"]["detalle"] and estado["documento"]["falla"] is None
    assert estado["documento"]["hasta"] == "{'lluvia>abasto-papa': {'parte': 30}}", "lo que llovió hasta ayer"


def test_sin_la_temperatura_la_primera_vez_no_hay_documento(mundo):
    mundo.noches = []
    estado = mundo.corre()
    assert "vino sin filas" in estado["temperatura"]["falla"]["detalle"] and "todavía no hay historia de temperatura" in estado["documento"]["falla"]["detalle"]


def test_lo_que_aguanta_cada_cultivo_se_mira_con_lo_que_se_sabia_ayer_y_si_falla_queda_lo_de_antes_con_su_fecha(mundo, monkeypatch):
    """Una estación que falta no puede congelar los precios ni las vías."""
    cortes, salen = [], []
    papa = [PAPA, {**PAPA, "regla": "papa-agua", "hasta": None}, {**PAPA, "regla": "papa-dia", "hasta": "2026-12-20"}]
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: cortes.append((corte, (datos / calor.TEMPERATURA).exists())) or (papa, []))
    monkeypatch.setattr(r, "publica", lambda rama, doc: salen.append(doc["limites"]))
    assert mundo.corre()["limites"]["hasta"] == "2026-12-27"
    assert (cortes, salen) == ([(date(2026, 12, 30), True)], [papa])

    def falta(datos, corte):
        raise ValueError("ninguna semana tiene temperatura de la mitad de los lugares")
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", falta)
    estado = mundo.corre(AHORA + UN_DIA)
    assert "de la mitad de los lugares" in estado["limites"]["falla"]["detalle"] and estado["limites"]["hasta"] == "2026-12-27"
    assert estado["documento"]["falla"] is None and salen == [papa, papa]


def test_una_provincia_que_calla_queda_dicha_y_lo_demas_sigue_al_dia(mundo, monkeypatch):
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: ([PAPA], ["Islay"]))
    for cuando in (AHORA, AHORA + UN_DIA):
        estado = mundo.corre(cuando)
    renglon = estado["limites"]
    assert (renglon["hasta"], renglon["revisado"][:10], renglon["falla"]["desde"][:10]) == ("2026-12-27", "2027-01-01", "2026-12-31")
    assert renglon["falla"]["detalle"] == "sin temperatura de las cuatro semanas hasta el 2026-12-27: Islay"
    assert mundo.doc()["limites"] == [PAPA] and estado["documento"]["falla"] is None


def _barranca_cortada(mundo):
    corte = {"via": "PE-1N", "lugar": "1502", "km": "180", "desde": "2026-12-28", "que": "huaico"}
    (mundo.firmadas / "caminos.json").write_text(json.dumps({"caminos": [{"nodo": "abasto-papa", "fecha": "2026-12-30", "origenes": [
        {"lugar": "1502", "nombre": "Barranca", "parte": 100, "cortes": [corte], "desvio": "abierto"}]}]}), encoding="utf-8")


def test_la_ronda_dice_cuanto_pone_el_diesel_y_cuanto_mas_gasta_quien_da_la_vuelta(mundo):
    _barranca_cortada(mundo)
    estado = mundo.corre()
    assert (estado["flete"]["falla"], estado["flete"]["hasta"], estado["documento"]["falla"]) == (None, "2026-12-30", None)
    assert mundo.doc()["caminos"][0]["origenes"][0]["viaje"] == {
        "km": 200, "kmLarga": 300, "antes": {"fecha": "2026-02-04", "valor": 14.0}, "hoy": {"fecha": "2026-12-30", "valor": 21.0},
        "pct": {"via": 50, "diesel": 50, "extra": 25, "juntos": 125}, "centimos": {"via": [0.4, 1.7], "diesel": [0.4, 1.7], "juntos": [1.1, 4.1]}}
    assert {e["evidencia"] for e in mundo.doc()["enlaces"] if e["de"] == "diesel"} == {"cuenta"}


def test_sin_el_diesel_no_hay_vuelta_y_la_pagina_sigue(mundo):
    _barranca_cortada(mundo)
    mundo.diesel = {"respuestas": []}
    estado = mundo.corre()
    assert "no trae el precio del diésel" in estado["flete"]["falla"]["detalle"] and estado["documento"]["falla"] is None
    assert "viaje" not in mundo.doc()["caminos"][0]["origenes"][0] and {e["evidencia"] for e in mundo.doc()["enlaces"] if e["de"] == "diesel"} == {"sin-dato"}


def _salta(mundo):
    """El tomate cuesta 5 soles todos los días y 15 desde el 28 de diciembre."""
    suyos = {"precio-mayor.tomate": lambda dia: 15.0 if dia >= date(2026, 12, 28) else 5.0}
    mundo.dice["siea-precio-lima"] = [(s, lugar, dia, suyos.get(s, lambda _, v=v: v)(dia), p) for s, lugar, dia, v, p in mundo.dice["siea-precio-lima"]]


def test_un_alza_de_golpe_sale_con_su_dia_y_el_limon_con_sus_seis_anos(mundo):
    _salta(mundo)
    estado = mundo.corre()
    (aviso,), (limon,) = mundo.doc()["avisos"], mundo.doc()["repeticiones"]
    assert (aviso["id"], aviso["salto"], aviso["desde"], aviso["hasta"]) == ("alza-tomate", {"fecha": "2026-12-28", "veces": 3.0}, "2026-12-29", "2027-01-05") and estado["alzas"]["hasta"] == "2026-12-29"
    assert [a["ano"] for a in limon["anos"]] == [2001, 2002, 2008, 2012, 2017, 2023] and estado["limon-lluvia"]["hasta"] == "2026-12-27"


def test_lo_que_se_come_en_lugar_de_la_papa_sale_y_se_va_solo(mundo, monkeypatch):
    """Llegaron 119 toneladas por semana y lo usual eran 500. Las otras cuestan la cuarta parte y de las dos raíces llegan 238: con las calorías de cada una, bastaría que llegaran 526. La página lo revisa entera."""
    monkeypatch.setattr(sustitutos, "_lo_usual", lambda papa, cuatro, lleva: 500.0)
    estado = mundo.corre()
    (x,) = mundo.doc()["sustitutos"]
    assert estado["documento"]["falla"] is None and estado["sustitutos"]["hasta"] == x["hasta"] == "2026-12-27"
    assert "bastaría que llegaran 500, pero" in x["frases"]["falta"] and x["frases"]["olluco"] is None
    monkeypatch.setattr(sustitutos, "_lo_usual", lambda papa, cuatro, lleva: 120.0)
    mundo.corre()
    assert mundo.doc()["sustitutos"] == []


def test_el_canal_sin_agua_sale_y_se_va_solo_a_los_cinco_dias(mundo, monkeypatch):
    """Lo último medido es del 29 de diciembre. El 4 de enero ya no está, aunque la etapa deje de correr; la historia que trae la ronda manda sobre la que viene con el código."""
    arma = r.datos_riego.arma
    monkeypatch.setattr(r.datos_riego, "arma", lambda datos, hoy: arma(datos, hoy, "otro programa"))
    estado = mundo.corre()
    (x,) = mundo.doc()["riego"]
    assert (x["bajo"]["desde"], estado["riego"]["hasta"], estado["documento"]["falla"]) == ("2026-12-08", "2026-12-29", None)

    def falta(datos, hoy):
        raise ValueError("x")
    monkeypatch.setattr(r.datos_riego, "arma", falta)
    salen = []
    for dia in (3, 4):
        assert mundo.corre(datetime(2027, 1, dia, 15, tzinfo=timezone.utc))["riego"]["falla"]
        salen.append(len(mundo.doc()["riego"]))
    assert salen == [1, 0]


@pytest.mark.parametrize(("pieza", "etapa"), [("alzas", "alzas"), ("limon_lluvia", "limon-lluvia"), ("sustitutos", "sustitutos"), ("datos_riego", "riego"), ("caras_hoy", "caras"), ("cultivos_calendario", "calendario")])
def test_si_una_falla_la_otra_y_la_pagina_siguen(mundo, monkeypatch, pieza, etapa):
    def falta(datos, corte):
        raise ValueError("falta volver a contar")
    monkeypatch.setattr(getattr(r, pieza), "arma", falta)
    estado = mundo.corre()
    assert {i for i, x in estado.items() if x["falla"]} == {etapa} and "falta volver a contar" in estado[etapa]["falla"]["detalle"] and mundo.doc()["nodos"]


_SENAMHI = {"institucion": "SENAMHI", "url": "https://ejemplo.pe"}
DEL_ANO = {"alimento": "tomate", "regla": "tomate-cuajado", "riesgo": "días de más de 25 °C", "evidencia": "cuenta", "firma": "otro programa", "fuente": _SENAMHI, "estimada": _SENAMHI, "hasta": "2026-12-27",
           "ano": 2027, "caminos": ["1998", "1983", "largo"], "anos": [[[1, 1998]], [[1, 1983]], [[1, 1983], [9, 2015]]], "piso": "Hasta marzo, el mar estaría más caliente que en 1983 y en 1998.", "sobre": [[1.0] * 12] * 3,
           "lugares": [{"lugar": "1401", "nombre": "Chiclayo", "manda": 40.0, "pasa": ["1983", "largo"]}], "otros": 60.0,
           "siembras": [{"siembra": "2027-04", "riesgo": ["2027-06", "2027-08"], "cosecha": "2027-09", "decidida": False, "parte": 4.0, "mes": 8.0, "siempre": 0, "da": [{"pasa": 0}, {"pasa": 12}, {"pasa": 25}]}],
           "entonces": {"fuente": _SENAMHI, "anos": [{"ano": "1998", "pct": [-21], "ha": None}]}}


def _con_la_tabla_del_enfen(mundo):
    shutil.copyfile(cadenas_refresca.FIRMADAS / "duracion.json", mundo.firmadas / "duracion.json")


def test_el_calendario_firmado_llega_al_documento_y_sin_firma_o_sin_la_tabla_del_enfen_va_vacio(mundo, monkeypatch):
    assert mundo.corre()["calendario"]["hasta"] == "2026-12-30" and mundo.doc()["calendario"] == []
    pedidos = []
    monkeypatch.setattr(r.cultivos_calendario, "arma", lambda datos, corte: pedidos.append(corte) or ([DEL_ANO], []))
    mundo.corre()
    assert mundo.doc()["calendario"] == []
    _con_la_tabla_del_enfen(mundo)
    estado = mundo.corre()
    assert mundo.doc()["calendario"] == [DEL_ANO] and estado["calendario"] | {"hasta": "2026-12-27", "falla": None} == estado["calendario"] and estado["documento"]["falla"] is None and {*pedidos} == {date(2026, 12, 30)}


def test_el_limon_sin_ano_ni_fecha_pasa_la_ronda_entera_con_los_demas_y_no_dice_hasta_cuando_se_leyo(mundo, monkeypatch):
    """El 2 de enero de 2027 la ronda de verdad se cayó ahí dos veces, al armar el documento y al escribir el estado: cada parte pasaba sola."""
    _con_la_tabla_del_enfen(mundo)
    limon = {"alimento": "limon", **{k: DEL_ANO[k] for k in ("firma", "fuente", "entonces")}}
    monkeypatch.setattr(r.cultivos_calendario, "arma", lambda datos, corte: ([DEL_ANO, limon], []))
    estado = mundo.corre()
    assert mundo.doc()["calendario"] == [DEL_ANO, limon] and (estado["calendario"]["hasta"], estado["calendario"]["falla"], estado["documento"]["falla"]) == ("2026-12-27", None, None)


def test_un_alimento_del_calendario_al_que_le_falta_un_lugar_se_dice_y_los_otros_siguen(mundo, monkeypatch):
    _con_la_tabla_del_enfen(mundo)
    monkeypatch.setattr(r.cultivos_calendario, "arma", lambda datos, corte: ([DEL_ANO], ["papa: sin Huaral"]))
    suyo = mundo.corre()["calendario"]
    assert mundo.doc()["calendario"] == [DEL_ANO] and "papa: sin Huaral" in suyo["falla"]["detalle"] and suyo["hasta"] == "2026-12-27"


CARA = {"id": "papa", "nodo": "precio-papa", "evidencia": "cuenta", "firma": "otro programa", "hecha": "2026-12-01", "fuentes": [{"institucion": "MIDAGRI", "url": "https://x.pe"}], "desde": "2026-12-07", "seisMeses": "2027-06-07",
        "hasta": "2026-12-27", "todas": {"casos": 50, "usualOMenos": 26, "alDoble": 7}, "lentas": {"casos": 20, "hastaUnCuarto": 13, "alDoble": 3, "aLosTresMeses": 1.5}, "conNino": {"casos": 23, "usualOMenos": 11},
        "frases": {"todas": "Otras 50 veces, la mitad ya costaba lo de siempre, y 7 seguían al doble.", "lentas": "De las 20, 13 costaban poco más, y 3 seguían al doble. A los tres meses, 1,5 veces.", "ultimas": "Apio y caigua, más.", "nino": "En 23 de las 50 había El Niño, y 11 volvieron."}}


def _papa_a_un_sol_hasta_2025(mundo):
    """La página tiene contra qué ver que hoy sigue cara."""
    papas = sorted({f[0] for f in mundo.dice["siea-precio-lima"] if ".papa" in f[0]})
    mundo.dice["siea-precio-lima"] += [(s, "lima-mayor", date(anio, 10, 1) + n * UN_DIA, 1.0, date(anio, 12, 31)) for s in papas for anio in range(2021, 2026) for n in range(92)]
    (como, dato), = mundo.ipc.items()
    mundo.ipc |= {como._replace(fecha=f"{anio}-{m:02d}-01"): dato for anio in range(2021, 2027) for m in range(1, 13)}


@pytest.mark.parametrize(("error", "quedan"), [(caras_hoy.YaNoCabe, 0), (ValueError, 1)])
def test_si_este_ano_no_se_parece_la_frase_se_borra_y_con_otra_falla_queda(mundo, monkeypatch, error, quedan):
    """Si este año lo desmiente, dejarla dos semanas más sería peor que no decir nada. Las dos se ven en el estado."""
    _papa_a_un_sol_hasta_2025(mundo)
    monkeypatch.setattr(r.caras_hoy, "arma", lambda datos, corte: {"caras": [CARA]})
    assert mundo.corre()["documento"]["falla"] is None and len(mundo.doc()["caras"]) == 1

    def falla(datos, corte):
        raise error("no cabe")
    monkeypatch.setattr(r.caras_hoy, "arma", falla)
    estado = mundo.corre()
    assert "no cabe" in estado["caras"]["falla"]["detalle"] and estado["documento"]["falla"] is None and len(mundo.doc()["caras"]) == quedan


def test_un_aviso_que_se_quedo_en_la_rama_se_va_solo_cuando_pasa_su_semana(mundo, monkeypatch):
    """La etapa deja de correr el día siguiente: lo que había dejado vale hasta el 5 de enero, y el 6 ya no sale, sin que nadie lo borre."""
    _salta(mundo)
    mundo.corre()

    def falta(datos, corte):
        raise ValueError("x")
    monkeypatch.setattr(r.alzas, "arma", falta)
    salen = []
    for dia in (5, 6):
        assert mundo.corre(datetime(2027, 1, dia, 15, tzinfo=timezone.utc))["documento"]["falla"] is None
        salen.append(len(mundo.doc()["avisos"]))
    assert salen == [1, 0] and (mundo.rama / "partes" / "alzas.json").exists()


def _enero(filas):
    """Las semanas del 4 al 31, cada una igual a la última entera de diciembre."""
    ultima = [f for f in filas if date(2026, 12, 21) <= f[2] <= date(2026, 12, 27)]
    return [(s, lugar, dia + n * 7 * UN_DIA, v, dia + n * 7 * UN_DIA) for n in range(2, 6) for s, lugar, dia, v, _ in ultima]


def test_si_el_clima_y_el_sello_callan_un_mes_los_precios_siguen_y_lo_caducado_no_sale(mundo):
    """Casi todos los eneros calla alguna fuente. La revisión rechaza el documento entero por un solo pronóstico o una temperatura de hace más de dos semanas."""
    shutil.copyfile(cadenas_refresca.FIRMADAS / "pronosticos.json", mundo.firmadas / "pronosticos.json")
    mundo.corre()
    assert len(mundo.doc()["pronosticos"]) > 9 and mundo.doc()["limites"] == [PAPA]
    mundo.dice = {a: [*filas, *_enero(filas)] for a, filas in mundo.dice.items()}
    salen = []
    for dia in (24, 31):
        mundo.marca = f"{dia} de enero"
        assert mundo.corre(datetime(2027, 1, dia, 5, tzinfo=timezone.utc))["documento"]["falla"] is None
        salen.append((mundo.doc()["datosHasta"], len(mundo.doc()["pronosticos"]) > 9, mundo.doc()["limites"]))
    assert salen == [("2027-01-17", True, []), ("2027-01-24", False, [])], "el 24 de enero cerró la última semana del pronóstico"


@pytest.mark.parametrize("falla", [ValueError("x"), RuntimeError("no converge"), ZeroDivisionError("x"), subprocess.TimeoutExpired("node", 60)])
def test_una_etapa_que_falla_no_se_lleva_el_estado_y_un_nombre_mal_escrito_si(falla):
    def hace():
        raise falla
    assert type(falla).__name__ in r.etapa("x", "X", None, hace, AHORA)["falla"]["detalle"]
    with pytest.raises(NameError):
        r.etapa("x", "X", None, lambda: no_existe, AHORA)  # noqa: F821


def test_un_documento_que_no_pasa_no_reemplaza_al_que_hay(mundo, monkeypatch):
    """Roto de raíz, y no por una parte: un precio sin unidad."""
    mundo.corre()
    antes, arma = mundo.doc(), r.documento.arma
    monkeypatch.setattr(r.documento, "arma", lambda *a: (d := arma(*a)) | {"nodos": [{**n, "unidad": ""} for n in d["nodos"]]})
    estado = mundo.corre(AHORA + timedelta(hours=3))
    assert mundo.doc() == antes and "K2: " in estado["documento"]["falla"]["detalle"] and not (mundo.rama / "cadenas.nuevo").exists()
    assert mundo.corre(AHORA + timedelta(hours=6))["documento"]["falla"]["desde"] == "2026-12-31T18:00:00Z"
    monkeypatch.undo()
    assert mundo.corre(AHORA + timedelta(hours=9))["documento"]["falla"] is None


def test_una_parte_que_viene_con_el_codigo_y_ya_no_pasa_sale_sola_y_el_renglon_del_documento_dice_cual(mundo):
    """El 1 de enero de 2027 una palabra de la parte de El Niño rompió K12: como venía con el código, se quedaba con los precios del día anterior la página entera."""
    (mundo.firmadas / "efectos.json").write_text(json.dumps({"enlaces": [{"id": "x", "de": "calor", "a": "abasto-papa", "signo": -1, "evidencia": "efecto"}]}), encoding="utf-8")
    estado = mundo.corre()
    assert "x" not in [e["id"] for e in mundo.doc()["enlaces"]] and "«efectos» K3: el vínculo «x»" in estado["documento"]["falla"]["detalle"] and estado["documento"]["hasta"]
    (mundo.firmadas / "efectos.json").unlink()
    assert mundo.corre(AHORA + timedelta(hours=3))["documento"]["falla"] is None


ROTA = {**PAPA, "estudio": {}}


def _sube_el_jueves(mundo):
    """El 31 de diciembre todo cuesta el doble que el 29."""
    nuevo = [(s, lugar, date(2026, 12, 31), v * 2, date(2026, 12, 31)) for s, lugar, d, v, _ in mundo.dice["siea-precio-lima"] if d == date(2026, 12, 29)]
    mundo.dice["siea-precio-lima"], mundo.marca = [*mundo.dice["siea-precio-lima"], *nuevo], "dos"


def _fallan(estado):
    return {i: x["falla"]["detalle"][:3] for i, x in estado.items() if x["falla"]}


def _nodo(doc, ident):
    return next(n for n in doc["nodos"] if n["id"] == ident)


def test_una_parte_que_la_revision_rechaza_sale_sola_y_vuelve_cuando_se_arregla(mundo, monkeypatch):
    """El calendario corrido a marzo de 2027: una provincia sin temperatura rompía K13 y los precios se quedaban en los del 27 de diciembre."""
    mundo.corre()
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: ([ROTA], []))
    _sube_el_jueves(mundo)
    estado, doc = mundo.corre(AHORA + UN_DIA), mundo.doc()
    assert _fallan(estado) == {"limites": "K13"}
    assert (doc["limites"], _nodo(doc, "precio-papa")["reciente"]["fecha"]) == ([], "2026-12-31")
    assert _nodo(doc, "diesel")["hoy"] == DIESEL["hoy"], "las otras partes se quedan"
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: ([PAPA], []))
    monkeypatch.setattr(r.caras_hoy, "OTRAS", ())
    assert mundo.corre(AHORA + 2 * UN_DIA)["limites"]["falla"] is None and mundo.doc()["limites"] == [PAPA]


_SALE = {f"p{n:02d}": float(v) for n, v in zip((5, 10, 25, 50, 75, 90, 95), (-4, -2, 0, 1, 3, 6, 8))}
BASICO = sello.a_la_pantalla("20", _SALE, "", sello.firma_de(sello.FIRMA), date(2026, 12, 28))
PRONOSTICO = {"nodo": "precio-papa", "corte": "2026-12-27", "modelo": "ultimo", "clase": "simple", "semanas": [{"fecha": "2027-01-03", "base": 3, **{k: v + 9 for k, v in _SALE.items()}}],
              "acierto": {"origenes": 104, "mejora": 0, "li95": 0, "ls95": 0, "cobertura80": 80}, "publicable": False, "motivo": "falta firmarlo"}


@pytest.mark.parametrize(("roto", "falla", "quedan"), [
    ({"canasta": {"basicos": [{**BASICO, "pasa": 0.2}]}}, {"canasta": "K17"}, (["precio-papa"], [])), ({"pronosticos": {"pronosticos": [{**PRONOSTICO, "modelo": ""}]}}, {"pronostico": "K7:"}, ([], ["Piura"]))])
def test_si_la_pagina_rechaza_lo_basico_los_precios_salen_y_al_reves(mundo, roto, falla, quedan):
    mundo.corre(_a_las(5, date(2026, 12, 28)))
    for nombre, parte in {"canasta": {"basicos": [BASICO]}, "pronosticos": {"pronosticos": [PRONOSTICO]}, **roto}.items():
        (mundo.rama / "partes" / f"{nombre}.json").write_text(json.dumps(parte), encoding="utf-8")
    assert _fallan(mundo.corre()) == falla
    assert ([p["nodo"] for p in mundo.doc()["pronosticos"]], [b["nombre"] for b in mundo.doc()["basicos"]]) == quedan


def test_dos_partes_rotas_salen_las_dos_y_lo_que_llega_de_una_fuente_se_vuelve_a_pedir(mundo, monkeypatch):
    monkeypatch.setattr(r.cultivos_pantalla, "arma_con_los_que_hay", lambda datos, corte: ([ROTA], []))
    mundo.diesel = {"nodos": [{**DIESEL, "unidad": ""}]}
    estado = mundo.corre()
    assert _fallan(estado) == {"diesel": "K2:", "limites": "K13"}
    assert estado["diesel"]["marca"] is None and [n["id"] for n in mundo.doc()["nodos"] if n["grupo"] == "precio"]
    mundo.diesel = {"nodos": [DIESEL]}
    assert mundo.corre(AHORA + timedelta(hours=3))["diesel"]["falla"] is None


# --- El lunes ---------------------------------------------------------------------------------------------------------------

def _a_las(hora, dia=date(2027, 1, 4)):
    return datetime(dia.year, dia.month, dia.day, 5, 20, tzinfo=timezone.utc) + timedelta(hours=hora)


LUNES_4, MARTES_5, MIERCOLES_6 = (date(2027, 1, n) for n in (4, 5, 6))


def test_el_pronostico_se_sella_una_vez_el_lunes_desde_las_cuatro_de_lima_y_antes_se_revisa_su_firma(mundo):
    for hora, dia in ((3, LUNES_4), (4, LUNES_4), (8, LUNES_4), (9, MARTES_5), (9, MIERCOLES_6)):
        estado = mundo.corre(_a_las(hora, dia))
    assert _pasos(mundo) == ["firma", "pronostico", "canasta"] and mundo.sellos[0][1] == mundo.sellos[1][0] == mundo.sellos[2][1] == LUNES_4 and {"siea-precio-lima.csv.gz", "bcrp-ipc.csv.gz", calor.HECTAREAS} <= set(mundo.sellos[1][1])
    assert all((estado[x]["hasta"], estado[x]["revisado"]) == ("2027-01-04", "2027-01-04T09:20:00Z") for x in ("firma", "pronostico", "canasta"))


def test_los_sellos_hechos_a_mano_llegan_a_la_rama_y_no_reemplazan_a_los_suyos(mundo):
    """El del 4 de enero se hizo antes de que existiera la rama: ese lunes ya no se sella otra vez."""
    for carpeta, dice in ((mundo.fijos, "a mano"), (mundo.rama, "de la rama")):
        (carpeta / "sellos").mkdir()
        (carpeta / "sellos" / "2026-12-28.json").write_text(dice, encoding="utf-8")
    (mundo.fijos / "sellos" / "2027-01-04.json").write_text("a mano", encoding="utf-8")
    mundo.corre(_a_las(5))
    assert {x.name: x.read_text("utf-8") for x in (mundo.rama / "sellos").iterdir()} == {"2026-12-28.json": "de la rama", "2027-01-04.json": "a mano"} and mundo.sellos == [("firma", LUNES_4), ("canasta", LUNES_4)]


def _sin_sellar(mundo, cual="sella"):
    def no_sella(*_):
        raise ValueError("la fuente viene atrasada")
    return mundo.piezas()._replace(**{cual: no_sella})


def _pasos(mundo):
    return [x[0] if isinstance(x[0], str) else "pronostico" for x in mundo.sellos]


@pytest.mark.parametrize(("pieza", "falla", "sale"), [("sella", "pronostico", "canasta"), ("sella_canasta", "canasta", "pronostico")])
def test_un_sello_que_falla_se_intenta_otra_vez_y_el_otro_ni_espera_ni_se_repite(mundo, pieza, falla, sale):
    fuentes = r.corre(mundo.rama, _sin_sellar(mundo, pieza), _a_las(5))["fuentes"]
    assert [x["id"] for x in fuentes if x["falla"]] == [falla] and _pasos(mundo) == ["firma", sale]
    assert mundo.corre(_a_las(8))[falla]["falla"] is None and _pasos(mundo) == ["firma", sale, "firma", falla]


@pytest.mark.parametrize(("hora", "dia", "sella"), [(2, MARTES_5, True), (23, MARTES_5, True), (0, MIERCOLES_6, False), (5, MIERCOLES_6, False)])
def test_un_sello_que_no_salio_se_intenta_hasta_el_martes_y_despues_queda_dicho(mundo, hora, dia, sella):
    for h in (5, 8):
        r.corre(mundo.rama, _sin_sellar(mundo), _a_las(h, LUNES_4))
    mundo.sellos.clear()
    pronostico = mundo.corre(_a_las(hora, dia))["pronostico"]
    assert [x[0] for x in mundo.sellos] == (["firma", LUNES_4] if sella else []) and (pronostico["falla"] is None) == sella
    if not sella:
        assert "viene atrasada" in pronostico["falla"]["detalle"] and pronostico["falla"]["desde"] == "2027-01-04T10:20:00Z"


def test_lo_que_hace_la_ronda_no_cuenta_como_una_fuente_que_respondio(mundo):
    """Con todas las fuentes caídas y el sello hecho, la ronda no salió bien (``cadenas_refresca.sirve``)."""
    p = mundo.piezas()
    assert {*mundo.corre(_a_las(5))} - {f.id for f in [*p.de_dias, *p.otras]} == r.PROPIAS


def test_si_la_firma_no_se_puede_revisar_se_sella_igual(mundo):
    """La firma anterior vence sola; un lunes sin sello no se recupera."""
    def no_firma(*_):
        raise ValueError("faltan sellos")
    estado = {x["id"]: x for x in r.corre(mundo.rama, mundo.piezas()._replace(firma=no_firma), _a_las(5))["fuentes"]}
    assert "faltan sellos" in estado["firma"]["falla"]["detalle"] and estado["pronostico"]["hasta"] == "2027-01-04"


# --- La historia ------------------------------------------------------------------------------------------------------------

def test_la_historia_va_por_anio_y_solo_cambia_el_que_cambio(tmp_path):
    filas = {Clave("a.papa", "15", f"{x}-12-31"): Dato(x / 1000, f"{x + 1}-01-01") for x in (2025, 2026)}
    assert r.guarda(tmp_path, "uno", filas) == ["2025", "2026"] and r.historia(tmp_path, "uno") == filas
    assert r.guarda(tmp_path, "uno", filas | {Clave("a.papa", "15", "2026-12-30"): Dato(1.0, "2026-12-31")}) == ["2026"]
    (tmp_path / "historia/uno/2025.csv").write_text("otra,cosa\n", encoding="utf-8")
    with pytest.raises(ValueError, match="historia/uno/2025.csv"):
        r.historia(tmp_path, "uno")


def test_lo_retirado_queda_anotado_sin_valor(tmp_path):
    r.anota(tmp_path, [("uno", Cambio(Clave("a.papa", "15", "2026-12-30"), 2.5, None))], date(2027, 1, 1))
    r.anota(tmp_path, [], date(2027, 1, 2))
    r.anota(tmp_path, [("uno", Cambio(Clave("a.papa", "15", "2026-12-31"), 1, 2))], date(2027, 1, 3))
    assert (tmp_path / "revisiones.csv").read_text(encoding="utf-8").splitlines()[1:] == ["2027-01-01,uno,a.papa,15,2026-12-30,2.5,", "2027-01-03,uno,a.papa,15,2026-12-31,1,2"]
