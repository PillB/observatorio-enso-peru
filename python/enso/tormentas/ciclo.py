"""Un cálculo completo: de la última imagen del satélite al documento del tablero.

    python -m enso.tormentas.ciclo --archivo CARPETA --salida tormentas.json
    python -m enso.tormentas.ciclo --archivo CARPETA --comprobar      # aparte: cuenta un día ya terminado

Salidas: 0 documento nuevo; 3 no hay imagen más nueva que la última ya usada (normal: se vuelve a mirar en unos minutos);
2 no se pudo calcular, y se dice por qué. Si no sale documento, no se inventa uno: el anterior vence solo a los 90 minutos
de su imagen y la página pasa a decir «sin datos».
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping, Optional

import httpx
import numpy as np

from ..tablero.pro_red import FuenteError, cliente_http, pide
from . import ambiente, archivo, celulas, comprueba, documento, gfs, goes, modelo, movimiento, rasgos, recalibra

#: Cuánto pasado se mira (para el movimiento, media hora; para la historia de cada tormenta, una hora).
PASADO = timedelta(minutes=60)
#: Una imagen más vieja que esto ya no permite decir «ahora». Lo normal son 11 a 25 minutos.
EDAD_MAXIMA = timedelta(minutes=45)
MOVIMIENTO = timedelta(minutes=30)
#: Imágenes que hacen falta en la última media hora (de 4) para medir hacia dónde se mueve la lluvia.
MINIMO_IMAGENES = 3


def avisa(texto: str) -> None:
    print(f"::warning::{texto}")


@dataclass(frozen=True)
class Red:
    """Cómo se pide cada fuente. Las pruebas ponen aquí archivos grabados."""

    imagen: goes.Trae
    modelo: gfs.TraeRango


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
    crudas = []
    for w in rasgos.ventanas(usa[-1].lluvia, usa[0].lluvia, v, usa[-1].hora, ambientes, a_ciegas, [i.lluvia for i in usa]):
        p = m.probabilidad({k: documento.en_documento(c) for k, c in w.campos.items()}, w.numero)
        crudas.append(documento.codifica(p, documento.en_documento(w.se_sabe)))
    return v, np.stack(crudas)


def resumen(lineas: list[dict], ahora: datetime) -> Optional[dict]:
    """Lo comprobado en los últimos 60 días, para el documento: la ventana que avisa con tiempo, donde no llovía al calcular.
    ``None`` si todavía no hay ninguno. El detalle por ventana y región queda en ``comprobacion.jsonl``."""
    desde = (ahora - timedelta(days=recalibra.DIAS)).date().isoformat()
    usa = [x for x in lineas if x["dia"] >= desde]
    if not usa:
        return None
    con_tiempo = next(x for x in recalibra.puntaje(usa, solo_secas=True) if x["ventana"] == rasgos.CON_TIEMPO)
    return {"desde": usa[0]["dia"], "hasta": usa[-1]["dia"], "emitidos": sum(x["emitidos"] for x in usa),
            "esperados": sum(x["esperados"] for x in usa),
            **{k: con_tiempo[k] for k in ("diasConLluvia", "mejoraPct", "mejoraRango")}}


def correr(carpeta: Path, red: Red, ahora: datetime) -> Optional[dict]:
    """Un cálculo. ``None`` si la última imagen ya se había usado."""
    hay = goes.disponibles(red.imagen, ahora - timedelta(hours=2), ahora)
    claves = elegir(hay, ahora)
    if max(hay) == archivo.ultima_imagen(carpeta, ahora):
        return None
    imagenes = goes.bajar(red.imagen, claves, avisa)
    if not imagenes or imagenes[-1].hora != max(hay):
        raise FuenteError(f"no se pudo leer la imagen de las {max(hay):%H:%M} UTC")
    ambientes = ambiente.recientes(max(hay) + timedelta(minutes=rasgos.DEMORA_MIN), ambiente.guardado(carpeta, red.modelo), avisa)
    if len(ambientes) < len(ambiente.FUENTES):
        avisa(f"modelos del tiempo que llegaron: {', '.join(ambientes) or 'ninguno'}; se usa el ajuste hecho para ese caso")
    m, lineas = modelo.cargar(), comprueba.leer(carpeta)
    c = calcular(imagenes, ambientes, m)
    publicada = recalibra.publicada(recalibra.correccion(lineas, m.ficha["version"]))
    ultima = imagenes[-1]
    ya = documento.en_documento(rasgos.maximo_cerca(np.nan_to_num(ultima.lluvia) >= rasgos.FUERTE)) > 0
    archivo.guardar(carpeta, archivo.Pronostico(ultima.hora, ahora, m.ficha["version"], c.cruda, publicada, ya))
    return documento.documento(
        imagen=ultima.hora, lluvia=ultima.lluvia, ventanas=c.ventanas,
        probabilidades=[documento.en_porcentaje(c.cruda[k], publicada[k]) for k in range(len(c.cruda))],
        tormentas=c.tormentas, ficha=m.ficha, comprobacion=resumen(lineas, ahora),
        ambiente={f.texto: ambientes[n].corrida if n in ambientes else None for n, f in ambiente.FUENTES.items()}, ahora=ahora, demo=False)


def de_internet(cliente: httpx.Client) -> Red:
    return Red(lambda direccion: pide(cliente, direccion), lambda direccion, tramo: pide(cliente, direccion, tramo))


def poner_al_dia(carpeta: Path, red: Red, ahora: datetime, di: Callable[[str], None] = print) -> None:
    """Cuenta un día: el más viejo que se pueda comprobar. Uno sin imágenes espera su turno sin detener a los que siguen."""
    def trae(desde: datetime, hasta: datetime, minimo: int, parte: float) -> list[goes.Imagen]:
        hay = goes.disponibles(red.imagen, desde, hasta)
        if len(hay) < minimo:  # antes de bajar 300 MB que no alcanzarían
            raise FuenteError(f"la NOAA publicó {len(hay)} imágenes entre {desde:%d/%m %H:%M} y {hasta:%d/%m %H:%M} UTC, hacen falta {minimo}")
        leidas = goes.bajar(red.imagen, list(hay.values()), avisa)
        if len(leidas) < int(parte * len(hay)):
            raise FuenteError(f"de las {len(hay)} imágenes publicadas se pudieron leer {len(leidas)}: se vuelve a intentar")
        return leidas

    for dia in comprueba.pendientes(carpeta, ahora):
        try:
            x = comprueba.comprobar_dia(carpeta, dia, trae, ahora, avisa)
        except FuenteError as e:
            avisa(f"no se pudo comprobar el {dia}: {e}")
            continue
        di(f"comprobado el {dia}: {x['emitidos']} pronósticos de {x['esperados']}, {x['sinSaber']} ventanas sin saber")
        return


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True, help="copia de la rama data-tormentas")
    que = ap.add_mutually_exclusive_group(required=True)
    que.add_argument("--salida", type=Path)
    que.add_argument("--comprobar", action="store_true", help="en vez de calcular, contar un día ya terminado")
    a = ap.parse_args(argv)
    ahora = datetime.now(timezone.utc)
    with cliente_http() as cliente:
        red = de_internet(cliente)
        if a.comprobar:
            poner_al_dia(a.archivo, red, ahora)
            return 0
        try:
            doc = correr(a.archivo, red, ahora)
        except FuenteError as e:
            print(f"::error::Tormentas sin calcular: {e}", file=sys.stderr)
            return 2
    if doc is None:
        print("La última imagen ya se había usado: no hay nada nuevo.")
        return 3
    archivo.escribe(a.salida, documento.escribe(doc))
    print(f"Imagen {doc['imagen']['hora']}: {doc['tormentasVistas']} tormentas, {len(doc['distritos'])} distritos con 10 % o más, "
          f"{a.salida.stat().st_size / 1e3:.0f} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
