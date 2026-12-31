"""Emergencias de abastecimiento de combustibles, gas y electricidad declaradas por el MINEM y todavía abiertas.

El MINEM declara en emergencia el suministro cuando los camiones cisterna no pueden llegar o los puertos cierran, y dicta
otra norma cuando termina. Aquí se emparejan las dos, y una ampliación mueve el plazo de la que amplía. Una declaratoria no dice que ya no haya gas: dice que el MINEM
reconoce que el suministro está en riesgo y autoriza a priorizar a los hogares.

No cubre la escasez de un grifo o de una ciudad sin declaratoria (Puerto Maldonado, 16-12-2026): eso solo lo cuentan la
prensa y las notas de OSINERGMIN, y se registra a mano.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from .ext_base import (HORAS_HECHO, LIMA, PERU, UN_ANIO, Contexto, Fuente, FuenteCaida, Lectura, ambito, de_esta_corrida, departamentos,
                       desde_iso, horas, indicador, iso)
from .ext_gobpe import busqueda, entradas, identificador

URL = busqueda("normas", "minem", "emergencia suministro")
PAGINA = "https://www.gob.pe/institucion/minem/normas-legales"
MINEM = Fuente("minem-emergencias", "MINEM", "Emergencias de suministro de combustibles, gas y electricidad", PAGINA,
               "Información pública (Ley N° 27806)", "reporte", 36, "transporte")
UNA = Fuente("minem-emergencia", MINEM.institucion, "Emergencias de suministro, una por una", PAGINA, MINEM.licencia, "reporte",
             HORAS_HECHO, "transporte")

_PRODUCTOS = (("gas natural", "gas natural"), ("glp", "GLP"), ("gas licuado", "GLP"), ("combustibles", "combustibles"),
              ("diesel", "diésel"), ("gasohol", "gasohol"), ("gasolina", "gasolina"),
              ("sistema electrico nacional", "electricidad"), ("sistema electrico interconectado nacional", "electricidad"))
_DECLARA = re.compile(r"^(?:decreto supremo que declara|declarar) en (?:situacion de )?emergencia\b")
_TERMINA = re.compile(r"^disponer la terminacion de la declaratoria de emergencia\b")
_AMPLIA = re.compile(r"^(?:ampliar|prorrogar|extender|disponer la (?:ampliacion|prorroga|extension))\b.*\bemergencia\b")
#: Una norma que parece cambiar una emergencia. Las que solo la citan (activar el racionamiento, calificar un hecho) no.
_CAMBIA = re.compile(r"^(?:declarar en|disponer|modificar|ampliar|prorrogar|extender|precisar|rectificar|suspender|levantar|dejar sin efecto)\b.*\bemergencia\b")
#: Desde y hasta cuándo rige una norma que en la búsqueda no lo dice, leído de su texto oficial: primer y último día.
#: La R. M. 490-2026 rige «hasta ocho (8) meses, contado a partir del día siguiente de la publicación», que fue el 18/11/2026.
_RIGE = {"8978220-034-2026-em": (date(2027, 1, 1), date(2027, 5, 31)), "8840724-490-2026-minem-dm": (date(2026, 11, 19), date(2027, 7, 18))}
#: Cuántas horas se siguen listando las emergencias si la búsqueda no responde.
HORAS_LISTA = 72
#: Durante cuántos días se avisa de una norma que no se entendió.
DIAS_AVISO = 7
#: Dónde rige una concesión que la norma nombra sin decir sus departamentos. Sur Oeste: D. S. N° 019-2023-EM.
_CONCESION = {"concesion sur oeste": ("04", "18", "23")}
#: Lo que dice una norma que rige en todo el país. Sin esto ni un lugar reconocido, el lugar no se sabe: no es «todo el Perú».
_NACIONAL = re.compile(r"\b(?:nivel nacional|sistema electrico (?:interconectado )?nacional|mercado interno|todo el (?:pais|territorio))\b")
_DIAS = re.compile(r"\((\d{1,3})\) dias")
_HASTA = re.compile(r"\b(?:al|hasta el) (\d{1,2}) de ([a-z]+) (?:de|del) (\d{4})")
_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "se[pt]*iembre", "octubre", "noviembre",
          "diciembre")


def _producto(t: str) -> Optional[str]:
    """El primero que nombra la norma: las de gas natural hablan más adelante de otros combustibles."""
    hallados = [(t.find(clave), nombre) for clave, nombre in _PRODUCTOS if clave in t]
    return min(hallados)[1] if hallados else None


def _donde(t: str) -> tuple[str, ...]:
    for frase, codigos in _CONCESION.items():
        if frase in t:
            return codigos
    nombres = {c: fold(ambito(c)["nombre"]).lower() for c in departamentos()}
    return tuple(c for c, n in nombres.items() if re.search(rf"\b{n}\b", t))


def _lugares(texto: str) -> tuple[str, ...]:
    """Los departamentos que nombra la norma o, si nombra solo una ciudad («en Iquitos»), los de esa ciudad."""
    from ..geo import locate_item

    t = fold(texto).lower()
    if (donde := _donde(t)) or _NACIONAL.search(t):
        return donde
    lugares = (locate_item({"title": texto}) or {}).get("places", [])
    return tuple(sorted({str(p["code"])[:2] for p in lugares if p.get("code")}))


def _sin_lugar(n: dict) -> bool:
    return not n["donde"] and not _NACIONAL.search(fold(n["texto"]).lower())


def _rige(n: dict) -> Optional[tuple[date, date]]:
    return _RIGE.get(n["enlace"].rsplit("/", 1)[-1])


def _empezo(n: dict, ahora: datetime) -> bool:
    """¿Ya rige? Una norma que no dice desde cuándo rige desde que sale."""
    rige = _rige(n)
    return not rige or ahora.astimezone(LIMA).date() >= rige[0]


def _vence(n: dict, t: str) -> Optional[datetime]:
    if plazo := _rige(n):
        return datetime.combine(plazo[1], datetime.min.time(), LIMA) + timedelta(days=1)
    return _termino(t, n["hora"])


def _termino(t: str, desde: datetime) -> Optional[datetime]:
    """Cuándo vence, si la propia norma lo dice. Si no, sigue abierta hasta que otra la termine."""
    if m := _DIAS.search(t):
        return desde + timedelta(days=int(m[1]))
    if m := _HASTA.search(t):
        mes = next((k for k, x in enumerate(_MESES, 1) if re.fullmatch(x, m[2])), None)
        if mes:
            return datetime.combine(date(int(m[3]), mes, int(m[1])), datetime.min.time(), LIMA) + timedelta(days=1)
    return None


def _dia(hora: datetime) -> str:
    return f"{hora.astimezone(LIMA):%d/%m/%Y}"


def _ampliada(out: dict[tuple, dict], clave: tuple, t: str, hora: datetime) -> Optional[tuple]:
    """Mueve el plazo de la emergencia que amplía y devuelve su clave. Si la norma no dice el lugar, es la única abierta de ese
    producto; si hay varias o ninguna, no se adivina. Los días se suman al plazo anterior. Su hora pasa a ser la de la ampliación,
    que confirma que sigue, y ``desde`` guarda el día de la declaratoria."""
    suyas = [clave] if clave in out else [k for k in out if k[0] == clave[0] and not clave[1]]
    if len(suyas) != 1:
        return None
    previa = out[suyas[0]]
    out[suyas[0]] = {**previa, "hora": hora, "desde": previa.get("desde") or _dia(previa["hora"]), "vence": _termino(t, max(hora, previa["vence"] or hora))}
    return suyas[0]


def _pudo_ser(k: tuple, producto: Optional[str], donde: tuple) -> bool:
    """¿La norma puede hablar de la emergencia ``k``? Lo que una de las dos no dice no las separa."""
    return producto in (k[0], None) and (not donde or not k[1] or bool(set(donde) & set(k[1])))


def _termina(out: dict[tuple, dict], clave: tuple, hora: datetime) -> bool:
    """Cierra la emergencia que la norma termina: la de su producto y lugar o, si no dice el lugar, la única abierta de ese
    producto. ``False`` si pudo ser una de las abiertas y no se sabe cuál. Si no queda ninguna, terminó una anterior."""
    if out.pop(clave, None):
        return True
    siguen = [k for k, n in out.items() if not n["vence"] or n["vence"] > hora]
    pueden = [k for k in siguen if _pudo_ser(k, *clave)]
    if len(pueden) == 1 and clave[0] and not clave[1]:
        out.pop(pueden[0])
        return True
    return not pueden


def _aplica(out: dict[tuple, dict], n: dict) -> bool:
    """Lo que la norma cambia en las emergencias abiertas. ``False`` si parece cambiar una y no se entendió cuál."""
    t = fold(n["texto"]).lower()
    clave = (_producto(t), _lugares(n["texto"]))
    if _TERMINA.search(t):
        return _termina(out, clave, n["hora"])
    if _AMPLIA.search(t) and _ampliada(out, clave, t, n["hora"]):
        return True
    if clave[0] and (_DECLARA.search(t) or _AMPLIA.search(t) and clave[1]):  # la que amplía puede ser más vieja que la búsqueda
        out[clave] = {**n, "producto": clave[0], "donde": clave[1], "vence": _vence(n, t)}
        return True
    return not _CAMBIA.search(t) or "electric" in t


def _recorre(normas: list[dict]) -> tuple[dict[tuple, dict], list[dict]]:
    """(las emergencias que quedan, las normas que no se entendieron), de la norma más vieja a la más nueva."""
    out: dict[tuple, dict] = {}
    # Del mismo día, la búsqueda da primero la más nueva.
    dudas = [n for n in sorted(reversed(normas), key=lambda n: n["hora"]) if not _aplica(out, n)]
    return out, dudas


def abiertas(normas: list[dict], ahora: datetime) -> list[dict]:
    """Las declaratorias sin una terminación posterior del mismo producto en el mismo lugar, ni plazo vencido."""
    return sorted((n for n in _recorre(normas)[0].values() if not n["vence"] or n["vence"] > ahora), key=lambda n: n["hora"], reverse=True)


def avisos(normas: list[dict], ahora: datetime) -> list[tuple[str, str]]:
    quedan, dudas = _recorre(normas)
    casos = [(n, "no se entendió") for n in dudas] + [(n, "no dice un lugar que se reconozca") for n in quedan.values() if _sin_lugar(n)]
    return [("tablero-fila-ilegible", f"una norma del MINEM sobre una emergencia {que}: {n['titulo']}")
            for n, que in casos if ahora - n["hora"] <= timedelta(days=DIAS_AVISO)]


def _guarda(ctx: Contexto, suyas: list[dict]) -> None:
    ctx.estado["minem"] = {"leido": iso(ctx.ahora), "abiertas": [
        {**n, "hora": iso(n["hora"]), "vence": n["vence"] and iso(n["vence"]), "donde": list(n["donde"])} for n in suyas]}


def _de_antes(ctx: Contexto, exc: FuenteCaida) -> Lectura:
    """Si hoy la búsqueda no responde, las que seguían abiertas en la última lectura, con esa fecha: una emergencia no termina
    porque falte una lectura. Pasados tres días ya no se listan."""
    guardado = ctx.estado.get("minem")
    if not guardado or horas(ctx.ahora, desde_iso(guardado["leido"])) > HORAS_LISTA:
        raise exc
    leido = desde_iso(guardado["leido"])
    todas = [{**n, "hora": desde_iso(n["hora"]), "vence": n["vence"] and desde_iso(n["vence"])} for n in guardado["abiertas"]]
    suyas = [n for n in todas if not n["vence"] or n["vence"] > ctx.ahora]
    tarde = f"La última lectura de sus normas es del {leido.astimezone(LIMA):%d/%m}"
    ctx.capas["minem"] = suyas, tarde, leido
    return Lectura([_conteo(suyas, ctx.ahora, leido, tarde)], leido, None, tarde, [("tablero-fuente-caida", f"no llegaron las normas del MINEM: {exc}")])


def _conteo(suyas: list[dict], ahora: datetime, hasta: datetime, tarde: Optional[str] = None) -> dict:
    """Las que ya rigen. La que empieza otro día sale en la lista, con su fecha, y todavía no cuenta."""
    n = sum(_empezo(x, ahora) for x in suyas)
    return indicador("combustible:PE", "transporte", "Emergencias abiertas de suministro de combustibles, gas o electricidad", "declaratorias", MINEM,
                     dict(PERU), n, hasta, atrasado=tarde)


def emergencias(ctx: Contexto) -> Lectura:
    try:
        normas = entradas(ctx, "minem-emergencias.xml", URL, "minem")
    except FuenteCaida as exc:
        return _de_antes(ctx, exc)
    ctx.capas["minem-normas"] = normas  # para verlas por producto y por día (``ext_abasto``)
    suyas = abiertas(normas, ctx.ahora)
    _guarda(ctx, suyas)
    ctx.capas["minem"] = suyas, None, ctx.ahora
    return Lectura([_conteo(suyas, ctx.ahora, ctx.ahora)], ctx.ahora, None, "Cuenta declaratorias del MINEM sin terminar, no grifos sin producto", avisos(normas, ctx.ahora))


def _cuando(n: dict, ahora: datetime) -> tuple[datetime, str]:
    """(la hora del hecho, lo que hay que decir de ella). Una de hace más de un año queda en un año y su texto da la verdadera."""
    hora = min(max(n["hora"], ahora - UN_ANIO), ahora)
    if n.get("desde"):
        return hora, f" (declarada el {n['desde']} y ampliada el {_dia(n['hora'])})"
    return hora, f" (declarada el {_dia(n['hora'])})" if hora > n["hora"] else ""


def _plazo(n: dict) -> str:
    rige = _rige(n)
    return f" (rige del {rige[0]:%d/%m/%Y} al {rige[1]:%d/%m/%Y})" if rige else ""


def _filas(n: dict, ahora: datetime, tarde: Optional[str]) -> list[dict]:
    hora, nota = _cuando(n, ahora)
    nombre = f"Suministro de {n['producto']} en emergencia, {n['titulo'].rstrip('.')}{_plazo(n)}{' (lugar no precisado)' * _sin_lugar(n)}{nota}"
    lugares = [ambito(c) for c in n["donde"]] or [dict(PERU)]
    familia = "emergencia-suministro" if _empezo(n, ahora) else "emergencia-anunciada"
    return [indicador(f"{familia}:{identificador(n['enlace'])}-{d['codigo']}", "transporte", nombre, "declaratoria", UNA, d, None,
                      hora, enlace=n["enlace"], atrasado=tarde) for d in lugares]


def una_por_una(ctx: Contexto) -> Lectura:
    suyas, tarde, leido = de_esta_corrida(ctx, "minem", "las normas del MINEM")
    return Lectura([f for n in suyas for f in _filas(n, ctx.ahora, tarde)], leido, detalle=tarde or "La hora es la de la norma o, si se amplió, la de su última ampliación")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MINEM, emergencias), (UNA, una_por_una)]
