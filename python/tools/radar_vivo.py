#!/usr/bin/env python3
"""El pronóstico de radar a 2 horas, en la computadora del Perú que guarda las imágenes del SENAMHI (docs/tormentas.md, D11).

    python3 radar_vivo.py --instalar    # en macOS, después de instalar tormentas_equipo.py y radar_senamhi.py
    python3 radar_vivo.py --instalar --hasta 2027-01-13T10:00    # a esa hora de esta computadora deja de enviar y se quita sola
    python3 radar_vivo.py --estado | --quitar | --probar

Cada 5 minutos mira si llegó una imagen nueva de Piura o de Lima. Si llegó, calcula y envía al tablero solo el resultado, nunca la imagen.
No pide nada al SENAMHI: de eso se ocupa radar_senamhi.py. No guarda pronósticos: con las mismas imágenes sale siempre el mismo, así que
``radar_examen`` puede rehacerlos para contar los aciertos."""
from __future__ import annotations

import argparse
import json
import os
import plistlib
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Iterable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import equipo, radar_plan as plan  # noqa: E402

UTC, AQUI = timezone.utc, Path(__file__).resolve().parents[1]
ETIQUETA = "io.github.pillb.observatorio-enso.radar-vivo"
CADA_S = 300
HASTA = "ENSO_RADAR_HASTA"  # la fecha va en la tarea misma: mientras haya tarea hay fecha, aunque se borre o se dañe estado.json
DESDE_MIN = 2  # corre dos minutos después que el que baja las imágenes: así alcanza la de esta vuelta y no espera cinco minutos más
VIEJO = timedelta(minutes=70)  # sin enviar una imagen nueva por más de esto, --estado lo dice


def recientes(raiz: Path, clave: str, ahora: datetime, hasta: timedelta) -> dict[datetime, Path]:
    """Las imágenes sueltas de las últimas horas, por su hora."""
    hay = {}
    for dia in {ahora.date(), (ahora - hasta).date()}:
        for p in (raiz / "imagenes" / clave / str(dia)).glob("[0-9][0-9][0-9][0-9].png"):
            hora = datetime.strptime(f"{dia} {p.stem}", "%Y-%m-%d %H%M").replace(tzinfo=UTC)
            if timedelta(0) <= ahora - hora < hasta:
                hay[hora] = p
    return dict(sorted(hay.items()))


def _del_futuro(raiz: Path, clave: str, ahora: datetime) -> bool:
    """Una imagen de más adelante quiere decir que esta computadora tiene la hora atrasada: ninguna de las nuevas se usaría."""
    dias = sorted((raiz / "imagenes" / clave).glob("20[0-9][0-9]-[0-9][0-9]-[0-9][0-9]"))
    horas = sorted(p.stem for p in dias[-1].glob("[0-9][0-9][0-9][0-9].png")) if dias else []
    return bool(horas) and datetime.strptime(f"{dias[-1].name} {horas[-1]}", "%Y-%m-%d %H%M").replace(tzinfo=UTC) > ahora + equipo.ADELANTE


def lee(raiz: Path, clave: str, imagenes: dict[datetime, Path], avisos: list[str]) -> list:
    """Los cuadros de la última imagen que se puede leer y los de los 45 minutos anteriores. Una que no se puede se salta y se dice."""
    import numpy as np

    from enso.radar import pronostico as pr
    from tools import radar_dibujo as dibujo, radar_estudio, radar_malla as rm

    ancho, mm, cuadros = plan.RADARES[clave].ancho_mapa, (rm.DE_DBZ if clave == "LIM" else rm.MM_H).astype(np.float32), []
    guardados = dibujo.lee_fijos(raiz / f"fijos-{clave}.z") or b""
    fijos = np.frombuffer(guardados, np.uint8).reshape(-1, ancho) >= dibujo.MITAD if len(guardados) == (dibujo.PANEL[1] - dibujo.PANEL[0]) * ancho else None
    for hora, p in reversed(imagenes.items()):
        if cuadros and hora < cuadros[0].hora - pr.SEGUIDAS:
            break
        try:
            c = np.frombuffer(radar_estudio.casillas(clave, p.read_bytes()), np.uint8).reshape(-1, ancho)
            cuadros.append(pr.Cuadro(hora, pr.de_la_imagen(clave, mm[c], fijos)))
        except (OSError, dibujo.Roto) as e:
            avisos.append(f"{plan.RADARES[clave].nombre}, imagen de las {hora:%H:%M} UTC: {e}")
    return cuadros[::-1]


def _comprobado(doc: dict, borrador: Path) -> bytes:
    """El documento como sale, comprobado contra el contrato del tablero."""
    from enso.radar import documento
    from enso.tormentas.vuelta import revisa

    cuerpo = documento.escribe(doc)
    equipo.escribe(borrador, cuerpo)
    revisa(borrador, "radar")
    return cuerpo


def _con_la_hora_bien(raiz: Path, clave: str, ahora: datetime) -> None:
    if _del_futuro(raiz, clave, ahora):
        raise ValueError("hay imágenes de más adelante: la hora de esta computadora está atrasada (Ajustes del Sistema, General, Fecha y hora)")


def _uno(raiz: Path, clave: str, ahora: datetime, avisos: list[str], borrador: Path) -> Optional[dict]:
    """La entrada de un radar, comprobada sola: si la de uno no cumple el contrato, la del otro sale igual."""
    from enso.radar import documento, pronostico as pr

    _con_la_hora_bien(raiz, clave, ahora)
    cuadros = lee(raiz, clave, recientes(raiz, clave, ahora, timedelta(minutes=pr.HASTA)), avisos)
    if not cuadros:
        return None
    r = documento.de_un_radar(clave, cuadros, documento.ajustes().get(clave, documento.SIN_AJUSTE))
    _comprobado(documento.documento([r], ahora, demo=False), borrador)
    return r


def _solo_la_hora(raiz: Path, clave: str, ahora: datetime, enviadas: dict[str, str]) -> dict[str, str]:
    """Del radar que todavía no sirve para decir si llueve va la hora de su última imagen: así se sabe que sigue vivo."""
    from enso.radar import documento

    _con_la_hora_bien(raiz, clave, ahora)
    hay = recientes(raiz, clave, ahora, timedelta(days=1))
    return {clave: max(documento.iso(max(hay)), enviadas.get(clave, ""))} if hay else {}


def calcula(raiz: Path, ahora: datetime, enviadas: dict[str, str], avisos: list[str], fallas: list[str], borrador: Path) -> Optional[dict]:
    """El documento, o nada si no hay ninguna imagen más nueva que las ya enviadas. Un radar que falla queda dicho en ``fallas`` y no calla al otro."""
    from enso.radar import documento

    radares, ultimas = [], dict(enviadas)
    for clave in plan.VIVOS:
        try:
            if clave in documento.SIN_COMPROBAR:
                ultimas |= _solo_la_hora(raiz, clave, ahora, enviadas)
            else:
                radares.append(_uno(raiz, clave, ahora, avisos, borrador))
        except Exception as e:  # noqa: BLE001 — que --estado lo diga
            fallas.append(f"{plan.RADARES[clave].nombre}: {type(e).__name__}: {e}")
    doc = documento.documento([r for r in radares if r], ahora, demo=False, ultimas=ultimas)
    return doc if any(hora > enviadas.get(clave, "") for clave, hora in doc["ultimas"].items()) else None


def _envia(cuerpo: bytes) -> str:
    from enso.tablero import ext_envio
    from tools import tormentas_equipo as te

    clave = te.lee_clave()
    if not clave:
        raise ext_envio.NoGuardado("esta computadora todavía no tiene la clave del tablero (tormentas_equipo.py --clave)")
    with te._cliente() as cliente:
        return ext_envio.envia(cuerpo, ext_envio.destino(te._sitio(), "radar"), clave, cliente)


def termina(raiz: Path) -> int:
    """No envía nada más y se quita. Si la computadora estaba apagada o dormida a esa hora, es lo primero que hace la vuelta siguiente."""
    equipo.cambia_estado(raiz, termino=os.environ[HASTA])
    equipo.cambia_estado(equipo.carpeta("radar"), vivo=False)
    equipo.se_quita_sola(ETIQUETA)
    return 0


def una_vuelta(raiz: Path, imagenes: Path, envia: Callable[[bytes], str] = _envia, reloj: Callable[[], datetime] = lambda: datetime.now(UTC)) -> int:
    with equipo.turno(raiz) as es_mio:
        if not es_mio:
            return 0
        estado, avisos, fallas, ahora = equipo.lee_estado(raiz), [], [], reloj()
        estado.setdefault("desde", f"{ahora:%Y-%m-%dT%H:%M:%SZ}")
        borrador = raiz / "borrador.json"
        try:
            with equipo.con_limite(equipo.TRABADA_S):
                doc = calcula(imagenes, ahora, estado.get("enviadas", {}), avisos, fallas, borrador)
                if doc:
                    leidas = doc["ultimas"]
                    doc["ultimas"] = dict.fromkeys(plan.VIVOS, estado["desde"]) | leidas  # del que nunca llegó ninguna, desde cuándo se intenta
                    envia(_comprobado(doc, borrador))
                    estado["enviadas"] = leidas
                    equipo.anota(raiz, reloj(), envio=leidas)
        except Exception as e:  # noqa: BLE001 — que --estado lo diga
            fallas.append(f"{type(e).__name__}: {e}")
        estado |= {"ultimaVuelta": f"{ahora:%Y-%m-%dT%H:%M:%SZ}", "avisos": avisos, "fallas": fallas}
        equipo.guarda_estado(raiz, estado)
        if fallas or avisos:
            equipo.anota(raiz, ahora, fallas=fallas, avisos=avisos)
    return 1 if fallas else 0


def _hora(z: str) -> datetime:
    return datetime.strptime(z + "+0000", "%Y-%m-%dT%H:%M:%SZ%z")


def _dia_y_hora(z: str) -> str:
    return f"{_hora(z).astimezone():%Y-%m-%d a las %H:%M}"


def _hasta_cuando() -> list[str]:
    try:
        hasta = plistlib.loads(equipo.ruta_plist(ETIQUETA).read_bytes())["EnvironmentVariables"].get(HASTA)
    except OSError:
        return []
    return [f"se quita sola el {_dia_y_hora(hasta)}"] if hasta else []


def _al_dia(clave: str, enviada: Optional[str], ahora: datetime) -> tuple[str, bool]:
    edad = enviada and ahora - _hora(enviada)
    bien = bool(enviada) and -equipo.ADELANTE <= edad <= VIEJO
    return f"{'bien ' if bien else 'FALTA'}  {plan.RADARES[clave].nombre}: {f'última imagen enviada, {enviada}' if enviada else 'todavía no se envió ninguna imagen'}", bien


def informe(raiz: Path, ahora: datetime) -> tuple[list[str], bool]:
    e = equipo.lee_estado(raiz)
    if e.get("termino"):
        return [f"terminó, como se pidió: tenía permiso hasta el {_dia_y_hora(e['termino'])}"], True
    radares = [_al_dia(k, e.get("enviadas", {}).get(k), ahora) for k in plan.VIVOS]
    lineas = [f"última vuelta: {e.get('ultimaVuelta', 'ninguna')}", *_hasta_cuando(), *(x for x, _ in radares), *(f"falló: {f}" for f in e.get("fallas", [])), *(f"aviso: {a}" for a in e.get("avisos", []))]
    return lineas, all(bien for _, bien in radares) and not e.get("fallas")


def prueba(imagenes: Path) -> int:
    """Calcula con lo último que haya, lo comprueba y dice cuántas cosas salieron. No envía nada."""
    avisos: list[str] = []
    fallas: list[str] = []
    with tempfile.TemporaryDirectory() as aparte:
        doc = calcula(imagenes, datetime.now(UTC), {}, avisos, fallas, Path(aparte) / "borrador.json")
    print("\n".join([*fallas, *avisos]) or "sin avisos")
    for clave in (doc or {"sinComprobar": []})["sinComprobar"]:
        hora = doc["ultimas"].get(clave)
        print(f"{plan.RADARES[clave].nombre}: {f'imagen de las {hora}' if hora else 'ninguna imagen del último día'}, sin pronóstico: no está comprobado que lo que marca sea lluvia")
    for r in (doc or {"radares": []})["radares"]:
        print(f"{r['nombre']}: imagen de las {r['imagen']}, {r['imagenes']} imágenes, {r['manchasVistas']} manchas, {len(r['distritos'])} distritos")
    return 0 if doc and not fallas else 1


def _misma_version(aqui: Path, copia: Path, partes: Iterable[str]) -> bool:
    """Los otros dos programas corren desde su propia copia. Si alguna es de antes, corre lo viejo y nadie lo dice."""
    archivos = [p for parte in partes for p in ((aqui / parte).rglob("*") if (aqui / parte).is_dir() else [aqui / parte]) if p.is_file() and not {"__pycache__", ".DS_Store"} & set(p.parts)]
    return all((x := copia / p.relative_to(aqui)).is_file() and x.read_bytes() == p.read_bytes() for p in archivos)


def instala(raiz: Path, hasta: Optional[datetime] = None) -> str:
    """Usa el programa y las bibliotecas que instaló ``tormentas_equipo.py``, y le dice al que guarda imágenes que mire Piura y Lima cada 10 minutos."""
    from tools import radar_senamhi, tormentas_equipo as te
    tormentas = equipo.carpeta("tormentas")
    python, programa = tormentas / "venv" / "bin" / "python", tormentas / "programa" / "python" / "tools" / "radar_vivo.py"
    if not python.exists() or not _misma_version(AQUI.parent, tormentas / "programa", te.PARTES):
        raise RuntimeError("primero hay que instalar esta misma versión de tormentas_equipo.py")
    if not _misma_version(AQUI, equipo.carpeta("radar") / "programa", radar_senamhi.PARTES):
        raise RuntimeError("primero hay que instalar esta misma versión de radar_senamhi.py")
    te.asegura_clave()
    equipo.cambia_estado(raiz, termino=None)
    equipo.cambia_estado(equipo.carpeta("radar"), vivo=True)
    entorno = {"ENSO_TORMENTAS": str(tormentas), "ENSO_RADAR": str(equipo.carpeta("radar")), "ENSO_RADAR_VIVO": str(raiz)}
    if hasta:
        entorno[HASTA] = f"{hasta.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"
    equipo.programa_tarea(ETIQUETA, equipo.plist(ETIQUETA, [str(python), str(programa)], CADA_S, raiz, entorno, DESDE_MIN))
    return "; ".join([f"Programado cada {CADA_S // 60} minutos", *_hasta_cuando()])


def quita(_raiz: Path) -> str:
    equipo.quita_tarea(ETIQUETA)
    equipo.cambia_estado(equipo.carpeta("radar"), vivo=False)
    return "Ya no corre. Las imágenes se siguen guardando"


def _mas_adelante(texto: str) -> datetime:
    """Una hora de esta computadora. Una que ya pasó es un error de quien escribe: se instalaría y se quitaría."""
    hasta = datetime.fromisoformat(texto).astimezone()
    if hasta <= datetime.now(UTC):
        raise argparse.ArgumentTypeError(f"{texto} ya pasó")
    return hasta


def _corre_una(raiz: Path, imagenes: Path) -> int:
    hasta = os.environ.get(HASTA)
    return termina(raiz) if hasta and datetime.now(UTC) >= _hora(hasta) else una_vuelta(raiz, imagenes)


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Calcula el pronóstico de radar a 2 horas y lo envía al tablero.")
    una = p.add_mutually_exclusive_group()
    for opcion in ("instalar", "quitar", "estado", "probar"):
        una.add_argument(f"--{opcion}", dest="que", action="store_const", const=opcion)
    p.add_argument("--hasta", type=_mas_adelante, metavar="AAAA-MM-DDTHH:MM", help="con --instalar: cuándo se quita sola")
    a, raiz, imagenes = p.parse_args(argv), equipo.carpeta("radar_vivo"), equipo.carpeta("radar")
    que = a.que
    if a.hasta and que != "instalar":
        p.error("--hasta va con --instalar")
    if que in ("instalar", "quitar"):
        if sys.platform != "darwin":
            p.error("la instalación está hecha solo para macOS")
        print(instala(raiz, a.hasta) if que == "instalar" else quita(raiz))
        return 0
    if que == "estado":
        lineas, bien = informe(raiz, datetime.now(UTC))
        print("\n".join(lineas))
        return 0 if bien else 1
    return prueba(imagenes) if que == "probar" else _corre_una(raiz, imagenes)


if __name__ == "__main__":
    sys.exit(main())
