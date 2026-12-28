"""Corrida diaria del control de pluviómetros.

    python -m enso.estaciones.revisa --archivo CARPETA --salida pluviometros.json [--crudo CARPETA]
    python -m enso.estaciones.revisa --archivo CARPETA --salida p.json --capas CRUDO --ahora 2026-12-25T02:15+00:00

Baja las 15 capas diarias y las sumas del SENAMHI hasta que dos lecturas seguidas digan lo mismo, confirma a qué día
corresponde cada una, las archiva, completa el satélite, calcula y escribe el documento
(`docs/estaciones/pluviometros.schema.json`). Con `--crudo` guarda además las
capas tal como llegaron, y `--capas` las lee otra vez: si el lector tuviera un error, el archivo se rehace noche por noche.

La lluvia se archiva antes de pedir el satélite: el satélite se puede volver a bajar y la lluvia, a los 15 días, no.

Salidas: 0 completo; 1 el documento salió, con avisos que alguien debe mirar; 2 no se pudo y no se tocó el documento.
Cada aviso empieza por un código, explicado en `docs/operaciones.md`.
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from . import archivo, lluvia, modelo, registro, satelite, veredicto
from .archivo import FechaDudosa
from .salida import anota, escribe

WFS = ("https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature"
       "&outputFormat=application/json&typeName=")
VERSION = 1
VENTANA_DIAS = 120
MIN_ESTACIONES = 200     # la capa más corta de los 15 días tuvo 320
ATRASO_DIAS = 3
CRUDAS_DIAS = 90         # lo que duran las capas crudas en el artefacto de la corrida: más atrás no hay cómo rehacer
SEGUIMIENTO_DIAS = 14
MARGEN_PERDIDA = 0.10
#: Estaciones con lluvia entre las que el satélite solo haría esperar. Fuera de estos límites no falla una estación: falla la
#: fuente. De menos se mira solo donde el satélite vio lluvia clara, porque con el cielo seco espera más de la que cae; de
#: más se mira en todas. Lo medido en Colombia y en el Perú está en `docs/estaciones/prueba-pluviometros.json`.
MENOS_DIA, MAS_DIA = 0.25, 2.2
MENOS_QUINCENA, MAS_QUINCENA = 0.6, 1.4
MIN_ESPERADAS = 20       # con menos lluvias esperadas, un día no se puede juzgar
MAX_FALLAS = 6           # respuestas malas seguidas antes de dejar de pedirle a un servidor
ENTRE_LECTURAS_S = 60    # el SENAMHI rehace sus archivos varias veces al día; el 28-12-2026 tardó segundos
LECTURAS = 8             # si no hay dos seguidas iguales, se deja para mañana: las capas duran 15 días en línea
MISMO_HUECO = 3          # lecturas seguidas sin las mismas capas: no se están rehaciendo, no están
PLAZO_S = 600            # con el servidor lento, la que pase de aquí es la última
DESCANSO_S = 50          # menos que la espera entre lecturas, para que cada una vuelva a preguntar
MODELO = Path(__file__).with_name("datos") / "modelo_lluvia.json"
LIMA = ZoneInfo("America/Lima")
Trae = Callable[[str], "bytes | None"]
Capas = dict[tuple[str, int], list[dict[str, Any]]]
Descarta = Callable[[str], None]


NO_QUIETAS = "no-quietas.txt"      # en la copia de una noche en que no hubo dos lecturas iguales


class SinDatos(Exception):
    """No hay con qué hacer el documento de hoy."""


class EnMovimiento(SinDatos):
    """El SENAMHI cambiaba sus capas mientras se leían: lo que quedó en la copia puede mezclar dos días."""


def _que_dice(cuerpo: bytes) -> str:
    """El error que da GeoServer, sin las carpetas de su máquina. Si no es un error suyo, cómo empieza lo que llegó."""
    dicho = re.search(rb"<ServiceException[^>R]*>\s*([^\n<]+)", cuerpo[:4000])
    if not dicho:
        return f"empieza con {cuerpo[:80]!r}"
    return "el servidor dice: " + re.sub(r"/\S*/", "", dicho[1].decode("utf-8", "replace")).strip()[:200]


def _capa(nombre: str, trae: Trae, avisos: list[str], minimo: int) -> list[dict[str, Any]] | None:
    """Los rasgos de una capa, o `None` con un aviso que dice qué falló."""
    cuerpo = trae(WFS + nombre)
    if cuerpo is None:
        avisos.append(f"capa_sin_respuesta: {nombre}")
        return None
    try:
        rasgos = json.loads(cuerpo)["features"]
        llenos = [r for r in rasgos if isinstance(r, dict) and r.get("geometry") and r.get("properties")]
    except (ValueError, KeyError, TypeError):
        avisos.append(f"capa_ilegible: {nombre} no es GeoJSON; {_que_dice(cuerpo)}")
        return None
    if len(llenos) < len(rasgos):
        avisos.append(f"filas_vacias: {nombre} trae {len(rasgos) - len(llenos)} de {len(rasgos)} filas sin datos o sin lugar")
    if len(llenos) < minimo:
        avisos.append(f"capa_corta: {nombre} trae {len(llenos)} estaciones y se esperaban al menos {minimo}")
        return None
    return llenos


def _lee_todo(trae: Trae) -> tuple[Capas, list[str]]:
    """Las 15 capas diarias y las 16 de sumas que llegaron bien, y qué falló en las otras."""
    avisos: list[str] = []
    todas = [(m, i) for m, n in ((lluvia.CAPA_DIA, lluvia.DIAS), (lluvia.CAPA_SUMA, lluvia.SUMAS)) for i in range(1, n + 1)]
    with ThreadPoolExecutor(4) as ex:
        llegan = ex.map(lambda c: _capa(c[0].format(i=c[1]), trae, avisos, MIN_ESTACIONES), todas)
        return {c: r for c, r in zip(todas, llegan) if r is not None}, avisos


def _dicen_lo_mismo(una: list[dict[str, Any]], otra: list[dict[str, Any]]) -> bool:
    """Sin contar el orden ni el número que el servidor le pone a cada fila."""
    def filas(capa: list[dict[str, Any]]) -> list[str]:
        return sorted(json.dumps([r.get("geometry"), r.get("properties")], sort_keys=True) for r in capa)
    return una == otra or filas(una) == filas(otra)


def _compara(antes: Capas, ahora: Capas) -> tuple[list[str], list[str], bool]:
    """Las capas que cambiaron entre dos lecturas, las que solo llegaron en la segunda, y si todo sigue igual, también lo que falta."""
    cambian = [m.format(i=i) for m, i in sorted(ahora.keys() & antes.keys()) if not _dicen_lo_mismo(antes[m, i], ahora[m, i])]
    return cambian, [m.format(i=i) for m, i in sorted(ahora.keys() - antes.keys())], not cambian and ahora.keys() == antes.keys()


def lee_quietas(trae: Trae, espera: Callable[[float], None], reloj: Callable[[], float] = time.monotonic,
                descarta: Descarta = lambda capa: None) -> tuple[Capas, list[str]]:
    """Lee todo hasta que dos lecturas seguidas digan lo mismo, para no juntar capas de antes y de después de un cambio.

    La primera lectura termina antes de que empiece la segunda. Entonces, todo lo que salió igual en las dos estaba a la vez
    en el servidor en ese momento. Si falta alguna capa también se vuelve a leer, porque suele ser un archivo que se está
    rehaciendo; si faltan las mismas tres veces seguidas, se sigue sin ellas. Si no llega ninguna dos veces, el servidor no
    contesta y no se insiste más. La que solo llegó en la última lectura no se usa, y se le dice a `descarta`.
    """
    empezo, (ahora, _), iguales = reloj(), _lee_todo(trae), 1
    for vez in range(2, LECTURAS + 1):
        espera(ENTRE_LECTURAS_S)
        antes, (ahora, avisos) = ahora, _lee_todo(trae)
        cambian, solas, igual = _compara(antes, ahora)
        avisos += [f"capa_sin_respuesta: {capa} llegó una sola vez" for capa in solas]
        iguales = iguales * igual + 1            # vuelve a 1 si no salió igual
        no_mas = any((vez == LECTURAS, reloj() - empezo > PLAZO_S, not {**antes, **ahora}))
        if no_mas or not cambian and (not avisos or iguales == MISMO_HUECO):
            break
    if cambian:
        raise EnMovimiento(f"capas_en_movimiento: tras {vez} lecturas, {len(cambian)} capas todavía cambian de una a otra: "
                           f"{', '.join(cambian[:4])}. No se guarda nada; mañana siguen en línea")
    for capa in solas:
        descarta(capa)
    return {c: ahora[c] for c in sorted(ahora.keys() & antes.keys())}, avisos


def baja_capas(trae: Trae, avisos: list[str], conocidos: dict[lluvia.Sitio, set[str]],
               espera: Callable[[float], None], descarta: Descarta = lambda capa: None) -> lluvia.Lectura:
    """Las 15 capas diarias y las 16 de sumas. Una capa que falla deja un hueco, no tumba a las demás."""
    try:
        llegaron, dichos = lee_quietas(trae, espera, descarta=descarta)
        avisos.extend(dichos)
        capas, sumas = ({i: r for (m, i), r in llegaron.items() if m == molde} for molde in (lluvia.CAPA_DIA, lluvia.CAPA_SUMA))
        if not capas:
            raise SinDatos("no llegó ninguna capa diaria del SENAMHI: " + "; ".join(avisos[:3]))
        lectura = lluvia.arma(capas, sumas, conocidos)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise SinDatos(f"las capas del SENAMHI cambiaron de forma: {e!r}") from e
    if not lectura.series:
        raise SinDatos(f"ninguna estación de las capas del SENAMHI se pudo usar: {'; '.join(lectura.avisos[:3])}")
    avisos.extend(lectura.avisos)
    return lectura


def reconoce(lectura: lluvia.Lectura, carpeta: Path, hoy: date, avisos: list[str]) -> None:
    """Deja solo las series de las que se sabe de qué aparato son (`registro.py`)."""
    todas, dichos = len(lectura.series), lluvia.Dichos([], lectura.notas)
    lectura.series = registro.identifica(lectura.series, carpeta, hoy, dichos)
    if len(lectura.series) < MIN_ESTACIONES:
        raise SinDatos(f"solo se sabe de qué aparato son {len(lectura.series)} de {todas} series: {'; '.join(dichos.avisos)}")
    avisos.extend(dichos.avisos)


def completa_satelite(carpeta: Path, dias: list[date], trae: Trae, avisos: list[str], notas: list[str]) -> None:
    """Baja solo los días que faltan. Sin satélite el control sigue con las vecinas, y lo dice.

    Un día incompleto se avisa una sola noche, la primera; después queda como nota. Así, tres avisos en cinco noches son tres
    días sin satélite y no el mismo día contado tres veces.
    """
    for d in dias:
        donde = avisos if d == max(dias) else notas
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


def fecha_por_satelite(lectura: lluvia.Lectura, carpeta: Path, hoy: date) -> date:
    """El día de la capa 1, cuando todavía no hay archivo propio con qué compararla."""
    mm, lat, lon = _capas_en_matriz(lectura.series)
    vistos = {d: satelite.abre(carpeta, d) for d in (hoy - timedelta(days=k) for k in range(lluvia.DIAS + 6))}
    en_punto = {d: satelite.rasgos([z], lat, lon)["s1"][:, 0] for d, z in vistos.items() if z is not None}
    return archivo.fecha_por_satelite(mm, en_punto, hoy)[0]


def aparta(lectura: lluvia.Lectura, capas: list[int], porque: str, avisos: list[str]) -> None:
    """Quita las capas leídas mientras el SENAMHI las corría un día. Mañana vuelven a estar."""
    if capas:
        avisos.append(f"capas_a_medias: las capas {capas} {porque} y no se guardan")
        for s in lectura.series:
            s.mm = {c: v for c, v in s.mm.items() if c not in capas}


def archiva(lectura: lluvia.Lectura, carpeta: Path, ultimo: date, hoy: date, avisos: list[str]) -> None:
    """Aparta las capas de las que no se sabe el día y guarda el resto."""
    primera, todas = not (carpeta / "aparatos.csv").exists(), {c for s in lectura.series for c in s.mm}
    corridas = archivo.capas_corridas(lectura.series, carpeta, ultimo, firmes=lectura.firmes, malas=lectura.malas,
                                      es_ayer=(hoy - ultimo).days == 1)
    if primera and set(corridas) == todas:                     # sin archivo, esperar dejaría la red vacía si nunca cuadran
        corridas = []
    aparta(lectura, corridas, "no tienen prueba de ser del día que les toca", avisos)
    if (hoy - ultimo).days > ATRASO_DIAS:
        avisos.append(f"capas_sin_renovar: el último día publicado es {ultimo}, hace {(hoy - ultimo).days} días")
    nuevos, corregidos = archivo.guarda(carpeta, lectura.series, ultimo)
    print(f"archivo: capa 1 = {ultimo}, {nuevos} valores nuevos, {corregidos} corregidos")


def probabilidades(mm: np.ndarray, dist: np.ndarray, sat: dict[str, np.ndarray],
                   m: dict[str, Any]) -> np.ndarray:
    """P(lluvia) de cada aparato y día: con satélite donde lo hay, solo con vecinas donde no."""
    r = {**modelo.rasgos_vecinas(mm, dist), **sat}
    con, sin = (modelo.Logistica.de_json(m[k]).logit(r) for k in ("con_satelite", "solo_vecinas"))
    z = np.where(np.isfinite(con), con, sin)
    return 1 / (1 + np.exp(-z))


def contra_satelite(mm: np.ndarray, sat: dict[str, np.ndarray], m: dict[str, Any], piso: float = 0.0
                    ) -> tuple[np.ndarray, np.ndarray]:
    """Por día, cuántas estaciones registraron lluvia y cuántas haría esperar el satélite solo.

    Las vecinas no sirven para esto: si la fuente publica ceros en todo el país, todas las vecinas coinciden. Con `piso`
    se miran solo los sitios donde el satélite daba la lluvia por probable.
    """
    p = 1 / (1 + np.exp(-modelo.Logistica.de_json(m["solo_satelite"]).logit(sat)))
    o = ~np.isnan(mm) & (np.nan_to_num(p) >= max(piso, 1e-9))
    esperadas = np.where(o, p, 0).sum(0)
    juzga = esperadas >= MIN_ESPERADAS
    return np.where(juzga, (o & (np.nan_to_num(mm) >= modelo.MOJADO_MM)).sum(0), 0), np.where(juzga, esperadas, 0)


def dias_malos(mm: np.ndarray, sat: dict[str, np.ndarray], m: dict[str, Any], fechas: list[date],
               avisos: list[str], notas: list[str]) -> np.ndarray:
    """Días en que toda la red contradice al satélite. No se sabe cuál de los dos falló, así que no prueban nada.

    Se avisa mientras el día es reciente; después queda como nota, porque sigue en la ventana cuatro meses.
    """
    claras, todas = contra_satelite(mm, sat, m, modelo.P_MINIMA), contra_satelite(mm, sat, m)
    menos, mas = claras[0] < MENOS_DIA * claras[1], todas[0] > MAS_DIA * todas[1]
    for j in np.flatnonzero(menos | mas):
        v, e = (claras if menos[j] else todas)
        donde = avisos if (fechas[-1] - fechas[j]).days < ATRASO_DIAS else notas
        donde.append(f"dia_contra_satelite: el {fechas[j]} registraron lluvia {v[j]} estaciones y el satélite hacía "
                  f"esperar {e[j]:.0f}. Ese día no prueba nada contra nadie")
    ultimos = slice(-lluvia.DIAS, None)
    (v, e), (vt, et) = ((x[0][ultimos].sum(), x[1][ultimos].sum()) for x in (claras, todas))
    if v < MENOS_QUINCENA * e or vt > MAS_QUINCENA * et:
        avisos.append(f"red_contra_satelite: en 15 días hubo {vt} registros de lluvia y el satélite hacía esperar {et:.0f}. "
                      f"Los señalamientos de hoy valen menos")
    return menos | mas


def perdida(p: np.ndarray, mm: np.ndarray) -> float | None:
    """Pérdida logarítmica media: cuánto se equivoca el modelo en los días con dato. `None` si no quedó ninguno."""
    o = ~np.isnan(mm) & ~np.isnan(p)
    q = np.clip(np.where(mm[o] >= modelo.MOJADO_MM, p[o], 1 - p[o]), 1e-6, 1)
    return round(float(-np.log(q).mean()), 3) if o.any() else None


def _avisa_perdida(reciente: float | None, m: dict[str, Any], avisos: list[str]) -> None:
    if reciente is None:
        avisos.append("sin_dias_validos: ninguno de los últimos 15 días sirve para juzgar")
    elif reciente > m["perdida_referencia"] + MARGEN_PERDIDA:
        avisos.append(f"modelo_fuera_de_rango: pérdida {reciente:.2f} en los últimos 15 días; la de referencia es "
                      f"{m['perdida_referencia']:.2f}. Los señalamientos de hoy valen menos")


def _senalados(filas: list[dict[str, str]]) -> list[tuple[str, date]]:
    """El primer día de cada racha señalada como dudosa. Dos señales a menos de 14 días son la misma racha."""
    vistos: dict[str, date] = {}
    salen = []
    for f in (f for f in filas if f["estado"] == veredicto.DUDOSO):
        d, k = date.fromisoformat(f["hasta"]), f["clave"]
        previa, vistos[k] = vistos.get(k), d
        if previa is None or (d - previa).days > SEGUIMIENTO_DIAS:
            salen.append((k, d))
    return salen


def seguimiento(filas: list[dict[str, str]], ap: list[archivo.Aparato], fechas: list[date], mm: np.ndarray,
                p: np.ndarray) -> dict[str, Any]:
    """Qué pasó después con cada aparato señalado: la prueba de si el control acierta.

    Por cada racha señalada se comparan los 14 días siguientes: en cuántos el modelo esperaba lluvia y en cuántos el
    aparato la registró. Uno sano daría algo cercano a 1.
    """
    fila, col = {a.clave: i for i, a in enumerate(ap)}, {d: j for j, d in enumerate(fechas)}
    episodios, esperado, observado = 0, 0.0, 0
    for k, d in _senalados(filas):
        if k not in fila or d not in col:
            continue
        tramo = slice(col[d] + 1, col[d] + 1 + SEGUIMIENTO_DIAS)
        if tramo.stop > len(fechas):
            continue
        o = ~np.isnan(mm[fila[k], tramo]) & ~np.isnan(p[fila[k], tramo])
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
    # Un día malo no aporta evidencia, pero la lluvia que un aparato midió ese día sigue siendo suya.
    p = np.where(dias_malos(mm, sat, m, fechas, avisos, notas), np.nan, probabilidades(mm, dist, sat, m))
    reciente = perdida(p[:, -lluvia.DIAS:], mm[:, -lluvia.DIAS:])
    _avisa_perdida(reciente, m, avisos)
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
        "diasConSatelite": sum(z is not None for z in vistos[-lluvia.DIAS:]), "perdida": reciente,
        "seguimiento": seguimiento(archivo.bitacora(carpeta), ap, fechas, mm, p),
        "avisos": avisos, "notas": notas, "estaciones": fichas,
    }


def corre(carpeta: Path, ahora: datetime, trae: Trae, trae_satelite: Trae,
          espera: Callable[[float], None] = lambda s: None, descarta: Descarta = lambda capa: None) -> dict[str, Any]:
    """Una corrida completa. Las dos funciones de red, y la espera entre lecturas, se pasan para poder probarla sin red. A
    `descarta` se le dice cada capa que llegó y no se usó."""
    avisos: list[str] = []
    hoy = ahora.astimezone(LIMA).date()
    conocidos: dict[lluvia.Sitio, set[str]] = defaultdict(set)
    for a in registro.vigentes(carpeta, hoy).values():
        conocidos[a.lat, a.lon].add(a.codigo)
    lectura = baja_capas(trae, avisos, conocidos, espera, descarta)
    reconoce(lectura, carpeta, hoy, avisos)
    aparta(lectura, archivo.capas_repetidas(lectura.series, lectura.firmes), "son todavía de ayer", avisos)
    vacio = not (carpeta / "aparatos.csv").exists()
    dias = [hoy - timedelta(days=k) for k in range(1, lluvia.DIAS + (6 if vacio else 1))]
    ultimo = archivo.fecha_por_archivo(lectura.series, carpeta, hoy)
    if ultimo:                                   # lo que se pierde primero: la lluvia se guarda antes de pedir el satélite
        archiva(lectura, carpeta, ultimo, hoy, avisos)
        completa_satelite(carpeta, dias, trae_satelite, avisos, lectura.notas)
    else:
        completa_satelite(carpeta, dias, trae_satelite, avisos, lectura.notas)
        ultimo = fecha_por_satelite(lectura, carpeta, hoy)
        archiva(lectura, carpeta, ultimo, hoy, avisos)
    # Si la capa más nueva espera, se juzga hasta el último día guardado: el que falta lo apartó la revisión, no los aparatos.
    guardado = max(archivo.ultimo_dato(carpeta, hoy, CRUDAS_DIAS).values(), default=ultimo)
    doc = documento(carpeta, min(ultimo, guardado), ahora, avisos, lectura.notas)
    repetidos = archivo.se_repiten(carpeta, hoy, {a.split(":")[0] for a in avisos})
    doc["avisos"] = avisos + [f"se_repite: {c} salió en {n} de las últimas {archivo.NOCHES} noches" for c, n in repetidos.items()]
    return doc


def red(cliente: Any, espera: Callable[[float], None] = time.sleep, reloj: Callable[[], float] = time.monotonic) -> Trae:
    """GET de `pro_red.pide`, que espera entre intentos y no insiste ante una negativa. 404 es «no está».

    Tras `MAX_FALLAS` respuestas malas seguidas deja de pedir un rato: un servidor caído no se come el tiempo de la corrida.
    Pasado el descanso prueba otra vez, y con una sola falla más vuelve a descansar.
    """
    from ..tablero.pro_red import FuenteError, pide

    fallas, ultima = 0, 0.0

    def trae(url: str) -> bytes | None:
        nonlocal fallas, ultima
        if fallas >= MAX_FALLAS and reloj() - ultima < DESCANSO_S:
            return None
        try:
            cuerpo = pide(cliente, url, espera=espera)
        except FuenteError as e:
            ausente = e.estado == 404            # el servidor contesta, y dice que ese archivo no está
            fallas, ultima = 0 if ausente else fallas + 1, reloj()
            if not ausente:
                print(f"sin respuesta: {e}", file=sys.stderr)
            return None
        fallas = 0
        return cuerpo
    return trae


def _copia(carpeta: Path, capa: str) -> Path:
    return carpeta / f"{capa.rsplit(':', 1)[-1]}.json.gz"


def con_copia(trae: Trae, carpeta: Path) -> Trae:
    """Lo mismo que `trae`, y deja la última respuesta de cada capa, tal como llegó, en `carpeta`."""
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / NO_QUIETAS).unlink(missing_ok=True)

    def f(url: str) -> bytes | None:
        cuerpo, p = trae(url), _copia(carpeta, url)
        if cuerpo is None:
            p.unlink(missing_ok=True)            # no se deja la de una lectura anterior entre las de esta
        else:
            p.write_bytes(gzip.compress(cuerpo, mtime=0))
        return cuerpo
    return f


def de_copia(carpeta: Path) -> Trae:
    """Las capas que `con_copia` dejó otra noche, en vez de las del servidor.

    Una copia leída dos veces siempre sale igual. Por eso la de una noche sin dos lecturas iguales lleva su marca, y no se lee.
    """
    marca = carpeta / NO_QUIETAS
    if marca.exists():
        raise EnMovimiento(f"la copia {carpeta.name} no se puede usar: esa noche no hubo dos lecturas iguales. "
                           f"{marca.read_text(encoding='utf-8')}")

    def f(url: str) -> bytes | None:
        p = _copia(carpeta, url)
        return gzip.decompress(p.read_bytes()) if p.exists() else None
    return f


def _hora(texto: str) -> datetime:
    """Sin zona, la noche de Lima podría leerse como la de otro sitio y correr las fechas un día."""
    h = datetime.fromisoformat(texto)
    if h.tzinfo is None:
        raise ValueError(f"falta la zona horaria en {texto!r}")
    return h


def _corre_pedido(a: argparse.Namespace, cliente: Any) -> dict[str, Any]:
    trae = de_copia(a.capas) if a.capas else red(cliente)
    espera = (lambda s: None) if a.capas else time.sleep
    if not a.crudo:
        return corre(a.archivo, a.ahora, trae, red(cliente), espera)
    try:                                         # la copia queda con lo mismo que se usó: si no, al leerla otra vez saldría otra cosa
        return corre(a.archivo, a.ahora, con_copia(trae, a.crudo), red(cliente), espera,
                     lambda capa: _copia(a.crudo, capa).unlink(missing_ok=True))
    except EnMovimiento as e:
        (a.crudo / NO_QUIETAS).write_text(str(e), encoding="utf-8")
        raise


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True)
    ap.add_argument("--salida", type=Path, required=True)
    ap.add_argument("--crudo", type=Path, help="dónde dejar las capas tal como llegaron")
    ap.add_argument("--capas", type=Path, help="leer las capas de una copia guardada con --crudo, no del servidor")
    ap.add_argument("--ahora", type=_hora, default=datetime.now(timezone.utc),
                    help="la hora de esa copia, con su zona: 2026-12-25T02:15+00:00")
    a = ap.parse_args(argv)
    from ..tablero.pro_red import cliente_http

    with cliente_http() as cliente:
        try:
            doc = _corre_pedido(a, cliente)
            escribe(a.salida, doc)
        except (SinDatos, FechaDudosa, registro.CodigosPerdidos, ValueError) as e:
            anota("error", f"pluviómetros: {type(e).__name__}: {e}")
            return 2
    print(f"{doc['hasta']}: {doc['resumen']}")
    for aviso in doc["avisos"]:
        anota("warning", aviso)
    return 1 if doc["avisos"] else 0


if __name__ == "__main__":
    sys.exit(main())
