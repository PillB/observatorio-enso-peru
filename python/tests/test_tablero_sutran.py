"""Las alertas de la SUTRAN que deja el equipo (enso/tablero/ext_sutran.py). La entrega es la del 29 de diciembre de 2026, 23:40: 22 vías
interrumpidas y 25 restringidas, contadas también en la página."""

from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import pytest

from enso.tablero import ext_ritmo, ext_sutran, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

FIXTURES = Path(__file__).parent / "fixtures" / "tablero" / "sutran"
TABLA = (FIXTURES / "vias-sutran.csv").read_text(encoding="utf-8")
CORTE = json.loads((FIXTURES / "vias-sutran-corte.json").read_text(encoding="utf-8"))
NO_HAY = FuenteCaida("no respondió (HTTP 404)", "HTTP 404")


def corre(tabla: str = TABLA, corte=CORTE, estado=None, ahora="2026-12-30T06:00:00Z"):
    """(filas por id, ficha, eventos, contexto) como las vería el documento."""
    def pedir(clave: str, url: str) -> bytes:
        rama = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-sutran/"
        cuerpo = {("vias-sutran.csv", rama + "vias_sutran.csv"): tabla, ("vias-sutran-corte.json", rama + "vias_sutran_corte.json"): corte}[clave, url]
        if isinstance(cuerpo, Exception):
            raise cuerpo
        return (cuerpo if isinstance(cuerpo, str) else json.dumps(cuerpo)).encode()
    ctx = Contexto(desde_iso(ahora), pedir, {} if estado is None else estado)
    ficha, filas, eventos = externo.lee_fuente(ext_sutran.SUTRAN, ext_sutran.alertas, ctx)
    return {i["id"]: i for i in filas}, ficha, eventos, ctx


def test_salen_las_47_con_su_lugar_su_corte_y_como_se_leyeron():
    filas, ficha, eventos, _ = corre()
    assert len(filas) == 47 and eventos == [] and ficha["estado"] == "ok"
    assert sum(f["nombre"].startswith("interrumpido\n") for f in filas.values()) == 22
    ocona = filas["via-sutran:SIGEA-251226-01"]
    assert ocona["nombre"] == "interrumpido\nPE-1S, km 763 a 771\nmovimiento en masa\n2026-12-25"
    assert ocona["ambito"] == {"nivel": "distrito", "codigo": "040206", "nombre": "Ocoña (Arequipa)"}
    assert ocona["enlace"].startswith("https://alertasviales.sutran.gob.pe/alerta/")


def test_dice_de_que_hora_es_y_como_se_leyo():
    filas, ficha, _, _ = corre()
    assert {f["datosHasta"] for f in filas.values()} == {ficha["datosHasta"]} == {"2026-12-30T04:40:20Z"}
    assert "rechaza a los programas" in ficha["detalle"]


def test_no_lleva_valor_ni_nivel_para_que_nadie_la_sume_al_mtc():
    assert {(f["valor"], f["denominador"], f["nivel"]) for f in corre()[0].values()} == {(None, None, None)}


def test_una_captura_hecha_a_mano_lo_dice_y_una_que_no_dice_como_se_leyo_no_sale():
    assert "Una persona la bajó" in corre(corte={**CORTE, "metodo": "manual-json"})[1]["detalle"]
    assert "no dice cómo se leyó" in corre(corte={**CORTE, "metodo": "otro"})[1]["detalle"]


def test_antes_de_la_primera_entrega_no_hay_falla_ni_aviso():
    filas, ficha, eventos, ctx = corre(corte=NO_HAY)
    assert (filas, eventos, ficha["estado"], ficha["datosHasta"]) == ({}, [], "ok", None) and "Sin entregas" in ficha["detalle"]
    assert ext_ritmo.por_avisar(ctx, [ficha], {}) == []


def test_si_ya_hubo_una_entrega_y_la_rama_falta_es_una_falla():
    estado: dict = {}
    corre(estado=estado)
    assert corre(corte=NO_HAY, estado=estado)[1]["estado"] == "error"
    assert corre(corte=FuenteCaida("no respondió a tiempo", "ReadTimeout"))[1]["estado"] == "error"


@pytest.mark.parametrize("ahora, estado, cuantas", [
    ("2026-12-31T04:40:00Z", "ok", 47),  # 23 h 59 min
    ("2026-12-31T04:41:00Z", "atrasado", 47),
    ("2027-01-02T04:41:00Z", "atrasado", 0),  # más de 72 h
])
def test_pasado_un_dia_sale_atrasada_y_pasados_tres_no_se_lista(ahora, estado, cuantas):
    filas, ficha, _, ctx = corre(ahora=ahora)
    assert (ficha["estado"], len(filas)) == (estado, cuantas)
    if estado == "atrasado":
        assert "29/12 a las 23:40" in ficha["detalle"]


def test_si_nadie_deja_otra_lista_se_avisa_a_quien_la_baja_y_no_a_la_sutran():
    _, ficha, _, ctx = corre(ahora="2026-12-31T04:41:00Z")
    assert ext_ritmo.por_avisar(ctx, [ficha], {}) == []
    ctx.ahora += timedelta(hours=ext_ritmo.MARGEN_MINIMO)
    assert [a["causa"] for a in ext_ritmo.por_avisar(ctx, [ficha], {})] == ["nuestro"]


def test_una_lista_vacia_es_una_falla_y_una_sin_vias_afectadas_no():
    cabecera, ceros = TABLA.split("\n")[0] + "\n", {"interrumpidas": 0, "restringidas": 0}
    assert corre(cabecera, {**CORTE, **ceros, "visibles": 0, "normales": 0})[1]["estado"] == "error"
    filas, ficha, _, _ = corre(cabecera, {**CORTE, **ceros, "visibles": 36})
    assert (filas, ficha["estado"], ficha["datosHasta"]) == ({}, "ok", "2026-12-30T04:40:20Z")


def test_una_alerta_deja_de_salir_al_terminar_su_ultimo_dia():
    # SIGEA-261226-01 vale hasta el 30: sigue a las 23:59 de Lima y sale a las 00:00.
    assert "via-sutran:SIGEA-261226-01" in corre(ahora="2026-12-31T04:59:00Z")[0]
    filas, ficha, _, _ = corre(ahora="2026-12-31T05:00:00Z")
    fuera = TABLA.count(",2026-12-30,")
    assert "via-sutran:SIGEA-261226-01" not in filas and len(filas) == 47 - fuera
    assert f"{fuera} alertas cuyo plazo terminó después del corte ya no se listan" in ficha["detalle"] and "plazo" not in corre()[1]["detalle"]


def test_una_que_la_sutran_sigue_mostrando_con_el_plazo_pasado_no_se_quita():
    pasada = TABLA.replace("2026-12-25,2026-12-31,", "2026-12-25,2026-12-28,", 1)
    assert pasada != TABLA and len(corre(tabla=pasada)[0]) == 47


@pytest.mark.parametrize("de, a", [
    ("km 763 a 771", "llamar a Fulano 999999999"), ("PE-1S,km 763", "Ruta de Fulano,km 763"), ("SIGEA-251226-01,", "SIGEA-251226-03,"),
    ("040206,Arequipa,Camaná,Ocoña,PE-1S,km 763", "049999,Arequipa,Camaná,Ocoña,PE-1S,km 763"), ("SIGEA-251226-01,interrumpido", "SIGEA-251226-01,restringido"),
    ("SIGEA-251226-01,interrumpido", "SIGEA-251226-01,normal"), ("2026-12-25,2026-12-31,2026-12-29T22:01", "2026-12-35,2026-12-31,2026-12-29T22:01"),
    ("enlace\n", "otro\n"), ("Arequipa,Camaná,Ocoña", "Arequipa,Camaná,Fulano"), ("2026-12-27T15:33:45.562Z", "avisar a Fulano"), ("-5.384461553692219", "Fulano"),
    ("fenomenos_naturales.movimientos_en_masa", "fenomenos_naturales.fulano_de_tal"), ("https://alertasviales.sutran.gob.pe/alerta/ef9f", "https://otro.example/alerta/ef9f"),
])
def test_una_entrega_a_medias_o_con_texto_libre_no_publica_ninguna_alerta(de, a):
    assert TABLA.count(de) >= 1
    filas, ficha, eventos, _ = corre(tabla=TABLA.replace(de, a, 1))
    assert ficha["estado"] == "error" and list(filas) == ["sutran-alertas:PE"] and eventos[0]["code"] == "tablero-fuente-caida"
    assert "Fulano" not in json.dumps([ficha, eventos, filas])


@pytest.mark.parametrize("cabecera, celda", [(",descripcion", ",Fulano 999999999"), ("", ",Fulano 999999999")])
def test_una_columna_de_mas_detiene_la_entrega_porque_la_rama_es_publica(cabecera, celda):
    titulos, primera, resto = TABLA.split("\n", 2)
    filas, ficha, eventos, _ = corre(tabla="\n".join([titulos.rstrip("\r") + cabecera, primera.rstrip("\r") + celda, resto]))
    assert list(filas) == ["sutran-alertas:PE"] and "trae otra forma" in ficha["detalle"] and "Fulano" not in json.dumps([ficha, eventos, filas])
    assert "columna" not in ficha["detalle"] and "retirarla de la rama" in json.dumps(eventos, ensure_ascii=False)  # a quien la mantiene, no en la página pública


@pytest.mark.parametrize("cambio", [{"esquema": "x"}, {"interrumpidas": 21}, {"interrumpidas": 21, "visibles": 82}, {"normales": 35}, {"restringidas": None}, {"corte": "2026-12-29T23:40:20"}, {"corte": "2026-12-31T00:00:00Z"}])
def test_un_corte_que_no_cuadra_detiene_la_entrega(cambio):
    assert corre(corte={**CORTE, **cambio})[1]["estado"] == "error"


@pytest.mark.parametrize("cambio", [{"nota": "avisar a Fulano"}, {"id_extraccion": "Fulano"}, {"corte": "avisar a Fulano"}, {"sin_distrito": "Fulano"}, {"total": "Fulano"}])
def test_el_corte_tampoco_trae_texto_libre_y_la_pantalla_no_lo_anuncia(cambio):
    filas, ficha, eventos, _ = corre(corte={**CORTE, **cambio})
    assert list(filas) == ["sutran-alertas:PE"] and "Fulano" not in json.dumps([ficha, eventos, filas]) and "rama" not in ficha["detalle"]
