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
from typing import Optional

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_salto as salto
from .pronostico_cuestiones import CUESTIONES, corridas, tabla
from .pronostico_fase import subiendo
from .pronostico_firma import FIRMA, con_firma, es_ancha, movido, nota_ancha
from .pronostico_notas import CON_NOTA, NIVELES
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, lunes_de
from .pronostico_rango import lo_que_se_mueve

#: Cómo se llama cada grupo en la pantalla, y con cuántos decimales va.
NODO = {"precio-mayor": ("precio", 2), "ingreso": ("abasto", 0), "precio-consumidor": ("consumo", 2)}
ACIERTO = Path(__file__).with_name("pronostico_acierto.json")
#: Los cortes de subida que usa el tablero de alimentos, en %.
CORTES = (5, 10)
SIN_FIRMA = "todavía no lo revisa quien valida"
NO_CUMPLE = "no cumplió los rangos pedidos: el de 80 % contuvo {} de cada 100 en la prueba"
SE_MUEVE = "su precio cambió {:.0f} % por semana en el último mes, más de lo que se ha podido probar"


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
    se_pasa = prueba["freno"] is not None and veces > prueba["freno"] and not es_ancha(prueba, veces)
    return prueba["sinFirma"].get(alimento) or (SE_MUEVE.format(cambio) if se_pasa else "")


def firma_de(prueba: dict, alimento: str, cambio: float, veces: float) -> dict:
    """Con qué regla va ese alimento, cuánto acertó y si se puede publicar."""
    if motivo := _motivo(prueba, alimento, cambio, veces):
        return {"modelo": prueba["modelo"], "acierto": prueba["acierto"][alimento], "publicable": False, "motivo": motivo}
    if es_ancha(prueba, veces):
        ancha = prueba["ancha"]
        return {"modelo": ancha["modelo"], "acierto": nota_ancha(prueba), "publicable": True, "firma": ancha["firma"], "rangos": ancha["dibuja"], "rangoAncho": True}
    return {"modelo": prueba["modelo"], "acierto": prueba["acierto"][alimento], "publicable": True, "firma": prueba["firma"], "rangos": prueba["dibuja"]}


def _sin_salto(va: dict, cuanto: float) -> dict:
    """Lo que se podía publicar, si su precio no saltó en los últimos días. Lo que ya callaba sigue con su motivo."""
    va = {**va, **salto.redondo(cuanto)}
    if not (va["publicable"] and (motivo := salto.motivo(cuanto, va["modelo"]))):
        return va
    return {**{k: v for k, v in va.items() if k not in ("firma", "rangos", "rangoAncho")}, "publicable": False, "motivo": motivo}


def que_frena(modelo: str) -> str:
    """Con el rango de qué regla se mide si un alimento se mueve demasiado. Uno que ya se ensanchó por el salto haría parecer tranquilo al que saltó: se mide con el de siempre."""
    return modelo.removesuffix(banco.SALTO) + banco.CORRIGE if modelo.endswith(banco.SALTO) else modelo


def _uno(grupo: str, k: int, c: banco.Corrida, vista: Vista, prueba: dict) -> dict:
    origen, objetivo = c.origenes[-1], c.pregunta.objetivos[k]
    alimento, base = objetivo[0].split(".")[1], partida(vista, *objetivo)[1]
    cambio, veces = lo_que_se_mueve(c, c.modelos.index(que_frena(prueba["modelo"])), c.modelos.index(CUESTIONES[grupo].rival))
    va, (nodo, decimales) = firma_de(prueba, alimento, cambio[k], veces[k]), NODO[grupo]
    q = c.cuantiles[c.modelos.index(va["modelo"]), -1, k]
    semanas = [_semana(origen, h, q[n], base, decimales) for n, h in enumerate(c.pregunta.horizontes)]
    if grupo.startswith("precio"):
        semanas = [{**s, "pasa": pasa(q[n], base)} for n, s in enumerate(semanas)]
        va = _sin_salto({**va, "movido": movido(prueba, veces[k])}, salto.salto(vista, *objetivo))
        va |= {"acierto": {**va["acierto"], **subiendo(grupo, va["modelo"], vista, *objetivo)}} if va["publicable"] else {}
    return {"nodo": f"{nodo}-{alimento}", "corte": (origen - timedelta(days=1)).isoformat(), "clase": prueba["clase"], "semanas": semanas, **va}


def la_corre_la_ronda(grupo: str, modelo: str) -> bool:
    """Un modelo que pide una biblioteca grande no se corre aquí: dice lo suyo en otro sello, y de ahí sale a la pantalla (``pronostico_abasto.py``)."""
    suelto = modelo.removesuffix(banco.CORRIGE).removesuffix(banco.PROPIO).removesuffix(banco.SALTO)
    return suelto in CUESTIONES[grupo].modelos or suelto in CUESTIONES[grupo].medias


def reglas_de(prueba: dict) -> list[str]:
    return [prueba["modelo"], *([prueba["ancha"]["modelo"]] if prueba.get("ancha") else [])]


def arma(t: Tabla, grupo: str, c: banco.Corrida, prueba: dict) -> list[dict]:
    vista = t.vista(c.origenes[-1])
    return [_uno(grupo, k, c, vista, prueba) for k in range(len(c.pregunta.objetivos))]


def pronostica(t: Tabla, grupo: str, origen: date, prueba: dict, procesos: int = 1) -> list[dict]:
    return arma(t, grupo, corridas(t, grupo, origen, reglas_de(prueba), procesos), prueba)


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def firmas_de(ruta: Optional[Path], origen: date) -> dict[str, dict]:
    """Por pregunta, la firma que se renovó sola (``firma_viva.py``); de la que no esté en ``ruta``, la primera, que viene con el código y vence sola. Si el archivo está
    y no se puede leer, se niega: usar la del código podría publicar lo que ya se retiró."""
    primeras = _json(FIRMA)
    if ruta is None or not ruta.exists():
        return primeras
    try:
        firmas = {**primeras, **_json(ruta)}
        for grupo in NODO:
            prueba_de(grupo, origen, firmas)
    except (ValueError, LookupError, TypeError, AttributeError) as exc:
        raise DatosNoSirven(f"{ruta.name} no se puede leer. {type(exc).__name__}: {exc}") from exc
    return firmas


def prueba_de(grupo: str, origen: date, firmas: Optional[dict[str, dict]] = None) -> dict:
    """La regla elegida en ese grupo, con lo que respondió la validación. Sin ``firmas``, las primeras."""
    return con_firma(_json(ACIERTO)[grupo], (_json(FIRMA) if firmas is None else firmas).get(grupo), origen)


def _su_examen(firma: Optional[dict], prueba: dict) -> Optional[dict]:
    return firma.get("examen") if firma and prueba["firma"] and prueba["clase"] == "modelo" else None


def examenes(origen: date, firmas: Optional[dict[str, dict]] = None) -> dict[str, Optional[dict]]:
    """Por pregunta, el examen del modelo que se publica, como lo escribió la validación; ``None`` si la responde una regla simple, que no dice ganarle a nadie."""
    firmas = _json(FIRMA) if firmas is None else firmas
    return {grupo: _su_examen(firmas.get(g), prueba_de(g, origen, firmas)) for g, (grupo, _) in NODO.items()}


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    carpeta, salida, origen = Path(argv[0]), Path(argv[1]), date.fromisoformat(argv[2])
    try:
        pruebas = {g: p for g in NODO if la_corre_la_ronda(g, (p := prueba_de(g, origen))["modelo"])}
        listos = [x for g, p in pruebas.items() for x in pronostica(tabla(carpeta, g, Uso.PUBLICAR), g, origen, p, procesos=4)]
    except DatosNoSirven as exc:
        print(f"::error::No hay pronóstico de esta semana. {exc}")
        return 1
    salida.write_text(json.dumps({"pronosticos": listos, "examen": examenes(origen)}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(listos)} pronósticos con lo sabido antes del {origen}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
