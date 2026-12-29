"""Qué se habría pronosticado en las horas en que la computadora estuvo apagada o dormida.

Las imágenes y los modelos del tiempo quedan años en los archivos públicos, así que cada cálculo que no se hizo se puede repetir con
lo que había a esa hora: ni una imagen posterior, la corrida de los modelos que ya estaba publicada y la corrección que tocaba. Dice cuánto
cuesta no estar prendida, y mide el pronóstico también a las horas en que nadie usa la computadora.

A nadie le avisó de nada, y por eso va en su propia cuenta (``reconstruidos/comprobacion.jsonl``): no se suma a los aciertos de lo que sí se
publicó, no sale en la página y no corrige la probabilidad. Tampoco puede demorar el cálculo de ahora: va después, unos minutos por vuelta,
y las imágenes viejas que baja en un día tienen tope.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from ..tablero.pro_red import FuenteError
from . import archivo, ciclo, comprueba, goes, modelo
from .intentos import Basta, Intentos, motivo

CARPETA = "reconstruidos"
#: Cuántos días hacia atrás. Un día entero apagada son unos 330 MB; después de un viaje largo no se bajan varios GB para una medida.
ATRAS = 7
#: Lo que una vuelta le dedica al pasado, entre comprobar y reconstruir. Con mala conexión bajar un día entero tarda más que lo que falta
#: para el pronóstico siguiente, y lo ya bajado queda.
DURA = timedelta(minutes=4)
#: Imágenes viejas por día, para comprobar lo publicado y para reconstruir: unos 300 MB. Las que faltan se bajan al día siguiente.
TOPE = 160
#: Un día con horas que no se pudieron calcular se intenta estas veces, una cada tres horas, y se cuenta con las que salieron.
INTENTOS = 3


class Lleno(Basta):
    """Ya se bajaron las imágenes viejas de hoy. Volver a mirar en cada vuelta sería pedir la lista de un día entero para nada."""

    def anota(self, intentos: Intentos, cual: str, ahora: datetime) -> None:
        intentos.espera(cual, ahora, str(self))


class Tarde(Basta):
    """Se acabó el tiempo de esta vuelta. Si en todo ese tiempo no se pudo bajar nada, la fuente no anda y es un intento como los otros:
    si no, un día así tendría siempre el primer turno y no se contaría ninguno más."""

    def __init__(self, avanzo: bool):
        super().__init__("se acabó el tiempo de esta vuelta: sigue en la siguiente")
        self.avanzo = avanzo

    def anota(self, intentos: Intentos, cual: str, ahora: datetime) -> None:
        if not self.avanzo:
            intentos.fallo(cual, ahora, f"{DURA // timedelta(minutes=1)} minutos no alcanzaron para bajar nada")


@dataclass
class Gasto:
    """Imágenes viejas bajadas hoy y hasta cuándo se pueden seguir pidiendo en esta vuelta. ``deja`` es lo que se guarda en el estado, y
    ``guarda`` lo guarda con cada una: si matan la vuelta a la mitad, lo bajado ya cuenta. La que no se pudo bajar no cuenta."""

    dia: str
    reloj: Callable[[], datetime]
    van: int = 0
    guarda: Callable[[], None] = lambda: None
    hasta: Optional[datetime] = None
    avanzo: bool = False
    _de_a_uno: threading.Lock = field(default_factory=threading.Lock)  # se baja desde varios hilos

    @classmethod
    def de(cls, estado: object, reloj: Callable[[], datetime], guarda: Callable[[], None] = lambda: None) -> "Gasto":
        hoy = f"{reloj():%Y-%m-%d}"
        van = estado.get("imagenes") if isinstance(estado, dict) and estado.get("dia") == hoy else 0
        return cls(hoy, reloj, van if isinstance(van, int) else 0, guarda)

    def deja(self) -> dict:
        return {"dia": self.dia, "imagenes": self.van}

    def empieza(self) -> None:
        self.hasta = self.reloj() + DURA

    def hay_tiempo(self) -> bool:
        return self.hasta is None or self.reloj() < self.hasta

    def _suma(self, cuantas: int) -> None:
        with self._de_a_uno:
            if cuantas > 0 and self.van >= TOPE:
                raise Lleno(f"ya se bajaron las {TOPE} imágenes viejas de hoy: sigue mañana")
            self.van += cuantas
            self.guarda()

    def _una_imagen(self, trae: goes.Trae, direccion: str) -> bytes:
        self._suma(1)
        try:
            contenido = trae(direccion)
        except Exception:
            self._suma(-1)
            raise
        self.avanzo = True
        return contenido

    def anota(self, red: ciclo.Red) -> ciclo.Red:
        """La misma red, que anota cada imagen que baja y se detiene en el tope o al acabarse el tiempo. Lo ya guardado no pasa por aquí."""
        def a_tiempo() -> None:
            if not self.hay_tiempo():
                raise Tarde(self.avanzo)

        def imagen(direccion: str) -> bytes:
            a_tiempo()
            return self._una_imagen(red.imagen, direccion) if direccion.endswith(".nc") else red.imagen(direccion)

        def modelo_(direccion: str, tramo) -> bytes:
            a_tiempo()
            return red.modelo(direccion, tramo)
        return replace(red, imagen=imagen, modelo=modelo_)


def horas_calladas(datos: Path, dia: date) -> list[datetime]:
    """Las horas UTC de un día en que no se hizo ningún cálculo."""
    hay = {h.hour for h in archivo.horas(datos, dia)}
    return [datetime.combine(dia, time(h), timezone.utc) for h in range(24) if h not in hay]


def pendientes(datos: Path, ahora: datetime) -> list[date]:
    """Los días ya contados y todavía sin reconstruir, del más viejo al más nuevo. Uno que ya se empezó se termina aunque pase el plazo."""
    hechos = {x["dia"] for x in comprueba.leer(datos / CARPETA, lambda _: None)}
    faltan = [date.fromisoformat(x["dia"]) for x in comprueba.leer(datos, lambda _: None) if x["dia"] not in hechos]
    empezados = set(archivo.dias(datos / CARPETA))
    return [d for d in faltan if d in empezados or ahora.date() - d <= timedelta(days=ATRAS)]


def una_hora(datos: Path, red: ciclo.Red, hora: datetime, avisa: Callable[[str], None]) -> None:
    """El cálculo de esa hora, como si fuera entonces. Falla si la NOAA no había publicado esa imagen."""
    emision = hora + timedelta(minutes=ciclo.rasgos.DEMORA_MIN)
    hay = goes.disponibles(red.imagen, hora - ciclo.PASADO, hora, creadas_hasta=emision)
    if hora not in hay:
        raise FuenteError(f"a las {emision:%H:%M} UTC del {emision:%d/%m} la NOAA no había publicado la imagen de las {hora:%H:%M}")
    imagenes, ambientes = ciclo.reune(red, datos / CARPETA, list(hay.values()), hora, avisa)
    sabido = [x for x in comprueba.leer(datos, avisa) if comprueba.cierre(date.fromisoformat(x["dia"])) <= hora]
    _, x = ciclo.pronostica(imagenes, ambientes, modelo.cargar(), sabido, emision)
    archivo.guardar(datos / CARPETA, x)


def _horas(datos: Path, red: ciclo.Red, dia: date, avisa: Callable[[str], None]) -> int:
    """Calcula las que faltan. Devuelve cuántas no salieron."""
    hechas, fallan = set(archivo.horas(datos / CARPETA, dia)), 0
    for hora in horas_calladas(datos, dia):
        if hora in hechas:
            continue
        try:
            una_hora(datos, red, hora, avisa)
        except Basta:
            raise
        except Exception as e:  # noqa: BLE001 — una hora rara no detiene a las demás
            fallan += 1
            avisa(f"no se pudo reconstruir una hora: {motivo(e)}")
    return fallan


def _cierra(datos: Path, red: ciclo.Red, dia: date, ultimo: bool, avisa: Callable[[str], None]) -> dict:
    aparte = datos / CARPETA
    x = comprueba.comprobar_dia(aparte, dia, ciclo.trae_del_pasado(red, avisa), comprueba.PLAZO if ultimo else 0, avisa, len(horas_calladas(datos, dia)))
    archivo.borra_dia(aparte, dia)  # se puede volver a hacer: basta con la cuenta
    return x


def _dia_entero(datos: Path, red: ciclo.Red, dia: date, ultimo: bool, avisa: Callable[[str], None]) -> dict:
    """Lo que falte de un día. Falla si quedó alguna hora sin calcular, salvo que sea el ``ultimo`` intento."""
    fallan = _horas(datos, red, dia, avisa)
    if fallan and not ultimo:
        raise FuenteError(f"{fallan} horas no se pudieron calcular")
    return _cierra(datos, red, dia, ultimo, avisa)


def avanza(datos: Path, red: ciclo.Red, gasto: Gasto, intentos: Intentos, avisa: Callable[[str], None]) -> Optional[dict]:
    """Un tramo del día más viejo que falta. Devuelve su línea cuando lo termina; si no, sigue en la vuelta siguiente."""
    ahora = gasto.reloj()
    dia = next((d for d in pendientes(datos, ahora) if intentos.toca(f"reconstruir {d}", ahora)), None)
    if dia is None or not gasto.hay_tiempo():
        return None
    cual, hechas = f"reconstruir {dia}", len(archivo.horas(datos / CARPETA, dia))
    try:
        x = _dia_entero(datos, gasto.anota(red), dia, intentos.van(cual) + 1 >= INTENTOS, avisa)
    except Basta as e:
        if len(archivo.horas(datos / CARPETA, dia)) == hechas:  # con las imágenes ya guardadas se avanza sin bajar ninguna
            e.anota(intentos, cual, ahora)
    except Exception as e:  # noqa: BLE001 — que no salga no es una falla del pronóstico: queda dicho y se intenta otra vez
        intentos.fallo(cual, ahora, motivo(e))
    else:
        intentos.salio(cual)
        return x
    return None
