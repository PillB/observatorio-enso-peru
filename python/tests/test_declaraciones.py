"""Lo dicho por autoridades: la regla, la lista que publica el sitio y cómo llega al tablero. Los titulares son reales, de noviembre y diciembre de 2026."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from enso import declaraciones as D
from enso import news as N
from enso import observatory as obs
from enso.fetch import Fetcher
from enso.tablero import ext_sitio, externo
from enso.tablero.ext_base import FuenteCaida, ListaAtrasada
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
    assert D.tema("Huaicos en 5 viviendas, según MTC") == "cifras"
    assert D.tema(f"{antes} 5 viviendas, según MTC{despues}") is None


def test_lo_que_se_le_pide_al_gobierno_no_lo_dijo_el_gobierno():
    assert D.tema("Huaicos: transportistas entregan al Gobierno lista de 40 tramos") is None
    assert D.tema("Huaicos: Gobierno informa de 40 viviendas dañadas") == "cifras"
    assert D.tema("Senador pide al Gobierno declarar en emergencia la costa de Arequipa por lluvias") is None


@pytest.mark.parametrize("titular", [
    "Suben a 56 fallecidos por huaico en San Gabán mientras MTC despliega rescate", "Keiko Fujimori se pronuncia tras huaico que dejó 10 fallecidos en Puno",
    "Fiscalía investiga a gobernador por huaico con 54 fallecidos", "Detienen a alcalde por huaico que dejó 54 muertos",
    "Transportistas marchan contra el Gobierno por 40 tramos cerrados por huaicos", "Huaico deja 54 fallecidos en obra del MTC", "Evacuación de aguas de lluvias avanza en Piura, informa alcalde",
    "Protesta contra el Gobierno reporta 40 tramos cerrados por huaicos", "MTC criticado por Colegio de Ingenieros: huaicos dejan 40 tramos cerrados, informan vecinos",
    "Reportan desaparición de alcalde tras huaico: 54 fallecidos", "Informan que alcalde de San Gabán murió junto a 5 fallecidos por huaico",
    "Informan vecinos sobre obra del gobierno: 54 fallecidos por huaico", "MTC no reporta los 40 tramos cerrados por huaicos", "MTC no informa ni atiende: vías bloqueadas por huaicos", "Huaicos: MTC olvida tramos cerrados en Arequipa", "Huaicos: MTC olvida tramos con paso restringido y vías restringidas",
    "Alcalde huye mientras vecinos reportan 54 fallecidos por huaico"])
def test_nombrar_a_una_autoridad_no_es_citarla(titular):
    """Atribuirle una cifra a quien no la dio es peor que no mostrarla."""
    assert (D.tema(titular), D.quien(titular)) == (None, "")


@pytest.mark.parametrize("titular, tema, quien", [
    ("Puno: Fiscalía informó que se elevó a 56 la cifra de fallecidos tras el huaico en San Gabán", "cifras", "Fiscalía"),
    ("Huaico en San Gabán: cifra de fallecidos sube a 64 según la Fiscalía y alcalde", "cifras", "Fiscalía"),
    ("Huaico en Puno: alcalde confirma tres fallecidos", "cifras", "Alcalde"),
    ("Más de 1700 personas afectadas con huaicos y lluvias en Arequipa reporta el COER", "cifras", "COER"),
    ("Huaico en San Gabán: “Todavía faltan encontrar seis o siete cuerpos”, afirmó Keiko Fujimori", "cifras", "Keiko Fujimori"),
    ("Arequipa: Fuerzas Armadas evacuaron a 248 personas varadas por derrumbes en la Panamericana Sur", "evacuacion", "Fuerzas Armadas"),
    ("Gobierno activa puente marítimo por huaicos: Marina traslada a varados", "evacuacion", "Marina"),
    ("Lluvia extrema en Piura: PNP rescata y evacúa a 480 personas atrapadas por inundación", "evacuacion", "PNP")])
def test_se_reconoce_a_quien_da_la_cifra_o_hace_la_evacuacion(titular, tema, quien):
    assert (D.tema(titular), D.quien(titular)) == (tema, quien)


def test_dos_autoridades_con_cifras_distintas_salen_las_dos_y_dos_emergencias_tambien():
    titulares = ["Puno: COER reporta 54 fallecidos por huaico en San Gabán", "Puno: Fiscalía confirma 56 fallecidos por huaico en San Gabán", "Puno: Fiscalía confirma 55 fallecidos por huaico en San Gabán",
                 "Gobierno declara en emergencia el sistema eléctrico por El Niño", "Gobierno declara emergencia sanitaria por El Niño", "MINEM declara en emergencia el sistema eléctrico por El Niño"]
    lista = D.declaraciones([_nota(n, t, n + 1) for n, t in enumerate(titulares)], AHORA)
    assert [d["titular"] for d in lista] == [titulares[i] for i in (0, 1, 3, 4)]


@pytest.mark.parametrize("vieja, nueva, salen", [
    ("COER reporta 34 fallecidos por huaico en Puno", "COER Puno reporta 54 fallecidos por huaico", 1), ("Alcalde de San Gabán reporta 34 fallecidos por huaico en Puno", "Puno: alcalde reporta 73 muertos por huaico", 1),
    ("Presidenta Keiko Fujimori confirma 5 viviendas dañadas por huaicos en Puno", "Keiko Fujimori confirma 7 viviendas dañadas por huaicos en Puno", 1),
    ("Ministro Vinelli reporta 5 viviendas dañadas por huaicos en Puno", "Ministro Arnillas reporta 7 viviendas dañadas por huaicos en Puno", 2)])
def test_una_misma_autoridad_escrita_de_dos_formas_sale_una_vez(vieja, nueva, salen):
    lista = D.declaraciones([_nota(1, vieja, 5), _nota(2, nueva, 2)], AHORA)
    assert len(lista) == salen and lista[0]["titular"] == nueva


@pytest.mark.parametrize("antes, horas, salen", [
    ("Gobierno lamenta 32 fallecidos por huaico en Puno", 27, 1), ("Gobierno lamenta 32 fallecidos por huaico en Puno", 25, 2),
    ("Gobierno lamenta 32 fallecidos por huaico en Cusco", 27, 2), ("Gobierno informa de 32 viviendas dañadas por huaicos en Puno", 27, 2)])
def test_un_conteo_de_muertos_de_mas_de_un_dia_antes_que_otro_del_mismo_lugar_ya_no_sale(antes, horas, salen):
    """El 24 de diciembre salían juntos 64, 54, 54, 34, 32 y 23 muertos por el mismo huaico de Puno."""
    assert len(D.declaraciones([_nota(1, antes, horas), _nota(2, "Fiscalía confirma 64 muertos por huaico en Puno", 2)], AHORA)) == salen


def test_un_conteo_de_tramos_no_quita_uno_de_muertos():
    assert len(D.declaraciones([_nota(1, "Gobierno lamenta 32 fallecidos por huaico en Puno", 27), _nota(2, "MTC informa de 40 viviendas dañadas por huaicos en Puno", 2)], AHORA)) == 2


def test_salen_quince_a_lo_mas_las_mas_nuevas():
    regiones = ("Amazonas", "Áncash", "Apurímac", "Arequipa", "Ayacucho", "Cajamarca", "Cusco", "Huancavelica", "Huánuco", "Ica", "Junín", "La Libertad", "Lambayeque", "Lima", "Loreto", "Pasco", "Piura")
    lista = D.declaraciones([_nota(n, f"Huaicos en 5 viviendas de {r}, según MTC", n + 1) for n, r in enumerate(regiones)], AHORA)
    assert len(lista) == 15 and lista[0]["titular"].startswith("Huaicos en 5 viviendas de Amazonas")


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
    assert una["nombre"] == f"«{HUAICOS}» (Diario Correo). Autoridad: Ministro Arnillas"
    assert (una["id"], una["dimension"], una["ambito"]["codigo"], una["datosHasta"], una["enlace"]) == (f"declaracion:{1:016x}", "impacto", "04", "2026-12-28T20:00:00Z", "https://medio.pe/1")
    [dos] = _lee(_copia([_nota(3, "MTC anuncia ruta alterna entre Lima y Arequipa tras huaicos")])).indicadores
    assert (dos["ambito"]["codigo"], dos["dimension"]) == ("PE", "transporte")
    assert una["valor"] is None and una["denominador"] is None and una["nivel"] is None and "No está comprobado" in lectura.detalle


def test_una_copia_vieja_se_dice_y_una_sin_la_lista_no_pasa_por_un_dia_sin_declaraciones():
    copia = _copia([_nota(1, HUAICOS, 5)])
    assert _lee(copia, "2026-12-30T07:00:01Z").indicadores[0]["estado"] == "atrasado"
    assert _lee(copia | {"declaraciones": []}).indicadores == []
    with pytest.raises(ListaAtrasada, match="no publica desde ayer"):
        _lee(copia | {"declaraciones": []}, "2026-12-30T07:00:01Z")
    with pytest.raises(FuenteCaida, match="declaraciones"):
        _lee({k: v for k, v in copia.items() if k != "declaraciones"})
    with pytest.raises(FuenteCaida, match="titulares"):
        ext_sitio.dicho_por_autoridades(contexto("2026-12-29T01:05:00Z", estado={}))


def test_una_fila_mal_formada_se_salta_y_se_dice_y_si_son_varias_cambio_la_lista():
    """Una sola fila que el contrato no acepta haría rechazar el documento, con los datos de todas las fuentes."""
    copia = _copia([_nota(n, f"Huaicos en 5 viviendas de {r}, según MTC", n + 1) for n, r in enumerate(("Lima", "Ica", "Piura", "Puno"))])
    for mala in ({"id": "a b"}, {"quien": None}, {"titular": ""}, {"url": None}, {"departments": ["99"]}, {"departments": 5}, {"titular": "Media \ud800 letra"}, {"tema": "otro"}, {"hora": "ayer"}):
        filas = [copia["declaraciones"][0] | mala, *copia["declaraciones"][1:]]
        lectura = _lee(copia | {"declaraciones": filas})
        assert len(lectura.indicadores) == 3 and "1 sin leer" in lectura.avisos[0][1], mala
        with pytest.raises(FuenteCaida, match="no se leen 4 de 4"):
            _lee(copia | {"declaraciones": [d | mala | ({} if "id" in mala else {"id": str(n)}) | ({"id": f"a {n}"} if "id" in mala else {}) for n, d in enumerate(filas)]})


def test_sin_enlace_seguro_va_sin_enlace_y_repetida_futura_o_de_mas_de_tres_dias_no_sale():
    copia = _copia([_nota(1, HUAICOS, 5)])
    [d] = copia["declaraciones"]
    assert _lee(copia | {"declaraciones": [d | {"url": "http://medio.pe/1"}]}).indicadores[0]["enlace"] is None
    assert len(_lee(copia | {"declaraciones": [d, d]}).indicadores) == 1
    assert _lee(copia | {"declaraciones": [d | {"hora": "2026-12-29T01:06:00Z"}]}).indicadores == []
    fresca = copia | {"generatedAt": "2026-12-31T19:30:00Z"}
    assert _lee(fresca, "2026-12-31T20:01:00Z").indicadores == [] and len(_lee(fresca, "2026-12-31T19:59:00Z").indicadores) == 1


def test_un_dia_sin_declaraciones_no_es_una_falla():
    ctx = contexto("2026-12-29T01:05:00Z", estado={})
    ctx.pedir = lambda clave, url: json.dumps(_copia([_nota(1, "Huaico bloquea la Panamericana Sur en Atico")])).encode()
    ext_sitio.titulares(ctx)
    ficha, filas, _ = externo.lee_fuente(ext_sitio.DICHOS, ext_sitio.dicho_por_autoridades, ctx)
    assert (ficha["estado"], filas) == ("ok", [])


RSS = """<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>Andina</title><item><title>{}</title><link>https://andina.pe/agencia/noticia-1.aspx</link>
<guid>https://andina.pe/agencia/noticia-1.aspx</guid><pubDate>Mon, 28 Dec 2026 20:00:00 GMT</pubDate><description>Panamericana Sur</description></item></channel></rss>"""


def test_el_sitio_publica_la_lista_con_el_titular_corregido_y_no_con_el_de_antes(tmp_path, monkeypatch):
    """El histórico guarda las dos versiones de la nota. La primera decía 74 huaicos."""
    monkeypatch.setattr(N, "FEEDS", [N.FEED_BY_ID["andina"]])
    real, sitio, publicado = httpx.Client, tmp_path / "site", []
    (sitio / "news").mkdir(parents=True)
    errado = HUAICOS.replace("47", "74")
    for titular in (errado, HUAICOS, errado):
        cuerpo = RSS.format(titular).encode()
        monkeypatch.setattr(httpx, "Client", lambda cuerpo=cuerpo, **kw: real(**{**kw, "transport": httpx.MockTransport(lambda req: httpx.Response(200, content=cuerpo, headers={"content-type": "application/rss+xml"}))}))
        fetcher = Fetcher(polite_delay=0)
        ahora = AHORA + timedelta(hours=len(publicado))
        publicado.append(obs.acquire_news(fetcher, None, obs.PreviousPublication(str(sitio), fetcher), obs.EventLog(), ahora, None))
        (sitio / "news" / "items.jsonl").write_text(publicado[-1]["jsonl"], encoding="utf-8")
        (sitio / "news" / "feeds.json").write_text(json.dumps(publicado[-1]["feeds"]), encoding="utf-8")
    assert [len(p["items"]) for p in publicado] == [1, 2, 2]  # el regreso al primer titular no agrega una línea
    assert [[d["titular"] for d in p["clusters"]["declaraciones"]] for p in publicado] == [[errado], [HUAICOS], [errado]]


def test_si_el_medio_vuelve_a_su_primer_titular_vale_el_que_trae_hoy():
    """El histórico no repite un titular ya visto: su última línea es el de en medio."""
    hoy, medio = _nota(1, HUAICOS, 5), _nota(2, HUAICOS.replace("47", "74"), 5, link="https://medio.pe/1", first_seen="2026-12-29T00:30:00+00:00")
    assert [n["title"] for n in N.vigentes([hoy, medio])] == [medio["title"]]
    assert [n["title"] for n in N.vigentes([hoy, medio], [hoy])] == [g["title"] for g in N.cluster([hoy, medio], AHORA, current=[hoy])] == [HUAICOS]


def test_si_la_copia_no_llega_no_queda_un_hueco_por_cada_declaracion():
    ctx = contexto("2026-12-29T01:05:00Z", estado={})
    ctx.pedir = lambda clave, url: json.dumps(_copia([_nota(1, HUAICOS, 5), _nota(2, CIERRE, 2)])).encode()
    ext_sitio.titulares(ctx)
    assert len(externo.lee_fuente(ext_sitio.DICHOS, ext_sitio.dicho_por_autoridades, ctx)[1]) == 2
    del ctx.capas["titulares"]
    ficha, filas, _ = externo.lee_fuente(ext_sitio.DICHOS, ext_sitio.dicho_por_autoridades, ctx)
    assert ficha["estado"] == "error" and [i["id"] for i in filas] == ["declaraciones:PE"]


def _etiquetados(archivo: str) -> list[dict]:
    return json.loads((FIXTURES.parent / archivo).read_text(encoding="utf-8"))["titulares"]


def test_con_titulares_que_no_conocia_la_regla_acierta_en_nueve_de_cada_diez():
    """La tanda 4 se bajó con la regla ya cerrada. Solo trae emergencias y cifras: las demás no se midieron."""
    nuevos = [e for e in _etiquetados("declaraciones-otros-anios.json") if e["tanda"] == 4]
    elige = [e["acierta"] for e in nuevos if D.tema(e["titular"])]
    assert len(elige) >= 25 and sum(elige) / len(elige) >= 0.9
    assert {D.tema(e["titular"]) for e in nuevos} == {"emergencia", "cifras"}


def test_un_conteo_de_vias_es_de_vias_y_no_una_cifra():
    """Las cifras se muestran y las vías no: el conteo oficial de vías es el del MTC."""
    assert D.tema("Sutran reporta 13 tramos interrumpidos y 13 restringidos por lluvias y huaicos en Perú") == D.tema("Huaicos afectan 40 tramos, según MTC") == "vias"


def test_no_elige_lo_que_ya_se_sabe_que_es_un_error():
    """Pedidos, paros, sismos y obras que la regla eligió antes, en titulares de 2015 a 2025."""
    assert [e["titular"] for e in _etiquetados("declaraciones-otros-anios.json") if e["tanda"] < 4 and not e["acierta"] and D.tema(e["titular"])] == []


def test_cerrar_la_regla_no_dejo_fuera_mas_de_unos_pocos_buenos():
    buenos = [e for e in _etiquetados("declaraciones-etiquetadas.json") + _etiquetados("declaraciones-otros-anios.json") if e["acierta"]]
    assert sum(bool(D.tema(e["titular"])) for e in buenos) / len(buenos) >= 0.9


def test_un_grupo_grande_enlaza_la_primera_nota_y_las_siete_mas_nuevas():
    """Con las ocho más viejas, el tablero no veía el cierre de 15 días de la Panamericana Sur."""
    notas = [_nota(n, "Huaico bloquea la Panamericana Sur en Atico", 40 - n, outlet=f"Medio {n}") for n in range(12)]
    [grupo] = N.cluster(notas, AHORA)
    assert (grupo["count"], [l["outlet"] for l in grupo["links"]]) == (12, ["Medio 0", *(f"Medio {n}" for n in range(5, 12))])
    [chico] = N.cluster(notas[:8], AHORA)
    assert len(chico["links"]) == 8
