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
    # ``type`` y no ``isinstance``: este le pregunta su clase a cada objeto, y una referencia débil que ya no apunta a nada contesta con un error.
    marcos += [g.gr_frame for g in gc.get_objects() if greenlet and issubclass(type(g), greenlet.greenlet)]
    return "\n--\n".join("".join(traceback.format_stack(m)[-25:]) for m in marcos if m)


def _escribe(nombre: str, principal: int) -> None:
    os.write(_salida, f"\nCOLGADA: {nombre} no terminó en {_limite()} s.\n".encode())
    try:
        dicho = f"Dónde esperaba:\n{_pilas(principal)}\n"
    except Exception as e:  # que no se sepa dónde no la deja colgada
        dicho = f"No se pudo saber dónde esperaba: {e!r}\n"
    os.write(_salida, dicho.encode("utf-8", "replace"))


class Reloj:
    """El de una prueba. Con el candado, o suena entero mientras ella corre, o no suena: al que ya había empezado, ``cancel`` no lo para, y terminaría el
    proceso con la prueba siguiente adentro."""

    def __init__(self, nombre: str):
        self._candado, self._termino = threading.Lock(), False
        self._timer = threading.Timer(_limite(), self.suena, (nombre, threading.get_ident()))
        self._timer.daemon = True
        self._timer.start()

    def suena(self, nombre: str, principal: int) -> None:
        with self._candado:
            if self._termino:
                return
            try:
                _escribe(nombre, principal)
            finally:
                if "PYTEST_XDIST_WORKER" in os.environ:
                    os._exit(70)

    def para(self) -> None:
        self._timer.cancel()
        with self._candado:
            self._termino = True


def _limite() -> float:
    return float(os.environ.get("ENSO_LIMITE_PRUEBA", LIMITE))


def pytest_configure(config):
    global _salida
    _salida = os.dup(2)  # durante una prueba, pytest se queda con la salida


@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item):
    reloj = Reloj(item.nodeid)
    try:
        return (yield)
    finally:
        reloj.para()
