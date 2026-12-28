"""Preservar las unidades de las tablas COEN; el reporte 10456, página 2, puso 5000 m de
tubería destruida en la columna de infraestructura de riego, no en la de vivienda.
La tabla sintética reproduce las columnas del informe con otros valores para que
cada asignación incorrecta sea detectable de manera independiente.
https://portal.indeci.gob.pe/wp-content/uploads/2026/08/REPORTE-COMPLEMENTARIO-N.%C2%BA-10456-13AGO2026-INCENDIO-FORESTAL-EN-EL-DISTRITO-DE-SAN-LUIS-%C3%81NCASH-3.pdf
"""

from enso.historico import coen_cuadro as Q, cosecha as C, esquema as E


def test_irrigation_and_livestock_are_not_housing_or_people():
    table = """                                      VIDA Y SALUD   DAÑOS                               DAÑOS A SECTORES DIVERSOS
                                        (PERSONA)  VIVIENDA      INFRAESTRUCTURA       PRODUCCIÓN PECUARIA           PRODUCCIÓN        COBERTURA
                                                                    DE RIEGO                                          AGRÍCOLA          NATURAL
                                        AFECTADA   AFECTADA     TUBERÍA DESTRUIDA   GANADERIA        GANADERIA         CULTIVO         DESTRUIDA
                                                                       (m)          AFECTADA          PERDIDA         AFECTADO           (ha)
                                                                                                                          (ha)
    DIST. PRUEBA                           12          3              4321              7                2                4                6
"""
    assert Q.read(table) == {"total": {"Afectados": 12, "ViviendasAfectadas": 3, "HectareasCultivo": 10},
                                     "prueba": {"Afectados": 12, "ViviendasAfectadas": 3, "HectareasCultivo": 10}}


def test_cattle_deaths_are_not_human_deaths_but_real_human_deaths_are_counted():
    table = """                                      VIDA Y SALUD               PRODUCCIÓN PECUARIA
                                        (PERSONA)                   GANADERÍA
                                        FALLECIDA                   FALLECIDA
    DIST. PRUEBA                           1                            23
"""
    assert Q.read(table) == {"total": {"Fallecidos": 1}, "prueba": {"Fallecidos": 1}}


def test_unlabelled_crop_unit_is_not_published_as_hectares():
    table = """            VIDA Y SALUD       PRODUCCIÓN AGRÍCOLA
                 (PERSONA)
                 AFECTADA          CULTIVO AFECTADO
    DIST. PRUEBA      12                 4
"""
    pdf = C.coen_pdf(f"3.1 Reporte de daños\n{table}")
    assert pdf["danos"]["total"] == {"Afectados": 12}
    assert pdf["nota"] == E.NO_UNIT_NOTE


def test_unread_table_is_explicit_in_the_description_of_the_record():
    # Con un relato larguísimo la nota tampoco se corta.
    for told in ("", "x" * 700):
        rec = C._from_report({"Descripción": told[:600], "ImpactoReportado": "si"}, {"sin_leer": "cuadro ambiguo", "nota": E.UNREAD_NOTE})
        assert rec["Descripción"].endswith(E.UNREAD_NOTE) and rec["ImpactoReportado"] == E.UNREAD
    calm = C._from_report({"Descripción": "Llovió.", "ImpactoReportado": "no"}, {"danos": {}, "nota": ""})
    assert calm["Descripción"] == "Llovió." and calm["ImpactoReportado"] == "no"
