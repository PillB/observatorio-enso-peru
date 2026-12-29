"""¿Con cuánta agua se desborda de verdad cada río, frente al umbral rojo que publica la autoridad?

    python -m enso.estaciones.rios --salida desbordes.json

El rojo es, en palabras del SENAMHI, el nivel en que espera que el río se desborde. Aquí se pone al lado de los desbordes
que ocurrieron, uno por uno, con su fecha, su lugar y sus dos fuentes: la del caudal y la del desborde.

Tres reglas que no se negocian:

1. **Solo hay dos respuestas: se desbordó, o no se sabe.** Al leerlas de nuevo, 19 crecidas que parecían sin desborde sí
   lo tuvieron, y ninguno de los tres «no se desbordó» que quedaban resistió la tercera lectura.
2. **Nunca se dice que el rojo se puede ignorar, ni que por debajo no hay peligro.** Si hubo desborde con menos agua que el
   rojo, eso va primero. Con todo desborde confirmado se dice que pudo empezar con menos agua; y si consta que el agua ya
   había salido antes de la medida, se dice eso y no se afirma que el río aguantó hasta el rojo.
3. **Solo pone el número el mismo tramo:** hasta 50 km en línea recta, sin que entre otro río ni salga un canal grande. Lo
   demás se lista. Un desborde que llega después de una crecida mayor de la misma semana también cuenta, porque quien vive
   ahí se inundó con esa agua; el texto dice que el río había estado más alto.

Los datos están en `data/rios/`: `estaciones.json`, `casos.json` y `historial.json` (este lo escribe `tools.backtest_rios`).
Método y límites: `docs/estaciones-y-rios.md`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .salida import anota, escribe

DATOS = Path(__file__).resolve().parents[3] / "data" / "rios"
FUENTE_CAUDAL = ("Llauca, H., Montesinos-Caceres, C., Gutierrez-Reynaga, M. y Lavado-Casimiro, W. (2026). CAMELS-PE: Catchment "
                 "Attributes and Meteorology for Large-sample Studies in Peru, v1.0.1. https://doi.org/10.5281/zenodo.21195425. "
                 "CC BY 4.0, https://creativecommons.org/licenses/by/4.0/deed.es. Aquí se pasó la lámina diaria a caudal y se "
                 "contaron las crecidas.")
VERSION = 1
DESBORDE = ("si", "sin_dato")
TRAMO = ("mismo", "arriba", "lejos", "otro_rio")
ALCANCE = ("cultivos", "viviendas", "ciudad", "vias", "desconocido")
CONFIANZA = ("alta", "media", "baja")
#: ¿Cuándo salió el agua, frente a la medida? Antes; antes y con menos agua; o después. `None`: no consta.
SALIDA = (None, "antes", "con_menos", "despues")
MISMA_CRECIDA = 7                  # días: dos casos con una semana o menos entre ellos son la misma crecida
MISMO_TRAMO_KM = 50                # en línea recta; Pacora, que los avisos de la estación Puchaca nombran, está a 45
EMPATE_PCT = 10                    # menos que esto del rojo puede ser error de medir (docs: «Límites de los ríos»)
PARTE_DEL_ROJO = 0.9               # el margen para avisar antes de que el agua salga; se midió con el rojo (tools.umbrales_rios)
EMISOR = {"SENAMHI": "el SENAMHI", "ANA": "la ANA"}
CITADO = {"SENAMHI": "citado", "ANA": "citada"}
DECLARA = {"SENAMHI": "el SENAMHI", "COEN": "el COEN", "COER": "el COER"}
COLORES = ("amarillo", "naranja", "rojo")
UNIDADES = ("m³/s", "m", "m s.n.m.")
BAJO, SOBRE, ANTES, DESPUES = "bajo_el_rojo", "desde_el_rojo", "antes_de_la_medida", "despues_de_la_medida"
SIN_ROJO, SIN_CASO = "sin_rojo_publicado", "sin_desborde_confirmado"
#: En los desbordes que se nombran aparte también se dice si la medida no es de cuando salió el agua.
MEDIDOS = {None: "", "antes": ", medidos cuando el agua ya había salido", "despues": ", medidos antes de que saliera el agua",
           "con_menos": ", medidos cuando el agua ya había salido con menos"}
OTRO_MOMENTO = {"antes": ANTES, "despues": DESPUES}          # la medida no es de cuando salió el agua
CUANTO = {"m³/s": "con cuántos m³/s", "m": "con cuántos metros", "m s.n.m.": "a cuántos metros sobre el nivel del mar"}
#: Un «no» en un texto contradice la primera regla, lo diga quien lo diga: «no se registraron desbordes», «evitaron que el
#: agua se saliera». «La fuente no da la hora del desborde» sí vale. Otras formas de calmar solo las ve una persona (T308).
_RELLENO = (r"(?:(?:se|le|lo|hubo|hay|hubiera|ha|han|había|habían|a|al|el|la|los|las|un|una|que|ningún|ninguna|nuevos|más|río|agua|lleg\w+|"
            r"alcanz\w+|registr\w+|report\w+|ocurr\w+|produ\w+|present\w+|exist\w+|provoc\w+|caus\w+|gener\w+)\s+){0,6}")
DICE_NO = re.compile(rf"\b(?:no|nunca|tampoco|sin|ningún|ninguna|evit\w+|imp[ie]d\w+|descart\w+)\s+{_RELLENO}(?:desb[oó]rd|inund|sal(?:ió|ido|ir|iera|ía)\b)"
                     r"|no hay (?:peligro|riesgo)|falsa alarma", re.I)
MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")


class DatoMalo(ValueError):
    """Un caso o un umbral que no se puede publicar tal como está escrito."""


def _exige(ok: bool, quien: str, que: str) -> None:
    if not ok:
        raise DatoMalo(f"{quien}: {que}")


def _enlace(u: Any) -> bool:
    """Sin `\\` ni `@`: con ellos, un navegador puede abrir otro sitio que el que aquí se revisa."""
    return isinstance(u, str) and u.startswith("https://") and not set(u) & set(" \\@")


def _oficial(u: Any) -> bool:
    """Un enlace a una página del Estado. Un rojo que se atribuye a la autoridad sale de una, o dice quién la cita."""
    return _enlace(u) and (urlsplit(u).hostname or "").endswith(".gob.pe")


def _sin_no(texto: str | None, quien: str) -> None:
    _exige(not DICE_NO.search(texto or ""), quien, "ningún texto dice que no se desbordó: solo hay «se desbordó» o «no se sabe»")


def revisa_estacion(e: dict[str, Any]) -> None:
    quien = f"estación {e.get('codigo')}"
    _exige(e["unidad"] in UNIDADES, quien, f"unidad {e['unidad']!r}")
    if e["rojo"] is not None:
        _revisa_rojo(e["rojo"], quien)
    if e.get("dicho"):
        _sin_no(e["dicho"]["cuando"], quien)
        _exige(date.fromisoformat(e["dicho"]["fecha"]) and e["dicho"]["valor"] > 0 and e["dicho"]["quien"] in EMISOR and _enlace(e["dicho"]["fuente"]), quien,
               "lo que dijo la autoridad necesita fecha, valor, quién y fuente")
    _revisa_no_sirve(e, quien)
    if e.get("cauce"):
        date.fromisoformat(e["cauce"]["desde"])
        _sin_no(e["cauce"]["nota"], quien)
        _exige(_enlace(e["cauce"]["fuente"]), quien, "el cambio de cauce necesita fuente")


def _revisa_no_sirve(e: dict[str, Any], quien: str) -> None:
    for r in e.get("noSirve", []):
        _sin_no(r["motivo"], quien)
        _exige(r["valor"] > 0 and r["unidad"] in UNIDADES and r["emisor"] in EMISOR and bool(r["motivo"]), quien,
               "un rojo que no se usa lleva valor, unidad, emisor y motivo")
        _exige(all(map(_oficial, [r["fuente"], *r.get("otras", [])])), quien, "un rojo que no se usa sale de una página de la autoridad")
        date.fromisoformat(f"{r['publicado']}-01"[:10])


def _revisa_rojo(rojo: dict[str, Any], quien: str) -> None:
    _exige(rojo["emisor"] in EMISOR, quien, "el rojo con que se compara tiene que ser de la autoridad; los demás van en «otros»")
    for r in (rojo, *rojo["otros"]):
        _sin_no(r["citado"], quien)
        _exige(r["valor"] > 0 and _enlace(r["fuente"]), quien, "el rojo necesita valor y fuente")
        _exige(r["emisor"] in EMISOR or r["emisor"] is None and bool(r["citado"]), quien, f"no se sabe quién publica el rojo: {r['emisor']!r}")
        _exige(bool(r["citado"]) or _oficial(r["fuente"]), quien,
               f"{r['fuente']} no es de la autoridad: falta decir quién la cita")
        _exige(isinstance(r["critico"], bool), quien, "«critico» dice sí o no")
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
    _exige(c["salida"] in SALIDA, quien, f"salida fuera de lista: {c['salida']!r}")
    for texto in (c["nota"], c["lugar"], c.get("otroRio")):
        _sin_no(texto, quien)
    _exige(all(map(_enlace, c.get("otras", []))), quien, "una de las otras fuentes no es un enlace")
    _revisa_color(c.get("declarado"), quien)
    _revisa_rojo_entonces(c.get("rojoEntonces"), quien)
    if c["desborde"] == "si":
        _exige(bool(c["lugar"]) and c["tramo"] in TRAMO and c["alcance"] in ALCANCE, quien, "falta lugar, tramo o alcance")
        _revisa_donde(c, quien)
        _exige(_enlace(c["fuenteDesborde"]), quien, "falta la fuente del desborde")
    else:
        _exige(all(c[x] is None for x in ("fuenteDesborde", "salida", "lugar", "km", "tramo", "alcance")), quien,
               "lo que no se sabe no lleva fuente, momento, lugar ni tramo")


def _revisa_donde(c: dict[str, Any], quien: str) -> None:
    """Si el agua era de otro río se dice cuál, y la distancia a esta estación no viene al caso."""
    if c["tramo"] == "otro_rio":
        _exige(bool(c.get("otroRio") and c.get("otras")) and c["km"] is None, quien,
               "si fue otro río, se dice cuál, con la fuente que lo dice, y no se da distancia")
        return
    _exige(isinstance(c["km"], int) and c["km"] >= 0, quien, f"falta la distancia: {c['km']!r}")
    _exige(c["tramo"] != "mismo" or c["km"] <= MISMO_TRAMO_KM, quien, f"a {c['km']} km no es el mismo tramo")


def _revisa_color(d: dict[str, Any] | None, quien: str) -> None:
    """El color que la autoridad dio a esa crecida. Sirve cuando no publica el número del rojo."""
    if d:
        _exige(d["color"] in COLORES and d["quien"] in DECLARA and _enlace(d["fuente"]), quien, "color declarado mal escrito")


def _revisa_rojo_entonces(r: dict[str, Any] | None, quien: str) -> None:
    """El rojo que la autoridad usaba en esa fecha, si consta y no es el de hoy."""
    if r:
        _exige(r["valor"] > 0 and r["quien"] in DECLARA and _oficial(r["fuente"]), quien,
               "el rojo de entonces necesita valor, quién y un enlace oficial")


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


def _con_menos(casos: list[dict[str, Any]]) -> dict[str, Any] | None:
    return min(casos, key=lambda c: (c["valor"], c["fecha"]), default=None)


def _prueba_menos(c: dict[str, Any], rojo: float | None) -> bool:
    """¿Se desbordó con menos agua que el rojo?"""
    return c["salida"] not in OTRO_MOMENTO and rojo is not None and not _llega(c, rojo)


def minimo(casos: list[dict[str, Any]], rojo: float | None) -> dict[str, Any] | None:
    """El desborde confirmado con menos agua en el mismo tramo.

    Una medida tomada antes de que el agua saliera no dice con cuánta salió: solo se usa si no hay otra. Una tomada después
    tampoco prueba que fuera con menos que el rojo: si otra sí lo prueba, manda esa.
    """
    suyos = [c for c in casos if confirmado(c)]
    return (_con_menos([c for c in suyos if _prueba_menos(c, rojo)])
            or _con_menos([c for c in suyos if c["salida"] != "despues"]) or _con_menos(suyos))


def mas_alto_antes(m: dict[str, Any], casos: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Lo más alto que se midió antes de `m` en la misma crecida, si fue más que `m`: la orilla pudo quedar dañada."""
    grupo = next(g for g in crecidas(casos) if m in g)
    return max((c for c in grupo[:grupo.index(m)] if c["valor"] > m["valor"]), key=lambda c: c["valor"], default=None)


def _rojo(e: dict[str, Any]) -> float | None:
    return e["rojo"]["valor"] if e["rojo"] else None


def _color(c: dict[str, Any]) -> str | None:
    return c["declarado"]["color"] if c.get("declarado") else None


def _llega(c: dict[str, Any], rojo: float | None) -> bool:
    return rojo is not None and c["valor"] >= rojo


def _roja_entonces(c: dict[str, Any]) -> bool:
    """¿La autoridad la dio en rojo, o pasó el rojo que usaba en esa fecha?"""
    r = c.get("rojoEntonces")
    return _color(c) == "rojo" or _llega(c, r["valor"] if r else None)


def _otro_color(g: list[dict[str, Any]], rojo: float | None) -> str | None:
    """¿Lo que dijo la autoridad de esa crecida no calza con el rojo de hoy? `None`: calza, o no hay con qué comparar."""
    if rojo is None:
        return None
    llega, roja = any(_llega(c, rojo) for c in g), any(map(_roja_entonces, g))
    if roja:
        return None if llega else "conOtroRojo"
    return "conColorMenor" if any(_llega(c, rojo) and _color(c) for c in g) else None


def cruces(casos: list[dict[str, Any]], rojo: float | None) -> dict[str, int]:
    """De las crecidas revisadas que llegaron al rojo de hoy o al que regía ese día, de cuántas consta un desborde."""
    altas = [g for g in crecidas(casos) if any(_llega(c, rojo) or _roja_entonces(c) for c in g)]
    con = sum(any(confirmado(c) for c in g) for g in altas)
    otros = Counter(_otro_color(g, rojo) for g in altas)
    return {"total": len(altas), "conDesborde": con, "sinSaberse": len(altas) - con,
            **{k: otros[k] for k in ("conOtroRojo", "conColorMenor")}}


def _frente_al_rojo(m: dict[str, Any], rojo: float | None) -> str:
    """Con el número si se conoce; si no, con el color de ese día. Si el agua salió en otro momento, la medida no prueba nada."""
    if m["salida"] in OTRO_MOMENTO:
        return OTRO_MOMENTO[m["salida"]]
    if rojo is None and not _color(m):
        return SIN_ROJO
    if not (_llega(m, rojo) if rojo is not None else _color(m) == "rojo"):
        return BAJO
    return ANTES if m["salida"] else SOBRE


def _lectura(e: dict[str, Any], m: dict[str, Any] | None) -> str:
    """Lo que dijo la autoridad cuenta aunque no diera el día: si fue con menos que el rojo, manda sobre lo demás."""
    rojo, dicho = e["rojo"], e.get("dicho")
    if dicho and rojo and dicho["valor"] < rojo["valor"]:
        return BAJO
    return _frente_al_rojo(m, _rojo(e)) if m else SIN_CASO


def _medida(x: float, unidad: str) -> str:
    return f"{_n(x)} {unidad}"


def _frase_dicho(e: dict[str, Any]) -> str:
    """Un desborde que la autoridad afirma con su caudal, pero sin día ni lugar."""
    d = e.get("dicho")
    if not d:
        return ""
    return (f"Según dijo {EMISOR[d['quien']]} el {_fecha(d['fecha'])}, en {d['cuando']} se desbordó cuando llegó a {_medida(d['valor'], e['unidad'])}; no dijo "
            f"qué día ni dónde. ")


def _quien_fija(r: dict[str, Any]) -> str:
    if not r["emisor"]:
        return f"{r['citado']}, que no dice quién lo fija"
    return EMISOR[r["emisor"]] + (f", {CITADO[r['emisor']]} por {r['citado']}" if r["citado"] else "")


def _un_rojo(r: dict[str, Any], unidad: str) -> str:
    """Los boletines del SENAMHI dan el mismo umbral con otro nombre: quien abra el enlace no hallará la palabra «rojo»."""
    nombre = f", que lo llama «{'caudal' if unidad == 'm³/s' else 'nivel'} crítico de inundación»" if r["critico"] else ""
    leido = "leído el " if r["emisor"] == "ANA" and not r["citado"] else ""          # su tabla no dice de cuándo es cada umbral
    return f"{_medida(r['valor'], unidad)}, según {_quien_fija(r)}{nombre} ({leido}{_fecha(r['publicado'])})"


def _frase_color(m: dict[str, Any]) -> str:
    """Con la fecha escrita: la nota puede hablar de otro día."""
    d, r = m.get("declarado"), m.get("rojoEntonces")
    color = f"El {_fecha(m['fecha'])}, {DECLARA[d['quien']]} tenía esta estación en {d['color']}. " if d else ""
    return color + (f"Por esos días, {DECLARA[r['quien']]} usaba {_medida(r['valor'], m['unidad'])} como rojo. " if r else "")


def _frase_no_sirve(rojos: list[dict[str, Any]]) -> str:
    """Los rojos publicados que no se pueden comparar. Callarlos haría falso el «no se halló»."""
    texto = ""
    for r in rojos:
        leido = "leído el " if r["emisor"] == "ANA" else ""
        texto += (f"{' Tampoco se usa' if texto else ' Hay uno que no se usa:'} {_medida(r['valor'], r['unidad'])}, según "
                  f"{EMISOR[r['emisor']]} ({leido}{_fecha(r['publicado'])}); {r['motivo']}.")
    return texto


def _frase_rojo(e: dict[str, Any], m: dict[str, Any] | None = None) -> str:
    """El rojo con que se compara y los otros que siguen publicados: quien lee ve que no hay uno solo."""
    rojo = e["rojo"]
    if not rojo:
        return f"No se halló {CUANTO[e['unidad']]} empieza hoy su rojo.{_frase_no_sirve(e.get('noSirve', []))}"
    otros = "; ".join(_un_rojo(r, e["unidad"]) for r in rojo["otros"])
    return (f"El rojo con que se compara es {_un_rojo(rojo, e['unidad'])}.{_frase_empate(e, m) if m else ''}"
            + (f" También se publicó: {otros}." if otros else "") + _frase_no_sirve(e.get("noSirve", [])))


def _color_util(e: dict[str, Any], m: dict[str, Any]) -> bool:
    """El color de aquel día se dice si falta el número del rojo o si no calza con él: entonces regía otro."""
    return not e["rojo"] or _roja_entonces(m) != _llega(m, e["rojo"]["valor"])


def _frase_empate(e: dict[str, Any], m: dict[str, Any]) -> str:
    """Un caudal sale de una curva y nadie lo mide con exactitud en plena crecida. Un nivel sí se lee en la regla."""
    if m["unidad"] != "m³/s" or m["salida"] in OTRO_MOMENTO:
        return ""
    cerca = 100 * abs(m["valor"] - e["rojo"]["valor"]) < EMPATE_PCT * e["rojo"]["valor"]
    return f" La diferencia es de menos de {EMPATE_PCT} %: puede ser error de medir el caudal." if cerca else ""


def _cabeza(m: dict[str, Any], bajo: bool) -> str:
    """Las fuentes de la medida y del desborde suelen ser dos. Se dice lo que consta: que fue en la misma crecida."""
    cuanto, dia = _medida(m["valor"], m["unidad"]), _fecha(m["fecha"])
    if m["salida"] == "antes":
        return f"El río ya se había desbordado cuando se midieron {cuanto}, el {dia}: no se sabe con cuánta agua empezó."
    if m["salida"] == "despues":
        return f"El río se desbordó después de que se midieron {cuanto}, el {dia}: no se sabe con cuánta agua."
    sabido = (f"Ya se desbordó con menos agua que el rojo: {cuanto} el {dia}." if bajo
              else f"Se desbordó en la crecida del {dia}, en la que se midieron {cuanto}.")
    return sabido + (" El agua ya había salido con menos: no se sabe con cuánta empezó." if m["salida"]
                     else " Con menos agua también pudo desbordarse: no se sabe.")


def _frase_minimo(m: dict[str, Any], e: dict[str, Any], alto: dict[str, Any] | None) -> str:
    """La nota del caso va en el texto: dice a qué hora se midió, o qué no se sabe del día o de la estación."""
    bajo = _frente_al_rojo(m, _rojo(e)) == BAJO
    nota = f" {m['nota']}" if m["nota"] else ""
    antes = f" En esa crecida el río ya había llegado a {_medida(alto['valor'], alto['unidad'])} el {_fecha(alto['fecha'])}." if alto else ""
    return f"{_cabeza(m, bajo)}{antes} Lugar: {m['lugar']}.{nota} {_frase_color(m) if _color_util(e, m) else ''}{_frase_rojo(e, m)}"


def _frase_cruces(k: dict[str, int]) -> str:
    if not k["total"]:
        return ""
    antes = _de_ellas(k["conOtroRojo"], k["total"], "para la autoridad ya era rojo con menos agua que la de este rojo")
    menor = _de_ellas(k["conColorMenor"], k["total"], "la autoridad la tenía en un color más bajo que el rojo")
    return _cuantas_desbordaron(k) + antes + menor


def _de_ellas(n: int, todas: int, que: str) -> str:
    cuales = f"En {'esa' if todas == 1 else 'todas'}" if n == todas else "En una de ellas" if n == 1 else f"En {n} de ellas"
    return f" {cuales}, {que}." if n else ""


def _cuantas_desbordaron(k: dict[str, int]) -> str:
    cuantas = "una crecida revisada" if k["total"] == 1 else f"{k['total']} crecidas revisadas"
    if not k["conDesborde"]:
        return f" Llegó al rojo en {cuantas}, y no se sabe si se desbordó cerca de aquí."
    if not k["sinSaberse"]:
        return f" Llegó al rojo en {cuantas}, {'con' if k['total'] == 1 else 'todas con'} desborde confirmado."
    return f" Llegó al rojo en {cuantas}: hay desborde confirmado cerca de aquí en {k['conDesborde']}; de {_otras(k['sinSaberse'])} no se sabe."


def _otras(n: int) -> str:
    return "la otra" if n == 1 else f"las otras {n}"


def _motivos(c: dict[str, Any]) -> list[str]:
    """Por qué un desborde no se cuenta para esta estación."""
    donde = {"mismo": [], "otro_rio": [f"según otra fuente, fue el río {c.get('otroRio')}"]}.get(c["tramo"], [f"queda a {c['km']} km"])
    return donde + ["dato dudoso"] * (c["confianza"] == "baja")


def _uno_aparte(c: dict[str, Any]) -> str:
    return (f"{c['lugar']} ({', '.join(_motivos(c))}), en la crecida del {_fecha(c['fecha'])}, con {_medida(c['valor'], c['unidad'])}"
            f"{MEDIDOS[c['salida']]}")


def _frase_aparte(casos: list[dict[str, Any]]) -> str:
    """Los desbordes que no cuentan para esta estación. Callarlos haría leer «no se sabe» donde sí consta uno."""
    otros = [_uno_aparte(c) for c in sorted(casos, key=lambda c: c["fecha"]) if c["desborde"] == "si" and not confirmado(c)]
    cuales = "Otro desborde, que aquí no se cuenta" if len(otros) == 1 else "Otros desbordes, que aquí no se cuentan"
    return f" {cuales}: {'; '.join(otros)}." if otros else ""


def _frase_historial(h: dict[str, Any] | None) -> str:
    """Del estudio de 45 años (`tools.backtest_rios`). La media del día queda por debajo del pico."""
    if h and h["placebo"]["p"] is not None and not h["explica"]:
        return (f" Aparte, la memoria de desastres de este sitio tiene {h['placebo']['n']} desbordes de su río en días con caudal medido "
                "aquí, de 1981 a 2025. Se buscaron por río y región, no por cercanía, y son muy pocos para saber si coinciden con "
                "sus crecidas.")
    if not h or not h.get("publicable"):
        return ""
    alto = [t for t in h["tramos"] if t["desde"] >= 1]
    n, k = sum(t["crecidas"] for t in alto), sum(t["conRegistro"] for t in alto)
    return (f" De 1981 a 2025, con la media del día, {n} crecidas pasaron el rojo de hoy y {k} dejaron registro de desborde; de las "
            f"demás no se sabe. Otras {h['conRegistro'] - k} lo dejaron sin llegar a él.")


def responde(h: dict[str, Any] | None) -> bool | None:
    """`True` si los desbordes de su río caen en días de mucha agua en esta estación. Si no, `None`: con tan pocos no se sabe."""
    return True if h and h["placebo"]["p"] is not None and h["explica"] else None


def _frase_cauce(e: dict[str, Any], m: dict[str, Any] | None) -> str:
    c = e.get("cauce")
    return f" {c['nota']} Hoy el valor puede ser otro." if c and m and m["fecha"] < c["desde"] else ""


def explica(e: dict[str, Any], casos: list[dict[str, Any]], k: dict[str, int], historial: dict[str, Any] | None = None) -> str:
    m = minimo(casos, _rojo(e))
    cabeza = _frase_minimo(m, e, mas_alto_antes(m, casos)) if m else (
        f"No hay un desborde confirmado cerca de esta estación, con fecha y medida. Eso no prueba que no se desborde. {_frase_rojo(e)}")
    texto = _frase_dicho(e) + cabeza + _frase_cruces(k) + _frase_aparte(casos) + _frase_historial(historial) + _frase_cauce(e, m)
    return texto.replace("s.n.m..", "s.n.m.")          # la unidad ya acaba en punto


def _ayudo(h: dict[str, Any] | None) -> bool:
    """¿En esta estación, avisar al 90 % halló de 1981 a 2025 desbordes que el rojo no?"""
    return bool(responde(h) and h and h["al90"]["conRegistro"] > h["alRojo"]["conRegistro"])


def _no_coincide(h: dict[str, Any] | None) -> bool:
    """¿Hubo con qué comparar, y los desbordes de su río no caen en días de mucha agua aquí?"""
    return bool(h and h["placebo"]["p"] is not None and not h["explica"])


def _confianza(e: dict[str, Any], visto: bool, valor: float, historial: dict[str, Any] | None) -> str:
    """Nunca «alta»: sale de un solo desborde o de otros ríos. «baja» si aquí nada la apoya, o si algo la contradice."""
    dicho = e.get("dicho")
    contra = _no_coincide(historial) or bool(dicho and dicho["valor"] < valor)
    return "media" if (visto or _ayudo(historial)) and not contra else "baja"


def propuesta(e: dict[str, Any], casos: list[dict[str, Any]], historial: dict[str, Any] | None) -> dict[str, Any] | None:
    """Desde cuánta agua convendría avisar: el 90 % de aquella con que se desborda.

    Esa es el rojo de hoy, o el menor caudal medido en un desborde confirmado si fue menos. El margen va en los dos casos: con
    el caudal del desborde el agua ya está afuera. Es nuestra y no reemplaza al rojo. Un nivel en metros no tiene 90 %, porque su
    cero es una marca en la regla o el mar: ahí va el nivel del desborde visto, sin margen. Lo que una autoridad dijo sin día no
    pone el número, y baja la confianza (T318).
    """
    rojo, m = _rojo(e), minimo(casos, _rojo(e))
    if rojo is None:
        return None
    visto = m if m and _prueba_menos(m, rojo) else None
    caudal = e["unidad"] == "m³/s"
    if not caudal and not visto:
        return None
    valor = round((PARTE_DEL_ROJO if caudal else 1) * (visto["valor"] if visto else rojo), 2)
    return {"valor": valor, "base": "desborde_visto" if visto else "rojo", "caso": visto["id"] if visto else None,
            "confianza": _confianza(e, visto is not None, valor, historial)}


def ficha(e: dict[str, Any], casos: list[dict[str, Any]], historial: dict[str, Any] | None) -> dict[str, Any]:
    m, k = minimo(casos, _rojo(e)), cruces(casos, _rojo(e))
    return {
        **{c: e[c] for c in ("codigo", "nombre", "rio", "departamento", "unidad", "enVivo", "rojo")},
        "noSirve": e.get("noSirve", []), "dicho": e.get("dicho"), "cauce": e.get("cauce"), "lectura": _lectura(e, m), "desbordeDesde": m["id"] if m else None,
        "propuesta": propuesta(e, casos, historial),
        "enRojo": k, "texto": explica(e, casos, k, historial), "respondeAlCaudal": responde(historial),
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
                     "no quiere decir que no lo haya. La propuesta es de este observatorio, no de la autoridad: avisa antes "
                     "que el rojo de hoy, y no asegura que avise antes del desborde.",
            "fuentes": [FUENTE_CAUDAL, "Umbrales rojos: SENAMHI y ANA, con el enlace de cada uno.",
                        "Caudales, niveles y desbordes: el enlace de cada caso.",
                        "Cuentas de 1981 a 2025: caudales de CAMELS-PE y desbordes de la memoria de desastres de este sitio.",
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
