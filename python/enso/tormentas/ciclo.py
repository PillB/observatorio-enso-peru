"""Un cálculo completo: de la última imagen del satélite al documento del tablero. Lo corre ``tools/tormentas_equipo.py``.

Si no se puede calcular falla y dice por qué (``FuenteError``); no se inventa un documento. El anterior vence solo a los 90
minutos de su imagen y la página pasa a decir «sin datos».
"""

from __future__ import annotations

import contextlib
import email.utils
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping, Optional

import httpx
import numpy as np

from ..tablero.pro_red import FuenteError, pide
from . import ambiente, archivo, celulas, comprueba, documento, gfs, goes, modelo, movimiento, rasgos, recalibra
from .intentos import Basta, Intentos, motivo

#: Cuánto pasado se mira (para el movimiento, media hora; para la historia de cada tormenta, una hora).
PASADO = timedelta(minutes=60)
#: Una imagen más vieja que esto ya no permite decir «ahora». Lo normal son 11 a 25 minutos.
EDAD_MAXIMA = timedelta(minutes=45)
MOVIMIENTO = timedelta(minutes=30)
#: Imágenes que hacen falta en la última media hora (de 4) para medir hacia dónde se mueve la lluvia.
MINIMO_IMAGENES = 3
#: Con el reloj más corrido que esto no se calcula: con tres días de atraso saldría, sin que nada falle, el pronóstico de hace tres días.
RELOJ_CORRIDO = timedelta(minutes=10)


@dataclass(frozen=True)
class Red:
    """Cómo se pide cada fuente. Las pruebas ponen aquí archivos grabados. ``adelanto``: cuánto le lleva el reloj de la NOAA al de esta
    computadora, según su última respuesta; ``None`` si todavía no contestó."""

    imagen: goes.Trae
    modelo: gfs.TraeRango
    memoria: Optional[goes.Memoria] = None
    adelanto: Callable[[], Optional[timedelta]] = lambda: None


def reloj_corrido(red: Red) -> Optional[timedelta]:
    """Cuánto, si es más de lo tolerable."""
    corrido = red.adelanto()
    return corrido if corrido is not None and abs(corrido) > RELOJ_CORRIDO else None


def revisa_reloj(red: Red) -> None:
    corrido = reloj_corrido(red)
    if corrido:
        raise FuenteError(f"el reloj de esta computadora está {'atrasado' if corrido > timedelta(0) else 'adelantado'} "
                          f"{abs(corrido) // timedelta(minutes=1)} minutos: se corrige en Ajustes del Sistema, General, Fecha y hora")


def elegir(hay: dict[datetime, str], ahora: datetime) -> list[str]:
    """Las imágenes de la última hora hasta la más nueva. Falla si la más nueva es vieja: el pasado no es pronóstico."""
    if not hay:
        raise FuenteError(f"{goes.BASE}{goes.CARPETA}: ninguna imagen de las últimas dos horas")
    ultima = max(hay)
    if ahora - ultima > EDAD_MAXIMA:
        raise FuenteError(f"la última imagen del GOES-19 es de las {ultima:%H:%M} UTC, hace {(ahora - ultima).seconds // 60} "
                          f"minutos (máximo {EDAD_MAXIMA.seconds // 60})")
    return [k for t, k in sorted(hay.items()) if ultima - t <= PASADO]


def para_mover(imagenes: list[goes.Imagen], ultima: datetime) -> list[goes.Imagen]:
    """Las de la última media hora, si alcanzan y la más nueva se pudo leer."""
    usa = [i for i in imagenes if ultima - i.hora <= MOVIMIENTO]
    if len(usa) < MINIMO_IMAGENES or usa[-1].hora != ultima:
        raise FuenteError(f"de la última media hora solo se pudieron leer {len(usa)} imágenes de 4 (mínimo {MINIMO_IMAGENES}, "
                          f"con la de las {ultima:%H:%M} UTC): no se puede medir el movimiento")
    return usa


@dataclass(frozen=True)
class Calculo:
    """``cruda[ventana, fila, columna]``: lo que da el modelo, antes de corregir, como lo deja ``documento.codifica``."""

    ventanas: list[tuple[datetime, datetime]]
    cruda: np.ndarray
    tormentas: list[celulas.Tormenta]


def calcular(imagenes: list[goes.Imagen], ambientes: Mapping[str, object], m: modelo.Modelo) -> Calculo:
    """Probabilidad (en la muestra de celdas del documento) y tormentas.

    Si el satélite dejó un hueco grande, el modelo lo leería como seco y bajaría la probabilidad hasta a 100 km de ahí. Por eso la
    cuenta se hace dos veces, con el hueco seco y con lluvia fuerte en él, y solo se da un número donde las dos coinciden."""
    usa = para_mover(imagenes, imagenes[-1].hora)
    v, cruda = _probabilidades(usa, ambientes, m, 0.0)
    if any(rasgos.hay_ciego(i.lluvia) for i in usa):
        cruda = documento.donde_coinciden(cruda, _probabilidades(usa, ambientes, m, rasgos.SI_LLOVIERA)[1])
    ventanas = [rasgos.limites(usa[-1].hora, numero) for numero in rasgos.VENTANAS]
    return Calculo(ventanas, cruda, celulas.tormentas([i.hora for i in imagenes], [i.lluvia for i in imagenes], v))


def _probabilidades(usa: list[goes.Imagen], ambientes: Mapping[str, object], m: modelo.Modelo, a_ciegas: float) -> tuple[np.ndarray, np.ndarray]:
    """El movimiento y ``cruda[ventana, fila, columna]``, suponiendo ``a_ciegas`` mm/h donde el satélite no vio nada."""
    v = movimiento.flujo([i.hora for i in usa], [rasgos.rellena(i.lluvia, a_ciegas) for i in usa])
    ws = list(rasgos.ventanas(usa[-1].lluvia, usa[0].lluvia, v, usa[-1].hora, ambientes, a_ciegas, [i.lluvia for i in usa]))
    redes, crudas = m.dice([w.campos for w in ws], usa[-1].hora), []
    for k, w in enumerate(ws):
        p = m.probabilidad({n: documento.en_documento(c) for n, c in w.campos.items()}, w.numero)
        p = p if redes is None else modelo.mezcla(p, redes[k])
        crudas.append(documento.codifica(p, documento.en_documento(w.se_sabe)))
    return v, np.stack(crudas)


def _de_la_pagina(lineas: list[dict], ahora: datetime) -> list[dict]:
    """Los días de los últimos 60, desde el primero en que el tablero recibió alguno: antes no había a quién avisar, y no es una falla."""
    desde = (ahora - timedelta(days=recalibra.DIAS)).date().isoformat()
    primero = min((x["dia"] for x in lineas if x["recibidos"]), default="9999")
    return [x for x in lineas if x["dia"] >= max(desde, primero)]


def resumen(lineas: list[dict], ahora: datetime) -> Optional[dict]:
    """Lo comprobado en los últimos 60 días, para el documento: la ventana que avisa con tiempo, donde no llovía al calcular.
    ``emitidos`` son los que el tablero recibió; en los aciertos entran también los que se calcularon a su hora y no llegaron.
    ``None`` si todavía no hay ninguno. El detalle por ventana y región queda en ``comprobacion.jsonl``."""
    usa = _de_la_pagina(lineas, ahora)
    if not usa:
        return None
    con_tiempo = next(x for x in recalibra.puntaje(usa, solo_secas=True) if x["ventana"] == rasgos.CON_TIEMPO)
    return {"desde": usa[0]["dia"], "hasta": usa[-1]["dia"], "emitidos": sum(x["recibidos"] for x in usa),
            "esperados": sum(x["esperados"] for x in usa),
            **{k: con_tiempo[k] for k in ("diasConLluvia", "mejoraPct", "mejoraRango")}}


def emision(ultima: datetime) -> datetime:
    """La hora a la que sale el cálculo de una imagen: de ella depende qué corrida ya debía estar publicada."""
    return ultima + timedelta(minutes=rasgos.DEMORA_MIN)


def reune(red: Red, carpeta: Path, claves: list[str], ultima: datetime, avisa: Callable[[str], None]) -> tuple[list[goes.Imagen], dict[str, object]]:
    """Las imágenes de la última hora, con la más nueva, y los modelos del tiempo que ya estaban publicados al emitir."""
    imagenes = goes.bajar(red.imagen, claves, avisa, memoria=red.memoria)
    if not imagenes or imagenes[-1].hora != ultima:
        raise FuenteError(f"no se pudo leer la imagen de las {ultima:%H:%M} UTC")
    ambientes = ambiente.recientes(emision(ultima), ambiente.guardado(carpeta, red.modelo, avisa), avisa)
    if len(ambientes) < len(ambiente.FUENTES):
        avisa(f"modelos del tiempo que llegaron: {', '.join(ambientes) or 'ninguno'}; se usa el ajuste hecho para ese caso")
    return imagenes, ambientes


def pronostica(imagenes: list[goes.Imagen], ambientes: Mapping[str, object], m: modelo.Modelo, lineas: list[dict],
               emitido: datetime) -> tuple[Calculo, archivo.Pronostico]:
    """``lineas``: los días ya contados a esa hora, de los que sale la corrección."""
    c, ultima = calcular(imagenes, ambientes, m), imagenes[-1]
    publicada = recalibra.publicada(recalibra.correccion(lineas, m.ficha["version"]))
    ya = documento.en_documento(rasgos.maximo_cerca(np.nan_to_num(ultima.lluvia) >= rasgos.FUERTE)) > 0
    return c, archivo.Pronostico(ultima.hora, emitido, m.ficha["version"], c.cruda, publicada, ya)


def _contados(carpeta: Path, avisa: Callable[[str], None]) -> list[dict]:
    """Si el disco no entrega la cuenta de los aciertos, el pronóstico sale igual, sin corregir y sin decir cuánto acierta."""
    try:
        return comprueba.leer(carpeta, avisa)
    except OSError as e:
        avisa(f"el disco no entregó la cuenta de los aciertos: {e}")
        return []


def correr(carpeta: Path, red: Red, ahora: datetime, avisa: Callable[[str], None] = print,
           revisa: Callable[[dict], None] = lambda _: None) -> Optional[dict]:
    """Un cálculo. ``None`` si la última imagen ya se había usado. ``avisa`` recibe lo que faltó sin impedirlo. ``revisa`` falla si
    el documento no sirve: entonces el pronóstico no queda guardado, y la vuelta siguiente lo intenta otra vez."""
    hay = goes.disponibles(red.imagen, ahora - timedelta(hours=2), ahora)
    revisa_reloj(red)
    claves = elegir(hay, ahora)
    if max(hay) == archivo.ultima_imagen(carpeta, ahora):
        return None
    imagenes, ambientes = reune(red, carpeta, claves, max(hay), avisa)
    m, lineas = modelo.cargar(), _contados(carpeta, avisa)
    c, x = pronostica(imagenes, ambientes, m, lineas, ahora)
    ultima = imagenes[-1]
    doc = documento.documento(
        imagen=ultima.hora, lluvia=ultima.lluvia, ventanas=c.ventanas,
        probabilidades=[documento.en_porcentaje(c.cruda[k], x.publicada[k]) for k in range(len(c.cruda))],
        tormentas=c.tormentas, ficha=m.ficha, comprobacion=resumen(lineas, ahora),
        ambiente=[ambiente.ficha(n, ambientes.get(n), emision(ultima.hora)) for n in ambiente.FUENTES], ahora=ahora, demo=False)
    revisa(doc)
    archivo.guardar(carpeta, x)
    return doc


def de_internet(cliente: httpx.Client, memoria: Optional[goes.Memoria] = None) -> Red:
    adelanto = []

    def mira_la_hora(r: httpx.Response) -> None:
        with contextlib.suppress(KeyError, ValueError, TypeError):
            adelanto[:] = [email.utils.parsedate_to_datetime(r.headers["date"]) - datetime.now(timezone.utc)]
    cliente.event_hooks = {"response": [mira_la_hora]}
    return Red(lambda direccion: pide(cliente, direccion), lambda direccion, tramo: pide(cliente, direccion, tramo, obedece=True, tope=ambiente.CALLADO_S), memoria,
               lambda: adelanto[0] if adelanto else None)


def trae_del_pasado(red: Red, avisa: Callable[[str], None]) -> comprueba.TraeImagenes:
    def trae(desde: datetime, hasta: datetime, minimo: int, parte: float) -> list[goes.Imagen]:
        hay = goes.disponibles(red.imagen, desde, hasta)
        if len(hay) < minimo:  # antes de bajar 300 MB que no alcanzarían
            raise FuenteError(f"la NOAA publicó {len(hay)} imágenes entre {desde:%d/%m %H:%M} y {hasta:%d/%m %H:%M} UTC, hacen falta {minimo}")
        leidas = goes.bajar(red.imagen, list(hay.values()), avisa, memoria=red.memoria, toleradas=len(hay) - int(parte * len(hay)))
        if len(leidas) < int(parte * len(hay)):
            raise FuenteError(f"de las {len(hay)} imágenes publicadas se pudieron leer {len(leidas)}: se vuelve a intentar")
        return leidas
    return trae


def poner_al_dia(carpeta: Path, red: Red, ahora: datetime, avisa: Callable[[str], None], intentos: Intentos) -> Optional[dict]:
    """Cuenta un día, el más viejo que se pueda comprobar, y devuelve su línea. Uno que falla, por lo que sea, espera tres horas sin
    detener a los que siguen. ``Basta`` detiene a todos hasta la vuelta siguiente."""
    for dia in comprueba.pendientes(carpeta, ahora):
        cual = f"contar {dia}"
        if not intentos.toca(cual, ahora):
            continue
        try:
            x = comprueba.comprobar_dia(carpeta, dia, trae_del_pasado(red, avisa), intentos.van(cual), avisa)
        except Basta as e:
            e.anota(intentos, cual, ahora)
            raise
        except Exception as e:  # noqa: BLE001 — si un solo día raro detuviera la cuenta, no se contaría ninguno más
            intentos.fallo(cual, ahora, motivo(e))
        else:
            intentos.salio(cual)
            return x
    return None
