"""Los dos lectores de la lista de GLP: quién la pide cada noche, qué recuerda la computadora del Perú y qué pasa si no dicen lo mismo
(docs/tablero/glp-senal.md, «Dos lectores y su orden»). Ninguna de estas pruebas le pide nada a OSINERGMIN ni a GitHub."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import stat
from datetime import date, datetime, timedelta

import httpx
import pytest

import glp_muestra as m
from enso import reach
from enso.tablero import glp, glp_cuenta, glp_equipo, glp_orden, glp_red
from enso.tablero.ext_base import LIMA, iso
from enso.tablero.glp_red import Lectura, MuyPesada, NoLlego, SinTiempo
from tools import peru_collector as pc

ENCENDIDA = {"encendida": True, "equipo": True}
MARCA = {"archivo": None, "etag": '"a"', "modificado": "x"}
SECA = m.calla(m.TACNA, .6, m.HOY - timedelta(3), m.HOY)
AYER = m.HOY - timedelta(1)


def _a(dia: date, hora: int = 21, minuto: int = 5) -> datetime:
    return datetime(dia.year, dia.month, dia.day, hora, minuto, tzinfo=LIMA)


class Servidor:
    """OSINERGMIN de mentira: manda ``contenido``, o falla con ``falla``, y cuenta cuántas veces se lo pidieron."""

    def __init__(self, contenido: bytes = b"", falla: Exception | None = None, como: str = "entero"):
        self.contenido, self.falla, self.como, self.pedidos, self.medida = contenido, falla, como, 0, None

    def __call__(self, marca, quieta, medida=None):
        self.pedidos, self.medida = self.pedidos + 1, medida
        if self.falla:
            raise self.falla
        return Lectura(glp_cuenta.lee([self.contenido]), self.como, MARCA, len(self.contenido))


def _trae(interruptor=ENCENDIDA, doc: dict | None = None):
    def trae(rama, ruta):
        if rama == "main":
            return interruptor
        if doc is None:
            raise LookupError("404")
        return doc
    return trae


def _sube(carpeta, cuerpo: dict | None = None, error: str | None = None, cuando: datetime | None = None, **mas):
    """La rama data-peru con lo que dejó el recolector."""
    carpeta.mkdir(parents=True, exist_ok=True)
    e = {"url": glp_equipo.RESUMEN, "status": None, "fetched_at": iso(cuando or _a(m.HOY)), "group": "glp"}
    if cuerpo is not None:
        b = json.dumps(cuerpo).encode()
        sha = hashlib.sha256(b).hexdigest()
        (carpeta / "files").mkdir(exist_ok=True)
        (carpeta / f"files/{sha[:16]}.json").write_bytes(b)
        e |= {"status": 200, "class": "ok", "file": f"files/{sha[:16]}.json", "sha256": sha}
    if error:
        e |= {"class": "empty", "error": error}
    (carpeta / "index.json").write_text(json.dumps({"schema": "enso-relay/1", "entries": [e | mas]}), encoding="utf-8")
    return carpeta


def _una_noche(tmp_path, dia: date, antes: dict | None, peru: Servidor, github: Servidor, a_las=(21, 5), **mas) -> dict:
    """Una noche entera: lee el equipo, sube lo suyo, y a las 22:45 corre GitHub con lo que haya."""
    cuando, carpeta = _a(dia, *a_las), tmp_path / f"rama-{dia}"
    try:
        _sube(carpeta, glp_equipo.noche(tmp_path / "memoria.json", cuando, _trae(doc=antes, **mas), peru), cuando=cuando)
    except Exception as e:  # noqa: BLE001 — como el recolector
        _sube(carpeta, error=glp_equipo.error(e), cuando=cuando)
    doc = tmp_path / "senal.json"
    if antes:
        doc.write_text(json.dumps(antes), encoding="utf-8")
    glp.leer(argparse.Namespace(doc=doc, archivo=[], forzar=False, peru=carpeta), _a(dia, 22, 45), github)
    sale = json.loads(doc.read_text(encoding="utf-8"))
    assert m.fallas(sale) == []
    return sale


def _sin_lectores(doc: dict) -> dict:
    return {k: v for k, v in doc.items() if k not in ("lector", "relevo", "difieren", "lecturas", "leidoEn", "intento", "marca")}


# --- Los dos cuentan lo mismo ----------------------------------------------------------------------------------------

def test_el_peru_y_github_dicen_lo_mismo_de_la_misma_lista(tmp_path):
    lista = m.lista(callan=SECA)
    peru, github = Servidor(lista), Servidor(lista)
    desde_el_peru = _una_noche(tmp_path, m.HOY, None, peru, github)
    assert (peru.pedidos, github.pedidos) == (1, 0)
    solo_github = glp.corre(None, _a(m.HOY, 22, 45), [], github)
    assert _sin_lectores(desde_el_peru) == _sin_lectores(solo_github) and m.ubigeos(desde_el_peru) == ["2301"]
    assert (desde_el_peru["lector"], desde_el_peru["relevo"], desde_el_peru["leidoEn"]) == ("peru", None, iso(_a(m.HOY)))


def test_lo_que_no_cambio_se_cuenta_de_memoria(tmp_path):
    antes = _una_noche(tmp_path, m.HOY, None, Servidor(m.lista(callan=SECA)), Servidor())

    def igual(marca, quieta, medida=None):
        assert marca == MARCA
        return Lectura(None, "igual", marca, 0)
    igual.pedidos = 0
    doc = _una_noche(tmp_path, m.HOY + timedelta(1), antes, igual, Servidor(falla=NoLlego("red", "x")))
    assert doc["provincias"] == antes["provincias"] and (doc["lector"], doc["intento"]["como"]) == ("peru", "igual")


# --- Las cuentas para el año siguiente -------------------------------------------------------------------------------

FEB = date(2027, 2, 10)


def _anotadas(tmp_path) -> dict:
    return json.loads((tmp_path / "cuentas.json").read_text(encoding="utf-8"))["dias"]


def test_las_noches_del_peru_anotan_lo_mismo_que_anotaria_github(tmp_path):
    """Si solo anotara GitHub, las noches en que lee el equipo serían días que faltan en enero de 2028. Puno, con 8 grifos, no va por su nombre."""
    lista = m.lista(desde=date(2027, 1, 1), hasta=FEB, callan=m.calla(m.TACNA, .6, date(2027, 2, 5), FEB))
    github = Servidor(lista)
    _una_noche(tmp_path, FEB, None, Servidor(lista), github)
    (tmp_path / "otro").mkdir()
    glp.leer(argparse.Namespace(doc=tmp_path / "otro/senal.json", archivo=[], forzar=False), _a(FEB, 22, 45), github)
    assert github.pedidos == 1 and _anotadas(tmp_path) == _anotadas(tmp_path / "otro")
    assert list(_anotadas(tmp_path)) == [f"2027-02-{d:02}" for d in range(1, 10)] and "2101" not in str(_anotadas(tmp_path))


def test_lo_que_sube_el_peru_no_dice_nada_de_enero_de_2027(tmp_path):
    """Con 28 días de enero ya se podría contar; se juzga sin haberlo visto."""
    c = glp_equipo.noche(tmp_path / "m.json", _a(date(2027, 1, 20)), _trae(), Servidor(m.lista(desde=date(2026, 12, 1), hasta=date(2027, 1, 20))))
    assert c["dias"] and c["registraron"] == {}


def test_de_una_provincia_que_el_peru_no_nombra_no_se_anota_un_cero(tmp_path):
    """Tacna ya estaba en el archivo y el equipo, que la vio dos semanas enteras con pocos grifos, la calla."""
    _una_noche(tmp_path, FEB, None, Servidor(m.lista(desde=date(2027, 1, 1), hasta=FEB)), Servidor())
    dia = date(2027, 3, 10)
    pocos = m.lista(desde=date(2027, 1, 1), hasta=dia, callan=m.calla(m.TACNA, .6, date(2027, 2, 20), dia))
    _una_noche(tmp_path, dia, None, Servidor(pocos), Servidor())
    assert _anotadas(tmp_path)["2027-02-09"]["2301"] == 20 and "2301" not in _anotadas(tmp_path)["2027-03-09"]


def test_con_la_senal_apagada_el_peru_sigue_leyendo_para_las_cuentas(tmp_path):
    s = Servidor(m.lista(desde=date(2027, 1, 1), hasta=FEB))
    assert glp_equipo.noche(tmp_path / "m.json", _a(FEB), _trae({"encendida": False, "equipo": True, "cuentas": True}), s)["registraron"] and s.pedidos == 1


@pytest.mark.parametrize("malas", [None, {"2027-02-09": {"1501": 20}}, {"2027-02-09": {"PE": 10, "1501": 20}}, {"2027-02-09": {"PE": 700, "9999": 20}},
                                   {"2027-02-09": {"PE": "700"}}, {"2027-02-10": {"PE": 700}}, {"2027-02-30": {"PE": 700}}],
                         ids=["no están", "sin total", "más que el total", "provincia inventada", "texto", "después de lo leído", "fecha imposible"])
def test_si_esas_cuentas_no_cuadran_no_se_cree_la_lectura_y_lee_github(tmp_path, malas):
    lista = m.lista(desde=date(2027, 1, 1), hasta=FEB)
    c = glp_equipo.noche(tmp_path / "m.json", _a(FEB), _trae(), Servidor(lista)) | {"registraron": malas}
    peru = glp_orden.del_peru(_sube(tmp_path / "rama", c, cuando=_a(FEB)), _a(FEB, 22, 45))
    assert (peru.cuentas, peru.motivo) == (None, "ilegible") and glp_orden.le_toca_a_github(peru)


# --- Un solo lector por noche ----------------------------------------------------------------------------------------

def test_si_la_corrida_se_repite_la_misma_noche_no_se_pide_otra_vez(tmp_path):
    """El recolector vuelve a correr cada media hora si no pudo subir la copia."""
    s, ruta = Servidor(m.lista()), tmp_path / "m.json"
    una = glp_equipo.noche(ruta, _a(m.HOY), _trae(), s)
    otra = glp_equipo.noche(ruta, _a(m.HOY, 23, 30), _trae(), s)
    assert s.pedidos == 1 and una | {"como": 0} == otra | {"como": 0}


@pytest.mark.parametrize("falla, motivo", [(NoLlego("negado", "HTTP 403"), "negado"), (NoLlego("red", "HTTP 500"), "red"), (SinTiempo("tarde"), "plazo")])
def test_una_falla_tampoco_se_repite_la_misma_noche(tmp_path, falla, motivo):
    s, dicho = Servidor(falla=falla), []
    for minuto in (0, 30):
        with pytest.raises(RuntimeError) as e:
            glp_equipo.noche(tmp_path / "m.json", _a(m.HOY, 21, minuto), _trae(), s)
        dicho.append(glp_equipo.motivo_de({"error": glp_equipo.error(e.value)}))
    assert s.pedidos == 1 and dicho == [motivo, motivo]


def test_si_la_corrida_muere_a_mitad_del_pedido_queda_anotado_que_se_pidio(tmp_path):
    """Un corte de luz no da tiempo de anotar nada: tiene que estar escrito antes de pedir."""
    ruta, durante = tmp_path / "m.json", []

    def se_corta(marca, quieta, medida):
        durante.append(glp_equipo.abre(ruta).intento)
        raise NoLlego("red", "x")
    with pytest.raises(NoLlego):
        glp_equipo.noche(ruta, _a(m.HOY), _trae(), se_corta)
    assert durante == [{"en": iso(_a(m.HOY)), "motivo": "red"}]


def _omitida(tmp_path, cuando, **mas) -> str:
    s = Servidor(m.lista())
    queda = mas.pop("queda", float("inf"))
    with pytest.raises(glp_equipo.Omitida) as e:
        glp_equipo.noche(tmp_path / "m.json", cuando, _trae(**mas), s, queda)
    assert s.pedidos == 0
    return e.value.motivo


@pytest.mark.parametrize("cuando", [_a(m.HOY, 9), _a(m.HOY, 19, 59), _a(m.HOY, 22, 30), _a(m.HOY, 23, 15), _a(date(2026, 11, 29))], ids=["mañana", "antes de las 20", "22:30", "23:15", "domingo"])
def test_fuera_de_su_turno_no_pide(tmp_path, cuando):
    assert _omitida(tmp_path, cuando) == "turno"


def test_los_domingos_de_fin_de_ano_tambien_lee(tmp_path):
    """Un domingo sin anotar en la memoria es un día que falta en enero."""
    domingo = date(2026, 12, 27)
    assert domingo.weekday() == 6 and glp_equipo.noche(tmp_path / "m.json", _a(domingo), _trae(), Servidor(m.lista(hasta=domingo)))["dias"]


def test_con_poco_tiempo_no_empieza_y_no_queda_anotado_como_pedido(tmp_path):
    assert _omitida(tmp_path, _a(m.HOY), queda=glp_equipo.MINIMO_S - 1) == "turno" and not (tmp_path / "m.json").exists()


def test_si_github_ya_la_pidio_esta_noche_no_la_pide(tmp_path):
    doc = glp.corre(None, _a(m.HOY, 20, 30), [], Servidor(m.lista()))
    assert _omitida(tmp_path, _a(m.HOY), doc=doc) == "turno"


def test_que_github_haya_leido_ayer_no_le_da_el_domingo_al_peru(tmp_path):
    sabado = date(2026, 11, 28)
    doc = {"lecturas": {"peru": None, "github": {"en": iso(_a(sabado, 22, 45)), "motivo": None, "cuenta": None}}}
    assert _omitida(tmp_path, _a(sabado + timedelta(1)), doc=doc) == "turno"


def test_si_osinergmin_se_nego_a_github_esta_noche_el_peru_no_la_pide(tmp_path):
    """Lo mismo que al revés: una negativa de esta noche no se prueba desde otro lado."""
    doc = glp.corre(None, _a(m.HOY, 20, 30), [], Servidor(falla=NoLlego("negado", "HTTP 403")))
    assert _omitida(tmp_path, _a(m.HOY), doc=doc) == "turno"


@pytest.mark.parametrize("falla, queda, dice", [(NoLlego("negado", "HTTP 403"), 400, "espera"), (SinTiempo("tarde"), 600, "plazo"),
                                               (SinTiempo("pesa mucho", tope=True), 400, "plazo")], ids=["negado", "600 segundos", "todo lo que podía bajar"])
def test_despues_de_una_negativa_o_de_no_alcanzar_espera_siete_dias(tmp_path, falla, queda, dice):
    lunes = date(2026, 12, 14)
    with pytest.raises(RuntimeError):
        glp_equipo.noche(tmp_path / "m.json", _a(lunes), _trae(), Servidor(falla=falla), queda)
    assert [_omitida(tmp_path, _a(lunes + timedelta(k))) for k in (1, 6)] == [dice, dice]
    assert glp_equipo.noche(tmp_path / "m.json", _a(lunes + timedelta(7)), _trae(), Servidor(m.lista(hasta=lunes + timedelta(7))))["dias"]


@pytest.mark.parametrize("falla, motivo", [(SinTiempo("tarde"), "plazo"), (MuyPesada("iba a mandar 1200000000 bytes"), "peso")])
def test_un_intento_corto_o_que_no_bajo_nada_no_descansa(tmp_path, falla, motivo):
    """Con 599 segundos no se sabe si la lista llega en 600. Esa noche lee GitHub; la siguiente el Perú vuelve a pedirla, y no pierde su memoria."""
    lunes, s = date(2026, 12, 14), Servidor(falla=falla)
    with pytest.raises(glp_equipo.Omitida) as e:
        glp_equipo.noche(tmp_path / "m.json", _a(lunes), _trae(), s, 599)
    assert e.value.motivo == motivo and glp_orden.le_toca_a_github(glp_orden.Peru(None, motivo))
    with pytest.raises(RuntimeError):
        glp_equipo.noche(tmp_path / "m.json", _a(lunes, 21, 35), _trae(), s)
    assert s.pedidos == 1  # la misma noche, no
    martes = lunes + timedelta(1)
    assert glp_equipo.noche(tmp_path / "m.json", _a(martes), _trae(), Servidor(m.lista(hasta=martes)))["dias"]


@pytest.mark.parametrize("escrito, megas", [({}, 300), ({"equipoMB": 50}, 50), ({"equipoMB": 0}, 300), ({"equipoMB": "sin limite"}, 300),
                                            ({"equipoMB": True}, 300), ({"equipoMB": None}, 300)])
def test_lo_que_puede_bajar_se_cambia_desde_github_y_nunca_queda_sin_limite(tmp_path, escrito, megas):
    s = Servidor(m.lista())
    glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(ENCENDIDA | escrito), s)
    assert s.medida.tope == megas * 1_000_000


def test_el_limite_escrito_en_el_interruptor_es_el_del_programa():
    assert json.loads(glp.INTERRUPTOR.read_text(encoding="utf-8"))["equipoMB"] == glp_equipo.TOPE_MB


def test_con_memoria_pide_solo_los_ultimos_dias_y_cuenta_lo_mismo(tmp_path):
    """La primera noche pide los 43 días; después, los que faltan y cinco más. Lo que sale es igual a leer la lista entera."""
    seca, ruta = m.calla(m.TACNA, .6, m.HOY - timedelta(2), m.HOY + timedelta(3)), tmp_path / "m.json"
    primera = Servidor(m.lista(callan=seca))
    glp_equipo.noche(ruta, _a(m.HOY), _trae(), primera)
    dia = m.HOY + timedelta(1)
    corta = Servidor(m.lista(desde=dia - timedelta(7), hasta=dia, callan=seca), como="final")
    sale = glp_equipo.noche(ruta, _a(dia), _trae(), corta)
    entera = glp_equipo.noche(tmp_path / "otra.json", _a(dia), _trae(), Servidor(m.lista(hasta=dia, callan=seca)))
    assert (primera.medida.dias, corta.medida.dias) == (43, 7)
    assert sale["dias"] == entera["dias"] and sale["dias"][m.HOY.isoformat()]["2301"] == [20, 12]


@pytest.mark.parametrize("noches, dias", [(1, 7), (7, 13), (61, 43)])
def test_si_perdio_noches_pide_mas_dias(tmp_path, noches, dias):
    ruta = tmp_path / "m.json"
    glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))
    s = Servidor(falla=NoLlego("red", "x"))
    with pytest.raises(NoLlego):
        glp_equipo.noche(ruta, _a(m.HOY + timedelta(noches)), _trae(), s)
    assert s.medida.dias == dias


@pytest.mark.parametrize("interruptor", [{"encendida": False, "equipo": True}, {"encendida": True, "equipo": False}, {"encendida": True}, {},
                                         {"encendida": False, "cuentas": True}, {"encendida": False, "equipo": True, "cuentas": "true"}])
def test_el_interruptor_de_github_apaga_el_equipo_sin_tocarlo(tmp_path, interruptor):
    s = Servidor(m.lista())
    with pytest.raises(glp_equipo.Apagada):
        glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(interruptor), s)
    assert s.pedidos == 0


# --- GitHub releva, y lo dice ----------------------------------------------------------------------------------------

@pytest.mark.parametrize("falla, pide", [
    (NoLlego("negado", "HTTP 403"), 0), (NoLlego("red", "HTTP 500"), 1), (NoLlego("mudado", "HTTP 404"), 1), (SinTiempo("tarde"), 1),
    (MuyPesada("x"), 1)], ids=["negado", "red", "mudado", "plazo", "peso"])
def test_si_el_peru_falla_lee_github_salvo_que_osinergmin_haya_dicho_que_no(tmp_path, falla, pide):
    """Una negativa de esta noche no se prueba desde otro lado la misma noche."""
    antes = _una_noche(tmp_path, AYER, None, Servidor(m.lista(hasta=AYER)), Servidor())
    github = Servidor(m.lista(callan=SECA))
    doc = _una_noche(tmp_path, m.HOY, antes, Servidor(falla=falla), github)
    motivo = {SinTiempo: "plazo", MuyPesada: "peso"}.get(type(falla), falla.motivo)
    assert github.pedidos == pide and doc["lecturas"]["peru"]["motivo"] == motivo
    if pide:
        assert (doc["lector"], doc["relevo"], doc["datosHasta"]) == ("github", motivo, AYER.isoformat())
    else:
        assert doc["provincias"] == antes["provincias"] and doc["intento"]["motivo"] == "negado"


def test_la_noche_siguiente_a_una_negativa_al_peru_le_toca_a_github(tmp_path):
    negado = _una_noche(tmp_path, AYER, None, Servidor(falla=NoLlego("negado", "HTTP 403")), Servidor())
    peru, github = Servidor(m.lista()), Servidor(m.lista())
    doc = _una_noche(tmp_path, m.HOY, negado, peru, github)
    assert (peru.pedidos, github.pedidos, doc["lector"], doc["relevo"]) == (0, 1, "github", "espera")


def test_si_github_esta_negado_lee_el_peru_tambien_los_domingos_y_tarde(tmp_path):
    sabado = date(2026, 11, 28)
    negado = glp.corre(None, _a(sabado, 22, 45), [], Servidor(falla=NoLlego("negado", "HTTP 403")))
    assert negado["lecturas"]["github"]["motivo"] == "negado"
    peru = Servidor(m.lista(desde=date(2026, 10, 1), hasta=sabado + timedelta(1)))
    assert glp_equipo.noche(tmp_path / "m.json", _a(sabado + timedelta(1), 22, 50), _trae(doc=negado), peru)["dias"] and peru.pedidos == 1


def test_mientras_github_espera_sus_siete_dias_valen_las_cuentas_del_peru(tmp_path):
    negado = glp.corre(None, _a(AYER, 22, 45), [], Servidor(falla=NoLlego("negado", "HTTP 403")))
    github = Servidor(m.lista())
    doc = _una_noche(tmp_path, m.HOY, negado, Servidor(m.lista(callan=SECA)), github)
    assert (doc["lector"], doc["leidoEn"], m.ubigeos(doc), github.pedidos) == ("peru", iso(_a(m.HOY)), ["2301"], 0)


def test_la_lista_mala_que_recibio_el_peru_no_se_baja_otra_vez(tmp_path):
    github = Servidor(m.lista())
    doc = _una_noche(tmp_path, m.HOY, None, Servidor(falla=glp.NoSeCree("formato", "x")), github)
    assert (doc["estado"], doc["motivo"], doc["lector"], github.pedidos) == ("oculto", "formato", "peru", 0)


def _lee_con(tmp_path, carpeta, antes=None, dia=m.HOY) -> tuple[dict, int]:
    github, doc = Servidor(m.lista()), tmp_path / "doc.json"
    if antes:
        doc.write_text(json.dumps(antes), encoding="utf-8")
    glp.leer(argparse.Namespace(doc=doc, archivo=[], forzar=False, peru=carpeta), _a(dia, 22, 45), github)
    sale = json.loads(doc.read_text(encoding="utf-8"))
    assert m.fallas(sale) == []
    return sale, github.pedidos


def test_una_copia_de_anoche_no_pasa_por_la_de_hoy(tmp_path):
    """``carry_forward`` conserva lo último bueno: si se tomara por nuevo, la señal se quedaría quieta tres días sin que nadie lo note."""
    antes = _una_noche(tmp_path, AYER, None, Servidor(m.lista(hasta=AYER)), Servidor())
    buena = glp_equipo.noche(tmp_path / "otra.json", _a(AYER), _trae(), Servidor(m.lista(hasta=AYER)))
    sin_pedir = _sube(tmp_path / "a", buena, cuando=_a(AYER), carried=True, last_attempt={"note": "no se pidió esta noche"})
    con_falla = _sube(tmp_path / "b", buena, cuando=_a(AYER), carried=True, last_attempt={"at": iso(_a(m.HOY)), "class": "empty", "error": "GLP red: HTTP 500"})
    equipo_apagado = _sube(tmp_path / "c", buena, cuando=_a(AYER))
    dicho = [_lee_con(tmp_path, rama, antes) for rama in (sin_pedir, con_falla, equipo_apagado)]
    assert [(d["relevo"], n) for d, n in dicho] == [("sin_llegar", 1), ("red", 1), ("sin_llegar", 1)]


def test_sin_rama_o_con_un_kit_de_antes_lee_github_y_no_dice_que_falto_nadie(tmp_path):
    (tmp_path / "vieja").mkdir()
    (tmp_path / "vieja" / "index.json").write_text('{"schema": "enso-relay/1", "entries": []}', encoding="utf-8")
    for carpeta in (None, tmp_path / "no-hay", tmp_path / "vieja"):
        doc, pidio = _lee_con(tmp_path, carpeta)
        assert (doc["lector"], doc["relevo"], pidio) == ("github", None, 1)
        (tmp_path / "doc.json").unlink()


DAÑOS = {
    "otro esquema": lambda c: c.update(schema="glp-equipo/9"),
    "más callados que grifos": lambda c: c["dias"]["2026-12-29"].update({"2301": [20, 21]}),
    "una provincia que no existe": lambda c: c["dias"]["2026-12-29"].update({"9999": c["dias"]["2026-12-29"].pop("2301")}),
    "las provincias suman más que el país": lambda c: c["dias"]["2026-12-29"].update({"1501": [5000, 0]}),
    "una cuenta con texto": lambda c: c["dias"]["2026-12-29"].update({"2301": ["20", 1]}),
    "una provincia con menos de doce": lambda c: c["dias"]["2026-12-29"].update({"2301": [11, 0]}),
    "más callados que grifos en el país": lambda c: c["dias"]["2026-12-29"].update({"PE": [*c["dias"]["2026-12-29"]["PE"][:2], 9999]}),
    "un día después del último": lambda c: c.update(hasta="2026-12-27"),
    "sin los días": lambda c: c.pop("dias"),
}


@pytest.mark.parametrize("que", DAÑOS)
def test_unas_cuentas_que_no_cuadran_no_se_usan_y_lee_github(tmp_path, que):
    cuentas = glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(), Servidor(m.lista()))
    DAÑOS[que](cuentas)
    doc, pidio = _lee_con(tmp_path, _sube(tmp_path / "rama", cuentas))
    assert (doc["lector"], doc["relevo"], doc["lecturas"]["peru"]["motivo"], pidio) == ("github", "ilegible", "ilegible", 1)


def test_un_archivo_que_no_es_el_del_indice_no_se_usa(tmp_path):
    rama = _sube(tmp_path / "rama", glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(), Servidor(m.lista())))
    [archivo] = (rama / "files").iterdir()
    archivo.write_bytes(archivo.read_bytes() + b" ")
    assert _lee_con(tmp_path, rama)[0]["relevo"] == "ilegible"


def test_con_el_equipo_apagado_se_lee_como_antes(tmp_path, monkeypatch):
    rama = _sube(tmp_path / "rama", glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(), Servidor(m.lista())))
    monkeypatch.setattr(glp, "lee_el_peru", lambda: False)
    doc, pidio = _lee_con(tmp_path, rama)
    assert (doc["lector"], doc["relevo"], doc["lecturas"]["peru"], pidio) == ("github", None, None, 1)


# --- Cuando no dicen lo mismo ----------------------------------------------------------------------------------------

def _dos_lecturas(tmp_path, del_peru: bytes, de_github: bytes) -> dict:
    """El Perú leyó ayer, hoy no pudo, y GitHub trae el mismo último día."""
    antes = _una_noche(tmp_path, m.HOY, None, Servidor(del_peru), Servidor())
    return _una_noche(tmp_path, m.HOY + timedelta(1), antes, Servidor(falla=NoLlego("red", "x")), Servidor(de_github))


def test_si_difieren_en_una_provincia_se_muestra_la_ultima_y_se_dice_cual(tmp_path):
    doc = _dos_lecturas(tmp_path, m.lista(), m.lista(callan=SECA))
    assert (doc["estado"], doc["lector"], doc["difieren"]) == ("bien", "github", {"dia": AYER.isoformat(), "provincias": ["2301"]})


def test_si_ni_los_grifos_son_los_mismos_no_se_muestra_ninguna(tmp_path):
    menos = {**m.GRIFOS, m.LIMA_P: 570}
    doc = _dos_lecturas(tmp_path, m.lista(), m.lista(grifos=menos))
    assert (doc["estado"], doc["motivo"], doc["provincias"], doc["difieren"]) == ("oculto", "discrepan", [], None)


def test_vuelve_cuando_los_dos_coinciden(tmp_path):
    oculto = _dos_lecturas(tmp_path, m.lista(), m.lista(grifos={**m.GRIFOS, m.LIMA_P: 570}))
    dia = m.HOY + timedelta(2)
    bien = m.lista(hasta=dia)
    github = glp.corre(oculto | {"datosHasta": None}, _a(dia, 22, 45), [], Servidor(bien))
    assert (github["estado"], github["difieren"]) == ("bien", None)


def test_dos_lecturas_iguales_no_dicen_nada(tmp_path):
    assert _dos_lecturas(tmp_path, m.lista(callan=SECA), m.lista(callan=SECA))["difieren"] is None


# --- La memoria cruza el año -----------------------------------------------------------------------------------------

def _cruza(tmp_path, seca=lambda *_: False, pierde=()) -> dict[date, dict]:
    """De diciembre al 10 de enero, una lectura por noche; el 1 de enero la lista se borra y empieza de nuevo."""
    salen = {}
    for dia in m.dias(date(2026, 12, 20), date(2027, 1, 10)):
        desde = m.INICIO if dia.year == 2026 else date(2027, 1, 1)
        s = Servidor(m.lista(desde=desde, hasta=dia, callan=seca))
        try:
            salen[dia] = glp_equipo.noche(tmp_path / "m.json", _a(dia), _trae(), Servidor(falla=NoLlego("red", "x")) if dia in pierde else s)
        except NoLlego:
            salen[dia] = {}
    return salen


def test_con_la_memoria_enero_se_puede_contar_desde_los_primeros_dias(tmp_path):
    """La lista del 31 de diciembre llega a la mañana de ese día: el 30 entra y el 31 se pierde. Faltan hasta dos de 28, no los 28."""
    sale = _cruza(tmp_path, m.calla(m.TACNA, .6, date(2027, 1, 5), date(2027, 1, 10)))[date(2027, 1, 10)]
    assert sale["hasta"] == "2027-01-09" and sale["desde"] is None
    assert sale["dias"]["2027-01-09"]["2301"] == [20, 12] and sale["dias"]["2027-01-09"]["0401"] == [40, 0]


@pytest.mark.parametrize("sin_leer, se_juzga", [(1, True), (2, False)])
def test_de_los_28_dias_de_atras_pueden_faltar_dos_y_no_tres(tmp_path, sin_leer, se_juzga):
    """Sin la lectura del 31 se pierden el 30 y el 31; sin la del 30 tampoco, también el 29."""
    pierde = m.dias(date(2027, 1, 1) - timedelta(sin_leer), date(2026, 12, 31))
    sale = _cruza(tmp_path, pierde=pierde)[date(2027, 1, 10)]
    assert ("2027-01-09" in sale["dias"], sale["desde"] is None) == (se_juzga, se_juzga)


def test_con_mas_de_dos_dias_perdidos_no_se_juzga_y_dice_desde_cuando(tmp_path):
    sale = _cruza(tmp_path, pierde=m.dias(date(2026, 12, 29), date(2026, 12, 31)))[date(2027, 1, 10)]
    assert not [d for d in sale["dias"] if d > "2026-12-28"] and "2027-01-10" < sale["desde"] <= "2027-01-29"
    doc, pidio = _lee_con(tmp_path, _sube(tmp_path / "rama", sale, cuando=_a(date(2027, 1, 10))), dia=date(2027, 1, 10))
    assert (doc["estado"], doc["desde"], doc["lector"], pidio) == ("sin_historia", sale["desde"], "peru", 0)


def test_sin_memoria_enero_espera_sus_28_dias_igual_que_hoy(tmp_path):
    dia = date(2027, 1, 10)
    solo = glp_equipo.noche(tmp_path / "m.json", _a(dia), _trae(), Servidor(m.lista(desde=date(2027, 1, 1), hasta=dia)))
    assert (solo["dias"], solo["desde"]) == ({}, "2027-01-29")


def test_la_lista_vacia_del_1_de_enero_no_borra_la_memoria(tmp_path):
    ruta = tmp_path / "m.json"
    glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))
    antes = glp_equipo.abre(ruta)
    with pytest.raises(NoLlego):
        glp_equipo.noche(ruta, _a(date(2027, 1, 1)), _trae(), Servidor(falla=NoLlego("red", "contestó sin contenido")))
    despues = glp_equipo.abre(ruta)
    assert (despues.registros, despues.vistos) == (antes.registros, antes.vistos)


# --- La memoria del equipo -------------------------------------------------------------------------------------------

def test_la_memoria_no_guarda_de_quien_es_nada_y_solo_la_lee_su_dueno(tmp_path):
    ruta = tmp_path / "m.json"
    cuentas = glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista(callan=SECA)))
    for todo in (ruta.read_text(encoding="utf-8"), json.dumps(cuentas)):
        assert not [x for x in m.PRIVADO if x in todo] and not m.codigos_de_grifo() & set(re.findall(r"\b\d+\b", todo))
    assert stat.S_IMODE(ruta.stat().st_mode) == 0o600
    assert min(u for lugares in cuentas["dias"].values() for k, (u, *_) in lugares.items()) >= 12  # Puno, con 8, solo va en el total


def test_la_memoria_no_pasa_de_45_dias(tmp_path):
    glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(), Servidor(m.lista(desde=date(2026, 8, 1))))
    x = glp_equipo.abre(tmp_path / "m.json")
    assert len(x.vistos) == 45 and min(min(d) for d in x.registros.values()) >= min(x.vistos)


@pytest.mark.parametrize("daño", ["", "{", "[]", '{"esquema": "otro"}', '{"esquema": "glp-memoria/1", "sal": "zz"}'])
def test_una_memoria_danada_se_empieza_de_nuevo(tmp_path, daño):
    ruta = tmp_path / "m.json"
    ruta.write_text(daño, encoding="utf-8")
    assert glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))["hasta"] == AYER.isoformat()


def test_una_memoria_de_otra_version_no_se_usa(tmp_path):
    ruta = tmp_path / "m.json"
    glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))
    ruta.write_text(ruta.read_text(encoding="utf-8").replace("glp-memoria/1", "glp-memoria/2"), encoding="utf-8")
    assert glp_equipo.abre(ruta)[1:] == ({}, frozenset(), {}, None)


def test_la_lista_de_hoy_corrige_lo_que_decia_la_de_ayer(tmp_path):
    """OSINERGMIN quita registros de días pasados: vale lo que dice hoy, no la suma de las dos."""
    ruta = tmp_path / "m.json"
    sin = glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))
    con = glp_equipo.noche(ruta, _a(m.HOY + timedelta(1)), _trae(), Servidor(m.lista(hasta=m.HOY + timedelta(1), callan=SECA)))
    assert [c["dias"][AYER.isoformat()]["2301"] for c in (sin, con)] == [[20, 0], [20, 12]]


def test_una_lista_que_no_se_entiende_no_entra_en_la_memoria(tmp_path):
    malas = m.lista().replace(b"2026/12/", b"12-2026-")
    with pytest.raises((glp.NoSeCree, glp_cuenta.ArchivoRaro)) as e:
        glp_equipo.noche(tmp_path / "m.json", _a(m.HOY), _trae(), Servidor(malas))
    assert e.value.motivo == "formato" and not glp_equipo.abre(tmp_path / "m.json").registros


def test_una_lista_mas_vieja_que_la_de_ayer_no_entra_en_la_memoria(tmp_path):
    ruta = tmp_path / "m.json"
    glp_equipo.noche(ruta, _a(m.HOY), _trae(), Servidor(m.lista()))
    with pytest.raises(glp.NoSeCree) as e:
        glp_equipo.noche(ruta, _a(m.HOY + timedelta(1)), _trae(), Servidor(m.lista(hasta=date(2026, 12, 20))))
    assert e.value.motivo == "atras" and glp_equipo.abre(ruta).hasta == AYER.toordinal()


# --- El recolector ---------------------------------------------------------------------------------------------------

@pytest.fixture
def equipo(monkeypatch, tmp_path):
    """El recolector instalado en ``tmp_path``, a las 21:05 de un día de diciembre, con GitHub y OSINERGMIN de mentira."""
    monkeypatch.delenv("ENSO_RELAY_REMOTE", raising=False)
    monkeypatch.setattr(pc, "__file__", str(tmp_path / "python" / "tools" / "peru_collector.py"))

    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):
            return _a(m.HOY).astimezone(tz)
    monkeypatch.setattr(pc, "datetime", Reloj)
    monkeypatch.setattr(pc, "_published", lambda token, ruta, rama=None: argparse.Namespace(json=lambda: _trae()(rama, ruta)))
    pedidos = []

    def descarga(marca, quieta, medida, turno):
        pedidos.append(medida.plazo)
        return Servidor(m.lista(callan=SECA))(marca, quieta)
    monkeypatch.setattr(glp_red, "descarga", descarga)
    return pedidos


class _Robots:
    def __init__(self, deja):
        self.allowed, self.pace = (lambda url: deja), (lambda url: 0.0)


def _sesion(queda: float = 1500, deja=True):
    s = pc.Session(None, queda, robots=False)
    s.robots = _Robots(deja)
    return s


def test_el_recolector_sube_solo_las_cuentas(equipo, tmp_path, capsys):
    [e] = pc.glp(_sesion(), "token")
    assert (e["url"], e["status"], e["class"], e["detected"]) == (glp_equipo.RESUMEN, 200, "ok", "json") and equipo == [pc.GLP_S]
    assert json.loads(e["body"])["dias"][AYER.isoformat()]["2301"] == [20, 12]
    assert [p.name for p in tmp_path.iterdir()] == [glp_equipo.MEMORIA]
    dicho = e["body"].decode() + capsys.readouterr().out
    assert not [x for x in m.PRIVADO if x in dicho]


def test_una_verificacion_antirobots_es_una_negativa(equipo):
    [e] = pc.glp(_sesion(deja=None), "token")
    assert equipo == [] and e["class"] == "empty" and glp_equipo.motivo_de(e) == "negado"


@pytest.mark.parametrize("pide_el_servidor, cada", [(30, 30), (12, 12), (None, 1), (600, 30)])
def test_la_pausa_que_pide_osinergmin_cuenta_desde_el_pedido_anterior_de_la_noche(monkeypatch, pide_el_servidor, cada):
    """El recolector ya le pidió otra cosa a ese servidor: la lista y su página esperan su turno en la misma cuenta. Aquí la pausa propia de
    la lista vale cero, para ver solo la otra."""
    hora, salidas = [1000.0], []
    monkeypatch.setattr(reach, "time", argparse.Namespace(monotonic=lambda: hora[0], sleep=lambda s: hora.__setitem__(0, hora[0] + s)))
    monkeypatch.setattr(glp_red, "PAUSA", 0)

    def contesta(pedido):
        if pedido.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow:\n" + (f"Crawl-delay: {pide_el_servidor}\n" if pide_el_servidor else ""))
        salidas.append((hora[0] - 1000, pedido.url.path.rsplit("/", 1)[-1]))
        return httpx.Response(404)

    def cliente():
        return httpx.Client(transport=httpx.MockTransport(contesta))
    monkeypatch.setattr(glp_red, "cliente", cliente)
    sesion = pc.Session(cliente())
    sesion.robots.pace("https://www.osinergmin.gob.pe/otra-cosa")
    with pytest.raises(NoLlego):
        pc._baja_glp(sesion)({}, False, glp_red.Medida())
    assert salidas == [(cada, "GLP-Registro-precios-PIC-PE-V.csv"), (2 * cada, "documentos-scop")]


def test_github_no_lee_robots_y_por_eso_hace_siempre_la_pausa_mas_larga():
    assert glp_red.PAUSA == max(reach.PUBLIC_PERU_GAP_S) == 30


def test_deja_tiempo_para_medir_las_fuentes(equipo):
    """La medición va después y necesita sus 180 segundos: la lista espera como mucho lo que sobra."""
    pc.glp(_sesion(queda=700), "token")
    assert pc.PROBE_MIN_LEFT_S == 180 and 515 < equipo[0] <= 520


@pytest.mark.parametrize("queda", [100, 470])
def test_sin_tiempo_no_empieza(equipo, queda):
    [e] = pc.glp(_sesion(queda=queda), "token")
    assert equipo == [] and glp_equipo.motivo_de(e) == "turno"


@pytest.mark.parametrize("token, otra_rama", [("", None), ("t", "file:///tmp/prueba.git")])
def test_sin_github_no_hay_grupo_ni_pedido(equipo, monkeypatch, token, otra_rama):
    if otra_rama:
        monkeypatch.setenv("ENSO_RELAY_REMOTE", otra_rama)
    guardo = []
    pc.con_glp(_sesion(), lambda *a: guardo.append(a), token)
    assert guardo == equipo == []


def test_el_texto_de_un_error_ajeno_no_se_publica(equipo, monkeypatch):
    def revienta(*_, **__):
        raise ValueError(";".join(m.PRIVADO))
    monkeypatch.setattr(glp_red, "descarga", revienta)
    [e] = pc.glp(_sesion(), "token")
    assert e["error"] == "GLP red: ValueError"


def test_de_la_maquina_al_sitio(equipo, tmp_path):
    """Lo que arma el recolector es lo que sabe leer la nube."""
    [e] = pc.glp(_sesion(), "token")
    rama = _sube(tmp_path / "rama", json.loads(e["body"]))
    doc, pidio = _lee_con(tmp_path, rama)
    assert (doc["lector"], m.ubigeos(doc), pidio) == ("peru", ["2301"], 0)


def test_lo_que_dice_el_equipo_cabe_en_el_contrato():
    esquema = json.loads((m.CONTRATO / "glp-senal.schema.json").read_text(encoding="utf-8"))
    del_contrato = set(esquema["$defs"]["lectura"]["anyOf"][0]["properties"]["motivo"]["enum"])
    assert {*glp_equipo.MOTIVOS, "ilegible", "discrepan"} <= del_contrato
    releva = {x for x in (*glp_equipo.MOTIVOS, "ilegible") if glp_orden.le_toca_a_github(glp_orden.Peru(None, x))}
    assert set(esquema["properties"]["relevo"]["enum"]) == releva | {None, "sin_llegar"}
