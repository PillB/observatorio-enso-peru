"""Lo que se midió, en la forma que pide la pantalla: ``resultados/partes/efectos.json``.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_entrega DATOS SORTEOS SALIDA.json [FIRMAS.json]

``SORTEOS`` guarda los repartos al azar de cada hipótesis (``alzas.npz``…). El que falta se calcula, tarda minutos, y se queda ahí: así una corrección en una
frase no obliga a repetirlos. Aquí no se decide nada: la cifra, las pruebas y la palabra vienen de ``efectos.examina`` y ``efectos.palabra``. La palabra
``efecto`` la trae ``FIRMAS``, que escribe quien valida, y solo vale para la cifra que firmó.
"""

from __future__ import annotations

import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Mapping, NamedTuple, Optional, Sequence

import numpy as np

from . import efectos_cortes as cortes
from . import efectos_enlaces as precios
from . import efectos_lluvia as campo
from . import efectos_ruta as ruta
from .efectos import Encargo, Episodio, Hallazgo, Rango, examina, holm, palabra
from .efectos_azar import Azar, prepara, sortea
from .efectos_lp import tramos
from .pronostico_panel import lunes_de, semana_de

NOMBRES = {"papa": "papa", "cebolla": "cebolla", "limon": "limón", "tomate": "tomate", "zanahoria": "zanahoria"}
#: Las hipótesis principales del diseño. Las que aún no se estiman también cuentan en la corrección.
HIPOTESIS = 8
#: Qué parte del cambio tiene que haber pasado para decir que ya pasó.
CASI_TODO = 0.8
DOCUMENTO = "docs/tablero/cadenas/efectos-resultados.md"
#: Cuánto puede apartarse lo que sale hoy de lo que se firmó.
IGUAL = 0.05


class Pregunta(NamedTuple):
    """Una hipótesis: cómo se sortea, cómo se encarga y con qué nombre sale su cifra principal."""

    sortea: Callable[[Path], Azar]
    encarga: Callable[[Path, Azar], Encargo]
    medida: str


def _sortea_ruta(datos: Path) -> Azar:
    p = ruta.panel(datos)[0]
    return sortea(prepara(p, tramos(p)), ruta.causas(datos, 1, precios.SORTEOS))


def _sortea_cortes(datos: Path) -> Azar:
    p = cortes.panel_cortes(datos)[0]
    return sortea(prepara(p, tramos(p)), cortes.causas(datos, 1, precios.SORTEOS))


def _precio(bajas: bool) -> Pregunta:
    return Pregunta(lambda d: precios.sortea_precios(d, bajas, None, 1, precios.SORTEOS), lambda d, z: precios.encargo_precios(d, bajas, z), "3")


def _lima(que: str) -> Pregunta:
    return Pregunta(lambda d: campo.sortea_lluvia(d, que, 1, precios.SORTEOS), lambda d, z: campo.encargo_lima(d, que, z), campo.NOMBRE)


PREGUNTAS = {"alzas": _precio(False), "bajas": _precio(True), "toneladas": _lima("toneladas"), "precio": _lima("precio"),
             "ruta": Pregunta(_sortea_ruta, ruta.encargo_ruta, campo.NOMBRE)}


def azar(datos: Path, sorteos: Path, cual: str) -> Azar:
    guardado = sorteos / f"{cual}.npz"
    if not guardado.exists():
        z = PREGUNTAS[cual].sortea(datos)
        np.savez_compressed(guardado, medidas=np.array(z.medidas), valor=z.valor, error=z.error)
    with np.load(guardado) as x:
        return Azar(tuple(x["medidas"].tolist()), x["valor"], x["error"])


def mide_una(datos: Path, sorteos: Path, cual: str) -> tuple[Encargo, Hallazgo]:
    e = PREGUNTAS[cual].encarga(datos, azar(datos, sorteos, cual))
    return e, examina(e, PREGUNTAS[cual].medida)


# --- De la cuenta a la pantalla --------------------------------------------------------------------------------------------

def dia(semana: int, ultimo: bool = False) -> str:
    return (lunes_de(semana) + timedelta(days=6 * ultimo)).isoformat()


def rangos(r: Rango, decimales: int, lee: Callable[[float], float] = float) -> dict:
    return {k: round(lee(v), decimales) + 0.0 for k, v in r._asdict().items()}


def en_por_ciento(logaritmo: float) -> float:
    return 100 * (math.exp(logaritmo / 100) - 1)


def curva(h: Hallazgo, decimales: int, lee: Callable[[float], float] = float) -> list[dict]:
    """Desde la semana de la causa. Cada punto es lo que va a esa semana, no lo que suma."""
    return [{"semana": s, **rangos(r, decimales, lee)} for s, r in sorted(h.curva.items()) if s >= 0]


def demora(h: Hallazgo) -> int:
    """Días hasta la primera semana en que ya se ve casi todo."""
    return 7 * next((s for s, r in sorted(h.curva.items()) if s >= 0 and r.valor * h.cifra.valor > 0 and abs(r.valor) >= CASI_TODO * abs(h.cifra.valor)), 0)


def pruebas(h: Hallazgo) -> list[dict]:
    return [x._asdict() for x in h.pruebas]


def episodios(cuales: Sequence[Episodio], primera: int, nombres: Sequence[str]) -> list[dict]:
    return [{"desde": dia(primera + x.desde), "hasta": dia(primera + x.hasta, True), "que": [nombres[u] for u in x.unidades]} for x in cuales]


class Dicho(NamedTuple):
    """Hasta dónde se puede decir una hipótesis con lo de aquí, antes de 2026 y de la firma."""

    evidencia: str
    candidato: bool
    corregido: bool


def evidencia(hallados: Mapping[str, tuple[Encargo, Hallazgo]]) -> dict[str, Dicho]:
    pasan = holm({k: h.p_azar for k, (_, h) in hallados.items()}, HIPOTESIS)
    return {k: Dicho(*palabra(h, e.signo, pasan[k]), pasan[k]) for k, (e, h) in hallados.items()}


def con_firma(medido: dict, dicho: Dicho, firma: Optional[dict]) -> dict:
    """Le suma lo que dijo 2026 y la firma. Una firma de ``efecto`` sobre algo que aquí no pasó sus pruebas, o sobre otra cifra, es un error: no se publica."""
    sale = {**medido, "pruebas": [*medido["pruebas"], {"id": "E9", "que": f"corregido por {HIPOTESIS} hipótesis", "pasa": dicho.corregido}]}
    if firma is None:
        return sale
    firmada = firma.get("sin2026", firma["cifra"])["valor"]
    if abs(medido["efecto"]["valor"] - firmada) > IGUAL or (firma["evidencia"] == "efecto" and not dicho.candidato):
        raise ValueError(f"se firmó «{firma['evidencia']}» para {firmada} y aquí sale {medido['efecto']['valor']} ({dicho.evidencia}): hay que pedir la firma otra vez")
    en_2026 = firma["prueba2026"]
    sale["pruebas"].append({"id": "E8", "que": f"en 2026 salió {en_2026['valor']}: {en_2026['responde']}", "pasa": {"pasa": True, "falla": False}.get(en_2026["responde"])})
    return {**sale, "evidencia": firma["evidencia"], "firma": firma["firma"], "efecto": {**medido["efecto"], **{k: v for k, v in firma["cifra"].items() if k in (*Rango._fields, "anios")}},
            **({"vence": firma["vence"]} if "vence" in firma else {})}


# --- Del precio al por mayor al puesto -------------------------------------------------------------------------------------

#: Lo que se midió es el promedio de los cinco: la cebolla pasa cerca de la mitad y el limón, más que todo. Una cifra por alimento no está probada.
DE, A = "precio-cinco", "consumo-cinco"
IGUALES = "No se ve que las alzas pasen más que las bajas, ni al revés"
#: Cada lado: qué hace el mayorista y qué se puede decir según hasta dónde se probó.
LADOS = {
    "alzas": ("alza", "sube", {"asociacion": "En el promedio de cinco alimentos, un alza de S/ 1 al por mayor suele ir con una de cerca de S/ {} en el puesto en tres semanas, casi toda en la primera",
                               "efecto": "En el promedio de cinco alimentos, cuando el precio al por mayor sube S/ 1, el del puesto sube cerca de S/ {} en tres semanas, casi todo en la primera"}),
    "bajas": ("baja", "baja", {"asociacion": "En el promedio de cinco alimentos, una caída de S/ 1 al por mayor suele ir con una de cerca de S/ {} en el puesto en tres semanas, casi toda en la primera",
                               "efecto": "En el promedio de cinco alimentos, cuando el precio al por mayor baja S/ 1, el del puesto baja cerca de S/ {} en tres semanas, casi todo en la primera"}),
}


def saltos(datos: Path, lado: str) -> list[dict]:
    """Los de cada alimento, uno detrás de otro por fecha."""
    primera, nombres = precios.muestra().primera, list(NOMBRES.values())
    salen = [x for suyos in precios.saltos(datos, lado == "bajas").values() for x in episodios(suyos, primera, nombres)]
    return sorted(salen, key=lambda x: (x["desde"], x["que"]))


def _pasa_al_puesto(datos: Path, lado: str, hallados: Mapping, dice: Mapping[str, Dicho], firmas: Mapping) -> dict:
    (_, h), (sentido, va, frases) = hallados[lado], LADOS[lado]
    sale = con_firma({"id": f"{DE}>{A}:{sentido}", "de": DE, "a": A, "sentido": sentido, "signo": 1, "evidencia": dice[lado].evidencia,
                      "efecto": {**rangos(h.cifra, 2), "por": f"cada sol por kilo que {va} el precio al por mayor en una semana", "unidad": f"soles por kilo que {va} el puesto"},
                      "episodios": h.episodios, "casos": saltos(datos, lado), "rezago": {"dias": demora(h)}, "curva": curva(h, 2), "pruebas": pruebas(h),
                      "juntos": list(NOMBRES), "documento": DOCUMENTO}, dice[lado], firmas.get(f"mayorista-a-puesto.{lado}"))
    dicha = f"{sale['efecto']['valor']:.1f}".replace(".", ",").removesuffix(",0")
    return {**sale, "frase": f"{frases[sale['evidencia']].format(dicha)}. {IGUALES}"}


# --- De la lluvia a Lima ---------------------------------------------------------------------------------------------------

#: A qué nodo va, cómo se dice, cómo se dice lo más grande que podría ser y cómo se lee la cifra. El precio se estima en logaritmos.
LLEGADAS = {"toneladas": ("abasto", "lo que llega de {} a Lima", "llegaría, como mucho, {} % menos", "% de una semana normal", float),
            "precio": ("precio", "el precio al por mayor de {}", "costaría, como mucho, {} % más", "% del precio", en_por_ciento)}


def _hoy(datos: Path, alimento: str, semana: date, maximo: float) -> dict:
    x = campo.expuesto_en(datos, alimento, semana)
    return {"parte": round(100 * x.parte, 1), "provincias": list(x.lugares), "desde": semana.isoformat(), "hasta": (semana + timedelta(days=6)).isoformat(), "fuente": "NASA, satélite IMERG",
            "aviso": "En diciembre de 2026 el satélite no vio buena parte de la lluvia fuerte que midieron los pluviómetros: puede ser más",
            "masVisto": round(100 * maximo, 1), "nuncaVisto": x.parte > maximo}


def _peor(r: Rango, signo: int, lee: Callable[[float], float]) -> int:
    """Lo más que todavía podría ser en el sentido que se esperaba, redondeado hacia afuera."""
    return math.ceil(abs(lee(r.ls95 if signo > 0 else r.li95)))


def _lluvia(alimento: str, que: str, hallados: Mapping, dice: Mapping[str, Dicho], hoy: Mapping) -> dict:
    grupo, nombre, seria, unidad, lee = LLEGADAS[que]
    (e, h), (_, camino) = hallados[que], hallados["ruta"]
    a, peor, n = f"{grupo}-{alimento}", _peor(h.cifra, e.signo, lee), NOMBRES[alimento]
    if hoy[alimento]["masVisto"] < 100 * campo.EXPUESTO:
        return {"id": f"lluvia>{a}", "de": "lluvia", "a": a, "signo": e.signo, "evidencia": "sin-dato", "hoy": hoy[alimento], "documento": DOCUMENTO,
                "motivo": f"No se puede medir: el {n} llega de valles donde casi nunca cae lluvia dañina"}
    primera = precios.muestra().primera
    tambien = {"tambien": [{"que": "Lluvia dañina en el camino y no en el campo", "evidencia": dice["ruta"].evidencia, "episodios": camino.episodios,
                            "efecto": {**rangos(camino.cifra, 1), "por": "una semana de lluvia dañina en alguna provincia del camino", "unidad": "% de lo que suele mandar ese origen"}}]}
    return {
        "id": f"lluvia>{a}", "de": "lluvia", "a": a, "signo": e.signo, "evidencia": dice[que].evidencia,
        "frase": f"No se ve que una semana de lluvia dañina en los campos mueva {nombre.format(n)}. Si lo hiciera, con todos sus campos bajo esa lluvia {seria.format(peor)}. Se midió con cinco alimentos juntos",
        "efecto": {**rangos(h.cifra, 1, lee), "por": "una semana de lluvia dañina en todos sus campos", "unidad": unidad}, "episodios": h.episodios,
        "casos": episodios(e.episodios, primera, list(NOMBRES.values())), "rezago": {"dias": 0}, "curva": curva(h, 1, lee), "pruebas": pruebas(h),
        "comoMucho": peor, "hoy": hoy[alimento], "juntos": list(NOMBRES), "documento": DOCUMENTO, **(tambien if que == "toneladas" else {})}


def arma(datos: Path, hallados: Mapping[str, tuple[Encargo, Hallazgo]], semana: date, firmas: Optional[Mapping] = None) -> dict:
    dice, causa = evidencia(hallados), hallados["toneladas"][0].panel.causa[precios.muestra().calendario.anio >= campo.PRIMER_ANIO_E2, :, 0]
    hoy = {a: _hoy(datos, a, semana, float(causa[:, j].max())) for j, a in enumerate(NOMBRES)}
    return {"enlaces": [*(_pasa_al_puesto(datos, x, hallados, dice, firmas or {}) for x in LADOS), *(_lluvia(a, q, hallados, dice, hoy) for q in LLEGADAS for a in NOMBRES)]}


def ultima_lluvia(datos: Path, ayer: Optional[date] = None) -> date:
    """El lunes de la última semana que trae el satélite."""
    claves = [("lluvia.total.imerg", campo.provincias(datos, "papa", campo.SIRVEN)[0])]
    v = precios.lee_solo(datos / "clima-lluvia-imerg.csv.gz", claves, ayer or lunes_de(semana_de(date.today())))
    return lunes_de(v.primera + int(np.flatnonzero(np.isfinite(v.de(*claves[0])))[-1]))


def main(argv: Sequence[str]) -> int:
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    datos, sorteos, salida, *firmas = (Path(x) for x in argv)
    with ProcessPoolExecutor(min(len(PREGUNTAS), os.cpu_count() or 1)) as ex:
        hallados = dict(zip(PREGUNTAS, ex.map(mide_una, [datos] * len(PREGUNTAS), [sorteos] * len(PREGUNTAS), PREGUNTAS)))
    for k, (_, h) in hallados.items():
        print(k, {a: round(b, 2) for a, b in h.cifra._asdict().items()}, f"{h.episodios} episodios")
    doc = arma(datos, hallados, ultima_lluvia(datos), json.loads(firmas[0].read_text(encoding="utf-8")) if firmas else None)
    salida.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(doc['enlaces'])} vínculos en {salida}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
