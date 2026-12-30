"""Una prueba que se cuelga dice dónde y termina, en vez de gastar los 75 minutos de la suite.

``page.evaluate`` y varias llamadas más de Playwright no tienen plazo: si la página no contesta, la prueba espera para siempre. ``faulthandler`` no
decía dónde: la prueba corre en un greenlet, y él solo ve el del ciclo de eventos. Aquí se escriben los dos.

En un proceso de pytest-xdist, después de escribirlo, el proceso termina: xdist da por fallida esa prueba, con su nombre, y sigue con las demás en otro.
Sin xdist solo se escribe, porque terminar cortaría toda la corrida. Ninguna prueba se omite ni se repite.
"""

import gc
import os
import sys
import threading
import traceback

import pytest

#: La más lenta que se conoce tarda 132 s en GitHub (30-12-2026).
LIMITE = 420
_salida = 2


def _pilas(principal: int) -> str:
    """La pila de la prueba y la de cada greenlet que espera. La del ciclo de eventos sale primero: suele ser la que corre."""
    greenlet = sys.modules.get("greenlet")  # sin Playwright no se carga
    marcos = [sys._current_frames().get(principal)]
    marcos += [g.gr_frame for g in gc.get_objects() if greenlet and isinstance(g, greenlet.greenlet)]
    return "\n--\n".join("".join(traceback.format_stack(m)[-25:]) for m in marcos if m)


def _suena(nombre: str, principal: int) -> None:
    texto = f"\nCOLGADA: {nombre} no terminó en {_limite()} s. Dónde esperaba:\n{_pilas(principal)}\n"
    os.write(_salida, texto.encode("utf-8", "replace"))
    if "PYTEST_XDIST_WORKER" in os.environ:
        os._exit(70)


def _limite() -> float:
    return float(os.environ.get("ENSO_LIMITE_PRUEBA", LIMITE))


def pytest_configure(config):
    global _salida
    _salida = os.dup(2)  # durante una prueba, pytest se queda con la salida


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item):
    reloj = threading.Timer(_limite(), _suena, (item.nodeid, threading.get_ident()))
    reloj.daemon = True
    reloj.start()
    try:
        return (yield)
    finally:
        reloj.cancel()
