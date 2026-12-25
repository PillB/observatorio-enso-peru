"""Corrida diaria del control de pluviómetros.

    python -m enso.estaciones.revisa --archivo CARPETA --salida pluviometros.json

Baja las 15 capas diarias y las sumas del SENAMHI, confirma a qué día corresponde cada una, completa el archivo y el
satélite, calcula y escribe el documento (`docs/estaciones/pluviometros.schema.json`).

Salidas: 0 completo; 1 el documento salió, con avisos que alguien debe mirar; 2 no se pudo y no se tocó el documento.
Cada aviso empieza por un código, explicado en `docs/operaciones.md`.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from . import archivo, lluvia, modelo, satelite, veredicto
from .archivo import FechaDudosa

WFS = ("https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature"
       "&outputFormat=application/json&typeName=")
VERSION = 1
VENTANA_DIAS = 120
MIN_ESTACIONES = 200     # la capa más corta de los 15 días tuvo 320
ATRASO_DIAS = 3
SEGUIMIENTO_DIAS = 14
MARGEN_PERDIDA = 0.10
#: Estaciones con lluvia entre las que el satélite solo haría esperar. En 400 días de Colombia, de 0,53 a 1,82 por día y de
#: 0,82 a 1,15 por quincena; en el Perú, 1,08. Fuera de estos límites no falla una estación: falla la fuente.
RAZON_DIA = (0.4, 2.2)
RAZON_QUINCENA = (0.7, 1.4)
MIN_RED = 100            # estaciones con dato para comparar un día con el satélite
MODELO = Path(__file__).with_name("datos") / "modelo_lluvia.json"
LIMA = ZoneInfo("America/Lima")
Trae = Callable[[str], "bytes | None"]


class SinDatos(Exception):
    """No hay con qué hacer el documento de hoy."""


def _capa(nombre: str, trae: Trae, avisos: list[str], minimo: int) -> list[dict[str, Any]] | None:
    """Los rasgos de una capa, o `None` con un aviso que dice qué falló."""
    cuerpo = trae(WFS + nombre)
    if cuerpo is None:
        avisos.append(f"capa_sin_respuesta: {nombre}")
        return None
    try:
        rasgos = json.loads(cuerpo)["features"]
    except (ValueError, KeyError, TypeError):
        avisos.append(f"capa_ilegible: {nombre} no es GeoJSON; empieza con {cuerpo[:80]!r}")
        return None
    if len(rasgos) < minimo:
        avisos.append(f"capa_corta: {nombre} trae {len(rasgos)} estaciones y se esperaban al menos {minimo}")
        return None
    return rasgos


def _familia(molde: str, cuantas: int, trae: Trae, avisos: list[str]) -> dict[int, list[dict[str, Any]]]:
    """Las capas de un tipo que llegaron bien, por número."""
    numeros = range(1, cuantas + 1)
    with ThreadPoolExecutor(4) as ex:
        llegan = ex.map(lambda i: _capa(molde.format(i=i), trae, avisos, MIN_ESTACIONES), numeros)
        return {i: r for i, r in zip(numeros, llegan) if r is not None}


def baja_capas(trae: Trae, avisos: list[str]) -> lluvia.Lectura:
    """Las 15 capas diarias y las 16 de sumas. Una capa que falla deja un hueco, no tumba a las demás."""
    capas, sumas = (_familia(molde, n, trae, avisos) for molde, n in
                    ((lluvia.CAPA_DIA, lluvia.DIAS), (lluvia.CAPA_SUMA, lluvia.SUMAS)))
    if not capas:
        raise SinDatos("no llegó ninguna capa diaria del SENAMHI: " + "; ".join(avisos[:3]))
    try:
        lectura = lluvia.arma(capas, sumas)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise SinDatos(f"las capas del SENAMHI cambiaron de forma: {e!r}") from e
    avisos.extend(lectura.avisos)
    return lectura


def completa_satelite(carpeta: Path, dias: list[date], trae: Trae, avisos: list[str], notas: list[str]) -> None:
    """Baja solo los días que faltan. Sin satélite el control sigue con las vecinas, y lo dice.

    Un día que la NOAA nunca completó se avisa mientras es reciente; después queda como nota, para no repetir el aviso
    dos semanas.
    """
    for d in dias:
        donde = avisos if (max(dias) - d).days < ATRASO_DIAS else notas
        if satelite.ruta(carpeta, d).exists():
            continue
        try:
            mm, partes = satelite.del_dia(d, trae)
        except satelite.SateliteError as e:
            donde.append(f"satelite_ilegible: {d}: {e}")
            continue
        if mm is None:
            donde.append(f"satelite_incompleto: {d} trae {partes} de {satelite.MEDIAS_HORAS} medias horas")
        else:
            satelite.guarda(carpeta, d, mm)


def _capas_en_matriz(series: list[lluvia.Serie]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    mm = np.array([[np.nan if s.mm.get(i) is None else s.mm[i] for i in range(1, lluvia.DIAS + 1)] for s in series], float)
    sitios = np.array([s.punto.sitio for s in series])
    return mm, sitios[:, 0], sitios[:, 1]


def fecha(lectura: lluvia.Lectura, carpeta: Path, hoy: date) -> tuple[date, str]:
    """El día de la capa 1 y con qué se confirmó: el archivo propio o, la primera vez, el satélite."""
    por_archivo = archivo.fecha_por_archivo(lectura.series, carpeta, hoy)
    if por_archivo:
        return por_archivo, "archivo"
    mm, lat, lon = _capas_en_matriz(lectura.series)
    vistos = {d: satelite.abre(carpeta, d) for d in (hoy - timedelta(days=k) for k in range(lluvia.DIAS + 6))}
    en_punto = {d: satelite.rasgos([z], lat, lon)["s1"][:, 0] for d, z in vistos.items() if z is not None}
    return archivo.fecha_por_satelite(mm, en_punto, hoy)[0], "satélite"


def archiva(lectura: lluvia.Lectura, carpeta: Path, hoy: date, avisos: list[str]) -> tuple[date, str]:
    """Confirma la fecha, aparta las capas que no cuadran y guarda el resto."""
    ultimo, con = fecha(lectura, carpeta, hoy)
    corridas = archivo.capas_corridas(lectura.series, carpeta, ultimo)
    if corridas:
        avisos.append(f"capas_a_medias: las capas {corridas} no coinciden con lo archivado y no se guardan")
        for s in lectura.series:
            s.mm = {c: v for c, v in s.mm.items() if c not in corridas}
    if (hoy - ultimo).days > ATRASO_DIAS:
        avisos.append(f"capas_sin_renovar: el último día publicado es {ultimo}, hace {(hoy - ultimo).days} días")
    nuevos, corregidos = archivo.guarda(carpeta, lectura.series, ultimo)
    print(f"archivo: capa 1 = {ultimo} (confirmado con el {con}), {nuevos} valores nuevos, {corregidos} corregidos")
    return ultimo, con


def probabilidades(mm: np.ndarray, dist: np.ndarray, sat: dict[str, np.ndarray],
                   m: dict[str, Any]) -> np.ndarray:
    """P(lluvia) de cada aparato y día: con satélite donde lo hay, solo con vecinas donde no."""
    r = {**modelo.rasgos_vecinas(mm, dist), **sat}
    con, sin = (modelo.Logistica.de_json(m[k]).logit(r) for k in ("con_satelite", "solo_vecinas"))
    z = np.where(np.isfinite(con), con, sin)
    return 1 / (1 + np.exp(-z))


def contra_satelite(mm: np.ndarray, sat: dict[str, np.ndarray], m: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """Por día, cuántas estaciones registraron lluvia y cuántas haría esperar el satélite solo.

    Las vecinas no sirven para esto: si la fuente publica ceros en todo el país, todas las vecinas coinciden.
    """
    p = 1 / (1 + np.exp(-modelo.Logistica.de_json(m["solo_satelite"]).logit(sat)))
    o = ~np.isnan(mm) & np.isfinite(p)
    o &= o.sum(0) >= MIN_RED
    return (o & (np.nan_to_num(mm) >= modelo.MOJADO_MM)).sum(0), np.where(o, p, 0).sum(0)


def _fuera(vistas: np.ndarray, esperadas: np.ndarray, limites: tuple[float, float]) -> np.ndarray:
    return (esperadas > 0) & ((vistas < limites[0] * esperadas) | (vistas > limites[1] * esperadas))


def aparta_dias(mm: np.ndarray, sat: dict[str, np.ndarray], m: dict[str, Any], fechas: list[date],
                avisos: list[str]) -> np.ndarray:
    """La misma matriz sin los días en que toda la red contradice al satélite."""
    vistas, esperadas = contra_satelite(mm, sat, m)
    malos = _fuera(vistas, esperadas, RAZON_DIA)
    for j in np.flatnonzero(malos):
        avisos.append(f"dia_contra_satelite: el {fechas[j]} registraron lluvia {vistas[j]} estaciones y el satélite hacía "
                      f"esperar {esperadas[j]:.0f}. Ese día no cuenta")
    v, e = vistas[-lluvia.DIAS:].sum(), esperadas[-lluvia.DIAS:].sum()
    if _fuera(v, e, RAZON_QUINCENA):
        avisos.append(f"red_contra_satelite: en 15 días hubo {v} registros de lluvia y el satélite hacía esperar {e:.0f}. "
                      f"Los señalamientos de hoy valen menos")
    return np.where(malos, np.nan, mm)


def perdida(p: np.ndarray, mm: np.ndarray) -> float:
    """Pérdida logarítmica media: cuánto se equivoca el modelo en los días con dato."""
    o = ~np.isnan(mm)
    q = np.clip(np.where(mm[o] >= modelo.MOJADO_MM, p[o], 1 - p[o]), 1e-6, 1)
    return float(-np.log(q).mean())


def seguimiento(filas: list[dict[str, str]], ap: list[archivo.Aparato], fechas: list[date], mm: np.ndarray,
                p: np.ndarray) -> dict[str, Any]:
    """Qué pasó después con cada aparato señalado: la prueba de si el control acierta.

    Por cada racha señalada como dudosa se comparan los 14 días siguientes: cuántos debió registrar lluvia y cuántos la
    registró. Un aparato sano daría algo cercano a 1.
    """
    fila, col = {a.clave: i for i, a in enumerate(ap)}, {d: j for j, d in enumerate(fechas)}
    vistos: dict[str, date] = {}
    episodios, esperado, observado = 0, 0.0, 0
    for f in filas:
        d, k = date.fromisoformat(f["hasta"]), f["clave"]
        previa, vistos[k] = vistos.get(k), d
        seguido = previa is not None and (d - previa).days <= SEGUIMIENTO_DIAS
        if f["estado"] != veredicto.DUDOSO or seguido or k not in fila or d not in col:
            continue
        tramo = slice(col[d] + 1, col[d] + 1 + SEGUIMIENTO_DIAS)
        if tramo.stop > len(fechas):
            continue
        o = ~np.isnan(mm[fila[k], tramo])
        episodios += 1
        esperado += float(p[fila[k], tramo][o].sum())
        observado += int((mm[fila[k], tramo][o] >= modelo.MOJADO_MM).sum())
    return {"dias": SEGUIMIENTO_DIAS, "episodios": episodios, "diasConLluviaEsperados": round(esperado, 1),
            "diasConLluviaObservados": observado}


def _ficha(i: int, a: archivo.Aparato, caso: veredicto.Caso, contexto: tuple) -> dict[str, Any]:
    mm, p, dist, ap, fechas, inicio = contexto
    senalado = caso.estado in (veredicto.DUDOSO, veredicto.OBSERVACION)
    pruebas = veredicto.evidencia(i, caso, mm, p, dist, ap, fechas) if senalado else []
    return {"codigo": a.codigo, "nombre": a.nombre, "departamento": a.departamento, "provincia": a.provincia,
            "distrito": a.distrito, "lat": a.lat, "lon": a.lon, "estado": caso.estado, "sorpresa": round(caso.s, 1),
            "ultimaLluvia": caso.ultima_lluvia.isoformat() if caso.ultima_lluvia else None,
            "ultimoDato": caso.ultimo_dato.isoformat() if caso.ultimo_dato else None,
            "texto": veredicto.explica(caso, pruebas, inicio), "pruebas": pruebas}


def documento(carpeta: Path, hasta: date, ahora: datetime, avisos: list[str], notas: list[str]) -> dict[str, Any]:
    """Calcula sobre el archivo ya guardado. No toca la red: con el mismo archivo da siempre lo mismo."""
    m = json.loads(MODELO.read_text(encoding="utf-8"))
    ap, fechas, mm = archivo.matriz(carpeta, hasta, VENTANA_DIAS)
    lat, lon = np.array([a.lat for a in ap]), np.array([a.lon for a in ap])
    dist = modelo.distancias_km(lat, lon)
    vistos = [satelite.abre(carpeta, d) for d in fechas]
    sat = satelite.rasgos(vistos, lat, lon)
    inicio = fechas[int(np.argmax((~np.isnan(mm)).any(0)))]
    mm = aparta_dias(mm, sat, m, fechas, avisos)
    p = probabilidades(mm, dist, sat, m)
    reciente = perdida(p[:, -lluvia.DIAS:], mm[:, -lluvia.DIAS:])
    if reciente > m["perdida_referencia"] + MARGEN_PERDIDA:
        avisos.append(f"modelo_fuera_de_rango: pérdida {reciente:.2f} en los últimos 15 días; la de referencia es "
                      f"{m['perdida_referencia']:.2f}. Los señalamientos de hoy valen menos")
    casos = veredicto.juzga(mm, p, modelo.sorpresas(p, mm), dist, fechas)
    senalados = [(a.clave, c.estado, c.s) for a, c in zip(ap, casos)
                 if c.estado in (veredicto.DUDOSO, veredicto.OBSERVACION)]
    archivo.anota(carpeta, hasta, senalados)
    fichas = [_ficha(i, a, c, (mm, p, dist, ap, fechas, inicio)) for i, (a, c) in enumerate(zip(ap, casos))]
    return {
        "version": VERSION, "generadoEn": ahora.isoformat(timespec="seconds"), "hasta": hasta.isoformat(),
        "desde": inicio.isoformat(),
        "diaPluviometrico": "de 07:00 del día indicado a 07:00 del siguiente, hora de Perú",
        "fuentes": ["SENAMHI, servidor de mapas abierto, capas monitoreo_meteorologico", "NOAA/CPC, CMORPH2"],
        "resumen": dict(Counter(f["estado"] for f in fichas)),
        "diasConSatelite": sum(z is not None for z in vistos[-lluvia.DIAS:]), "perdida": round(reciente, 3),
        "seguimiento": seguimiento(archivo.bitacora(carpeta), ap, fechas, mm, p),
        "avisos": avisos, "notas": notas, "estaciones": fichas,
    }


def corre(carpeta: Path, ahora: datetime, trae: Trae, trae_satelite: Trae) -> dict[str, Any]:
    """Una corrida completa. Las dos funciones de red se pasan para poder probarla sin red."""
    avisos: list[str] = []
    hoy = ahora.astimezone(LIMA).date()
    lectura = baja_capas(trae, avisos)
    vacio = not (carpeta / "aparatos.csv").exists()
    dias = lluvia.DIAS + (6 if vacio else 1)
    completa_satelite(carpeta, [hoy - timedelta(days=k) for k in range(1, dias)], trae_satelite, avisos, lectura.notas)
    ultimo, _ = archiva(lectura, carpeta, hoy, avisos)
    return documento(carpeta, ultimo, ahora, avisos, lectura.notas)


def _red(cliente: Any, intentos: int = 3) -> Trae:
    """GET con reintentos. 404 es «no está»; lo demás se dice en la bitácora de la corrida."""
    import httpx

    def trae(url: str) -> bytes | None:
        error = ""
        for _ in range(intentos):
            try:
                r = cliente.get(url)
                if r.status_code == 200:
                    return r.content
                if r.status_code == 404:
                    return None
                error = f"HTTP {r.status_code}"
            except httpx.HTTPError as e:
                error = repr(e)
        print(f"sin respuesta tras {intentos} intentos: {url}: {error}", file=sys.stderr)
        return None
    return trae


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    from ..tablero.pro_red import cliente_http

    with cliente_http() as cliente:
        try:
            doc = corre(a.archivo, datetime.now(timezone.utc), _red(cliente), _red(cliente))
        except (SinDatos, FechaDudosa, ValueError) as e:
            print(f"::error::pluviómetros: {type(e).__name__}: {e}", file=sys.stderr)
            return 2
    a.salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{doc['hasta']}: {doc['resumen']}")
    for aviso in doc["avisos"]:
        print(f"::warning::{aviso}")
    return 1 if doc["avisos"] else 0


if __name__ == "__main__":
    sys.exit(main())
