#!/usr/bin/env python3
"""Guarda las imágenes de los radares del SENAMHI (Piura, Ica y Lima), una cada 5 minutos, desde un equipo en el Perú.

Para qué: el SENAMHI lista solo las últimas 36 imágenes de cada radar (3 horas) y su servidor corta los pedidos de GitHub.
Sin un archivo propio no se puede medir si el radar mejora el pronóstico de tormentas (docs/tormentas.md, T30).

    python3 radar_senamhi.py              una vuelta: pide las tres listas y baja lo que falta
    python3 radar_senamhi.py --instalar   deja una copia en su carpeta y la programa cada 5 minutos (macOS)
    python3 radar_senamhi.py --estado     qué hay guardado, de cuándo es y qué falló (termina en 1 si algo anda mal)
    python3 radar_senamhi.py --reanudar   vuelve a pedir después de una pausa
    python3 radar_senamhi.py --quitar     deja de correr; las imágenes no se borran

No necesita instalar nada: solo Python 3.9 o más nuevo. Vive en su propia carpeta, fuera de la del recolector, porque
actualizar el recolector reemplaza su código.

Trato con el servidor: un pedido a la vez con una pausa entre uno y otro, y solo lo que falta. Si responde que no (403, 418
o 429) o pone una página en vez de los datos, no se insiste: se espera cada vez más, hasta un día. Si no contesta, también se
espacia. Fuente: SENAMHI, que hay que citar."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import json
import os
import plistlib
import re
import shutil
import ssl
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

SERVIDOR = "servicios.senamhi.gob.pe"
LISTA = f"https://{SERVIDOR}/api/meteorology/radars/images?station={{radar}}&product={{producto}}&level={{nivel}}"
RUTA_IMAGEN = "/api/remote-sensing/sat/radar/"
# Dice qué es y no de quién: corre en la computadora de una persona, y nadie le preguntó si quiere dar su nombre.
UA = "archivo-radar/1.0 (programa automatico; un pedido a la vez, cada 5 minutos)"
ETIQUETA = "io.github.pillb.observatorio-enso.radar"
CADA_S = 300


class Radar(NamedTuple):
    nombre: str
    producto: str
    nivel: str
    medidas: tuple[int, int]


#: Piura e Ica publican la lluvia estimada en mm/h; Lima, solo la fuerza del eco. Medidas vistas el 24 de diciembre de 2026:
#: si cambian, la imagen se guarda igual y se avisa, porque quien la lea después tiene que volver a ubicar el mapa.
RADARES = {"PIU": Radar("Piura", "R05m_QC_QPE01", "E00p5", (1204, 1296)),
           "ICA": Radar("Ica", "R05m_QC_QPE01", "E00p5", (1237, 1296)),
           "LIM": Radar("Lima", "HRef", "E00p0", (1226, 1296))}

PAUSA_S = 1.5  # entre un pedido y el siguiente
POR_VUELTA = 12  # imágenes; al volver de una noche apagado se pone al día en una hora, sin ráfagas
DURA_S = 240  # una vuelta termina antes de que toque la siguiente
INTENTOS = 3  # por imagen: una que llega mal o ya no está no se pide las 36 veces que sale en la lista
MAXIMO_LISTA, MAXIMO_IMAGEN = 2_000_000, 5_000_000
TOPE_BYTES = 10_000_000_000  # unos 20 días de los tres radares
LIBRE_BYTES = 15_000_000_000  # con menos espacio libre que esto en el disco, no se baja nada
VIEJO = timedelta(minutes=40)  # sin imagen nueva por más de esto, --estado lo dice
RECHAZOS = frozenset({401, 403, 418, 429, 451})
FIRMA = b"\x89PNG\r\n\x1a\n"


class Respuesta(NamedTuple):
    codigo: int
    cuerpo: bytes
    espera_s: int = 0  # lo que el servidor pidió esperar (Retry-After)


class NoQuiere(Exception):
    """El servidor dijo que no. No se vuelve a intentar en esta vuelta."""

    def __init__(self, motivo: str, espera_s: int = 0):
        super().__init__(motivo)
        self.espera_s = espera_s


class Cambio(Exception):
    """La fuente respondió algo que no es lo que este programa conoce."""


class Imagen(NamedTuple):
    radar: str
    hora: datetime
    url: str


# --- red -----------------------------------------------------------------------

class _SinDesvios(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).hostname != SERVIDOR:
            raise Cambio(f"{SERVIDOR} desvía a otro servidor: {newurl[:120]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _tls() -> ssl.SSLContext:
    """Los certificados del sistema y, si está, certifi: el Python de python.org para macOS viene sin ninguno."""
    contexto = ssl.create_default_context()
    try:
        import certifi
        contexto.load_verify_locations(cafile=certifi.where())
    except ImportError:
        if sys.platform == "darwin" and Path("/etc/ssl/cert.pem").exists():
            contexto.load_verify_locations(cafile="/etc/ssl/cert.pem")
    return contexto


def _segundos(texto: Optional[str]) -> int:
    return int(texto) if texto and texto.strip().isdigit() else 0


def pide(url: str, maximo: int) -> Respuesta:
    abre = urllib.request.build_opener(_SinDesvios, urllib.request.HTTPSHandler(context=_tls()))
    pedido = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, image/png"})
    try:
        with abre.open(pedido, timeout=30) as r:
            cuerpo = r.read(maximo + 1)
            if len(cuerpo) > maximo:
                raise Cambio(f"respuesta de más de {maximo // 1_000_000} MB: {url}")
            if r.length:  # faltó parte de lo que el servidor dijo que mandaba
                raise OSError(f"{SERVIDOR} cortó la respuesta: faltaron {r.length} bytes")
            return Respuesta(r.status, cuerpo)
    except http.client.HTTPException as e:  # una respuesta cortada no es un OSError
        raise OSError(f"{SERVIDOR} cortó la respuesta ({type(e).__name__})") from e
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, e.read(20_000), _segundos(e.headers.get("Retry-After")))


def _acepta(r: Respuesta, que: str) -> Respuesta:
    if r.codigo in RECHAZOS:
        raise NoQuiere(f"{SERVIDOR} respondió {r.codigo} a {que}", r.espera_s)
    if r.codigo >= 500:
        raise OSError(f"{SERVIDOR} respondió {r.codigo} a {que}")
    if r.codigo == 404:  # lo que ya no está también llega como página, y no es un «no»
        return r
    if r.cuerpo.lstrip()[:1] == b"<":
        raise NoQuiere(f"{SERVIDOR} respondió una página en vez de {que}; empieza así: {r.cuerpo.lstrip()[:120]!r}")
    return r


# --- la lista ------------------------------------------------------------------

def _hora(texto: str) -> datetime:
    return datetime.strptime(texto, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _imagen(radar: str, dato: dict) -> Imagen:
    """Una entrada de la lista. La hora viene dos veces, en ``validAt`` y en el nombre del archivo: si no dicen lo mismo, una de
    las dos cambió de sentido (de hora UTC a hora del Perú, por ejemplo) y no se adivina cuál."""
    hora, url = _hora(dato["validAt"]), dato["url"]
    partes = urllib.parse.urlsplit(url)
    if partes.scheme != "https" or partes.hostname != SERVIDOR or not partes.path.startswith(RUTA_IMAGEN):
        raise Cambio(f"la imagen está en otro lugar: {url[:160]}")
    nombre = re.fullmatch(r"Radar[A-Za-z]+_(\d{8}-\d{4})_[A-Za-z0-9_]+\.png", partes.path.rsplit("/", 1)[-1])
    if not nombre or nombre[1] != f"{hora:%Y%m%d-%H%M}":
        raise Cambio(f"el nombre no dice la misma hora que la lista ({dato['validAt']}): {url[:160]}")
    return Imagen(radar, hora, url)


def lee_lista(radar: str, r: Respuesta, ahora: datetime) -> list[Imagen]:
    """Las imágenes que ofrece el SENAMHI, de la más vieja a la más nueva. Con el radar apagado responde 404 con un mensaje: es una
    lista vacía y no una falla."""
    try:
        doc = json.loads(r.cuerpo)
        datos = doc["data"]
        if r.codigo == 404 and datos is None and "message" in doc:
            return []
        if r.codigo != 200:
            raise Cambio(f"{RADARES[radar].nombre}: la lista respondió {r.codigo}")
        imagenes = sorted({_imagen(radar, d) for d in datos}, key=lambda i: i.hora)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        raise Cambio(f"{RADARES[radar].nombre}: la lista cambió de forma ({type(e).__name__}: {e}); empieza así: {r.cuerpo[:120]!r}") from e
    if imagenes and imagenes[-1].hora > ahora + timedelta(minutes=15):
        raise Cambio(f"{RADARES[radar].nombre}: la última imagen dice {imagenes[-1].hora:%d/%m %H:%M} UTC, que todavía no llega")
    return imagenes


# --- la imagen -----------------------------------------------------------------

def revisa_png(cuerpo: bytes) -> tuple[int, int]:
    """Ancho y alto, si el archivo está entero. Cada parte de un PNG trae su suma: así se ve una bajada cortada o alterada."""
    if not cuerpo.startswith(FIRMA):
        raise Cambio(f"no es un PNG; empieza así: {cuerpo[:60]!r}")
    lugar, medidas = len(FIRMA), (0, 0)
    while lugar + 12 <= len(cuerpo):
        largo, tipo = struct.unpack(">I4s", cuerpo[lugar:lugar + 8])
        fin = lugar + 8 + largo
        if fin + 4 > len(cuerpo) or zlib.crc32(cuerpo[lugar + 4:fin]) != struct.unpack(">I", cuerpo[fin:fin + 4])[0]:
            raise Cambio(f"el PNG llegó cortado o dañado ({len(cuerpo)} bytes)")
        if tipo == b"IHDR":
            medidas = struct.unpack(">II", cuerpo[lugar + 8:lugar + 16])
        if tipo == b"IEND":
            return medidas
        lugar = fin + 4
    raise Cambio(f"el PNG llegó cortado ({len(cuerpo)} bytes)")


# --- la carpeta ----------------------------------------------------------------

def carpeta(cual: str = "radar") -> Path:
    fija = os.environ.get(f"ENSO_{cual.upper()}")
    if fija:
        return Path(fija)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "ObservatorioENSO" / cual
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "observatorio-enso" / cual


def destino(raiz: Path, i: Imagen) -> Path:
    return raiz / "imagenes" / i.radar / f"{i.hora:%Y-%m-%d}" / f"{i.hora:%H%M}.png"


def guardadas(raiz: Path) -> list[Path]:
    """Solo lo que este programa guardó, de lo más viejo a lo más nuevo."""
    suyas = (p for radar in RADARES for p in (raiz / "imagenes" / radar).glob("[0-9]*-[0-9]*-[0-9]*/[0-9][0-9][0-9][0-9].png"))
    return sorted(suyas, key=lambda p: (p.parent.name, p.name, p.parent.parent.name))


def escribe(donde: Path, cuerpo: bytes) -> None:
    """Entero o nada: un corte de luz a mitad no deja una imagen a medias con nombre de buena."""
    donde.parent.mkdir(parents=True, exist_ok=True)
    borrador = donde.with_suffix(".parcial")
    try:
        borrador.write_bytes(cuerpo)
        os.replace(borrador, donde)
    finally:
        borrador.unlink(missing_ok=True)


def anota(raiz: Path, ahora: datetime, **datos) -> None:
    registro = raiz / "registro" / f"{ahora:%Y-%m-%d}.jsonl"
    registro.parent.mkdir(parents=True, exist_ok=True)
    with registro.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"cuando": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", **datos}, ensure_ascii=False) + "\n")


def lee_estado(raiz: Path) -> dict:
    try:
        estado = json.loads((raiz / "estado.json").read_text(encoding="utf-8"))
        return estado if isinstance(estado, dict) else {}
    except (OSError, ValueError):
        return {}


def guarda_estado(raiz: Path, estado: dict) -> None:
    escribe(raiz / "estado.json", json.dumps(estado, ensure_ascii=False, indent=1).encode())


@contextlib.contextmanager
def turno(raiz: Path) -> Iterator[bool]:
    """Falso si otra vuelta está en marcha: dos a la vez pedirían lo mismo dos veces."""
    raiz.mkdir(parents=True, exist_ok=True)
    with (raiz / "turno").open("w") as f:
        try:
            if fcntl:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def hace_lugar(raiz: Path, tope: int = TOPE_BYTES) -> int:
    """Borra las imágenes más viejas hasta entrar en el tope. Devuelve cuántas borró."""
    todas = [(p, p.stat().st_size) for p in guardadas(raiz)]
    sobra, borradas = sum(b for _, b in todas) - tope, 0
    for p, pesa in todas:
        if sobra <= 0:
            break
        p.unlink()
        sobra, borradas = sobra - pesa, borradas + 1
        if not any(p.parent.iterdir()):
            p.parent.rmdir()
    return borradas


# --- una vuelta ----------------------------------------------------------------

class Vuelta:
    """Una vuelta por los tres radares. Lo que falla en uno no frena a los otros; un «no» del servidor frena todo."""

    def __init__(self, raiz: Path, pide: Callable[[str, int], Respuesta] = pide, reloj: Callable[[], float] = time.time,
                 duerme: Callable[[float], None] = time.sleep, intentos: Optional[dict] = None):
        self.raiz, self._pide, self.reloj, self.duerme = raiz, pide, reloj, duerme
        self.empezo, self.pedidos = reloj(), 0
        self.fallas: list[str] = []
        self.avisos: list[str] = []
        self.nuevas = 0
        self.respondio = False
        self.intentos: dict[str, int] = dict(intentos or {})

    def ahora(self) -> datetime:
        return datetime.fromtimestamp(self.reloj(), timezone.utc)

    def pide(self, url: str, maximo: int, que: str) -> Respuesta:
        if self.pedidos:
            self.duerme(PAUSA_S)
        self.pedidos += 1
        return _acepta(self._pide(url, maximo), que)

    def listas(self) -> dict[str, list[Imagen]]:
        """Lo que falta de cada radar, sin lo que ya se pidió ``INTENTOS`` veces."""
        faltan = {}
        for clave, radar in RADARES.items():
            try:
                r = self.pide(LISTA.format(radar=clave, producto=radar.producto, nivel=radar.nivel), MAXIMO_LISTA, f"la lista de {radar.nombre}")
                hay = lee_lista(clave, r, self.ahora())
                self.respondio = True
                if not hay:
                    self.avisos.append(f"{radar.nombre}: el SENAMHI no ofrece imágenes ahora")
                faltan[clave] = [i for i in hay if not destino(self.raiz, i).exists() and self.intentos.get(i.url, 0) < INTENTOS]
            except (Cambio, OSError) as e:
                self.fallas.append(str(e) or type(e).__name__)
        return faltan

    def baja(self, i: Imagen) -> None:
        radar = RADARES[i.radar]
        self.intentos[i.url] = self.intentos.get(i.url, 0) + 1
        r = self.pide(i.url, MAXIMO_IMAGEN, f"una imagen de {radar.nombre}")
        base = {"radar": i.radar, "hora": f"{i.hora:%Y-%m-%dT%H:%M:%SZ}", "url": i.url}
        if r.codigo == 404:
            anota(self.raiz, self.ahora(), **base, falta="el SENAMHI la listó y ya no la tiene")
            return
        if r.codigo != 200:
            raise Cambio(f"{radar.nombre}: una imagen respondió {r.codigo}")
        ancho, alto = revisa_png(r.cuerpo)
        if (ancho, alto) != radar.medidas:
            self.avisos.append(f"{radar.nombre}: la imagen mide {ancho}×{alto} y antes {radar.medidas[0]}×{radar.medidas[1]}: cambió el dibujo")
        escribe(destino(self.raiz, i), r.cuerpo)
        anota(self.raiz, self.ahora(), **base, bytes=len(r.cuerpo), sha256=hashlib.sha256(r.cuerpo).hexdigest(), medidas=[ancho, alto])
        self.nuevas += 1
        del self.intentos[i.url]

    def corre(self) -> None:
        for i in en_orden(self.listas())[:POR_VUELTA]:
            if self.reloj() - self.empezo > DURA_S:
                break
            try:
                self.baja(i)
            except (Cambio, OSError) as e:
                self.fallas.append(str(e) or type(e).__name__)


def en_orden(faltan: dict[str, list[Imagen]]) -> list[Imagen]:
    """Primero la más nueva de cada radar y después las más viejas, que son las que el SENAMHI está por dejar de listar."""
    nuevas = [f[-1] for f in faltan.values() if f]
    return nuevas + sorted((i for f in faltan.values() for i in f[:-1]), key=lambda i: i.hora)


def pausa(estado: dict, ahora: datetime, motivo: str, espera_s: int = 0) -> dict:
    """Después de un «no»: 1 hora, 4 horas y un día, o lo que el servidor pida si es más."""
    veces = int(estado.get("rechazos", 0)) + 1
    horas = min(24, 4 ** (veces - 1))
    hasta = ahora + max(timedelta(hours=horas), timedelta(seconds=min(espera_s, 7 * 86400)))
    return {**estado, "rechazos": veces, "pausaHasta": f"{hasta:%Y-%m-%dT%H:%M:%SZ}", "motivo": motivo}


def espacia(estado: dict, ahora: datetime, seguidas: int) -> dict:
    """Si el servidor no contesta (o no hay internet) tres vueltas seguidas, se prueba cada 10, 20 y al final 30 minutos: el SENAMHI
    lista 3 horas, así que esperar eso no pierde ninguna imagen."""
    if seguidas < 3:
        return estado
    hasta = ahora + timedelta(minutes=min(30, 10 * (seguidas - 2)), seconds=-CADA_S // 2)
    return {**estado, "pausaHasta": f"{hasta:%Y-%m-%dT%H:%M:%SZ}", "motivo": f"{SERVIDOR} no contesta o no hay internet"}


def en_pausa(estado: dict, ahora: datetime) -> bool:
    try:
        return ahora < _hora(estado["pausaHasta"])
    except (KeyError, TypeError, ValueError):  # sin pausa, o un estado escrito a mano
        return False


def sin_espacio(raiz: Path) -> str:
    libre = shutil.disk_usage(raiz).free
    return "" if libre >= LIBRE_BYTES else f"quedan {libre / 1e9:.0f} GB libres en el disco y se necesitan {LIBRE_BYTES / 1e9:.0f}: no se baja nada"


def _pide_todo(vuelta: Vuelta, estado: dict, ahora: datetime) -> dict:
    """Corre la vuelta y devuelve el estado con lo que se aprendió del servidor: si dijo que no, si no contestó o si anda bien."""
    try:
        vuelta.corre()
    except NoQuiere as e:
        vuelta.fallas.append(str(e))
        return pausa(estado, ahora, str(e), e.espera_s)
    if vuelta.respondio:
        limpio = {"rechazos": 0} if vuelta.nuevas else {}
        return {**estado, **limpio, "sinRespuesta": 0, "pausaHasta": None, "motivo": None}
    seguidas = int(estado.get("sinRespuesta", 0)) + 1
    return espacia({**estado, "sinRespuesta": seguidas}, ahora, seguidas)


def una_vuelta(raiz: Path, **con) -> int:
    with turno(raiz) as es_mio:
        estado = lee_estado(raiz)
        vuelta = Vuelta(raiz, intentos=estado.get("intentos"), **con)
        ahora = vuelta.ahora()
        if not es_mio or en_pausa(estado, ahora):
            return 0
        falta = sin_espacio(raiz)
        if falta:
            vuelta.fallas.append(falta)
        else:
            estado = _pide_todo(vuelta, estado, ahora)
        dicho = {"nuevas": vuelta.nuevas, "fallas": vuelta.fallas, "avisos": vuelta.avisos}
        anota(raiz, ahora, vuelta=True, **dicho)  # para saber después si un hueco fue del radar, del servidor o de este equipo
        recientes = dict(list(vuelta.intentos.items())[-200:])
        guarda_estado(raiz, {**estado, **dicho, "ultimaVuelta": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", "intentos": recientes, "borradas": hace_lugar(raiz)})
    if sys.stderr.isatty():  # programada, todo esto queda en el registro; el .log es solo para lo inesperado
        print("\n".join([f"{vuelta.nuevas} imágenes nuevas", *vuelta.fallas, *vuelta.avisos]), file=sys.stderr)
    return 1 if vuelta.fallas else 0


# --- lo que se le dice a una persona --------------------------------------------

def _hace(ahora: datetime, hora: datetime) -> str:
    minutos = int((ahora - hora).total_seconds() // 60)
    return f"hace {minutos} min" if minutos < 120 else f"hace {minutos // 60} h"


def _ultima(raiz: Path, radar: str) -> Optional[datetime]:
    suyas = [p for p in guardadas(raiz) if p.parent.parent.name == radar]
    return datetime.strptime(suyas[-1].parent.name + suyas[-1].stem, "%Y-%m-%d%H%M").replace(tzinfo=timezone.utc) if suyas else None


def _de_radar(raiz: Path, clave: str, ahora: datetime) -> tuple[str, bool]:
    ultima = _ultima(raiz, clave)
    al_dia = ultima is not None and ahora - ultima <= VIEJO
    dice = f"última imagen {_hace(ahora, ultima)}" if ultima else "ninguna imagen"
    return f"{'bien ' if al_dia else 'FALTA'}  {RADARES[clave].nombre}: {dice}", al_dia


def informe(raiz: Path, ahora: datetime) -> tuple[list[str], bool]:
    """Las líneas de ``--estado`` y si todo anda bien."""
    estado, radares, todas = lee_estado(raiz), [_de_radar(raiz, clave, ahora) for clave in RADARES], guardadas(raiz)
    lineas = [texto for texto, _ in radares]
    lineas.append(f"{len(todas)} imágenes, {sum(p.stat().st_size for p in todas) / 1e9:.1f} GB de {TOPE_BYTES / 1e9:.0f} GB, en {raiz}")
    detenido, fallas, avisos = en_pausa(estado, ahora), estado.get("fallas", []), estado.get("avisos", [])
    if detenido:
        lineas.append(f"EN PAUSA hasta {_hora(estado['pausaHasta']) - timedelta(hours=5):%d/%m %H:%M} (hora del Perú): {estado.get('motivo')}. "
                      "No conviene insistir; para volver antes: --reanudar")
    lineas += [f"falló: {f}" for f in fallas] + [f"aviso: {a}" for a in avisos]
    return lineas, not (detenido or fallas) and all(al_dia for _, al_dia in radares)


# --- macOS ---------------------------------------------------------------------

def plist(etiqueta: str, orden: list[str], cada_s: int, raiz: Path, entorno: dict[str, str]) -> bytes:
    return plistlib.dumps({
        "Label": etiqueta, "ProgramArguments": orden, "RunAtLoad": True,
        # Con horas fijas, macOS corre al despertar la que se perdió dormida; con StartInterval se la salta.
        "StartCalendarInterval": [{"Minute": m} for m in range(0, 60, cada_s // 60)],
        "ProcessType": "Background", "LowPriorityIO": True, "StandardOutPath": "/dev/null",
        "StandardErrorPath": str(raiz / "launchd.log"), "EnvironmentVariables": {"PYTHONUTF8": "1", **entorno}})


def ruta_plist(etiqueta: str = ETIQUETA) -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{etiqueta}.plist"


def _launchctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["launchctl", *args], capture_output=True, text=True, timeout=60)


def programa_tarea(etiqueta: str, tarea: bytes) -> None:
    """La deja corriendo desde ya y cada vez que la persona inicia sesión. Reemplaza a la anterior."""
    ruta_plist(etiqueta).parent.mkdir(parents=True, exist_ok=True)
    ruta_plist(etiqueta).write_bytes(tarea)
    dominio = f"gui/{os.getuid()}"
    _launchctl("bootout", f"{dominio}/{etiqueta}")
    for espera in (1, 2, 4, 8, 0):  # la anterior puede estar terminando todavía
        r = _launchctl("bootstrap", dominio, str(ruta_plist(etiqueta)))
        if not r.returncode or not espera:
            break
        time.sleep(espera)
    if r.returncode:
        raise RuntimeError(f"launchctl no cargó la tarea: {r.stderr.strip() or r.stdout.strip()}")


def quita_tarea(etiqueta: str) -> None:
    lugar = f"gui/{os.getuid()}/{etiqueta}"
    r = _launchctl("bootout", lugar)
    existia = ruta_plist(etiqueta).exists()
    ruta_plist(etiqueta).unlink(missing_ok=True)
    if existia and r.returncode and _launchctl("print", lugar).returncode == 0:
        raise RuntimeError(f"la tarea sigue cargada: {r.stderr.strip()}")


def instala(raiz: Path) -> str:
    programa = raiz / "programa" / "radar_senamhi.py"
    escribe(programa, Path(__file__).read_bytes())
    programa_tarea(ETIQUETA, plist(ETIQUETA, [sys.executable, str(programa)], CADA_S, raiz, {"ENSO_RADAR": str(raiz)}))
    return f"Programada cada {CADA_S // 60} minutos con {sys.executable}. Imágenes en {raiz}"


def quita(raiz: Path) -> str:
    quita_tarea(ETIQUETA)
    return f"Ya no corre. Las imágenes siguen en {raiz}: se pueden borrar a mano"


def reanuda(raiz: Path) -> str:
    guarda_estado(raiz, {**lee_estado(raiz), "rechazos": 0, "sinRespuesta": 0, "pausaHasta": None, "motivo": None})
    return "Listo: vuelve a pedir en la próxima vuelta"


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Guarda las imágenes de los radares del SENAMHI.")
    una = p.add_mutually_exclusive_group()
    for opcion in ("instalar", "quitar", "reanudar", "estado"):
        una.add_argument(f"--{opcion}", action="store_true")
    a, raiz = p.parse_args(argv), carpeta()
    if (a.instalar or a.quitar) and sys.platform != "darwin":
        p.error("la programación automática está hecha solo para macOS; en otro sistema, correrlo cada 5 minutos con cron")
    if a.estado:
        lineas, bien = informe(raiz, datetime.now(timezone.utc))
        print("\n".join(lineas))
        return 0 if bien else 1
    for pedida, hace in ((a.instalar, instala), (a.quitar, quita), (a.reanudar, reanuda)):
        if pedida:
            print(hace(raiz))
            return 0
    return una_vuelta(raiz)


if __name__ == "__main__":
    sys.exit(main())
