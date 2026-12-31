"""Establecimientos de salud donde la Contraloría encontró que faltan medicinas, vacunas, pruebas o insumos.

Es lo único oficial, abierto y con lugar que se publica cada semana: las existencias por establecimiento (DIGEMID) no
responden a la lectura automática. La Contraloría visita unos pocos: un departamento que no figura es desconocido, no
abastecido. La hora es la de la nota; la visita suele ser de unas semanas antes.

``periodos`` cuenta los lugares distintos en cada periodo del Tablero; las notas que la búsqueda ya no trae salen de la memoria (``ext_dias``).
Dos notas del mismo hospital son un lugar.

Se leen el título y el comienzo de cada nota. Cómo se midió la regla, en ``docs/tablero/externo.md``.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, PERU, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, de_esta_corrida,
                       indicador)
from .ext_dias import dia_de, periodos, recuerda
from .ext_gobpe import busqueda, entradas, identificador
from .ext_serie import TEMPORADA

PAGINA = "https://www.gob.pe/institucion/contraloria/noticias"
CGR = Fuente("contraloria-medicinas", "Contraloría", "Notas de sus visitas a establecimientos de salud", PAGINA,
             "Información pública (Ley N° 27806)", "reporte", 36, "salud")
UNA = Fuente("contraloria-faltantes", CGR.institucion, "Faltantes de medicinas, uno por uno", PAGINA, CGR.licencia, "reporte",
             HORAS_HECHO, "salud")
TERMINOS, DIAS = ("medicamentos", "desabastecimiento"), 30
#: Hasta dónde se lee: el primer párrafo dice el hallazgo; los siguientes, normas y recomendaciones.
COMIENZO = 520
_QUE = r"(?:medicamentos?|medicinas?|vacunas?|farmaceuticos|pruebas rapidas|reactivos|insumos)"
#: «Abastecimiento» solo dice que falta algo si lo acompaña un problema: una visita también puede hallarlo adecuado.
_MAL = r"(?:problemas?|deficiencias?|deficiente|dificultades|restricciones|limitaciones|limitado|insuficiente|inadecuado|retrasos?|demoras?|sin|no)"
_FALTA = re.compile(rf"\b(?:desabastecimiento|{_MAL}(?: \w+){{0,4}} abastecimiento|falta|carecen?|stock insuficiente)\b[^.;]{{0,60}}\b{_QUE}\b")
#: Lo que la visita no encontró: «sin problemas de abastecimiento», «no halló deficiencias en el abastecimiento». «Sin atención por falta de
#: medicamentos» niega la atención, no la falta.
_NIEGA = re.compile(r"\b(?:sin|no (?:se )?(?:encontr|hall|advirti|identific|detect|evidenci|registr|report|present|hay|hubo|exist)\w*)"
                    r"(?: (?!(?:por|ante|debido|causa|tras|y|e|pero)\b)\w+){0,2}? (?:problemas?|deficiencias?|dificultades|restricciones|limitaciones|retrasos?|demoras?|desabastecimiento|falta)\b"
                    r"(?:(?: \w+){0,4} abastecimiento)?")
_SALUD = re.compile(r"\b(?:hospital\w*|centros? de salud|puestos? de salud|establecimientos? de salud|essalud|red de salud)\b")
#: El establecimiento que nombra la nota. Es la misma regla con que cuenta la pantalla (``ESTABLECIMIENTO`` en ``temas.js``), y una prueba las compara.
_ESTABLECIMIENTO = re.compile(r"(?:hospital|red de salud|(?:centro|puesto|establecimiento) de salud|essalud)[^:;,.]*", re.I)
_LUGAR = re.compile(r"^\s*([^.–-]{3,30}?)\s*\.?\s*[–-]")


def _faltante(t: str) -> Optional[re.Match]:
    """Dónde dice que falta algo, sin contar lo que niega. Lo negado se tapa sin mover las demás letras."""
    return _FALTA.search(_NIEGA.sub(lambda m: ";" * len(m[0]), t))


def falta_medicina(titulo: str, texto: str) -> bool:
    """¿La nota cuenta que en un establecimiento de salud faltan medicinas o insumos para atender?"""
    t = fold(f"{titulo}. {texto[:COMIENZO]}").lower()
    return bool(_faltante(t) and _SALUD.search(t))


def _que_falta(titulo: str, texto: str) -> str:
    """Las palabras de la nota que dicen qué falta, si el título no lo dice ya."""
    comienzo = texto[:COMIENZO]
    m = _faltante(fold(comienzo).lower())
    if not m or _faltante(fold(titulo).lower()) or len(fold(comienzo)) != len(comienzo):
        return titulo
    return f"{titulo}: {comienzo[m.start():m.end()]}"


def _donde(texto: str) -> dict:
    """El departamento con que empieza la nota («La Libertad.– La Contraloría…»), o el país si no lo dice."""
    m = _LUGAR.match(texto)
    try:
        return ambito(codigo_dep(re.sub(r"(?i)^lima provincias$", "Lima", m[1].strip()))) if m else dict(PERU)
    except FuenteCaida:
        return dict(PERU)


def _sitio(n: dict) -> str:
    """El lugar que cuenta: su departamento y el establecimiento. Si no lo nombra, la nota es su propio lugar."""
    m = _ESTABLECIMIENTO.search(_que_falta(n["titulo"], n["texto"]))
    return f"{_donde(n['texto'])['codigo']}:{(m[0] if m else identificador(n['enlace'])).strip().lower()}"


def _anota(notas: list[dict]) -> dict[str, dict]:
    """Número de la nota → su día y su lugar, de las publicadas en la temporada."""
    return {identificador(n["enlace"]): {"dia": dia_de(n["hora"]).isoformat(), "lugares": [_sitio(n)]} for n in notas if dia_de(n["hora"]) >= TEMPORADA}


def medicinas(ctx: Contexto) -> Lectura:
    listas = [entradas(ctx, f"contraloria-{t}.xml", busqueda("noticias", "contraloria", t), "contraloria") for t in TERMINOS]
    notas = {n["enlace"]: n for lista in listas for n in lista if falta_medicina(n["titulo"], n["texto"])}
    memoria = ctx.estado[CGR.id] = recuerda(ctx, CGR.id, _anota(list(notas.values())), listas)
    desde = ctx.ahora - timedelta(days=DIAS)
    suyas = sorted((n for n in notas.values() if n["hora"] >= desde), key=lambda n: n["hora"], reverse=True)
    ctx.capas["medicinas"] = (suyas,)
    fila = indicador("medicinas:PE", "salud", f"Notas de la Contraloría sobre faltantes de medicinas en {DIAS} días", "notas", CGR,
                     dict(PERU), len(suyas), ctx.ahora)
    fila["periodos"] = periodos(memoria, dia_de(ctx.ahora))
    return Lectura([fila], ctx.ahora, None, "Visita unos pocos establecimientos: donde no hay nota, no se sabe")


def una_por_una(ctx: Contexto) -> Lectura:
    (suyas,) = de_esta_corrida(ctx, "medicinas", "las notas de la Contraloría")
    out = [indicador(f"medicina-falta:{identificador(n['enlace'])}", "salud", _que_falta(n["titulo"], n["texto"]), "nota", UNA, _donde(n["texto"]), None,
                     min(n["hora"], ctx.ahora), enlace=n["enlace"]) for n in suyas]
    return Lectura(out, ctx.ahora, detalle="La hora es la de la nota, no la de la visita")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(CGR, medicinas), (UNA, una_por_una)]
