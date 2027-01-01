"""El pronóstico de esta semana, en la forma que dibuja la pantalla (``pronosticos`` de ``tablero-cadenas/1``).

Aquí no se elige ni se pone nota a nada. Qué regla va en cada grupo y cuánto acertó salen de ``pronostico_acierto.json``, que escribe la prueba
(``pronostico_prueba.py``); la firma y las cifras del examen, de ``pronostico_firma.json``, que escribe la validación. Sin firma, el pronóstico sale con ``publicable: false`` y su motivo.

Uso, desde ``python/``, con el lunes en que se hace el pronóstico::

    python -m enso.cadenas.pronostico_publica CARPETA salida.json 2026-12-28
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

import numpy as np

from . import pronostico_banco as banco
from .documento import ALIMENTOS
from .pronostico_bases import BASES, Modelo, Pregunta
from .pronostico_clasicos import CLASICOS
from .pronostico_firma import FIRMA, con_firma, es_ancha, movido, nota_ancha
from .pronostico_notas import CON_NOTA, NIVELES
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lee, lunes_de
from .pronostico_rango import CAMBIOS, lo_que_se_mueve, que_corrige

ARCHIVOS = {"precio-mayor": "siea-precio-lima.csv.gz", "ingreso": "siea-ingreso.csv.gz"}
#: Cómo se llama cada grupo en la pantalla, y con cuántos decimales va.
NODO = {"precio-mayor": ("precio", 2), "ingreso": ("abasto", 0)}
ACIERTO = Path(__file__).with_name("pronostico_acierto.json")
#: Los cortes de subida que usa el tablero de alimentos, en %.
CORTES = (5, 10)
MODELOS: dict[str, Modelo] = {**BASES, **CLASICOS}
SIN_FIRMA = "todavía no lo revisa quien valida"
NO_CUMPLE = "no cumplió los rangos pedidos: el de 80 % contuvo {} de cada 100 en la prueba"
SE_MUEVE = "su precio cambió {:.0f} % por semana en el último mes, más de lo que se ha podido probar"


def pregunta(grupo: str) -> Pregunta:
    return Pregunta(tuple((f"{grupo}.{a}", "lima-mayor") for a in ALIMENTOS))


def tabla(carpeta: Path, grupo: str, uso: Uso) -> Tabla:
    """Solo las series de los cinco alimentos: el archivo trae cientos por variedad."""
    return lee([carpeta / ARCHIVOS[grupo]], uso, {s for s, _ in pregunta(grupo).objetivos})


def pasa(q: np.ndarray, base: float) -> dict[str, float]:
    """La probabilidad de que suba ese porcentaje o más desde ``base``. Los cuantiles van de 5 a 95 %: 0,05 quiere decir «5 % o menos»."""
    return {str(c): round(1 - float(np.interp(np.log(base * (1 + c / 100)), np.log(q), NIVELES)), 2) for c in CORTES}


def partida(vista: Vista, serie: str, lugar: str) -> tuple[date, float]:
    """Con qué se compara en la pantalla, y de qué día es: el último precio conocido, o las toneladas de la última semana con sus siete días."""
    dias = vista.dias(serie, lugar)
    if serie.startswith("precio"):
        return vista.ultimo_dia(serie, lugar), float(dias[np.isfinite(dias)][-1])
    entera = np.flatnonzero(np.isfinite(dias).all(1))[-1]
    return lunes_de(vista.primera + int(entera)) + timedelta(days=6), float(dias[entera].sum())


def _semana(origen: date, horizonte: int, q: np.ndarray, base: float, decimales: int) -> dict:
    """Con la fecha de su domingo, como todas las semanas del documento."""
    fecha = origen + timedelta(days=7 * horizonte - 1)
    bandas = {f"p{round(100 * t):02d}": round(float(q[NIVELES.index(t)]), decimales) for t in CON_NOTA}
    return {"fecha": fecha.isoformat(), **bandas, "base": round(base, decimales)}


def _motivo(prueba: dict, alimento: str, cambio: float, veces: float) -> str:
    """Por qué no se publica, o vacío. Sin cumplir con sus rangos no hay firma que valga, y con firma tampoco va un alimento que se mueve más de lo probado."""
    if not prueba["rangos"]["cumple"]:
        return NO_CUMPLE.format(f"{prueba['rangos']['juntos']['en80']:g}".replace(".", ","))
    if not prueba["firma"]:
        return prueba.get("rechazo", SIN_FIRMA)
    se_pasa = veces > prueba["freno"] and not es_ancha(prueba, veces)
    return prueba["sinFirma"].get(alimento) or (SE_MUEVE.format(cambio) if se_pasa else "")


def firma_de(prueba: dict, alimento: str, cambio: float, veces: float) -> dict:
    """Con qué regla va ese alimento, cuánto acertó y si se puede publicar."""
    if motivo := _motivo(prueba, alimento, cambio, veces):
        return {"modelo": prueba["modelo"], "acierto": prueba["acierto"][alimento], "publicable": False, "motivo": motivo}
    if es_ancha(prueba, veces):
        ancha = prueba["ancha"]
        return {"modelo": ancha["modelo"], "acierto": nota_ancha(prueba), "publicable": True, "firma": ancha["firma"], "rangos": ancha["dibuja"], "rangoAncho": True}
    return {"modelo": prueba["modelo"], "acierto": prueba["acierto"][alimento], "publicable": True, "firma": prueba["firma"], "rangos": prueba["dibuja"]}


def _uno(grupo: str, k: int, alimento: str, c: banco.Corrida, base: float, prueba: dict) -> dict:
    origen, (cambio, veces) = c.origenes[-1], lo_que_se_mueve(c, c.modelos.index(prueba["modelo"]))
    va, (nodo, decimales) = firma_de(prueba, alimento, cambio[k], veces[k]), NODO[grupo]
    q = c.cuantiles[c.modelos.index(va["modelo"]), -1, k]
    semanas = [_semana(origen, h, q[n], base, decimales) for n, h in enumerate(pregunta(grupo).horizontes)]
    if grupo == "precio-mayor":
        semanas = [{**s, "pasa": pasa(q[n], base)} for n, s in enumerate(semanas)]
        va["movido"] = movido(prueba, veces[k])
    return {"nodo": f"{nodo}-{alimento}", "corte": (origen - timedelta(days=1)).isoformat(), "clase": prueba["clase"], "semanas": semanas, **va}


def al_dia(vista: Vista, p: Pregunta) -> None:
    """Un pronóstico que parte de un precio de hace dos semanas no es de esta semana, aunque salga."""
    for serie, lugar in p.objetivos:
        if (sabido := vista.ultimo_dia(serie, lugar)) < vista.origen - timedelta(weeks=1):
            raise DatosNoSirven(f"lo último que se sabe de {serie} es del {sabido}: la fuente viene atrasada")


def corridas(t: Tabla, grupo: str, origen: date, nombres: Sequence[str], procesos: int = 1) -> banco.Corrida:
    """Esas reglas en los lunes de antes y en el de hoy: los últimos dicen cuánto se mueve cada alimento y, si un rango se corrige solo, los de siempre dan su ancho."""
    al_dia(t.vista(origen), pregunta(grupo))
    rival, corrige = banco.RIVAL[grupo], any(n.endswith(banco.CORRIGE) for n in nombres)
    sueltos = list(dict.fromkeys([rival, *(n.removesuffix(banco.CORRIGE) for n in nombres)]))
    desde = banco.PREVIO if corrige else origen - CAMBIOS * timedelta(weeks=1)
    c = banco.repite(t, {n: MODELOS[n] for n in sueltos}, banco.origenes(desde, origen), pregunta(grupo), procesos)
    if hoy := [f for f in c.fallas if f.origen == origen]:
        raise DatosNoSirven(f"{grupo}, {origen}: {hoy[0].motivo}")
    c = banco.suple(c, rival)
    return banco.une(c, que_corrige(c, t)) if corrige else c


def reglas_de(prueba: dict) -> list[str]:
    return [prueba["modelo"], *([prueba["ancha"]["modelo"]] if prueba.get("ancha") else [])]


def arma(t: Tabla, grupo: str, c: banco.Corrida, prueba: dict) -> list[dict]:
    vista = t.vista(c.origenes[-1])
    return [_uno(grupo, k, a, c, partida(vista, *c.pregunta.objetivos[k])[1], prueba) for k, a in enumerate(ALIMENTOS)]


def pronostica(t: Tabla, grupo: str, origen: date, prueba: dict, procesos: int = 1) -> list[dict]:
    return arma(t, grupo, corridas(t, grupo, origen, reglas_de(prueba), procesos), prueba)


def prueba_de(grupo: str, origen: date) -> dict:
    """La regla elegida en ese grupo, con lo que respondió la validación."""
    acierto, firmas = (json.loads(f.read_text(encoding="utf-8")) for f in (ACIERTO, FIRMA))
    return con_firma(acierto[grupo], firmas.get(grupo), origen)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    carpeta, salida, origen = Path(argv[0]), Path(argv[1]), date.fromisoformat(argv[2])
    try:
        listos = [x for g in ARCHIVOS for x in pronostica(tabla(carpeta, g, Uso.PUBLICAR), g, origen, prueba_de(g, origen), procesos=4)]
    except DatosNoSirven as exc:
        print(f"::error::No hay pronóstico de esta semana. {exc}")
        return 1
    salida.write_text(json.dumps({"pronosticos": listos}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(listos)} pronósticos con lo sabido antes del {origen}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
