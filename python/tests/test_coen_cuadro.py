"""El cuadro de daños de los reportes del COEN (``enso.historico.coen_cuadro``).

Las cifras esperadas se copiaron a mano de los cuadros originales del INDECI, no de la salida del lector."""

from __future__ import annotations

import csv
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from conftest import FIX
from enso.historico import coen_cuadro as Q, cosecha as C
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
])
def test_a_table_that_is_not_understood_is_left_blank_and_says_why(report, why):
    pdf = C.coen_pdf(report)
    assert "danos" not in pdf and pdf["sin_leer"] == why


def test_two_equally_centred_readings_are_not_a_reading():
    # La columna del medio, a la misma distancia de «VIVIENDA» y de un rubro que el catálogo no guarda.
    home, other = (Q.Word(t, x - 5, x + 5, 0, parts=((x - 5, x + 5),)) for t, x in (("vivienda", 10), ("otros", 30)))
    cols = [Q.Column(10, "afectada"), Q.Column(20, "destruida"), Q.Column(30, "perdida")]
    with pytest.raises(Q.Unread, match="igual de probables"):
        Q._reading([home, other], cols, [c.x for c in cols])
    assert Q._reading([home, other], cols, [10, 17, 30]) == ["ViviendasAfectadas", "ViviendasDestruidas", None]


def test_the_record_of_an_unread_table_stays_without_figures_and_is_counted():
    unread: Counter = Counter()
    title = ("REPORTE COMPLEMENTARIO N.° 11883 – 12/11/2025 / COEN-INDECI / 23:05 HORAS (Reporte N.° 4) LLUVIAS INTENSAS EN "
             "EL DISTRITO DE PILCHACA – HUANCAVELICA")
    url = "https://portal.indeci.gob.pe/emergencias/reporte-preliminar-n-10544-7-10-2025-coen-indeci-lluvias-intensas/"
    rows = list(C.coen({"entradas": [{"url": url, "titulo": title, "texto": text("lluvias-pilchaca-2025")}]}, territory(),
                       EnsoCalendar.from_files(FIX / "igp-icen.txt", FIX / "cpc-oni.txt"), unread=unread))
    assert [(r["Date"], r["ViviendasDestruidas"], r["Afectados"], r["ImpactoReportado"]) for r in rows] == [
        ("2025-10-06", None, None, "no")]
    assert unread == {"el número de cifras no cuadra con el de columnas": 1}


def test_a_new_harvest_says_how_many_reports_were_left_without_figures():
    new = {"fuentes": [{"id": "coen-reportes", "cuadrosSinLeer": {"dos lecturas igual de probables": 900, "otra": 1}},
                       {"id": "sinpad"}]}
    line = "\n".join(H.unread_tables(new, {"coen-reportes": {"cuadrosSinLeer": {"otra": 74}}}))
    assert "901; antes, 74" in line and "dos lecturas igual de probables: 900" in line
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


def transcribed() -> dict[str, dict[str, float]]:
    """Las cifras de ``coen-lectura-ciega.csv`` que no son cero, con las vías en km como en el catálogo."""
    with open(HF / "coen-lectura-ciega.csv", encoding="utf-8", newline="") as f:
        rows = {r.pop("cuadro"): r for r in csv.DictReader(f)}
    return {n: {c.replace("ViasMetros", "KmVias"): float(v) / (1000 if c == "ViasMetros" else 1)
                for c, v in r.items() if float(v)} for n, r in rows.items()}


def total(block: str) -> dict[str, float] | None:
    try:
        return Q.read(block).get("total", {})
    except Q.Unread:
        return None


def test_a_random_sample_matches_a_transcription_made_without_the_reader():
    """140 cuadros al azar (semilla 20261225): 80 de los 408 con cinco columnas o más o varios cuadros, y 60 de los otros
    6 971. Dos lectores que no vieron este código, ni sus resultados, copiaron sus cifras en ``coen-lectura-ciega.csv``."""
    told = transcribed()
    got = {n: total(block) for n, block in sections("lectura-ciega").items()}
    read = [n for n in got if got[n] is not None]
    assert (len(got), sum(len(told[n]) for n in read)) == (140, 420) and len(got) - len(read) <= 4
    # Las vías se guardan con tres decimales de km: medio metro de diferencia es el redondeo.
    assert [n for n in read if got[n] != pytest.approx(told[n], abs=0.00051, rel=0)] == []


# ---------------------------------------------------------------------------
# El catálogo publicado
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def published() -> list[dict]:
    with zipfile.ZipFile(PUBLISHED) as z:
        rows = csv.DictReader(io.TextIOWrapper(z.open("eventos.csv"), encoding="utf-8-sig"))
        return [r for r in rows if r["Origen"] == "coen" or "cifras de daños: COEN" in r["FuenteCita"]]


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
    src = next(s for s in json.loads(H.B.MANIFEST.read_text(encoding="utf-8"))["fuentes"] if s["id"] == "coen-reportes")
    assert 0 < sum(src["cuadrosSinLeer"].values()) < 0.03 * src["candidatos"]
