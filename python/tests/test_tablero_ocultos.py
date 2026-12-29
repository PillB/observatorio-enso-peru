"""Un número oculto no se puede sacar restando. Las pruebas hacen lo que haría quien resta: buscar todos los valores que cuadran con el
total del país, sin usar la cuenta del código."""

from __future__ import annotations

import random
from itertools import product

import pytest

from enso.tablero import ext_ocultos, ext_serie
from enso.tablero.ext_base import desde_iso

AHORA = desde_iso("2026-12-29T17:00:00Z")


def con_pais(deps: dict) -> dict:
    return {**deps, "PE": sum(deps.values())}


def rangos(valores: dict, salida: dict) -> list[tuple[str, range]]:
    """Lo que sabe quien resta de cada oculto: de 1 a 4 o, si no, de 5 al más bajo a la vista."""
    ocultos = [c for c, n in salida.items() if n is None]
    techo = min(n for c, n in salida.items() if c != "PE" and n is not None and n >= 5)
    return [(c, range(1, 5) if valores[c] < 5 else range(5, techo + 1)) for c in ocultos]


def posibles(valores: dict, salida: dict) -> dict[str, set[int]]:
    """Departamento con 1 a 4 → los valores que cuadran con lo que quedó a la vista."""
    suyos = rangos(valores, salida)
    resto = 2 * salida["PE"] - sum(filter(None, salida.values()))
    cuadran = [p for p in product(*(r for _, r in suyos)) if sum(p) == resto]
    return {c: {p[k] for p in cuadran} for k, (c, _) in enumerate(suyos) if valores[c] < 5}


@pytest.mark.parametrize("deps, ocultos", [
    ({"08": 4, "05": 12, "20": 369}, {"08", "05"}),           # uno solo: era el total menos los demás
    ({"08": 1, "05": 5, "06": 9, "20": 40}, {"08", "05", "06"}),  # con uno más, 1 + 5 = 6 se sabría igual
    ({"08": 1, "05": 1, "06": 9, "20": 40}, {"08", "05", "06"}),  # dos que suman 2 son 1 y 1
    ({"08": 2, "05": 3, "06": 9, "20": 40}, {"08", "05"}),    # dos que suman 5 pueden ser cuatro parejas
    ({"08": 0, "05": 12, "20": 40}, set()),                   # sin ninguno de 1 a 4, nada se oculta
])
def test_se_oculta_lo_justo(deps, ocultos):
    salida = ext_ocultos.tapa(con_pais(deps))
    assert {c for c, n in salida.items() if n is None} == ocultos and salida["PE"] == sum(deps.values())


def test_restando_siempre_quedan_dos_valores_o_mas():
    azar, vistos = random.Random(29), 0
    for _ in range(150):
        deps = {f"{c:02}": azar.choice([0, 0, 1, 2, 3, 4, 5, 6, 8, 12, 15]) for c in range(1, 8)}
        valores = {**con_pais({**deps, "24": 60, "25": 90})}
        quedan = posibles(valores, ext_ocultos.tapa(valores))
        vistos += len(quedan)
        assert all(len(v) > 1 for v in quedan.values()), (valores, quedan)
    assert vistos > 250


def fila(id_, valor, motivo=None, **mas):
    return {"id": id_, "dimension": "salud", "nombre": "x", "unidad": "camas", "fuente": "f", "ambito": {"codigo": id_.rpartition(":")[2]}, "valor": valor,
            "denominador": None, "nivel": None, "datosHasta": "2026-12-28T12:00:00Z", "estado": "vigente" if motivo is None else "sin_dato",
            "motivo": motivo, "anterior": None, "enlace": None, **mas}


POCAS = "Menos de 5 personas: no se da el número"


def _nulos(filas):
    return {i["id"] for i in ext_ocultos.protege(filas) if i["valor"] is None}


def test_las_filas_ocultan_al_siguiente_y_no_dicen_que_sea_de_menos_de_5():
    filas = [fila("camas-dengue-ocupadas:PE", 385), fila("camas-dengue-ocupadas:08", None, POCAS),
             fila("camas-dengue-ocupadas:05", 12, denominador=30, anterior={"valor": 11, "datosHasta": "x"}), fila("camas-dengue-ocupadas:20", 369)]
    salen = {i["id"]: i for i in ext_ocultos.protege(filas)}
    suya = salen["camas-dengue-ocupadas:05"]
    assert (suya["valor"], suya["denominador"], suya["anterior"], suya["estado"]) == (None, None, None, "sin_dato")
    assert not suya["motivo"].startswith("Menos de 5") and salen["camas-dengue-ocupadas:20"]["valor"] == 369


def test_la_lista_de_hospitales_no_deja_saberlo_por_otro_lado():
    """Los hospitales del que se oculta suman 12 de 12: de 13 quedaría 1. Se oculta otro más."""
    filas = [fila("camas-dengue-ocupadas:PE", 402), fila("camas-dengue-ocupadas:08", None, POCAS), fila("camas-dengue-ocupadas:05", 12),
             fila("camas-dengue-ocupadas:06", 20), fila("camas-dengue-ocupadas:20", 369)]
    assert _nulos(filas) == {"camas-dengue-ocupadas:08", "camas-dengue-ocupadas:05"}
    assert _nulos([*filas, fila("camas-dengue-hospital:050101:00001234", 12)]) == {f"camas-dengue-ocupadas:{c}" for c in ("08", "05", "06")}


def test_si_los_departamentos_no_suman_el_pais_no_se_oculta_nada_mas():
    filas = [fila("dengue-pico:PE", 100), fila("dengue-pico:03", None, POCAS), fila("dengue-pico:20", 5000)]
    assert _nulos(filas) == {"dengue-pico:03"}


def test_la_historia_por_semana_oculta_igual_que_la_fila():
    casos = {"08": [9, 4], "05": [12, 12], "20": [300, 369]}
    estado = {"cdc-diaria-dengue": {"corte": "2026-12-28", "tablas": {"casos": casos, "hospital": casos, "muertes": casos}}}
    semanas = ext_serie.anota(estado, [], AHORA)["semanas"]
    assert [list(semanas[f"dengue-se:{c}"].values()) for c in ("08", "05", "20", "PE")] == [[9, None], [12, None], [300, 369], [321, 385]]
    assert "dengue-muertes:08" not in semanas
