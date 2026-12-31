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

* ``lista`` en ``null``, con su ``motivo``, es que no se pudo leer, o que se leyó una sola vez y no se puede comprobar que llegó entera. Una lista de notas
  vacía es que se leyó y no hay ninguna de dos semanas.

* ``dias.valores``: en cuántos departamentos había una emergencia al terminar cada día, hasta ayer. ``null`` es «no se sabe», nunca cero: la búsqueda del
  MINEM trajo la norma que termina una emergencia y no la que la empezó, como la que acabó el 21 de diciembre de 2026.
* ``preventiva``: la que se declara en todo el país por lo que El Niño pueda causar. No entra en ``dias``: serían 25 departamentos cada día sin que
  falte nada.
* Cada norma cuenta desde el día en que rige, no desde el que sale: la del 24 de diciembre de 2026 rige «a partir del 25».
* ``causa``: solo si el resumen de la propia norma la dice con palabras que se reconocen. ``null`` no es «sin causa»: hay que leer la norma.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Optional

from ..textnorm import fold
from . import ext_minem
from .ext_abasto_plazos import PRODUCTOS, Cuenta, Plazo, cuenta, dia_de, en_un_dia, nombre_de
from .ext_base import Contexto, FuenteCaida, departamentos, desde_iso, horas, iso
from .ext_gobpe import busqueda, entradas

FILA = "combustible:PE"
CONTRATO = Path(__file__).resolve().parents[3] / "docs/tablero/contrato/externo.schema.json"
EL_NINO = "Prevención ante El Niño 2026-2027"
_CAUSAS = ((re.compile(r"\btransito de (?:los )?camiones cisternas?\b"), "Los camiones cisterna no pueden pasar"),
           (re.compile(r"\b(?:oleajes?|cierre de (?:los )?puertos?)\b"), "Puertos cerrados por oleaje"))
#: Ocho semanas, como las series diarias (``ext_serie.DIAS``).
DIAS = 56

ENTIDADES = {"osinergmin": "OSINERGMIN", "minem": "MINEM"}
#: Pasadas dos semanas, una nota ya no dice cómo está el abastecimiento.
DIAS_NOTA, NOTAS_A_LO_MAS = 14, 6
_ABASTO = re.compile(r"\b(?:(?:des)?abastec\w+|suministr\w+|stocks?|existencias|inventarios?|escase\w+|racion\w+|(?:servicio|fluido) electrico)\b")
#: El combustible adulterado o de contrabando es otro tema, aunque la nota diga «suministro».
_OTRO_TEMA = re.compile(r"\b(?:adultera\w+|contrabando)\b")
_SOLO_GAS = re.compile(r"\bgas\b")
_NOMBRA = {"combustibles": re.compile(r"\b(?:combustibles?|gasolinas?|gasohol(?:es)?|diesel|hidrocarburos|petroleo)\b"),
           "glp": re.compile(r"\b(?:glp|gas licuado|balon(?:es)? de gas|gas domestico)\b"),
           "gas-natural": re.compile(r"\b(?:gas natural|gnv|gnl|gasoducto)\b"),
           "electricidad": re.compile(r"\b(?:electricidad|energia|luz|(?:sistema|suministro|servicio|fluido) electrico)\b")}
#: Una nota que solo se llama «Comunicado» dice de qué trata en su primer párrafo.
_SIN_TITULO = re.compile(r"^\W*comunicado\W*$")
COMIENZO, LARGO = 300, 400


# --- Emergencias, por producto ---------------------------------------------------------------------------------------------

def causa_de(p: Plazo) -> Optional[str]:
    if p.preventiva:
        return EL_NINO
    texto = fold(p.norma["texto"]).lower()
    return next((dice for patron, dice in _CAUSAS if patron.search(texto)), None)


def _lugares(p: Plazo) -> Optional[list[str]]:
    if p.lugares is None:
        return None
    return ["PE"] if p.lugares == frozenset(departamentos()) else sorted(p.lugares)


def _abierta(p: Plazo, hoy: date) -> dict:
    return {"norma": nombre_de(p.norma), "enlace": p.norma["enlace"], "desde": p.desde and p.desde.isoformat(), "hasta": p.hasta and p.hasta.isoformat(),
            "lugares": _lugares(p), "causa": causa_de(p), "preventiva": p.preventiva, "rige": p.visto <= hoy}


def por_dia(c: Cuenta, desde: date, hoy: date) -> dict[str, dict]:
    """Cada producto, día por día hasta ayer. ``desde``: el primer día que cubren las normas leídas. De antes no se sabe."""
    primero = max(hoy - timedelta(days=DIAS), desde)
    dias = [primero + timedelta(days=k) for k in range((hoy - primero).days)]
    return {p: {"desde": primero.isoformat(), "dias": 1, "valores": [en_un_dia(c, p, d) for d in dias]} for p in PRODUCTOS} if dias else {}


def por_producto(normas: list[dict], ahora: datetime, leido: Optional[datetime] = None) -> list[dict]:
    """``leido``: cuándo se leyeron, si no fue ahora. Un plazo que venció después ya no sale, y la serie llega hasta donde se sabía."""
    c, hoy = cuenta(normas), dia_de(ahora)
    dias = por_dia(c, min(dia_de(n["hora"]) for n in normas), dia_de(leido or ahora))
    abiertas = sorted((p for p in c.plazos if p.hasta is None or p.hasta >= hoy), key=lambda p: p.visto, reverse=True)
    return [{"id": k, "nombre": nombre, "abiertas": [_abierta(p, hoy) for p in abiertas if p.producto == k], "dias": dias.get(k)}
            for k, nombre in PRODUCTOS.items()]


# --- Notas -----------------------------------------------------------------------------------------------------------------

def _de_que(t: str) -> tuple[str, ...]:
    """«Gas» a secas puede ser cualquiera de los dos: va en ambos, con su título a la vista."""
    return tuple(p for p, patron in _NOMBRA.items() if patron.search(t)) or (("glp", "gas-natural") if _SOLO_GAS.search(t) else ())


def habla_de(titulo: str, texto: str = "") -> tuple[str, ...]:
    """Los productos de los que una nota dice algo sobre su abastecimiento, o ninguno. Manda el título: el resto recuerda otras cosas."""
    t = fold(titulo).lower()
    t = fold(texto[:COMIENZO]).lower() if _SIN_TITULO.search(t) else t
    return _de_que(t) if _ABASTO.search(t) and not _OTRO_TEMA.search(t) else ()


def _nota(n: dict, entidad: str) -> dict:
    return {"titulo": n["titulo"][:LARGO], "entidad": entidad, "enlace": n["enlace"], "hora": iso(n["hora"]), "productos": list(habla_de(n["titulo"], n["texto"])),
            "lugares": list(ext_minem._lugares(n["titulo"]))}


def lee_notas(ctx: Contexto) -> tuple[dict, list[str]]:
    """(``lista``, las notas de las dos últimas semanas, la más nueva primero, y ``otras``, cuántas de esos días no van en ella; de qué entidades faltan y por qué)."""
    desde, notas, faltan = ctx.ahora - timedelta(days=DIAS_NOTA), [], []
    for clave_, entidad in ENTIDADES.items():
        try:
            suyas = entradas(ctx, f"abasto-notas-{clave_}.xml", busqueda("noticias", clave_, "abastecimiento"), clave_)
        except FuenteCaida as exc:
            faltan.append(f"{entidad} ({exc})")
            continue
        notas += [_nota(n, entidad) for n in suyas if desde <= n["hora"] <= ctx.ahora]
    lista = sorted((n for n in notas if n["productos"]), key=lambda n: n["hora"], reverse=True)[:NOTAS_A_LO_MAS]
    return {"lista": lista, "otras": len(notas) - len(lista)}, faltan


# --- En la fila ------------------------------------------------------------------------------------------------------------

def _muy_viejo(ahora: datetime, leido: str) -> bool:
    return horas(ahora, desde_iso(leido)) > ext_minem.HORAS_LISTA


def _dice(c: Cuenta, tarde: bool) -> Optional[str]:
    """Por qué lo que se ve puede estar incompleto. Un motivo no quita la lista: dice qué le falta."""
    dichos = ["no llegaron las normas del MINEM"] * tarde
    if c.ilegibles:
        dichos.append(f"no se entiende lo que dice una norma del MINEM: {', '.join(nombre_de(h.norma) for h in c.ilegibles[:3])}")
    return "; ".join(dichos) or None


def _emergencias(ctx: Contexto) -> dict:
    """De la memoria de ``ext_minem``: lo que se acaba de leer o, si hoy no respondió, lo de hace hasta 72 horas."""
    leido, normas = ext_minem.recordadas(ctx)
    if not normas or _muy_viejo(ctx.ahora, leido):
        return {"lista": None, "hasta": None, "motivo": "no llegaron las normas del MINEM"}
    if not ext_minem.confirmada(ctx):
        return {"lista": None, "hasta": None, "motivo": ext_minem.SIN_CONFIRMAR}
    return {"lista": por_producto(normas, ctx.ahora, desde_iso(leido)), "hasta": leido, "motivo": _dice(cuenta(normas), leido != iso(ctx.ahora))}


def _notas(ctx: Contexto, memoria: dict) -> dict:
    leidas, faltan = lee_notas(ctx)
    motivo, antes = f"faltan las notas de {'; '.join(faltan)}"[:LARGO] if faltan else None, memoria.get("notas")
    if len(faltan) < len(ENTIDADES):
        ahora = {**leidas, "hasta": iso(ctx.ahora)}
        memoria.update({} if faltan else {"notas": ahora})  # una lectura a medias no borra la última completa
        return {**ahora, "motivo": motivo}
    if antes and not _muy_viejo(ctx.ahora, antes["hasta"]):
        return {**antes, "motivo": motivo}
    return {"lista": None, "otras": None, "hasta": None, "motivo": motivo}


@lru_cache(maxsize=1)
def _contrato():
    import jsonschema  # solo está donde corre el tablero

    partes = json.loads(CONTRATO.read_text(encoding="utf-8"))["$defs"]
    return jsonschema.Draft202012Validator({"$ref": "#/$defs/abasto", "$defs": partes})


def falla(abasto: dict) -> Optional[str]:
    """Dónde no cumple su contrato. Un documento que no lo cumple entero no se envía, y con él se quedarían las demás fuentes."""
    from jsonschema.exceptions import best_match

    error = best_match(_contrato().iter_errors(abasto))
    return error and f"{'/'.join(map(str, error.absolute_path))}: {error.message[:160]}"


def _avisos(ctx: Contexto, motivo_notas: Optional[str]) -> list[tuple[str, str]]:
    reciente = ctx.ahora - timedelta(days=ext_minem.DIAS_AVISO)
    c = cuenta(ext_minem.recordadas(ctx)[1])
    casos = [(h, "cambia una emergencia que la búsqueda no mostró empezar") for h in c.huerfanas] + [(h, "no se entiende") for h in c.ilegibles]
    dichos = dict.fromkeys(f"una norma del MINEM {que}: {nombre_de(h.norma)}" for h, que in casos if h.norma["hora"] >= reciente)
    return [("tablero-fila-ilegible", d) for d in dichos] + ([("tablero-fuente-caida", motivo_notas)] if motivo_notas else [])


def agrega(ctx: Contexto, indicadores: list[dict]) -> list[tuple[str, str]]:
    """Pone ``abasto`` en la fila del país y devuelve lo que hay que avisar a quien mantiene el robot."""
    fila = next((i for i in indicadores if i["id"] == FILA), None)
    if fila is None:
        return [("tablero-fila-ilegible", f"no está la fila {FILA}: el abastecimiento por producto no tiene dónde ir")]
    abasto = {"emergencias": _emergencias(ctx), "notas": _notas(ctx, ctx.estado.setdefault("abasto", {}))}
    if mal := falla(abasto):
        return [("tablero-lector-roto", f"el abastecimiento por producto no cumple su contrato y no se envía: {mal}")]
    fila["abasto"] = abasto
    return _avisos(ctx, abasto["notas"]["motivo"])


def _resumen_de(p: dict) -> str:
    dias = p["dias"]["valores"] if p["dias"] else []
    rigen = sum(1 for e in p["abiertas"] if e["rige"] and not e["preventiva"])
    return f"{p['id']} {rigen} rigen de {len(p['abiertas'])}, {dias.count(None)} de {len(dias)} días sin saber"


def _que_falta(abasto: dict) -> str:
    return " / ".join(abasto[parte]["motivo"] or "nada" for parte in ("emergencias", "notas"))


def resumen(ctx: Contexto, indicadores: list[dict]) -> str:
    """Una línea para el registro de la corrida, para comprobar lo leído sin entrar al tablero: la parte pública no lleva este bloque."""
    abasto = next((i["abasto"] for i in indicadores if "abasto" in i), None)
    if abasto is None:
        return "abastecimiento: sin bloque"
    notas, dias = abasto["notas"], sorted(dia_de(n["hora"]).isoformat() for n in ext_minem.recordadas(ctx)[1])
    leidas = f"{len(dias)} normas, de {dias[0]} a {dias[-1]}" if dias else "ninguna norma"
    productos = "; ".join(map(_resumen_de, abasto["emergencias"]["lista"] or [])) or "sin lista"
    leidas_notas = "sin notas" if notas["lista"] is None else f"{len(notas['lista'])} notas y {notas['otras']} fuera"
    return f"abastecimiento: {leidas}; {productos}; {leidas_notas}; falta: {_que_falta(abasto)}"
