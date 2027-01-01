"""El documento de la señal de GLP: qué dice cada día, cuándo se esconde y por qué, y qué pasa en enero (docs/tablero/glp-senal.md)."""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, timedelta

import pytest

import glp_muestra as m
from enso.tablero import glp, glp_cuenta
from enso.tablero.glp_red import Lectura, NoLlego

AYER = m.HOY - timedelta(1)
SECA = m.calla(m.AREQUIPA, .5, m.HOY - timedelta(3), m.HOY)
MARCA = {"archivo": None, "etag": '"a"', "modificado": "Wed, 30 Dec 2026 17:31:00 GMT"}


#: Un documento viejo y sin historia: lo que sale es solo de la lista nueva.
DE_CERO = glp.inicial() | {"datosHasta": "2026-12-01", "dias": []}


def _baja(contenido: bytes, como: str = "entero"):
    """Un servidor de mentira: siempre manda lo mismo."""
    return lambda marca, quieta: Lectura(glp.lee([contenido]), como, MARCA, len(contenido))


def _corre(contenido: bytes, antes: dict | None = None, dia: date = m.HOY, como: str = "entero") -> dict:
    doc = glp.corre(antes, m.ahora(dia), [], _baja(contenido, como))
    assert m.fallas(doc) == []  # todo documento de estas pruebas cumple el contrato, también los escondidos
    return doc


def _falla(motivo: str):
    def baja(marca, quieta):
        raise NoLlego(motivo, "HTTP 000")
    return baja


def test_un_dia_normal():
    doc = _corre(m.lista(callan=SECA))
    assert (doc["estado"], doc["motivo"], doc["datosHasta"], doc["leidoEn"]) == ("bien", None, AYER.isoformat(), "2026-12-31T02:25:00Z")
    assert [(p["ubigeo"], p["habituales"], p["sin2"], p["puntos"], p["posible"]) for p in doc["provincias"]] == [
        ("0401", 40, 20, 50, True), ("0701", 30, 0, -3, False), ("1501", 620, 0, -20, False), ("2301", 20, 0, -3, False)]
    assert doc["pais"] == {"habituales": 718, "sin2": 20}
    assert (doc["origen"], doc["marca"], doc["intento"]) == ("osinergmin", MARCA, {"en": "2026-12-31T02:25:00Z", "como": "entero", "motivo": None})


def test_la_historia_dice_desde_cuando_y_lo_que_no_se_pudo_juzgar():
    """El 27 calla la mitad de Arequipa por primera vez: el 28 ya son dos días. Los días sin 28 atrás van sin número, no en cero."""
    doc = _corre(m.lista(callan=SECA))
    assert [d["dia"] for d in doc["dias"]] == [d.isoformat() for d in m.dias(AYER - timedelta(13), AYER)]
    assert [d["dia"][-2:] for d in doc["dias"] if d["posibles"]] == ["28", "29"]
    corto = _corre(m.lista(desde=m.HOY - timedelta(33), callan=SECA), DE_CERO)
    assert [d["juzgadas"] for d in corto["dias"]] == [None] * 9 + [4] * 5


def test_lo_que_esta_lectura_no_alcanza_queda_como_estaba():
    antes = _corre(m.lista(callan=SECA))
    corto = _corre(m.lista(desde=m.HOY - timedelta(33), hasta=m.HOY + timedelta(1), callan=SECA), antes, m.HOY + timedelta(1))
    assert [d["juzgadas"] for d in corto["dias"]] == [4] * 14


@pytest.mark.parametrize("otra", [
    {"actividad": "DISTRIBUIDOR A GRANEL DE GLP"}, {"actividad": "PLANTA ENVASADORA"}, {"cliente": "AGENTE HABILITADO"},
    {"producto": "GLP - CILINDRO DE 10 KG", "unidad": "Cilindro"}, {"producto": "GLP - CILINDRO DE 10 KG"}, {"producto": "DIESEL B5", "unidad": "Litros"}])
def test_solo_cuenta_la_venta_de_glp_a_vehiculos(otra):
    """En la misma lista vienen plantas, distribuidores y balones. Contarlos escondería una falta: ellos sí siguen registrando."""
    ajenas = [m.fila(m.TACNA, 500 + n, dia, **otra) for dia in m.dias(m.INICIO, m.HOY) for n in range(3)]
    con, sin = _corre(m.lista(mas=ajenas)), _corre(m.lista())
    assert con["provincias"] == sin["provincias"] and con["estado"] == "bien"


def test_el_dia_de_hoy_llega_a_medias_y_no_se_juzga():
    """La lista se genera a mediodía: si trae la mañana de hoy, casi todos «callan»."""
    assert _corre(m.lista(hasta=m.HOY))["datosHasta"] == AYER.isoformat()
    a_medias = m.lista(hasta=AYER)  # la muestra pone la última fecha a las 09:10
    assert _corre(a_medias, DE_CERO)["datosHasta"] == (AYER - timedelta(1)).isoformat()


# --- Se esconde, y dice por qué --------------------------------------------------------------------------------------

def _otra_fecha(b: bytes) -> bytes:
    return re.sub(rb"(\d{4})/(\d\d)/(\d\d) ", rb"\2/\3/\1 ", b)


NORMAL = m.lista()
DERIVAS = {
    "una columna con otro nombre": ("formato", NORMAL.replace("FECHA DE REGISTRO".encode(), "FECHA REG.".encode())),
    "otro separador": ("formato", NORMAL.replace(b";", b",")),
    "una página de error en lugar de la lista": ("formato", b"<!doctype html>\n<html><body>Mantenimiento</body></html>\n"),
    "otro formato de fecha": ("formato", _otra_fecha(NORMAL)),
    "otro nombre del producto y de la unidad": ("formato", NORMAL.replace(b"GLP - G", b"GAS LICUADO").replace(b"Galones", b"Litros")),
    "provincias escritas de otra manera": ("formato", NORMAL.replace(b";LIMA;LIMA;", b";LIMA METROPOLITANA;LIMA;")),
    "una fila de cada diez con el precio vacío": ("formato", re.sub(rb"8,49(;Galones\r\n(?:[^\n]*\n){9})", rb"\1", NORMAL)),
    "termina a media fila": ("cortado", NORMAL[:-60]),
    "vacía": ("cortado", b""),
    "la copia de hace una semana": ("atras", m.lista(hasta=m.HOY - timedelta(7))),
    "falta más de la mitad de los grifos": ("pocos", m.lista(grifos={**m.GRIFOS, m.LIMA_P: 300})),
    "calla todo el país dos días": ("pais", m.lista(callan=lambda lugar, n, d: n % 3 == 0 and d >= AYER - timedelta(1))),
    "faltan días sueltos, uno sí y uno no": ("cortado", m.lista(callan=lambda lugar, n, d: d > AYER - timedelta(16) and d.toordinal() % 2 == 0)),
}


@pytest.mark.parametrize("cambio", DERIVAS)
def test_si_la_lista_cambia_la_senal_se_esconde_con_su_motivo(cambio):
    """La fuente cambia sin avisar. En ninguno de estos casos puede quedar una provincia juzgada, ni un «ninguna»."""
    motivo, contenido = DERIVAS[cambio]
    antes = _corre(m.lista(hasta=AYER), dia=AYER)
    doc = _corre(contenido, antes)
    assert (doc["estado"], doc["motivo"], doc["intento"]["motivo"]) == ("oculto", motivo, motivo)
    assert (doc["provincias"], doc["pais"], doc["marca"]) == ([], None, None)
    assert (doc["datosHasta"], doc["dias"]) == (antes["datosHasta"], antes["dias"])  # la historia ya juzgada no se borra


def test_una_fila_con_casillas_de_mas_no_se_cuenta_por_su_lugar():
    """Un punto y coma suelto corre todo una casilla: leída así, la fila daría otra provincia u otra fecha."""
    corrida = m.fila(m.TACNA, 1, m.HOY).replace("DISTRITO;", "DISTRITO;;")
    lector = glp_cuenta.lee([m.lista(mas=[corrida, m.fila(m.TACNA, 2, m.HOY)])])
    assert dict(lector.malas) == {"otro número de casillas": 1}


def test_algo_sin_saltos_de_linea_se_suelta_antes_de_llenar_la_memoria():
    entregados = []

    def sin_fin():
        for _ in range(50):
            entregados.append(1)
            yield b"x" * (1 << 19)

    with pytest.raises(glp_cuenta.ArchivoRaro) as e:
        glp_cuenta.lee(sin_fin())
    assert e.value.motivo == "formato" and len(entregados) <= 3


def test_vuelve_sola_cuando_la_lista_vuelve_a_estar_bien():
    rota = _corre(DERIVAS["otro separador"][1], _corre(m.lista(hasta=AYER), dia=AYER))
    assert _corre(m.lista(hasta=m.HOY + timedelta(1)), rota, m.HOY + timedelta(1))["estado"] == "bien"


SIGUE_IGUAL = {
    "columnas en otro orden": lambda b: b"\r\n".join(b";".join(reversed(f.split(b";"))) for f in b.replace(b"\xef\xbb\xbf", b"").replace(b"; ESQUINA", b"").split(b"\r\n")),
    "una columna nueva": lambda b: b.replace(b"\r\n", b";X\r\n"),
    "todo en minúsculas": lambda b: b.decode().lower().encode(),
    "sin tildes": lambda b: b.decode().translate(str.maketrans("ÁÉÍÓÚ", "AEIOU")).encode(),
    "saltos de línea de Linux": lambda b: b.replace(b"\r\n", b"\n"),
    "fechas con guiones": lambda b: re.sub(rb"(\d{4})/(\d\d)/(\d\d) ", rb"\1-\2-\3 ", b),
    "precios con punto": lambda b: b.replace(b"8,49", b"8.49"),
    "sin BOM": lambda b: b.removeprefix(b"\xef\xbb\xbf"),
    "sin el último salto": lambda b: b.removesuffix(b"\r\n"),
    "una fecha del año 2062": lambda b: b + m.fila(m.TACNA, 1, date(2062, 1, 1)).encode() + b"\r\n",
    "balones y ventas al por mayor": lambda b: b + b"".join(m.fila(m.TACNA, k, AYER, **c).encode() + b"\r\n" for k, c in enumerate(
        [{"producto": "Cilindros de 10 Kg de GLP", "unidad": "Cilindro"}, {"actividad": "PLANTA ENVASADORA"}, {"cliente": "DISTRIBUIDOR"}])),
}


@pytest.mark.parametrize("cambio", SIGUE_IGUAL)
def test_un_cambio_de_forma_que_no_cambia_lo_que_dice(cambio):
    """Y lo contrario: esconderla por un detalle también es fallar."""
    contenido = m.lista(callan=SECA)
    bien = _corre(contenido)
    assert _corre(SIGUE_IGUAL[cambio](contenido)) == bien


# --- No llegó --------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("motivo", ["negado", "mudado", "red"])
def test_si_no_llega_queda_lo_de_antes_con_su_fecha_y_el_intento(motivo):
    antes = _corre(m.lista(hasta=AYER), dia=AYER)
    doc = glp.corre(antes, m.ahora(), [], _falla(motivo))
    assert doc["intento"] == {"en": "2026-12-31T02:25:00Z", "como": "nada", "motivo": motivo}
    assert doc["lecturas"]["github"] == {"en": "2026-12-31T02:25:00Z", "motivo": motivo, "cuenta": antes["lecturas"]["github"]["cuenta"]}
    assert doc | {"intento": 0, "lecturas": 0} == antes | {"intento": 0, "lecturas": 0} and m.fallas(doc) == []


def test_lo_que_no_cambio_no_se_vuelve_a_leer():
    antes = _corre(m.lista())
    pidio = []
    doc = glp.corre(antes, m.ahora(m.HOY + timedelta(1)), [], lambda marca, quieta: pidio.append((marca, quieta)) or Lectura(None, "igual", marca, 0))
    assert pidio == [(MARCA, False)]
    assert (doc["leidoEn"], doc["intento"]["como"], doc["datosHasta"]) == (antes["leidoEn"], "igual", antes["datosHasta"])


@pytest.mark.parametrize("horas, motivo, forzar, pide", [
    (19, None, False, False), (21, None, False, True), (19, "red", False, False), (24 * 6, "negado", False, False), (24 * 6, "negado", True, True), (24 * 7 + 1, "negado", False, True),
    (1, "red", True, False),
])
def test_a_lo_mas_una_lectura_al_dia_y_una_negativa_se_respeta(horas, motivo, forzar, pide):
    """«A lo más una lectura completa al día»: ni pedida a mano dos veces seguidas."""
    doc = {"intento": {"en": "2026-12-31T02:25:00Z", "como": "nada", "motivo": motivo}}
    assert (glp.toca_esperar(doc, m.ahora() + timedelta(hours=horas), forzar) is None) == pide


# --- El cambio de año ------------------------------------------------------------------------------------------------

def _enero(dia: int) -> date:
    return date(2027, 1, dia)


def _lista_de_enero(dia: int, **mas) -> bytes:
    """La lista de 2027, que empieza de cero el 1 de enero."""
    return m.lista(desde=_enero(1), hasta=_enero(dia), **mas) if dia else (m.CABEZA + "\r\n").encode()


def test_enero_dia_por_dia_nunca_dice_que_no_hay_senal_sin_poder_juzgar():
    """La lista empieza de cero: cuatro días más vale lo de diciembre, con su fecha; después dice que no hay datos suficientes y desde
    cuándo habrá, y el 29 vuelve a juzgar."""
    doc, estados = _corre(m.lista(hasta=date(2026, 12, 31)), dia=date(2026, 12, 31)), []
    assert doc["datosHasta"] == "2026-12-30"
    for d in range(1, 32):
        doc = _corre(_lista_de_enero(d), doc, _enero(d))
        estados.append((doc["estado"], doc["datosHasta"], doc["desde"]))
    assert estados[:3] == [("bien", "2026-12-30", None)] * 3
    assert estados[3:29] == [("sin_historia", _enero(d - 1).isoformat(), "2027-01-29") for d in range(4, 30)]
    assert estados[29:] == [("bien", "2027-01-29", None), ("bien", "2027-01-30", None)]
    assert [x["juzgadas"] for x in doc["dias"]] == [None] * 12 + [4, 4]  # del 1 al 28 no se juzgó: no dice 0


def test_mientras_vale_diciembre_la_lista_de_enero_se_vuelve_a_leer():
    """Si guardara la marca de la lista de enero y esta no cambiara, al vencer diciembre nadie diría que faltan datos."""
    doc = _corre(m.lista(hasta=date(2026, 12, 31)), dia=date(2026, 12, 31))
    assert doc["marca"] == MARCA and _corre(_lista_de_enero(2), doc, _enero(2))["marca"] is None


def test_del_final_del_archivo_el_primer_dia_no_cuenta():
    """Ese día llega cortado: los grifos que faltan no callaron, es que su fila quedó antes del corte."""
    desde = m.HOY - timedelta(29)
    final, entero = (_corre(m.lista(desde=desde), DE_CERO, como=como) for como in ("final", "entero"))
    assert (entero["estado"], final["estado"], final["desde"]) == ("bien", "sin_historia", (desde + timedelta(29)).isoformat())


def test_una_fecha_suelta_mal_escrita_no_estira_la_historia():
    """Una fila de hace meses haría creer que hay 28 días atrás, y todos los grifos nuevos saldrían callados."""
    desde = m.HOY - timedelta(20)
    doc = _corre(m.lista(desde=desde, mas=[m.fila(m.TACNA, 1, m.INICIO)]), DE_CERO)
    assert (doc["estado"], doc["desde"]) == ("sin_historia", (desde + timedelta(28)).isoformat())


def test_la_lista_nueva_llega_vacia_o_solo_con_hoy():
    antes = _corre(m.lista(hasta=date(2026, 12, 31)), dia=date(2026, 12, 31))
    viejo = antes | {"datosHasta": "2026-12-20"}  # ya no vale mostrar diciembre
    for contenido, dia in ((_lista_de_enero(0), 2), (_lista_de_enero(1), 1)):
        doc = _corre(contenido, viejo, _enero(dia))
        assert (doc["estado"], doc["datosHasta"], doc["desde"]) == ("sin_historia", None, _enero(dia + 28).isoformat())
    doc = _corre(_lista_de_enero(0), viejo, date(2027, 7, 2))  # en julio, una lista vacía es una falla
    assert (doc["estado"], doc["motivo"]) == ("oculto", "formato")


def test_si_la_lista_de_siempre_sigue_de_largo_en_enero_se_juzga_igual():
    doc = _corre(m.lista(hasta=_enero(4), callan=m.calla(m.TACNA, .6, _enero(1), _enero(4))), None, _enero(4))
    assert (doc["estado"], doc["datosHasta"], m.ubigeos(doc)) == ("bien", "2027-01-03", ["2301"])


def test_con_las_dos_listas_enero_se_juzga_desde_el_primer_dia(tmp_path):
    """La segunda vía, en la computadora del propietario: guardó la de 2026 y baja la de 2027."""
    (tmp_path / "a.csv").write_bytes(m.lista(hasta=date(2026, 12, 31)).replace(b"2026/12/31 09:10", b"2026/12/31 21:10"))
    (tmp_path / "b.csv").write_bytes(_lista_de_enero(4, callan=m.calla(m.TACNA, .6, _enero(1), _enero(4))))
    doc = glp.corre(None, m.ahora(_enero(4)), [tmp_path / "a.csv", tmp_path / "b.csv"], None)
    assert (doc["estado"], doc["datosHasta"], m.ubigeos(doc)) == ("bien", "2027-01-03", ["2301"])


@pytest.mark.parametrize("hace, quieta", [(3, False), (4, True)])
def test_si_la_lista_lleva_dias_quieta_se_mira_si_cambio_de_nombre(hace, quieta):
    antes, vio = _corre(m.lista()), []
    glp.corre(antes, m.ahora(AYER + timedelta(hace)), [], lambda marca, q: vio.append(q) or Lectura(None, "igual", marca, 0))
    assert vio == [quieta]


# --- El interruptor y lo que se publica ------------------------------------------------------------------------------

def _args(**k):
    return argparse.Namespace(**{"archivo": [], "forzar": False} | k)


@pytest.mark.parametrize("texto", ['{"encendida": false}', '{"encendida": "true"}', "{}", "[]", "no es json", None])
def test_apagada_no_pide_nada_y_publica_un_documento_que_no_dibuja(texto, tmp_path, monkeypatch, capsys):
    interruptor = tmp_path / "senal-glp.json"
    if texto is not None:
        interruptor.write_text(texto, encoding="utf-8")
    monkeypatch.setattr(glp.encendida, "__defaults__", (interruptor,))

    def baja(*_):
        raise AssertionError("pidió la lista con la señal apagada")
    assert glp.leer(_args(doc=tmp_path / "d.json"), m.ahora(), baja) == 0
    assert "apagada" in capsys.readouterr().out and not (tmp_path / "d.json").exists()
    glp._guarda(tmp_path / "d.json", glp.inicial())
    assert glp.sitio(_args(doc=tmp_path / "d.json", salida=tmp_path / "sitio" / "senal.json")) == 0
    doc = json.loads((tmp_path / "sitio" / "senal.json").read_text(encoding="utf-8"))
    assert (doc["estado"], doc["datosHasta"], doc["provincias"], doc["dias"]) == ("apagado", None, [], []) and m.fallas(doc) == []


def test_hoy_esta_encendida():
    assert glp.encendida()


@pytest.mark.parametrize("texto", [None, "", "{", '{"schema": "otro/1"}', "[]"])
def test_sin_documento_o_con_uno_roto_sale_el_de_la_semilla(texto, tmp_path):
    if texto is not None:
        (tmp_path / "d.json").write_text(texto, encoding="utf-8")
    glp.sitio(_args(doc=tmp_path / "d.json", salida=tmp_path / "s.json"))
    assert json.loads((tmp_path / "s.json").read_text(encoding="utf-8")) == glp.inicial()


def test_leer_guarda_y_dice_si_fallo(tmp_path, capsys):
    ruta = tmp_path / "nueva" / "d.json"
    assert glp.leer(_args(doc=ruta), m.ahora(), _falla("negado")) == 1
    assert json.loads(ruta.read_text(encoding="utf-8"))["datosHasta"] == "2026-12-29"  # la semilla, con su intento
    assert "::warning::GLP: no se pudo leer la lista (negado)" in capsys.readouterr().out
    antes = ruta.read_text(encoding="utf-8")
    assert glp.leer(_args(doc=ruta), m.ahora(m.HOY + timedelta(2)), _baja(m.lista())) == 1  # no pidió nada, y sigue fallando: no se da por arreglado
    assert ruta.read_text(encoding="utf-8") == antes
    capsys.readouterr()
    assert glp.leer(_args(doc=ruta), m.ahora(m.HOY + timedelta(8)), _baja(m.lista(hasta=m.HOY + timedelta(8)))) == 0
    assert json.loads(ruta.read_text(encoding="utf-8"))["datosHasta"] == "2027-01-06"
    assert glp.leer(_args(doc=ruta), m.ahora(m.HOY + timedelta(8)), _falla("no debía pedir")) == 0  # el mismo día no se pide dos veces


def test_el_ejemplo_del_contrato_es_el_documento_de_la_semilla():
    assert json.loads((m.CONTRATO / "ejemplos" / "glp-senal.json").read_text(encoding="utf-8")) == glp.inicial()
