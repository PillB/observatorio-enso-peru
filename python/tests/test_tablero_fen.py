"""Los datos sobre El Niño del 24-12-2026 (``data/tablero/fen-2026-12-24``) y los indicadores que salen de ellos.

Los valores esperados vienen de lo que publica cada institución (el total de un decreto, de una nota o de un reporte),
no de lo que calcula ``tools.tablero_fen``.
"""

from __future__ import annotations

import csv
import json
import re

import pytest
from enso import geo
from tools import tablero_fen as T
from tools import tablero_fen_peligro as P

TABLAS = {t["id"]: t for t in json.loads((T.BASE / "tablas.json").read_text(encoding="utf-8"))["tablas"]}


def _indicadores() -> dict[str, dict]:
    return {i["id"]: i for d in T.documento()["dimensiones"] for i in d["indicadores"]}


def _suma(nombre: str, columna: str) -> int:
    return sum(int(f[columna] or 0) for f in T.tabla(nombre))


def test_el_anexo_del_decreto_esta_completo():
    # DS 158-2026-PCM: 904 distritos de 19 departamentos (Andina, 14-12-2026).
    deficit = T.tabla("deficit_hidrico_distritos")
    assert (len({(f["ubigeo"], f["distrito"]) for f in deficit}), len({f["ubigeo"][:2] for f in deficit})) == (904, 19)


@pytest.mark.parametrize(("nombre", "columna", "total"), [
    ("riesgo_lluvias", "distritos_muy_alto", 292),  # INDECI, 24-12-2026
    # Defensoría, reporte 272: 150 activos y 42 latentes; fuera de los departamentos, 13 multirregionales (8 activos)
    # y 1 nacional activo. 150 - 8 - 1 = 141 y 42 - 5 = 37.
    ("regiones", "conflictos_activos_oct2026", 141), ("regiones", "conflictos_latentes_oct2026", 37),
])
def test_las_tablas_suman_lo_que_publica_cada_institucion(nombre, columna, total):
    assert _suma(nombre, columna) == total


def test_el_dengue_nacional_cuadra_con_sus_partes():
    # CDC-MINSA, 24-12-2026: 200 078 casos = 127 708 confirmados + 72 370 probables; 431 = 315 + 116 fallecidos.
    d = {k: int(v) for k, v in T.tabla("dengue_nacional")[0].items() if v.isdigit()}
    assert d["casos"] == d["confirmados"] + d["probables"] == 200078
    assert d["fallecidos"] == d["fallecidos_confirmados"] + d["fallecidos_investigacion"] == 431


def test_cada_ubigeo_existe_y_es_del_departamento_que_dice_la_fila():
    gz = geo.gazetteer()
    vistos = 0
    for nombre in TABLAS:
        for f in T.tabla(nombre):
            codigo = f.get("ubigeo")
            if not codigo:
                continue
            vistos += 1
            assert gz.valid(codigo), (nombre, f)
            if f.get("departamento"):
                dep = re.sub(r" (Metropolitana|Provincias)$", "", f["departamento"])
                assert gz.find(dep, "departamento") == [codigo[:2]], (nombre, f)
    assert vistos > 2500


@pytest.mark.parametrize(("valor", "naranja", "rojo", "rango"), [
    ("999.9", "1000", "1300", None), ("1000", "1000", "1300", 2), ("1299.9", "1000", "1300", 2),
    ("1300", "1000", "1300", 3), ("1360.4", "1000", "1300", 3),
    ("80", "", "", None),          # sin umbral
    ("110", "106", "105", None),   # umbral de estiaje: pasarlo hacia arriba no es crecida
])
def test_rango_de_un_rio_en_el_borde_de_su_umbral(valor, naranja, rojo, rango):
    assert T.rango_rio(valor, naranja, rojo) == rango


def test_el_rango_coincide_con_el_color_que_da_la_ana():
    # «Normal» no es 0: sin umbral amarillo, no se sabe si ya hay algún peligro (Requena, 128,59 con naranja 128,7).
    color = {"Rojo": 3, "Naranja": 2, "Normal": None, "Sin umbral": None}
    for f in T.tabla("rios"):
        assert T.rango_rio(f["valor"], f["umbral_naranja"], f["umbral_rojo"]) == color[f["estado_ana"]], f


def test_los_rios_cuentan_las_estaciones_con_umbral_aunque_no_tengan_rango():
    rios = _indicadores()["rios-umbral"]
    assert (rios["valor"], rios["total"], rios["rango"], rios["nivelFuente"]) == (2, 113, 3, "Rojo")
    assert {d: r for d, r in rios["rangoPorDepartamento"].items() if r is not None} == {"20": 3, "25": 2}
    assert rios["rangoPorDepartamento"]["16"] is None  # Loreto tiene umbrales y ninguna estación los pasa


# Contado a mano en las tablas o publicado por la fuente; no sale de tools.tablero_fen.
@pytest.mark.parametrize(("ident", "esperado"), [
    ("lluvia-riesgo", {"valor": 292}),                                    # INDECI
    ("embalse-poechos", {"valor": 12.2, "estado": "vigente"}),            # ANA, 24-12-2026
    ("agua-cortes", {"valor": 15, "conexiones": 74686}),                  # Sunass, 24-12-2026 a las 10:34
    ("agua-cortes-reportados", {"valor": 9, "estado": "vigente", "corte": "2026-12-17"}),  # la fila más vieja: Lancones
    ("agua-deficit", {"valor": 904}),                                     # DS 158-2026-PCM
    ("vias-interrumpidas", {"valor": 7}),                                 # MTC
    ("dengue-nacional", {"valor": 200078, "fallecidos": 431, "fallecidosEnInvestigacion": 116}),  # CDC-MINSA
    ("dengue-departamento", {"valor": 34621}),
    ("conflictos", {"valor": 141}),                                       # Defensoría, reporte 272
    ("protestas-agua", {"valor": 5}),
    ("inflacion", {"valor": 5.86}),                                       # INEI, noviembre
    ("cultivos-riesgo", {"valor": 8}),                                    # MIDAGRI
    ("lluvias-emergencia", {"valor": 1380}),                              # Midis, 22-12-2026: DS 149-2026-PCM
    ("embalses-bajos", {"valor": 11, "total": 21,                         # contados a mano: Poechos, Viconga y Junín, total
                        "unidad": "embalses por debajo de la mitad: 8 sobre su capacidad útil y 3 sobre la total"}),
    ("enfen", {"valor": None, "estado": "vigente", "texto": "superior a otros eventos extraordinarios"}),  # comunicado 22-2026
    ("vias-restringidas", {"valor": 119}),                                # MTC: 126 menos las 7 interrumpidas
    ("quebradas-vias", {"valor": 14}),                                    # 10 huaicos y 4 quebradas
    # Con dato del 17 al 24 de diciembre: Sullana, Paita, dos de Cañete, Pisco, Puno y Pucallpa. Las otras 10 son del 11 de diciembre o antes.
    ("agua-reducido", {"valor": 7, "estado": "vigente", "corte": "2026-12-17", "cambio": "y 10 con dato viejo",
                       "porDepartamento": {"01": None, "02": None, "03": None, "06": None, "08": None, "10": None, "22": None,
                                           "11": 1, "15": 2, "20": 2, "21": 1, "25": 1}}),
    ("impacto-fallecidos", {"valor": 92, "porDepartamento": {"21": 61, "09": 25, "20": 6}}),
    ("conflictos-agua", {"valor": 30}),                                   # 35 menos las 5 protestas de diciembre
    ("papa", {"valor": 4.89, "cambio": "hace un año: 0,73"}),             # SISAP
    ("canasta", {"valor": 462}), ("pobreza", {"valor": 25.7}),            # INEI
    ("siembras", {"valor": -9.4}),                                        # MIDAGRI
    ("urea", {"valor": 2780.0}), ("urea-octubre", {"valor": 140}),         # MIDAGRI, setiembre (tonelada) y octubre (saco)
    # Alimentos, a mano. Arroz de las zonas que nombra la alerta: Piura 15,1 + Lambayeque 13,4 + La Libertad 9,5 + San Martín 24,1; Tumbes no está en el cuadro.
    ("arroz-expuesto", {"valor": 62.1, "cambio": "en muy alto, 15,1 (Piura)",
                        "porDepartamento": {"13": 9.5, "14": 13.4, "20": 15.1, "22": 24.1, "24": None}}),
    ("limon-expuesto", {"valor": 88.4}),                                    # 58,5 + 16,7 + 13,2
    ("papa-alza", {"valor": 6.7}),                                        # 4,89 entre 0,73
    ("gasto-familia", {"valor": 93}),                                     # 1040 soles por 8,96 %
    ("hogares-golpeados", {"valor": 4, "unidad": "departamentos con más pobreza y más inflación que el país: Huancavelica, Lima, Pasco y Puno"}),
    ("siembras-normal", {"valor": -59755, "cambio": "-16,3 %"}),          # 306 008 menos 365 763
    ("papa-prevista", {"valor": None, "texto": "30 a 40 % menos", "corte": "2026-11-25"}),
    ("vias-alimentos", {"valor": 6, "porDepartamento": {"04": 2, "15": 1, "20": 2, "21": 1}}),
    ("inseguridad-alimentaria", {"valor": 46.9}),                         # INEI, Loreto
])
def test_cada_valor_es_el_publicado_o_el_contado_a_mano(ident, esperado):
    indicador = _indicadores()[ident]
    assert {k: indicador[k] for k in esperado} == esperado


def test_un_departamento_con_un_corte_reportado_nunca_falta_ni_sale_en_cero():
    ind = _indicadores()
    registro, reportados = ind["agua-cortes"]["porDepartamento"], ind["agua-cortes-reportados"]["porDepartamento"]
    assert reportados == {"04": 1, "15": 2, "20": 3, "24": 3}
    assert all(d in registro and registro[d] != 0 for d in reportados)
    assert registro["20"] is None and registro["04"] is None  # Piura y Arequipa: el registro no los muestra abiertos
    assert ind["agua-cortes-reportados"]["titulo"] in ind["agua-cortes"]["motivoSinDato"]


def test_un_corte_con_cifra_dudosa_se_cuenta_pero_no_suma_conexiones():
    corte = {"ubigeo": "200101", "inicio": "2026-12-24 08:00", "retorno_previsto": "2026-12-24 20:00"}
    registro = [{**corte, "conexiones": "300", "cifra_dudosa": "no"},
                {**corte, "conexiones": "999999", "cifra_dudosa": "si"}]
    cortes = T.resumen_cortes(registro, [{"ubigeo": "2001", "estado": "corte"}])
    assert (cortes["valor"], cortes["conexiones"], cortes["porDepartamento"]) == (2, 300, {"20": 2})


def test_los_cortes_con_horario_imposible_estan_marcados():
    dudosos = {f["codigo"] for f in T.tabla("cortes_sunass") if f["horario_dudoso"] == "si"}
    assert dudosos == {"079463", "078987", "078907", "078489"}  # inicio y retorno a la misma hora


def test_lambayeque_y_callao_no_salen_como_cero_conflictos():
    conflictos = _indicadores()["conflictos"]
    assert {d for d, n in conflictos["porDepartamento"].items() if n is None} == {"07", "14"}
    assert "Lambayeque y Callao" in conflictos["nota"]


@pytest.mark.parametrize(("corte", "max_dias", "esperado"), [
    ("2026-12-23", 1, "vigente"), ("2026-12-22", 1, "atrasado"), ("2026-12-24T17:04:00Z", 0, "vigente"),
    ("1975-02-05", None, "vigente"),
])
def test_estado_en_el_borde_de_su_plazo(corte, max_dias, esperado):
    assert T.estado(corte, "2026-12-24", max_dias) == esperado


@pytest.mark.parametrize(("ahora", "esperado"), [
    ("2026-12-24 07:59", False), ("2026-12-24 08:00", True), ("2026-12-24 10:59", True), ("2026-12-24 11:00", False),
])
def test_un_corte_deja_de_estar_en_curso_a_la_hora_anunciada(ahora, esperado):
    corte = next(f for f in T.tabla("cortes_sunass") if f["codigo"] == "079538")  # Cusco, de 08:00 a 11:00
    assert T.en_curso(corte, ahora) is esperado


def test_las_diez_dimensiones_tienen_un_indicador():
    dims = T.documento()["dimensiones"]
    assert len(dims) == 10 and all(d["indicadores"] for d in dims)


@pytest.mark.parametrize("ident", sorted(_indicadores()))
def test_un_indicador_tiene_dato_o_dice_por_que_falta(ident):
    i = _indicadores()[ident]
    assert i["estado"] in {"vigente", "atrasado", "sin_dato"}
    assert i["estado"] == "vigente" or i["motivo"]
    assert (i["valor"] is None and not i.get("texto")) == (i["estado"] == "sin_dato")


def test_un_dato_viejo_no_sale_vigente():
    ind = _indicadores()
    # Conflictos: son de octubre y el reporte de noviembre ya debía estar. Urea: es de setiembre. Servicio reducido: la
    # localidad con el dato más viejo es del 4 de agosto (Jaén).
    assert {k for k, i in ind.items() if i["estado"] == "atrasado"} == {"conflictos", "conflictos-agua", "urea"}
    assert ind["rios-umbral"]["rangoPorDepartamento"]["20"] == 3  # Chira en Puente Simón Rodríguez: 1360,4 de 1300
    assert "no confirma que el agua volvió" in ind["agua-cortes"]["nota"]


@pytest.mark.parametrize("nombre", ["dengue_departamento", "dengue_provincia_piura", "dengue_distrito"])
def test_los_conteos_de_salud_de_1_a_4_no_estan(nombre):
    conteos = {v for f in T.tabla(nombre) for k, v in f.items() if k.startswith(("casos", "confirmados", "probables"))}
    assert len(conteos) > 5 and not {"1", "2", "3", "4"} & conteos


def test_el_dengue_por_distrito_trae_todos_los_distritos():
    with (T.BASE.parents[1] / "historico" / "ref" / "distritos.csv").open(encoding="utf-8") as fh:
        distritos = sorted(f["ubigeo"] for f in csv.DictReader(fh) if f["ubigeo"][:2] in ("14", "24"))
    assert len(distritos) == 38 + 13
    assert sorted(f["ubigeo"] for f in T.tabla("dengue_distrito")) == distritos


def test_el_dengue_de_lambayeque_suma_el_total_publicado():
    # GERESA Lambayeque, 22-12-2026: 33062 casos en la región.
    assert sum(int(f["casos"]) for f in T.tabla("dengue_distrito") if f["ubigeo"][:2] == "14") == 33062


def test_los_distritos_que_informan_cero_casos_salen_con_cero():
    # Cañaris e Incahuasi: 0 confirmados y 0 probables en el informe del 22-12-2026, no «sin dato».
    conteos = {f["ubigeo"]: (f["casos"], f["confirmados"], f["probables"]) for f in T.tabla("dengue_distrito")}
    assert {u for u, c in conteos.items() if c == ("0", "0", "0")} == {"140202", "140203"}


def test_cada_mapa_dice_que_cuenta():
    con_mapa = [i for i in _indicadores().values() if "porDepartamento" in i or "rangoPorDepartamento" in i]
    assert len(con_mapa) == 31
    assert [i["id"] for i in con_mapa if not i.get("cuenta")] == []


def test_los_conflictos_del_pais_no_parecen_de_un_departamento():
    # 141 es la suma del país; el departamento con más es Áncash, con 17.
    conflictos = _indicadores()["conflictos"]
    assert max(n or 0 for n in conflictos["porDepartamento"].values()) == conflictos["porDepartamento"]["02"] == 17
    assert conflictos["unidad"] == "conflictos activos de alcance departamental, sin multirregionales ni nacionales"


def test_una_recuperacion_parcial_no_sale_como_resuelta():
    # Televisión Tarapoto, 11-12-2026: «aún existen dificultades en algunos sectores altos de La Banda de Shilcayo».
    agua = T.tabla("situacion_agua")
    assert [f["estado"] for f in agua if f["ubigeo"] == "2209"] == ["reducido"]
    assert not [f["lugar"] for f in agua if f["estado"] == "resuelto" and "parcial" in f["detalle"].lower()]


def test_un_conteo_suprimido_no_se_puede_restar_ni_leer_como_cero():
    # Chochope: 9 casos. Se quitan los dos sumandos, porque el total menos el otro daría el suprimido.
    chochope = next(f for f in T.tabla("dengue_distrito") if f["distrito"] == "Chochope")
    assert (chochope["casos"], chochope["confirmados"], chochope["probables"]) == ("9", "", "")
    # Tacna: suprimido no es 0. Moquegua sí informa 0.
    dep = _indicadores()["dengue-departamento"]["porDepartamento"]
    assert dep["23"] is None and dep["18"] == 0


def test_la_copia_del_sitio_se_comprueba_archivo_por_archivo(tmp_path, monkeypatch):
    monkeypatch.setattr(T, "PUBLICO", tmp_path)
    assert T.main([]) == 0 and T.main(["--check"]) == 0
    (tmp_path / "tablas" / "vias.csv").write_text("vieja\n", encoding="utf-8")
    (tmp_path / "tablas" / "rios.csv").unlink()
    (tmp_path / "tablas" / "sobra.csv").write_text("x\n", encoding="utf-8")
    assert [p.name for p in T.desactualizados()] == ["rios.csv", "sobra.csv", "vias.csv"]
    assert T.main(["--check"]) == 1


def test_no_hay_correos_ni_telefonos_de_personas():
    contacto = re.compile(r"[\w.+-]+@[\w-]+\.\w+|\b9\d{2}[ -]?\d{3}[ -]?\d{3}\b")
    for p in sorted(T.BASE.rglob("*.*")):
        texto = re.sub(r"https?://\S+", "", p.read_text(encoding="utf-8"))
        assert not contacto.search(texto), (p.name, contacto.search(texto))


def test_cada_tabla_esta_descrita_y_tiene_de_donde_salio():
    assert {p.stem for p in (T.BASE / "tablas").glob("*.csv")} == set(TABLAS)
    for nombre, meta in TABLAS.items():
        filas = T.tabla(nombre)
        assert filas, nombre
        if nombre != "fuentes" and not meta["url"]:
            assert all(f["url"].startswith("http") for f in filas), nombre


def test_el_documento_publicado_corresponde_a_las_tablas(tmp_path, monkeypatch, capsys):
    assert T.main(["--check"]) == 0
    viejo = tmp_path / "externo.json"
    viejo.write_text(T.OUT.read_text(encoding="utf-8").replace('"valor": 292', '"valor": 291'), encoding="utf-8")
    monkeypatch.setattr(T, "OUT", viejo)
    assert T.main(["--check"]) == 1
    assert "tools.tablero_fen" in capsys.readouterr().err


def test_los_distritos_en_emergencia_por_lluvias_suman_los_del_decreto():
    # Midis, 22-12-2026: 1380 distritos de 24 departamentos y el Callao. Lima cuenta una vez aunque tenga dos filas.
    por = _indicadores()["lluvias-emergencia"]["porDepartamento"]
    assert (sum(por.values()), len(por), por["15"]) == (1380, 25, 161)


def test_el_indice_de_lima_da_la_inflacion_que_publica_el_inei():
    # Dos fuentes: el índice viene del BCRP y el 6,27 % en 12 meses y 1,08 % en el mes, del informe del INEI.
    serie = [float(f["indice_dic2021_100"]) for f in T.tabla("ipc_lima")]
    lima = next(f for f in T.tabla("ipc_ciudades") if f["ciudad"] == "Lima Metropolitana")
    assert len(serie) == 13
    assert [f"{(serie[-1] / antes - 1) * 100:.2f}" for antes in (serie[0], serie[-2])] == ["6.27", "1.08"]
    assert lima["ipc_anual_nov2026"] == "6.27"


def test_un_departamento_con_dos_ciudades_o_embalses_toma_el_mas_grave():
    ind = _indicadores()
    assert ind["inflacion"]["porDepartamento"]["02"] == 5.54  # Huaraz 5,54 y Chimbote 4,43
    assert ind["embalses-bajos"]["porDepartamento"]["20"] == 12.2  # Poechos 12,2 y San Lorenzo 63,8
    assert ind["pobreza"]["porDepartamento"]["15"] == 26.8  # Lima Metropolitana, no el promedio con Lima Provincias


CON_PUNTOS = sorted(k for k, i in _indicadores().items() if i.get("puntos"))


def test_los_puntos_son_uno_por_fila():
    ind = _indicadores()
    assert (len(ind["vias-restringidas"]["puntos"]), len(ind["agua-cortes"]["puntos"]), len(CON_PUNTOS)) == (119, 15, 11)


@pytest.mark.parametrize("ident", CON_PUNTOS)
def test_cada_punto_del_mapa_tiene_lugar_y_es_de_un_departamento_que_cuenta(ident):
    centros = json.loads((T.PUBLICO.parents[1] / "peru-map.json").read_text(encoding="utf-8"))["points"]
    i = _indicadores()[ident]
    assert not [p for p in i["puntos"] if p[0] not in centros or not p[1]]
    assert {p[0][:2] for p in i["puntos"]} <= set(i["porDepartamento"])


@pytest.mark.parametrize(("dimension", "dice", "tabla", "columna", "escribe"), [
    ("impacto", "61 fallecidos (Indeci)", "impacto_lluvias", "fallecidos", "61"),
    ("impacto", "64 (Fiscalía)", "impacto_lluvias", "detalle", "La Fiscalía daba 64 fallecidos"),
    ("salud", "431 fallecidos (Minsa); Sinadef, 621 o hasta 743", "dengue_nacional", "fallecidos", "431"),
    ("alimentos", "8 536 en Piura", "danos_agricolas", "cifra", "8 536 ha perdidas"),
    ("alimentos", "1 000 en Piura y Tumbes", "danos_agricolas", "cifra", "1 000 perdidas"),
    ("alimentos", "Papa: 30 a 40 % menos a marzo", "caidas_previstas", "caida", "30 a 40 % menos"),
    ("alimentos", "1,3 % en 2027", "caidas_previstas", "caida", "1,3 %"),
    ("agua", "Arequipa y Piura:", "situacion_agua", "departamento", "Arequipa"),
])
def test_lo_que_no_cuadra_usa_las_cifras_de_las_tablas(dimension, dice, tabla, columna, escribe):
    assert [d for d in T.documento()["noCuadra"] if d["dimension"] == dimension and dice in d["texto"]]
    assert [f for f in T.tabla(tabla) if escribe in f[columna]]


def test_cada_cifra_suelta_dice_quien_cuando_y_donde_leerla():
    for f in T.tabla("cifras_sueltas"):
        assert f["quien"] and f["url"].startswith("https://") and re.fullmatch(r"\d{4}-\d\d-\d\d", f["fecha"]) and int(f["max_dias"]) > 0, f


def test_no_se_dice_que_un_operador_dejo_de_reportar_sin_un_enlace_que_lo_diga():
    """Se quitó en el PR 225 porque no tenía fuente, y volvió. Si aparece una, va con su enlace y esta prueba cambia."""
    guia = T.BASE.parents[2] / "docs" / "tablero" / "datos-fen-2026-12.md"
    textos = [p.read_text(encoding="utf-8").lower() for p in [guia, T.BASE / "tablas.json", T.OUT, *T.copia()] if p.suffix in {".md", ".json"}]
    assert len(textos) >= 4 and not [t for t in textos if "no reporta desde" in t or "marcó dudoso" in t]


def test_el_orden_de_los_embalses_avisa_que_mezcla_capacidades():
    i = _indicadores()["embalses-bajos"]
    assert "no se comparan entre sí" in i["cuenta"] and "útil y total" in i["salvedad"]


def test_el_boletin_de_peligros_sale_una_sola_vez():
    vistas = [f["fuente"] for f in T.tabla("fuentes")]
    assert vistas.count("Boletín de peligros (COEN-Indeci)") == 1


def test_los_desaparecidos_distinguen_el_cero_del_que_no_informa():
    """Huancavelica terminó la búsqueda (0); Piura no da la cifra. El total es solo de San Gabán, como dice su rótulo."""
    i = _indicadores()["impacto-desaparecidos"]
    assert i["porDepartamento"] == {"21": 60, "09": 0, "20": None}
    assert (i["valor"], i["corte"], [p[0] for p in i["puntos"]]) == (60, "2026-12-24", ["210309"])  # la fecha de San Gabán, que aporta la cifra
    assert "Piura" in i["motivoSinDato"] and "San Gabán" not in i["cortoDepartamento"]


def test_los_hogares_golpeados_cumplen_las_dos_condiciones_y_no_una():
    """Leído en las tablas del INEI: pobreza del país 25,7 % e inflación 5,86 %."""
    por = _indicadores()["hogares-golpeados"]["porDepartamento"]
    assert por["09"] == 2 and por["16"] == 1 and por["17"] == 1  # Loreto: pobre, 3,03 %. Madre de Dios: 9,99 %, no pobre
    assert por["22"] == 0 and por["07"] is None  # San Martín, ninguna; el Callao no tiene inflación propia


def test_la_matriz_dice_lo_que_falta_y_no_lo_llena():
    filas = {a["alimento"]: a for a in T.documento()["alimentos"]}
    assert len(filas) == 12 == len({f["cultivo"] for f in T.tabla("produccion_2025")})
    assert (filas["Arroz"]["precio"], filas["Arroz"]["veces"]) == (2.67, None)  # MIDAGRI: S/ 130,6 el saco de 49 kg
    assert filas["Cebolla"]["expuesto"] is None
    assert (filas["Papa"]["expuesto"], filas["Papa"]["precio"], filas["Papa"]["veces"]) == (24.2, 5.0, 6.7)  # Puno 15,8 + Cusco 8,4
    assert [a for a, f in filas.items() if f["viaCortada"]] == ["Limón", "Mango", "Papa", "Cebolla", "Zanahoria", "Camote"]


@pytest.mark.parametrize("alimento", sorted(T.ALIMENTOS))
def test_cada_nombre_de_alimento_existe_en_su_tabla(alimento):
    """Un nombre mal escrito saldría como «sin dato» y parecería que la fuente no lo trae."""
    tablas = (("produccion_2025", "cultivo"), ("riesgo_cultivos", "cultivo"), ("precios_mayoristas_dia", "producto"), ("precios_mayoristas_mes", "producto"))
    for nombre, (tabla, columna) in zip(T.ALIMENTOS[alimento], tablas):
        assert not nombre or nombre in {f[columna] for f in T.tabla(tabla)}, (nombre, tabla)


def test_lo_que_se_ve_de_alimentos_sirve_para_decidir():
    visibles = {i["id"] for d in T.documento()["dimensiones"] if d["id"] == "alimentos" for i in d["indicadores"] if i["corto"]}
    assert len(visibles) == 9 and visibles < set(T.DECIDE)


def test_el_riesgo_muy_alto_del_arroz_es_solo_de_tumbes_y_piura():
    """Alerta N.° 5, cuadro 4: «riesgo muy alto en Tumbes y Piura y alto en Lambayeque y La Libertad»; San Martín, sin nivel."""
    niveles = {f["ubigeo"]: f["nivel_senamhi"] for f in T.tabla("riesgo_cultivos") if f["cultivo"] == "Arroz"}
    assert niveles == {"20": "muy alto", "24": "muy alto", "14": "alto", "13": "alto", "22": ""}
    arroz = next(a for a in T.documento()["alimentos"] if a["alimento"] == "Arroz")
    assert (arroz["expuesto"], arroz["muyAlto"]) == (62.1, 15.1)
    i = _indicadores()["arroz-expuesto"]
    assert "muy alto" not in i["titulo"] + i["corto"] + i["unidad"] + i["cuenta"]


def test_un_alimento_que_la_alerta_nombra_sin_nivel_lo_dice():
    """La alerta pide seguir la cebolla y reporta daños en plátano. De tomate, yuca, camote o zanahoria no dice nada."""
    filas = {a["alimento"]: a for a in T.documento()["alimentos"]}
    sin_nivel = {a: f["mencion"] for a, f in filas.items() if f["nivel"] is None}
    assert {a for a, m in sin_nivel.items() if m} == {"Cebolla", "Plátano"} and len(sin_nivel) == 8
    assert "Ayacucho" in filas["Papa"]["mencion"]


def test_lo_que_dice_el_ministerio_en_contra_esta_a_la_vista():
    ind = _indicadores()
    assert all("descarta escasez" in ind[k]["contraste"] for k in ("arroz-expuesto", "papa-alza", "papa-prevista"))
    assert "1,3 %" in ind["papa-prevista"]["cambio"] and "1,3 %" in ind["papa-prevista"]["contraste"]


def _peligro() -> tuple[dict, dict]:
    p = T.documento()["peligro"]
    return p, {d["nombre"]: d for d in p["departamentos"]}


def test_las_alertas_de_un_departamento_son_las_que_dicen_sus_fuentes():
    """Leído fuente por fuente, no del conteo. Piura no está en el decreto de sequía y su inflación no pasa la del país."""
    p, dep = _peligro()
    todas = {a["id"] for a in p["alertas"]}
    assert todas - set(dep["Piura"]["alertas"]) == {"sequia", "inflacion"}
    # Callao: ni la ANA, ni la Defensoría, ni el MIDAGRI ni el INEI lo traen aparte. No es que no pase nada.
    assert set(dep["Callao"]["sinDato"]) == {"rio", "conflicto", "siembra", "inflacion"}
    assert "conflicto" in dep["Lambayeque"]["sinDato"]
    # Tacna: de 1 a 4 casos de dengue, suprimidos. No se sabe cuántos, pero no son más que el promedio.
    assert "dengue" not in dep["Tacna"]["alertas"] + dep["Tacna"]["sinDato"]


def test_un_corte_imprevisto_del_registro_de_sunass_cuenta_y_uno_programado_no():
    """Registro a las 10:34: Callería (Ucayali), 17 971 conexiones, y Cusco, 100, imprevistos; Moquegua, 290, programado."""
    _, dep = _peligro()
    assert {n for n, d in dep.items() if "corte" in d["alertas"]} == {"Piura", "Tumbes", "Lima", "Arequipa", "Ucayali", "Cusco"}
    assert [dep[n]["total"] for n in ("Ucayali", "Cusco", "Tumbes", "Lima", "Moquegua")] == [5, 8, 7, 9, 5]


def test_lo_que_se_recogio_de_prensa_dice_que_es_parcial():
    p, _ = _peligro()
    assert {a["id"] for a in p["alertas"] if a["parcial"]} == {"corte", "fallecidos", "conflicto", "perdida"}


def test_primero_va_quien_tiene_mas_alertas_y_en_empate_mas_de_produccion():
    p, dep = _peligro()
    orden = [(d["total"], d["produccion"]) for d in p["departamentos"]]
    assert len(dep) == 25 and orden == sorted(orden, reverse=True)
    assert [d["nombre"] for d in p["departamentos"][:5]] == ["Piura", "Puno", "Lima", "Cusco", "Lambayeque"]
    assert all(d["total"] == len(set(d["alertas"])) and not set(d["alertas"]) & set(d["sinDato"]) for d in dep.values())


def test_cada_alerta_dice_su_regla_y_lleva_a_un_dato_que_existe():
    p, _ = _peligro()
    assert len(p["alertas"]) == 15 and {a["indicador"] for a in p["alertas"]} <= set(_indicadores())
    assert all(a["regla"].endswith(".") for a in p["alertas"])
    assert next(a for a in p["alertas"] if a["id"] == "pobreza")["regla"].count("25,7 %") == 1


@pytest.mark.parametrize(("ident", "datos", "esperado"), [
    ("embalse", {"20": 49.9}, True), ("embalse", {"20": 50}, False), ("embalse", {}, False),     # sin embalses vigilados
    ("siembra", {"20": -10}, True), ("siembra", {"20": -9.9}, False), ("siembra", {}, None),
    ("rio", {"20": 2}, True), ("rio", {"20": None}, False), ("rio", {}, None),                   # sin estación no se sabe
    ("lluvia", {"20": 0}, False), ("conflicto", {"20": None}, None), ("dengue", {"20": 100}, False), ("dengue", {"20": 101}, True),
])
def test_una_alerta_distingue_lo_que_no_pasa_de_lo_que_no_se_sabe(ident, datos, esperado):
    regla = next(a for a in P.alertas({"pobreza": 25, "inflacion": 5, "dengue": 100}) if a.id == ident)
    assert P.cumple(regla, datos, "20") is esperado


def test_la_tasa_de_dengue_es_por_habitante_y_no_por_tamano():
    """La Libertad: 34 621 casos entre unos 2 millones de habitantes (INEI). Lima tiene 22 822 y diez millones."""
    por, pais = T.tasa_dengue()
    assert 1600 < por["13"] < 1800 and 190 < por["15"] < 240 < pais and por["23"] is None
