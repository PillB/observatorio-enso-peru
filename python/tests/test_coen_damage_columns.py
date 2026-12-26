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


def test_unknown_column_does_not_inherit_from_housing_when_leaf_is_irrigation():
    assert C._damage_column("vivienda", "TUBERÍA DESTRUIDA (m)") is None
    assert C._damage_column("vivienda", "COLAPSADA") == ("ViviendasDestruidas", 1)
    assert C._damage_column("persona", "FALLECIDA") == ("Fallecidos", 1)
    assert C._damage_column("agricultura", "COBERTURA NATURAL DESTRUIDA (ha)") == ("HectareasCultivo", 1)

def test_agropecuary_crop_and_road_meters_keep_their_own_units():
    assert C._damage_column("agricultura", "PRODUCCIÓN AGROPECUARIA CULTIVO AFECTADO (ha)") == ("HectareasCultivo", 1)
    assert C._damage_column("transporte", "VÍAS AFECTADAS (m)") == ("KmVias", 0.001)
