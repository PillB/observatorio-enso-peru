"""Lugares donde el Estado llevó, o anunció que llevará, alimentos por la emergencia: notas del PAE, del INDECI y del MIDIS.

Ninguna institución publica qué zonas se quedaron sin comida. Esto es lo más cercano que se puede leer cada día, y dice otra cosa: a
dónde va la ayuda. **Un lugar que no figura es desconocido**: puede no necesitarla o puede no haberla recibido.

* Se leen la búsqueda de gob.pe y el texto de cada nota. Cuenta la que tiene una frase donde se entregan, envían, reciben o anuncian
  alimentos. El desayuno escolar de siempre, los kits de cocina o los de higiene, no.
* El INDECI solo atiende emergencias: basta con que la nota nombre una. El PAE y el MIDIS dan de comer todo el año: de ellos, esa frase o la de al
  lado tiene que nombrar a los afectados.
* El lugar es el que dice la nota; si solo nombra el departamento, se dice el departamento. Dos notas del mismo lugar son un lugar.

Cómo se midió la regla, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Callable, Iterable

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, Contexto, Fuente, Lectura, ambito, de_esta_corrida, indicador)
from .ext_gobpe import busqueda, entradas, identificador
from .ext_serie import TEMPORADA

PAGINA = "https://www.gob.pe/institucion/pae/noticias"
AYUDA = Fuente("ayuda-alimentaria", "PAE, INDECI y MIDIS", "Notas sobre alimentos para los afectados", PAGINA,
               "Información pública (Ley N° 27806)", "reporte", 36, "alimentos")
UNA = Fuente("ayuda-alimentaria-lugares", AYUDA.institucion, "Alimentos para los afectados, lugar por lugar", PAGINA, AYUDA.licencia, "reporte",
             HORAS_HECHO, "alimentos")
#: (institución en gob.pe, lo que se busca). Con una sola búsqueda del INDECI faltan notas: no todas dicen «alimentos».
BUSQUEDAS = (("pae", "canastas"), ("indeci", "alimentos"), ("indeci", "donaciones"), ("midis", "alimentos"))
DIAS = 30
#: Los periodos del Tablero que se cuentan en días; el otro va desde el 1 de noviembre. Los dos incluyen el día de hoy.
PERIODOS = {"mes": 28, "semana": 7}
#: Hasta dónde se lee una nota. Un discurso largo nombra de todo.
TEXTO = 3000
#: Hasta dónde se busca el lugar si el título no lo dice: más abajo salen los almacenes y las autoridades de otros sitios.
COMIENZO = 900
#: Se quitan antes de buscar: nombran alimentos y no son comida que se reparte por una emergencia.
_OTRA_COSA = re.compile(r"\b(?:programa(?: nacional)? (?:mundial )?de (?:alimentos|alimentacion escolar|complementacion alimentaria)"
                        r"|(?:bienes |productos |donaciones )?no alimentari\w+|comites? de alimentacion escolar|manipulacion segura de alimentos"
                        r"|alimentos (?:escolares|saludables)|(?:respuesta|seguridad) alimentaria)\b")
_COMIDA = re.compile(r"\b(?:alimentos?|alimentari[oa]s?|viveres|canastas|raci(?:on|ones)|almuerzos)\b")
_LLEVA = re.compile(r"\b(?:entreg\w+|envi(?:o|os|a|ar|aron|ara|ado|ados|ando)|traslad\w+|distribu\w+|moviliz\w+"
                    r"|don(?:o|a|aron|ado|ados|ada|adas|acion|aciones|ativo|ativos)|recib\w+|brind\w+|llev\w+|llegar\w*|reparti\w+|comprend\w+|consist\w+"
                    r"|conformad\w+|corresponden|inclu(?:ye|yen|yo|yeron)|adquirir\w*|prepararan|atendera|ayuda)\b")
#: La frase que da un consejo («se recomienda llevar agua y alimentos ligeros»), habla de lo que podría pasar, de un curso o de otro programa.
_NO_CUENTA = re.compile(r"\b(?:recomiend\w+|se aconseja|posibilidad|se plantea|en caso|que resulten|se preve|recursos para adquirir|curso|almacenamiento y distribucion|tuberculosis|tbc)\b")
_EL_NINO = r"ante el (?:fenomeno )?(?:de )?(?:el )?nino"
_EMERGENCIA = re.compile(r"\b(?:afectad\w+(?! por (?:la )?tuberculosis)|damnificad\w+|emergencias?|desastres?|decreto de urgencia|sismo|huaicos?|inundaci\w+"
                         rf"|lluvias|heladas|{_EL_NINO})\b")
_AFECTADOS = re.compile(rf"\b(?:ayuda humanitaria|afectad[oa]s?(?! por (?:la )?tuberculosis)|damnificad[oa]s?|decreto de urgencia|{_EL_NINO})\b")
_DE_ESCUELA = re.compile(r"\b(?:escolar(?:es)?|estudiantes|escuelas|colegios|instituciones educativas|cae|usuari[oa]s)\b")


def _para_afectados(frases: list[str], k: int) -> bool:
    """En una nota del PAE o del MIDIS: la frase nombra a los afectados, o lo hace la de al lado y ella no habla de la escuela."""
    if _AFECTADOS.search(frases[k]):
        return True
    return not _DE_ESCUELA.search(frases[k]) and bool(_AFECTADOS.search(". ".join(frases[max(0, k - 1):k + 2])))


def lleva_alimentos(titulo: str, texto: str, institucion: str) -> bool:
    """¿La nota cuenta que hay alimentos para la gente que afectó la emergencia?"""
    todo = _OTRA_COSA.sub(";", fold(f"{titulo}. {texto[:TEXTO]}").lower())
    frases = todo.split(". ")
    reparten = [k for k, f in enumerate(frases) if _COMIDA.search(f) and _LLEVA.search(f) and not _NO_CUENTA.search(f)]
    if institucion == "indeci":
        return bool(reparten and _EMERGENCIA.search(todo))
    return any(_para_afectados(frases, k) for k in reparten)


def _nombrados(titulo: str, texto: str = "") -> list[str]:
    from ..geo import locate_item

    lugar = locate_item({"title": titulo, "summary": texto}) or {}
    return [p["code"] for p in lugar.get("places") or []]


def _departamentos(codigos: Iterable[str]) -> set[str]:
    return {c[:2] for c in codigos}


def lugares(titulo: str, texto: str) -> list[str]:
    """Los distritos que nombra la nota, de los departamentos de su título. Un departamento del título sin distrito nombrado va entero, y si
    el título no dice ninguno, los del texto cuando no hay distrito. Vacío si no dice dónde."""
    deps = _departamentos(_nombrados(titulo))
    todos = [c for c in _nombrados(titulo, texto[:COMIENZO]) if not deps or c[:2] in deps]
    distritos = {c for c in todos if len(c) == 6}
    enteros = deps if deps or distritos else _departamentos(todos)
    return sorted(distritos | (enteros - _departamentos(distritos)))


def _sin_repetir(codigos: set[str]) -> set[str]:
    """Sin los departamentos que ya tienen un distrito nombrado."""
    return codigos - _departamentos(c for c in codigos if len(c) == 6)


def _por_lugar(notas: list[dict]) -> dict[str, dict]:
    """Lugar → su nota más nueva. Un departamento que ya tiene un distrito nombrado no se repite."""
    out: dict[str, dict] = {}
    for n in sorted(notas, key=lambda n: n["hora"], reverse=True):
        for codigo in lugares(n["titulo"], n["texto"]):
            out.setdefault(codigo, n)
    return {c: out[c] for c in _sin_repetir(set(out))}


def _dia(hora: datetime) -> date:
    return hora.astimezone(LIMA).date()


def _anota(suyas: dict[str, dict]) -> dict[str, dict]:
    """Número de la nota → su día y sus lugares, de las publicadas en la temporada."""
    return {identificador(e): {"dia": _dia(n["hora"]).isoformat(), "lugares": lugares(n["titulo"], n["texto"])} for e, n in suyas.items() if _dia(n["hora"]) >= TEMPORADA}


def _alcance(listas: list[list[dict]]) -> tuple[set[str], str]:
    """(los números de lo que traen las búsquedas, el primer día que cubren todas). Del día de la más vieja de una pueden faltar otras: se cuenta desde el siguiente."""
    return {identificador(n["enlace"]) for lista in listas for n in lista}, (max(_dia(lista[-1]["hora"]) for lista in listas) + timedelta(days=1)).isoformat()


def _recuerda(ctx: Contexto, suyas: dict[str, dict], listas: list[list[dict]]) -> dict:
    """La memoria: ``notas``, el día y los lugares de cada nota que cuenta, y ``desde``, el primer día sin huecos. Cada búsqueda trae solo sus últimas
    notas: las que ninguna trae ya salen de aquí. Las demás valen como se acaban de leer, así un arreglo de la regla corrige también lo guardado."""
    antes, inicio, (vistas, tope) = ctx.estado.get(AYUDA.id) or {}, TEMPORADA.isoformat(), _alcance(listas)
    sigue = bool(antes) and tope <= antes["leido"]
    viejas = {k: n for k, n in antes["notas"].items() if inicio <= n["dia"] < tope and k not in vistas} if sigue else {}
    return {"leido": _dia(ctx.ahora).isoformat(), "desde": min(antes["desde"], tope) if sigue else tope, "notas": {**viejas, **_anota(suyas)}}


def _periodo(memoria: dict, inicio: date, hoy: date) -> dict:
    """Cuántos lugares distintos hubo: se cuenta otra vez en cada periodo, porque el mismo lugar sale en varios. Si lo leído empieza después, es un mínimo."""
    desde = max(inicio.isoformat(), memoria["desde"])
    donde = _sin_repetir({c for n in memoria["notas"].values() if n["dia"] >= desde for c in n["lugares"]})
    return {"valor": len(donde), "desde": desde, "hasta": hoy.isoformat(), **({"minimo": True} if desde > inicio.isoformat() else {})}


def ayuda(ctx: Contexto) -> Lectura:
    listas = [(institucion, entradas(ctx, f"alimentos-{institucion}-{t}.xml", busqueda("noticias", institucion, t), institucion)) for institucion, t in BUSQUEDAS]
    notas = {n["enlace"]: n for institucion, lista in listas for n in lista if lleva_alimentos(n["titulo"], n["texto"], institucion)}
    ctx.estado[AYUDA.id] = memoria = _recuerda(ctx, notas, [lista for _, lista in listas])
    desde, hoy = ctx.ahora - timedelta(days=DIAS), _dia(ctx.ahora)
    suyas = [n for n in notas.values() if n["hora"] >= desde]
    donde = _por_lugar(suyas)
    ctx.capas["ayuda-alimentaria"] = (donde,)
    fila = indicador("ayuda-alimentos:PE", "alimentos", f"Lugares con alimentos para los afectados, entregados o anunciados en {DIAS} días", "lugares", AYUDA,
                     dict(PERU), len(donde), ctx.ahora)
    inicios = {"temporada": TEMPORADA, **{p: hoy - timedelta(days=dias - 1) for p, dias in PERIODOS.items()}}
    fila["periodos"] = {p: _periodo(memoria, inicio, hoy) for p, inicio in inicios.items()}
    return Lectura([fila], ctx.ahora, None, f"{len(suyas)} notas oficiales. Dice a dónde va la ayuda, no dónde falta comida: de un lugar que no figura, no se sabe")


def lugar_por_lugar(ctx: Contexto) -> Lectura:
    (donde,) = de_esta_corrida(ctx, "ayuda-alimentaria", "las notas de la ayuda alimentaria")
    out = [indicador(f"ayuda-alimento:{codigo}", "alimentos", n["titulo"], "nota", UNA, ambito(codigo), None, min(n["hora"], ctx.ahora), enlace=n["enlace"])
           for codigo, n in sorted(donde.items())]
    return Lectura(out, ctx.ahora, detalle="La hora es la de la nota, no la de la entrega")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(AYUDA, ayuda), (UNA, lugar_por_lugar)]
