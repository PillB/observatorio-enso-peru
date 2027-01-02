#!/usr/bin/env python3
"""Guarda las imágenes de los radares del SENAMHI (Piura, Ica y Lima) desde un equipo en el Perú.

Para qué: medir si el radar mejora el pronóstico de tormentas (docs/tormentas.md, T30 y T42). El servidor del SENAMHI corta los
pedidos de GitHub, lista solo las últimas 3 horas y guarda las anteriores un tiempo que no anuncia.

    python3 radar_senamhi.py              una vuelta: mira cada radar, baja lo que falta y ordena el archivo
    python3 radar_senamhi.py --instalar   deja una copia en su carpeta y la programa cada 5 minutos (macOS)
    python3 radar_senamhi.py --estado     qué hay guardado, de cuándo es y qué falló (termina en 1 si algo anda mal)
    python3 radar_senamhi.py --drive      desde ahora, los paquetes pasan a tu Google Drive (paso a paso; «--drive no» lo deja)
    python3 radar_senamhi.py --drive github   después de lo anterior: para que GitHub pueda leerlos y examinar el radar
    python3 radar_senamhi.py --disco /Volumes/NOMBRE       desde ahora, los paquetes pasan a ese disco cuando esté conectado
    python3 radar_senamhi.py --sacar PIU 2026-12-22        las imágenes de un día, como PNG
    python3 radar_senamhi.py --reanudar   vuelve a pedir después de una pausa
    python3 radar_senamhi.py --quitar     deja de correr; las imágenes no se borran

No necesita instalar nada: solo Python 3.9 o más nuevo. Qué se pide, en ``radar_plan.py``; cómo se guarda, en
``radar_archivo.py``; cómo se lee el dibujo, en ``radar_dibujo.py``.

Trato con el servidor: un pedido a la vez con una pausa entre uno y otro, solo lo que falta y no más de 500 MB al día, contando
lo que llegó mal. Si responde que no (403, 418 o 429) o pone una página en vez de los datos, no se insiste: se espera cada vez
más, hasta un día. Si no contesta, también se espacia. Fuente: SENAMHI, que hay que citar."""
from __future__ import annotations

import argparse
import contextlib
import email.utils
import http.client
import json
import re
import shutil
import sqlite3
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import disco  # noqa: E402
from enso.nombre import UA  # noqa: E402
from tools import drive, equipo, radar_archivo, radar_dibujo as dibujo, radar_drive, radar_plan as plan  # noqa: E402
from tools.radar_plan import RADARES  # noqa: E402

SERVIDOR = "servicios.senamhi.gob.pe"
LISTA = f"https://{SERVIDOR}/api/meteorology/radars/images?station={{radar}}&product={{producto}}&level={{nivel}}"
RUTA_IMAGEN = "/api/remote-sensing/sat/radar/"
ETIQUETA = "io.github.pillb.observatorio-enso.radar"
CADA_S = 300
PARTES = ("enso/__init__.py", "enso/disco.py", "enso/nombre.py", "tools/__init__.py", "tools/drive.py", "tools/equipo.py", "tools/radar_archivo.py",
          "tools/radar_dibujo.py", "tools/radar_drive.py", "tools/radar_plan.py", "tools/radar_senamhi.py")
SE_PEGAN = ("tools/drive_puerta.js", "tools/drive_puerta.json")  # no corren aquí: van a script.google.com

PAUSA_S = 1.5  # entre un pedido y el siguiente
POR_VUELTA = 12  # imágenes nuevas, y otros tantos pedidos para recuperar las viejas: sin ráfagas
DURA_S = 200  # una vuelta no empieza nada más pasado esto, y la siguiente es a los 300
REVISA_S = 90  # de esos, los que puede llevarse leer lo que ya estaba en la carpeta antes de pedir: a 3 segundos por imagen, 2200 fueron dos horas y media sin una nueva
DE_A = 6  # imágenes que lleva por lo menos un paquete, aunque se pase un poco de la hora: de a menos comprime mal
INTENTOS = 3  # veces que el SENAMHI tiene que decir que no tiene una imagen que él mismo lista
MAXIMO_LISTA, MAXIMO_IMAGEN = 2_000_000, 5_000_000
#: En 24 horas. Recuperar lo viejo se detiene primero, después las de lluvia, y al final queda una por media hora.
TOPE_RECUPERA, TOPE_LLUVIA, TOPE_DIA = 350_000_000, 450_000_000, 500_000_000
#: Con el pronóstico prendido, las que mira, una cada 10 minutos, son 8 MB por hora y 235 MB en un día seco. Para que no le falten aunque llueva todo el día en los
#: tres radares, las otras de lluvia se dejan primero, después las viejas, y recién desde el último tope queda una por media hora.
TOPE_LLUVIA_VIVO, TOPE_VIEJAS_VIVO, TOPE_VIVAS = 300_000_000, 350_000_000, 420_000_000
TOPE_RECUPERA_VIVO = 130_000_000  # lo viejo, además, tiene su propia cuenta
DIA_SECO_VIVO = 235_000_000
RECUPERA = 30  # días hacia atrás, si el SENAMHI todavía los tiene
PISTA = 7  # por dónde se empieza a buscar cuántos guarda; no por ayer, que pudo estar apagado el radar
LIBRE_BYTES = 15_000_000_000  # con menos espacio libre que esto en el disco, no se baja nada
VIEJO = timedelta(minutes=70)  # sin imagen nueva por más de esto, --estado lo dice
AVISA_DESDE = 0.8  # del tope de espacio
RECHAZOS = frozenset({401, 403, 418, 429, 451})


class Respuesta(NamedTuple):
    codigo: int
    cuerpo: bytes
    espera_s: int = 0  # lo que el servidor pidió esperar (Retry-After)
    tipo: str = "image/png"  # con HEAD no viene el cuerpo, y esto dice si era una imagen o una página
    corte: str = ""  # por qué no llegó entera


class NoQuiere(Exception):
    """El servidor dijo que no. No se vuelve a intentar en esta vuelta. ``ocupado``: solo pidió esperar un momento."""

    def __init__(self, motivo: str, espera_s: int = 0, ocupado: bool = False):
        super().__init__(motivo)
        self.espera_s, self.ocupado = espera_s, ocupado


class Cambio(Exception):
    """La fuente respondió algo que no es lo que este programa conoce."""


class SinTiempo(Exception):
    """Se acabó el tiempo de la vuelta: lo que falta sigue en la próxima."""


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


def _segundos(texto: Optional[str]) -> int:
    """``Retry-After``: segundos, o la fecha en que se puede volver."""
    if not texto or texto.strip().isdigit():
        return int(texto or 0)
    try:
        return max(0, int(email.utils.parsedate_to_datetime(texto).timestamp() - time.time()))
    except (TypeError, ValueError):
        return 0


def _lee(r, maximo: int) -> tuple[bytes, str]:
    """Lo que llegó, y qué lo cortó. Cortado o demasiado largo ya se bajó, y tiene que contar para el tope del día."""
    cuerpo = b""
    try:
        while len(cuerpo) <= maximo:
            parte = r.read(min(1 << 16, maximo + 1 - len(cuerpo)))
            if not parte:
                break
            cuerpo += parte
    except (OSError, http.client.HTTPException) as e:
        return cuerpo + getattr(e, "partial", b""), type(e).__name__
    return cuerpo, f"faltaron {r.length} bytes" if r.length else ""


def pide(url: str, maximo: int, metodo: str = "GET") -> Respuesta:
    abre = urllib.request.build_opener(_SinDesvios, urllib.request.HTTPSHandler(context=equipo.tls()))
    pedido = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, image/png"}, method=metodo)
    try:
        with abre.open(pedido, timeout=30) as r:
            cuerpo, corte = _lee(r, maximo)
            return Respuesta(r.status, cuerpo, tipo=r.headers.get("Content-Type", ""), corte=corte)
    except http.client.HTTPException as e:  # una respuesta cortada no es un OSError
        raise OSError(f"{SERVIDOR} cortó la respuesta ({type(e).__name__})") from e
    except urllib.error.HTTPError as e:
        return Respuesta(e.code, _lee(e, 20_000)[0], _segundos(e.headers.get("Retry-After")))


def _dice_que_no(r: Respuesta, que: str) -> None:
    motivo = f"{SERVIDOR} respondió {r.codigo} a {que}"
    if r.codigo in RECHAZOS:
        raise NoQuiere(motivo, r.espera_s)
    if r.codigo == 503 and r.espera_s:
        raise NoQuiere(motivo, r.espera_s, ocupado=True)
    if r.codigo >= 500:
        raise OSError(motivo)


def _acepta(r: Respuesta, que: str, maximo: int) -> Respuesta:
    _dice_que_no(r, que)
    if r.codigo == 404:  # lo que ya no está también llega como página, y no es un «no»
        return r
    if r.cuerpo.lstrip()[:1] == b"<" or r.tipo.startswith("text/html"):
        raise NoQuiere(f"{SERVIDOR} respondió una página en vez de {que}; empieza así: {r.cuerpo.lstrip()[:120]!r}")
    if len(r.cuerpo) > maximo:
        raise Cambio(f"{que} pesa más de {maximo / 1e6:g} MB")
    if r.corte:
        raise OSError(f"{SERVIDOR} cortó {que}: {r.corte}")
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
    if not nombre or nombre[1] != radar_archivo.texto(hora):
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


# --- una vuelta ----------------------------------------------------------------

def _un_rato(seguidas: int) -> timedelta:
    """Dos vueltas seguidas sin suerte no se esperan. Después se prueba cada 10, 20 y al final 30 minutos: el SENAMHI lista 3 horas, así
    que esperar eso no pierde ninguna imagen."""
    return timedelta(minutes=min(30, 10 * (seguidas - 2)), seconds=-CADA_S // 2)


def _un_dia_como_mucho(veces: int) -> timedelta:
    """Para una imagen sola: 1, 2, 4, 8, 16 y 24 horas."""
    return timedelta(hours=min(24, 2 ** min(veces - 1, 5)))


class Vuelta:
    """Los pedidos de una vuelta. Un «no» del servidor frena todo. Lo demás que falla frena solo a ese radar, hasta la vuelta
    siguiente, y a esa imagen por un tiempo más largo: así ni un radar traba a los otros ni una imagen a las demás."""

    def __init__(self, archivo: radar_archivo.Archivo, estado: dict, pide: Callable[..., Respuesta] = pide,
                 reloj: Callable[[], float] = time.time, duerme: Callable[[float], None] = time.sleep):
        self.archivo, self._pide, self.reloj, self.duerme = archivo, pide, reloj, duerme
        self.empezo, self.pedidos = reloj(), 0
        self.fallas: list[str] = []
        self.avisos = archivo.avisos
        self.rastros: list[str] = []
        self.nuevas = self.recuperadas = 0
        self.completo = False  # si ya no falta ninguna de las viejas
        self.leido, self.sin_anotar = False, 0  # si ya se leyó todo lo guardado, y cuántas imágenes sueltas faltan
        self.respondio = False
        self.moldes: dict[str, str] = dict(estado.get("moldes") or {})
        self.vivos = plan.VIVOS if estado.get("vivo") else ()
        self.contesto: dict[str, bool] = dict(estado.get("contesto") or {})  # hoy, a cuánto guarda, si no alcanzó una vuelta
        ahora = self.ahora()
        self.visto = {k: plan.Visto(archivo.conocidas(k, ahora - timedelta(days=RECUPERA + 1), ahora), r.moja) for k, r in RADARES.items()}
        self.gastado, self.gastado_en_viejas = archivo.llegado(ahora), archivo.recuperado(ahora, plan.EN_LISTA)
        self.fuera: set[str] = set()  # radares a los que no se les pide más en esta vuelta
        self._saltea(archivo.esperas(ahora))

    def ahora(self) -> datetime:
        return datetime.fromtimestamp(self.reloj(), timezone.utc)

    def queda(self, hasta: int = DURA_S) -> bool:
        return self.reloj() - self.empezo < hasta

    def cabe(self, tope: int) -> bool:
        """Contando la que se va a pedir, que puede ser tan grande como se acepta."""
        return self.gastado + MAXIMO_IMAGEN <= tope

    def cabe_otra_vieja(self) -> bool:
        if not self.vivos:
            return self.cabe(TOPE_RECUPERA)
        return self.cabe(TOPE_VIEJAS_VIVO) and self.gastado_en_viejas + MAXIMO_IMAGEN <= TOPE_RECUPERA_VIVO

    def _saltea(self, esperas: dict[str, tuple[int, datetime]]) -> None:
        """``esperas``: lo que falló hace poco, por radar («PIU»), por lista («lista PIU») o por imagen («PIU20261225-0415»)."""
        for que, (veces, hasta) in esperas.items():
            clave = que[-3:]
            if clave in RADARES:
                self.fuera.add(clave)
                self.avisos.append(f"{RADARES[clave].nombre}: {veces} vueltas seguidas con fallas; se vuelve a probar a las {hasta:%H:%M} UTC")
            else:
                self.visto[que[:3]].no.add(radar_archivo.momento(que[3:16]))

    def pide(self, url: str, maximo: int, que: str, **con) -> Respuesta:
        if self.pedidos:
            self.duerme(PAUSA_S)
        self.pedidos += 1
        r = self._pide(url, maximo, **con)
        self.gastado += len(r.cuerpo)
        self.archivo.llego(self.ahora(), len(r.cuerpo))
        self.respondio = self.respondio or r.codigo < 500
        return _acepta(r, que, maximo)

    def paso(self, hace: Callable, *con):
        """Lo que falla queda dicho y no detiene lo demás; si nadie lo previó, con su rastro. Devuelve ``None`` si falló."""
        try:
            return hace(*con)
        except (NoQuiere, SinTiempo):
            raise
        except (Cambio, OSError) as e:
            self.fallas.append(str(e) or type(e).__name__)
        except Exception as e:  # noqa: BLE001
            self.fallas.append(f"{type(e).__name__}: {e}")
            self.rastros.append(traceback.format_exc(limit=-6))
        return None

    # --- lo que el SENAMHI lista

    def lista(self, clave: str) -> dict[datetime, str]:
        radar = RADARES[clave]
        r = self.pide(LISTA.format(radar=clave, producto=radar.producto, nivel=radar.nivel), MAXIMO_LISTA, f"la lista de {radar.nombre}")
        hay = lee_lista(clave, r, self.ahora())
        if hay:
            self.moldes[clave] = hay[-1].url.replace(radar_archivo.texto(hay[-1].hora), "{hora}")
        else:
            self.avisos.append(f"{radar.nombre}: el SENAMHI no ofrece imágenes ahora")
        return {i.hora: i.url for i in hay}

    def listas(self) -> dict[str, dict[datetime, str]]:
        """Que la lista falle no frena, en la misma vuelta, lo que se pide por su nombre: si un día deja de servir, las imágenes siguen
        llegando con unas horas de atraso."""
        hay = {}
        if not self.cabe(TOPE_DIA):
            self.avisos.append(f"ya se bajaron {self.gastado / 1e6:.0f} MB en 24 horas, que es el tope: no se pide nada hasta que pasen")
        for clave in [k for k in RADARES if k not in self.fuera and plan.conviene_lista(self.visto[k], self.ahora(), k in self.vivos)]:
            lista = self.paso(self.lista, clave) if self.cabe(TOPE_DIA) else {}
            if lista is None:
                self.archivo.fallo(f"lista {clave}", self.ahora(), _un_rato)
            else:
                self.archivo.salio(f"lista {clave}")
                hay[clave] = lista
        return hay

    def baja_nuevas(self) -> None:
        listas = self.listas()
        for _ in range(POR_VUELTA):
            lluvia, viva = self.cabe(TOPE_LLUVIA_VIVO if self.vivos else TOPE_LLUVIA), self.cabe(TOPE_VIVAS)
            faltan = {k: plan.de_la_lista(self.visto[k], sorted(urls), self.ahora(), lluvia, viva and k in self.vivos)
                      for k, urls in listas.items() if k not in self.fuera}
            clave = plan.mas_nueva(faltan)
            if clave is None or not self.cabe(TOPE_DIA) or not self.queda():
                break
            if not self.de_la_carpeta(clave, faltan[clave]):
                self.nuevas += self.baja(clave, faltan[clave], listas[clave][faltan[clave]], True)

    def de_la_carpeta(self, clave: str, hora: datetime) -> bool:
        """Si ya estaba guardada y solo faltaba anotarla: no se pide otra vez."""
        p = self.archivo.png(clave, hora)
        if not p.exists():
            return False
        self.visto[clave].no.add(hora)
        self.paso(_anota_suelta, self, clave, hora, p)
        return True

    # --- una imagen

    def baja(self, clave: str, hora: datetime, url: str, listada: bool) -> bool:
        """Si se guardó. Una que llega mal, o por la que el servidor falla, se pide otra vez más tarde, cada vez más espaciado: nada de
        eso quiere decir que el SENAMHI no la tenga."""
        cual = f"{clave}{radar_archivo.texto(hora)}"
        llego = self.paso(self._baja, clave, hora, url)
        if llego:
            self.archivo.salio(cual)
        else:
            self.visto[clave].no.add(hora)
        if llego is None:
            self.archivo.fallo(cual, self.ahora(), _un_dia_como_mucho)
            self.archivo.fallo(clave, self.ahora(), _un_rato)
            self.fuera.add(clave)
        else:
            self.archivo.salio(clave)
        if llego is False:
            self._no_la_tiene(clave, hora, listada)
        return bool(llego)

    def _no_la_tiene(self, clave: str, hora: datetime, listada: bool) -> None:
        """Un nombre que se adivinó y da 404 no existe. Una imagen que el SENAMHI lista, o listó, puede tardar en aparecer: se le
        pregunta tres veces, con una hora entre una y otra."""
        que = f"{clave}{radar_archivo.texto(hora)} 404"
        if (listada or self.archivo.fallas(que)) and self.archivo.fallo(que, self.ahora(), lambda _: timedelta(hours=1)) < INTENTOS:
            self.avisos.append(f"{RADARES[clave].nombre}: el SENAMHI lista la imagen de las {hora:%H:%M} UTC y todavía no la tiene")
        else:
            self.archivo.no_esta(clave, hora, self.ahora())

    def _baja(self, clave: str, hora: datetime, url: str) -> bool:
        """Falso si el SENAMHI dice que no la tiene."""
        radar = RADARES[clave]
        r = self.pide(url, MAXIMO_IMAGEN, f"una imagen de {radar.nombre}")
        if r.codigo == 404:
            return False
        if r.codigo != 200:
            raise Cambio(f"{radar.nombre}: una imagen respondió {r.codigo}")
        try:
            ancho, alto = dibujo.medidas(r.cuerpo)
        except dibujo.Roto as e:
            raise Cambio(f"{radar.nombre}: {e}") from e
        if (ancho, alto) != radar.medidas:
            self.avisos.append(f"{radar.nombre}: la imagen mide {ancho}×{alto} y antes {radar.medidas[0]}×{radar.medidas[1]}: cambió el dibujo")
        self.guarda(clave, hora, r.cuerpo, self.ahora())
        return True

    def guarda(self, clave: str, hora: datetime, cuerpo: bytes, bajada: datetime) -> None:
        radar = RADARES[clave]
        leida = self.archivo.pone(clave, hora, cuerpo, bajada, radar.escala, radar.ancho_mapa)
        if leida.aviso:
            self.avisos.append(f"{radar.nombre}: se guardó una imagen que no se pudo leer: {leida.aviso}")
        self.visto[clave].anota(hora, leida.mueve)

    # --- lo que ya no lista

    def url(self, clave: str, hora: datetime) -> str:
        return self.moldes[clave].replace("{hora}", radar_archivo.texto(hora))

    def recupera(self) -> None:
        """Lo que falta de los últimos días: por haber estado apagada, o porque recién se instaló."""
        dias = {k: min(RECUPERA, self._guarda(k)) for k in RADARES if k in self.moldes}
        for _ in range(POR_VUELTA):
            faltan = {k: plan.por_nombre(self.visto[k], RADARES[k].cada, self.ahora(), n) for k, n in dias.items() if k not in self.fuera}
            clave = plan.mas_nueva(faltan)
            self.completo = clave is None and not self.fuera
            if clave is None or not self.cabe_otra_vieja() or not self.queda():
                break
            antes = self.gastado
            self.recuperadas += self.baja(clave, faltan[clave], self.url(clave, faltan[clave]), False)
            self.gastado_en_viejas += self.gastado - antes

    # --- cuánto guarda

    def _guarda(self, clave: str) -> int:
        """Lo último que se midió. Mientras no se pueda medir, ``PISTA``: suponer que no guarda nada sería no recuperar nada."""
        serie = self.archivo.retencion(clave, self.ahora())
        return serie[-1][1] if serie else PISTA

    def _esta(self, clave: str, hora: datetime) -> bool:
        """Pregunta sin bajar nada (HEAD). Solo un 404 dice que no está; lo que no se entiende no concluye nada."""
        if not self.queda():
            raise SinTiempo
        r = self.pide(self.url(clave, hora), 0, f"si guarda una imagen de {RADARES[clave].nombre}", metodo="HEAD")
        if r.codigo not in (200, 404):
            raise Cambio(f"{RADARES[clave].nombre}: preguntar por una imagen vieja respondió {r.codigo}")
        return r.codigo == 200

    def _de_hace(self, clave: str, dias: int) -> list[datetime]:
        """Imágenes de ese día por las que preguntar: las que ya se bajaron, o nombres posibles a dos horas distintas."""
        dia = self.ahora().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=dias)
        tuyas = sorted(h for h in self.visto[clave].hay if h.date() == dia.date())
        if tuyas:
            return tuyas[::max(1, len(tuyas) // 3)][:3]
        return [dia + timedelta(hours=h, minutes=m) for h in (5, 17) for m in range(0, 6, RADARES[clave].cada)]

    def _tiene_de_hace(self, hoy: str, clave: str, dias: int) -> bool:
        que = f"{hoy} {clave} {dias}"
        if que not in self.contesto:
            self.contesto[que] = any(self._esta(clave, h) for h in self._de_hace(clave, dias))
        return self.contesto[que]

    def _averigua(self, hoy: str, clave: str) -> int:
        return plan.mas_vieja(lambda n: self._tiene_de_hace(hoy, clave, n), self._guarda(clave))

    def mira_retencion(self) -> None:
        """Una vez al día y por radar, hasta qué día llega lo que guarda el SENAMHI. Con eso se sabe cuánto se puede recuperar. Si el
        tiempo no alcanza sigue en la vuelta siguiente desde donde quedó; si falla, se prueba mañana."""
        hoy = f"{self.ahora():%Y-%m-%d}"
        self.contesto = {que: hay for que, hay in self.contesto.items() if que.startswith(hoy)}
        with contextlib.suppress(SinTiempo):
            for clave in [k for k in self.moldes if k not in self.fuera and not self.archivo.miro_retencion(hoy, k)]:
                self.archivo.anota_retencion(hoy, clave, self.paso(self._averigua, hoy, clave))

    def _por_mirar(self, hoy: str) -> Iterator[tuple[str, int, str]]:
        """Los días detrás de donde parece terminar, de los radares que hoy se pudieron medir."""
        for clave in [k for k in self.moldes if k not in self.fuera]:
            dia, guarda = (self.archivo.retencion(clave, self.ahora()) or [("", 0)])[-1]
            yield from ((clave, guarda + s, f"{hoy} {clave} {guarda + s}") for s in plan.SALTOS if dia == hoy)

    def _detras(self, hoy: str, clave: str, dias: int) -> bool:
        if self._tiene_de_hace(hoy, clave, dias):
            self.archivo.anota_retencion(hoy, clave, plan.mas_vieja(lambda n: self._tiene_de_hace(hoy, clave, n), dias))
        return True

    def mira_detras(self) -> None:
        """Si lo que parecía el final era un radar apagado. Un día de un radar por vuelta y con el tiempo que sobra, para no demorar nada."""
        hoy = f"{self.ahora():%Y-%m-%d}"
        clave, dias, que = next((x for x in self._por_mirar(hoy) if self.contesto.get(x[2]) is not False), ("", 0, ""))
        with contextlib.suppress(SinTiempo):
            if clave and not self.paso(self._detras, hoy, clave, dias):
                self.contesto[que] = False  # falló: hoy no se vuelve a preguntar

    def corre(self) -> None:
        self.baja_nuevas()
        if self.pedidos and not self.respondio:
            return  # el servidor no contesta: no se le pide nada más
        self.mira_retencion()
        if self.leido:  # una vieja que falta en el índice puede estar en la carpeta, suelta o en un paquete
            self.recupera()
        self.mira_detras()

    def recuerda(self) -> dict:
        """Lo que la vuelta siguiente necesita saber de esta."""
        return {"moldes": self.moldes, "contesto": self.contesto}


def _espera(estado: dict, ahora: datetime, cuanto: timedelta, motivo: str) -> dict:
    return {**estado, "pausaDesde": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", "pausaHasta": f"{ahora + cuanto:%Y-%m-%dT%H:%M:%SZ}", "motivo": motivo}


def pausa(estado: dict, ahora: datetime, no: NoQuiere) -> dict:
    """Después de un «no»: 1 hora, 4 horas y un día, o lo que el servidor pida si es más. Si solo dijo que está ocupado, lo que pida."""
    pedido = timedelta(seconds=min(no.espera_s, 7 * 86400))
    if no.ocupado:
        return _espera(estado, ahora, pedido, str(no))
    veces = int(estado.get("rechazos", 0)) + 1
    return {**_espera(estado, ahora, max(timedelta(hours=min(24, 4 ** (veces - 1))), pedido), str(no)), "rechazos": veces}


def en_pausa(estado: dict, ahora: datetime) -> bool:
    """Una pausa que empieza después de ahora es de cuando el reloj estaba adelantado, y no vale."""
    try:
        return _hora(estado.get("pausaDesde") or estado["pausaHasta"]) <= ahora < _hora(estado["pausaHasta"])
    except (KeyError, TypeError, ValueError):  # sin pausa, o un estado escrito a mano
        return False


def sin_espacio(raiz: Path) -> str:
    libre = shutil.disk_usage(raiz).free
    return "" if libre >= LIBRE_BYTES else f"quedan {libre / 1e9:.0f} GB libres en el disco y se necesitan {LIBRE_BYTES / 1e9:.0f}: no se baja nada"


def _pide_todo(vuelta: Vuelta, estado: dict, ahora: datetime) -> dict:
    """Corre los pedidos y devuelve el estado con lo que se aprendió del servidor: si dijo que no, si no contestó o si anda bien."""
    try:
        vuelta.corre()
    except NoQuiere as e:
        vuelta.fallas.append(str(e))
        return pausa(estado, ahora, e)
    if not vuelta.pedidos:
        return {**estado, "pausaHasta": None, "motivo": None}
    if vuelta.respondio:
        limpio = {"rechazos": 0} if vuelta.nuevas + vuelta.recuperadas else {}
        return {**estado, **limpio, "sinRespuesta": 0, "pausaHasta": None, "motivo": None}
    seguidas = int(estado.get("sinRespuesta", 0)) + 1
    return _espera({**estado, "sinRespuesta": seguidas}, ahora, _un_rato(seguidas), f"{SERVIDOR} no contesta o no hay internet")


# --- el archivo ------------------------------------------------------------------

def _anota_suelta(vuelta: Vuelta, clave: str, hora: datetime, p: Path) -> None:
    cuerpo, bajada = p.read_bytes(), datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
    vuelta.archivo.llego(bajada, len(cuerpo))
    vuelta.guarda(clave, hora, cuerpo, bajada)


def _anota_sueltas(vuelta: Vuelta, hasta: int) -> None:
    """Las que no alcanza a leer cuentan igual en lo bajado hoy: el tope del día no espera a que estén anotadas."""
    quedan = []
    for clave, hora, p in vuelta.archivo.sueltas_sin_anotar():
        if clave in RADARES and vuelta.queda(hasta):
            vuelta.paso(_anota_suelta, vuelta, clave, hora, p)
        elif clave in RADARES:
            quedan.append(p.stat())
    ahora = vuelta.ahora()
    vuelta.sin_anotar = len(quedan)
    vuelta.gastado = vuelta.archivo.llegado(ahora) + sum(x.st_size for x in quedan if x.st_mtime > (ahora - timedelta(days=1)).timestamp())


def _lee_lo_guardado(vuelta: Vuelta, hasta: int) -> None:
    """Lo que está en la carpeta y no en el índice, que no hay que bajar otra vez."""
    vuelta.paso(vuelta.archivo.rehace, lambda: vuelta.queda(hasta))
    vuelta.paso(_anota_sueltas, vuelta, hasta)
    vuelta.leido = vuelta.queda(hasta)


def revisa(vuelta: Vuelta, raiz: Path) -> None:
    """Antes de pedir: lo que un corte dejó a medias, y lo guardado que falta anotar, sin que eso deje a la vuelta sin tiempo para las nuevas."""
    for carpeta in ("imagenes", "paquetes"):
        vuelta.paso(disco.barre, raiz / carpeta)
    _lee_lo_guardado(vuelta, REVISA_S)
    vuelta.paso(vuelta.archivo.relee, vuelta.ahora())


def _termina_de_leer(vuelta: Vuelta) -> None:
    """Con el tiempo que dejaron los pedidos."""
    if not vuelta.leido:
        _lee_lo_guardado(vuelta, DURA_S)
    if not vuelta.leido:
        vuelta.avisos.append(f"leyendo lo que ya estaba guardado, faltan {vuelta.sin_anotar} imágenes: sigue en la próxima vuelta, y hasta entonces no recupera las viejas")


def _empaca(vuelta: Vuelta) -> int:
    """Un paquete se cierra cuando se acaba el tiempo de la vuelta. El 29 de diciembre de 2026 comprimir seis horas de lluvia de una vez llevó 16 minutos, sin bajar una sola nueva."""
    hechos = 0
    while vuelta.queda() and vuelta.archivo.empaca(vuelta.ahora(), lambda van: van < DE_A or vuelta.queda()):
        hechos += 1
    return hechos


def _muda(vuelta: Vuelta, estado: dict) -> dict:
    """Lo que pasó a otro lado, y cómo le va a Google Drive si es ahí."""
    archivo, antes, como = vuelta.archivo, len(vuelta.archivo.paquetes("disco")), {}
    try:
        if drive.es(estado.get("disco")):
            como = radar_drive.muda(archivo, estado, vuelta.ahora(), vuelta.queda)
        else:
            archivo.muda(estado.get("disco"), vuelta.queda)
    except OSError as e:
        vuelta.fallas.append(str(e))
        como = getattr(e, "como", {})
    return {"alDisco": len(archivo.paquetes("disco")) - antes, "drive": como}


def ordena(vuelta: Vuelta, estado: dict) -> dict:
    """Lo que se hace con lo guardado, también en pausa o sin internet: empacar, pasar al disco externo o a Google Drive y no pasar del tope. Que
    uno falle no detiene a los otros, sobre todo al tope. Con Google Drive no se borra nada que no haya subido: si no alcanza el espacio se deja de bajar."""
    en_drive = drive.es(estado.get("disco"))
    return {"paquetes": vuelta.paso(_empaca, vuelta) or 0, **(vuelta.paso(_muda, vuelta, estado) or {"alDisco": 0}),
            "borradas": 0 if en_drive else vuelta.paso(vuelta.archivo.hace_lugar) or 0}


def _que_conviene(elegido: Optional[dict]) -> str:
    if drive.es(elegido):
        return "No se borra ninguna que no haya subido a Google Drive; por qué no suben lo dice --estado"
    return "Conviene conectar el disco externo" if elegido else "Pronto se borrarán las más viejas"


def _avisa(vuelta: Vuelta, estado: dict, hecho: dict, ahora: datetime) -> dict:
    """Lo que necesita a la persona: que ya puede sacar el disco, o que el espacio se está por acabar (una vez por semana)."""
    elegido = estado.get("disco")
    if hecho["alDisco"] and not drive.es(elegido) and not vuelta.archivo.paquetes("aquí", "copiado"):
        equipo.avisa_en_pantalla("Las imágenes de radar ya están en el disco externo. Se puede expulsar.")
    ocupa, semana = vuelta.archivo.ocupa(), f"{ahora:%G-%V}"
    if ocupa < AVISA_DESDE * radar_archivo.TOPE_BYTES or estado.get("avisoEspacio") == semana:
        return estado
    equipo.avisa_en_pantalla(f"Las imágenes de radar ocupan {ocupa / 1e9:.1f} GB de {radar_archivo.TOPE_BYTES / 1e9:.0f}. {_que_conviene(elegido)}.")
    return {**estado, "avisoEspacio": semana}


def _hace_todo(vuelta: Vuelta, raiz: Path, estado: dict, ahora: datetime) -> dict:
    falta = sin_espacio(raiz)
    if falta:
        vuelta.fallas.append(falta)
    revisa(vuelta, raiz)
    if not falta and not en_pausa(estado, ahora):
        estado = {**(vuelta.paso(_pide_todo, vuelta, estado, ahora) or estado), **vuelta.recuerda()}
        equipo.guarda_estado(raiz, estado)  # ya: si algo se corta después, el «no» del servidor tiene que quedar
    _termina_de_leer(vuelta)
    hecho = ordena(vuelta, estado)
    estado = vuelta.paso(_avisa, vuelta, estado, hecho, ahora) or estado
    return {**estado, "nuevas": vuelta.nuevas, "recuperadas": vuelta.recuperadas, "completo": vuelta.completo, "pedidos": vuelta.pedidos, **hecho,
            "fallas": vuelta.fallas, "avisos": vuelta.avisos, "rastros": vuelta.rastros}


DICHO = ("nuevas", "recuperadas", "pedidos", "paquetes", "alDisco", "borradas", "fallas", "avisos", "rastros")


def _corre(raiz: Path, estado: dict, con: dict) -> dict:
    archivo = radar_archivo.abre(raiz)
    try:
        vuelta = Vuelta(archivo, estado, **con)
        return _hace_todo(vuelta, raiz, estado, vuelta.ahora())
    finally:
        archivo.cierra()


def una_vuelta(raiz: Path, **con) -> int:
    with equipo.turno(raiz) as es_mio:
        if not es_mio:
            return 0
        ahora = datetime.fromtimestamp(con.get("reloj", time.time)(), timezone.utc)
        try:
            with equipo.con_limite(equipo.TRABADA_S):
                estado = _corre(raiz, equipo.lee_estado(raiz), con)
        except Exception as e:  # noqa: BLE001 — ni siquiera pudo empezar: que --estado lo diga
            estado = {**equipo.lee_estado(raiz), "nuevas": 0, "recuperadas": 0, "fallas": [f"{type(e).__name__}: {e}"], "avisos": [],
                      "rastros": [traceback.format_exc(limit=-6)]}
        equipo.guarda_estado(raiz, {**estado, "ultimaVuelta": f"{ahora:%Y-%m-%dT%H:%M:%SZ}"})
        equipo.anota(raiz, ahora, **{k: estado[k] for k in DICHO if k in estado})  # para saber después de quién fue un hueco
    if sys.stderr.isatty():  # programada, todo esto queda en el registro; el .log es solo para lo inesperado
        print("\n".join([f"{estado['nuevas']} imágenes nuevas y {estado['recuperadas']} recuperadas", *estado["fallas"], *estado["avisos"]]), file=sys.stderr)
    return 1 if estado["fallas"] else 0


# --- lo que se le dice a una persona --------------------------------------------

def _hace(ahora: datetime, hora: datetime) -> str:
    minutos = int((ahora - hora).total_seconds() // 60)
    return f"hace {minutos} min" if minutos < 120 else f"hace {minutos // 60} h"


def _de_radar(archivo: radar_archivo.Archivo, clave: str, ahora: datetime) -> tuple[str, bool]:
    ultima = archivo.ultima(clave)
    al_dia = ultima is not None and -equipo.ADELANTE <= ahora - ultima <= VIEJO
    dice = f"última imagen {_hace(ahora, ultima)}" if ultima else "ninguna imagen"
    return f"{'bien ' if al_dia else 'FALTA'}  {RADARES[clave].nombre}: {dice}; {plan.dias_de_mirar(archivo.retencion(clave, ahora))}", al_dia


def _faltan_en(cual: str, ruta: str, nombres: list[str]) -> list[str]:
    donde = "Google Drive" if drive.es({"id": cual}) else ruta
    with contextlib.suppress(OSError):  # si no se deja leer, ya se dijo en la primera línea
        no_estan = radar_archivo.lugar({"id": cual, "ruta": ruta}).no_estan(nombres)
        return [f"FALTA  {len(no_estan)} paquetes que ya no están en {donde}: {', '.join(no_estan[:3])}"] if no_estan else []
    return []


def _de_discos(archivo: radar_archivo.Archivo, estado: dict) -> tuple[list[str], bool]:
    """Qué hay en Google Drive y en cada disco externo, y si está todo lo que tendría que estar."""
    en, elegido, aqui = archivo.en_discos(), estado.get("disco"), len(archivo.paquetes("aquí", "copiado"))
    mio = (elegido or {}).get("id")
    alla = len(en.get(mio, ("", []))[1])
    primera, bien = radar_drive.dice(elegido, estado.get("drive") or {}, aqui, alla) if drive.es(elegido) else (equipo.del_disco(elegido, aqui, alla), True)
    lineas = [primera] + [f"en {'otra carpeta de Google Drive' if drive.es({'id': cual}) else f'otro disco externo, {ruta}'}: {len(nombres)} paquetes"
                          for cual, (ruta, nombres) in en.items() if cual != mio]
    faltan = [x for cual, (ruta, nombres) in en.items() for x in _faltan_en(cual, ruta, nombres)]
    return lineas + faltan, bien and not faltan


def _de_lo_viejo(estado: dict, bajado: int) -> str:
    """Si ya se recuperó lo de los últimos días. Es la señal para prender el pronóstico: antes, y mientras lo recuperado cuente para el tope, le faltarían imágenes."""
    sin = [r.nombre for k, r in RADARES.items() if k not in (estado.get("moldes") or {})]
    if not estado.get("completo") or len(sin) == len(RADARES):
        return "lo de los últimos días: todavía se está recuperando"
    espera = bajado > TOPE_VIVAS - DIA_SECO_VIVO and not estado.get("vivo")
    return "lo de los últimos días: ya se recuperó todo lo que el SENAMHI todavía tiene" + (
        f", salvo de {' ni de '.join(sin)}, que no ofreció ninguna imagen" if sin else "") + (
        "; para prender el pronóstico de radar conviene esperar un día" if espera else "")


def _de_vuelta(estado: dict, ahora: datetime) -> tuple[list[str], bool]:
    """Cómo terminó la última vuelta."""
    detenido, fallas = en_pausa(estado, ahora), estado.get("fallas", [])
    lineas = [f"EN PAUSA hasta {_hora(estado['pausaHasta']) - timedelta(hours=5):%d/%m %H:%M} (hora del Perú): {estado.get('motivo')}. "
              "No conviene insistir; para volver antes: --reanudar"] if detenido else []
    return lineas + [f"falló: {f}" for f in fallas] + [f"aviso: {a}" for a in estado.get("avisos", [])], not (detenido or fallas)


def informe(raiz: Path, ahora: datetime) -> tuple[list[str], bool]:
    """Las líneas de ``--estado`` y si todo anda bien."""
    estado = equipo.lee_estado(raiz)
    try:
        archivo = radar_archivo.Archivo(raiz)
    except sqlite3.DatabaseError as e:
        return [f"FALTA  no se puede leer el índice ({e}): si está dañado, la próxima vuelta lo rehace"], False
    try:
        radares = [_de_radar(archivo, clave, ahora) for clave in RADARES]
        discos, bien = _de_discos(archivo, estado)
        lineas = [texto for texto, _ in radares] + [
            f"{archivo.cuantas()} imágenes en esta computadora, {archivo.ocupa() / 1e9:.1f} GB de {radar_archivo.TOPE_BYTES / 1e9:.0f} GB, en {raiz}",
            _de_lo_viejo(estado, archivo.llegado(ahora)),
            f"bajado en 24 horas: {archivo.llegado(ahora) / 1e6:.0f} MB de {TOPE_DIA / 1e6:.0f}", *discos]
    finally:
        archivo.cierra()
    dicho, sin_fallas = _de_vuelta(estado, ahora)
    return lineas + dicho, bien and sin_fallas and all(al_dia for _, al_dia in radares)


# --- lo que se pide a mano -------------------------------------------------------

def instala(raiz: Path) -> str:
    for parte in (*PARTES, *SE_PEGAN):
        equipo.escribe(raiz / "programa" / parte, (Path(__file__).resolve().parents[1] / parte).read_bytes())
    (raiz / "programa" / "radar_senamhi.py").unlink(missing_ok=True)  # la primera versión era un solo archivo
    orden = [sys.executable, str(raiz / "programa" / "tools" / "radar_senamhi.py")]
    equipo.programa_tarea(ETIQUETA, equipo.plist(ETIQUETA, orden, CADA_S, raiz, {"ENSO_RADAR": str(raiz)}))
    return f"Programada cada {CADA_S // 60} minutos con {sys.executable}. Imágenes en {raiz}"


def quita(raiz: Path) -> str:
    equipo.quita_tarea(ETIQUETA)
    return f"Ya no corre. Las imágenes siguen en {raiz}: se pueden borrar a mano"


def reanuda(raiz: Path) -> str:
    equipo.cambia_estado(raiz, rechazos=0, sinRespuesta=0, pausaDesde=None, pausaHasta=None, motivo=None)
    archivo = radar_archivo.Archivo(raiz)
    for clave in RADARES:
        archivo.salio(clave)
        archivo.salio(f"lista {clave}")
    archivo.cierra()
    return "Listo: vuelve a pedir en la próxima vuelta"


def elige_disco(raiz: Path, ruta: str) -> str:
    elegido = disco.elige(Path(ruta).expanduser(), "Radar SENAMHI")
    equipo.cambia_estado(raiz, disco=elegido, drive={})
    return (f"Los paquetes pasan a {elegido['ruta']} cada vez que ese disco esté conectado, y recién cuando se comprueba la copia, en la "
            "vuelta siguiente, se borran de aquí. La primera vez macOS pide permiso para usar el disco")


def saca(raiz: Path, radar: str, dia: str) -> str:
    archivo, donde, n = radar_archivo.Archivo(raiz), raiz / "sacadas" / radar / dia, 0
    try:
        for hora, png in archivo.saca(radar, dia):
            equipo.escribe(donde / f"{hora:%H%M}.png", png)
            n += 1
    finally:
        archivo.cierra()
    return f"{n} imágenes en {donde}" if n else f"no hay imágenes de {radar} del {dia} (hora UTC)"


def _estado(raiz: Path) -> int:
    lineas, bien = informe(raiz, datetime.now(timezone.utc))
    print("\n".join(lineas))
    return 0 if bien else 1


def _hace_a_mano(hace: Callable[[], str]) -> int:
    try:
        print(hace())
        return 0
    except (LookupError, OSError, RuntimeError, dibujo.Roto, sqlite3.DatabaseError) as e:
        print(f"no se pudo: {e}", file=sys.stderr)
        return 1


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Guarda las imágenes de los radares del SENAMHI.")
    una = p.add_mutually_exclusive_group()
    for opcion in ("instalar", "quitar", "reanudar", "estado"):
        una.add_argument(f"--{opcion}", action="store_true")
    una.add_argument("--drive", nargs="?", const="", metavar="URL")
    una.add_argument("--disco", metavar="CARPETA")
    una.add_argument("--sacar", nargs=2, metavar=("RADAR", "AAAA-MM-DD"))
    a, raiz = p.parse_args(argv), equipo.carpeta("radar")
    if a.drive in ("", "github") and sys.platform != "darwin":
        p.error("el paso a paso de Google Drive está hecho solo para macOS; en otro sistema, con la URL de la puerta: --drive URL (docs/drive.md)")
    if (a.instalar or a.quitar) and sys.platform != "darwin":
        p.error("la programación automática está hecha solo para macOS; en otro sistema, correrlo cada 5 minutos con cron")
    pedidas = ((a.instalar, lambda: instala(raiz)), (a.quitar, lambda: quita(raiz)), (a.reanudar, lambda: reanuda(raiz)),
               (a.drive is not None, lambda: radar_drive.pone(raiz, a.drive)), (a.disco, lambda: elige_disco(raiz, a.disco)), (a.sacar, lambda: saca(raiz, *a.sacar)))
    for pedida, hace in pedidas:
        if pedida:
            return _hace_a_mano(hace)
    return _estado(raiz) if a.estado else una_vuelta(raiz)


if __name__ == "__main__":
    sys.exit(main())
