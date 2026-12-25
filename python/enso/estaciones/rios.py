"""¿Con cuánta agua se desborda de verdad cada río, frente al umbral rojo que publica la autoridad?

    python -m enso.estaciones.rios --salida desbordes.json

El rojo es, en palabras del SENAMHI, el nivel en que espera que el río se desborde. Aquí se pone al lado de los desbordes
que ocurrieron, uno por uno, con su fecha, su lugar y sus dos fuentes: la del caudal y la del desborde.

Tres reglas que no se negocian:

1. **Solo hay dos respuestas: se desbordó, o no se sabe.** Al leerlas de nuevo, 19 crecidas que parecían sin desborde sí
   lo tuvieron, y ninguno de los tres «no se desbordó» que quedaban resistió la tercera lectura.
2. **Nunca se dice que el rojo se puede ignorar, ni que por debajo no hay peligro.** Si hubo desborde con menos agua que el
   rojo, eso va primero; y con todo desborde confirmado se dice que con menos agua también pudo haber otro.
3. **Solo cuenta el mismo tramo, y la primera agua.** El mismo tramo es hasta 50 km en línea recta, sin que entre otro río
   ni salga un canal grande. Lo demás se lista, pero no pone el número. Tampoco el desborde que llega después de una
   crecida mayor de la misma semana: la orilla ya estaba rota.

Los datos están en `data/rios/`: `estaciones.json`, `casos.json` y `historial.json` (este lo escribe `tools.backtest_rios`).
Método y límites: `docs/estaciones-y-rios.md`.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from .salida import anota, escribe

DATOS = Path(__file__).resolve().parents[3] / "data" / "rios"
FUENTE_CAUDAL = ("Llauca, H., Montesinos-Caceres, C., Gutierrez-Reynaga, M. y Lavado-Casimiro, W. (2026). CAMELS-PE: Catchment "
                 "Attributes and Meteorology for Large-sample Studies in Peru, v1.0.1. https://doi.org/10.5281/zenodo.21195425. "
                 "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.es. Aquí se pasó la lámina diaria a caudal y se "
                 "contaron las crecidas.")
VERSION = 1
DESBORDE = ("si", "sin_dato")
TRAMO = ("mismo", "arriba", "lejos")
ALCANCE = ("cultivos", "viviendas", "ciudad", "vias", "desconocido")
CONFIANZA = ("alta", "media", "baja")
MISMA_CRECIDA = 7                  # días: dos casos con una semana o menos entre ellos son la misma crecida
MISMO_TRAMO_KM = 50                # en línea recta; Pacora, que los avisos de la estación Puchaca nombran, está a 45
EMISOR = {"SENAMHI": "el SENAMHI", "ANA": "la ANA"}
DECLARA = {"SENAMHI": "el SENAMHI", "COEN": "el COEN", "COER": "el COER"}
COLORES = ("amarillo", "naranja", "rojo")
UNIDADES = ("m³/s", "m", "m s.n.m.")
BAJO, SOBRE, SIN_ROJO, SIN_CASO = "bajo_el_rojo", "desde_el_rojo", "sin_rojo_publicado", "sin_desborde_confirmado"
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")


class DatoMalo(ValueError):
    """Un caso o un umbral que no se puede publicar tal como está escrito."""


def _exige(ok: bool, quien: str, que: str) -> None:
    if not ok:
        raise DatoMalo(f"{quien}: {que}")


def _enlace(u: Any) -> bool:
    return isinstance(u, str) and u.startswith("https://") and " " not in u


def revisa_estacion(e: dict[str, Any]) -> None:
    quien = f"estación {e.get('codigo')}"
    _exige(e["unidad"] in UNIDADES, quien, f"unidad {e['unidad']!r}")
    if e["rojo"] is not None:
        _revisa_rojo(e["rojo"], quien)
    if e.get("dicho"):
        _exige(e["dicho"]["valor"] > 0 and e["dicho"]["quien"] in EMISOR and _enlace(e["dicho"]["fuente"]), quien,
               "lo que dijo la autoridad necesita valor, quién y fuente")
    if e.get("cauce"):
        date.fromisoformat(e["cauce"]["desde"])
        _exige(_enlace(e["cauce"]["fuente"]), quien, "el cambio de cauce necesita fuente")


def _revisa_rojo(rojo: dict[str, Any], quien: str) -> None:
    for r in (rojo, *rojo["otros"]):
        _exige(r["valor"] > 0 and _enlace(r["fuente"]), quien, "el rojo necesita valor y fuente")
        _exige(r["emisor"] in EMISOR, quien, f"no se sabe quién publica el rojo: {r['emisor']!r}")
        date.fromisoformat(f"{r['publicado']}-01"[:10])
    _exige(len({r["valor"] for r in (rojo, *rojo["otros"])}) == 1 + len(rojo["otros"]), quien, "un rojo está repetido")


def revisa_caso(c: dict[str, Any], estaciones: dict[str, dict[str, Any]]) -> None:
    """Un desborde afirmado lleva su propia fuente; lo que no se sabe no lleva lugar ni fuente."""
    quien = f"caso {c.get('id')}"
    _exige(c["estacion"] in estaciones, quien, f"estación {c['estacion']!r} desconocida")
    _exige(c["unidad"] == estaciones[c["estacion"]]["unidad"], quien, f"unidad {c['unidad']!r} distinta de la estación")
    date.fromisoformat(c["fecha"])
    _exige(c["valor"] > 0 and _enlace(c["fuenteValor"]), quien, "el caudal o nivel necesita valor y fuente")
    _exige(c["desborde"] in DESBORDE and c["confianza"] in CONFIANZA, quien, "desborde o confianza fuera de lista")
    _revisa_color(c.get("declarado"), quien)
    if c["desborde"] == "si":
        _exige(bool(c["lugar"]) and c["tramo"] in TRAMO and c["alcance"] in ALCANCE, quien, "falta lugar, tramo o alcance")
        _exige(isinstance(c["km"], int) and c["km"] >= 0, quien, f"falta la distancia: {c['km']!r}")
        _exige(c["tramo"] != "mismo" or c["km"] <= MISMO_TRAMO_KM, quien, f"a {c['km']} km no es el mismo tramo")
        _exige(_enlace(c["fuenteDesborde"]), quien, "falta la fuente del desborde")
    else:
        _exige(all(c[x] is None for x in ("fuenteDesborde", "lugar", "km", "tramo", "alcance")), quien,
               "lo que no se sabe no lleva fuente, lugar ni tramo")


def _revisa_color(d: dict[str, Any] | None, quien: str) -> None:
    """El color que la autoridad dio a esa crecida. Sirve cuando no publica el número del rojo."""
    if d:
        _exige(d["color"] in COLORES and d["quien"] in DECLARA and _enlace(d["fuente"]), quien, "color declarado mal escrito")


def lee(carpeta: Path = DATOS) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Estaciones por código, casos y el estudio de 45 años de cada una que lo tiene. Todo revisado."""
    abre = lambda n: json.loads((carpeta / n).read_text(encoding="utf-8"))  # noqa: E731
    lista = abre("estaciones.json")["estaciones"]
    estaciones = {e["codigo"]: e for e in lista}
    _exige(len(estaciones) == len(lista), "estaciones.json", "hay códigos repetidos")
    casos = abre("casos.json")["casos"]
    _exige(len({c["id"] for c in casos}) == len(casos), "casos.json", "hay casos repetidos")
    for e in lista:
        revisa_estacion(e)
    for c in casos:
        revisa_caso(c, estaciones)
    return estaciones, casos, {h["codigo"]: h for h in abre("historial.json")["estaciones"]}


def _n(x: float) -> str:
    """Como se escribe en el Perú en este sitio: coma decimal y punto de miles; sin decimales desde 100."""
    s = f"{x:,.0f}" if x >= 100 and x == round(x) or x >= 1000 else f"{x:,.2f}".rstrip("0").rstrip(".")
    return s.translate(str.maketrans(",.", ".,"))


def _fecha(d: str) -> str:
    """«2026-12-18» o, si el documento no da el día, «2023-12»."""
    ano, mes, *dia = d.split("-")
    return " ".join([str(int(x)) for x in dia] + [MESES[int(mes) - 1], ano])


def confirmado(c: dict[str, Any]) -> bool:
    """Un desborde en otro tramo, o con fuentes flojas, no dice si se desbordó aquí: para esta estación no se sabe."""
    return c["desborde"] == "si" and c["tramo"] == "mismo" and c["confianza"] != "baja"


def crecidas(casos: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Los casos por fecha, juntos los que son de una misma crecida."""
    grupos: list[list[dict[str, Any]]] = []
    for c in sorted(casos, key=lambda c: c["fecha"]):
        if grupos and (date.fromisoformat(c["fecha"]) - date.fromisoformat(grupos[-1][-1]["fecha"])).days <= MISMA_CRECIDA:
            grupos[-1].append(c)
        else:
            grupos.append([c])
    return grupos


def minimo(casos: list[dict[str, Any]]) -> dict[str, Any] | None:
    """El desborde confirmado con menos agua, sin contar los que siguen a un nivel mayor de la misma crecida."""
    buenos = [c for g in crecidas(casos) for i, c in enumerate(g)
              if confirmado(c) and all(antes["valor"] <= c["valor"] for antes in g[:i])]
    return min(buenos, key=lambda c: (c["valor"], c["fecha"])) if buenos else None


def _en_rojo(c: dict[str, Any], rojo: float | None) -> bool:
    """Con el número de hoy si se conoce; si no, con el color que la autoridad dio ese día."""
    if rojo is not None:
        return c["valor"] >= rojo
    return bool(c.get("declarado")) and c["declarado"]["color"] == "rojo"


def cruces(casos: list[dict[str, Any]], rojo: float | None) -> dict[str, int]:
    """De las crecidas revisadas que llegaron al rojo, de cuántas consta un desborde. De las demás no se sabe."""
    altas = [g for g in crecidas(casos) if any(_en_rojo(c, rojo) for c in g)]
    con = sum(any(confirmado(c) for c in g) for g in altas)
    return {"total": len(altas), "conDesborde": con, "sinSaberse": len(altas) - con}


def _frente_al_rojo(m: dict[str, Any], rojo: float | None) -> str:
    if rojo is None and not m.get("declarado"):
        return SIN_ROJO
    return SOBRE if _en_rojo(m, rojo) else BAJO


def _lectura(e: dict[str, Any], m: dict[str, Any] | None) -> str:
    """Lo que dijo la autoridad cuenta aunque no diera el día: si fue con menos que el rojo, manda sobre lo demás."""
    rojo, dicho = e["rojo"], e.get("dicho")
    if dicho and rojo and dicho["valor"] < rojo["valor"]:
        return BAJO
    return _frente_al_rojo(m, rojo["valor"] if rojo else None) if m else SIN_CASO


def _medida(x: float, unidad: str) -> str:
    return f"{_n(x)} {unidad}"


def _frase_dicho(e: dict[str, Any]) -> str:
    """Un desborde que la autoridad afirma con su caudal, pero sin día ni lugar."""
    d = e.get("dicho")
    if not d:
        return ""
    return (f"Según {EMISOR[d['quien']]}, en {d['cuando']} se desbordó cuando llegó a {_medida(d['valor'], e['unidad'])}; no dijo "
            f"qué día ni dónde. ")


def _un_rojo(r: dict[str, Any], unidad: str) -> str:
    cita = f", citado por {r['citado']}" if r["citado"] else ""
    return f"{_medida(r['valor'], unidad)}, según {EMISOR[r['emisor']]}{cita} ({_fecha(r['publicado'])})"


def _frase_color(m: dict[str, Any]) -> str:
    d = m.get("declarado")
    return f"Ese día {DECLARA[d['quien']]} la tenía en {d['color']}. " if d else ""


def _frase_rojo(e: dict[str, Any], m: dict[str, Any]) -> str:
    """El rojo más nuevo que se halló y los otros que siguen publicados: quien lee ve que no hay uno solo."""
    rojo = e["rojo"]
    if not rojo:
        return f"{_frase_color(m)}No se halló el valor de su rojo en esa medida."
    otros = "; ".join(_un_rojo(r, e["unidad"]) for r in rojo["otros"])
    cambio = _frase_color(m) if m["valor"] < rojo["valor"] and (m.get("declarado") or {}).get("color") == "rojo" else ""
    return f"{cambio}El rojo es {_un_rojo(rojo, e['unidad'])}." + (f" También se publicó: {otros}." if otros else "")


def _frase_minimo(m: dict[str, Any], e: dict[str, Any]) -> str:
    bajo = _frente_al_rojo(m, e["rojo"]["valor"] if e["rojo"] else None) == BAJO
    cabeza = "Ya se desbordó con menos agua que el rojo:" if bajo else "Desborde confirmado con"
    return (f"{cabeza} {_medida(m['valor'], m['unidad'])} el {_fecha(m['fecha'])}. Lugar: {m['lugar']}. {_frase_rojo(e, m)} "
            f"Con menos agua también pudo desbordarse: no se sabe.")


def _frase_cruces(k: dict[str, int]) -> str:
    if not k["total"]:
        return ""
    cuantas = "una crecida revisada" if k["total"] == 1 else f"{k['total']} crecidas revisadas"
    if not k["conDesborde"]:
        return f" Llegó al rojo en {cuantas}, y no se sabe si desbordó."
    if not k["sinSaberse"]:
        return f" Llegó al rojo en {cuantas}, {'con' if k['total'] == 1 else 'todas con'} desborde confirmado."
    return f" Llegó al rojo en {cuantas}: hay desborde confirmado en {k['conDesborde']}; de {_otras(k['sinSaberse'])} no se sabe."


def _otras(n: int) -> str:
    return "la otra" if n == 1 else f"las otras {n}"


def _frase_historial(h: dict[str, Any] | None) -> str:
    """Del estudio de 45 años (`tools.backtest_rios`). La media del día queda por debajo del pico."""
    if h and responde(h) is False:
        return (" Los desbordes registrados en su río entre 1981 y 2025 no coinciden con crecidas en esta estación: pueden "
                "venir de otro tramo o de un afluente.")
    if not h or not h.get("publicable"):
        return ""
    alto = [t for t in h["tramos"] if t["desde"] >= 1]
    n, k = sum(t["crecidas"] for t in alto), sum(t["conRegistro"] for t in alto)
    return (f" De 1981 a 2025, con la media del día, {n} crecidas pasaron el rojo de hoy y {k} dejaron registro de desborde; "
            f"otras {h['conRegistro'] - k} lo dejaron sin llegar a él.")


def responde(h: dict[str, Any] | None) -> bool | None:
    """¿Los desbordes de su río caen en días de mucha agua en esta estación? `None`: hay muy pocos para saberlo."""
    return h["explica"] if h and h["placebo"]["p"] is not None else None


def _frase_cauce(e: dict[str, Any], m: dict[str, Any] | None) -> str:
    c = e.get("cauce")
    return f" {c['nota']} Hoy el valor puede ser otro." if c and m and m["fecha"] < c["desde"] else ""


def explica(e: dict[str, Any], m: dict[str, Any] | None, k: dict[str, int], historial: dict[str, Any] | None = None) -> str:
    cabeza = _frase_minimo(m, e) if m else ("No hay un desborde confirmado con fecha y medida en esta estación. Eso no prueba "
                                            "que no se desborde.")
    return _frase_dicho(e) + cabeza + _frase_cruces(k) + _frase_historial(historial) + _frase_cauce(e, m)


def ficha(e: dict[str, Any], casos: list[dict[str, Any]], historial: dict[str, Any] | None) -> dict[str, Any]:
    rojo = e["rojo"]["valor"] if e["rojo"] else None
    m, k = minimo(casos), cruces(casos, rojo)
    return {
        **{c: e[c] for c in ("codigo", "nombre", "rio", "departamento", "unidad", "enVivo", "rojo")},
        "dicho": e.get("dicho"), "cauce": e.get("cauce"), "lectura": _lectura(e, m), "desbordeDesde": m["id"] if m else None,
        "enRojo": k, "texto": explica(e, m, k, historial), "respondeAlCaudal": responde(historial),
        "historial": historial if historial and historial.get("publicable") else None,
        "casos": [{c: x[c] for c in x if c != "estacion"} for x in sorted(casos, key=lambda c: c["fecha"], reverse=True)],
    }


def documento(carpeta: Path = DATOS) -> dict[str, Any]:
    """Siempre el mismo documento para los mismos datos: no lee la hora ni la red."""
    estaciones, casos, historial = lee(carpeta)
    por: dict[str, list[dict[str, Any]]] = {k: [] for k in estaciones}
    for c in casos:
        por[c["estacion"]].append(c)
    fichas = [ficha(e, por[k], historial.get(k)) for k, e in estaciones.items() if por[k]]
    return {"version": VERSION, "casosHasta": max(c["fecha"] for c in casos),
            "aviso": "El rojo lo publica la autoridad, el SENAMHI o la ANA, y manda. Estos casos lo acompañan, no lo "
                     "reemplazan. Se buscaron sobre todo crecidas que llegaron al rojo: que falte un desborde con menos agua "
                     "no quiere decir que no lo haya.",
            "fuentes": [FUENTE_CAUDAL, "Umbrales rojos: SENAMHI y ANA, con el enlace de cada uno.",
                        "Caudales, niveles y desbordes: el enlace de cada caso.",
                        "Distancias aproximadas: © colaboradores de OpenStreetMap, ODbL 1.0."],
            "resumen": dict(Counter(f["lectura"] for f in fichas)), "estaciones": fichas}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        doc = documento()
    except (DatoMalo, KeyError, ValueError) as e:
        anota("error", f"ríos: {type(e).__name__}: {e}")
        return 2
    escribe(a.salida, doc)
    print(f"{len(doc['estaciones'])} estaciones de río, {doc['resumen']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
