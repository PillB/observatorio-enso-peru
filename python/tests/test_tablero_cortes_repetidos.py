"""Un corte que la empresa anotó dos veces cuenta una; dos cortes distintos siguen siendo dos.

Las filas son del registro de la SUNASS, leído el 29 de diciembre de 2026: (código, estado, empresa, inicio, retorno, motivo).
"""

from __future__ import annotations

import csv
import io
import re

import pytest
from enso.tablero import ext_sunass
from enso.tablero import ext_sunass_detalle as detalle
from tests.test_tablero_cortes_detalle import AGUA, CON_TABLA, CUERPO, _lee
from tests.test_tablero_externo_servicios import AHORA
from tests.test_tablero_reciente import _ctx

COLECTORES, LIMPIEZA = "PROBLEMAS EN COLECTORES", "LIMPIEZA Y DESINFECCIÓN DE RESERVORIO/CISTERNA"
REGISTRO = [
    ("079644", "incompleto", "SEDAPAL", "25/12/26 13:45", "27/12/26 15:30", COLECTORES),
    ("079645", "completo", "SEDAPAL", "27/12/26 13:45", "27/12/26 15:30", COLECTORES),
    ("079332", "incompleto", "EPS EMAPAT", "17/12/26 16:30", "18/12/26 18:00", "ROTURA DE TUBERÍA POR TERCERO"),
    ("079333", "completo", "EPS EMAPAT", "18/12/26 16:30", "18/12/26 18:00", "ROTURA DE TUBERÍA POR TERCERO"),
    # La Molina en dos registros, los dos completos y con otro inicio.
    ("078197", "completo", "SEDAPAL", "07/12/26 11:00", "07/12/26 23:00", LIMPIEZA),
    ("078198", "completo", "SEDAPAL", "07/12/26 14:00", "07/12/26 23:00", LIMPIEZA),
    # Dos reservorios distintos, La Ensenada y Tiwinza, el mismo día y a la misma hora: los dos completos.
    ("078475", "completo", "SEDAPAL", "08/12/26 12:00", "08/12/26 20:00", LIMPIEZA),
    ("078476", "completo", "SEDAPAL", "08/12/26 12:00", "08/12/26 20:00", LIMPIEZA)]


def _quedan(filas=REGISTRO) -> list[str]:
    cortes = {k: {"estado": e, "igual": (empresa, fin, motivo)} for k, e, empresa, _, fin, motivo in filas}
    fuera = detalle.repetidos(cortes, "estado", lambda c: c["igual"])
    return [k for k in cortes if k not in fuera]


def test_de_dos_registros_del_mismo_corte_queda_el_completo():
    assert _quedan() == ["079645", "079333", "078197", "078198", "078475", "078476"]


@pytest.mark.parametrize("cambia", [
    {0: "079624"}, {0: "079612"}, {0: "079646"}, {1: "completo"}, {2: "OTRA EPS"}, {4: "27/12/26 18:00"}, {5: "ROTURA DE TUBERÍA"}],
    ids=["21-codigos-antes", "33-codigos-antes", "despues", "completo", "otra-empresa", "otro-retorno", "otro-motivo"])
def test_si_algo_no_coincide_se_cuentan_los_dos(cambia):
    otro = tuple(cambia.get(i, v) for i, v in enumerate(REGISTRO[0]))
    assert _quedan([otro, REGISTRO[1]]) == [otro[0], "079645"]


def _duplica(pagina: str, codigo: str, nuevo: str, estado: str) -> str:
    """La página con otra copia de la fila de ``codigo``, y el total que le corresponde."""
    fila = next(f for f in re.findall(r"<tr\b.*?</tr>", pagina, re.S) if re.search(rf">\s*{codigo}\s*<", f))
    copia = re.sub(r"\bCOMPLETO\b", estado, fila.replace(codigo, nuevo))
    assert estado in copia
    return re.sub(r"(de )(\d+)( registros)", lambda m: f"{m[1]}{int(m[2]) + 1}{m[3]}", pagina.replace(fila, copia + fila))


def _pais(estado: str) -> tuple:
    copias = {k: _duplica(p, "079440", "079437", estado) for k, p in AGUA.items()}
    ctx = _ctx({**CON_TABLA, **copias}, AHORA)
    lectura = ext_sunass.cortes_de_agua(ctx)
    return next(i["valor"] for i in lectura.indicadores if i["id"] == "agua-cortes:PE"), lectura.detalle


def test_en_el_total_del_pais_el_repetido_no_suma_y_se_dice():
    solo = _ctx(CON_TABLA, AHORA)
    antes = next(i["valor"] for i in ext_sunass.cortes_de_agua(solo).indicadores if i["id"] == "agua-cortes:PE")
    repetido, dice = _pais("INCOMPLETO")
    assert (repetido, "volvió a anotar: 1" in dice) == (antes, True)
    distinto, dice = _pais("COMPLETO")
    assert (distinto, "volvió a anotar" in dice) == (antes + 1, False), "dos completos son dos cortes"


def test_si_la_empresa_corrige_el_que_vale_el_otro_vuelve_a_contar():
    """El repetido queda en la memoria: uno que empezó hace días ya no sale en la búsqueda corta y no se podría recuperar."""
    ctx = _ctx({**CON_TABLA, **{k: _duplica(p, "079440", "079437", "INCOMPLETO") for k, p in AGUA.items()}}, AHORA)
    assert "079437" not in ext_sunass._cortes(ctx)[0]
    guardados = ctx.estado["sunass"]["cortes"]
    assert "079437" in guardados
    hace_dias = "2026-11-28T00:00:00Z"
    guardados["079437"] |= {"inicio": hace_dias}
    guardados["079440"] |= {"inicio": hace_dias, "motivo": "OTRO"}
    ctx.pedir = lambda _clave, _url, sigue=ctx.pedir: re.sub(r"0794(37|40)", r"0693\1", sigue(_clave, _url).decode()).encode()
    assert "079437" in ext_sunass._cortes(ctx)[0]


def _tabla(**cambia) -> bytes:
    """La tabla de fichas con otra igual a la 079440, incompleta y con el código anterior."""
    filas = list(csv.DictReader(io.StringIO(CUERPO.decode("utf-8-sig"))))
    base = next(f for f in filas if f["codigo"] == "079440")
    salida = io.StringIO()
    escribe = csv.DictWriter(salida, base)
    escribe.writeheader()
    escribe.writerows([{**base, "codigo": "079437", "estado_registro": "incompleto", **cambia}, {**base, "estado_registro": "completo"}])
    return salida.getvalue().encode()


def test_la_tabla_de_fichas_usa_la_misma_regla():
    """Si quedara ahí, alargaría las horas seguidas del bueno: comparten dirección, conexiones y motivo."""
    assert list(detalle.tabla(_tabla(inicio="2026-12-01 00:00"))) == ["079440"]
    assert list(detalle.tabla(_tabla(ubigeo="150101"))) == ["079437", "079440"], "otro distrito es otro corte"
    igual = _lee()[0]["corte-imprevisto:079440"]
    assert igual["nivel"]["texto"] == "300 horas seguidas, del 16/12 06:00 al 28/12 18:00 en 2 registros"
