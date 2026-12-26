"""Preservar las unidades de las tablas COEN; el reporte 10456, página 2, puso 5000 m de
tubería destruida en la columna de infraestructura de riego, no en la de vivienda.
La tabla sintética reproduce las columnas del informe con otros valores para que
cada asignación incorrecta sea detectable de manera independiente.
https://portal.indeci.gob.pe/wp-content/uploads/2026/08/REPORTE-COMPLEMENTARIO-N.%C2%BA-10456-13AGO2026-INCENDIO-FORESTAL-EN-EL-DISTRITO-DE-SAN-LUIS-%C3%81NCASH-3.pdf
"""

from enso.historico import cosecha as C


def test_irrigation_and_livestock_are_not_housing_or_people():
    table = """                                      VIDA Y SALUD   DAÑOS                               DAÑOS A SECTORES DIVERSOS
                                        (PERSONA)  VIVIENDA      INFRAESTRUCTURA       PRODUCCIÓN PECUARIA           PRODUCCIÓN        COBERTURA
                                                                    DE RIEGO                                          AGRÍCOLA          NATURAL
                                        AFECTADA   AFECTADA     TUBERÍA DESTRUIDA   GANADERIA        GANADERIA         CULTIVO         DESTRUIDA
                                                                       (m)          AFECTADA          PERDIDA         AFECTADO           (ha)
                                                                                                                          (ha)
    DIST. PRUEBA                           12          3              4321              7                2                4                6
"""
    assert C.coen_damages(table) == {"total": {"Afectados": 12, "ViviendasAfectadas": 3, "HectareasCultivo": 10},
                                     "prueba": {"Afectados": 12, "ViviendasAfectadas": 3, "HectareasCultivo": 10}}


def test_cattle_deaths_are_not_human_deaths_but_real_human_deaths_are_counted():
    table = """                                      VIDA Y SALUD               PRODUCCIÓN PECUARIA
                                        (PERSONA)                   GANADERÍA
                                        FALLECIDA                   FALLECIDA
    DIST. PRUEBA                           1                            23
"""
    assert C.coen_damages(table) == {"total": {"Fallecidos": 1}, "prueba": {"Fallecidos": 1}}


def test_unlabelled_crop_unit_is_not_published_as_hectares():
    table = """            VIDA Y SALUD       PRODUCCIÓN AGRÍCOLA
                 (PERSONA)
                 AFECTADA          CULTIVO AFECTADO
    DIST. PRUEBA      12                 4
"""
    result = C._read_damage_table(table)
    assert result["danos"]["total"] == {"Afectados": 12}
    assert result["sin_unidad"] is True

def test_unread_table_is_explicit_in_the_candidate_description():
    description = C._coen_description({"descripcion": "x" * 600, "sin_leer": "cuadro ambiguo"}, "fallback")
    assert len(description) <= 600
    assert description.endswith("no se le atribuyen cifras.")
    assert C._coen_description({}, "fallback") == "fallback"
