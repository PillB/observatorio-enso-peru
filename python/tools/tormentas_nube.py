#!/usr/bin/env python3
"""Una vuelta de las tormentas en una nube que no recuerda nada entre una y otra (docs/tormentas.md, «En Google Cloud»).

    python tormentas_nube.py     con ENSO_CUBETA (dónde guardar) y TABLERO_TORMENTAS_TOKEN (la clave del tablero)

Google enciende una máquina nueva cada 15 minutos, corre esto y la apaga. Es el mismo cálculo que en una computadora, y lo que una vuelta deja
para la siguiente viaja en un solo archivo de un depósito de Cloud Storage: se baja al empezar y se sube al terminar. Uno solo porque lo gratis
son 5 000 escrituras al mes, y de otra forma cada vuelta haría unas cuarenta.

Sin depósito el pronóstico sale igual. Lo que no se hace nunca es guardar encima de una memoria que no se pudo leer."""

from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import os
import signal
import sys
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import disco  # noqa: E402
from enso.nombre import UA  # noqa: E402
from enso.tormentas.intentos import Basta, Intentos  # noqa: E402
from tools import equipo, tormentas_equipo  # noqa: E402

#: Las dos variables son las que usan las bibliotecas de Google para probar contra un depósito de mentira.
DEPOSITO = os.environ.get("STORAGE_EMULATOR_HOST") or "https://storage.googleapis.com"
#: Quién da permiso para usar el depósito: solo contesta desde adentro de Google Cloud, y el pase vence en una hora.
PASE = f"http://{os.environ.get('GCE_METADATA_HOST') or 'metadata.google.internal'}/computeMetadata/v1/instance/service-accounts/default/token"
MEMORIA = "tormentas.tar"
#: Google corta a los 10 minutos (``nube/tormentas/instala.sh``) y lo que no se guardó se pierde. A los 8 la vuelta suelta lo que esté haciendo,
#: y otra vez cada 10 segundos si después de eso sigue. Si no hay forma de que suelte, a los 9 se mata y deja escrito dónde estaba.
BASTA_S, OTRA_S, TRABADA_S = 480, 10, 540
ESPERAS_S = (2, 8)
DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")


class SinDeposito(RuntimeError):
    """El depósito no entregó o no guardó. El texto dice por qué."""


class SeAcabo(Basta):
    """A la vuelta se le acaba la máquina. Al día que se estaba contando le vale como un intento: si no, la siguiente se trabaría en lo mismo."""

    def anota(self, intentos: Intentos, cual: str, ahora: datetime) -> None:
        intentos.fallo(cual, ahora, str(self))


def a_tiempo(hace: Callable[[], object]) -> None:
    """Falla si se pasó del tiempo, aunque el paso que se cortó no lo diga: una así en cada vuelta se paga."""
    sono: list[SeAcabo] = []

    def suena(_senal, _donde):
        sono.append(SeAcabo(f"la vuelta llevaba {BASTA_S} segundos: se dejó lo que faltaba"))
        raise sono[-1]
    signal.signal(signal.SIGALRM, suena)
    signal.setitimer(signal.ITIMER_REAL, BASTA_S, OTRA_S)
    try:
        hace()
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
    if sono:
        raise sono[0]


def _md5(cuerpo: bytes) -> str:
    return base64.b64encode(hashlib.md5(cuerpo, usedforsecurity=False).digest()).decode()


class Deposito:
    """El archivo de la memoria. ``generacion`` es el número que Google le pone a cada versión: se guarda solo si la de ahora es la misma que se
    leyó, así dos vueltas a la vez no se borran lo suyo."""

    def __init__(self, cliente, cubeta: str, duerme: Callable[[float], None] = time.sleep, memoria: str = MEMORIA):
        self.cliente, self.duerme, self.memoria = cliente, duerme, memoria
        self.objetos = f"{DEPOSITO}/storage/v1/b/{cubeta}/o"
        self.entrada = f"{DEPOSITO}/upload/storage/v1/b/{cubeta}/o"
        self._pase: Optional[str] = None

    def _permiso(self) -> dict:
        if self._pase is None:
            r = self._insiste("GET", PASE, headers={"Metadata-Flavor": "Google"})
            if r.status_code != 200:
                raise SinDeposito(f"no hay permiso para usar el depósito: HTTP {r.status_code}")
            self._pase = r.json()["access_token"]
        return {"Authorization": f"Bearer {self._pase}"}

    def _insiste(self, metodo: str, url: str, **k):
        """La red y las fallas de Google (429 y 5xx) se intentan tres veces."""
        import httpx
        for espera in (*ESPERAS_S, 0):
            try:
                r = self.cliente.request(metodo, url, **k)
                dicho = f"HTTP {r.status_code}"
                if r.status_code < 500 and r.status_code != 429:
                    return r
            except httpx.HTTPError as e:
                dicho = f"{type(e).__name__}: {e}"
            if espera:
                self.duerme(espera)
        raise SinDeposito(f"el depósito no respondió en {len(ESPERAS_S) + 1} intentos: {dicho}")

    def _pide(self, metodo: str, url: str, **k):
        r = self._insiste(metodo, url, headers=self._permiso(), **k)
        if r.status_code == 401:  # el pase venció en el camino
            self._pase = None
            r = self._insiste(metodo, url, headers=self._permiso(), **k)
        return r

    def baja(self, nombre: Optional[str] = None) -> tuple[Optional[bytes], str]:
        """Lo guardado y su generación. Nada y ``"0"`` si no está."""
        r = self._pide("GET", f"{self.objetos}/{nombre or self.memoria}", params={"alt": "media"})
        if r.status_code == 404:
            return None, "0"
        if r.status_code != 200:
            raise SinDeposito(f"no se pudo leer la memoria: HTTP {r.status_code}")
        if f"md5={_md5(r.content)}" not in r.headers.get("x-goog-hash", "").replace(" ", "").split(","):
            raise SinDeposito("la memoria llegó distinta de como se guardó")
        return r.content, r.headers["x-goog-generation"]

    def ultima_copia(self) -> Optional[str]:
        """El nombre de la copia diaria más nueva. Falla si el depósito no existe: eso no es una primera vez."""
        r = self._pide("GET", self.objetos, params={"prefix": "copia-"})
        if r.status_code != 200:
            raise SinDeposito(f"no se pudo mirar qué hay guardado: HTTP {r.status_code}")
        copias = r.json().get("items", [])
        return max(copias, key=lambda x: x["updated"])["name"] if copias else None

    def sube(self, cuerpo: bytes, generacion: str) -> None:
        r = self._pide("POST", self.entrada, params={"uploadType": "media", "name": self.memoria, "ifGenerationMatch": generacion}, content=cuerpo)
        if r.status_code == 412:  # pudo ser un intento propio que sí llegó y cuya respuesta se perdió
            r = self._pide("GET", f"{self.objetos}/{self.memoria}")
        if r.status_code != 200:
            raise SinDeposito(f"no se pudo guardar la memoria: HTTP {r.status_code}")
        if r.json().get("md5Hash") != _md5(cuerpo):
            raise SinDeposito("otra vuelta guardó antes que esta")

    def copia(self, nombre: str) -> None:
        """La memoria como está, con otro nombre. La hace Google: no se baja ni se sube nada."""
        r = self._pide("POST", f"{self.objetos}/{self.memoria}/copyTo/b/{self.objetos.split('/')[-2]}/o/{nombre}")
        if r.status_code != 200:
            raise SinDeposito(f"no se pudo hacer la copia del día: HTTP {r.status_code}")


def _va(p: Path) -> bool:
    return p.is_file() and p.name != "turno" and not p.name.endswith(disco.APARTE)


def empaca(raiz: Path) -> bytes:
    """Una descarga que quedó en camino puede estar escribiendo todavía: lo que está a medias no va, y lo que ya no está tampoco."""
    with io.BytesIO() as b:
        with tarfile.open(fileobj=b, mode="w") as t:
            for p in sorted(filter(_va, raiz.rglob("*"))):
                with contextlib.suppress(FileNotFoundError):
                    t.add(p, p.relative_to(raiz).as_posix())
        return b.getvalue()


def desempaca(cuerpo: bytes, raiz: Path) -> None:
    with tarfile.open(fileobj=io.BytesIO(cuerpo)) as t:
        t.extractall(raiz, filter="data")


def _recuerda(deposito: Deposito, raiz: Path, fallas: list[str]) -> str:
    """Deja en la carpeta lo de la vuelta anterior. Devuelve la generación, para guardar encima de esa y no de otra. Si alguien borró la memoria
    se sigue con la copia más nueva: empezar de cero borraría además las copias, una por día."""
    cuerpo, generacion = deposito.baja()
    copia = deposito.ultima_copia() if cuerpo is None else None
    if copia:
        cuerpo, _ = deposito.baja(copia)
        fallas.append(f"{deposito.memoria} no estaba: se siguió con {copia}")
    if cuerpo is not None:
        desempaca(cuerpo, raiz)
    return generacion


def _copia_del_dia(deposito: Deposito, raiz: Path, hoy: str, dia: str) -> None:
    """Una vez al día queda además la de antes, con el nombre del día de la semana: si un error de este programa la arruinara, hay siete."""
    copiada = raiz / "copiada"
    if not copiada.exists() or copiada.read_text() != hoy:
        deposito.copia(f"copia-{dia}.tar")
        copiada.write_text(hoy)


def _dice(fallas: list[str], estado: dict, segundos: float) -> str:
    """Una línea que el registro de Google entiende: con ``severity`` se puede buscar solo lo que falló. Los segundos son lo que se paga: hasta 80
    de promedio es gratis."""
    corto = {k: estado.get(k) for k in ("imagen", "enviado", "contado", "avisos")}
    return json.dumps({"severity": "ERROR" if fallas else "INFO", "message": "; ".join(fallas) or f"bien: la última imagen enviada es la de {estado.get('enviado')} UTC",
                       "segundos": round(segundos), **corto},
                      ensure_ascii=False)


def una_vuelta(deposito: Deposito, raiz: Path, ahora: datetime, calcula: Callable[[Path], int]) -> list[str]:
    """Lo que falló. Primero la memoria, después el cálculo de siempre y al final la memoria nueva. Cada paso puede fallar, por lo que sea, sin
    detener a los otros: a quien tiene una tormenta encima le sirve el cálculo aunque no haya depósito."""
    fallas: list[str] = []

    def hace(que: str, paso: Callable) -> object:
        try:
            return paso()
        except Exception as e:  # noqa: BLE001
            fallas.append(f"{que}: {type(e).__name__}: {e}")
            return None

    generacion = hace("esta vuelta no recuerda las anteriores ni deja nada guardado", lambda: _recuerda(deposito, raiz, fallas))
    hace("la vuelta se cortó", lambda: a_tiempo(lambda: calcula(raiz)))
    if generacion is not None:
        if generacion != "0":
            hace("no quedó la copia del día", lambda: _copia_del_dia(deposito, raiz, f"{ahora:%Y-%m-%d}", DIAS[ahora.weekday()]))
        hace("lo de esta vuelta no quedó guardado", lambda: deposito.sube(empaca(raiz), generacion))
    return fallas + equipo.lee_estado(raiz).get("fallas", ["la vuelta no dejó dicho cómo le fue"])


def main() -> int:
    import httpx
    empezo, clave = time.monotonic(), os.environ.get(tormentas_equipo.SECRETO, "").strip()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as carpeta, httpx.Client(timeout=60, headers={"User-Agent": UA}) as cliente:
        raiz = Path(carpeta) / "tormentas"
        raiz.mkdir()
        fallas = una_vuelta(Deposito(cliente, os.environ["ENSO_CUBETA"]), raiz, datetime.now(timezone.utc),
                            lambda r: tormentas_equipo.una_vuelta(r, lambda: clave, TRABADA_S))
        print(_dice(fallas, equipo.lee_estado(raiz), time.monotonic() - empezo), flush=True)
    return 1 if fallas else 0


if __name__ == "__main__":
    os._exit(main())  # sin esperar a una descarga que no contesta: ya está todo guardado, y cada segundo se paga
