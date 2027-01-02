#!/usr/bin/env python3
"""Los paquetes de radar en el Google Drive de la persona: cuándo se intenta, qué se le dice y cómo se pone. El pedido mismo está en ``drive.py``.

    python3 radar_senamhi.py --drive                lo pone, paso a paso (macOS); otra vez, pone el texto nuevo de la puerta
    python3 radar_drive.py CARPETA PIU 2026-12-22 2026-12-27      en cualquier computadora o en GitHub: trae esos días de Drive a una carpeta

Lo segundo usa ``ENSO_DRIVE_URL`` y ``ENSO_DRIVE_CLAVE_LEE``, que solo sabe leer. Los pasos y las decisiones: docs/drive.md."""
from __future__ import annotations

import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from enso import disco  # noqa: E402
from tools import drive, equipo, radar_archivo  # noqa: E402

ESPERA_MAXIMA = timedelta(hours=6)
CALLA = timedelta(days=1)  # una falla que suele pasar sola se avisa en pantalla recién después de esto
FORMA = "%Y-%m-%dT%H:%M:%SZ"
NUEVA, PUERTAS = "https://script.google.com/create", "https://script.google.com/home"
SECRETOS = "https://github.com/PillB/observatorio-enso-peru/settings/secrets/actions/new"


# --- en cada vuelta ----------------------------------------------------------------

def _cuando(texto: Optional[str]) -> datetime:
    return datetime.strptime(texto, FORMA).replace(tzinfo=timezone.utc)


def espera(como: dict, ahora: datetime) -> bool:
    """Una espera que empieza después de ahora es de cuando el reloj estaba adelantado, y no vale."""
    try:
        return _cuando(como["ultima"]) <= ahora < _cuando(como["hasta"])
    except (KeyError, TypeError, ValueError):
        return False


def fallo(como: dict, ahora: datetime, falla: drive.Falla, avanzo: bool) -> dict:
    """Después de una falla: 5 minutos, 10, 20… hasta 6 horas. Si algo alcanzó a pasar, se empieza de nuevo por 5."""
    veces = 1 if avanzo else min(int(como.get("veces", 0)), 20) + 1
    return {**como, "veces": veces, "desde": como.get("desde") or f"{ahora:{FORMA}}", "ultima": f"{ahora:{FORMA}}",
            "hasta": f"{ahora + min(ESPERA_MAXIMA, timedelta(minutes=5 * 2 ** (veces - 1))) - timedelta(minutes=1):{FORMA}}",
            "codigo": falla.codigo, "motivo": str(falla)}


def _avisa(como: dict, ahora: datetime) -> dict:
    """En pantalla, una vez por semana: enseguida si solo la persona lo puede arreglar, y si no, cuando lleva más de un día."""
    semana = f"{ahora:%G-%V}"
    if como.get("aviso") == semana or not (como["codigo"] in drive.DE_LA_PERSONA or ahora - _cuando(como["desde"]) > CALLA):
        return como
    equipo.avisa_en_pantalla(f"Las imágenes de radar no pasan a Google Drive y siguen en esta computadora: {como['motivo']}")
    return {**como, "aviso": semana}


def muda(archivo: radar_archivo.Archivo, estado: dict, ahora: datetime, sigue: Callable[[], bool]) -> dict:
    """Pasa lo que puede y devuelve cómo quedó, para la vuelta siguiente: vacío si anda bien. Falla con ``drive.Falla``, que lleva eso en ``como``."""
    como = estado.get("drive") or {}
    antes = archivo.paquetes("aquí"), archivo.paquetes("copiado")
    if espera(como, ahora):
        archivo.avisos.append(f"Google Drive: se vuelve a probar a las {_cuando(como['hasta']) - timedelta(hours=5):%H:%M} (hora del Perú). {como['motivo']}")
        return como
    if not any(antes):
        return {}
    try:
        archivo.muda(estado["disco"], sigue)
        return {}
    except drive.Falla as e:
        e.como = _avisa(fallo(como, ahora, e, antes != (archivo.paquetes("aquí"), archivo.paquetes("copiado"))), ahora)
        raise


# --- en --estado -------------------------------------------------------------------

def dice(elegido: dict, como: dict, aqui: int, alla: int) -> tuple[str, bool]:
    """Pregunta ahora mismo, no repite lo de la última vuelta."""
    cuantos = f"{alla} paquetes allá y {aqui} por pasar"
    try:
        d = drive.Drive(elegido)
        libre = d.libre(d.pide("estado"))
        d.esta()
    except drive.Falla as e:
        desde = f", desde el {_cuando(como['desde']) - timedelta(hours=5):%d/%m %H:%M} (hora del Perú)" if como.get("desde") else ""
        return f"FALTA  Google Drive{desde}: {e}. {cuantos}; nada de eso se borra de aquí hasta que suba", False
    return f"Google Drive, bien: {cuantos}; {'sin límite de espacio' if libre is None else f'quedan {libre / 1e9:.1f} GB en la cuenta'}", True


# --- ponerlo -----------------------------------------------------------------------

def _copia(texto: str) -> None:
    subprocess.run(["pbcopy"], input=texto, text=True, check=True, timeout=30)


def _paso(texto: str) -> str:
    return input(f"\n{texto}\n> ").strip()


#: Los nombres de los botones van también en inglés: la página sale en el idioma de la cuenta de Google.
PEGAR = ("1 de 4. Se abrió script.google.com. Tiene que ser la cuenta donde quedarán las imágenes: si es otra, cámbiala arriba a la derecha. {cual}\n"
         "El texto de la puerta ya está copiado. En Código.gs (Code.gs), selecciona todo, pégalo encima y guarda: ⌘A, ⌘V, ⌘S.\nDespués vuelve aquí y pulsa Enter.")
MANIFIESTO = ("2 de 4. Ahora están copiados los permisos. En la rueda dentada, Configuración del proyecto (Project Settings), marca la casilla de mostrar\n"
              "«appsscript.json» en el editor. Vuelve al editor (<>), abre appsscript.json, selecciona todo, pégalo encima y guarda.\nDespués pulsa Enter.")
PUBLICA = ("3 de 4. Arriba a la derecha: Implementar (Deploy), {como}, y otra vez Implementar. Ejecutar como: yo (Execute as: Me). Quién tiene acceso:\n"
           "cualquiera, sin pedir cuenta de Google (Who has access: Anyone). Google pide tu permiso: es solo para los archivos que esta puerta cree.\n"
           "4 de 4. Copia la URL de la aplicación web, pégala aquí y pulsa Enter.")
OTRA_VERSION = "Administrar implementaciones (Manage deployments), el lápiz, Versión: nueva (New version)"
PRIMERA = "Nueva implementación (New deployment), la rueda, Aplicación web (Web app)"


def _pide_direccion(vieja: bool) -> str:
    _copia(drive.texto_de_la_puerta())
    subprocess.run(["open", PUERTAS if vieja else NUEVA], check=True, timeout=30)
    _paso(PEGAR.format(cual="Abre la puerta que ya tenías: con una nueva no se podrían leer las imágenes de antes." if vieja else ""))
    _copia(drive.MANIFIESTO.read_text(encoding="utf-8"))
    _paso(MANIFIESTO)
    return _paso(PUBLICA.format(como=OTRA_VERSION if vieja else PRIMERA))


def _para_github(elegido: Optional[dict]) -> str:
    """Los dos secretos que usa radar-desde-drive.yml, por el portapapeles y sin escribirlos en pantalla. La clave es la que solo lee."""
    if not drive.es(elegido):
        raise RuntimeError("los paquetes todavía no pasan a Google Drive: primero va radar_senamhi.py --drive")
    subprocess.run(["open", SECRETOS], check=True, timeout=30)
    try:
        for n, (nombre, valor) in enumerate((("ENSO_DRIVE_URL", elegido["ruta"]), (drive.LEE, drive.asegura_clave(drive.LEE))), 1):
            _copia(valor)
            _paso(f"{n} de 2. En la página que se abrió (New repository secret): Name, {nombre}. En Secret, pega (⌘V): ya está copiado. Add secret, y después pulsa Enter.")
    finally:
        _copia("")
    return "Listo. En GitHub, Actions, radar-desde-drive, Run workflow: trae los paquetes de Google Drive y examina el radar sin esta computadora"


def pone(raiz: Path, url: Optional[str] = None) -> str:
    """Nada cambia hasta que una prueba completa sale bien: subir, preguntarle a Drive y volver a bajar."""
    antes = equipo.lee_estado(raiz).get("disco")
    if url == "no":
        equipo.cambia_estado(raiz, disco=None, drive={})
        return "Los paquetes ya no pasan a Google Drive. Lo que está ahí sigue ahí, y --sacar lo encuentra"
    if url == "github":
        return _para_github(antes)
    vieja = drive.es(antes)
    url = url or _pide_direccion(vieja)
    elegido = drive.elige(url)
    equipo.cambia_estado(raiz, disco=elegido, drive={})
    otra = "\nOJO: no es la carpeta de antes. Lo que ya estaba en la otra sigue ahí, y se lee con la puerta de antes" if vieja and antes["id"] != elegido["id"] else ""
    return ("Listo: la prueba subió, se comprobó y se volvió a bajar. Desde la próxima vuelta los paquetes pasan a la carpeta «Observatorio ENSO» de tu Google\n"
            f"Drive, y se borran de aquí recién cuando Drive confirma que los tiene enteros.{otra}")


# --- de Drive a donde se usen --------------------------------------------------------

def _dias(desde: str, hasta: str) -> list[str]:
    a, b = date.fromisoformat(desde), date.fromisoformat(hasta)
    if a > b:
        raise RuntimeError(f"{desde} es después de {hasta}")
    return [f"{a + timedelta(days=n)}" for n in range((b - a).days + 1)]


def _baja_los_que_faltan(d: drive.Drive, carpeta: Path, estos: dict[str, drive.Archivado]) -> int:
    nuevos = 0
    for nombre, f in estos.items():
        donde = carpeta / "paquetes" / nombre
        if not donde.exists() or disco.sha256(donde) != f.sha256:
            disco.escribe(donde, d.baja(f))
            nuevos += 1
    return nuevos


def _anota(carpeta: Path) -> None:
    archivo = radar_archivo.abre(carpeta)
    try:
        archivo.rehace()
        danados = archivo.paquetes("dañado")
    finally:
        archivo.cierra()
    if danados:
        raise OSError(f"{len(danados)} paquetes no se pueden abrir: {', '.join(danados[:3])}")


def trae(d: drive.Drive, carpeta: Path, radar: str, desde: str, hasta: str) -> str:
    """Deja en ``carpeta`` un archivo como el de la computadora, para ``radar_examen`` y los demás. Lo que ya está entero no se baja otra vez."""
    dias = _dias(desde, hasta)
    estos = {n: f for n, f in ((f"{radar}/{r.rsplit('/', 1)[1]}", f) for r, f in sorted(d.todo().items()) if r.startswith(f"radar/{radar}/")) if n[4:14] in dias}
    if not estos:
        raise LookupError(f"en Google Drive no hay ningún paquete de {radar} entre el {desde} y el {hasta}")
    nuevos = _baja_los_que_faltan(d, carpeta, estos)
    _anota(carpeta)
    sin = sorted(set(dias) - {nombre[4:14] for nombre in estos})
    return f"{len(estos)} paquetes de {radar} en {carpeta}, {nuevos} recién bajados" + (f". Sin ninguno: {', '.join(sin)}" if sin else "")


def main(argv: Optional[list[str]] = None) -> int:
    import argparse
    p = argparse.ArgumentParser(description="Trae de Google Drive los paquetes de radar de unos días.")
    for que in ("carpeta", "radar", "desde", "hasta"):
        p.add_argument(que)
    a = p.parse_args(argv)
    faltan = [v for v in ("ENSO_DRIVE_URL", drive.LEE) if not os.environ.get(v)]
    if faltan:
        p.error(f"falta {' y '.join(faltan)} en el entorno; en GitHub son secretos, y se ponen con radar_senamhi.py --drive github (docs/drive.md)")
    try:
        d = drive.Drive(drive.elige(os.environ["ENSO_DRIVE_URL"], solo_lee=True))
        print(trae(d, Path(a.carpeta), a.radar, a.desde, a.hasta))
        return 0
    except (OSError, RuntimeError, ValueError, LookupError) as e:
        print(f"no se pudo: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
