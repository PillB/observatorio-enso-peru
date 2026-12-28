"""Segunda ronda de la memoria de desastres: lectores del COEN, decretos, prensa, GLOF, llamamientos e inventarios
(``enso.historico.cosecha``), la unión con el catálogo y los indicadores de prevención (``enso.historico.enlace``)."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from conftest import FIX
from enso.historico import cosecha as C, enlace, esquema as E
from enso.historico.enso import EnsoCalendar
from enso.historico.registro import make
from enso.historico.territorio import territory
from tools import build_historico as B

HF = Path(__file__).parent / "fixtures" / "historico"


@pytest.fixture(scope="module")
def cal() -> EnsoCalendar:
    return EnsoCalendar.from_files(FIX / "igp-icen.txt", FIX / "cpc-oni.txt")


@pytest.fixture(scope="module")
def T():
    return territory()


# ---------------------------------------------------------------------------
# COEN
# ---------------------------------------------------------------------------
YAULI_URL = ("https://portal.indeci.gob.pe/emergencias/reporte-complementario-n-10158-2-8-2026-coen-indeci-1700-horas-"
             "reporte-n-1-helada-en-el-distrito-de-yauli-huancavelica/")
YAULI_TITLE = ("REPORTE COMPLEMENTARIO N° 10619 - 17/8/2026 / COEN - INDECI / 17:00 HORAS (Reporte N° 5) HELADA EN EL "
               "DISTRITO DE YAULI - HUANCAVELICA")


def test_coen_title_and_first_report():
    assert C.coen_title(YAULI_TITLE) == {"peligro": "HELADA", "nivel": "distrito", "lugares": ["YAULI"],
                                         "provincia": "", "departamento": "HUANCAVELICA"}
    t = C.coen_title("REPORTE PRELIMINAR N° 1084 - 27/1/2026 / COEN - INDECI / 19:50 HORAS (Reporte N° 1) VIENTOS "
                     "FUERTES EN LOS DISTRITOS DE CONSTITUCIÓN Y PUERTO BERMÚDEZ - PASCO")
    assert (t["peligro"], t["lugares"], t["departamento"]) == ("VIENTOS FUERTES", ["CONSTITUCIÓN", "PUERTO BERMÚDEZ"], "PASCO")
    assert C.coen_first_report(YAULI_URL, YAULI_TITLE) == {"numero": "10158", "tipo": "complementario",
                                                           "fecha": "2026-08-02", "primero": True}
    # Un año mal escrito en la dirección («20025») no se lee como 2002: vale la fecha del título.
    typo = ("https://portal.indeci.gob.pe/emergencias/reporte-complementario-n-1661-8-2-20025-coen-indeci-1220-horas-"
            "reporte-n-1-vientos-fuertes-en-el-distrito-de-el-alto-piura/")
    got = C.coen_first_report(typo, "REPORTE COMPLEMENTARIO N° 1720 - 10/2/2025 / COEN - INDECI / 10:00 HORAS")
    assert (got["fecha"], got["primero"]) == ("2025-02-10", False)
    future = typo.replace("8-2-20025", "8-7-2099")
    assert C.coen_first_report(future, "") is None
    assert C.coen_first_report(future, "REPORTE N° 5789 - 8/7/2022 / COEN")["fecha"] == "2022-07-08"


@pytest.mark.parametrize("tail, places, prov, dep", [
    ("DESLIZAMIENTO EN EL DISTRITO DE JOSÉ CRESPO Y CASTILLO – HUÁNUCO", ["JOSÉ CRESPO Y CASTILLO"], "", "HUÁNUCO"),
    ("LLUVIAS INTENSAS EN EL DISTRITO DE QUITO – ARMA – HUANCAVELICA", ["QUITO-ARMA"], "", "HUANCAVELICA"),
    ("HELADA EN EL DISTRITO DE HUANCA – HUANCA – HUANCAVELICA", ["HUANCA-HUANCA"], "", "HUANCAVELICA"),
    ("HELADA EN EL DISTRITO DE HUAY-HUAY – YAULI – JUNÍN", ["HUAY-HUAY"], "YAULI", "JUNÍN"),
    ("LLUVIAS INTENSAS EN LOS DISTRITOS DE PAMPAS Y COLCABAMBA – HUANCAVELICA", ["PAMPAS", "COLCABAMBA"], "", "HUANCAVELICA"),
    ("INUNDACIÓN EN LOS DISTRITOS DE RUPA-RUPA Y JOSÉ CRESPO Y CASTILLO - HUÁNUCO", ["RUPA-RUPA", "JOSÉ CRESPO Y CASTILLO"], "",
     "HUÁNUCO"),
])
def test_coen_title_keeps_place_names_with_y_or_a_hyphen(tail, places, prov, dep):
    # Nombres del nomenclátor con «Y» o guion no se parten como si fueran una lista o «distrito – provincia».
    t = C.coen_title(f"REPORTE PRELIMINAR N° 10 - 2/2/2026 / COEN - INDECI / 10:00 HORAS (Reporte N° 1) {tail}")
    assert (t["lugares"], t["provincia"], t["departamento"]) == (places, prov, dep)


def test_coen_pdf_sections():
    d = C.coen_pdf((HF / "coen-helada-yauli-2026.txt").read_text(encoding="utf-8"))
    assert d["fecha"] == "2026-07-01" and d["sinpad"] == "266584"
    assert d["descripcion"].startswith("Se registró helada que ocasionó afectación a la salud")
    assert d["ubicacion"] == [("HUANCAVELICA", "HUANCAVELICA", "YAULI")]
    assert d["danos"] == {"total": {"Afectados": 190.0}, "yauli": {"Afectados": 190.0}}
    # Cuadro con vivienda (inhabitable + afectada) y la mención del decreto de emergencia vigente.
    d = C.coen_pdf((HF / "coen-inundacion-yurimaguas-2026.txt").read_text(encoding="utf-8"))
    assert d["danos"]["total"] == {"Damnificados": 8.0, "Afectados": 1102.0, "ViviendasAfectadas": 424.0}
    assert d["decretos"] == [{"numero": "087-2026-PCM", "inminente": False}]
    # Un cuadro con dos distritos: las cifras de cada uno.
    d = C.coen_pdf((HF / "coen-incendio-huancavelica-2026.txt").read_text(encoding="utf-8"))
    assert d["danos"]["izcuchaca"] == {"HectareasCultivo": 14.5} and d["danos"]["conayca"] == {"HectareasCultivo": 10.0}


def test_coen_candidates_use_the_pdf_when_there_is_one(T, cal):
    text = (HF / "coen-helada-yauli-2026.txt").read_text(encoding="utf-8")
    doc = {"entradas": [
        {"url": YAULI_URL, "titulo": YAULI_TITLE, "pdf": "https://portal.indeci.gob.pe/x.pdf", "texto": text},
        {"url": YAULI_URL.replace("10158", "10160").replace("yauli", "acoria"), "pdf": "",
         "titulo": YAULI_TITLE.replace("YAULI", "ACORIA"), "texto": None},
        {"url": "https://portal.indeci.gob.pe/emergencias/reporte-preliminar-n-1-1-1-2026-coen-indeci-incendio-urbano/",
         "titulo": "REPORTE PRELIMINAR N° 1 - 1/1/2026 / COEN - INDECI / 10:00 HORAS (Reporte N° 1) INCENDIO URBANO EN "
                   "EL DISTRITO DE BREÑA - LIMA", "pdf": "", "texto": None},
    ]}
    sk = Counter()
    rows = list(C.coen(doc, T, cal, skipped=sk))
    assert sk == {"no climático": 1}
    a, b = rows
    assert (a["Ubigeo"], a["Date"], a["FechaTipo"], a["DangerType"]) == (T.resolve("Huancavelica", "Huancavelica", "Yauli"),
                                                                         "2026-07-01", "evento", "Helada/Friaje")
    assert (a["Afectados"], a["_sinpad"], a["_relato"], a["Origen"], a["IdFuente"]) == (190.0, "266584", True, "coen", "c10158-2026")
    assert (b["Date"], b["FechaTipo"], b["_relato"], b["_sinpad"]) == ("2026-08-02", "informe", False, None)
    assert b["Descripción"] == "Emergencia por helada en Acoria, Huancavelica, Huancavelica, reportada por el COEN."


def test_coen_assemble_builds_from_parts(tmp_path):
    parts = tmp_path / "coen-partes"
    (parts / "textos").mkdir(parents=True)
    pdf = "https://portal.indeci.gob.pe/x.pdf"
    (parts / "lista-00001.json").write_text(json.dumps([{"url": "u1", "titulo": "t1", "pdf": pdf},
                                                        {"url": "u2", "titulo": "t2", "pdf": ""}]), encoding="utf-8")
    name = hashlib.sha256(pdf.encode()).hexdigest()[:20] + ".txt.gz"
    (parts / "textos" / name).write_bytes(gzip.compress("1. HECHOS\nalgo\n4. ACCIONES\nno va".encode()))
    doc = json.loads(B.coen_assemble(parts, "https://portal.indeci.gob.pe/informe"))
    assert [(e["url"], e["texto"]) for e in doc["entradas"]] == [("u1", "1. HECHOS\nalgo"), ("u2", None)]


def test_partial_snapshot_is_marked_in_the_manifest(tmp_path):
    src = {"id": "coen-reportes", "descarga": "indeci-coen", "url": "https://portal.indeci.gob.pe/informe/",
           "archivo": "coen-reportes.json"}
    assert B.snapshot(src, [tmp_path]) is None  # nada bajado aún
    (tmp_path / "coen-reportes-partes").mkdir()
    (tmp_path / "coen-reportes-partes" / "lista-00001.json").write_text("[]", encoding="utf-8")
    out = B.snapshot(src, [tmp_path])
    assert out.name == "coen-reportes.parcial.json" and src["parcial"] is True and len(src["sha256"]) == 64


# ---------------------------------------------------------------------------
# Decretos de estado de emergencia
# ---------------------------------------------------------------------------
def test_decree_kind_and_places(T):
    assert C.decree_kind("Declaran el Estado de Emergencia en distritos de Piura, por peligro inminente ante intensas "
                         "precipitaciones pluviales") == ("inminente", "Lluvias intensas")
    assert C.decree_kind("Prorrogan el Estado de Emergencia por peligro inminente ante deslizamientos")[0] == "prorroga"
    assert C.decree_kind("Declaran Estado de Emergencia por impacto de daños ocasionados por huaicos") == ("impacto", "Deslizamiento")
    s = ("Declaran el Estado de Emergencia en las provincias de Nazca y Palpa del departamento de Ica, y en los distritos "
         "de San Buenaventura y Cholón de la provincia de Marañón del departamento de Huánuco")
    assert C.decree_places("", T, s) == [T.resolve("Huanuco", "Marañon", "San Buenaventura"),
                                         T.resolve("Huanuco", "Marañon", "Cholon"), "1103", "1104"]
    # Con anexo en columnas, los distritos del anexo.
    annex = "Nº  DEPARTAMENTO   PROVINCIA   DISTRITO\n1   PIURA    PIURA    CASTILLA\n2   PIURA    PIURA    CATACAOS\n"
    assert C.decree_places(annex, T) == ["200104", "200105"]
    assert C.decree_places("", T, "Prorrogan el Estado de Emergencia en el departamento de Puno") == ["21"]


def test_decrees_keep_only_climate_emergencies(T):
    doc = {"normas": [
        {"sumilla": "Declaran el Estado de Emergencia en los distritos de Castilla y Catacaos de la provincia de Piura "
                    "del departamento de Piura, por peligro inminente ante intensas precipitaciones pluviales",
         "fechaPublicacion": "20230310", "numeroDispositivo": "N° 029-2023-PCM", "urlPDF": "/api/archivo/file/x/1.pdf"},
        {"sumilla": "Prorrogan el Estado de Emergencia en el Corredor Vial Sur Andino (orden interno)",
         "fechaPublicacion": "20230311", "numeroDispositivo": "N° 030-2023-PCM"},
        {"sumilla": "Declaran el Estado de Emergencia en el departamento de Tumbes", "texto":
         "CONSIDERANDO: ... por impacto de daños a consecuencia de intensas precipitaciones pluviales ...",
         "fechaPublicacion": "20230312", "numeroDispositivo": "N° 031-2023-PCM"},
    ]}
    got = C.decrees(doc, T)
    assert [(d["fecha"], d["numero"], d["tipo"], d["peligro"], d["ubigeos"]) for d in got] == [
        ("2023-03-10", "029-2023-PCM", "inminente", "Lluvias intensas", ["200104", "200105"]),
        ("2023-03-12", "031-2023-PCM", "impacto", "Lluvias intensas", ["24"])]
    assert got[0]["url"] == "https://busquedas.elperuano.pe/api/archivo/file/x/1.pdf"


# ---------------------------------------------------------------------------
# Prensa
# ---------------------------------------------------------------------------
def test_text_date():
    assert C.text_date("damnificados del huaico registrado los días 4 y 5 de febrero de 2023", "2023-03-03") == "2023-02-04"
    assert C.text_date("aislados desde el 10 de abril por el desborde", "2017-04-17") == "2017-04-10"
    assert C.text_date("el 25 de diciembre cayó", "2024-01-05") == "2023-12-25"
    assert C.text_date("el 20 de mayo", "2024-01-05") is None  # más de 60 días antes
    assert C.text_date("el 30 de febrero", "2024-03-05") is None


def _note(title, body="", url=None, fecha="2024-03-12T10:00:00"):
    return {"titulo": title, "extracto": body, "fecha": fecha,
            "url": url or "https://diario.example/" + hashlib.sha1(title.encode()).hexdigest()[:8]}


def test_press_keeps_events_and_drops_the_rest(T, cal):
    doc = {"notas": [
        _note("Huaico deja 30 familias damnificadas en el distrito de Quivilla", "Unas 30 familias resultaron afectadas."),
        _note("Senamhi pronostica lluvias intensas para esta semana en Huánuco"),
        _note("Paita: desborde de aguas servidas inunda viviendas en el sector San Martín"),
        _note("Lluvia de promesas: candidato ofrece viviendas en Chongos Bajo"),
        _note("Fallece empresario acribillado en el barrio Huayco de Jaén"),
        _note("Lluvias en Huamachuco: calles amanecen con agua"),  # lluvia sin daño
        _note("Paratía: viviendas afectadas por desborde de relaves mineros"),
        _note("Dos mineros mueren sepultados por derrumbe en socavón en Huari"),
        _note("Albañil de 80 años muere aplastado en Retes", "Murió por el derrumbe de una pared que le cayó encima."),
        _note("Marzo: dos adolescentes perdieron la vida arrastradas por huaicos en Ayabaca", fecha="2022-12-30"),
        _note("Vecinos de Alto Selva Alegre temen colapso de torrenteras por las lluvias"),
        _note("El Porvenir: repararon avenidas afectadas por el huaico de 2017"),
        _note("Contraloría identifica deficiencias en apoyo a damnificados del huaico en Secocha",
              "La Contraloría revisó la entrega de ayuda a los damnificados del huaico registrado los días 4 y 5 de "
              "febrero de 2024 en el distrito de Mariano Nicolás Valcárcel, provincia de Camaná.", fecha="2024-03-03"),
        _note("Paro en Jauja por desborde de laguna Tragadero afecta carretera hacia Tarma",
              "Pobladores del Valle de Yanamarca, en el distrito de Marco, provincia de Jauja, bloquearon la vía."),
    ]}
    sk = Counter()
    rows = list(C.press(doc, T, cal, outlet="Diario de prueba", skipped=sk))
    got = {r["Descripción"].split("»")[0][1:]: r for r in rows}
    assert set(got) == {"Huaico deja 30 familias damnificadas en el distrito de Quivilla",
                        "Contraloría identifica deficiencias en apoyo a damnificados del huaico en Secocha",
                        "Paro en Jauja por desborde de laguna Tragadero afecta carretera hacia Tarma"}
    assert sk["otro tema"] == 4 and sk["no dice que algo pasó"] == 3 and sk["recuerda un evento de otro año"] == 1
    assert sk["sin causa climática a la vista"] == 2 and sk["resumen del año"] == 1
    q = got["Huaico deja 30 familias damnificadas en el distrito de Quivilla"]
    assert (q["DangerType"], q["Origen"], q["FechaTipo"], q["Date"]) == ("Huayco/Alud", "prensa", "publicacion", "2024-03-12")
    assert q["Ubigeo"] == T.resolve("Huanuco", "Dos de Mayo", "Quivilla")
    # La nota cita la fecha del huaico: esa es la fecha de la fila.
    s = got["Contraloría identifica deficiencias en apoyo a damnificados del huaico en Secocha"]
    assert (s["Date"], s["FechaTipo"], s["_publicado"]) == ("2024-02-04", "texto", "2024-03-03")
    # El lugar más seguro, no el primero que aparece.
    assert got["Paro en Jauja por desborde de laguna Tragadero afecta carretera hacia Tarma"]["Ubigeo"] == \
        T.resolve("Junin", "Jauja", "Marco")


def _page(text, fecha="1962-03-01", n=None):
    n = n or hashlib.sha1(text.encode()).hexdigest()[:8]
    return {"url": f"https://www.loc.gov/resource/sn{n}/{fecha}/ed-1/?sp=1", "fecha": fecha,
            "periodico": "evening star (washington, d.c.) 1854-1972", "lugar": "washington, district of columbia",
            "consulta": "floods in peru", "fragmento": text}


def test_hemeroteca_keeps_peru_disasters_and_drops_the_rest(T, cal):
    doc = {"paginas": [
        _page("... to 100 Die In Peruvian [[tag]]Avalanche[[/tag]] LIMA, [[tag]]Peru[[/tag]], March 1 (AP). —Rescue and "
              "relief teams hurried to the remote Andean town of Conchucos today where from 60 to 100 persons were "
              "reported killed by an [[tag]]avalanche[[/tag]], said Acting Prefect Oscar Barrios from the town of "
              "Huaras, far south of Conchucos."),
        _page("Washington, June 22.—The Cousul at Lambayeque writes to the Department of State that the extraordinary "
              "[[tag]]rains[[/tag]] in [[tag]]Peru[[/tag]] of the past quarter have been destructive to agriculture. "
              "The country around Lambayeque has been almost entirely inundated, railroads being washed away.",
              fecha="1878-06-24"),
        _page("... damage was done by the [[tag]]Floods[[/tag]] In [[tag]]Peru[[/tag]], Ind., nearby. With the Wabash "
              "river three feet over the danger line, 2,000 persons were driven from their homes.", fecha="1913-03-28"),
        _page("No [[tag]]Rain[[/tag]] in [[tag]]Peru[[/tag]]! It never [[tag]]rains[[/tag]] in Peru. All agriculture "
              "is the result of artificial irrigation.", fecha="1854-02-22"),
        _page("LIMA, Peru, May 31.—An earthquake shook northern [[tag]]Peru[[/tag]] and an [[tag]]avalanche[[/tag]] "
              "from Huascaran buried the town of Yungay, killing thousands.", fecha="1970-06-01"),
        _page("Serious [[tag]]Floods[[/tag]] in [[tag]]Peru[[/tag]]. LIMA. Peru. March 20.—Heavy rains have resulted in "
              "serious floods in various parts of the republic, entailing considerable damage.", fecha="1909-03-21"),
        _page("However, there are no disastrous [[tag]]rains[[/tag]] in [[tag]]Peru[[/tag]] and adobe buildings "
              "stand there today.", fecha="1931-03-21"),
        _page("Fire at Santiago, Chile, caused a loss of $1,000,000.", fecha="1909-04-10"),
        {**_page("x", fecha="1925-03-23"), "fragmento": None},
        # El encabezado sin comas y con el mes deformado por el OCR también es del cable.
        _page("... caught by a [[tag]]Landslide[[/tag]] Lima [[tag]]Peru[[/tag]] Fob 28 Forty officers were caught "
              "by a landslide near Matucana and their train was cut off.", fecha="1908-02-28"),
        # Lima solo como quien informa: sin lugar.
        _page("[[tag]]Landslides[[/tag]] in Peru LIMA. [[tag]]Peru[[/tag]], Feb. 24 (AP).— Landslides caused by heavy "
              "rains in the interior have taken 14 lives, reports reaching Lima yesterday said.", fecha="1958-02-24"),
        _page("TERRIBLE [[tag]]INUNDATION[[/tag]] IN [[tag]]PERU[[/tag]]. Pavta, Pern, March 16.—It has rained heavier "
              "than ever. In the towns of Pavta, San Jose and Lambayeque it has done an immense amount of damage.",
              fecha="1871-04-29"),
        # «Piura, Peru» sin fecha es el lugar de la nota, no un encabezado.
        _page("The town of Piura, [[tag]]Peru[[/tag]], was [[tag]]flooded[[/tag]] and many houses were destroyed.",
              fecha="1925-03-30"),
        _page("Eighty miners were reported killed when a gallery of the mine under Lake San Francisco, near Morococha, "
              "[[tag]]Peru[[/tag]], collapsed. The slope caved in, bringing a rush of muddy debris "
              "([[tag]]landslide[[/tag]]).", fecha="1928-12-08"),
    ]}
    sk = Counter()
    rows = list(C.hemeroteca(doc, T, cal, archive="Chronicling America", skipped=sk))
    assert sk == {"Perú o Lima de EE. UU.": 1, "descripción general del país": 1, "sismo, maremoto o volcán": 1,
                  "sin lugar": 2, "no dice que algo pasó": 1, "no nombra el Perú": 1, "fragmento aún no leído": 1,
                  "accidente minero": 1}
    a, b, c, d, e = rows
    assert c["Ubigeo"] == T.resolve("Lima", "Huarochiri", "Matucana")
    assert d["Ubigeo"] == T.resolve("Piura", "Paita")  # «ciudad de Paita»: el ubicador da la provincia
    assert (e["Ubigeo"], e["DangerType"]) == (T.resolve("Piura", "Piura"), "Inundacion")
    # El primer lugar que nombra la nota (Conchucos), no el del prefecto (Huaraz) ni el del cable (Lima).
    assert (a["Ubigeo"], a["DangerType"], a["Date"]) == (T.resolve("Ancash", "Pallasca", "Conchucos"), "Huayco/Alud",
                                                        "1962-03-01")
    assert (a["Origen"], a["FechaTipo"], a["Confianza"], a["_publicado"]) == ("hemeroteca", "publicacion", "baja",
                                                                              "1962-03-01")
    assert a["Fuente"].startswith("https://www.loc.gov/resource/") and a["_medio"] == "Evening Star"
    assert a["FuenteCita"] == "Evening Star (Washington, District Of Columbia), 1962-03-01, vía Chronicling America"
    excerpt = a["Descripción"].split("»")[0][1:]
    assert len(excerpt) <= C.PRESS_EXCERPT + 1 and "[[tag]]" not in a["Descripción"]
    assert (b["Ubigeo"], b["NivelUbigeo"], b["Date"]) == ("14", "departamento", "1878-06-24")


# ---------------------------------------------------------------------------
# GLOF, llamamientos e inventarios
# ---------------------------------------------------------------------------
def _ods(rows: list[list[str]], sheet: str = "RGI60_16_LowLatitudes") -> bytes:
    t = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    p = "urn:oasis:names:tc:opendocument:xmlns:text:1.0"
    o = "urn:oasis:names:tc:opendocument:xmlns:office:1.0"
    body = "".join("<table:table-row>" + "".join(f"<table:table-cell><text:p>{v}</text:p></table:table-cell>" for v in r)
                   + "</table:table-row>" for r in rows)
    xml = (f'<office:document-content xmlns:office="{o}" xmlns:table="{t}" xmlns:text="{p}"><office:body>'
           f'<office:spreadsheet><table:table table:name="{sheet}">{body}</table:table></office:spreadsheet>'
           f"</office:body></office:document-content>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("content.xml", xml)
    return buf.getvalue()


def test_glof_reader(T, cal):
    head = ["Country", "Glacier", "Lake", "Longitude", "Latitude", "Date", "Date_Min", "Date_Max", "Mechanism",
            "Impact_and_destruction", "reported_fatalities", "Further_comments", "First_reference_found"]
    rows = [head,
            ["Peru", "Salkantay", "Humantay", "-72,5691", "-13,3424", "2020-02-23", "", "", "overtopping",
             "At least 13 fatalities", "13", "landslide triggered", "Petley (2020)"],
            ["Peru", "Pucajirca", "Safuna Alta", "-77,6186", "-8,8425", "1970-05-31", "", "", "piping", "", "",
             "partial drainage; earthquake triggered", ""],
            ["Peru", "", "Unnamed (Q. Ulta)", "-77,5125", "-9,1228", "1939-04", "", "", "breach", "", "",
             "partial drainage", ""],
            ["Peru", "", "", "-72,7941", "-13,2434", "", "2018-12-23", "2019-03-23", "breach", "", "",
             "partial drainage; triggers: landslides, rockfalls and debris flows", ""],
            ["Peru", "", "", "-77,7158", "-8,8425", "", "1948", "1970", "", "", "", "", ""],
            ["Peru", "\ufeffRGI60-16.01292", "", "-77,3780", "-9,3944", "2015-03-10", "", "", "", "", "", "", ""],
            ["Peru", "Palcaraju", "Broggi, J. A. (1942). Informe preliminar sobre la exploración de las lagunas.",
             "-77,3780", "-9,3944", "1941-12-13", "", "", "breach", "", "x", "partial drainage", "1942"],
            ["Nepal", "", "Dig Tsho", "86,58", "27,87", "1985-08-04", "", "", "breach", "", "", "", ""]]
    sk = Counter()
    got = list(C.glof(C.ods_rows(_ods(rows)), T, cal, url="https://doi.org/10.5281/zenodo.23370149", skipped=sk))
    assert sk == {"detonado por un sismo": 1, "sin fecha (ventana de varios años o década)": 1}
    assert [(r["Date"], r["PrecisionFecha"], r["Departamento"], r["DangerType"]) for r in got] == [
        ("2020-02-23", "dia", "Cusco", "Huayco/Alud"), ("1939-04-01", "mes", "Áncash", "Huayco/Alud"),
        ("2019-02-01", "mes", "Cusco", "Huayco/Alud"), ("2015-03-10", "dia", "Áncash", "Huayco/Alud"),
        ("1941-12-13", "dia", "Áncash", "Huayco/Alud")]
    h, u, w, rgi, hz = got
    assert rgi["Ubicacion"] == "laguna glaciar" and "RGI" not in rgi["Descripción"] + rgi["Ubicacion"]
    assert hz["Ubicacion"] == "laguna del glaciar Palcaraju" and "Broggi" in hz["FuenteCita"]
    assert "Broggi" not in hz["Descripción"] and "fallecidos, sin cifra" in hz["Descripción"]
    assert h["Fallecidos"] == 13 and h["PrecisionGeo"] == "coordenada-fuente" and "Humantay" in h["Descripción"]
    assert "laguna sin nombre de la quebrada Ulta" in u["Descripción"]
    assert "deslizamiento, caída de rocas o flujo de detritos" in w["Descripción"] and "entre 2018-12-23" in w["Descripción"]


def test_appeals_keep_metadata_only():
    doc = {"results": [
        {"code": "MDRPE012", "start_date": "2017-02-22T00:00:00Z", "name": "Peru - Floods", "dtype": {"name": "Flood"},
         "atype_display": "Emergency Appeal", "amount_requested": 2204017.0, "num_beneficiaries": 35000, "event": 44,
         "contacts": [{"name": "no se guarda"}]},
        {"code": "MDRPE013", "start_date": "2021-12-05T00:00:00Z", "name": "Peru - Earthquake",
         "dtype": {"name": "Earthquake"}, "atype_display": "DREF", "amount_requested": 253540.0, "event": 5710}]}
    got = C.appeals(doc)
    assert [(a["fecha"], a["codigo"], a["clima"]) for a in got] == [("2017-02-22", "MDRPE012", True),
                                                                   ("2021-12-05", "MDRPE013", False)]
    assert got[0]["url"] == "https://go.ifrc.org/emergencies/44" and "contacts" not in json.dumps(got)


def test_inventory_dated(T):
    ms = lambda y: int(__import__("datetime").datetime(y, 6, 1).timestamp() * 1000)  # noqa: E731
    doc = {"features": [{"attributes": {"UBIGEO": "200104", "TIP_PELIGRO": "3000|3100", "FECHA": ms(2003), "REGISTRO": "Publicable"}},
                        {"attributes": {"UBIGEO": "200104", "TIP_PELIGRO": "3000|3200", "FECHA": ms(2003), "REGISTRO": "Revision"}},
                        {"attributes": {"UBIGEO": "200104", "TIP_PELIGRO": "1000|1300", "FECHA": ms(2007), "REGISTRO": "Publicable"}},
                        {"attributes": {"UBIGEO": "200105", "TIP_PELIGRO": "1000|1300", "FECHA": ms(2007), "REGISTRO": "NoMostrarWEB"}},
                        {"attributes": {"UBIGEO": "200105", "TIP_PELIGRO": "1000|1300", "FECHA": None}}]}
    got = C.inventory_dated(doc, T, "https://geocatmin.example/MapServer/1")
    assert [(e["anio"], e["ubigeos"], e["grupo"], e["puntos"], e["tipo"]) for e in got] == [
        (2003, ["200104"], "hidrometeorologico", 2, "inventario"), (2007, ["200104"], "geologico-hidro", 1, "inventario")]


# ---------------------------------------------------------------------------
# Unión y prevención
# ---------------------------------------------------------------------------
def _row(T, cal, origin, sid, day, danger, code, **kw):
    r = make(T, cal, code=code, day=day, precision=kw.pop("precision", "dia"), danger=danger, origin=origin,
             source_id=sid, url=f"https://{origin}.example/{sid}", cite=origin, license="x", icen=False)
    r.update(kw)
    return r


def test_link_corroborates_or_adds(T, cal):
    records = [_row(T, cal, "sinpad", "164403", "2024-02-21", "Granizada", "030206"),
               _row(T, cal, "sinpad", "164500", "2024-02-21", "Huayco/Alud", "200104")]
    cands = [
        _row(T, cal, "coen", "c1-2024", "2024-02-22", "Granizada", "030206", _sinpad="164403", _relato=True,
             Afectados=40, ImpactoReportado="si", Descripción="Granizada dañó cultivos."),
        _row(T, cal, "prensa", "p1", "2024-02-25", "Lluvias intensas", "2001", FechaTipo="publicacion"),  # provincia
        _row(T, cal, "prensa", "p2", "2024-04-01", "Huayco/Alud", "200104", FechaTipo="publicacion"),  # muy tarde
        _row(T, cal, "prensa", "p3", "2024-04-03", "Deslizamiento", "200104", FechaTipo="publicacion"),
        _row(T, cal, "glof", "g1", "2024-02-20", "Huayco/Alud", "200104"),
    ]
    stats = Counter()
    added = enlace.link(records, cands, stats)
    assert [r["Id"] for r in added] == ["prensa-p2"]
    g, h = records
    assert (g["Corroboracion"], g["OrigenesCorroboran"], g["Afectados"]) == (1, "coen", 40)
    assert "Según el COEN: «Granizada dañó cultivos.»" in g["Descripción"]
    assert (h["Corroboracion"], h["OrigenesCorroboran"]) == (2, "glof,prensa")
    assert h["FuentesAdicionales"] == "https://prensa.example/p1 | https://glof.example/g1"
    assert added[0]["Corroboracion"] == 1  # la segunda nota del mismo huaico se suma a la primera
    assert stats == {"coen: corrobora (código SINPAD)": 1, "coen: sin su código llegaría a su fila": 1, "prensa: corrobora (lugar y fecha)": 2,
                     "glof: corrobora (lugar y fecha)": 1, "prensa: fila propia": 1}
    assert not enlace.compatible("Granizada", "Huayco/Alud") and enlace.compatible("Lluvias intensas", "Huayco/Alud")


def test_each_build_says_how_often_place_and_date_find_the_row_of_the_code(T, cal):
    # Congalla, marzo de 2025: el código es el de una ficha de febrero, y por la fecha el reporte iría a otra.
    rows = [_row(T, cal, "sinpad", sid, day, "Lluvias intensas", code) for sid, day, code in (
        ("223664", "2025-02-20", "090303"), ("227390", "2025-03-06", "090303"), ("230000", "2025-05-01", "090304"))]
    reports = [_row(T, cal, "coen", f"c{n}-2025", day, "Lluvias intensas", code, _sinpad=sid) for n, (sid, day, code) in enumerate((
        ("223664", "2025-03-06", "090303"), ("227390", "2025-03-07", "090303"), ("230000", "2025-05-05", "090304"),
        ("999999", "2025-05-01", "090304")))]
    stats = Counter()
    assert enlace.link(rows, reports, stats) == []
    assert {k.removeprefix("coen: sin su código llegaría a "): v for k, v in stats.items() if "llegaría" in k} == {
        "otra fila": 1, "su fila": 1, "ninguna fila": 1}


def _coen_rows(T, cal, *reports: dict, row: dict | None = None) -> dict:
    """La fila del SINPAD después de unirle varios reportes del COEN de la misma emergencia."""
    target = _row(T, cal, "sinpad", "272958", "2026-10-11", "Incendio forestal", "050508", **(row or {}))
    cands = [_row(T, cal, "coen", f"c{n}-2026", "2026-10-11", "Incendio forestal", "050508", _sinpad="272958",
                  **{"ImpactoReportado": "si", **imp}) for n, imp in enumerate(reports)]
    assert enlace.link([target], cands) == []
    return target


def test_a_second_coen_report_adds_only_what_the_first_does_not_count(T, cal):
    # Tambo, octubre de 2026: el primer reporte trae 8 ha; el segundo, 0,1 ha y una persona fallecida.
    r = _coen_rows(T, cal, {"HectareasCultivo": 8}, {"HectareasCultivo": 0.1, "Fallecidos": 1})
    assert (r["HectareasCultivo"], r["Fallecidos"], r["Corroboracion"]) == (8, 1, 2)
    assert "Daños según el COEN: hectáreas de cultivo o cobertura natural 8." in r["Descripción"]
    assert "Otro reporte del COEN cuenta además: fallecidos 1." in r["Descripción"]
    # Callería, septiembre de 2026: 43 damnificados en un reporte y 43 afectados en el otro son las mismas 43 personas.
    r = _coen_rows(T, cal, {"Damnificados": 43, "ViviendasAfectadas": 11}, {"Afectados": 43, "ViviendasDestruidas": 11, "KmVias": 1})
    assert [r[c] for c in ("Damnificados", "Afectados", "ViviendasAfectadas", "ViviendasDestruidas", "KmVias")] == [
        43, None, 11, None, 1]
    # Si las cifras de la fila son de otra fuente, el COEN no las completa.
    r = _coen_rows(T, cal, {"Fallecidos": 1}, row={"Afectados": 5, "ImpactoReportado": "si"})
    assert (r["Afectados"], r["Fallecidos"]) == (5, None) and "COEN" not in r["Descripción"]


def test_two_reports_do_not_count_the_same_person_twice(T, cal):
    # Ascensión, julio de 2025: 186 lesionados en un reporte y 78 afectados por IRAS en el otro, de las mismas comunidades.
    ill = {"_nota": E.ILLNESS_NOTE}
    for second in (ill, {}):  # aunque solo el primero hable de las IRAS
        r = _coen_rows(T, cal, {"Heridos": 186, **ill}, {"Afectados": 78, **second})
        assert (r["Heridos"], r["Afectados"]) == (186, None) and "da otras cifras: personas afectadas 78." in r["Descripción"]
    # Heridos y afectados que no están enfermos sí son personas distintas.
    assert _coen_rows(T, cal, {"Heridos": 4}, {"Afectados": 78})["Afectados"] == 78
    # Tres desaparecidos y, en el otro reporte, tres fallecidos: son los mismos, en cualquier orden.
    lost, dead = {"Desaparecidos": 3}, {"Fallecidos": 3}
    for reports in ((lost, dead), (dead, lost)):
        r = _coen_rows(T, cal, *reports)
        assert (r["Fallecidos"], r["Desaparecidos"]) == (3, None)
    r = _coen_rows(T, cal, lost, {"Fallecidos": 1, "Desaparecidos": 2})
    assert (r["Fallecidos"], r["Desaparecidos"]) == (1, 2)


def test_what_another_report_counts_differently_is_told_and_changes_nothing(T, cal):
    r = _coen_rows(T, cal, {"HectareasCultivo": 8, "Heridos": 2}, {"HectareasCultivo": 350, "Heridos": 2, "Fallecidos": 1})
    assert (r["HectareasCultivo"], r["Heridos"], r["Fallecidos"]) == (8, 2, 1)
    # No dice cuáles están en la fila: la EDAN puede reemplazarlas después.
    assert r["Descripción"].endswith("Otro reporte del COEN cuenta además: fallecidos 1. También da otras cifras: hectáreas de "
                                     "cultivo o cobertura natural 350.")
    r = _coen_rows(T, cal, {"HectareasCultivo": 8}, {"HectareasCultivo": 8})
    assert "tro reporte" not in r["Descripción"]
    # Una fila que ya es de un reporte del COEN (la emergencia no está en el SINPAD) se completa igual.
    own = _row(T, cal, "coen", "c13614-2026", "2026-10-06", "Incendio forestal", "120707", HectareasCultivo=1,
               ImpactoReportado="si")
    other = _row(T, cal, "coen", "c13700-2026", "2026-10-06", "Incendio forestal", "120707", Afectados=3, ImpactoReportado="si")
    assert enlace.link([], [own, other]) == [own] and (own["HectareasCultivo"], own["Afectados"]) == (1, 3)


def _puno(T, cal, sid, code, day="2026-02-24", danger="Vientos fuertes", **kw):
    """Un reporte del COEN de Pomata (Puno) con el código que trae."""
    return _row(T, cal, "coen", sid, day, danger, "210409", _sinpad=code, ImpactoReportado="si", **kw)


def test_a_second_report_with_another_code_adds_nothing_to_the_row(T, cal):
    # Pomata, febrero de 2026: una granizada (255691) y, al día siguiente, unos vientos (255839). Ninguna está en el SINPAD.
    hail = _puno(T, cal, "c2503-2026", "255691", "2026-02-23", "Granizada", HectareasCultivo=20)
    wind = _puno(T, cal, "c3055-2026", "255839", Fallecidos=1, ViviendasAfectadas=1)
    assert enlace.link([], [hail, wind]) == [hail]
    assert (hail["HectareasCultivo"], hail["Fallecidos"], hail["ViviendasAfectadas"]) == (20, None, None)
    assert hail["Descripción"].endswith("Otro reporte del COEN, con el código SINPAD 255839, da otras cifras: fallecidos 1, "
                                        "viviendas afectadas o inhabitables 1.")
    # Tampoco si la fila es una ficha del SINPAD y el primer reporte no trae ningún código.
    row = _row(T, cal, "sinpad", "250601", "2026-02-24", "Vientos fuertes", "210409")
    reports = [_puno(T, cal, "c1-2026", None, KmVias=1), _puno(T, cal, "c2-2026", "255839", Heridos=2)]
    assert enlace.link([row], reports) == [] and (row["KmVias"], row["Heridos"]) == (1, None)
    assert row["Descripción"].endswith("con el código SINPAD 255839, da otras cifras: heridos 2.")


@pytest.mark.parametrize("first, second", [("250351", "250351"), ("250601", None), (None, "250601"), ("250351", None), (None, None)])
def test_a_second_report_with_a_known_code_or_none_completes_the_row(T, cal, first, second):
    # Con el código del primer reporte (Namballe, 250351), con el de la fila o sin código.
    row = _row(T, cal, "sinpad", "250601", "2026-02-24", "Vientos fuertes", "210409")
    reports = [_puno(T, cal, "c1-2026", first, KmVias=1), _puno(T, cal, "c2-2026", second, Heridos=2)]
    assert enlace.link([row], reports) == [] and (row["KmVias"], row["Heridos"]) == (1, 2)


def test_a_report_without_a_code_does_not_erase_the_one_the_row_already_took(T, cal):
    # Vías con el código 250351, heridos sin código y, con el 250351 otra vez, un fallecido: es la misma emergencia.
    row = _row(T, cal, "sinpad", "250601", "2026-02-24", "Vientos fuertes", "210409")
    reports = [_puno(T, cal, "c1-2026", "250351", KmVias=1), _puno(T, cal, "c2-2026", None, Heridos=2),
               _puno(T, cal, "c3-2026", "250351", Fallecidos=1)]
    assert enlace.link([row], reports) == [] and [row[k] for k in ("KmVias", "Heridos", "Fallecidos")] == [1, 2, 1]


def test_without_a_code_to_compare_the_second_report_completes_the_row(T, cal):
    # Ni la fila ni el primer reporte tienen código: no hay con qué decir que el del segundo es de otra emergencia.
    own, second = _puno(T, cal, "c1-2026", None, KmVias=1), _puno(T, cal, "c2-2026", "255839", Heridos=2)
    assert enlace.link([], [own, second]) == [own] and (own["KmVias"], own["Heridos"]) == (1, 2)


@pytest.mark.parametrize("code", [None, "272250"])
def test_the_report_with_the_code_of_the_row_goes_first(T, cal, code):
    # Chumpi, octubre de 2026: 4 ha en un reporte del día 1, sin código, y 200 en el del día 3, con el de la ficha. Con el código
    # de otra emergencia, el que llega antes por su fecha tampoco le gana (Caja, marzo de 2025).
    row = _row(T, cal, "sinpad", "272279", "2026-10-03", "Incendio forestal", "050702")
    early = _row(T, cal, "coen", "p0965-2026", "2026-10-01", "Incendio forestal", "050702", _sinpad=code, HectareasCultivo=4,
                 ImpactoReportado="si")
    own = _row(T, cal, "coen", "c13419-2026", "2026-10-03", "Incendio forestal", "050702", _sinpad="272279", HectareasCultivo=200,
               ImpactoReportado="si")
    note = _row(T, cal, "prensa", "p1", "2026-10-04", "Incendio forestal", "050702", FechaTipo="publicacion")
    assert enlace.link([row], [note, early, own]) == [] and (row["HectareasCultivo"], row["Corroboracion"]) == (200, 3)
    assert row["Descripción"].endswith("da otras cifras: hectáreas de cultivo o cobertura natural 4.")
    # Un reporte del COEN va antes que la prensa, aunque no traiga el código.
    assert row["FuentesAdicionales"].split(" | ") == [own["Fuente"], early["Fuente"], note["Fuente"]]


def test_a_report_with_the_code_of_another_emergency_does_not_give_it_its_damages(T, cal):
    # El reporte 11728 (incendio en Azángaro, Puno) trae el código 248494, de una sequía en Huayllay Grande (Huancavelica); el
    # 11082 (vientos en Ocuviri, Puno), el 244373, de un incendio en Vinchos (Ayacucho): el suyo es el 244323.
    drought = _row(T, cal, "sinpad", "248494", "2025-12-27", "Sequias", "090307")
    fire = _row(T, cal, "sinpad", "244373", "2025-10-18", "Incendio forestal", "050115")
    wind = _row(T, cal, "sinpad", "244323", "2025-10-17", "Vientos fuertes", "210706")
    reports = [_row(T, cal, "coen", "c11728-2026", "2026-08-30", "Incendio forestal", "210201", _sinpad="248494", Heridos=1,
                    ViviendasAfectadas=2, ImpactoReportado="si"),
               _row(T, cal, "coen", "c11082-2025", "2025-10-17", "Vientos fuertes", "210706", _sinpad="244373", Afectados=4,
                    ViviendasAfectadas=2, ImpactoReportado="si")]
    # Sin un código que valga, un incendio de tres semanas antes en Azángaro no es el del reporte.
    before = _row(T, cal, "sinpad", "269000", "2026-08-09", "Incendio forestal", "210201")
    stats = Counter()
    assert enlace.link([drought, fire, wind, before], reports, stats) == [reports[0]]  # sin fila suya, queda como propia
    for r in (drought, fire, before):
        assert (r["ImpactoReportado"], r["Corroboracion"], r["Descripción"]) == ("no", 0, "")
    assert (wind["Afectados"], wind["ViviendasAfectadas"], wind["Corroboracion"]) == (4, 2, 1)
    assert stats == {"coen: fila propia": 1, "coen: corrobora (lugar y fecha (su código SINPAD es de otra emergencia))": 1}


@pytest.mark.parametrize("why, report, joined", [
    ("mismo distrito, 97 días después", {}, True),
    ("la provincia que lo contiene", {"code": "0803"}, True),
    ("el título dice otro distrito y el cuadro de ubicación, el de la fila", {"code": "211201", "_lugares": ["211201", "080306"]}, True),
    ("otro distrito de la provincia", {"code": "080301"}, False),
    ("mismo distrito, otro peligro y otra fecha", {"danger": "Helada/Friaje"}, False),
    ("mismo distrito y tres días, con otro nombre del peligro", {"danger": "Vientos fuertes", "day": "2026-07-12"}, True),
    ("mismo distrito y cuatro días, otro peligro", {"danger": "Vientos fuertes", "day": "2026-07-13"}, False)])
def test_when_the_code_of_a_report_is_trusted(T, cal, why, report, joined):
    row = _row(T, cal, "sinpad", "266933", "2026-07-09", "Incendio forestal", "080306")
    c = _row(T, cal, "coen", "c1-2026", report.get("day", "2026-10-14"), report.get("danger", "Incendio forestal"),
             report.get("code", "080306"), _sinpad="266933", _lugares=report.get("_lugares"))
    assert (enlace.link([row], [c]) == []) is joined, why


@pytest.mark.parametrize("why, report, other, joined", [
    # Langui, octubre de 2026: el reporte 14292 (64 ha) trae el código de un incendio de julio, y hay una ficha de ese día.
    ("otro incendio, 97 días después", {}, "2026-10-14", "273230"),
    ("no hay otra ficha en su fecha", {}, "2026-10-20", "266933"),
    ("la fecha del reporte no es segura", {"_fecha_firme": False}, "2026-10-14", "266933"),
    ("el reporte se equivoca de año", {"day": "2025-07-09"}, "2025-07-09", "266933"),
    ("el mismo incendio, diez días después", {"day": "2026-07-19"}, "2026-07-19", "266933"),
    ("otro incendio, once días después", {"day": "2026-07-20"}, "2026-07-20", "273230"),
    ("otro incendio, 299 días después", {"day": "2027-05-04"}, "2027-05-04", "273230"),
    ("a los 300 días ya puede ser una errata del año", {"day": "2027-05-05"}, "2027-05-05", "266933"),
    ("unas lluvias sí duran meses", {"danger": "Lluvias intensas"}, "2026-10-14", "266933")])
def test_a_wildfire_of_months_later_is_another_one(T, cal, why, report, other, joined):
    danger = report.pop("danger", "Incendio forestal")
    rows = [_row(T, cal, "sinpad", sid, day, danger, "080306") for sid, day in (("266933", "2026-07-09"), ("273230", other))]
    c = _row(T, cal, "coen", "c14292-2026", report.pop("day", "2026-10-14"), danger, "080306", FechaTipo="evento",
             **{"_sinpad": "266933", "_fecha_firme": True, **report})
    assert enlace.link(rows, [c]) == [] and [r["IdFuente"] for r in rows if r["Corroboracion"]] == [joined], why


def test_the_code_of_an_earlier_fire_does_not_go_before_the_reports_of_its_own_days(T, cal):
    # Un incendio de octubre que solo está en dos reportes del COEN, y el segundo trae el código de uno de julio.
    july = _row(T, cal, "sinpad", "266933", "2026-07-09", "Incendio forestal", "080306")
    first, second = (_row(T, cal, "coen", sid, day, "Incendio forestal", "080306", FechaTipo="evento", _fecha_firme=True,
                          _sinpad=code, HectareasCultivo=ha, ImpactoReportado="si")
                     for sid, day, code, ha in (("c1-2026", "2026-10-12", None, 30), ("c2-2026", "2026-10-13", "266933", 200)))
    assert enlace.link([july], [first, second]) == [first] and (july["HectareasCultivo"], july["Corroboracion"]) == (None, 0)
    assert first["Corroboracion"] == 1


@pytest.mark.parametrize("day, number, sure", [("14/10/2026", "16-10-2026", True), ("6/10/2026", "16-10-2026", True), ("5/10/2026", "16-10-2026", False),
                                               ("17/10/2026", "16-10-2026", False), ("", "16-10-2026", False)])
def test_the_date_of_a_report_is_sure_if_its_first_report_came_out_within_ten_days(T, cal, day, number, sure):
    told = f"   Fecha y hora de la ocurrencia     Descripción\n   {day}     Se registró un incendio forestal en el distrito de Langui.\n"
    entry = {"url": f"https://portal.indeci.gob.pe/emergencias/reporte-complementario-n-14292-{number}-coen-indeci/",
             "texto": f"1. HECHOS:\n{told if day else ''}2. UBICACIÓN:\n", "titulo": "REPORTE COMPLEMENTARIO N.° 14292 – 16/10/2026 / "
             "COEN – INDECI / 15:40 HORAS (Reporte N.º 1) INCENDIO FORESTAL EN EL DISTRITO DE LANGUI – CUSCO"}
    (r,) = C.coen({"entradas": [entry]}, T, cal)
    assert r["_fecha_firme"] is sure


def _located_report(T, cal, title: str, *places: str, sinpad: str, table: str = "") -> list[dict]:
    """Los registros de un reporte del COEN con su cuadro de ubicación («CUSCO     URUBAMBA     MACHUPICHU») y su código."""
    rows = "\n".join(f"   {place}     {sinpad}" for place in places)
    text = (f"2. UBICACIÓN:\n\n   DEPARTAMENTO     PROVINCIA     DISTRITO     SINPAD\n{rows}\n\nDistribución: A los tres niveles\n"
            f"3. EVALUACIÓN DE DAÑOS:\n 3.1 Reporte de daños\n{table}\n 3.2 Información contextual\n")
    title = f"REPORTE COMPLEMENTARIO N.º 5989 – 23/4/2026 / COEN-INDECI / 22:40 HORAS (Reporte N.º 1) LLUVIAS INTENSAS EN {title}"
    return list(C.coen({"entradas": [{"url": "https://portal.indeci.gob.pe/emergencias/1/", "titulo": title, "texto": text}]}, T, cal))


@pytest.mark.parametrize("title, code", [
    ("BAÑOS DEL INCA – CAJAMARCA", "060108"), ("CAJA ESPÍRITU – HUANCAVELICA", "090204"), ("ASCENCIÓN – HUANCAVELICA", "090118"),
    ("KICHKI – HUÁNUCO", "100106"), ("SAN MARTIN DE ALAO – SAN MARTÍN", "220303"), ("VON HUMBOLDT – UCAYALI", "250305"),
    ("CAJA DE ESPÍRITU – HUANCAVELICA", "090204"), ("FUNDICIÓN DE TINYAHUARCO – PASCO", "190111"),
    ("TOMAYQUICHUA – HUÁNUCO", "100208"), ("AMARILLIS – HUÁNUCO", "100102"), ("SAN AGUSTÍN DE CAJAS – JUNÍN", "120129"),
    ("QUILCAPUNCO – PUNO", "211004"), ("SAN FRANCISCO DE YARUSYACÁN – PASCO", "190108"),
    ("LA BANDA DEL SHILCAYO – SAN MARTÍN", "220909"), ("TINTAY PUNCO – HUANCAVELICA", "090718"),
    ("PAMPAS DEL HOSPITAL – TUMBES", "240104"), ("PINTO DE RECODO – SAN MARTÍN", "220506"),
    ("SAN ANTONIO DE CUMBAZA – SAN MARTÍN", "220912"), ("SAN LUIS DE LA LUCMA – CAJAMARCA", "060610"),
    # Pampas (Áncash) puede ser el de Pallasca o el de Huaraz: queda en el departamento.
    ("PAMPAS – ÁNCASH", "02")])
def test_a_misspelled_district_goes_to_its_place_if_there_is_only_one(T, cal, title, code):
    assert [r["Ubigeo"] for r in _located_report(T, cal, f"EL DISTRITO DE {title}", sinpad="1")] == [code]


def test_the_location_table_says_where_the_code_of_a_report_is_valid(T, cal):
    # Reporte 5989: el listado dice «INKAWASI» y su cuadro, «MACHUPICHU». Su código es el de la fila de Machupicchu.
    row = lambda sid, code: _row(T, cal, "sinpad", sid, "2026-04-23", "Lluvias intensas", code)  # noqa: E731
    reports = _located_report(T, cal, "EL DISTRITO DE INKAWASI – CUSCO", "CUSCO     URUBAMBA     MACHUPICHU", sinpad="263000")
    assert reports[0]["Ubigeo"] == "080911" and enlace.link([row("263000", "081304")], reports) == []
    # Longar, en Amazonas: si el cuadro solo se reconoce hasta la provincia, no vale para otro distrito de ella.
    reports = _located_report(T, cal, "EL DISTRITO DE LONGAR – AMAZONAS", "AMAZONAS     RODRÍGUEZ DE MENDOZA     LOMGARR", sinpad="74729")
    assert reports[0]["Distrito"] == "Longar" and reports[0]["_lugares"] == [reports[0]["Ubigeo"]]


def test_the_code_of_a_report_of_two_districts_does_not_give_one_the_damages_of_the_other(T, cal):
    # «EN LOS DISTRITOS DE YAULI Y PAUCARÁ», con el código de Yauli: las viviendas de Paucará iban a la fila de Yauli.
    table = ("                       VIDA Y SALUD      VIVIENDA\n  UBICACIÓN            PERSONAS          VIVIENDAS\n"
             "                       AFECTADAS         AFECTADAS\n DPTO. HUANCAVELICA\n PROV. HUANCAVELICA\n  DIST. YAULI               12\n"
             " PROV. ACOBAMBA\n  DIST. PAUCARÁ                               9\n")
    reports = _located_report(T, cal, "LOS DISTRITOS DE YAULI Y PAUCARÁ – HUANCAVELICA", "HUANCAVELICA     HUANCAVELICA     YAULI",
                              "HUANCAVELICA     ACOBAMBA     PAUCARÁ", sinpad="263000", table=table)
    row = _row(T, cal, "sinpad", "263000", "2026-04-23", "Lluvias intensas", "090117")
    (other,) = enlace.link([row], reports)
    assert (row["Distrito"], row["Afectados"], row["ViviendasAfectadas"]) == ("Yauli", 12, None)
    assert (other["Distrito"], other["Afectados"], other["ViviendasAfectadas"]) == ("Paucara", None, 9)


def test_a_district_with_the_same_name_in_the_department_is_the_same_place(T, cal):
    # Huallanca (Bolognesi) y Huallanca (Huaylas): dos reportes de la emergencia 260746 dicen una provincia cada uno.
    row = _row(T, cal, "sinpad", "260746", "2026-03-25", "Lluvias intensas", "020508")
    c = _row(T, cal, "coen", "c5910-2026", "2026-03-25", "Lluvias intensas", "021202", _sinpad="260746")
    assert row["Distrito"] == c["Distrito"] and enlace.link([row], [c]) == []
    # Pampas (Áncash) y Pampas (Huancavelica) no lo son.
    row = _row(T, cal, "sinpad", "265096", "2025-05-14", "Lluvias intensas", "090701")
    c = _row(T, cal, "coen", "c5817-2025", "2025-05-14", "Lluvias intensas", "021509", _sinpad="265096")
    assert row["Distrito"] == c["Distrito"] and enlace.link([row], [c]) == [c]


def test_a_report_that_names_an_unknown_district_does_not_join_another_of_its_province(T, cal):
    # Reporte de San Francisco de Mosca (Ambo): sus tres viviendas destruidas iban a la fila de Cayna, otro distrito de Ambo.
    text = ("2. UBICACIÓN:\n\n   DEPARTAMENTO     PROVINCIA     DISTRITO     COMUNIDAD\n"
            "   HUÁNUCO     AMBO     {}     ACOCHAN\n\nDistribución: A los tres niveles\n")
    title = "REPORTE COMPLEMENTARIO N.° 4600 – 28/3/2025 / COEN – INDECI / 23:44 HORAS (Reporte N.º 2) LLUVIAS INTENSAS EN {} – HUÁNUCO"
    read = lambda where, dist: next(C.coen({"entradas": [{"url": "https://portal.indeci.gob.pe/emergencias/1/",  # noqa: E731
                                                          "titulo": title.format(where), "texto": text.format(dist)}]}, T, cal))
    cayna = lambda: _row(T, cal, "sinpad", "230204", "2025-03-28", "Lluvias intensas", "100203")  # noqa: E731
    assert read("EL DISTRITO DE SAN FRANCISCO DE MOSCA", "SAN FRANCISCO DE MOSCA")["Ubigeo"] == "100206"
    unknown = read("EL DISTRITO DE VILLA INEXISTENTE", "VILLA INEXISTENTE")
    assert unknown["Ubigeo"] == "1002" and enlace.link([cayna()], [unknown]) == [unknown]
    # Con el código del SINPAD de esa fila, o si el reporte es de toda la provincia, sí se unen.
    coded, whole = read("EL DISTRITO DE VILLA INEXISTENTE", "VILLA INEXISTENTE"), read("LA PROVINCIA DE AMBO", "CAYNA")
    coded["_sinpad"] = "230204"
    assert enlace.link([cayna()], [coded]) == [] and enlace.link([cayna()], [whole]) == []


@pytest.mark.parametrize("title, place, told, code", [
    # El listado del portal nombra otro distrito, uno de otro departamento o ninguno que exista: el PDF dice el lugar.
    ("CARAZ – ÁNCASH", "ÁNCASH     MARISCAL LUZURIAGA     PISCOBAMBA", "distrito de Piscobamba, provincia de Mariscal Luzuriaga", "021301"),
    ("CHUQUIBAMBILLA – CUSCO", "APURÍMAC     GRAU     CHUQUIBAMBILLA", "distrito de Chuquibambilla, provincia de Grau", "030701"),
    ("CAYALLUC – CAJAMARCA", "CAJAMARCA     CUTERVO     CALLAYUC", "distrito de Callayuc, provincia de Cutervo", "060602"),
    ("RECUAY – ÁNCASH", "ÁNCASH     YUNGAY     YUNGAY", "sector Loma, distrito y provincia de Yungay", "022001"),
    # Si solo el cuadro dice otro distrito, el equivocado es el cuadro: el relato repite el del título.
    ("MACHUPICCHU – CUSCO", "CUSCO     URUBAMBA     CHINCHERO", "distrito de Machupicchu, provincia de Urubamba", "081304"),
    # Un distrito que solo nombra el relato no es el del reporte.
    ("PUNO – PUNO", "PUNO     PUNO     PUNO", "la vía que va del distrito de Acora al distrito de Puno", "210101"),
    # Si el título es de una provincia, el distrito del PDF es solo uno de los suyos.
    ("PROVINCIA DE AMBO – HUÁNUCO", "HUÁNUCO     AMBO     CAYNA", "distrito de Cayna, provincia de Ambo", "1002")])
def test_the_report_itself_corrects_the_place_of_its_title(T, cal, title, place, told, code):
    text = (f"1. HECHOS:\n   Fecha y hora de la ocurrencia     Descripción\n   4/9/2025     Se registró un incendio forestal en el {told}.\n"
            f"2. UBICACIÓN:\n\n   DEPARTAMENTO     PROVINCIA     DISTRITO\n   {place}\n\nDistribución: A los tres niveles\n")
    where = f"LA {title}" if title.startswith("PROVINCIA") else f"EL DISTRITO DE {title}"
    entry = {"url": "https://portal.indeci.gob.pe/emergencias/1/", "texto": text, "titulo":
             f"REPORTE COMPLEMENTARIO N.° 9251 – 5/9/2025 / COEN – INDECI / 13:40 HORAS (Reporte N.º 1) INCENDIO FORESTAL EN {where}"}
    rows = list(C.coen({"entradas": [entry]}, T, cal))
    assert [(r["Ubigeo"], r["_sin_distrito"]) for r in rows] == [(code, False)]


def test_the_code_of_the_location_table_goes_before_any_other_in_the_text():
    # Reporte 6369 (Locroja): su código es el 235023; más adelante nombra otra emergencia, y sus daños iban a esa fila.
    table = ("2. UBICACIÓN:\n\n   DEPARTAMENTO     PROVINCIA     DISTRITO     COMUNIDAD     SINPAD\n"
             "   HUANCAVELICA     CHURCAMPA     LOCROJA      MARCAYLLO     235023\n\nDistribución: A los tres niveles\n")
    later = "\n4. ACCIONES:\n Se registró la emergencia SINPAD N.° 237576\n"
    assert C.coen_pdf(table + later)["sinpad"] == "235023"
    assert C.coen_pdf(table.replace("235023", "") + later)["sinpad"] == "237576"


def test_a_wildfire_is_only_the_same_event_as_another_wildfire(T, cal):
    # Estique (Tacna), agosto de 2026: las 3 ha de un incendio salían en la fila de la helada de esos días.
    cold = _row(T, cal, "sinpad", "269183", "2026-08-17", "Helada/Friaje", "230404")
    fire = _row(T, cal, "coen", "c11085-2026", "2026-08-16", "Incendio forestal", "230404", HectareasCultivo=3,
                ImpactoReportado="si")
    assert enlace.link([cold], [fire]) == [fire] and cold["HectareasCultivo"] is None
    assert enlace.compatible("Incendio forestal", "Incendio forestal") and enlace.compatible("Helada/Friaje", "Sequias")
    # Para la prevención, una declaratoria por sequía sí cuenta para un incendio de los meses que siguen.
    p = enlace.prevention([_row(T, cal, "sinpad", "1", "2024-09-10", "Incendio forestal", "230404")],
                          [{"fecha": "2024-06-01", "numero": "060-2024-PCM", "tipo": "inminente", "peligro": "Sequias",
                            "grupo": "climatologico", "ubigeos": ["23"]}], [], [], districts={"230404": 1.0})
    d = dict(zip(p["columnas"], p["distritos"]["230404"]))
    y = dict(zip(p["columnasAnual"], next(row for row in p["anual"] if row[0] == 2024)))
    assert (d["eventosTrasInminente"], y["eventosConAvisoAzar"]) == (1, 1)


def test_a_row_says_that_the_table_of_its_report_was_not_read(T, cal):
    unread = {"ImpactoReportado": "sin leer", "_nota": E.UNREAD_NOTE}
    r = _coen_rows(T, cal, unread, unread)
    assert r["ImpactoReportado"] == "sin leer" and r["Descripción"].count(E.UNREAD_NOTE) == 1
    # Si otro reporte sí se leyó, valen sus cifras; con cifras, un cuadro sin leer no las borra.
    r = _coen_rows(T, cal, unread, {"Heridos": 30, "_nota": E.ILLNESS_NOTE})
    assert (r["ImpactoReportado"], r["Heridos"]) == ("si", 30) and "heridos 30. El reporte habla de inf" in r["Descripción"]
    r = _coen_rows(T, cal, {"Heridos": 30}, unread)
    assert (r["ImpactoReportado"], r["Heridos"]) == ("si", 30)


def test_a_row_without_figures_says_first_that_its_table_was_not_read(T, cal):
    unread = {"ImpactoReportado": "sin leer", "_nota": E.UNREAD_NOTE}
    # Con todas las fuentes unidas: lo dice al comienzo (la tabla corta la descripción) y, si hay cifras de otra, al final y
    # de otra manera: «sus cifras no están en esta fila» se contradiría con las que sí están.
    told = "Emergencia por incendios forestales registrada en el SINPAD."
    alone, other = (_coen_rows(T, cal, unread, row={"Descripción": told}) for _ in range(2))
    other.update(ImpactoReportado="si", Damnificados=550)
    assert alone["Descripción"] == f"{told} {E.UNREAD_NOTE}"
    for _ in range(2):
        enlace.settle_unread([alone, other])
        assert (alone["Descripción"], other["Descripción"]) == (
            f"{E.UNREAD_NOTE} {told}", f"{told} {E.UNREAD_TOO}")


def test_a_report_that_marks_damages_without_counting_them_is_not_an_unread_one(T, cal):
    # Un reporte leído y sin cifras no es un reporte sin leer; si marca daños sin decir cuántos, la fila lo dice una vez.
    form = {"ImpactoReportado": "no", "_nota": E.MARKED_NOTE}
    r = _coen_rows(T, cal, form, form)
    assert (r["ImpactoReportado"], r["Descripción"]) == ("no", E.MARKED_NOTE)


def test_people_ill_with_the_cold_are_not_presented_as_wounded(T, cal):
    text = (HF / "coen-helada-yauli-2026.txt").read_text(encoding="utf-8")
    url, title = YAULI_URL, YAULI_TITLE
    (r,) = C.coen({"entradas": [{"url": url, "titulo": title, "texto": text}]}, T, cal)
    assert r["Afectados"] == 190 and r["Descripción"].endswith(E.ILLNESS_NOTE)
    # La nota es del lector: no va entre las comillas de lo que dice el COEN.
    target = _row(T, cal, "sinpad", "266584", r["Date"], r["DangerType"], r["Ubigeo"])
    assert enlace.link([target], [r]) == [] and E.ILLNESS_NOTE in target["Descripción"]
    assert "El reporte habla" not in target["Descripción"].split("Según el COEN: «")[1]
    other = text.replace("IRAS", "    ").replace("respiratoria", "            ")
    (r,) = C.coen({"entradas": [{"url": url, "titulo": title, "texto": other}]}, T, cal)
    assert r["Afectados"] == 190 and "IRAS" not in r["Descripción"]


def test_the_note_about_illness_goes_only_where_the_figures_go(T, cal):
    # Un reporte de dos distritos: el que no está en el cuadro no lleva la nota sobre las cifras del otro.
    text = (HF / "coen-helada-yauli-2026.txt").read_text(encoding="utf-8")
    both = YAULI_TITLE.replace("EN EL DISTRITO DE YAULI", "EN LOS DISTRITOS DE YAULI Y PAUCARÁ")
    a, b = C.coen({"entradas": [{"url": YAULI_URL, "titulo": both, "texto": text}]}, T, cal)
    assert (a["Afectados"], b["Afectados"]) == (190, None) and E.ILLNESS_NOTE in a["Descripción"]
    assert E.ILLNESS_NOTE not in b["Descripción"]


def test_link_joins_reprints_of_an_old_cable(T, cal):
    records = [_row(T, cal, "curado", "egu1891-paita", "1891-01-01", "Lluvias intensas", "200501", precision="anio"),
               _row(T, cal, "sinpad", "x", "1891-03-10", "Granizada", "1301")]
    h = lambda sid, day, danger, code: _row(T, cal, "hemeroteca", sid, day, danger, code,  # noqa: E731
                                            FechaTipo="publicacion")
    cands = [h("a", "1891-03-20", "Inundacion", "200501"),  # la fila del año de Eguiguren
             h("b", "1925-03-23", "Lluvias intensas", "1301"),
             h("c", "1925-04-30", "Huayco/Alud", "1301"),  # 38 días después: el mismo cable en un semanario
             h("d", "1925-06-01", "Lluvias intensas", "1301"),  # 70 días: otro evento
             h("e", "1878-06-24", "Inundacion", "14"),
             h("f", "1878-07-10", "Lluvias intensas", "1401")]  # una provincia de ese departamento
    stats = Counter()
    added = enlace.link(records, cands, stats)
    assert [r["Id"] for r in added] == ["hemeroteca-b", "hemeroteca-d", "hemeroteca-e", "hemeroteca-f"]
    assert records[0]["OrigenesCorroboran"] == "hemeroteca" and added[0]["Corroboracion"] == 1
    assert stats == {"hemeroteca: corrobora (lugar y año)": 1, "hemeroteca: corrobora (lugar y fecha)": 1,
                     "hemeroteca: fila propia": 4}
    # La página del departamento corrobora la de su provincia que vino después, no al revés.
    late = h("g", "1878-07-20", "Inundacion", "14")
    assert enlace.link(records + added, [late], Counter()) == [] and added[3]["Corroboracion"] == 1


def test_prevention_indicators(T, cal):
    records = [_row(T, cal, "sinpad", "1", "2023-03-15", "Huayco/Alud", "200104"),
               _row(T, cal, "sinpad", "2", "2024-07-01", "Inundacion", "200105"),
               _row(T, cal, "prensa", "3", "2023-03-16", "Huayco/Alud", "200104", FechaTipo="publicacion")]
    decrees = [{"fecha": "2023-03-01", "numero": "029-2023-PCM", "tipo": "inminente", "peligro": "Lluvias intensas",
                "grupo": "hidrometeorologico", "ubigeos": ["20"]}]
    evals = [{"anio": 2010, "titulo": "Informe", "url": "", "institucion": "INGEMMET", "ubigeos": ["200104"],
              "grupo": "geologico-hidro"},
             {"anio": 2003, "titulo": "Inventario", "url": "", "institucion": "INGEMMET", "ubigeos": ["200105"],
              "grupo": "hidrometeorologico", "tipo": "inventario", "puntos": 3}]
    appeals = [{"fecha": "2023-03-20", "clima": True}, {"fecha": "2023-05-01", "clima": False}]
    p = enlace.prevention(records, decrees, evals, appeals)
    d = {code: dict(zip(p["columnas"], v)) for code, v in p["distritos"].items()}
    assert "20" not in d  # la declaratoria del departamento cuenta en cada distrito
    a, b = d["200104"], d["200105"]
    assert (a["decretosInminente"], a["evaluaciones"], a["primeraEvaluacion"], a["eventos"]) == (1, 1, 2010, 1)
    assert (a["eventosTrasEvaluacion"], a["eventosTrasInminente"], a["eventosConAviso"]) == (1, 1, 1)
    assert (b["puntosInventario"], b["inventarioDesde"], b["eventosTrasInventario"], b["eventosTrasInminente"]) == (3, 2003, 1, 0)
    y = {row[0]: dict(zip(p["columnasAnual"], row)) for row in p["anual"]}
    assert (y[2023]["decretosInminente"], y[2023]["llamamientosClima"], y[2023]["eventos"]) == (1, 1, 1)
    assert y[2003]["puntosInventario"] == 3 and y[2010]["evaluaciones"] == 1
    # Con todos los distritos, uno sin eventos ni informes tiene su fila con la declaratoria de su departamento.
    p = enlace.prevention(records, decrees, evals, appeals, districts={"200104": 1.0, "200105": 1.0, "200106": 1.0})
    d = {code: dict(zip(p["columnas"], v)) for code, v in p["distritos"].items()}
    assert set(d) == {"200104", "200105", "200106"}
    assert (d["200106"]["decretosInminente"], d["200106"]["eventos"], d["200106"]["primeraEvaluacion"]) == (1, 0, 0)
