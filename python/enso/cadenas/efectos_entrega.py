"""Vuelve a medir todos los vínculos con los datos de hoy y las pruebas de la primera vez, y deja ``resultados/partes/efectos.json``.

Uso, desde ``python/``::

    python -m enso.cadenas.efectos_entrega DATOS REPARTOS SALIDA.json FIRMAS.json

Deja también ``DATOS/lluvia-que-hace-dano.json``, lo que ``efectos_hoy.py`` necesita para decir cada día cuánto está bajo lluvia dañina.
``REPARTOS`` guarda la prueba de azar de cada pregunta (``efectos_sorteos.py``). Si los datos no cambiaron, todo tarda un par de minutos; si cambiaron, unos quince.

Aquí no se decide nada: la cifra, las pruebas y la palabra vienen de ``efectos.examina`` y ``efectos.palabra``, y la palabra ``efecto``, de ``FIRMAS``, que escribe quien
valida. Un vínculo baja solo: si deja de pasar una prueba, si su firma venció o si la cifra salió de lo que se firmó. **Ninguno sube solo:** si ``SALIDA.json`` ya existe,
lo que hoy dé más que lo publicado se queda sin cifra, con su motivo, hasta que alguien lo revise.
"""

from __future__ import annotations

import json
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from typing import Callable, Mapping, NamedTuple, Optional, Sequence


from . import efectos_enlaces as precios
from . import efectos_lluvia as campo
from . import efectos_lluvia_larga as larga
from .efectos import HIPOTESIS, Encargo, Episodio, Hallazgo, Rango, holm, palabra
from .efectos_hoy import FIJO, hoy_de_la_lluvia, que_hace_dano
from .efectos_sorteos import PREGUNTAS, azar, hasta, mide
from .pronostico_panel import lunes_de

NOMBRES = {"papa": "papa", "cebolla": "cebolla", "limon": "limón", "tomate": "tomate", "zanahoria": "zanahoria"}
#: Qué parte del cambio tiene que haber pasado para decir que ya pasó.
CASI_TODO = 0.8
DOCUMENTO = "docs/tablero/cadenas/efectos-resultados.md"
#: De menos a más. Una palabra baja sola y nunca sube sola.
PALABRAS = ("sin-dato", "no-se-ve", "asociacion", "efecto")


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


def por_que_no_vale(firma: dict, medido: dict, dicho: Dicho, hoy: date) -> str:
    """Vacío si la firma de un ``efecto`` sigue valiendo: pasa todas sus pruebas y la cifra de hoy cae dentro del rango de 95 % que se firmó. Lo fijó quien valida: un trimestre
    más mueve la cifra 0,035 por azar, y con un margen angosto perdería la palabra sin que nada esté mal."""
    valor, en = medido["efecto"]["valor"], firma["cifra"]
    motivos = {"ya no pasa todas sus pruebas": not dicho.candidato, f"su firma venció el {firma['vence']}": hoy.isoformat() > firma["vence"],
               f"hoy sale {valor}, fuera de lo que se firmó ({en['li95']} a {en['ls95']})": not en["li95"] <= valor <= en["ls95"],
               "2026 lo desmintió": firma["prueba2026"]["responde"] == "falla"}
    return next((m for m, pasa in motivos.items() if pasa), "")


def con_firma(medido: dict, dicho: Dicho, firma: Optional[dict], hoy: date) -> dict:
    """Le suma lo que dijo 2026 y, si sigue valiendo, la firma. Si ya no vale, se queda con la palabra de sus propias pruebas y dice por qué bajó."""
    sale = {**medido, "pruebas": [*medido["pruebas"], {"id": "E9", "que": f"corregido por {HIPOTESIS} hipótesis", "pasa": dicho.corregido}]}
    if firma is None:
        return sale
    en_2026 = firma["prueba2026"]
    sale["pruebas"].append({"id": "E8", "que": f"en 2026 salió {en_2026['valor']}: {en_2026['responde']}", "pasa": {"pasa": True, "falla": False}.get(en_2026["responde"])})
    if firma["evidencia"] != "efecto":
        return sale
    if motivo := por_que_no_vale(firma, medido, dicho, hoy):
        return {**sale, "bajo": motivo}
    return {**sale, "evidencia": "efecto", "firma": firma["firma"], "vence": firma["vence"]}


def nunca_sube(nuevo: dict, antes: Optional[str]) -> dict:
    """``antes``: la palabra publicada. Un ``efecto`` sí puede aparecer, porque trae la firma de alguien; lo demás espera a que lo revisen. Una vez revisado, se quita
    el vínculo de la salida anterior y se vuelve a correr."""
    palabra_nueva = nuevo["evidencia"]
    sube = antes is not None and palabra_nueva != "efecto" and PALABRAS.index(palabra_nueva) > PALABRAS.index(antes)
    if not sube and (palabra_nueva == "sin-dato" or nuevo["frase"]):
        return nuevo
    return {**{k: nuevo[k] for k in ("id", "de", "a", "sentido", "signo", "documento") if k in nuevo}, "evidencia": "sin-dato",
            "motivo": f"Salió «{palabra_nueva}» y antes era «{antes or 'nada'}»: ninguna palabra sube sola y todavía nadie lo revisó"}


# --- Del precio al por mayor al puesto -------------------------------------------------------------------------------------

#: Lo que se midió es el promedio de los cinco: la cebolla pasa cerca de la mitad y el limón, más que todo. Una cifra por alimento no está probada.
DE, A = "precio-cinco", "consumo-cinco"
IGUALES = "No se ve que las alzas pasen más que las bajas, ni al revés"
#: Si algún día deja de verse.
YA_NO = "En el promedio de cinco alimentos, con los datos de hoy no se ve que el puesto siga a las {} del precio al por mayor"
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
    salen = [x for suyos in precios.saltos(datos, lado == "bajas", hasta(datos, lado)).values() for x in episodios(suyos, primera, nombres)]
    return sorted(salen, key=lambda x: (x["desde"], x["que"]))


def _pasa_al_puesto(datos: Path, lado: str, hallados: Mapping, dice: Mapping[str, Dicho], firmas: Mapping, hoy: date) -> dict:
    (_, h), (sentido, va, frases) = hallados[lado], LADOS[lado]
    sale = con_firma({"id": f"{DE}>{A}:{sentido}", "de": DE, "a": A, "sentido": sentido, "signo": 1, "evidencia": dice[lado].evidencia,
                      "efecto": {**rangos(h.cifra, 2), "por": f"cada sol por kilo que {va} el precio al por mayor en una semana", "unidad": f"soles por kilo que {va} el puesto"},
                      "episodios": h.episodios, "casos": saltos(datos, lado), "rezago": {"dias": demora(h)}, "curva": curva(h, 2), "pruebas": pruebas(h),
                      "juntos": list(NOMBRES), "documento": DOCUMENTO}, dice[lado], firmas.get(f"mayorista-a-puesto.{lado}"), hoy)
    dicha = f"{sale['efecto']['valor']:.1f}".replace(".", ",").removesuffix(",0")
    return {**sale, "frase": f"{frases[sale['evidencia']].format(dicha)}. {IGUALES}" if sale["evidencia"] in frases else YA_NO.format(lado)}


# --- De la lluvia a Lima ---------------------------------------------------------------------------------------------------

#: A qué nodo va, cómo se dice, en qué sentido podría ir lo que no se ve, cómo se lee la cifra y desde qué semana se cuentan sus episodios. El precio se estima en logaritmos.
LLEGADAS = {"toneladas": ("abasto", "lo que llega de {} a Lima", "una caída", "% de una semana normal", float, larga.larga),
            "precio": ("precio", "el precio al por mayor de {} en Lima", "un alza", "% del precio", en_por_ciento, precios.muestra)}
#: Lo que la pantalla no muestra y quien revisa tiene que saber.
NOTA = ("«No se ve» no quiere decir «no hay»: las dos fuentes de lluvia coinciden poco en qué semana llovió fuerte, y el efecto verdadero podría ser bastante mayor. Por eso no se dice hasta "
        "cuánto. Se midió con cinco alimentos juntos")
NOTA_VIAS = ("«No se ve» no quiere decir «no hay»: nadie anota cuánto duró cada corte, y faltan las vías concesionadas antes de 2023. Con bloqueos de dos días o más sí hay una caída, "
             "pero se apoya casi solo en el tomate de Arequipa. Se midió con cinco alimentos juntos")


def _peor(r: Rango, signo: int, lee: Callable[[float], float]) -> int:
    """Lo más que todavía podría ser en el sentido que se esperaba, redondeado hacia afuera desde la cifra con un decimal, que es la que se publica."""
    return math.ceil(round(abs(lee(r.ls95 if signo > 0 else r.li95)), 1))


def _no_se_ve(que: str, sentido: str, peor: int, evidencia_: str) -> str:
    """Si algún día se viera, su frase la escribe quien lo revise: aquí sale vacía y no se publica."""
    return f"No se ve que {que}. Si hay {sentido}, lo más probable es que sea de menos de {peor} %" if evidencia_ == "no-se-ve" else ""


def _no_se_nota(que: str, sentido: str, evidencia_: str) -> str:
    """Como ``_no_se_ve``, donde la causa se mide mal. Ahí el borde del rango no es «lo más que podría ser»: la cifra entera está empujada hacia cero (Validación)."""
    return f"No se ve que {que}. Puede haber {sentido} y no notarse" if evidencia_ == "no-se-ve" else ""


def _medido(de: str, a: str, e: Encargo, h: Hallazgo, dicho: Dicho, lee: Callable[[float], float]) -> dict:
    """Lo que llevan igual todos los que se midieron con los cinco alimentos juntos."""
    return {"id": f"{de}>{a}", "de": de, "a": a, "signo": e.signo, "evidencia": dicho.evidencia, "episodios": h.episodios, "rezago": {"dias": 0}, "curva": curva(h, 1, lee),
            "pruebas": pruebas(h), "comoMucho": _peor(h.cifra, e.signo, lee), "juntos": list(NOMBRES), "documento": DOCUMENTO}


def _lluvia(alimento: str, que: str, hallados: Mapping, dice: Mapping[str, Dicho], hoy: Mapping) -> dict:
    grupo, nombre, sentido, unidad, lee, desde = LLEGADAS[que]
    (e, h), (_, camino), a, n = hallados[que], hallados["ruta"], f"{grupo}-{alimento}", NOMBRES[alimento]
    if hoy["masVisto"] < 100 * campo.EXPUESTO:
        return {"id": f"lluvia>{a}", "de": "lluvia", "a": a, "signo": e.signo, "evidencia": "sin-dato", "hoy": hoy, "documento": DOCUMENTO,
                "motivo": f"No se puede medir: el {n} llega de valles donde casi nunca cae lluvia dañina"}
    sale = _medido("lluvia", a, e, h, dice[que], lee)
    tambien = {"tambien": [{"que": "Lluvia dañina en el camino y no en el campo", "evidencia": dice["ruta"].evidencia, "episodios": camino.episodios,
                            "efecto": {**rangos(camino.cifra, 1), "por": "una semana de lluvia dañina en alguna provincia del camino", "unidad": "% de lo que suele mandar ese origen"}}]}
    sale.pop("comoMucho")
    return {**sale, "frase": _no_se_nota(f"la lluvia dañina en los campos cambie {nombre.format(n)}, ni esa semana ni la siguiente", sentido, sale["evidencia"]),
            "efecto": {**rangos(h.cifra, 1, lee), "por": "una semana de lluvia dañina en todos sus campos", "unidad": unidad},
            "casos": episodios(e.episodios, desde().primera, list(NOMBRES.values())), "hoy": hoy, "nota": NOTA, **(tambien if que == "toneladas" else {})}


def _vias(alimento: str, e: Encargo, h: Hallazgo, dicho: Dicho) -> dict:
    """La cifra es del origen que queda detrás del corte, no de todo lo que llega a Lima: los demás orígenes siguen mandando."""
    sale = _medido("vias", f"abasto-{alimento}", e, h, dicho, float)
    return {**sale, "frase": _no_se_ve(f"un corte por protesta en el camino de un origen cambie lo que manda de {NOMBRES[alimento]} a Lima, ni esa semana ni la siguiente", "una caída",
                                       sale["comoMucho"], sale["evidencia"]),
            "efecto": {**rangos(h.cifra, 1), "por": "una semana en que empezó un corte total por protesta en su camino", "unidad": "% de lo que suele mandar ese origen"},
            "casos": episodios(e.episodios, precios.muestra().primera, e.nombres), "nota": NOTA_VIAS}


def arma(datos: Path, hallados: Mapping[str, tuple[Encargo, Hallazgo]], lluvia: Mapping[str, dict], firmas: Mapping, hoy: date) -> dict:
    """``lluvia``: lo de ``hoy_de_la_lluvia``. ``hoy``: contra qué día vence una firma."""
    dice = evidencia(hallados)
    return {"enlaces": [*(_pasa_al_puesto(datos, x, hallados, dice, firmas, hoy) for x in LADOS), *(_lluvia(a, q, hallados, dice, lluvia[a]) for q in LLEGADAS for a in NOMBRES),
                        *(_vias(a, *hallados["cortes"], dice["cortes"]) for a in NOMBRES)]}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    datos, guardados, salida, firmas = (Path(x) for x in argv)
    for cual in PREGUNTAS:  # una por una: cada prueba de azar ya ocupa todos los procesos
        azar(datos, guardados, cual)
    with ProcessPoolExecutor() as ex:
        hallados = dict(zip(PREGUNTAS, ex.map(partial(mide, datos, guardados), PREGUNTAS)))
    hoy = (datetime.now(timezone.utc) - timedelta(hours=5)).date()
    (datos / FIJO).write_text(json.dumps(que_hace_dano(datos), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    doc = arma(datos, hallados, hoy_de_la_lluvia(datos, hoy - timedelta(days=1)), json.loads(firmas.read_text(encoding="utf-8")), hoy)
    publicado = {e["id"]: e["evidencia"] for e in json.loads(salida.read_text(encoding="utf-8"))["enlaces"]} if salida.exists() else {}
    doc["enlaces"] = [nunca_sube(e, publicado.get(e["id"])) for e in doc["enlaces"]]
    for e in doc["enlaces"]:
        cifra, motivo = e.get("efecto", {}), e.get("bajo") or e.get("motivo", "")
        print(f"{e['id']}: {e['evidencia']} {cifra.get('valor', '')} ({cifra.get('li95', '')} a {cifra.get('ls95', '')}) {motivo}")
    salida.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
