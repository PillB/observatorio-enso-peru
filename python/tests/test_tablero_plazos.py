"""El plazo de cada fuente frente a la vuelta del tablero: si vence antes de que toque leerla otra vez, sale «Atrasada» sin que nada falle.

El 29 de diciembre de 2026 los umbrales de lluvia del SENAMHI vencían en cada vuelta: plazo de 2 horas, lectura por hora cerrada y una vuelta de
hora y media."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from enso.tablero import ext_senamhi, externo
from enso.tablero.ext_base import desde_iso

RELOJ = (Path(__file__).resolve().parents[2] / "cloudflare/reloj-tablero/worker.js").read_text(encoding="utf-8")
#: Lo que ya tiene de viejo el dato cuando su fuente lo publica, en horas. Las demás dan la hora de la consulta, o su plazo es de un día o más.
REZAGO = {"senamhi-umbrales": 1.0}
#: Cada cuánto mira el reloj (15 minutos) y lo que tarda casi toda corrida, de la lectura al envío.
MIRA, CORRIDA = 0.25, 0.25


def vuelta() -> float:
    """Lo más que pasa entre dos lecturas cuando nada falla, con el número que usa el reloj."""
    return float(re.search(r"^const MAX_HORAS = ([\d.]+);", RELOJ, re.M)[1]) + MIRA + CORRIDA


@pytest.mark.parametrize("fuente", [f for f, _ in externo.LECTORES], ids=lambda f: f.id)
def test_ninguna_fuente_vence_antes_de_que_toque_leerla_otra_vez(fuente):
    assert fuente.max_horas >= REZAGO.get(fuente.id, 0) + vuelta()


def test_una_estacion_que_calla_dos_horas_sigue_contando_como_muda():
    """El plazo de la lista subió; el de cada estación, no: una crecida es justo lo que las deja mudas."""
    p = {"nombre": "A", "pp": 1, "umbral": 9, "pp_acum": 1, "umb_acum": 9, "hora": "10:00:00", "fecha": "24/12/2026", "departamento": "PIURA"}
    al_dia = [ext_senamhi._estacion_umbral(p, desde_iso(ahora))["al_dia"] for ahora in ("2026-12-24T17:00:00Z", "2026-12-24T17:01:00Z")]
    assert al_dia == [True, False]
