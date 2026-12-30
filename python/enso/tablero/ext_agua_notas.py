"""Lo que dicen las notas oficiales de una falta de agua que el registro de SUNASS no muestra, porque su empresa dejó de anotar.

El 29 de diciembre de 2026 el registro no tenía nada de la EPS Grau desde el 11, y el Tablero decía «no se sabe si hay» en Piura. Ese
mismo día cuatro entidades contaban en gob.pe que Piura, Castilla y Veintiséis de Octubre seguían sin su planta de agua.

Solo se buscan notas de los departamentos con una empresa callada (``ext_sunass._calladas``): en los demás manda el registro. Sale el
título, sin cambiarlo, con su entidad, su fecha y su enlace. Una nota no dice las horas del corte: no lleva color ni suma en ningún conteo.
Cómo se midió la regla, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import HORAS_HECHO, Contexto, Fuente, FuenteCaida, Lectura, ambito, de_esta_corrida, indicador
from .ext_gobpe import BASE, busqueda, entradas, identificador
from .ext_sunass import SUNASS

NOTAS = Fuente("agua-notas", "Vivienda, OTASS, ANA, Defensa y EPS Grau", "Notas oficiales sobre el agua donde la empresa no anota sus cortes", f"{BASE}/busquedas?contenido[]=noticias&term=agua+potable",
               SUNASS.licencia, "reporte", HORAS_HECHO, "agua")
#: Las que atienden una falta de agua: quien rige el sector, quien asiste a las empresas, quien maneja los ríos y quien reparte.
ENTIDADES = {"vivienda": "Ministerio de Vivienda", "otass": "OTASS", "ana": "ANA", "mindef": "Ministerio de Defensa"}
#: La empresa que calla en el registro y publica notas en gob.pe, por departamento. Todo lo que atiende está en él: nombra «Talara», no «Piura».
EMPRESAS = {"20": ("epssgrau", "EPS Grau")}
#: Pasada una semana sin una nota nueva, no se sabe si sigue.
DIAS = 7
#: Las más nuevas de cada departamento: cuentan la misma emergencia.
POR_DEPARTAMENTO = 3
#: El primer párrafo dice de qué trata; los siguientes, lo que la entidad hizo en otros lugares.
COMIENZO = 520
_SERVICIO = r"(?:servicio|abastecimiento|suministro|conduccion|distribucion)s?"
_VOLVIO = r"(?:restablec(?:e|en|io|ieron|ido|ida)|restituy(?:e|en|o|eron)|restituid[oa]|recuper(?:a|an|o|aron|ado|ada)|(?:vuelve|volvio|regresa|regreso)(?! a )|repon(?:e|en)|repuso|repusieron|repuest[oa])"
#: «Cisterna», sola y en singular, es el depósito de la casa o de la planta: la que reparte es el camión, o son varias.
_FALTA = re.compile(
    r"\b(?:cortes? (?:\w+ )?(?:de|del) (?:servicio de )?agua|dej\w+ sin (?:servicio de )?agua|sin servicio de agua"
    rf"|(?:suspen|interr|restring|restric)\w+[^.;]{{0,30}}\b(?:el agua potable|{_SERVICIO} de agua)"
    r"|falta de agua|sin agua potable|(?:siguen?|continuan?|llevan?|dias?|semanas?|mes|meses) sin agua|desabastecimiento de agua|dificultades para disponer de agua"
    rf"|(?:normalizar|restablecer|restablecimiento|restituir|restitucion|recuperar|recuperacion)\b[^.;]{{0,60}}\b{_SERVICIO}\b[^.;]{{0,20}}\bagua"
    r"|(?:normalizar|restablecer|recuperar) el agua potable"
    rf"|emergencia que afecta[^.;]{{0,30}}\b{_SERVICIO} de agua"
    r"|(?:camion(?:es)? cisternas?|cisternas) (?:de|con) agua(?! (?:de lluvia|tratada))|(?:camion(?:es)? cisternas?|cisternas)\b[^.;]{0,70}\b(?:abastecer de agua|agua potable)"
    rf"|(?:mientras|no)(?: \w+){{0,2}} {_VOLVIO} (?:el agua|(?:el|la) {_SERVICIO} de agua)"
    r"|(?:repart|distribu|llev|entreg)\w+ agua\b[^.;]{0,20}\bcisternas?|agua potable[^.;]{0,20}\bcisternas?|(?:reparto|distribucion|despacho)[^.;]{0,20}\bpor (?:camiones )?cisternas?"
    r"|(?:ptap|planta de tratamiento de agua potable)\b[^.;]{0,30}\bparaliz\w+|paraliz\w+[^.;]{0,60}\b(?:ptap|planta de tratamiento de agua potable))\b")
#: «Para evitar la falta de agua» y «no hay falta de agua» hablan de lo que no ha pasado; «se logró recuperar el servicio», de lo que ya pasó.
_NO_ES = re.compile(r"\b(?:evit\w*|prev[ei]n\w*|previen\w*|descart\w*|desmient\w*|nieg\w*|riesgo de|(?<!tiempo )(?<!pronto )(?<!antes )(?<!brevedad )posible|eventual|simulacro\w*|(?<!\bno )(?:logro|lograron|culmino|culminaron|concluyo|concluyeron)|no (?:hay|hubo|habra|existe))\b[^.;]{0,30}$")
#: El título dice que el agua ya volvió: la nota no cuenta una falta, aunque después recuerde la que hubo.
_YA = re.compile(rf"\b{_VOLVIO}\b")
#: El título que además dice que en otra parte sigue faltando, o que volvió a medias.
_SIGUE = re.compile(r"\b(?:(?:siguen?|continuan?|aun) sin agua|parcial\w*|progresiv\w*|[1-9]?\d ?%)")
_A_MEDIAS = re.compile(rf"\b{_VOLVIO}\b(?=[^.;]*\b(?:parcial\w*|progresiv\w*|[1-9]?\d ?%))[^.;]{{0,60}}\b(?:{_SERVICIO} de agua|el agua)\b")
#: Lo que vuelve es el agua o su servicio, no un canal.
_LO_QUE_VUELVE = re.compile(rf"\bel agua\b|\b{_SERVICIO} de agua\b")
#: «Mientras se restablece», «aún no se ha restablecido»: todavía no volvió.
_AUN_FALTA = re.compile(r"\b(?:mientras|no|cuando|hasta que)(?: \w+){0,2} $")
#: El agua de los cultivos es otro tema. Se quita antes el nombre del ministerio de la ANA, que va en todas sus notas.
_RIEGO = re.compile(r"\b(?:riego|regantes?|regar|cultivos?|agricol\w*|agricultor\w*|sembrios?)\b")
_MINISTERIO = re.compile(r"desarrollo agrario y riego")
#: El corte a quien no paga no es una falta de agua.
_POR_DEUDA = re.compile(r"\b(?:moros\w*|deud\w*|(?:conexiones|usuarios) inactiv\w*|clandestin\w*)\b")
#: Lugares que llevan el nombre de un departamento y quedan en otro; y Lima como sitio desde donde se escribe o se envía.
_OTRO_LUGAR = re.compile(r"\b(?:san martin de (?:porres|pangoa)|nueva cajamarca|puerto callao|rio amazonas|(?:desde|viajo a) lima)\b|\blima(?=[,.:]* ?(?:\d|[-–—]))")


def _comienzo(titulo: str, texto: str) -> str:
    return fold(f"{titulo}. {texto[:COMIENZO]}").lower()


def _frase(t: str, m: re.Match) -> str:
    """La frase donde aparece: de punto a punto."""
    return re.split(r"[.;]", t[:m.start()])[-1] + re.split(r"[.;]", t[m.start():])[0]


def _ya_volvio(titulo: str) -> bool:
    return not _SIGUE.search(titulo) and any(_LO_QUE_VUELVE.search(_frase(titulo, m)) and not _AUN_FALTA.search(titulo[:m.start()]) for m in _YA.finditer(titulo))


def _de_otra_cosa(t: str, m: re.Match) -> bool:
    """La frase donde aparece habla de riego o cultivos y no de agua potable, o de un corte por deuda."""
    frase = _frase(t, m)
    return bool(_POR_DEUDA.search(frase) or _RIEGO.search(frase) and "potable" not in frase)


def falta_agua(titulo: str, texto: str) -> bool:
    """¿La nota cuenta que en algún lugar falta el agua potable o que se trabaja para que vuelva?"""
    if _ya_volvio(fold(titulo).lower()):
        return False
    t = _MINISTERIO.sub(" ", _comienzo(titulo, texto))
    return any(not _NO_ES.search(t[:m.start()]) and not _de_otra_cosa(t, m) for m in [*_A_MEDIAS.finditer(fold(titulo).lower()), *_FALTA.finditer(t)])


def nombra(departamento: str, titulo: str, texto: str) -> bool:
    return bool(re.search(rf"\b{re.escape(fold(departamento).lower())}\b", _OTRO_LUGAR.sub(" ", _comienzo(titulo, texto))))


def _a_quien(calladas: dict) -> dict[str, tuple[str, Optional[str]]]:
    """{institución: (su nombre, el departamento si es una empresa)}: las cuatro entidades y las empresas que callan."""
    return {**{c: (e, None) for c, e in ENTIDADES.items()}, **{c: (e, d) for d, (c, e) in EMPRESAS.items() if d in calladas}}


def _junta(ctx: Contexto, a_quien: dict) -> tuple[list[dict], list[str]]:
    """(las notas de los últimos días que hablan de una falta de agua, la más nueva primero; las entidades de las que faltan notas)."""
    desde, notas, faltan, cortas = ctx.ahora - timedelta(days=DIAS), [], [], []
    for clave, (entidad, de) in a_quien.items():
        try:
            suyas = entradas(ctx, f"agua-notas-{clave}.xml", busqueda("noticias", clave, "agua potable"), clave)
        except FuenteCaida as exc:
            faltan.append(f"{entidad} ({exc})")
            continue
        if suyas[-1]["hora"] > desde:
            cortas.append(f"{entidad} (su lista no llega a {DIAS} días)")
        notas += [{**n, "entidad": entidad, "de": de} for n in suyas if desde <= n["hora"] <= ctx.ahora and falta_agua(n["titulo"], n["texto"])]
    if len(faltan) == len(a_quien):
        raise FuenteCaida(f"no respondió ninguna entidad: {faltan[0]}")
    return sorted(notas, key=lambda n: n["hora"], reverse=True), faltan + cortas


def _suyas(notas: list[dict], codigo: str, departamento: str) -> list[dict]:
    """Las de su empresa y las que nombran al departamento. Dos entidades publican la misma nota con el mismo título: va una vez, la más nueva."""
    unicas: dict[str, dict] = {}
    for n in notas:
        if n["de"] == codigo or n["de"] is None and nombra(departamento, n["titulo"], n["texto"]):
            unicas.setdefault(fold(n["titulo"]).lower(), n)
    return list(unicas.values())[:POR_DEPARTAMENTO]


def _fila(nota: dict, donde: dict) -> dict:
    """El título entre comillas y, si no la nombra, su entidad."""
    quien = "" if nota["entidad"] in nota["titulo"] else f"{nota['entidad']}: "
    return indicador(f"agua-nota:{donde['codigo']}-{identificador(nota['enlace'])}", "agua", f"{quien}«{nota['titulo']}»", "nota", NOTAS, donde,
                     None, nota["hora"], enlace=nota["enlace"])


def notas_de_agua(ctx: Contexto) -> Lectura:
    de_esta_corrida(ctx, "sunass", "el registro de cortes")
    calladas: dict[str, tuple] = ctx.capas["sunass-calladas"]
    if not calladas:
        return Lectura([], ctx.ahora, None, "Todas las empresas anotan sus cortes: no hizo falta buscar notas")
    notas, faltan = _junta(ctx, _a_quien(calladas))
    filas = [_fila(n, donde) for d in sorted(calladas) for donde in [ambito(d)] for n in _suyas(notas, d, donde["nombre"])]
    aviso: Optional[str] = f"faltan notas de {'; '.join(faltan)}" if faltan else None
    return Lectura(filas, ctx.ahora, None, f"Notas de los últimos {DIAS} días sobre {', '.join(ambito(d)['nombre'] for d in sorted(calladas))}. Que no haya una no prueba que haya agua"
                   + (f". Hoy {aviso}" if aviso else ""), [("tablero-fuente-caida", aviso)] if aviso else [])


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(NOTAS, notas_de_agua)]
