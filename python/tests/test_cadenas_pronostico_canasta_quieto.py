"""Un departamento calla si la mitad o más de sus ciudades repite el precio. Se mira en los frescos del último año, con lo que se sabía ese lunes."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

np = pytest.importorskip("numpy")

from enso.cadenas import precio_quieto  # noqa: E402
from enso.cadenas import pronostico_canasta as canasta  # noqa: E402
from enso.cadenas import pronostico_canasta_quieto as quieto  # noqa: E402
from enso.cadenas.pronostico_panel import Tabla, Uso  # noqa: E402

UN_DIA, LUNES = timedelta(days=1), date(2023, 10, 2)
CAJAMARCA, CHOTA, JAEN = "06", "0604", "0608"


def cada(semanas):
    """Un precio que cambia una vez cada tantas semanas. ``n``: cuántas hace, desde la última que terminó."""
    return lambda n: 2 + (n // semanas) / 100


def _vista(alimentos=canasta.FRESCOS, **precio):
    """``c0604``: semanas atrás → soles, o nada. El mismo precio para todos los alimentos, uno por semana durante 80."""
    filas = [(f"precio-consumidor.{a}", lugar[1:], dia, soles, dia + UN_DIA)
             for lugar, de in precio.items() for n in range(80) for dia in [LUNES - timedelta(weeks=n + 1)] if (soles := de(n)) for a in alimentos]
    return Tabla(filas, Uso.PUBLICAR).vista(LUNES)


@pytest.mark.parametrize("jaen, calla", [(cada(1), False), (cada(4), True)])
def test_con_dos_de_tres_ciudades_que_repiten_calla_y_con_una_no(jaen, calla):
    dice = quieto.motivo(_vista(c06=cada(1), c0604=cada(4), c0608=jaen), CAJAMARCA)
    assert dice == ("su precio se repite de una semana a la otra: 76 de cada 100 veces en Chota, y 76 de cada 100 veces en Jaén" if calla else "")


def test_con_la_mitad_justa_calla_y_solo_nombra_a_la_que_repite():
    assert quieto.motivo(_vista(c03=cada(1), c0302=cada(4)), "03") == "su precio se repite de una semana a la otra: 76 de cada 100 veces en Andahuaylas"


def test_la_que_casi_no_informa_tampoco_sirve_y_se_dice_de_otra_manera():
    dice = quieto.motivo(_vista(c03=lambda n: cada(1)(n) if n < 9 else None, c0302=cada(4)), "03")
    assert dice == "su precio se repite de una semana a la otra: 76 de cada 100 veces en Andahuaylas, y casi no hay precios de Abancay"


def test_mira_las_ultimas_52_semanas_y_ninguna_de_antes():
    """Quieto hace más de un año no cuenta. Quieto las últimas 33 de 52, sí: 32 de 51 parejas, y con 31 semanas, 30 de 51."""
    assert quieto.motivo(_vista(c06=lambda n: cada(1)(min(n, 52))), CAJAMARCA) == ""
    assert "63 de cada 100" in quieto.motivo(_vista(c06=lambda n: cada(1)(max(n, 32))), CAJAMARCA)
    assert quieto.motivo(_vista(c06=lambda n: cada(1)(max(n, 30))), CAJAMARCA) == ""


def test_el_arroz_y_la_leche_no_cuentan_porque_repiten_en_todas_partes():
    """Los frescos, 49 de cada 100. Con los otros cinco, que no cambian nunca, serían 64."""
    mueve, repite = _vista(c06=cada(2)), _vista(alimentos=("arroz", "leche", "aceite", "azucar", "fideos"), c06=cada(99))
    junta = Tabla([(s, lugar, d, v, d + UN_DIA) for vista in (mueve, repite) for s, lugar in vista.claves for d, v in _dias(vista, s, lugar)], Uso.PUBLICAR).vista(LUNES)
    assert len(junta.claves) == len(canasta.FRESCOS) + 5 and quieto.motivo(junta, CAJAMARCA) == ""


def _dias(vista, serie, lugar):
    y = vista.de(serie, lugar)
    return [(LUNES - timedelta(weeks=len(y) - int(n)), float(y[n])) for n in np.flatnonzero(np.isfinite(y))]


def test_la_regla_de_la_ciudad_es_la_de_todo_el_proyecto(monkeypatch):
    """Si alguien mueve el corte de ``precio_quieto``, aquí se mueve también."""
    monkeypatch.setattr(precio_quieto, "QUIETA", 0.8)
    assert quieto.motivo(_vista(c06=cada(4)), CAJAMARCA) == ""
