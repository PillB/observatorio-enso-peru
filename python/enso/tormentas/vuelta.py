"""Una vuelta en la computadora que calcula: pronostica, envía al tablero, cuenta un día ya terminado y borra lo viejo.

Cada paso puede fallar sin detener a los otros: a quien tiene una tormenta encima le sirve el cálculo aunque la cuenta de los
aciertos no salga. Todo lo que falló queda en ``fallas`` con su motivo, y ``tools/tormentas_equipo.py --estado`` lo dice.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from ..tablero.ext_envio import NoGuardado
from ..tablero.pro_red import FuenteError
from . import archivo, ciclo, comprueba, documento, goes

#: La vuelta siguiente es en 15 minutos y lo publicado vence a los 90 de su imagen: si una fuente falla, se prueba otra vez aquí.
#: También sirve al despertar, cuando la red todavía no vuelve.
ESPERAS_S = (60, 120)
#: Un día que todavía no se puede contar se vuelve a mirar cada tanto, no en cada vuelta.
CUENTA_CADA = timedelta(hours=3)
#: Contar y borrar dependen de saber qué día es. Que haya una imagen de la NOAA de hace menos de esto prueba que el reloj anda bien:
#: con el reloj adelantado se borraría todo lo guardado y se anotarían como callados días que todavía no pasan.
RELOJ = timedelta(hours=2)
#: Las imágenes ya leídas se guardan mientras un día todavía se pueda contar.
IMAGENES = timedelta(days=comprueba.PLAZO + 2)
VALIDAR = Path(__file__).resolve().parents[3] / "docs" / "tablero" / "contrato" / "validar.py"


def _hora(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _escrita(hora: datetime) -> str:
    return f"{hora:%Y-%m-%dT%H:%M:%SZ}"


def revisa(ruta: Path) -> None:
    """El documento, contra el contrato del tablero. El tablero lo vuelve a revisar al recibirlo."""
    r = subprocess.run([sys.executable, str(VALIDAR), "tormentas", str(ruta)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise ValueError(f"el documento no cumple el contrato: {(r.stdout.strip() or r.stderr.strip())[-600:]}")


class Vuelta:
    """``estado`` es lo que dejó la vuelta anterior; ``corre`` devuelve el que hay que guardar."""

    def __init__(self, raiz: Path, red: ciclo.Red, envia: Callable[[bytes], str], estado: dict,
                 reloj: Callable[[], datetime] = lambda: datetime.now(timezone.utc), duerme: Callable[[float], None] = time.sleep):
        self.datos, self.por_enviar, self.borrador = raiz / "datos", raiz / "por-enviar.json", raiz / "borrador.json"
        self.red, self._envia, self.reloj, self.duerme = red, envia, reloj, duerme
        self.estado = {k: estado[k] for k in ("imagen", "enviado", "intentoDeContar", "contado", "sinContar") if k in estado}
        self.avisos: list[str] = []
        self.fallas: list[str] = []
        self.rastros: list[str] = []

    def _revisa(self, doc: dict) -> None:
        archivo.escribe(self.borrador, documento.escribe(doc))
        revisa(self.borrador)

    def calcula(self) -> None:
        for espera in (*ESPERAS_S, 0):
            self.avisos.clear()
            try:
                doc = ciclo.correr(self.datos, self.red, self.reloj(), self.avisos.append, self._revisa)
                break
            except FuenteError:
                if not espera:
                    raise
                self.duerme(espera)
        if doc is None:
            return
        self.borrador.replace(self.por_enviar)
        self.estado["imagen"] = doc["imagen"]["hora"]

    def envia(self) -> None:
        """Lo que no se pudo enviar espera a la vuelta siguiente, hasta que vence o lo reemplaza uno nuevo."""
        if not self.por_enviar.exists():
            return
        cuerpo = self.por_enviar.read_bytes()
        doc = json.loads(cuerpo)
        if self.reloj() < _hora(doc["venceEn"]):
            self._envia(cuerpo)
            self.estado["enviado"] = doc["imagen"]["hora"]
        self.por_enviar.unlink()

    def _reloj_bueno(self) -> bool:
        ultima = archivo.ultima_imagen(self.datos, self.reloj())
        return ultima is not None and timedelta(0) <= self.reloj() - ultima < RELOJ

    def _toca_contar(self, ahora: datetime) -> bool:
        previo = self.estado.get("intentoDeContar")
        espera = previo is not None and timedelta(0) <= ahora - _hora(previo) < CUENTA_CADA
        return not espera and self._reloj_bueno() and bool(comprueba.pendientes(self.datos, ahora))

    def cuenta(self) -> None:
        """Un día por vuelta. Si no se puede, el motivo queda en ``sinContar`` hasta que se pueda: se intenta cada tres horas, y las
        vueltas de en medio no lo tapan."""
        ahora, motivos = self.reloj(), []
        if not self._toca_contar(ahora):
            return
        self.estado["intentoDeContar"] = _escrita(ahora)
        try:
            x = ciclo.poner_al_dia(self.datos, self.red, ahora, motivos.append)
        except Exception as e:
            self.estado["sinContar"] = f"{type(e).__name__}: {e}"
            raise
        self.avisos += motivos
        if x is None:
            self.estado["sinContar"] = "; ".join(motivos)
            return
        self.estado["contado"] = {k: x[k] for k in ("dia", "emitidos", "esperados", "sinSaber")}
        del self.estado["intentoDeContar"]  # el siguiente, si lo hay, en la vuelta que viene
        self.estado.pop("sinContar", None)

    def poda(self) -> None:
        if not self._reloj_bueno():
            return
        archivo.poda(self.datos, self.reloj())
        if self.red.memoria:
            self.red.memoria.olvida(self.reloj() - IMAGENES)

    def _paso(self, nombre: str, hace: Callable[[], None]) -> None:
        try:
            hace()
        except (FuenteError, NoGuardado) as e:
            self.fallas.append(f"no se pudo {nombre}: {e}")
        except Exception as e:  # noqa: BLE001 — una falla que nadie previó tampoco detiene los otros pasos
            self.fallas.append(f"no se pudo {nombre}: {type(e).__name__}: {e}")
            self.rastros.append(traceback.format_exc(limit=-6))

    def corre(self) -> dict:
        ahora = self.reloj()
        for nombre, hace in (("calcular", self.calcula), ("enviar", self.envia), ("contar los aciertos", self.cuenta), ("borrar lo viejo", self.poda)):
            self._paso(nombre, hace)
        return {**self.estado, "ultimaVuelta": _escrita(ahora), "fallas": self.fallas, "avisos": self.avisos}


def red_de(raiz: Path, cliente) -> ciclo.Red:
    return ciclo.de_internet(cliente, goes.Memoria(raiz / "datos" / "imagenes"))
