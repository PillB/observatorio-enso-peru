"""Lo dicho por autoridades: la regla, la lista que publica el sitio y cómo llega al tablero. Los titulares son reales, de noviembre y diciembre de 2026."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import pytest
from enso import declaraciones as D
from enso import news as N
from enso.tablero import ext_sitio, externo
from enso.tablero.ext_base import FuenteCaida
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = datetime(2026, 12, 29, 1, tzinfo=timezone.utc)
HUAICOS = "Arequipa: 47 huaicos afectan 62 kilómetros de la Panamericana Sur y ministro Arnillas piden no viajar"
CIERRE = "Ministro de Transportes ratifica restricción de tránsito en tramo Atico-Ocoña debido a bloqueos causados por derrumbes"


@pytest.mark.parametrize("titular, tema, quien", [
    (HUAICOS, "cifras", "Ministro Arnillas"), (CIERRE, "vias", "Ministro de Transportes"),
    ("¡A tomar precauciones! MTC anuncia cierre de la Panamericana Sur por 15 días por huaicos", "vias", "MTC"),
    ("Gobierno atiende emergencias de El Niño: presidenta Keiko Fujimori dijo que 600 personas fueron evacuadas en Arequipa", "evacuacion", "Presidenta Keiko Fujimori"),
    ("GOBIERNO DECLARA EN EMERGENCIA EL SISTEMA ELÉCTRICO NACIONAL HASTA MAYO DE 2027 ANTE EL FENÓMENO EL NIÑO", "emergencia", "Gobierno"),
    ("Puno: Alcalde de San Gabán reporta 73 muertos tras deslizamiento", "cifras", "Alcalde de San Gabán"),
    ("Alcalde de Tumbes alerta por lluvias e inundaciones: más de 200 viviendas resultaron afectadas", "cifras", "Alcalde de Tumbes")])
def test_se_reconoce_quien_hablo_y_de_que(titular, tema, quien):
    assert (D.tema(titular), D.quien(titular)) == (tema, quien)


@pytest.mark.parametrize("titular", [
    "Reclaman al Gobierno tres helicópteros prometidos para evacuar a fallecidos y heridos en huaico en Puno",
    "Viviendas colapsan tras las intensas lluvias en Piura y familias piden albergues al Gobierno",
    "El Niño en Paraguay: Gobierno declara catástrofe climática por 120 días tras 26 muertes y más de 42 mil familias afectadas",
    "Huaico en Puno deja 54 muertos: las versiones enfrentadas del MTC y los transportistas sobre la tragedia",
    "Huaicos en Arequipa: MTC evalúa habilitar la antigua Panamericana Sur como ruta alterna, pero con restricciones para circular",
    "Fenómeno El Niño: Gobierno prepara albergues para 30 mil evacuados ante un eventuales desastres naturales",
    "Senamhi prevé que el río Piura alcanzará esta noche un caudal máximo de 1700 m³/s",
    "Huaicos dejan 20 vehículos varados en la Panamericana Sur", "Ministro de Economía anuncia el presupuesto de 2027"])
def test_un_pedido_un_pronostico_o_lo_de_otro_pais_no_es_una_declaracion(titular):
    assert D.tema(titular) is None


@pytest.mark.parametrize("antes, despues", [
    ("Huaicos podrían dañar", ""), ("Prevención ante huaicos:", ""), ("Riesgo de huaicos en", ""), ("Peligro de huaicos en", ""), ("Posibles huaicos en", ""), ("Ante un eventual huaico,", ""),
    ("Consejos por huaicos en", ""), ("Se recomienda no usar", " por huaicos"), ("Huaicos: qué hacer en", ""), ("Bonos por huaicos en", ""), ("Critican la limpieza de huaicos en", ""),
    ("Cuestionan la limpieza de huaicos en", ""), ("Exigen limpiar huaicos en", ""), ("Reclaman limpiar huaicos en", ""), ("Vecinos piden limpiar huaicos en", ""), ("Evalúan cerrar por huaicos", ""),
    ("Solicitan limpiar huaicos en", ""), ("Congreso cita por huaicos en", ""), ("Congresista visita huaicos en", ""), ("Las versiones sobre huaicos en", ""), ("Simulacro de huaicos en", ""),
    ("Exhortan a no cruzar huaicos en", ""), ("Preparan limpieza de huaicos en", ""), ("Culmina la limpieza de huaicos en", ""), ("Colombia: huaicos en", ""), ("Ecuador: huaicos en", ""), ("Bolivia: huaicos en", ""),
    ("Chile: huaicos en", ""), ("Argentina: huaicos en", ""), ("Brasil: huaicos en", ""), ("México: huaicos en", ""), ("Venezuela: huaicos en", ""), ("Paraguay: huaicos en", ""),
    ("Se reabre el paso tras huaicos en", ""), ("Restablecen el paso tras huaicos en", ""), ("Rehabilitan tras huaicos", ""), ("¿Huaicos en", "?"), ("EN VIVO: huaicos en", "")])
def test_una_sola_palabra_basta_para_que_no_sea_una_declaracion(antes, despues):
    """Con «Huaicos en» en su lugar, el mismo titular sí lo es."""
    assert D.tema("Huaicos en 5 tramos, según MTC") == "cifras"
    assert D.tema(f"{antes} 5 tramos, según MTC{despues}") is None


def test_lo_que_se_le_pide_al_gobierno_no_lo_dijo_el_gobierno():
    assert D.tema("Huaicos: transportistas entregan al Gobierno lista de 40 tramos") is None
    assert D.tema("Huaicos: Gobierno entrega a transportistas lista de 40 tramos") == "cifras"


def test_salen_doce_a_lo_mas_las_mas_nuevas():
    regiones = ("Amazonas", "Áncash", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Cusco", "Huancavelica", "Huánuco", "Ica", "Junín", "La Libertad", "Lambayeque", "Lima")
    lista = D.declaraciones([_nota(n, f"Huaicos en 5 tramos de {r}, según MTC", n + 1) for n, r in enumerate(regiones)], AHORA)
    assert len(lista) == 12 and lista[0]["titular"].startswith("Huaicos en 5 tramos de Amazonas")


def _nota(n: int, titular: str, horas: float = 1, **mas) -> dict:
    cuando = (AHORA - timedelta(hours=horas)).isoformat()
    return {"id": f"{n:016x}", "title": titular, "published": cuando, "first_seen": cuando, "region": "peru", "outlet": "Diario Correo", "summary": "", "feed": "x", "kind": "diario",
            "link": f"https://medio.pe/{n}", "relevance": "impacto", "departments": ["10"], "hazards": ["huaico"]} | mas


def test_un_mismo_anuncio_sale_una_vez_con_su_lugar_y_no_el_del_medio():
    """La nota viene de un medio de Huánuco (10) y habla de Arequipa (04)."""
    otra = HUAICOS.replace("47", "45")
    lista = D.declaraciones([_nota(1, otra, 9), _nota(2, HUAICOS, 5), _nota(3, CIERRE, 2)], AHORA)
    assert [(d["titular"], d["departments"], d["tema"]) for d in lista] == [(CIERRE, ["04"], "vias"), (HUAICOS, ["04"], "cifras")]


@pytest.mark.parametrize("mas, sale", [({}, True), ({"region": "mundo"}, False), ({"published": "2026-12-26T00:59:59+00:00"}, False), ({"published": "2026-12-29T01:00:01+00:00"}, False), ({"published": None}, False)])
def test_solo_lo_del_peru_de_los_ultimos_tres_dias(mas, sale):
    assert bool(D.declaraciones([_nota(1, HUAICOS, **mas)], AHORA)) is sale


def _copia(notas: list[dict]) -> dict:
    return {"generatedAt": AHORA.isoformat(), "clusters": N.cluster(notas, AHORA), "declaraciones": D.declaraciones(notas, AHORA)}


def _lee(copia: dict, ahora: str = "2026-12-29T01:05:00Z"):
    ctx = contexto(ahora, estado={})
    ctx.pedir = lambda clave, url: json.dumps(copia).encode()
    ext_sitio.titulares(ctx)
    return ext_sitio.dicho_por_autoridades(ctx)


def test_en_el_tablero_dice_quien_el_texto_el_medio_la_hora_y_el_enlace_sin_ninguna_cifra():
    lectura = _lee(_copia([_nota(1, HUAICOS, 5)]))
    [una] = lectura.indicadores
    assert una["nombre"] == f"Ministro Arnillas: «{HUAICOS}» (Diario Correo)"
    assert (una["id"], una["dimension"], una["ambito"]["codigo"], una["datosHasta"], una["enlace"]) == (f"declaracion:{1:016x}", "impacto", "04", "2026-12-28T20:00:00Z", "https://medio.pe/1")
    assert una["valor"] is None and una["denominador"] is None and una["nivel"] is None and "No está comprobado" in lectura.detalle


def test_una_copia_vieja_se_dice_y_una_sin_la_lista_no_pasa_por_un_dia_sin_declaraciones():
    copia = _copia([_nota(1, HUAICOS, 5)])
    assert _lee(copia, "2026-12-30T07:00:01Z").indicadores[0]["estado"] == "atrasado"
    assert _lee(copia | {"declaraciones": []}).indicadores == []
    with pytest.raises(FuenteCaida, match="declaraciones"):
        _lee({k: v for k, v in copia.items() if k != "declaraciones"})
    with pytest.raises(FuenteCaida, match="titulares"):
        ext_sitio.dicho_por_autoridades(contexto("2026-12-29T01:05:00Z", estado={}))


def test_si_la_copia_no_llega_no_queda_un_hueco_por_cada_declaracion():
    ctx = contexto("2026-12-29T01:05:00Z", estado={})
    ctx.pedir = lambda clave, url: json.dumps(_copia([_nota(1, HUAICOS, 5), _nota(2, CIERRE, 2)])).encode()
    ext_sitio.titulares(ctx)
    assert len(externo.lee_fuente(ext_sitio.DICHOS, ext_sitio.dicho_por_autoridades, ctx)[1]) == 2
    del ctx.capas["titulares"]
    ficha, filas, _ = externo.lee_fuente(ext_sitio.DICHOS, ext_sitio.dicho_por_autoridades, ctx)
    assert ficha["estado"] == "error" and [i["id"] for i in filas] == ["declaraciones:PE"]


def test_la_regla_acierta_en_85_de_cada_100_titulares_etiquetados():
    etiquetas = json.loads((FIXTURES.parent / "declaraciones-etiquetadas.json").read_text(encoding="utf-8"))["titulares"]
    elige = [e["acierta"] for e in etiquetas if D.tema(e["titular"])]
    assert len(elige) >= 60 and sum(elige) / len(elige) >= 0.85
    assert sum(elige) == sum(e["acierta"] for e in etiquetas)  # mejorarla no deja fuera ninguno bueno


def test_un_grupo_grande_enlaza_la_primera_nota_y_las_siete_mas_nuevas():
    """Con las ocho más viejas, el tablero no veía el cierre de 15 días de la Panamericana Sur."""
    notas = [_nota(n, "Huaico bloquea la Panamericana Sur en Atico", 40 - n, outlet=f"Medio {n}") for n in range(12)]
    [grupo] = N.cluster(notas, AHORA)
    assert (grupo["count"], [l["outlet"] for l in grupo["links"]]) == (12, ["Medio 0", *(f"Medio {n}" for n in range(5, 12))])
    [chico] = N.cluster(notas[:8], AHORA)
    assert len(chico["links"]) == 8
