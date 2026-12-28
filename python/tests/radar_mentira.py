"""Un SENAMHI de mentira para las pruebas del archivo de radar: sirve la lista y las imágenes por su nombre, con lluvia donde se le diga.

La forma de la lista, los nombres, el 404 con mensaje de un radar apagado y la página de 146 bytes por una imagen que no está son
los del servidor de verdad (24 y 25 de diciembre de 2026). El dibujo es inventado y chico; la barra de colores es la de verdad."""
from __future__ import annotations

import json
import os
import struct
import zlib
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools import radar_dibujo as dibujo, radar_plan as plan, radar_senamhi as rs

AHORA = datetime(2026, 12, 25, 4, 22, tzinfo=timezone.utc)
CARPETA = {"PIU": "PIU/R05m/PPI/00p5/RadarPIU_{h}_R05m_E00p5_QC_QPE01.png", "ICA": "ICA/R05m/PPI/00p5/RadarICA_{h}_R05m_E00p5_QC_QPE01.png",
           "LIM": "LIM/HRef/PPI/00p0/RadarLima_{h}_HRef_E00p0.png"}
ANCHO, ALTO, MAPA = 64, 30, 48  # en vez de 1204 × 1296
NO_ESTA = (b"<html>\r\n<head><title>404 Not Found</title></head>\r\n<body>\r\n<center><h1>404 Not Found</h1></center>\r\n"
           b"<hr><center>nginx</center>\r\n</body>\r\n</html>\r\n")
BARRA_DBZ = tuple(c or f"{i:02x}5599" for i, c in enumerate(dibujo.DBZ.colores))


def achica(monkeypatch) -> None:
    monkeypatch.setattr(dibujo, "PANEL", (2, 26))
    monkeypatch.setattr(dibujo, "BARRA", 28)
    for clave, radar in plan.RADARES.items():
        monkeypatch.setitem(plan.RADARES, clave, radar._replace(medidas=(ANCHO, ALTO), ancho_mapa=MAPA, moja=40))


def _parte(tipo: bytes, datos: bytes) -> bytes:
    return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos))


def png(filas: list[bytes], ancho: int, color: int = 6, prof: int = 8) -> bytes:
    """``filas`` ya traen adelante el número de su filtro."""
    cabeza = struct.pack(">IIBBBBB", ancho, len(filas), prof, color, 0, 0, 0)
    return dibujo.FIRMA + _parte(b"IHDR", cabeza) + _parte(b"IDAT", zlib.compress(b"".join(filas))) + _parte(b"IEND", b"")


def imagen(radar: str, manchas=(), barra=None, ancho: int = ANCHO, alto: int = ALTO, pesa: int = 0) -> bytes:
    """Fondo gris, la barra abajo, y ``manchas``: (fila, columna, lado, casilla contando desde 1). ``pesa``: cuántos bytes de más."""
    colores = barra or (dibujo.MM_H.colores if radar != "LIM" else BARRA_DBZ)
    puntos = [[b"\xcc\xcc\xcc\xff"] * ancho for _ in range(alto)]
    puntos[-2] = [bytes.fromhex(colores[int(x * len(colores) / ancho)]) + b"\xff" for x in range(ancho)]
    for y, x, lado, casilla in manchas:
        for fila in puntos[y:y + lado]:
            fila[x:x + lado] = [bytes.fromhex(colores[casilla - 1]) + b"\xff"] * lado
    sale = png([b"\0" + b"".join(f) for f in puntos], ancho)
    return sale[:-12] + _parte(b"tEXt", bytes(pesa)) + sale[-12:] if pesa else sale


def deja(raiz: Path, radar: str, horas, manchas=()) -> None:
    """Imágenes en la carpeta y no en el índice, bajadas a su hora: las de la versión anterior."""
    for h in horas:
        donde = raiz / f"imagenes/{radar}/{h:%Y-%m-%d}/{h:%H%M}.png"
        donde.parent.mkdir(parents=True, exist_ok=True)
        donde.write_bytes(imagen(radar, manchas))
        os.utime(donde, (h.timestamp() + 420,) * 2)


def entrada(radar: str, hora: datetime, **otra) -> dict:
    return {"id": 0, "label": f"{hora:%d/%m/%Y %H:%M}", "date": f"{hora:%Y-%m-%d}", "time": f"{hora:%H:%M}", "validAt": f"{hora:%Y-%m-%dT%H:%M:%SZ}",
            "url": f"https://{rs.SERVIDOR}{rs.RUTA_IMAGEN}{CARPETA[radar].format(h=f'{hora:%Y%m%d-%H%M}')}", **otra}


def lista(datos, codigo: int = 200) -> rs.Respuesta:
    cuerpo = {"status": codigo == 200, "message": "Operación exitosa" if datos else "No hay imágenes de radar", "data": datos}
    return rs.Respuesta(codigo, json.dumps(cuerpo).encode(), tipo="application/json")


class Senamhi:
    """El servidor y el reloj. ``llueve(radar, hora)`` dice qué manchas trae esa imagen; ``cambia`` reemplaza la respuesta de las direcciones que
    contienen un texto; ``pesa`` son los bytes de más de cada imagen, y ``mandado`` lo que salió del servidor y a qué hora. Con
    ``solo`` los otros radares están apagados desde siempre."""

    def __init__(self, ahora: datetime = AHORA, guarda=30, llueve=lambda radar, hora: (), solo: str = ""):
        self.ahora, self.guarda, self.llueve, self.solo = ahora, {k: guarda for k in plan.RADARES}, llueve, solo
        self.cambia, self.pedidos, self.siestas, self.apagados = {}, [], [], set()
        self.pesa, self.mandado = 0, []

    def existe(self, radar: str, hora: datetime) -> bool:
        """Lima publica cada 5 o 6 minutos, sin hora fija."""
        minuto = hora.hour * 60 + hora.minute
        sale = minuto % 5 == 0 if radar != "LIM" else minuto in {int(5.5 * k) for k in (minuto // 5.5, minuto // 5.5 + 1)}
        dia = self.ahora.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=self.guarda[radar])
        return sale and self.solo in ("", radar) and dia <= hora <= self.ahora - timedelta(minutes=6) and (radar, hora) not in self.apagados

    def horas(self, radar: str) -> list[datetime]:
        minutos = (self.ahora.replace(second=0, microsecond=0) - timedelta(minutes=k) for k in range(240))
        return sorted([h for h in minutos if self.existe(radar, h)][:36])

    def pide(self, url: str, maximo: int, metodo: str = "GET") -> rs.Respuesta:
        self.pedidos.append(url if metodo == "GET" else f"{metodo} {url}")
        otra = next((r for parte, r in self.cambia.items() if parte in url), None)
        if isinstance(otra, Exception):
            raise otra
        r = otra or self._sirve(url)
        r = r if metodo == "GET" else r._replace(cuerpo=b"")
        self.mandado.append((self.ahora, len(r.cuerpo)))
        return r

    def en_un_dia(self) -> int:
        """Lo más que mandó en 24 horas seguidas."""
        return max(sum(n for t, n in self.mandado if desde <= t < desde + timedelta(days=1)) for desde, _ in self.mandado)

    def _sirve(self, url: str) -> rs.Respuesta:
        if "station=" in url:
            horas = self.horas(url.split("station=")[1][:3])
            return lista([entrada(url.split("station=")[1][:3], h) for h in horas] or None, 200 if horas else 404)
        radar, hora = url.split(rs.RUTA_IMAGEN)[1][:3], rs.radar_archivo.momento(url.rsplit("/", 1)[-1].split("_")[1])
        if not self.existe(radar, hora):
            return rs.Respuesta(404, NO_ESTA, tipo="text/html")
        return rs.Respuesta(200, imagen(radar, self.llueve(radar, hora), pesa=self.pesa))

    def duerme(self, s: float) -> None:
        self.siestas.append(s)
        self.ahora += timedelta(seconds=s)

    def vuelta(self, raiz: Path) -> int:
        self.pedidos.clear()
        return rs.una_vuelta(raiz, pide=self.pide, reloj=lambda: self.ahora.timestamp(), duerme=self.duerme)

    def pasan(self, raiz: Path, horas: float) -> list[str]:
        """La computadora encendida ese tiempo, con una vuelta cada 5 minutos. Devuelve todo lo que pidió."""
        pedidos, hasta = [], self.ahora + timedelta(hours=horas)
        while self.ahora < hasta:
            proxima = self.ahora + timedelta(minutes=5)
            self.vuelta(raiz)
            pedidos += self.pedidos
            self.ahora = max(self.ahora, proxima)
        return pedidos

    def bajadas(self) -> list[str]:
        return [u.rsplit("/", 1)[-1] for u in self.pedidos if u.startswith("https") and u.endswith(".png")]


def pedidas(pedidos: list[str], radar: str = "") -> Counter:
    """Cuántas veces se pidió cada imagen, sin contar las preguntas de si está."""
    return Counter(u for u in pedidos if u.startswith("https") and u.endswith(".png") and f"{rs.RUTA_IMAGEN}{radar}" in u)


def minutos(horas) -> set[int]:
    """En qué minuto de la media hora caen."""
    return {h.minute % 30 for h in horas}


def medias(horas, desde: datetime, hasta: datetime) -> set[datetime]:
    return {plan.media_hora(h) for h in horas if desde < h < hasta}


def guardadas(raiz: Path, radar: str) -> list[datetime]:
    """Las que hay, sueltas o en un paquete."""
    a = rs.radar_archivo.Archivo(raiz)
    try:
        return sorted(h for h, (esta, _) in a.conocidas(radar, datetime(2020, 1, 1), datetime(2100, 1, 1)).items() if esta)
    finally:
        a.cierra()
