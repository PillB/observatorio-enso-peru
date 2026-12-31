"""De las normas del MINEM a los días que cubre cada emergencia, por producto.

``ext_minem`` cuenta normas abiertas ahora. Aquí cada norma se vuelve un ``Plazo``: un producto, sus departamentos y su primer y su último día. La lista de
emergencias y la serie de cada día salen de los mismos plazos, así que no se contradicen:

* El plazo «por cinco días a partir del 5» va del 5 al 9, aunque la norma salga el 2.
* Una ampliación mueve el último día y deja el primero. Si no se ve qué amplía, el primero no se sabe (``None``).
* Una terminación cierra solo el producto y los lugares que nombra, desde el día en que rige.
* Lo que no se entiende es «no se sabe», nunca cero: una norma sin texto, la que termina una emergencia que no se vio empezar o la que no dice cuál de dos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Iterable, Optional

from ..textnorm import fold
from . import ext_minem
from .ext_base import LIMA, departamentos
from .ext_gobpe import identificador

PRODUCTOS = {"combustibles": "Combustibles líquidos", "glp": "GLP", "gas-natural": "Gas natural", "electricidad": "Electricidad"}
#: Cómo llama ``ext_minem`` a lo que nombra la norma → el producto. El diésel y las gasolinas son combustibles líquidos.
_PRODUCTO = {"gas natural": "gas-natural", "GLP": "glp", "combustibles": "combustibles", "diésel": "combustibles", "gasohol": "combustibles",
             "gasolina": "combustibles", "electricidad": "electricidad"}
#: Una norma que cubre más de lo que dice su resumen en la búsqueda. La R. M. 490-2026 declara la emergencia de combustibles líquidos y GLP.
_CUBRE = {"8840724-490-2026-minem-dm": ("combustibles", "glp")}
#: Las que rigen en todo el país por lo que El Niño pueda causar, y no porque falte algo.
_PREVENTIVAS = frozenset(("8840724-490-2026-minem-dm", "8978220-034-2026-em"))
#: Después de esto la norma explica o cita otra: lo que nombre ahí no es lo que declara.
_EXPLICA = re.compile(r";| hasta que | conforme a | de conformidad | debe priorizarse ")
_A_PARTIR = re.compile(r"\ba partir del (\d{1,2}) de ([a-z]+) (?:(?:de|del) )?(\d{4})")
#: Más lejos que esto de su publicación, la fecha que trae la norma está mal escrita o es la de otra cosa.
_LEJOS = timedelta(days=60)
UN_DIA = timedelta(days=1)

Lugares = Optional[frozenset[str]]


@dataclass(frozen=True)
class Plazo:
    """Una norma, para un producto. ``lugares`` en ``None``: no dice uno que se reconozca. ``desde`` en ``None``: empezó antes de ``visto``, no se sabe cuándo.
    ``hasta`` en ``None``: hasta que otra norma la termine. ``duda``: el día desde el que no se sabe si sigue."""
    norma: dict
    producto: str
    lugares: Lugares
    desde: Optional[date]
    hasta: Optional[date]
    visto: date
    duda: Optional[date] = None
    terminada: Optional[date] = None

    @property
    def preventiva(self) -> bool:
        return clave(self.norma) in _PREVENTIVAS

    def cubre(self, dia: date) -> bool:
        return self.visto <= dia and (self.hasta is None or dia <= self.hasta)

    def incierto(self, dia: date) -> bool:
        return self.lugares is None or bool(self.duda and self.duda <= dia)

    def sabido(self) -> Optional[date]:
        """El último día en que se supo cómo estaba: el de su término o el de la norma que la terminó."""
        return max(d for d in (self.hasta, self.terminada) if d) if self.hasta else None


@dataclass(frozen=True)
class Hueco:
    """Los días, sin incluir los extremos, en que pudo haber una emergencia que no se vio. ``desde`` en ``None``: desde siempre; ``hasta``: sin fin."""
    producto: Optional[str]
    norma: dict
    desde: Optional[date]
    hasta: Optional[date]

    def tapa(self, producto: str, dia: date) -> bool:
        return self.producto in (producto, None) and (not self.desde or dia > self.desde) and (not self.hasta or dia < self.hasta)


@dataclass
class Cuenta:
    """Lo que dicen todas las normas juntas. ``huerfanas``: las que cambian una emergencia que no se vio empezar; ``ilegibles``: las que no se entienden."""
    plazos: list[Plazo] = field(default_factory=list)
    huerfanas: list[Hueco] = field(default_factory=list)
    ilegibles: list[Hueco] = field(default_factory=list)

    def cambia(self, viejo: Plazo, *nuevos: Plazo) -> None:
        self.plazos = [p for p in self.plazos if p is not viejo] + [p for p in nuevos if not p.hasta or p.hasta >= p.visto]


# --- Qué dice una norma ----------------------------------------------------------------------------------------------------

def clave(n: dict) -> str:
    return n["enlace"].rsplit("/", 1)[-1]


def _texto(n: dict) -> str:
    return fold(n["texto"]).lower()


def _nombra(texto: str) -> tuple[str, ...]:
    hallados = {_PRODUCTO[nombre] for palabra, nombre in ext_minem._PRODUCTOS if palabra in texto}
    return tuple(p for p in PRODUCTOS if p in hallados)


def productos_de(n: dict) -> tuple[str, ...]:
    """Todos los productos que declara o termina: «combustibles líquidos y GLP» son dos, y ``ext_minem`` se queda con el primero."""
    texto = _texto(n)
    return _CUBRE.get(clave(n)) or _nombra(_EXPLICA.split(texto)[0]) or _nombra(texto)


def lugares_de(n: dict) -> Lugares:
    if donde := ext_minem._lugares(n["texto"]):
        return frozenset(donde)
    return frozenset(departamentos()) if ext_minem._NACIONAL.search(_texto(n)) else None


def hace(n: dict) -> str:
    """Qué hace la norma con una emergencia. ``cambia`` es que parece hacerle algo y no se entiende qué."""
    t = _texto(n)
    for que, patron in (("termina", ext_minem._TERMINA), ("amplia", ext_minem._AMPLIA), ("declara", ext_minem._DECLARA), ("cambia", ext_minem._CAMBIA)):
        if patron.search(t):
            return "" if que == "cambia" and "electric" in t else que  # las de una localidad eléctrica no son de suministro nacional
    return ""


def dia_de(hora: datetime) -> date:
    return hora.astimezone(LIMA).date()


def rige_desde(n: dict) -> date:
    """El día en que la norma empieza a valer: el leído a mano, el que dice su resumen o, si no dice ninguno, el de su publicación."""
    if rige := ext_minem._rige(n):
        return rige[0]
    sale, m = dia_de(n["hora"]), _A_PARTIR.search(_texto(n))
    mes = m and next((k for k, x in enumerate(ext_minem._MESES, 1) if re.fullmatch(x, m[2])), None)
    try:
        dicho = date(int(m[3]), mes, int(m[1])) if mes else sale
    except ValueError:  # «30 de febrero»
        return sale
    return dicho if abs(dicho - sale) <= _LEJOS else sale


def _ultimo_dia(n: dict, primero: date) -> Optional[date]:
    """El último día de un plazo que empieza en ``primero``, o ``None`` si la norma no lo dice."""
    if rige := ext_minem._rige(n):
        return rige[1]
    vence = ext_minem._termino(_texto(n), datetime.combine(primero, datetime.min.time(), LIMA))
    return vence and dia_de(vence - timedelta(seconds=1))


# --- Qué le hace a las que ya había ----------------------------------------------------------------------------------------

def _siguen(cuenta: Cuenta, producto: Optional[str], dia: date) -> list[Plazo]:
    return [p for p in cuenta.plazos if producto in (p.producto, None) and (p.hasta is None or p.hasta >= dia - UN_DIA)]


def _del_lugar(plazos: list[Plazo], lugares: frozenset[str]) -> list[Plazo]:
    """La de esos mismos lugares o, si no hay, las que tienen alguno en común o no dicen el suyo."""
    return [p for p in plazos if p.lugares == lugares] or [p for p in plazos if p.lugares is None or p.lugares & lugares]


def _vivas(cuenta: Cuenta, producto: Optional[str], lugares: Lugares, dia: date) -> list[Plazo]:
    """Las que la norma puede cambiar. Una preventiva de todo el país no es la de Piura: solo la toca una norma de todo el país o que no diga dónde."""
    vivas = _siguen(cuenta, producto, dia)
    comunes = [p for p in vivas if not p.preventiva]
    if lugares is None:
        return comunes or vivas
    return vivas if lugares == frozenset(departamentos()) else _del_lugar(comunes, lugares)


def _parte(cuenta: Cuenta, p: Plazo, lugares: Lugares) -> Plazo:
    """La parte de ``p`` que está en ``lugares``. Si queda otra, sigue como estaba."""
    if not lugares or not p.lugares or p.lugares <= lugares:
        return p
    suya = replace(p, lugares=p.lugares & lugares)
    cuenta.cambia(p, suya, replace(p, lugares=p.lugares - lugares))
    return suya


def _en_duda(cuenta: Cuenta, plazos: Iterable[Plazo], dia: date) -> None:
    """Desde ese día no se sabe si siguen: tampoco vale el término que tenían."""
    for p in plazos:
        cuenta.cambia(p, replace(p, hasta=None, duda=min(p.duda or dia, dia)))


def _seguras(cuenta: Cuenta, producto: str, lugares: Lugares, dia: date) -> list[Plazo]:
    """Las que la norma nombra sin duda. Si no dice el lugar y hay varias, o la otra no lo dice, desde ese día no se sabe cuál sigue."""
    vivas = _vivas(cuenta, producto, lugares, dia)
    if len(vivas) == 1 and lugares in (None, vivas[0].lugares):
        return vivas
    ciertas = [p for p in vivas if lugares and p.lugares]
    _en_duda(cuenta, [p for p in vivas if p not in ciertas], dia)
    return [_parte(cuenta, p, lugares) for p in ciertas]


def _sin_ver(cuenta: Cuenta, n: dict, producto: str, lugares: Lugares, dia: date) -> None:
    """La norma habla de una emergencia que no se vio: entre lo último que se supo de esos lugares y ese día, no se sabe."""
    antes = [p.sabido() for p in cuenta.plazos if p.producto == producto and not p.preventiva and (not lugares or not p.lugares or p.lugares & lugares)]
    cuenta.huerfanas.append(Hueco(producto, n, max((d for d in antes if d), default=None), dia))


def _faltan(cuenta: Cuenta, producto: str, lugares: Lugares, dia: date) -> tuple[bool, Lugares]:
    """(si la norma nombra lugares sin ninguna emergencia a la vista, cuáles)."""
    vivas = _vivas(cuenta, producto, lugares, dia)
    if not vivas or not lugares:
        return not vivas, lugares
    if any(p.lugares is None for p in vivas) or lugares == frozenset(departamentos()):
        return False, None
    resto = lugares - frozenset().union(*(p.lugares for p in vivas))
    return bool(resto), resto


def _declara(cuenta: Cuenta, n: dict, producto: str, lugares: Lugares, dia: date) -> None:
    for p in _vivas(cuenta, producto, lugares, dia):  # la misma, declarada otra vez: la nueva sigue donde la otra quedó
        if p.lugares == lugares and not p.preventiva:
            cuenta.cambia(p, replace(p, hasta=dia - UN_DIA, terminada=dia))
    cuenta.plazos.append(Plazo(n, producto, lugares, dia, _ultimo_dia(n, dia), dia))


def _amplia(cuenta: Cuenta, n: dict, producto: str, lugares: Lugares, dia: date) -> None:
    falta, resto = _faltan(cuenta, producto, lugares, dia)
    for p in _seguras(cuenta, producto, lugares, dia):
        cuenta.cambia(p, replace(p, hasta=_ultimo_dia(n, p.hasta + UN_DIA if p.hasta else dia)))
    if falta:
        _sin_ver(cuenta, n, producto, resto, dia)
        cuenta.plazos.append(Plazo(n, producto, resto, None, _ultimo_dia(n, dia), dia))


def _termina(cuenta: Cuenta, n: dict, producto: str, lugares: Lugares, dia: date) -> None:
    falta, resto = _faltan(cuenta, producto, lugares, dia)
    for p in _seguras(cuenta, producto, lugares, dia):
        cuenta.cambia(p, replace(p, hasta=min(p.hasta or dia, dia - UN_DIA), terminada=dia))
    if falta:
        _sin_ver(cuenta, n, producto, resto, dia)


_APLICA = {"declara": _declara, "amplia": _amplia, "termina": _termina}


def _no_dice_que(cuenta: Cuenta, n: dict, que: str, lugares: Lugares, dia: date) -> None:
    """No se entiende de qué producto habla. Si declara o amplía, puede ser cualquiera de los que se ven en cero; si no, cualquiera de las que siguen."""
    if que not in ("declara", "amplia"):
        _en_duda(cuenta, _vivas(cuenta, None, lugares, dia), dia)
    elif "electric" not in _texto(n):  # la de un sistema eléctrico local no es de suministro nacional
        fin = _ultimo_dia(n, dia)
        cuenta.ilegibles.append(Hueco(None, n, dia - UN_DIA, fin and fin + UN_DIA))


def _aplica(cuenta: Cuenta, n: dict) -> None:
    que, dia = hace(n), rige_desde(n)
    if not n["texto"]:
        cuenta.ilegibles.append(Hueco(None, n, dia - UN_DIA, None))
    if not que:
        return
    lugares, productos = lugares_de(n), productos_de(n) if que in _APLICA else ()
    if not productos:
        _no_dice_que(cuenta, n, que, lugares, dia)
    for producto in productos:
        _APLICA[que](cuenta, n, producto, lugares, dia)


def cuenta(normas: Iterable[dict]) -> Cuenta:
    out = Cuenta()
    for n in sorted(reversed(list(normas)), key=lambda n: n["hora"]):  # del mismo día, la búsqueda da primero la más nueva
        _aplica(out, n)
    return out


def en_un_dia(c: Cuenta, producto: str, dia: date) -> Optional[int]:
    """En cuántos departamentos había una emergencia de ese producto ese día, sin las preventivas. ``None`` si no se sabe."""
    suyos = [p for p in c.plazos if p.producto == producto and not p.preventiva and p.cubre(dia)]
    if any(p.incierto(dia) for p in suyos) or any(h.tapa(producto, dia) for h in c.huerfanas + c.ilegibles):
        return None
    return len(frozenset().union(*(p.lugares for p in suyos)))


def nombre_de(n: dict) -> str:
    """Cómo se llama la norma. Si gob.pe no trae su título, o trae otra cosa en su lugar, lo dice su dirección."""
    titulo = n["titulo"].rstrip(".").strip()
    return titulo if 0 < len(titulo) <= 80 else clave(n).removeprefix(f"{identificador(n['enlace'])}-").upper()[:80]
