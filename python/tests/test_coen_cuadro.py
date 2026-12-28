"""El cuadro de daños de los reportes del COEN (``enso.historico.coen_cuadro``).

Las cifras esperadas se copiaron a mano de los cuadros originales del INDECI, no de la salida del lector."""

from __future__ import annotations

import csv
import io
import json
import re
import time
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from conftest import FIX
from enso.historico import coen_cuadro as Q, cosecha as C, esquema as E
from enso.historico.enso import EnsoCalendar
from enso.historico.territorio import territory
from tools import cosecha_historico as H

HF = Path(__file__).parent / "fixtures" / "historico"
PUBLISHED = Path(__file__).resolve().parents[2] / "public" / "assets" / "historico" / "eventos.zip"
PEOPLE = ("Fallecidos", "Desaparecidos", "Heridos", "Afectados", "Damnificados")


def text(name: str) -> str:
    return (HF / f"coen-{name}.txt").read_text(encoding="utf-8")


def sections(name: str) -> dict[str, str]:
    """Las secciones 3.1 de varios reportes: «### nombre · PDF o título»."""
    return dict((part.split(" ·", 1)[0].strip(), part.split("\n", 1)[1])
                for part in ("\n" + text(name)).split("\n### ")[1:])


TABLES = sections("cuadros")


def swap(name: str, old: str, new: str) -> str:
    """El reporte con una palabra cambiada, sin mover las demás de su sitio."""
    t = text(name)
    assert old in t and len(new) <= len(old)
    return t.replace(old, new.center(len(old)))


REAL = {
    # 119 personas afectadas y una fallecida, a un espacio de distancia; se publicaron 119 muertes. Las 3 000 ha de
    # cobertura natural y los 172 animales, que el catálogo no guarda, salían como viviendas destruidas.
    "incendio-puno-2026": {"Damnificados": 4, "Afectados": 119, "Fallecidos": 1, "ViviendasDestruidas": 3,
                           "ViviendasAfectadas": 15, "HectareasCultivo": 3000},
    # 5 000 metros de tubería de riego se publicaron como 5 000 viviendas destruidas.
    "incendio-san-luis-2026": {"Afectados": 15, "ViviendasAfectadas": 5, "HectareasCultivo": 9},
    # 300 ha se publicaron como 300 viviendas, y 16 afectados como 16 fallecidos.
    "incendio-alto-pichigua-2026": {"Afectados": 16, "Fallecidos": 1, "ViviendasAfectadas": 2, "HectareasCultivo": 300},
    # «3.1. Reporte», con un punto de más: no se leía.
    "viento-huanta-2025": {"Afectados": 9, "Damnificados": 6, "ViviendasAfectadas": 7, "ViviendasDestruidas": 6,
                           "CentrosEducativos": 2},
    # Dos cuadros, cada uno con su encabezado: 61 + 120 + 1 se publicaron como 182 fallecidos. Vías: 8,517 + 7 + 3 + 1 km.
    "inundacion-yuracyacu-2026": {"Damnificados": 61, "Afectados": 120, "Fallecidos": 1, "ViviendasDestruidas": 2,
                                  "ViviendasAfectadas": 49, "CentrosEducativos": 1, "KmVias": 19.517,
                                  "HectareasCultivo": 365.5},
    # «7.176» hectáreas son siete y pico, no siete mil: 3,22 + 7,176.
    "granizada-ichuna-2026": {"HectareasCultivo": 10.396},
}


@pytest.mark.parametrize("name", REAL)
def test_each_figure_lands_in_its_column(name):
    assert C.coen_pdf(text(name))["danos"]["total"] == REAL[name]


@pytest.mark.parametrize("name, row, figures", [
    # «TEMPLO RELIGIOSO DESTRUIDO», 3, a un espacio de «VIVIENDA AFECTADA»: no son 3 viviendas destruidas.
    ("lluvias-llochegua-2025", "total", {"Damnificados": 138, "Afectados": 76, "ViviendasAfectadas": 41 + 28, "KmVias": 0.19}),
    # 3 769 viviendas afectadas pegadas a «INSTITUCIÓN EDUCATIVA AFECTADA»: no son locales educativos.
    ("inundacion-urarinas-2025", "total", {"Afectados": 7847, "ViviendasAfectadas": 3769, "CentrosEducativos": 3 + 2,
                                           "CentrosSalud": 2 + 1, "HectareasCultivo": 126}),
    # «VIDA Y SALUD» no es un establecimiento de salud.
    ("viento-moyobamba-2025", "total", {"Afectados": 39, "Damnificados": 13, "ViviendasAfectadas": 13 + 4, "CentrosEducativos": 1}),
    # Tres cuadros, celdas vacías, aulas y puentes (que no son locales ni kilómetros) y una segunda columna «AFECTADA».
    ("lluvias-arequipa-2026", "total", {"Damnificados": 665, "Afectados": 4274, "Fallecidos": 3, "Heridos": 9,
                                        "Desaparecidos": 1, "ViviendasDestruidas": 32, "ViviendasAfectadas": 228 + 1917,
                                        "CentrosSalud": 17, "KmVias": 61.179}),
    ("lluvias-arequipa-2026", "cayma", {"Damnificados": 275, "Afectados": 1080, "Fallecidos": 3, "Heridos": 9,
                                        "Desaparecidos": 1, "ViviendasDestruidas": 25, "ViviendasAfectadas": 69 + 379,
                                        "CentrosSalud": 5, "KmVias": 0.677}),
    ("lluvias-arequipa-2026", "yanahuara", {"Damnificados": 183, "Afectados": 1142, "ViviendasDestruidas": 1,
                                            "ViviendasAfectadas": 63 + 393, "CentrosSalud": 2, "KmVias": 5.92}),
    # El total es el de la provincia; sus distritos, que el INDECI imprimió con otra suma, no se le agregan.
    ("helada-pachitea-2025", "total", {"HectareasCultivo": 230}),
    # Un puente y «SIN SERVICIO (%)» entre las vías y el agua.
    ("lluvias-sabandia-2026", "total", {"Afectados": 192, "ViviendasAfectadas": 87, "KmVias": 0.75}),
    # «VÍA VECINAL AFECTADA (m)» a un espacio de «PUENTE VEHICULAR AFECTADO»: 300 m de vía y un puente.
    ("huaico-casca-2025", "total", {"Damnificados": 3, "Afectados": 20, "ViviendasAfectadas": 1 + 80, "CentrosEducativos": 3,
                                    "KmVias": 0.3, "HectareasCultivo": 5}),
    ("lluvias-pamparomas-2025", "total", {"KmVias": 0.08}),
    # Un aula inhabitable no es un local educativo.
    ("deslizamiento-sarhua-2025", "total", {"Damnificados": 3, "Fallecidos": 1, "Heridos": 2, "ViviendasDestruidas": 1}),
    # «CAPTACIÓN (m)» no tiene palabra de estado: su unidad es una columna.
    ("lluvias-quinistaquillas-2025", "total", {"KmVias": 0.06, "HectareasCultivo": 0.3}),
    # «(PPERSONA)»: una letra de más.
    ("huaico-huallanca-2026", "total", {"Afectados": 4, "ViviendasAfectadas": 1, "KmVias": 0.2}),
    # Cuatro títulos de la sección: el número cambia, o falta el del cuadro. En el primero hay una muerte.
    ("incendio-paccaritambo-2026", "total", {"Fallecidos": 1, "HectareasCultivo": 3.5}),
    ("lluvias-monobamba-2026", "total", {"Afectados": 35, "ViviendasAfectadas": 35, "KmVias": 2}),
    ("incendio-san-pedro-2026", "total", {"HectareasCultivo": 6.5}),
    ("viento-llochegua-2025", "llochegua", {"CentrosEducativos": 1}),
    # El nombre del distrito en dos líneas, con las cifras en la segunda o entre las dos.
    ("helada-yarusyacan-2025", "san francisco de asis de yarusyacan", {"HectareasCultivo": 40}),
    ("lluvias-san-francisco-de-mosca-2025", "total", {"Damnificados": 3, "Afectados": 10, "ViviendasDestruidas": 3,
                                                      "ViviendasAfectadas": 10, "KmVias": 0.3}),
    # «• DIST. LIVITACA» y «4. DIST. HUANDO».
    ("incendio-livitaca-2026", "livitaca", {"HectareasCultivo": 65}),
    ("incendio-huando-2026", "huando", {"HectareasCultivo": 4}),
    # «(*)16» son 16, y «10%» es una celda, aunque el catálogo no la guarde.
    ("lluvias-machupicchu-2026", "total", {"Damnificados": 7, "Afectados": 16, "ViviendasDestruidas": 2, "KmVias": 0.3}),
    ("incendio-antonio-raimondi-2026", "total", {"HectareasCultivo": 3.5}),
    # «VIDA Y SALUD» sin «(PERSONA)»; en «MEDIOS VIDA» no son personas.
    ("derrumbe-tayabamba-2025", "total", {"Fallecidos": 1, "Heridos": 2, "CentrosSalud": 1}),
    ("aluvion-santa-teresa-2026", "total", {"HectareasCultivo": 2}),
    # «VIVINDA» es «VIVIENDA» con una letra de menos.
    ("lluvias-alto-saposoa-2025", "total", {"Damnificados": 55, "Afectados": 25, "ViviendasAfectadas": 17 + 7}),
    # Una nota antes del cuadro («Actualizado al…» la cierra): su encabezado no es parte de la nota.
    ("deslizamiento-villa-rica-2025", "total", {"KmVias": 0.133}),
    # «100 m manguera de agua» en la nota al pie no es una cifra del cuadro.
    ("incendio-ocuviri-2025", "total", {"Afectados": 7, "ViviendasAfectadas": 2, "HectareasCultivo": 120}),
    # Distritos sin la palabra «DIST.»: cada uno en su fila, y el total es el del departamento.
    ("lluvias-lambayeque-2025", "total", {"Damnificados": 566, "Afectados": 4913, "Fallecidos": 1, "ViviendasDestruidas": 9,
                                          "ViviendasAfectadas": 147 + 1764, "CentrosSalud": 19, "KmVias": 14.811,
                                          "HectareasCultivo": 55}),
    ("lluvias-lambayeque-2025", "jayanca", {"Damnificados": 97, "Afectados": 372, "Fallecidos": 1, "ViviendasDestruidas": 1,
                                            "ViviendasAfectadas": 37 + 142, "CentrosSalud": 1}),
])
def test_columns_one_space_apart(name, row, figures):
    assert C.coen_pdf(TABLES[name])["danos"][row] == figures


def test_a_topic_the_reader_does_not_know_never_becomes_the_one_next_to_it():
    # La causa de las viviendas falsas: una columna de un rubro desconocido tomaba el del vecino.
    figures = {"Damnificados": 138, "Afectados": 76, "ViviendasAfectadas": 69, "KmVias": 0.19}
    t = TABLES["lluvias-llochegua-2025"]
    for word, other in (("LOCALES PÚBLICOS", "OTRO TIPO"), ("TEMPLO", "GRANJA"), ("RELIGIOSO", "MODELO"),
                        ("LOCAL ", "VIVERO"), ("COMUNAL", "MUNICIP")):
        assert word in t
        t = t.replace(word, other.center(len(word)))
    assert C.coen_pdf(t)["danos"]["total"] == figures


@pytest.mark.parametrize("report, why", [
    # Siete cifras y cuatro palabras de estado («TIENDA», «RESTAURANTE»): no se sabe cuál es cuál.
    (text("lluvias-pilchaca-2025"), "el número de cifras no cuadra con el de columnas"),
    # Sin la palabra «VIVIENDA», nada dice de qué son las 7 afectadas y las 6 destruidas: no son locales educativos.
    (swap("viento-huanta-2025", "VIVIENDA", ""), "los rubros no calzan con las columnas"),
    # 1 492 viviendas afectadas sin su título en su sitio («INFRAESTRUCTURA / VIVIENDA / DE EDUCACIÓN»): no son locales
    # educativos.
    (TABLES["inundacion-emilio-san-martin-2025"], "los rubros no calzan con las columnas"),
    # Dos veces «CAMINO RURAL», la segunda corrida: antes que perder 5 900 m, el reporte queda en blanco.
    (TABLES["lluvias-san-cristobal-2025"], "los rubros no calzan con las columnas"),
    # El mismo cuadro dos veces, con otra cifra: no se sabe si se suman.
    (TABLES["huaico-huallanca-2026"] + TABLES["huaico-huallanca-2026"].replace(" 200\n", " 300\n"),
     "una columna con cifras distintas en dos cuadros"),
    # 60 viviendas destruidas y 15 personas: una de las dos columnas está mal leída.
    (swap("viento-huanta-2025", " 6              2", "60              2"), "más viviendas destruidas que personas"),
    # Los 2 colegios de Cabanaconde, impresos entre la columna de las viviendas y la suya.
    (TABLES["viento-caylloma-2026"], "cifras que no caen bajo una columna"),
    # Seis columnas y cinco cifras (faltan las aulas o el agua): 500 m de vía o 500 puentes, según cuál falte.
    (TABLES["lluvias-mancos-2025"], "cifras que no caen bajo una columna"),
    # «1/2» hectárea.
    (TABLES["lluvias-copallin-2026"], "una cifra que no se entiende"),
    # «2.5» viviendas: la cifra es de otra columna.
    (TABLES["lluvias-monobamba-2026"].replace("35           35 ", "35          2.5 "), "cifra ilegible en ViviendasAfectadas"),
    # Daños con cifras que no están en un cuadro: la ficha rápida («Afectadas 1000») y una lista («1 persona fallecida»).
    (TABLES["frio-checca-2026"], "cifras fuera de un cuadro"),
    (TABLES["incendio-cusco-2026"], "cifras fuera de un cuadro"),
    # Una línea de cifras que no es de ninguna fila.
    (TABLES["lluvias-monobamba-2026"].replace("         Nota", "                                      9            9\n         Nota"),
     "cifras fuera de una fila"),
    # Si el INDECI cambia los títulos o las filas, el reporte cuenta como no leído y no como «sin daños».
    (TABLES["lluvias-monobamba-2026"].replace("EVALUACIÓN", "BALANCE").replace("Reporte", "Cuadro"), "sin la sección de daños"),
    (TABLES["lluvias-monobamba-2026"].replace("DIST.", "DTO.").replace("DPTO.", "REGIÓN").replace("PROV.", "PCIA."),
     "cifras fuera de un cuadro"),
    (TABLES["lluvias-monobamba-2026"].replace("35           35                 2000", ""), "un cuadro sin cifras"),
    # Con una subsección nueva delante, el cuadro pasa a ser el 3.2: eso no es «sin daños». Tampoco, una sección vacía.
    (TABLES["lluvias-monobamba-2026"].replace("4.1", "\n 3.2"), "la sección de daños no trae el cuadro"),
    (TABLES["lluvias-monobamba-2026"].replace("4.1", "3.1 Evaluación\n En proceso.\n 3.2"),
     "la sección de daños no trae el cuadro"),
    ("3. EVALUACIÓN DE DAÑOS:\n\n 3.2 Información contextual\n 40 personas\n", "la sección de daños no trae el cuadro"),
    # Paucarcolla, octubre de 2026: «COBERTURA NATURAL DESTRUIDA 150», sin decir de qué.
    (TABLES["incendio-paucarcolla-2026"], "la única cifra no dice su unidad"),
    # Después de un cuadro, una línea que termina en una cifra separada de su nombre es de otro que no se entiende.
    (TABLES["lluvias-monobamba-2026"] + "\n         DAÑOS MATERIALES          VIVIENDA\n         Techos dañados            12\n",
     "cifras fuera de un cuadro"),
    # Un archivo dañado: leerlo tardaría minutos.
    (TABLES["lluvias-monobamba-2026"].replace("DIST. MONOBAMBA", "DIST. MONOBAMBA" + "   7" * 300), "una línea demasiado larga"),
    (TABLES["lluvias-monobamba-2026"].replace("DPTO.", "\n".join(["(m)  " * 30] * 60) + "\n DPTO."), "un cuadro demasiado ancho"),
])
def test_a_table_that_is_not_understood_is_left_blank_and_says_why(report, why):
    pdf = C.coen_pdf(report)
    assert "danos" not in pdf and pdf["sin_leer"] == why


def test_a_report_without_figures_is_read_as_such():
    # «No se reportan daños» y la lista de lo dañado mientras se evalúa: no hay cifra que perder.
    for told, note in (("No se reportan daños", ""), ("• Ganadería perdida\n • Energía eléctrica", ""),
                       ("• Ganadería perdida\n • Cobertura natural destruida", E.MARKED_NOTE), ("• Viviendas", E.MARKED_NOTE)):
        pdf = C.coen_pdf(f"3. EVALUACIÓN DE DAÑOS:\n 3.1 Reporte de daños\n Actualizado al 5 de mayo de 2026\n {told}\n"
                         " Fuente: REPORTE N.º 12\n 3.2 Información contextual\n 40 personas\n")
        assert (pdf["danos"], pdf["nota"]) == ({}, note), told


@pytest.mark.parametrize("crops", ["Agricultura                            SI", "Otro Cobertura Natural                 SI"])
def test_crops_marked_in_the_right_half_of_the_form_are_said_in_the_row(crops):
    # Curpahuasi y Yucay: están a la derecha de otro renglón («Fallecidos  NO  Agricultura  SI»).
    calm = TABLES["frio-paucarcolla-2025"].replace("SI  ", "NO  ")
    form = re.sub(r"(Fallecidos +NO +)Agricultura +NO", rf"\1{crops}", calm)
    assert (C.coen_pdf(calm)["nota"], C.coen_pdf(form)["nota"]) == ("", E.MARKED_NOTE)


def test_what_a_report_tells_without_a_figure_or_a_unit_is_said_in_the_row():
    # Paucarcolla, junio de 2025: la ficha «SI/NO» marca «Lesionados (Heridos)  SI», sin cantidad.
    form = TABLES["frio-paucarcolla-2025"]
    assert C.coen_pdf(form) == {**C.coen_pdf(form), "danos": {}, "nota": E.MARKED_NOTE}
    calm = form.replace("SI  ", "NO  ")
    assert calm != form and C.coen_pdf(calm)["nota"] == ""
    # Lo que el catálogo no guarda (agua, turismo, puentes) no es un daño que le falte a la fila.
    assert C.coen_pdf(calm.replace("Puentes (unidad)                                  NO", "Puentes (unidad)                                  SI")
                      )["nota"] == ""
    # San Damián, agosto de 2025: «COBERTURA NATURAL DESTRUIDA 100», sin unidad. Lo demás se publica y la fila lo dice.
    pdf = C.coen_pdf(TABLES["incendio-san-damian-2025"])
    assert pdf["danos"]["total"] == pdf["danos"]["san damian"] == {"Damnificados": 3, "ViviendasDestruidas": 1}
    assert pdf["nota"] == E.NO_UNIT_NOTE
    # Con otra unidad («UNIDAD», «TM») sí se sabe qué es: algo que el catálogo no guarda.
    known = TABLES["incendio-san-damian-2025"].replace("NATURAL\n", "NATURAL\n" + " " * 81 + "(UNIDAD)\n")
    assert C.coen_pdf(known)["danos"] == pdf["danos"] and C.coen_pdf(known)["nota"] == ""


def test_a_district_without_its_level_is_not_part_of_the_province():
    t = TABLES["lluvias-monobamba-2026"].replace("DIST. MONOBAMBA", "      MONOBAMBA")
    assert C.coen_pdf(t)["danos"]["monobamba"] == {"Afectados": 35, "ViviendasAfectadas": 35, "KmVias": 2}


def test_the_detail_of_each_person_is_not_a_table():
    # La lista de lesionados que sigue al cuadro (aquí, con datos inventados) no es otro cuadro ni otra fila.
    detail = ("\n   Detalle de personas lesionadas:\n\n   UBICACIÓN                 DAÑOS A LA SALUD              EDAD\n"
              "   DIST. HUACULLANI          PERSONA UNO LESIONADA         45\n"
              "   DIST. HUACULLANI          PERSONA DOS LESIONADA         52\n")
    assert C.coen_pdf(TABLES["incendio-huacullani-2026"] + detail)["danos"]["total"] == {"Heridos": 2, "HectareasCultivo": 771}


def test_the_information_after_the_table_is_not_part_of_it():
    # San Mateo, abril de 2026: ese texto también habla de «daños a la vida», como un encabezado, y sigue con cifras sueltas.
    told = ("\n\n   3.1 Información contextual\n\n           - No se reporta daños a la vida y a la salud de las personas.\n"
            "           - El tránsito se encuentra restablecido en la Carretera Central a la altura del km\n             97\n")
    assert C.coen_pdf(TABLES["derrumbe-san-mateo-2026"] + told)["danos"]["total"] == {"KmVias": 0.03}


@pytest.mark.parametrize("cells, columns_, where", [
    ([10, 50], [10, 30, 50], [0, 2]), ([10, 36], [10, 30, 50], [0, 1]),
    ([10, 36.5], [10, 30, 50], None),  # a más de 6 caracteres de su columna
    ([10, 20.9], [10, 18, 26], [0, 1]), ([10, 21.1], [10, 18, 26], None)])  # casi a la misma distancia de dos
def test_a_row_with_empty_cells_needs_each_figure_under_its_column(cells, columns_, where):
    if where:
        assert Q._align(cells, columns_) == where
    else:
        with pytest.raises(Q.Unread, match="bajo una columna"):
            Q._align(cells, columns_)


def _centred(*topics: tuple[str, float], loose: bool = False) -> list[Q.Word]:
    return [Q.Word(t, x - 5, x + 5, 0, loose=loose and t == "otros", parts=((x - 5, x + 5),)) for t, x in topics]


def test_how_much_better_centred_a_reading_has_to_be():
    # La columna del medio puede ser de cualquiera de los dos rubros; el costo cambia con lo lejos que esté de cada uno.
    gs = _centred(("vivienda", 10), ("otros", 40))
    cols = [Q.Column(0, "afectada"), Q.Column(0, "destruida"), Q.Column(0, "perdida")]
    costs = {x: [r[0] for r in Q._readings(gs, cols, [10, x, 40])] for x in (24, 24.4)}
    gap = {x: b - a for x, (a, b) in costs.items()}
    assert gap[24] > Q.MARGIN > gap[24.4] > 1
    assert Q._reading(gs, cols, [10, 24, 40])[1] == "ViviendasDestruidas"
    with pytest.raises(Q.Unread, match="igual de probables"):
        Q._reading(gs, cols, [10, 24.4, 40])


def test_an_unknown_word_is_skipped_only_if_respecting_it_is_worse():
    # Persona en 10, una palabra desconocida en 30 y la segunda columna en x. Respetarla cuesta (30 - x) + (25 - x); pasarla
    # por alto, 4 + (x - 10) / 2 + (x - 15): lo mismo en x = 20,3.
    gs = _centred(("persona", 10), ("otros", 30), loose=True)
    cols = [Q.Column(0, "afectada"), Q.Column(0, "fallecida")]
    assert Q._readings(gs, cols, [10, 20])[0][-1] == ("Afectados", "Fallecidos")
    assert Q._readings(gs, cols, [10, 20.6])[0][-1] == ("Afectados", None)
    # Una palabra conocida no se pasa por alto.
    assert [r[-1] for r in Q._readings(_centred(("persona", 10), ("otros", 30)), cols, [10, 20])] == [("Afectados", None)]


def test_the_total_row_wins_over_the_sum_of_the_rows_below():
    row = lambda level, n: (Q.Row(level, "x", []), {"Afectados": n})  # noqa: E731
    rows = [row("total", 10), row("departamento", 9), row("provincia", 8), row("distrito", 3), row("distrito", 4)]
    assert [Q._total(rows[k:])["Afectados"] for k in range(4)] == [10, 9, 8, 7]


def test_a_table_wider_than_any_real_one_is_answered_in_time():
    # La búsqueda de la mejor lectura crecía como una potencia: con 18 columnas no terminaba en un minuto.
    pair = "GRANJA        CAMINO        "
    head = "UBICACIÓN           " + pair * 20 + "\n" + " " * 20 + "AFECTADA      " * 40
    start = time.perf_counter()
    for cells in (40, 12):
        figures = "".join(str(k % 9 + 1).center(14) for k in range(cells))
        got = C.coen_pdf(f"3.1 Reporte de daños\n{head}\nDIST. X{' ' * 13}{figures}\n")
        assert "sin_leer" in got or got["danos"] == {}
    assert time.perf_counter() - start < 5


def test_two_equally_centred_readings_are_not_a_reading():
    # La columna del medio, a la misma distancia de «VIVIENDA» y de un rubro que el catálogo no guarda.
    home, other = (Q.Word(t, x - 5, x + 5, 0, parts=((x - 5, x + 5),)) for t, x in (("vivienda", 10), ("otros", 30)))
    cols = [Q.Column(10, "afectada"), Q.Column(20, "destruida"), Q.Column(30, "perdida")]
    with pytest.raises(Q.Unread, match="igual de probables"):
        Q._reading([home, other], cols, [c.x for c in cols])
    assert Q._reading([home, other], cols, [10, 17, 30]) == ["ViviendasAfectadas", "ViviendasDestruidas", None]


def test_the_record_of_an_unread_table_says_so_and_is_counted():
    unread: Counter = Counter()
    title = ("REPORTE COMPLEMENTARIO N.° 11883 – 12/11/2025 / COEN-INDECI / 23:05 HORAS (Reporte N.° 4) LLUVIAS INTENSAS EN "
             "EL DISTRITO DE PILCHACA – HUANCAVELICA")
    url = "https://portal.indeci.gob.pe/emergencias/reporte-preliminar-n-10544-7-10-2025-coen-indeci-lluvias-intensas/"
    rows = list(C.coen({"entradas": [{"url": url, "titulo": title, "texto": text("lluvias-pilchaca-2025")}]}, territory(),
                       EnsoCalendar.from_files(FIX / "igp-icen.txt", FIX / "cpc-oni.txt"), unread=unread))
    assert [(r["Date"], r["ViviendasDestruidas"], r["Afectados"], r["ImpactoReportado"]) for r in rows] == [
        ("2025-10-06", None, None, "sin leer")]
    assert rows[0]["Descripción"].endswith(E.UNREAD_NOTE)
    assert unread == {"leidos": 1, "el número de cifras no cuadra con el de columnas": 1}


def test_a_new_harvest_says_how_many_reports_were_left_without_figures():
    new = {"fuentes": [{"id": "coen-reportes", "reportesLeidos": 7600,
                        "cuadrosSinLeer": {"dos lecturas igual de probables": 900, "otra": 1}},
                       {"id": "sinpad"}]}
    line = "\n".join(H.unread_tables(new, {"coen-reportes": {"cuadrosSinLeer": {"otra": 74}}}))
    assert "901 de 7600 con texto; antes, 74" in line and "dos lecturas igual de probables: 900" in line
    assert H.unread_tables({"fuentes": [{"id": "sinpad"}]}, {}) == []


def test_figures_of_the_province_row_reach_the_only_district():
    # Hay cuadros con las vías en la fila de la provincia y las personas en la del distrito.
    lines = text("viento-huanta-2025").splitlines()
    k = next(i for i, line in enumerate(lines) if "DIST. HUANTA" in line)
    schools = len(lines[k]) - 1
    lines[k - 1:k + 1] = [lines[k - 1].ljust(schools) + "2", lines[k][:schools]]
    damages = C.coen_pdf("\n".join(lines))["danos"]
    assert "CentrosEducativos" not in damages["huanta"]
    assert C._figures(damages, "Huanta", alone=True) == REAL["viento-huanta-2025"]
    two = {"total": {"Afectados": 9}, "ayna": {"Afectados": 4}, "anco": {"Afectados": 5}}
    assert C._figures(two, "Anco", alone=True) == {"Afectados": 5}
    assert C._figures(two, "Chungui", alone=False) is None


@pytest.mark.parametrize("raw, decimals, value", [
    ("1 250", False, 1250), ("1,250", False, 1250), ("1.250", False, 1250), ("12", False, 12), ("0.25", True, 0.25),
    ("14,5", True, 14.5), ("7.176", True, 7.176), ("30278.57", True, 30278.57), ("1,250.5", True, 1250.5),
    ("1,250", True, 1250), ("2.5", False, None)])
def test_numbers(raw, decimals, value):
    assert Q.number(raw, decimals) == value


def transcribed(name: str) -> dict[str, dict[str, float]]:
    """Las cifras de una transcripción que no son cero, con las vías en km como en el catálogo."""
    with open(HF / f"coen-{name}.csv", encoding="utf-8", newline="") as f:
        rows = {r.pop("cuadro"): r for r in csv.DictReader(f)}
    return {n: {c.replace("ViasMetros", "KmVias"): float(v) / (1000 if c == "ViasMetros" else 1)
                for c, v in r.items() if float(v)} for n, r in rows.items()}


def total(block: str) -> dict[str, float] | None:
    try:
        return Q.read(block).get("total", {})
    except Q.Unread:
        return None


@pytest.mark.parametrize("name, reports, figures, unread", [
    # 80 de los 408 cuadros con cinco columnas o más, o varios cuadros, y 60 de los otros 6 971 (semilla 20261225). Varios se
    # miraron después, al corregir el lector: esta muestra ya no mide su error, solo impide volver atrás.
    ("lectura-ciega", 140, 420, 4),
    # Con el lector ya terminado y sin los reportes mirados antes (semilla 20261226): 90 de los 286 difíciles, 200 de los 6 501
    # simples, 25 de los 61 que antes no se leían y 45 de los 429 sin cifras. 80 se copiaron dos veces, sin desacuerdos.
    ("lectura-ciega-2", 360, 723, 0)])
def test_a_random_sample_matches_a_transcription_made_without_the_reader(name, reports, figures, unread):
    """Reportes al azar cuyas cifras copiaron, a ojo, sesiones que no vieron este código ni sus resultados."""
    told = transcribed(name)
    got = {n: total(block) for n, block in sections(name).items()}
    read = [n for n in got if got[n] is not None]
    assert (len(got), sum(len(told[n]) for n in read)) == (reports, figures) and len(got) - len(read) <= unread
    # Las vías se guardan con tres decimales de km: medio metro de diferencia es el redondeo.
    assert [n for n in read if got[n] != pytest.approx(told[n], abs=0.00051, rel=0)] == []


# ---------------------------------------------------------------------------
# El catálogo publicado
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def published_rows() -> list[dict]:
    with zipfile.ZipFile(PUBLISHED) as z:
        rows = csv.DictReader(io.TextIOWrapper(z.open("eventos.csv"), encoding="utf-8-sig"))
        return [r for r in rows if r["Origen"] in ("coen", "sinpad")]


@pytest.fixture(scope="module")
def published(published_rows) -> list[dict]:
    return [r for r in published_rows if r["Origen"] == "coen" or "cifras de daños: COEN" in r["FuenteCita"]]


def test_no_published_coen_record_has_more_destroyed_homes_than_people(published):
    n = lambda r, *cols: sum(float(r[c] or 0) for c in cols)  # noqa: E731
    assert len(published) > 5000
    wrong = [(r["Id"], r["ViviendasDestruidas"]) for r in published if n(r, "ViviendasDestruidas") > n(r, *PEOPLE)]
    assert wrong == []


@pytest.mark.parametrize("id_, dead, homes, hectares", [
    ("sinpad-270277", 1, 3, 3000), ("sinpad-268372", 0, 0, 9), ("sinpad-272394", 1, 0, 300)])
def test_the_false_deaths_and_homes_are_gone_from_the_published_catalogue(published, id_, dead, homes, hectares):
    r = next(r for r in published if r["Id"] == id_)
    assert [float(r[c] or 0) for c in ("Fallecidos", "ViviendasDestruidas", "HectareasCultivo")] == [dead, homes, hectares]


def test_the_published_manifest_counts_the_unread_tables():
    # Con el formato de 2025 y 2026 quedan sin leer 15 de cada 1 000 reportes con texto. Más de 30: cambió el formato.
    src = next(s for s in json.loads(H.B.MANIFEST.read_text(encoding="utf-8"))["fuentes"] if s["id"] == "coen-reportes")
    assert src["reportesLeidos"] > 7000 and 0 < sum(src["cuadrosSinLeer"].values()) < 0.03 * src["reportesLeidos"]


def test_every_published_row_of_an_unread_report_says_so(published_rows):
    # Lo dice al comienzo la fila que no tiene ninguna cifra, y solo ella: con las de otra fuente se contradiría.
    ids = lambda ok: {r["Id"] for r in published_rows if ok(r)}  # noqa: E731
    unread = ids(lambda r: r["ImpactoReportado"] == "sin leer")
    assert len(unread) > 50 and not unread & ids(lambda r: any(r[c] for c in E.IMPACT_COLUMNS))
    assert unread == ids(lambda r: r["Descripción"].startswith(E.UNREAD_NOTE)) == ids(lambda r: E.UNREAD_NOTE in r["Descripción"])
    also = ids(lambda r: E.UNREAD_TOO in r["Descripción"])
    assert also and also <= ids(lambda r: r["ImpactoReportado"] == "si")


def test_a_death_that_only_a_second_report_counts_is_published(published_rows):
    # Tambo (Ayacucho): el reporte 14158 trae 8 ha y el 14436, una persona fallecida. Paccaritambo: «sin 3.1».
    dead = {r["Id"]: (float(r["Fallecidos"] or 0), float(r["HectareasCultivo"] or 0)) for r in published_rows
            if r["Id"] in ("sinpad-272958", "sinpad-274113")}
    assert dead == {"sinpad-272958": (1, 8), "sinpad-274113": (1, 3.5)}


def _told(row: dict) -> bool:
    """Si el relato del reporte, que va en la descripción, dice el distrito de la fila."""
    plain = lambda s: re.sub(r"[^a-z0-9]+", " ", E.key(s))  # noqa: E731
    return re.search(rf"\bdistrito (?:y provincia )?(?:del? )?{plain(row['Distrito'])}\b", plain(row["Descripción"])) is not None


def _is_of(row: dict, title: dict) -> bool:
    """Si el lugar del título de un reporte es el de la fila, o uno que lo contiene."""
    T, dep, prov = territory(), title["departamento"], title["provincia"]
    places = [(dep, prov, n) if title["nivel"] == "distrito" else (dep, n, "") for n in title["lugares"]]
    codes = [c for c in (T.resolve(*p) for p in places) if c]
    return any(row["Ubigeo"].startswith(c) or T.names(c)[2] == row["Distrito"] for c in codes)


def test_no_published_row_takes_its_damages_from_a_report_of_another_place(published_rows):
    # Con el código del SINPAD equivocado, una sequía de Huancavelica llevaba las viviendas de un incendio de Puno; y un reporte de
    # San Francisco de Mosca daba tres viviendas destruidas a Cayna.
    cited = [(r, C.coen_title(t)) for r in published_rows for t in re.findall(r"cifras de daños: (COEN[^;]*)", r["FuenteCita"])]
    # En unos pocos el equivocado es el título, y el relato del mismo reporte dice el distrito de la fila (Yungay, y no Recuay).
    other = {r["Id"]: _told(r) for r, title in cited if not _is_of(r, title)}
    assert len(cited) > 4000 and other["sinpad-242351"]
    # La única sin ninguno de los dos se miró: el relato escribe «Machu Pichu».
    assert [i for i, told in other.items() if not told] == ["sinpad-263000"]


def test_the_damages_of_a_whole_province_do_not_count_in_one_district(published_rows):
    whole = [r for r in published_rows if len(r["Ubigeo"]) == 6 and any(r[c] for c in ("HectareasCultivo", "Afectados"))
             and re.search(r"cifras de daños: COEN[^;]*EN LA PROVINCIA", r["FuenteCita"])]
    assert len(whole) > 10 and [r["Id"] for r in whole if r["AreaCifras"] != r["Ubigeo"][:4]] == []
