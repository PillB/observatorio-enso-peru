"""El archivo de imágenes de radar en la computadora: un índice de lo que hay, los paquetes, el tope de espacio, y Google Drive o un disco externo.

``indice.sqlite`` tiene una fila por imagen (y por imagen que el SENAMHI no tenía) y sobrevive a los archivos: dice de cuándo
era, su huella, cuánta lluvia dibujaba y en qué paquete quedó. Si el índice se pierde o se daña, se rehace leyendo los archivos.
Lo que falta o está dañado se olvida, y así se vuelve a pedir. Lo anotado con una fecha que todavía no llega no se toma en
cuenta: es de cuando el reloj de la computadora estaba adelantado.

    imagenes/PIU/2026-12-25/0415.png   recién bajada, tal como la dio el SENAMHI
    paquetes/PIU/2026-12-25_00.xz      seis horas juntas (00 a 05 UTC), dos días después
"""
from __future__ import annotations

import contextlib
import hashlib
import itertools
import json
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional, Union

from enso import disco
from tools import drive, equipo, radar_dibujo as dibujo

#: En un paquete ya no está el archivo del SENAMHI sino el dibujo, así que se espera por si hay que comparar algo.
REPOSO = timedelta(days=2)
TOPE_BYTES = 5_000_000_000
INDICE = "indice.sqlite"
PAQUETE = re.compile(r"([A-Z]{3}/\d{4}-\d\d-\d\d_\d\d)(?:-(\d+))?\.xz")

TABLAS = """
CREATE TABLE IF NOT EXISTS imagenes (
  radar TEXT, hora TEXT,          -- UTC, como en el nombre del SENAMHI: 20261225-0415
  bajada TEXT, bytes INT, sha256 TEXT,  -- del archivo que mandó el SENAMHI
  huella TEXT,                    -- del dibujo; vacía si no se pudo abrir, y entonces no se empaca
  cuenta TEXT, mueve INT,         -- puntos por casilla de la escala, y los que llegan a 1 mm/h y no son fijos; vacíos si no se pudo
                                  -- leer, y -1 si se rehizo el índice y salió de un paquete: no se contó de nuevo
  lugar TEXT,                     -- 'suelta', 'paquete', 'no está' (el SENAMHI no la tenía) o 'borrada'
  paquete TEXT, PRIMARY KEY (radar, hora)) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS paquetes (nombre TEXT PRIMARY KEY, bytes INT, sha256 TEXT,
  lugar TEXT,                     -- 'aquí'; 'copiado': aquí y en el disco externo o en Drive, sin comprobar en otra vuelta; 'disco': solo allá;
                                  -- 'borrado' o 'dañado'
  disco TEXT,                     -- en cuál
  leido TEXT);                    -- cuándo se leyó entero por última vez para ver si cambió; vacío si todavía no
CREATE TABLE IF NOT EXISTS discos (id TEXT PRIMARY KEY, ruta TEXT);
CREATE TABLE IF NOT EXISTS llegado (cuando TEXT, bytes INT);  -- todo lo que mandó el SENAMHI, también lo que no sirvió
CREATE TABLE IF NOT EXISTS esperas (que TEXT PRIMARY KEY, veces INT, desde TEXT, hasta TEXT);  -- lo que falló y hasta cuándo no se pide
CREATE TABLE IF NOT EXISTS retencion (dia TEXT, radar TEXT, dias INT, PRIMARY KEY (dia, radar));  -- vacío: ese día no se pudo averiguar
"""


class Leida(NamedTuple):
    """Lo que se supo de una imagen al abrirla."""

    huella: Optional[str]
    cuenta: Optional[list[int]]
    mueve: Optional[int]
    aviso: str = ""


def texto(hora: datetime) -> str:
    return f"{hora:%Y%m%d-%H%M}"


def momento(t: str) -> datetime:
    return datetime.strptime(t, "%Y%m%d-%H%M").replace(tzinfo=timezone.utc)


def _pesa(archivo: Path) -> int:
    return archivo.stat().st_size if archivo.exists() else 0


def _es_o_falta(archivo: Path, suma: str) -> bool:
    return not archivo.exists() or disco.sha256(archivo) == suma


class EnDisco:
    """Un disco externo como lugar donde quedan los paquetes. ``drive.Drive`` sabe hacer lo mismo."""

    nombre = "el disco externo"

    def __init__(self, elegido: dict):
        self.elegido, self.ruta = elegido, Path(elegido["ruta"])

    def esta(self) -> bool:
        """Si se puede escribir ahora."""
        return disco.puesto(self.elegido) is not None

    sigue = esta  # se puede desconectar entre un paquete y otro

    def prepara(self, nombres: list[str]) -> None:
        """Nada que averiguar antes."""

    def tiene(self, nombre: str, suma: str) -> bool:
        return (self.ruta / nombre).exists() and disco.sha256(self.ruta / nombre) == suma

    def se_puede(self, nombre: str, suma: str) -> bool:
        return _es_o_falta(self.ruta / nombre, suma)

    def copia(self, origen: Path, nombre: str, suma: str) -> None:
        disco.copia(origen, self.ruta / nombre, suma)

    def no_estan(self, nombres: list[str]) -> list[str]:
        """Con el disco desconectado no se sabe, y no falta ninguno."""
        return [n for n in nombres if not (self.ruta / n).exists()] if self.esta() else []

    def alcanza(self, nombre: str) -> None:
        """Falla con ``LookupError`` si ahora no se puede leer de ahí."""
        if not self.esta():
            raise LookupError(f"{nombre} está en el disco externo {self.ruta}: hay que conectarlo")
        if self.no_estan([nombre]):
            raise LookupError(f"{nombre} tendría que estar en el disco externo {self.ruta} y ya no está")

    def abre(self, nombre: str, _: str) -> contextlib.AbstractContextManager[Path]:
        return contextlib.nullcontext(self.ruta / nombre)


Lugar = Union[EnDisco, drive.Drive]


def lugar(elegido: dict) -> Lugar:
    return drive.Drive(elegido) if drive.es(elegido) else EnDisco(elegido)


def _borra(archivo: Path) -> None:
    archivo.unlink(missing_ok=True)
    with contextlib.suppress(OSError):  # quedan otras en la carpeta, o ya no está
        archivo.parent.rmdir()


class Archivo:
    """Falla con ``sqlite3.DatabaseError`` si el índice está dañado; ``abre`` lo arregla."""

    def __init__(self, raiz: Path):
        self.raiz = raiz
        self.avisos: list[str] = []
        raiz.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(raiz / INDICE, timeout=30)
        try:
            self.db.executescript(TABLAS)
            como = self._pregunta("PRAGMA quick_check(1)")[0][0]
            if como != "ok":
                raise sqlite3.DatabaseError(como)
        except sqlite3.DatabaseError:
            self.db.close()
            raise

    def cierra(self) -> None:
        self.db.close()

    def _pregunta(self, sql: str, *datos) -> list[tuple]:
        return self.db.execute(sql, datos).fetchall()

    # --- lo que hay

    def png(self, radar: str, hora: datetime) -> Path:
        return self.raiz / "imagenes" / radar / f"{hora:%Y-%m-%d}" / f"{hora:%H%M}.png"

    def paquete(self, nombre: str) -> Path:
        return self.raiz / "paquetes" / nombre

    def conocidas(self, radar: str, desde: datetime, ahora: datetime) -> dict[datetime, tuple[bool, Optional[int]]]:
        """Por hora: si el SENAMHI la tenía, y cuántos puntos con lluvia se mueven."""
        filas = self._pregunta("SELECT hora, lugar, mueve FROM imagenes WHERE radar = ? AND hora >= ? AND (lugar != 'no está' OR bajada <= ?)",
                               radar, texto(desde), texto(ahora))
        return {momento(h): (lugar != "no está", mueve) for h, lugar, mueve in filas}

    def ultima(self, radar: str) -> Optional[datetime]:
        hora = self._pregunta("SELECT max(hora) FROM imagenes WHERE radar = ? AND lugar != 'no está'", radar)[0][0]
        return momento(hora) if hora else None

    def cuantas(self) -> int:
        """En esta computadora: sueltas o en un paquete que no está en el disco externo."""
        return self._pregunta("SELECT count(*) FROM imagenes i LEFT JOIN paquetes p ON p.nombre = i.paquete "
                              "WHERE i.lugar = 'suelta' OR (i.lugar = 'paquete' AND p.lugar IN ('aquí', 'copiado'))")[0][0]

    def paquetes(self, *lugares: str) -> list[str]:
        return [n for n, in self._pregunta(f"SELECT nombre FROM paquetes WHERE lugar IN ({', '.join('?' * len(lugares))}) ORDER BY nombre", *lugares)]

    # --- lo que mandó el SENAMHI y lo que no quiso mandar

    def llego(self, ahora: datetime, cuantos: int) -> None:
        with self.db:
            self.db.execute("DELETE FROM llegado WHERE cuando < ?", (texto(ahora - equipo.REGISTRO),))
            self.db.execute("INSERT INTO llegado VALUES (?, ?)", (texto(ahora), cuantos))

    def llegado(self, ahora: datetime) -> int:
        """Cuántos bytes en las últimas 24 horas."""
        return self._pregunta("SELECT coalesce(sum(bytes), 0) FROM llegado WHERE cuando BETWEEN ? AND ?", texto(ahora - timedelta(days=1)), texto(ahora))[0][0]

    def recuperado(self, ahora: datetime, tarde: timedelta) -> int:
        """De esos, cuántos son de imágenes que llegaron más de ``tarde`` después de su hora."""
        filas = self._pregunta("SELECT hora, bajada, bytes FROM imagenes WHERE bajada BETWEEN ? AND ?", texto(ahora - timedelta(days=1)), texto(ahora))
        return sum(n for hora, bajada, n in filas if momento(bajada) - momento(hora) > tarde)

    def fallas(self, que: str) -> int:
        return (self._pregunta("SELECT veces FROM esperas WHERE que = ?", que) or [(0,)])[0][0]

    def fallo(self, que: str, ahora: datetime, espera: Callable[[int], timedelta]) -> int:
        """Anota que falló otra vez y hasta cuándo no se pide. Devuelve cuántas van."""
        veces = 1 + self.fallas(que)
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO esperas VALUES (?, ?, ?, ?)", (que, veces, texto(ahora), texto(ahora + espera(veces))))
        return veces

    def salio(self, que: str) -> None:
        """Olvida las fallas de ``que`` y de lo que empieza igual y sigue con un espacio."""
        with self.db:
            self.db.execute("DELETE FROM esperas WHERE que = ? OR que LIKE ?", (que, f"{que} %"))

    def esperas(self, ahora: datetime) -> dict[str, tuple[int, datetime]]:
        """Lo que todavía no toca volver a pedir: cuántas veces falló y hasta cuándo."""
        filas = self._pregunta("SELECT que, veces, hasta FROM esperas WHERE desde <= ? AND hasta > ?", texto(ahora), texto(ahora))
        return {que: (veces, momento(hasta)) for que, veces, hasta in filas}

    # --- lo que entra

    def _fila(self, radar: str, hora: datetime, **campos) -> None:
        campos = {"radar": radar, "hora": texto(hora), **campos}
        with self.db:
            self.db.execute(f"INSERT OR REPLACE INTO imagenes ({', '.join(campos)}) VALUES ({', '.join('?' * len(campos))})", tuple(campos.values()))

    def _lee(self, radar: str, hora: datetime, cuerpo: bytes, escala: dibujo.Escala, ancho_mapa: int) -> Leida:
        huella = None
        try:
            partes = dibujo.abre(cuerpo)
            huella = partes.huella
            ll = dibujo.lluvia(partes, escala, ancho_mapa)
        except dibujo.Roto as e:
            return Leida(huella, None, None, str(e))
        donde = self.raiz / f"fijos-{radar}.z"
        fijos = dibujo.lee_fijos(donde)
        if hora.minute < 5:
            equipo.escribe(donde, dibujo.guarda_fijos(dibujo.aprende(fijos, ll.casillas, escala.desde)))
        return Leida(huella, ll.cuenta, dibujo.se_mueve(ll.casillas, fijos, escala.desde))

    def pone(self, radar: str, hora: datetime, cuerpo: bytes, ahora: datetime, escala: dibujo.Escala, ancho_mapa: int) -> Leida:
        """Guarda la imagen y lo que dice. Si no se puede leer se guarda igual: el dibujo cambió y la imagen vale."""
        donde = self.png(radar, hora)
        if not donde.exists() or donde.read_bytes() != cuerpo:
            equipo.escribe(donde, cuerpo)
        leida = self._lee(radar, hora, cuerpo, escala, ancho_mapa)
        self._fila(radar, hora, bajada=texto(ahora), bytes=len(cuerpo), sha256=hashlib.sha256(cuerpo).hexdigest(), huella=leida.huella,
                   cuenta=json.dumps(leida.cuenta) if leida.cuenta else None, mueve=leida.mueve, lugar="suelta")
        return leida

    def bajadas(self, radar: str) -> dict[datetime, datetime]:
        """De cada imagen que se tiene, a qué hora llegó. No están las de un índice que se rehízo leyendo los paquetes: su hora de llegada se perdió."""
        filas = self._pregunta("SELECT hora, bajada FROM imagenes WHERE radar = ? AND lugar != 'no está' AND bajada IS NOT NULL ORDER BY hora", radar)
        return {momento(hora): momento(bajada) for hora, bajada in filas}

    def no_esta(self, radar: str, hora: datetime, ahora: datetime) -> None:
        self._fila(radar, hora, bajada=texto(ahora), bytes=0, lugar="no está")

    def sueltas_sin_anotar(self) -> Iterator[tuple[str, datetime, Path]]:
        """PNG que están en la carpeta y no en el índice, de lo más nuevo a lo más viejo: los de la versión anterior, los de un corte de
        luz o los que alguien devolvió a mano. Los que ya están en un paquete se borran: su paquete se revisó antes de anotarlo."""
        anotadas = {(r, h): lugar for r, h, lugar in self._pregunta("SELECT radar, hora, lugar FROM imagenes")}
        for p in sorted((self.raiz / "imagenes").glob("[A-Z]*/[0-9]*/[0-9]*.png"), key=lambda p: p.parts[-2:], reverse=True):
            radar, hora = p.parent.parent.name, self._hora_de(p)
            lugar = anotadas.get((radar, texto(hora))) if hora else "suelta"
            if lugar == "paquete":
                _borra(p)
            elif lugar != "suelta":
                yield radar, hora, p

    def _hora_de(self, p: Path) -> Optional[datetime]:
        """Nada si el archivo o su carpeta no se llaman como los de este programa («2026-12-25 copia»): es de la persona."""
        with contextlib.suppress(ValueError):
            hora = momento(p.parent.name.replace("-", "") + "-" + p.stem)
            return hora if p == self.png(p.parent.parent.name, hora) else None
        return None

    def rehace(self, sigue: Callable[[], bool] = lambda: True) -> int:
        """Pone de acuerdo el índice con la carpeta de paquetes: anota los que no estaban, de lo más nuevo a lo más viejo, y olvida
        los que ya no están. Devuelve cuántos anotó."""
        aqui, nuevos = set(self.paquetes("aquí", "copiado", "dañado")), 0
        hay = {f"{p.parent.name}/{p.name}": p for p in (self.raiz / "paquetes").glob("*/*.xz")}
        for nombre in sorted(filter(PAQUETE.fullmatch, hay.keys() - aqui), key=lambda n: n[4:], reverse=True):
            if not sigue():
                break
            nuevos += self._reconoce(nombre, hay[nombre])
        for nombre in aqui - hay.keys():
            self._pierde(nombre)
        return nuevos

    def _reconoce(self, nombre: str, archivo: Path) -> bool:
        try:
            self._anota_paquete(nombre, archivo, [(g.hora, g.partes.huella) for g in dibujo.desempaca(archivo)])
            return True
        except dibujo.Roto:
            self._anota_paquete(nombre, archivo, [])
            self._pierde(nombre)
        except OSError as e:  # puede ser pasajero: se prueba otra vez en la vuelta siguiente
            self.avisos.append(f"no se pudo leer el paquete {nombre}: {e}")
        return False

    def relee(self, ahora: datetime) -> None:
        """Lee entero un paquete y lo compara con su suma: primero los que nunca se leyeron, del más nuevo al más viejo, y después el que
        hace más que no se lee. Uno que se dañó en el disco se nota así mientras el SENAMHI todavía tiene sus imágenes."""
        fila = self._pregunta("SELECT nombre, sha256 FROM paquetes WHERE lugar = 'aquí' "
                              "ORDER BY CASE WHEN leido <= ? THEN leido ELSE '' END, substr(nombre, 5) DESC, nombre LIMIT 1", texto(ahora))
        for nombre, suma in fila:
            with self.db:  # antes de leerlo: uno que no se deja leer no puede tapar a los demás
                self.db.execute("UPDATE paquetes SET leido = ? WHERE nombre = ?", (texto(ahora), nombre))
            if disco.sha256(self.paquete(nombre)) != suma:
                self._pierde(nombre)

    # --- los paquetes

    def _anota_paquete(self, nombre: str, archivo: Path, imagenes: list[tuple[str, str]]) -> None:
        radar, dia = nombre[:3], nombre[4:14].replace("-", "")
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO paquetes (nombre, bytes, sha256, lugar) VALUES (?, ?, ?, 'aquí')",
                            (nombre, archivo.stat().st_size, disco.sha256(archivo)))
            self.db.executemany("INSERT INTO imagenes (radar, hora, huella, mueve, lugar, paquete) VALUES (?, ?, ?, -1, 'paquete', ?) "
                                "ON CONFLICT (radar, hora) DO UPDATE SET lugar = 'paquete', paquete = excluded.paquete",
                                [(radar, f"{dia}-{h}", huella, nombre) for h, huella in imagenes])

    def _solo_alla(self, nombre: str) -> bool:
        """Si había una copia en el disco externo, que falte aquí no pierde nada."""
        with self.db:
            return bool(self.db.execute("UPDATE paquetes SET lugar = 'disco' WHERE nombre = ? AND lugar = 'copiado'", (nombre,)).rowcount)

    def _pierde(self, nombre: str) -> None:
        """Falta o no es el que se guardó. Se aparta (no se copia ni se lee más) y sus imágenes se olvidan."""
        if self._solo_alla(nombre):
            return
        with self.db:
            antes = self.db.execute("UPDATE paquetes SET lugar = 'dañado' WHERE nombre = ? AND lugar != 'dañado'", (nombre,)).rowcount
            cuantas = self.db.execute("DELETE FROM imagenes WHERE paquete = ?", (nombre,)).rowcount
        if antes:
            self.avisos.append(f"el paquete {nombre} está dañado o ya no está ({cuantas} imágenes): lo que el SENAMHI todavía tenga se vuelve a pedir")

    @staticmethod
    def _numerados(nombre: str) -> Iterator[str]:
        """Ese nombre, y después el mismo con -2, -3…"""
        base, n = PAQUETE.fullmatch(nombre).groups()
        return (f"{base}{'' if k == 1 else f'-{k}'}.xz" for k in itertools.count(int(n or 1)))

    def _usado(self, nombre: str) -> bool:
        """También si está solo en la carpeta: el índice se pudo perder."""
        return self.paquete(nombre).exists() or bool(self._pregunta("SELECT 1 FROM paquetes WHERE nombre = ?", nombre))

    def empaca(self, ahora: datetime, sigue: Callable[[int], bool] = lambda van: True) -> Optional[str]:
        """Junta las seis horas más viejas que ya reposaron, si las hay. Devuelve el nombre del paquete. ``sigue``: con tantas adentro, si entra otra; cuando
        dice que no, el paquete se cierra y las demás van en otro."""
        antes = texto(ahora - REPOSO)
        grupo = self._pregunta(
            "SELECT radar, substr(hora, 1, 8), substr(hora, 10, 2) / 6 FROM imagenes WHERE lugar = 'suelta' AND huella IS NOT NULL "
            "GROUP BY 1, 2, 3 HAVING max(hora) < ? AND max(bajada) NOT BETWEEN ? AND ? ORDER BY 2, 3, 1 LIMIT 1",
            antes, texto(ahora - timedelta(days=1)), texto(ahora))
        if not grupo:
            return None
        radar, dia, parte = grupo[0]
        horas = [momento(h) for h, suma in self._pregunta(
            "SELECT hora, sha256 FROM imagenes WHERE radar = ? AND substr(hora, 1, 8) = ? AND substr(hora, 10, 2) / 6 = ? AND lugar = 'suelta' "
            "AND huella IS NOT NULL ORDER BY hora", radar, dia, parte) if self._sigue_ahi(radar, h, suma)]
        if not horas:
            return self.empaca(ahora, sigue)
        # Si llegaron más imágenes de esas horas después de armar el primero, van en otro.
        nombre = next(n for n in self._numerados(f"{radar}/{dia[:4]}-{dia[4:6]}-{dia[6:]}_{parte * 6:02d}.xz") if not self._usado(n))
        destino = self.paquete(nombre)
        entran: list[datetime] = []

        def de_a_una() -> Iterator[dibujo.Guardada]:
            for h in itertools.takewhile(lambda _: not entran or sigue(len(entran)), horas):
                entran.append(h)
                yield dibujo.Guardada(f"{h:%H%M}", dibujo.abre(self.png(radar, h).read_bytes()))
        dibujo.empaca(destino, de_a_una())
        self._anota_paquete(nombre, destino, [(f"{h:%H%M}", "") for h in entran])
        for h in entran:
            _borra(self.png(radar, h))
        return nombre

    def _sigue_ahi(self, radar: str, hora: str, suma: str) -> bool:
        """Una imagen que ya no está o que se dañó no puede dejar trabado el paquete de las demás: se olvida."""
        p = self.png(radar, momento(hora))
        if p.exists() and disco.sha256(p) == suma:
            return True
        with self.db:
            self.db.execute("DELETE FROM imagenes WHERE radar = ? AND hora = ?", (radar, hora))
        _borra(p)
        self.avisos.append(f"la imagen {radar} {hora} estaba dañada o ya no estaba: si el SENAMHI todavía la tiene, se vuelve a pedir")
        return False

    # --- el espacio

    def ocupa(self) -> int:
        return sum(p.stat().st_size for carpeta in ("imagenes", "paquetes") for p in (self.raiz / carpeta).rglob("*.*") if p.is_file())

    def hace_lugar(self, tope: Optional[int] = None) -> int:
        """Borra lo más viejo hasta entrar en el tope. Devuelve cuántas imágenes se perdieron. Toca solo lo que está en el índice."""
        sobra, borradas = self.ocupa() - (TOPE_BYTES if tope is None else tope), 0
        if sobra <= 0:
            return 0
        cosas = self._pregunta("SELECT substr(nombre, 5, 10), nombre FROM paquetes WHERE lugar IN ('aquí', 'copiado', 'dañado') UNION ALL "
                               "SELECT substr(hora, 1, 4) || '-' || substr(hora, 5, 2) || '-' || substr(hora, 7, 2) || '~' || substr(hora, 10), "
                               "radar || hora FROM imagenes WHERE lugar = 'suelta' ORDER BY 1")
        for _, que in cosas:
            if sobra <= 0:
                break
            es_paquete = que.endswith(".xz")
            sobra -= _pesa(self.paquete(que) if es_paquete else self.png(que[:3], momento(que[3:])))
            borradas += self._borra_paquete(que) if es_paquete else self._borra_suelta(que)
        return borradas

    def _borra_paquete(self, nombre: str) -> int:
        """Primero se anota. Si se corta en medio, el archivo que sobra se vuelve a anotar en la vuelta siguiente."""
        borradas = 0
        if not self._solo_alla(nombre):
            with self.db:
                self.db.execute("UPDATE paquetes SET lugar = 'borrado' WHERE nombre = ?", (nombre,))
                borradas = self.db.execute("UPDATE imagenes SET lugar = 'borrada' WHERE paquete = ?", (nombre,)).rowcount
        _borra(self.paquete(nombre))
        return borradas

    def _borra_suelta(self, que: str) -> int:
        radar, hora = que[:3], que[3:]
        with self.db:
            borradas = self.db.execute("UPDATE imagenes SET lugar = 'borrada' WHERE radar = ? AND hora = ?", (radar, hora)).rowcount
        _borra(self.png(radar, momento(hora)))
        return borradas

    # --- el disco externo, o Google Drive

    def muda(self, elegido: Optional[dict], sigue: Callable[[], bool] = lambda: True) -> int:
        """Pasa los paquetes al disco elegido, si está conectado, o a Google Drive. Una vuelta copia, y otra posterior comprueba la copia
        donde quedó y recién ahí borra lo de esta computadora: un disco que se desconecta puede perder lo que dijo que guardó. Devuelve
        cuántos quedaron solo allá."""
        if not elegido or not (alla := lugar(elegido)).esta():
            return 0
        cual, mudados = elegido["id"], 0
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO discos VALUES (?, ?)", (cual, elegido["ruta"]))
        for hace, cuales in ((self._comprueba, "lugar = 'copiado' AND disco = ?"), (self._copia, "lugar = 'aquí' OR (lugar = 'copiado' AND disco != ?)")):
            filas = self._pregunta(f"SELECT nombre, sha256 FROM paquetes WHERE {cuales} ORDER BY substr(nombre, 5), nombre", cual)
            for k, (nombre, suma) in enumerate(filas):
                if not sigue() or not alla.sigue():
                    return mudados
                if k % drive.DE_A == 0:
                    alla.prepara([n for n, _ in filas[k:k + drive.DE_A]])
                mudados += self._uno(hace, nombre, suma, alla, cual)
        return mudados

    def _uno(self, hace: Callable[..., bool], nombre: str, suma: str, alla: Lugar, cual: str) -> bool:
        """Lo que le pasa a un solo paquete no deja esperando a los demás."""
        try:
            return hace(nombre, suma, alla, cual)
        except drive.Falla as e:
            if e.codigo not in drive.DE_UN_PAQUETE:
                raise
            self.avisos.append(f"{nombre} sigue en esta computadora: {e}")
            return False

    def _comprueba(self, nombre: str, suma: str, alla: Lugar, _: str) -> bool:
        if alla.tiene(nombre, suma):
            self._borra_paquete(nombre)
            return True
        self.avisos.append(f"la copia de {nombre} no quedó bien en {alla.nombre}: se hace otra vez")
        with self.db:
            self.db.execute("UPDATE paquetes SET lugar = 'aquí' WHERE nombre = ?", (nombre,))
        return False

    def _copia(self, nombre: str, suma: str, alla: Lugar, cual: str) -> bool:
        """Lo que ya hay allá no se pisa nunca: puede ser de otra computadora, o de antes de perder el índice. Si con ese
        nombre hay otro distinto, este toma el siguiente libre, aquí y allá."""
        origen = self.paquete(nombre)
        if not origen.exists() or disco.sha256(origen) != suma:
            self._pierde(nombre)
            return False
        nuevo = next(n for n in self._numerados(nombre) if (n == nombre or not self._usado(n)) and alla.se_puede(n, suma))
        if nuevo != nombre:
            os.replace(origen, self.paquete(nuevo))
        with self.db:
            self.db.execute("UPDATE paquetes SET nombre = ? WHERE nombre = ?", (nuevo, nombre))
            self.db.execute("UPDATE imagenes SET paquete = ? WHERE paquete = ?", (nuevo, nombre))
        alla.copia(self.paquete(nuevo), nuevo, suma)
        with self.db:
            self.db.execute("UPDATE paquetes SET lugar = 'copiado', disco = ? WHERE nombre = ?", (cual, nuevo))
        return False

    def en_discos(self) -> dict[str, tuple[str, list[str]]]:
        """Por disco: su ruta y los paquetes que están solo ahí."""
        salen: dict[str, tuple[str, list[str]]] = {}
        for cual, ruta, nombre in self._pregunta("SELECT d.id, d.ruta, p.nombre FROM paquetes p JOIN discos d ON d.id = p.disco "
                                                 "WHERE p.lugar = 'disco' ORDER BY 2, 3"):
            salen.setdefault(cual, (ruta, []))[1].append(nombre)
        return salen

    # --- cuánto guarda el SENAMHI

    def anota_retencion(self, dia: str, radar: str, dias: Optional[int]) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO retencion VALUES (?, ?, ?)", (dia, radar, dias))

    def miro_retencion(self, dia: str, radar: str) -> bool:
        return bool(self._pregunta("SELECT 1 FROM retencion WHERE dia = ? AND radar = ?", dia, radar))

    def retencion(self, radar: str, ahora: datetime) -> list[tuple[str, int]]:
        return self._pregunta("SELECT dia, dias FROM retencion WHERE radar = ? AND dia <= ? AND dias IS NOT NULL ORDER BY dia", radar, f"{ahora:%Y-%m-%d}")

    # --- lo que se pide de vuelta

    def saca(self, radar: str, dia: str) -> Iterator[tuple[datetime, bytes]]:
        """Las imágenes de un día (AAAA-MM-DD, UTC) como PNG. Si una parte está en un disco externo que no está puesto, o ya no está en
        Google Drive, dice cuál y no da ninguna."""
        junto, lugares = dia.replace("-", ""), {}
        paquetes = self._pregunta("SELECT p.nombre, p.sha256, p.lugar, d.id, d.ruta FROM paquetes p LEFT JOIN discos d ON d.id = p.disco WHERE p.nombre GLOB ? "
                                  "AND p.lugar IN ('aquí', 'copiado', 'disco') ORDER BY 1", f"{radar}/{dia}_*")
        for nombre, _, donde, cual, ruta in paquetes:
            if donde == "disco":
                lugares.setdefault(cual, lugar({"id": cual, "ruta": ruta})).alcanza(nombre)
        for hora, in self._pregunta("SELECT hora FROM imagenes WHERE radar = ? AND substr(hora, 1, 8) = ? AND lugar = 'suelta' ORDER BY 1", radar, junto):
            yield momento(hora), self.png(radar, momento(hora)).read_bytes()
        for nombre, suma, donde, cual, _ in paquetes:
            with lugares[cual].abre(nombre, suma) if donde == "disco" else contextlib.nullcontext(self.paquete(nombre)) as paquete:
                for g in dibujo.desempaca(paquete):
                    yield momento(f"{junto}-{g.hora}"), dibujo.arma(g.partes)


def abre(raiz: Path) -> Archivo:
    """El archivo, aunque su índice esté dañado: se aparta y se empieza otro. Solo con el turno tomado."""
    try:
        return Archivo(raiz)
    except sqlite3.OperationalError:  # ocupado o sin lugar para escribir: no está dañado
        raise
    except sqlite3.DatabaseError as e:
        for cola in ("-journal", ""):
            with contextlib.suppress(FileNotFoundError):
                os.replace(raiz / f"{INDICE}{cola}", raiz / f"danado-{INDICE}{cola}")
        archivo = Archivo(raiz)
        archivo.avisos.append(f"el índice estaba dañado ({e}): se rehace leyendo los archivos. Lo que ya estaba en el disco externo sigue ahí, "
                              "pero --sacar no lo encuentra")
        return archivo
