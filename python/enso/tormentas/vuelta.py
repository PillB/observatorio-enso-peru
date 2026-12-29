"""Una vuelta en la computadora que calcula: pronostica, envía al tablero, cuenta un día ya terminado, rehace las horas en que estuvo
apagada y ordena lo guardado.

La computadora es de una persona: se duerme, se reinicia y se queda sin luz o sin internet en cualquier momento. Todo lo que se escribe queda
entero o no queda, el estado se guarda después de cada paso y cada vuelta parte de lo que encuentra, así que cortar una en cualquier punto
solo pierde ese paso. Cada paso puede fallar sin detener a los otros: a quien tiene una tormenta encima le sirve el cálculo aunque la cuenta de los
aciertos no salga. Todo lo que falló queda en ``fallas`` con su motivo, y ``tools/tormentas_equipo.py --estado`` lo dice.
"""

from __future__ import annotations

import json
import subprocess
import sys
import time
import traceback
from datetime import date, datetime, time as clock, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

from .. import disco
from ..tablero.ext_envio import NoGuardado
from ..tablero.pro_red import FuenteError
from . import archivo, ciclo, comprueba, documento, goes, reconstruye
from .intentos import Basta, Intentos

#: La vuelta siguiente es en 15 minutos y lo publicado vence a los 90 de su imagen: si una fuente falla, se prueba otra vez aquí.
#: También sirve al despertar, cuando la red todavía no vuelve.
ESPERAS_S = (60, 120)
#: Contar y borrar dependen de saber qué día es. Que haya una imagen de la NOAA de hace menos de esto prueba que el reloj anda bien:
#: con el reloj adelantado se borraría todo lo guardado y se anotarían como callados días que todavía no pasan.
RELOJ = timedelta(hours=2)
#: Un cálculo que tardó más que esto se quedó dormido a la mitad: sus datos ya son viejos, y hay imágenes nuevas.
DURMIO = timedelta(minutes=15)
#: Lo que una vuelta deja para la siguiente, además de los intentos y las imágenes viejas de hoy.
RECUERDA = ("imagen", "enviado", "contado", "reconstruido", "disco", "respaldo", "titular", "mio", "cuenta")
#: La de respaldo envía si lo publicado se quedó atrás más que esto: la otra perdió dos vueltas seguidas.
ATRASO = timedelta(minutes=30)
#: Y una vez cada tanto envía aunque la otra vaya al día: un respaldo que no envía nunca se descubre roto el día que hace falta.
ENSAYO = timedelta(days=7)
#: Con la NOAA mal, un día trae cien avisos iguales.
AVISOS = 20
VALIDAR = Path(__file__).resolve().parents[3] / "docs" / "tablero" / "contrato" / "validar.py"


def _hora(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _escrita(hora: datetime) -> str:
    return f"{hora:%Y-%m-%dT%H:%M:%SZ}"


def _en_corto(x: dict) -> dict:
    return {k: x[k] for k in ("dia", "emitidos", "recibidos", "esperados", "sinSaber")}


def _unos(avisos: list[str]) -> list[str]:
    return avisos[:AVISOS] + ([f"y {len(avisos) - AVISOS} avisos más"] if len(avisos) > AVISOS else [])


def revisa(ruta: Path, tipo: str = "tormentas") -> None:
    """El documento, contra el contrato del tablero. El tablero solo mira lo mínimo al recibirlo."""
    r = subprocess.run([sys.executable, str(VALIDAR), tipo, str(ruta)], capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise ValueError(f"el documento no cumple el contrato: {(r.stdout.strip() or r.stderr.strip())[-600:]}")


class Vuelta:
    """``estado`` es lo que dejó la vuelta anterior; ``guarda`` recibe el nuevo después de cada paso, y ``corre`` devuelve el último."""

    def __init__(self, raiz: Path, red: ciclo.Red, envia: Callable[[bytes], str], estado: dict,
                 reloj: Callable[[], datetime] = lambda: datetime.now(timezone.utc), duerme: Callable[[float], None] = time.sleep,
                 guarda: Callable[[dict], None] = lambda _: None, publicado: Callable[[], Optional[dict]] = lambda: None):
        self.datos, self.por_enviar, self.borrador = raiz / "datos", raiz / "por-enviar.json", raiz / "borrador.json"
        self.red, self._envia, self.reloj, self.duerme, self._guarda, self.inicio = red, envia, reloj, duerme, guarda, reloj()
        self._publicado = publicado
        self.estado = {k: estado[k] for k in RECUERDA if k in estado}
        self.gasto = reconstruye.Gasto.de(estado.get("viejas"), reloj, self._anota)
        self.intentos = Intentos(estado.get("intentos"))
        self.externo: Optional[Path] = None
        self.avisos: list[str] = []
        self.fallas: list[str] = []
        self.rastros: list[str] = []

    def _revisa(self, doc: dict) -> None:
        if self.reloj() - _hora(doc["generadoEn"]) > DURMIO:
            raise FuenteError("la computadora se durmió en medio del cálculo: se hace otra vez con lo de ahora")
        disco.escribe(self.borrador, documento.escribe(doc))
        revisa(self.borrador)

    def _rescata(self) -> None:
        """Si la vuelta anterior se cortó entre guardar el pronóstico y dejarlo listo para enviar, su documento ya estaba revisado. Uno que
        no se entiende se borra: ahí mismo se escribe el siguiente."""
        if not self.borrador.exists():
            return
        try:
            imagen = json.loads(self.borrador.read_bytes())["imagen"]["hora"]
            sirve = _hora(imagen) == archivo.ultima_imagen(self.datos, self.reloj())
        except (ValueError, KeyError, TypeError) as e:
            self.avisos.append(f"lo que dejó la vuelta anterior estaba dañado y se borró: {type(e).__name__}: {e}")
            self.borrador.unlink()
            return
        if sirve:
            self._listo(imagen)

    def _listo(self, imagen: str) -> None:
        self.borrador.replace(self.por_enviar)
        self.estado["imagen"] = imagen

    def calcula(self) -> None:
        antes = len(self.avisos)
        for espera in (*ESPERAS_S, 0):
            del self.avisos[antes:]
            try:
                doc = ciclo.correr(self.datos, self.red, self.reloj(), self.avisos.append, self._revisa)
                break
            except FuenteError:
                if not espera:
                    raise
                self.duerme(espera)
        if doc is None:
            return
        self._listo(doc["imagen"]["hora"])

    def envia(self) -> None:
        """Lo que no se pudo enviar espera a la vuelta siguiente, hasta que vence o lo reemplaza uno nuevo. Si la cortan justo entre enviarlo
        y anotarlo puede faltar uno en la cuenta de los recibidos: se dice de menos, nunca de más."""
        if not self.por_enviar.exists():
            return
        cuerpo = self.por_enviar.read_bytes()
        try:
            doc = json.loads(cuerpo)
            imagen, vence, hecho = _hora(doc["imagen"]["hora"]), _hora(doc["venceEn"]), doc["generadoEn"]
        except (ValueError, KeyError, TypeError):
            self.por_enviar.unlink()
            raise
        if self.reloj() < vence:
            hizo, cuerpo = self._si_hace_falta(doc, imagen) if self.estado.get("respaldo") else ("envio", cuerpo)
            self.estado["hizo"] = hizo if hizo == "callo" or self._manda(cuerpo, imagen, hecho) else "callo"
        self.por_enviar.unlink()

    def _manda(self, cuerpo: bytes, imagen: datetime, hecho: str) -> bool:
        """Si el tablero lo recibió. Que ya tenga uno igual de nuevo no es una falla si este quedó de una vuelta anterior, ni para un respaldo, porque
        otro pudo enviar mientras tanto. Para la principal, con uno recién calculado, sí: si siempre le ganan, lo que se ve no es lo suyo. Cuál
        tiene lo dice el tablero al rechazarlo; leerlo otra vez daría la copia de hace un minuto."""
        try:
            self._envia(cuerpo)
        except NoGuardado as e:
            le_pueden_ganar = self.estado.get("respaldo") or hecho < _escrita(self.inicio)
            if not le_pueden_ganar or e.guardado < hecho:
                raise
            return False
        self.estado.update(enviado=_escrita(imagen), mio=hecho)
        archivo.anota_envio(self.datos, imagen, self.reloj())
        self._anota()  # antes de borrarlo: un corte entre los dos lo envía otra vez, y al tablero le da igual
        return True

    def _mira_lo_publicado(self) -> None:
        """Deja en ``titular`` la última imagen que envió otra computadora, y en ``cuenta``, la de los aciertos. Si no se pudo leer, vale lo de la vuelta
        anterior; sin nada de antes no se envía, porque se borraría la cuenta publicada."""
        try:
            otro = self._publicado()
        except FuenteError as e:
            if "cuenta" not in self.estado:
                raise
            self.avisos.append(f"{e}")
            return
        try:
            imagen, cuenta, hecho = _escrita(_hora(otro["imagen"]["hora"])), otro["comprobacion"], otro["generadoEn"]
        except (ValueError, KeyError, TypeError):  # no hay nada publicado, o no se entiende
            self.estado.pop("titular", None)
            return
        self.estado.update(cuenta=cuenta, **({} if hecho == self.estado.get("mio") else {"titular": imagen}))

    def _si_hace_falta(self, doc: dict, imagen: datetime) -> tuple[str, bytes]:
        """La de respaldo calla si la otra va al día, salvo que toque probar. Lo que publicó ella misma no dice que la otra haya vuelto. La cuenta de
        los aciertos sigue siendo la de la otra, con sus fechas: es la de casi todo lo que se publicó. Si la otra no vuelve, esa cuenta se
        atrasa y a los tres días se abre su incidencia, que es como se sabe."""
        self._mira_lo_publicado()
        titular = self.estado.get("titular")
        if titular is None:
            return "envio", documento.escribe(doc)
        atraso = imagen - _hora(titular)
        hizo = "envio" if atraso >= ATRASO else "ensayo" if self._toca_ensayo(imagen, atraso) else "callo"
        return hizo, documento.escribe({**doc, "comprobacion": self.estado["cuenta"]})

    def _toca_ensayo(self, imagen: datetime, atraso: timedelta) -> bool:
        """Con una imagen más vieja que la publicada no: la página retrocedería."""
        enviado = self.estado.get("enviado")
        return atraso >= timedelta(0) and (enviado is None or imagen - _hora(enviado) >= ENSAYO)

    def _reloj_bueno(self) -> bool:
        ultima = archivo.ultima_imagen(self.datos, self.reloj())
        return ultima is not None and timedelta(0) <= self.reloj() - ultima < RELOJ and not ciclo.reloj_corrido(self.red)

    def sanea(self) -> None:
        for cual in (".", reconstruye.CARPETA):
            danadas = comprueba.sanea(self.datos / cual)
            if danadas:
                self.avisos.append(f"{comprueba.NOMBRE}: {danadas} líneas dañadas, apartadas en {comprueba.DANADAS}")

    def cuenta(self) -> None:
        """Un día por vuelta. Por qué no se pudo contar uno queda en ``intentos`` hasta que se pueda."""
        self.gasto.empieza()
        if not self._reloj_bueno():
            return
        try:
            x = ciclo.poner_al_dia(self.datos, self.gasto.anota(self.red), self.reloj(), self.avisos.append, self.intentos)
        except Basta as e:
            self.avisos.append(f"contar los aciertos: {e}")
            return
        if x:
            self.estado["contado"] = _en_corto(x)

    def reconstruye(self) -> None:
        """Las horas en que estuvo apagada, de a poco, en el tiempo que dejó libre la cuenta de los aciertos."""
        if self._reloj_bueno():
            x = reconstruye.avanza(self.datos, self.red, self.gasto, self.intentos, self.avisos.append)
            if x:
                self.estado["reconstruido"] = _en_corto(x)

    def _por_contar(self) -> list[date]:
        return comprueba.pendientes(self.datos, self.reloj())

    def _por_reconstruir(self) -> list[date]:
        return reconstruye.pendientes(self.datos, self.reloj())

    def _imagenes_que_hacen_falta(self) -> datetime:
        """Desde cuándo: el día más viejo que falta contar o reconstruir. De los demás, las imágenes ya no sirven."""
        dias = [comprueba.abierto(self.reloj()), *self._por_contar(), *self._por_reconstruir()]
        return datetime.combine(min(dias), clock(), timezone.utc) - ciclo.PASADO

    def ordena(self) -> None:
        """Los pronósticos de un día que se está reconstruyendo se quedan: de ellos sale qué horas estuvo callada."""
        if not self._reloj_bueno():
            return
        contados = {x["dia"] for x in comprueba.leer(self.datos, lambda _: None)}
        archivo.poda(self.datos, self.reloj(), contados - {f"{d}" for d in self._por_reconstruir()})
        self.intentos.olvida({f"contar {d}" for d in self._por_contar()} | {f"reconstruir {d}" for d in self._por_reconstruir()})
        if self.red.memoria:
            self.red.memoria.olvida(self._imagenes_que_hacen_falta())

    def busca_disco(self) -> None:
        self.externo = disco.puesto(self.estado.get("disco"))

    def respalda(self) -> None:
        """La cuenta de los aciertos es lo único que no se puede volver a hacer. Va antes que los días guardados, que pueden llenar el disco."""
        for cual in (".", reconstruye.CARPETA) if self.externo else ():
            faltaban = comprueba.respalda(self.datos / cual, self.externo / cual)
            if faltaban:
                self.avisos.append(f"{faltaban} días ya contados que aquí faltaban se recuperaron del disco externo")

    def muda(self) -> None:
        if self.externo:
            archivo.muda(self.datos, self.externo)

    def hace_lugar(self) -> None:
        imagenes, dias = archivo.hace_lugar(self.datos)
        if imagenes or dias:
            self.avisos.append(f"los datos pasaron de {archivo.TOPE_BYTES // 1_000_000} MB: se borraron {imagenes} imágenes del satélite y los "
                               f"{dias} días guardados más viejos")

    def _paso(self, nombre: str, hace: Callable[[], None]) -> None:
        try:
            hace()
        except (FuenteError, NoGuardado) as e:
            self.fallas.append(f"no se pudo {nombre}: {e}")
        except Exception as e:  # noqa: BLE001 — una falla que nadie previó tampoco detiene los otros pasos
            self.fallas.append(f"no se pudo {nombre}: {type(e).__name__}: {e}")
            self.rastros.append(traceback.format_exc(limit=-6))

    def _como_va(self) -> dict:
        return {**self.estado, "viejas": self.gasto.deja(), "intentos": self.intentos.deja(), "ultimaVuelta": _escrita(self.inicio),
                "fallas": [*self.fallas], "avisos": _unos(self.avisos)}

    def _anota(self) -> None:
        """Sin poder guardar el estado (el disco lleno) se sigue igual: a quien mira el tablero le sirve lo que se pueda enviar."""
        try:
            self._guarda(self._como_va())
        except OSError as e:
            falla = f"no se pudo guardar el estado: {type(e).__name__}: {e}"
            self.fallas += [] if falla in self.fallas else [falla]

    def corre(self) -> dict:
        """El estado se guarda después de cada paso: si la vuelta se corta, lo hecho hasta ahí queda dicho."""
        pasos = (("usar lo que dejó la vuelta anterior", self._rescata), ("calcular", self.calcula), ("enviar", self.envia),
                 ("revisar la cuenta de los aciertos", self.sanea), ("contar los aciertos", self.cuenta), ("reconstruir las horas apagada", self.reconstruye), ("ordenar lo guardado", self.ordena),
                 ("usar el disco externo", self.busca_disco), ("copiar la cuenta al disco externo", self.respalda),
                 ("pasar los días viejos al disco externo", self.muda), ("cuidar el espacio", self.hace_lugar))
        for nombre, hace in pasos:
            self._paso(nombre, hace)
            self._anota()
        return self._como_va()


def red_de(raiz: Path, cliente) -> ciclo.Red:
    return ciclo.de_internet(cliente, goes.Memoria(raiz / "datos" / "imagenes"))
