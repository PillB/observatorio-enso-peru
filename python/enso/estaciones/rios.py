"""¿Con cuánta agua se desborda de verdad cada río, frente al umbral rojo del SENAMHI?

    python -m enso.estaciones.rios --salida desbordes.json

El rojo es, en palabras del SENAMHI, el nivel en que espera que el río se desborde. Aquí se pone al lado de los desbordes
que ocurrieron, uno por uno, con su fecha, su lugar y sus dos fuentes: la del caudal y la del desborde.

Tres reglas que no se negocian:

1. **El silencio no es un «no».** Una crecida sin noticia de desborde queda como «sin saberse». Al leerlas por segunda vez,
   19 crecidas que parecían sin desborde sí lo tuvieron.
2. **Nunca se dice que el rojo se puede ignorar, ni que por debajo no hay peligro.** Si hubo desborde con menos agua que el
   rojo, eso va primero.
3. **Solo cuenta el mismo tramo, y la primera agua.** Un desborde aguas arriba o a cientos de kilómetros se lista, pero no
   pone el número. Tampoco el que llega después de una crecida mayor de la misma semana: la orilla ya estaba rota.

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

DATOS = Path(__file__).resolve().parents[3] / "data" / "rios"
VERSION = 1
DESBORDE = ("si", "no", "sin_dato")
TRAMO = ("mismo", "arriba", "lejos")
ALCANCE = ("cultivos", "viviendas", "ciudad", "vias", "desconocido")
CONFIANZA = ("alta", "media", "baja")
MISMA_CRECIDA = 7                  # días: dos casos con una semana o menos entre ellos son la misma crecida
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
        _exige(e["rojo"]["valor"] > 0 and _enlace(e["rojo"]["fuente"]), quien, "el rojo necesita valor y fuente")
    if e.get("cauce"):
        date.fromisoformat(e["cauce"]["desde"])
        _exige(_enlace(e["cauce"]["fuente"]), quien, "el cambio de cauce necesita fuente")


def revisa_caso(c: dict[str, Any], estaciones: dict[str, dict[str, Any]]) -> None:
    """Un desborde afirmado o negado lleva su propia fuente; lo que no se sabe no lleva lugar ni fuente."""
    quien = f"caso {c.get('id')}"
    _exige(c["estacion"] in estaciones, quien, f"estación {c['estacion']!r} desconocida")
    _exige(c["unidad"] == estaciones[c["estacion"]]["unidad"], quien, f"unidad {c['unidad']!r} distinta de la estación")
    date.fromisoformat(c["fecha"])
    _exige(c["valor"] > 0 and _enlace(c["fuenteValor"]), quien, "el caudal o nivel necesita valor y fuente")
    _exige(c["desborde"] in DESBORDE and c["confianza"] in CONFIANZA, quien, "desborde o confianza fuera de lista")
    if c["desborde"] == "si":
        _exige(bool(c["lugar"]) and c["tramo"] in TRAMO and c["alcance"] in ALCANCE, quien, "falta lugar, tramo o alcance")
    if c["desborde"] == "sin_dato":
        _exige(c["fuenteDesborde"] is None and c["lugar"] is None, quien, "lo que no se sabe no lleva fuente ni lugar")
    else:
        _exige(_enlace(c["fuenteDesborde"]), quien, "falta la fuente del desborde")


def lee(carpeta: Path = DATOS) -> tuple[dict[str, dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Estaciones por código, casos y el historial de las que tienen bastantes registros. Todo revisado."""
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
    return estaciones, casos, {h["codigo"]: h for h in abre("historial.json")["estaciones"] if h.get("publicable")}


def _n(x: float) -> str:
    """Como se escribe en el Perú en este sitio: coma decimal y punto de miles; sin decimales desde 100."""
    s = f"{x:,.0f}" if x >= 100 and x == round(x) or x >= 1000 else f"{x:,.2f}".rstrip("0").rstrip(".")
    return s.translate(str.maketrans(",.", ".,"))


def _fecha(d: str) -> str:
    f = date.fromisoformat(d)
    return f"{f.day} {MESES[f.month - 1]} {f.year}"


def que_se_sabe(c: dict[str, Any]) -> str:
    """Un desborde en otro tramo, o con fuentes flojas, no dice si se desbordó aquí: para esta estación no se sabe."""
    firme = c["tramo"] == "mismo" and c["confianza"] != "baja"
    return c["desborde"] if c["desborde"] != "si" or firme else "sin_dato"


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
              if que_se_sabe(c) == "si" and all(antes["valor"] <= c["valor"] for antes in g[:i])]
    return min(buenos, key=lambda c: (c["valor"], c["fecha"])) if buenos else None


def _de_la_crecida(g: list[dict[str, Any]]) -> str:
    """Basta un caso con desborde para decir que sí. Para decir que no, todos sus casos tienen que decir que no."""
    sabe = {que_se_sabe(c) for c in g}
    return "si" if "si" in sabe else "no" if sabe == {"no"} else "sin_dato"


def cruces(casos: list[dict[str, Any]], rojo: float | None) -> dict[str, int]:
    """De las crecidas revisadas que llegaron al rojo, qué se sabe de cada una."""
    k = Counter(_de_la_crecida(g) for g in crecidas(casos) if rojo is not None and max(c["valor"] for c in g) >= rojo)
    return {"total": sum(k.values()), "conDesborde": k["si"], "sinDesborde": k["no"], "sinSaberse": k["sin_dato"]}


def _lectura(m: dict[str, Any] | None, rojo: float | None) -> str:
    if m is None:
        return SIN_CASO
    if rojo is None:
        return SIN_ROJO
    return BAJO if m["valor"] < rojo else SOBRE


def _medida(x: float, unidad: str) -> str:
    return f"{_n(x)} {unidad}"


def _frase_minimo(m: dict[str, Any], e: dict[str, Any], lectura: str) -> str:
    que = f"{_medida(m['valor'], m['unidad'])} el {_fecha(m['fecha'])}. Lugar: {m['lugar']}"
    if lectura == SIN_ROJO:
        return f"Desborde confirmado con {que}. No se halló un rojo publicado en esa medida para esta estación."
    cabeza = "Ya se desbordó con menos que el rojo:" if lectura == BAJO else "Desborde confirmado con"
    return f"{cabeza} {que}. El rojo publicado es {_medida(e['rojo']['valor'], e['unidad'])}."


def _frase_cruces(k: dict[str, int]) -> str:
    if not k["total"]:
        return ""
    if k["sinSaberse"] == k["total"]:
        return f" Llegó al rojo en {_crecidas(k['total'])}, y no se sabe si desbordó."
    partes = [f"{k['conDesborde']} con desborde confirmado"] if k["conDesborde"] else []
    partes += [f"{k['sinDesborde']} sin desborde según la autoridad"] if k["sinDesborde"] else []
    partes += [f"{k['sinSaberse']} sin saberse"] if k["sinSaberse"] else []
    return f" Llegó al rojo en {_crecidas(k['total'])}: {', '.join(partes)}."


def _crecidas(n: int) -> str:
    return "una crecida revisada" if n == 1 else f"{n} crecidas revisadas"


def _frase_historial(h: dict[str, Any] | None) -> str:
    """Solo donde hay bastantes registros (`tools.backtest_rios`). La media del día queda por debajo del pico."""
    if not h:
        return ""
    alto = [t for t in h["tramos"] if t["desde"] >= 1]
    n, k = sum(t["crecidas"] for t in alto), sum(t["conRegistro"] for t in alto)
    return (f" De 1981 a 2025, con la media del día, pasó el rojo en {n} crecidas y {k} dejaron registro de desborde; otras "
            f"{h['conRegistro'] - k} lo dejaron sin llegar al rojo.")


def _frase_cauce(e: dict[str, Any], m: dict[str, Any] | None) -> str:
    c = e.get("cauce")
    return f" {c['nota']} Hoy el valor puede ser otro." if c and m and m["fecha"] < c["desde"] else ""


def explica(e: dict[str, Any], m: dict[str, Any] | None, k: dict[str, int], lectura: str,
            historial: dict[str, Any] | None = None) -> str:
    if m is None:
        cabeza = "No hay un desborde confirmado con fecha y medida en esta estación. Eso no prueba que no se desborde."
    else:
        cabeza = _frase_minimo(m, e, lectura)
    texto = cabeza + _frase_cruces(k) + _frase_historial(historial) + _frase_cauce(e, m)
    return texto.replace("..", ".")               # «m s.n.m.» ya trae su punto


def ficha(e: dict[str, Any], casos: list[dict[str, Any]], historial: dict[str, Any] | None) -> dict[str, Any]:
    rojo = e["rojo"]["valor"] if e["rojo"] else None
    m, k = minimo(casos), cruces(casos, rojo)
    lectura = _lectura(m, rojo)
    return {
        **{c: e[c] for c in ("codigo", "nombre", "rio", "departamento", "unidad", "enVivo", "rojo")},
        "cauce": e.get("cauce"), "lectura": lectura, "desbordeDesde": m["id"] if m else None, "enRojo": k,
        "texto": explica(e, m, k, lectura, historial), "historial": historial,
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
            "aviso": "El rojo es del SENAMHI y manda. Estos casos lo acompañan, no lo reemplazan. Se buscaron sobre todo "
                     "crecidas que llegaron al rojo: que falte un desborde con menos agua no quiere decir que no lo haya.",
            "resumen": dict(Counter(f["lectura"] for f in fichas)), "estaciones": fichas}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        doc = documento()
    except (DatoMalo, KeyError, ValueError) as e:
        print(f"::error::ríos: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    a.salida.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(doc['estaciones'])} estaciones de río, {doc['resumen']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
