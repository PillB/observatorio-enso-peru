"""Una ronda entera sin red: qué se guarda, qué se publica y qué pasa cuando cada pieza falla. La fuente de mentira lee los archivos de la fixture del documento."""
from __future__ import annotations

import csv
import gzip
import json
import shutil
from datetime import date, datetime, timedelta, timezone

import pytest

pytest.importorskip("numpy")

from test_cadenas_documento import AHORA, LUNES, carpeta  # noqa: E402, F401 — fixture

from enso.cadenas import calor, documento  # noqa: E402
from enso.cadenas import ronda as r  # noqa: E402
from enso.cadenas.refresco import Cambio, Clave, Dato  # noqa: E402
from enso.tablero.alimentos_refresco import Falla, Fuente  # noqa: E402

UN_DIA = timedelta(days=1)


def _filas(ruta):
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        return [(s, lugar, date.fromisoformat(dia), float(v), date.fromisoformat(p)) for s, lugar, dia, v, p in list(csv.reader(f))[1:]]


class Mundo:
    """Las fuentes de mentira y la carpeta de la rama. ``cambia`` toca lo que la fuente dice."""

    def __init__(self, carpeta, tmp):  # noqa: F811
        self.rama, self.fijos, self.firmadas, self.pedidos, self.sellos = tmp / "rama", tmp / "fijos", tmp / "firmadas", [], []
        for x in (self.rama, self.fijos, self.firmadas):
            x.mkdir(parents=True)
        for nombre in (calor.TEMPERATURA, calor.HECTAREAS):
            shutil.copyfile(carpeta / nombre, self.fijos / nombre)
        self.dice = {a: _filas(carpeta / f"{a}.csv.gz") for a in r.SIEA}
        self.ipc = {Clave(s, lugar, str(dia)): Dato(v, str(p)) for s, lugar, dia, v, p in _filas(carpeta / f"{r.IPC}.csv.gz")}
        self.marca, self.diesel = "uno", {"respuestas": [], "hasta": "2026-12-30"}

    def lee(self, desde, hoy):
        self.pedidos.append((desde, hoy))
        return {a: [f for f in filas if desde <= f[2] < hoy] for a, filas in self.dice.items()}

    def piezas(self):
        def sella(datos, rama, lunes):
            self.sellos.append((lunes, sorted(x.name for x in datos.iterdir())))
            (rama / "sellos").mkdir(exist_ok=True)
            (rama / "sellos" / f"{lunes}.json").write_text("{}", encoding="utf-8")
        otras = [Fuente(r.IPC, "BCRP", "una vez al mes", lambda: "x", lambda: {"filas": self.ipc}, lambda d: max(k.fecha for k in d["filas"]), lambda d: len(d["filas"])),
                 r.fuente_parte("diesel", "OSINERGMIN", "una vez al día", lambda: self.marca, lambda: {"respuestas": []}, lambda d: "2026-12-30")]
        return r.Piezas(lambda: self.marca, self.lee, otras, sella, self.fijos, self.firmadas)

    def corre(self, ahora=AHORA):
        return {x["id"]: x for x in r.corre(self.rama, self.piezas(), ahora)["fuentes"]}

    def archivos(self):
        return {str(x.relative_to(self.rama)): x.read_bytes() for x in self.rama.rglob("*") if x.is_file() and x.name != "estado.json"}

    def doc(self):
        return json.loads((self.rama / "cadenas.json").read_text(encoding="utf-8"))


@pytest.fixture
def mundo(carpeta, tmp_path):  # noqa: F811
    return Mundo(carpeta, tmp_path / "mundo")


def test_la_primera_ronda_lee_todo_y_deja_lo_que_va_en_la_rama(mundo):
    estado = mundo.corre()
    assert mundo.pedidos == [(r.INICIO, date(2026, 12, 31))] and [x["falla"] for x in estado.values()] == [None] * 4
    assert sorted(mundo.archivos()) == ["cadenas.json", "historia/bcrp-ipc/2026.csv", *(f"historia/{a}/2026.csv" for a in sorted(r.SIEA)), "partes/diesel.json"]


def test_el_documento_de_la_ronda_pasa_la_revision_y_el_estado_dice_hasta_cuando_llega_cada_cosa(mundo):
    estado = mundo.corre()
    assert (estado["siea"]["hasta"], estado["documento"]["hasta"], mundo.doc()["datosHasta"]) == ("2026-12-29", "2026-12-27", "2026-12-27")
    assert json.loads((mundo.rama / "estado.json").read_text(encoding="utf-8"))["schema"] == "tablero-cadenas-estado/1" and documento.revisa(mundo.rama / "cadenas.json") == ""


def test_de_las_ciudades_solo_lima_y_del_origen_solo_los_cinco(mundo):
    """El Cusco está en el archivo de la fuente. Guardarlo multiplicaría la rama por quince."""
    mundo.dice["siea-origen"].append(("origen.yuca", "15", LUNES, 5.0, LUNES))
    mundo.dice["siea-precio-lima"].append(("precio-mayor.yuca", "lima-mayor", LUNES, 5.0, LUNES))
    mundo.corre()
    assert {k.lugar for k in r.historia(mundo.rama, "siea-precio-ciudad")} == {"15"}
    assert {k.serie.split(".")[1] for k in r.historia(mundo.rama, "siea-origen")} == set(documento.ALIMENTOS)
    assert "precio-mayor.yuca" in {k.serie for k in r.historia(mundo.rama, "siea-precio-lima")}, "las reglas aprenden también de otros alimentos"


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
    despues = {k: v for k, v in mundo.archivos().items() if k != "cadenas.json"}
    assert despues == {k: v for k, v in antes.items() if k != "cadenas.json"} and dice in estado["siea"]["falla"]["detalle"] and estado["siea"]["hasta"] == "2026-12-29"
    assert estado["documento"]["falla"] is None, "con lo de ayer se sigue armando"
    assert mundo.corre(AHORA + 2 * UN_DIA)["siea"]["falla"]["desde"] == "2027-01-01T15:00:00Z"


def test_una_fuente_caida_no_frena_a_las_otras(mundo):
    mundo.corre()

    def no_responde():
        raise Falla("caida", "x, HTTP 503")
    p = mundo.piezas()._replace(marca=no_responde)
    mundo.marca = "dos"
    estado = {x["id"]: x for x in r.corre(mundo.rama, p, AHORA + UN_DIA)["fuentes"]}
    assert estado["siea"]["falla"]["causa"] == "caida" and estado["diesel"]["leido"] == "2027-01-01T15:00:00Z"


def test_sin_historia_no_hay_documento_y_se_dice_cual_falta(mundo):
    del mundo.dice["siea-origen"]
    estado = mundo.corre()
    assert "todavía no hay historia de siea" in estado["documento"]["falla"]["detalle"] and not (mundo.rama / "cadenas.json").exists()


def test_un_documento_que_no_pasa_no_reemplaza_al_que_hay(mundo):
    mundo.corre()
    antes = mundo.doc()
    (mundo.firmadas / "efectos.json").write_text(json.dumps({"enlaces": [{"id": "x", "de": "calor", "a": "abasto-papa", "signo": -1, "evidencia": "efecto"}]}), encoding="utf-8")
    estado = mundo.corre(AHORA + timedelta(hours=3))
    assert mundo.doc() == antes and "K3: el vínculo «x»" in estado["documento"]["falla"]["detalle"] and not (mundo.rama / "cadenas.nuevo").exists()
    assert mundo.corre(AHORA + timedelta(hours=6))["documento"]["falla"]["desde"] == "2026-12-31T18:00:00Z"
    (mundo.firmadas / "efectos.json").unlink()
    assert mundo.corre(AHORA + timedelta(hours=9))["documento"]["falla"] is None


# --- El lunes ---------------------------------------------------------------------------------------------------------------

def _a_las(hora, dia=date(2027, 1, 4)):
    return datetime(dia.year, dia.month, dia.day, hora + 5, 20, tzinfo=timezone.utc)


def test_el_pronostico_se_sella_una_vez_el_lunes_desde_las_cuatro_de_lima(mundo):
    for hora, dia in ((3, date(2027, 1, 4)), (4, date(2027, 1, 4)), (8, date(2027, 1, 4)), (9, date(2027, 1, 5))):
        estado = mundo.corre(_a_las(hora, dia))
    assert [x[0] for x in mundo.sellos] == [date(2027, 1, 4)] and {"siea-precio-lima.csv.gz", "bcrp-ipc.csv.gz", calor.HECTAREAS} <= set(mundo.sellos[0][1])
    assert estado["pronostico"]["hasta"] == "2027-01-04" and estado["pronostico"]["revisado"] == "2027-01-04T09:20:00Z"


def test_un_sello_que_no_salio_se_intenta_otra_vez_ese_lunes_y_el_martes_sigue_dicho(mundo):
    def no_sella(*_):
        raise ValueError("los datos ya traen el 2027-01-04")
    p = mundo.piezas()._replace(sella=no_sella)
    for hora in (5, 8):
        r.corre(mundo.rama, p, _a_las(hora))
    estado = mundo.corre(_a_las(8, date(2027, 1, 5)))
    assert "ya traen el 2027-01-04" in estado["pronostico"]["falla"]["detalle"] and estado["pronostico"]["falla"]["desde"] == "2027-01-04T10:20:00Z" and not mundo.sellos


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
