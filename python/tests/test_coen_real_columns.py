"""Regresión de columnas COEN. Casos oficiales y transcripciones del commit bcae0883 de la rama
claude/project-thread-mdqflz. No usa red ni el catálogo que aún está publicado."""
from __future__ import annotations

import csv
from pathlib import Path
import pytest
from enso.historico import cosecha as C, coen_cuadro as Q

HF = Path(__file__).parent / "fixtures" / "historico"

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
    assert pdf.get("danos") == {} and pdf["sin_leer"] == why


def test_a_report_without_figures_is_read_as_such():
    # «No se reportan daños» y la lista de lo dañado mientras se evalúa: no hay cifra que perder.
    for told in ("No se reportan daños", "• Viviendas\n • Cobertura natural destruida"):
        assert C.coen_pdf(f"3. EVALUACIÓN DE DAÑOS:\n 3.1 Reporte de daños\n Actualizado al 5 de mayo de 2026\n {told}\n"
                          " Fuente: REPORTE N.º 12\n 3.2 Información contextual\n 40 personas\n")["danos"] == {}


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


