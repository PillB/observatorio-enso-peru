"""Combustibles, GLP, gas natural y electricidad, cada uno por su lado: qué emergencia de suministro tiene, cómo fue cada día y qué dice OSINERGMIN.

**Nada de esto mide escasez.** No se conoce una fuente pública que diga cuántos grifos están sin producto y que un programa pueda leer: los
inventarios que cada grifo declara a diario van a OSINERGMIN, que muestra en Facilito solo los que tienen. Lo más cercano son dos cosas, y van separadas:

* **Las emergencias que declara el MINEM** (``ext_minem``), por producto. Que no haya una no dice que haya producto: a fines de diciembre de 2026 la prensa
  informó de grifos sin GLP en Arequipa y Tacna, y no hallamos una emergencia de GLP para esos lugares, aparte de la preventiva de todo el país.
* **Las notas de OSINERGMIN y del MINEM** sobre el abastecimiento, con su título sin cambiar. No llevan color ni suman en ningún conteo.

Va en la fila ``combustible:PE``, que ya existe, sin agregar otra::

    "abasto": {"emergencias": {"lista": [{"id": "glp", "nombre": "GLP", "abiertas": [{…}], "dias": {"desde": "2026-11-05", "dias": 1, "valores": [0, …]}}, …],
                               "hasta": "2026-12-26T00:30:00Z", "motivo": null},
               "notas": {"lista": [{…}], "hasta": …, "motivo": …}}

* ``lista`` en ``null``, con su ``motivo``, es que no se pudo leer. Una lista de notas vacía es que se leyó y no hay ninguna de dos semanas.

* ``dias.valores``: en cuántos departamentos había una emergencia al terminar cada día, hasta ayer. ``null`` es «no se sabe», nunca cero: la búsqueda del
  MINEM trajo la norma que termina una emergencia y no la que la empezó, como la que acabó el 21 de diciembre de 2026.
* ``preventiva``: la que se declara en todo el país por lo que El Niño pueda causar. No entra en ``dias``: serían 25 departamentos cada día sin que
  falte nada.
* Cada norma cuenta desde el día en que rige, no desde el que sale: la del 24 de diciembre de 2026 rige «a partir del 25».
* ``causa``: solo si el resumen de la propia norma la dice con palabras que se reconocen. ``null`` no es «sin causa»: hay que leer la norma.
"""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from ..textnorm import fold
from . import ext_minem
from .ext_base import LIMA, Contexto, FuenteCaida, desde_iso, departamentos, horas, iso
from .ext_gobpe import busqueda, entradas

FILA = "combustible:PE"
PRODUCTOS = {"combustibles": "Combustibles líquidos", "glp": "GLP", "gas-natural": "Gas natural", "electricidad": "Electricidad"}
#: Cómo llama ``ext_minem`` a lo que nombra la norma → el producto. El diésel y las gasolinas son combustibles líquidos.
_PRODUCTO = {"gas natural": "gas-natural", "GLP": "glp", "combustibles": "combustibles", "diésel": "combustibles", "gasohol": "combustibles",
             "gasolina": "combustibles", "electricidad": "electricidad"}
#: Una norma que cubre más de lo que dice su resumen en la búsqueda. La R. M. 490-2026 declara la emergencia de combustibles líquidos y GLP.
_CUBRE = {"8840724-490-2026-minem-dm": ("combustibles", "glp")}
#: Las que rigen en todo el país por lo que El Niño pueda causar, y no porque falte algo.
_PREVENTIVAS = frozenset(("8840724-490-2026-minem-dm", "8978220-034-2026-em"))
EL_NINO = "Prevención ante El Niño 2026-2027"
_CAUSAS = ((re.compile(r"\btransito de (?:los )?camiones cisternas?\b"), "Los camiones cisterna no pueden pasar"),
           (re.compile(r"\b(?:oleajes?|cierre de (?:los )?puertos?)\b"), "Puertos cerrados por oleaje"))
_A_PARTIR = re.compile(r"\ba partir del (\d{1,2}) de ([a-z]+) (?:(?:de|del) )?(\d{4})")
#: Más lejos que esto de su publicación, la fecha que trae la norma está mal escrita o es la de otra cosa.
_LEJOS = timedelta(days=60)
#: Ocho semanas, como las series diarias (``ext_serie.DIAS``).
DIAS = 56

ENTIDADES = {"osinergmin": "OSINERGMIN", "minem": "MINEM"}
#: Pasadas dos semanas, una nota ya no dice cómo está el abastecimiento.
DIAS_NOTA, NOTAS_A_LO_MAS = 14, 6
_ABASTO = re.compile(r"\b(?:(?:des)?abastec\w+|suministr\w+|stocks?|existencias|inventarios?|escase\w+|racion\w+|desabastec\w+)\b")
_NOMBRA = {"combustibles": re.compile(r"\b(?:combustibles?|gasolinas?|gasohol(?:es)?|diesel|hidrocarburos)\b"),
           "glp": re.compile(r"\b(?:glp|gas licuado|balon(?:es)? de gas|gas domestico)\b"),
           "gas-natural": re.compile(r"\b(?:gas natural|gnv|gnl|gasoducto)\b"),
           "electricidad": re.compile(r"\b(?:electricidad|energia electrica|sistema electrico)\b")}
#: Una nota que solo se llama «Comunicado» dice de qué trata en su primer párrafo.
_SIN_TITULO = re.compile(r"^\W*comunicado\W*$")
COMIENZO = 300


# --- Emergencias, por producto ---------------------------------------------------------------------------------------------

def _clave(n: dict) -> str:
    return n["enlace"].rsplit("/", 1)[-1]


def productos_de(n: dict) -> tuple[str, ...]:
    """Todos los productos que nombra: «combustibles líquidos y GLP» son dos, y ``ext_minem`` se queda con el primero."""
    texto = fold(n["texto"]).lower()
    nombra = {_PRODUCTO[nombre] for clave, nombre in ext_minem._PRODUCTOS if clave in texto}
    return _CUBRE.get(_clave(n)) or tuple(p for p in PRODUCTOS if p in nombra)


def causa_de(n: dict) -> Optional[str]:
    if _clave(n) in _PREVENTIVAS:
        return EL_NINO
    texto = fold(n["texto"]).lower()
    return next((dice for patron, dice in _CAUSAS if patron.search(texto)), None)


def _dia(hora: datetime) -> date:
    return hora.astimezone(LIMA).date()


def rige_desde(n: dict) -> date:
    """El día en que la norma empieza a valer: el leído a mano, el que dice su resumen o, si no dice ninguno, el de su publicación."""
    if rige := ext_minem._rige(n):
        return rige[0]
    sale, m = _dia(n["hora"]), _A_PARTIR.search(fold(n["texto"]).lower())
    mes = m and next((k for k, x in enumerate(ext_minem._MESES, 1) if re.fullmatch(x, m[2])), None)
    try:
        dicho = date(int(m[3]), mes, int(m[1])) if mes else sale
    except ValueError:  # «30 de febrero»
        return sale
    return dicho if abs(dicho - sale) <= _LEJOS else sale


def _abierta(n: dict, ahora: datetime) -> dict:
    """``desde`` es el día en que empezó a regir y ``hasta``, su último día, o ``null`` si dura hasta que otra norma la termine."""
    desde = rige_desde(n)
    vence = n["vence"] and _dia(n["vence"] - timedelta(seconds=1))
    lugares = list(n["donde"]) or (None if ext_minem._sin_lugar(n) else ["PE"])
    return {"norma": n["titulo"].rstrip("."), "enlace": n["enlace"], "desde": desde.isoformat(),
            "hasta": vence and vence.isoformat(), "lugares": lugares, "causa": causa_de(n), "preventiva": _clave(n) in _PREVENTIVAS,
            "rige": desde <= _dia(ahora)}


def _empieza(dia: date) -> datetime:
    return datetime.combine(dia, datetime.min.time(), LIMA)


def _fin(dia: date) -> datetime:
    return _empieza(dia + timedelta(days=1)) - timedelta(seconds=1)


def _cuantos(abiertas: Iterable[dict], producto: str) -> Optional[int]:
    """Cuántos departamentos distintos tenían ese producto en emergencia. ``None`` si una no dice un lugar que se reconozca."""
    suyas = [n for n in abiertas if producto in productos_de(n) and _clave(n) not in _PREVENTIVAS]
    if any(ext_minem._sin_lugar(n) for n in suyas):
        return None
    return len({d for n in suyas for d in n["donde"] or departamentos()})


def _hace(n: dict) -> str:
    """Qué hace la norma con una emergencia: la declara (o la amplía), la termina o nada."""
    t = fold(n["texto"]).lower()
    if ext_minem._TERMINA.search(t):
        return "termina"
    return "declara" if ext_minem._DECLARA.search(t) or ext_minem._AMPLIA.search(t) else ""


def _de_que(n: dict) -> tuple[Optional[str], tuple[str, ...]]:
    nombre = ext_minem._producto(fold(n["texto"]).lower())
    return nombre and _PRODUCTO[nombre], ext_minem._lugares(n["texto"])


def _la_misma(una: tuple, otra: tuple) -> bool:
    """¿Hablan de la misma emergencia? La que no dice el lugar puede ser cualquiera de su producto."""
    return una == otra or una[0] == otra[0] and not (una[1] and otra[1])


def sin_comienzo(normas: list[dict]) -> list[tuple[dict, str, Optional[date]]]:
    """Las normas que terminan una emergencia que la búsqueda nunca mostró empezar: (la norma, su producto, el último día en que sí se sabía)."""
    out, ultimo, abiertas = [], {}, set()
    for n in (n for n in sorted(reversed(normas), key=lambda n: n["hora"]) if _hace(n)):
        clave = _de_que(n)
        suyas = {k for k in abiertas if _la_misma(k, clave)}
        if _hace(n) == "declara":
            abiertas.add(clave)
        elif clave[0] and not suyas:
            out.append((n, clave[0], ultimo.get(clave)))
        else:
            abiertas -= suyas
        ultimo[clave] = _dia(n["hora"])
    return out


def _no_se_sabe(huerfanas: list[tuple[dict, str, Optional[date]]], producto: str, dia: date) -> bool:
    """¿Ese día pudo haber una emergencia que la búsqueda no mostró? Entre lo último que se supo y la norma que la terminó."""
    return any(p == producto and (not desde or dia > desde) and dia < _dia(n["hora"]) for n, p, desde in huerfanas)


def _ese_dia(normas: list[dict], huerfanas: list, dia: date) -> dict[str, Optional[int]]:
    """Cuántos departamentos tenían cada producto en emergencia al terminar el día, con las normas que ya regían."""
    fin = _fin(dia)
    abiertas = ext_minem.abiertas([n for n in normas if n["hora"] <= fin], fin)
    cuantos = {p: _cuantos(abiertas, p) for p in PRODUCTOS}
    return {p: None if n == 0 and _no_se_sabe(huerfanas, p, dia) else n for p, n in cuantos.items()}


def por_dia(normas: list[dict], hoy: date) -> dict[str, dict]:
    """Cada producto, día por día hasta ayer. Empieza donde empieza la búsqueda: de antes no se sabe."""
    desde = max(hoy - timedelta(days=DIAS), min(_dia(n["hora"]) for n in normas))
    suyas = [{**n, "hora": _empieza(rige_desde(n))} for n in normas if _hace(n)]  # el resto no cambia ninguna
    huerfanas = sin_comienzo(suyas)
    dias = [_ese_dia(suyas, huerfanas, desde + timedelta(days=k)) for k in range((hoy - desde).days)]
    return {p: {"desde": desde.isoformat(), "dias": 1, "valores": [d[p] for d in dias]} for p in PRODUCTOS} if dias else {}


def por_producto(normas: list[dict], ahora: datetime) -> list[dict]:
    abiertas, dias = ext_minem.abiertas(normas, ahora), por_dia(normas, _dia(ahora))
    return [{"id": p, "nombre": nombre, "abiertas": [_abierta(n, ahora) for n in abiertas if p in productos_de(n)], "dias": dias.get(p)}
            for p, nombre in PRODUCTOS.items()]


# --- Notas -----------------------------------------------------------------------------------------------------------------

def habla_de(titulo: str, texto: str = "") -> tuple[str, ...]:
    """Los productos de los que una nota dice algo sobre su abastecimiento, o ninguno. Manda el título: el resto recuerda otras cosas."""
    t = fold(titulo).lower()
    t = fold(texto[:COMIENZO]).lower() if _SIN_TITULO.search(t) else t
    return tuple(p for p, patron in _NOMBRA.items() if patron.search(t)) if _ABASTO.search(t) else ()


def _nota(n: dict, entidad: str) -> dict:
    return {"titulo": n["titulo"], "entidad": entidad, "enlace": n["enlace"], "hora": iso(n["hora"]), "productos": list(habla_de(n["titulo"], n["texto"])),
            "lugares": list(ext_minem._lugares(n["titulo"]))}


def lee_notas(ctx: Contexto) -> tuple[list[dict], list[str]]:
    """(las notas de las dos últimas semanas, la más nueva primero; de qué entidades faltan y por qué)."""
    desde, notas, faltan = ctx.ahora - timedelta(days=DIAS_NOTA), [], []
    for clave, entidad in ENTIDADES.items():
        try:
            suyas = entradas(ctx, f"abasto-notas-{clave}.xml", busqueda("noticias", clave, "abastecimiento"), clave)
        except FuenteCaida as exc:
            faltan.append(f"{entidad} ({exc})")
            continue
        notas += [_nota(n, entidad) for n in suyas if desde <= n["hora"] <= ctx.ahora and habla_de(n["titulo"], n["texto"])]
    return sorted(notas, key=lambda n: n["hora"], reverse=True)[:NOTAS_A_LO_MAS], faltan


# --- En la fila ------------------------------------------------------------------------------------------------------------

def _o_lo_de_antes(memoria: dict, clave: str, ahora: datetime, motivo: str) -> dict:
    """Lo último que se leyó, con su hora y por qué no hay algo más nuevo. Pasadas 72 horas ya no se muestra: ``null``, y no una lista vacía."""
    antes = memoria.get(clave)
    if antes and horas(ahora, desde_iso(antes["hasta"])) <= ext_minem.HORAS_LISTA:
        return {"lista": antes["lista"], "hasta": antes["hasta"], "motivo": motivo}
    return {"lista": None, "hasta": None, "motivo": motivo}


def _emergencias(ctx: Contexto, memoria: dict) -> dict:
    normas = ctx.capas.get("minem-normas")
    if not normas:
        return _o_lo_de_antes(memoria, "emergencias", ctx.ahora, "no llegaron las normas del MINEM")
    memoria["emergencias"] = {"lista": por_producto(normas, ctx.ahora), "hasta": iso(ctx.ahora)}
    return {**memoria["emergencias"], "motivo": None}


def _notas(ctx: Contexto, memoria: dict) -> dict:
    lista, faltan = lee_notas(ctx)
    motivo = f"faltan las notas de {'; '.join(faltan)}" if faltan else None
    if len(faltan) == len(ENTIDADES):
        return _o_lo_de_antes(memoria, "notas", ctx.ahora, motivo)
    if not faltan:
        memoria["notas"] = {"lista": lista, "hasta": iso(ctx.ahora)}
    return {"lista": lista, "hasta": iso(ctx.ahora), "motivo": motivo}


def _avisos(ctx: Contexto, notas: dict) -> list[tuple[str, str]]:
    reciente = ctx.ahora - timedelta(days=ext_minem.DIAS_AVISO)
    perdidas = [("tablero-fila-ilegible", f"la búsqueda del MINEM trae la norma que termina una emergencia y no la que la empezó: {n['titulo']}")
                for n, _, _ in sin_comienzo(ctx.capas.get("minem-normas") or []) if n["hora"] >= reciente]
    return perdidas + ([("tablero-fuente-caida", notas["motivo"])] if notas["motivo"] else [])


def agrega(ctx: Contexto, indicadores: list[dict]) -> list[tuple[str, str]]:
    """Pone ``abasto`` en la fila del país y devuelve lo que hay que avisar a quien mantiene el robot."""
    fila = next((i for i in indicadores if i["id"] == FILA), None)
    if fila is None:
        return [("tablero-fila-ilegible", f"no está la fila {FILA}: el abastecimiento por producto no tiene dónde ir")]
    memoria = ctx.estado.setdefault("abasto", {})
    fila["abasto"] = {"emergencias": _emergencias(ctx, memoria), "notas": _notas(ctx, memoria)}
    return _avisos(ctx, fila["abasto"]["notas"])
