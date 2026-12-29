"""Hasta cuándo rige un aviso hidrológico: el SENAMHI da el estado de cada estación, y cada aviso reemplaza al anterior.

La capa de avisos hidrológicos del SENAMHI (``news-senamhi-hidrologicos``) es la lista de los que están en curso: una fila
por estación, que sale cuando llega otra o cuando termina (en 73 copias del 21-10 al 28-12-2026, 28 de la capa y 45 de la
copia del INDECI, nunca hay dos de la misma estación, y ninguno que salió volvió). El histórico guarda todos los que se vieron, y hasta el 28-12-2026 cada uno
seguía «en curso» 72 horas: el río Tumbes en El Tigre se veía en rojo por el aviso N° 1982 un día después de que el SENAMHI
lo bajara a naranja (N° 1984) y a amarillo (N° 1989). Apagar un rojo pide una prueba de la fuente más nueva. Reglas, en orden:

1. Si lo traía una respuesta del SENAMHI y ninguna lista entera posterior salió sin él, sigue: el SENAMHI lo tiene en curso
   (``Lecturas``: se guarda la última vez que se vio cada uno). Solo lo reemplaza otro posterior de la misma estación que
   difundió el INDECI, o que trajo el SENAMHI, después de esa hora.
2. Un aviso de la misma estación con un número posterior lo reemplaza, suba o baje el nivel, si su nivel ya se leyó. Vale
   el número y no la hora: el histórico viejo y la copia del INDECI (GEOSINPAD) guardan solo el día de la medición.
3. Si no está en la lista, sigue solo hasta el fin de la vigencia que da el boletín del INDECI: a la lista a veces le falta
   uno en curso (el N° 1984 no apareció en ella). Sin esa vigencia, si una lista entera salió sin él después de que el
   sitio lo vio, terminó.
4. Lo que nunca estuvo en la lista, o una lista que no se pudo leer (o llegó vacía, aunque se pidió otra vez: a menudo
   vuelve a tener los mismos avisos), no dice nada: queda el plazo de la fuente (``severity.CURRENT_HOURS``).

«En curso porque está en la lista» lo dedujo este proyecto de esas copias: el servicio del SENAMHI no describe la capa, y un
aviso puede seguir en ella después de la vigencia que imprimió el INDECI. Cada aviso lleva una ``note`` que lo cuenta.

La capa da el distrito donde está la estación; el boletín del INDECI, los que están río abajo: por la de El Tigre avisa
también a la ciudad de Tumbes. El aviso en curso lleva los dos (``_expuestos``).

Un aviso que terminó lleva ``ended`` y la fase «terminado». No es un ``reporte``: ese tipo es un reporte de daños, y el
Boletín lo cuenta como una emergencia que informó el INDECI.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import reduce
from typing import Optional

from .textnorm import fold

CAPA = "senamhi-hidrologicos"
#: Cuánto vale una lectura de la lista. El sitio se actualiza al menos dos veces al día; si se queda sin actualizar, a las
#: 24 horas un estado de río ya no se presenta como el de ahora (las vigencias del INDECI van de 6 a 24 horas).
LECTURA_HORAS = 24
#: Una respuesta vacía se vuelve a pedir, tres veces en un minuto: el 28-12-2026 la capa dio cero avisos a las 16:20 UTC (y esa
#: edición salió sin los del día), a las 16:28:03 (y 14 diez segundos después) y en 2 de 24 lecturas, una por minuto, de las
#: 16:43 a las 17:07. Nunca dos seguidas.
VACIA_VECES, VACIA_PAUSA_S = 3, 20.0
#: Un aviso puede seguir en la lista más de los 7 días que mira el sitio (el N° 1924, del 14 al 23-12-2026). El número vuelve a
#: empezar cada enero: pasados 60 días, el mismo número es de otro año.
LISTA_DIAS = 60
#: Cuánto se recuerda uno que ya no viene, y cuánto lo alarga la copia del INDECI si el SENAMHI no responde: es lo que mira
#: el sitio. Sin ese tope, una copia que dejó de actualizarse mantenía un rojo en curso sin fin.
VISTO_DIAS = 7
#: Días sin un aviso nuevo con los que una lista que sí responde puede ser siempre la misma: el que más duró en ella estuvo 9
#: (el N° 1924). Sus avisos siguen en curso, porque nada dice que terminaron, y el sitio dice que puede faltar alguno.
CONGELADA_DIAS = 10
#: Dos números que se separan más que esto son de años distintos: el SENAMHI pasó del N° 1655 al N° 1995 en 68 días.
VUELTA = 1000
#: La vigencia que imprime el INDECI empieza a la hora de la medición, y su boletín sale en menos de un día y medio; dura
#: hasta tres días. Fuera de estos márgenes es una fecha mal escrita (un año equivocado), y no se usa.
VIGENCIA_DESDE, VIGENCIA_DURA = timedelta(hours=48), timedelta(days=7)
#: ``currentHours`` de lo que ya no está en curso: un cero se leería como «sin plazo», que son 24 horas.
YA_NO = 0.01
#: Un lugar que la fuente nombra en un campo suyo (la tabla del PDF) o que corrigió una persona. El que se dedujo del nombre
#: del río («río Tumbes», todo el departamento) no dice a quién avisa.
NOMBRADO = ("campo", "correccion")

_NUM_RE = re.compile(r"^(?:SENAMHI · )?aviso hidrol[óo]gico N° (\d+)", re.I)
_ESTACION_RE = re.compile(r"\brio (?P<rio>[a-z .]+?)\s*[,-]\s*estacion (?P<est>[a-z0-9 .]+?)\s*(?=\(|boletin|vigencia|[,:;]|$)")


def numero(titulo: str) -> Optional[int]:
    """El número del aviso, si el titular es el del aviso (el de la capa o el del boletín del COEN)."""
    m = _NUM_RE.match(titulo or "")
    return int(m[1]) if m else None


def estacion(titulo: str) -> str:
    """«rio chira, estacion pte. simon rodriguez», igual en los dos titulares; "" si no la nombra."""
    m = _ESTACION_RE.search(fold(titulo))
    return f"{m['rio'].strip()}, {m['est'].strip()}" if m else ""


def anota_lista(st: dict, entradas: list[dict], leida: str) -> None:
    """En el estado del feed (``news/feeds.json``): cuándo trajo la capa cada aviso (``seen``: número → hora). Si la respuesta
    llegó entera, también su hora (``listedAt``): solo entonces lo que le falta terminó. No es entera si llegó vacía, le
    faltan filas (``feedparse.truncated``) o hay una sin número."""
    if st["id"] != CAPA:
        return
    nums = {numero(e["title"]) for e in entradas}
    if None in nums:
        st["truncated"] = st.get("truncated") or "la capa trae una fila sin un número de aviso que se pueda leer"
    cuando = _leida(st, leida)
    nums.discard(None)
    if not nums or not cuando:
        return
    st["seen"] = {str(n): cuando for n in sorted(nums)}
    if not st.get("truncated"):
        st["listedAt"] = cuando


def _leida(st: dict, corrida: str) -> Optional[str]:
    """Cuándo se leyó la lista: ahora o, si la trajo un recolector, la hora de su copia; ``None`` si esa hora no se puede leer.
    No puede pasar de la de esta corrida: con un reloj adelantado, esa lista ganaría a todas las siguientes y apagaría los
    avisos nuevos."""
    if not st.get("channel"):
        return corrida
    try:
        copia = _hora(st.get("copyAt") or "")
    except ValueError:
        return None
    return min(st["copyAt"], corrida, key=_hora) if copia.tzinfo else None


def es_del_indeci(st: dict) -> None:
    """Lo que se leyó es la copia del INDECI (GEOSINPAD): va atrasada sin decir cuánto y no es lo que el SENAMHI tiene hoy.
    Se guarda aparte (``mirror``) y no se hereda."""
    if st["id"] == CAPA:
        st["mirror"] = st.pop("seen", {})
        st.pop("listedAt", None)


def _de_la_capa(estados) -> dict:
    return next((s for s in estados or [] if isinstance(s, dict) and s.get("id") == CAPA), {})


def _la_mas_nueva(*horas: Optional[str]) -> Optional[str]:
    return max(filter(None, horas), key=_hora, default=None)


def hereda_lista(estados: list[dict], antes: Optional[dict]) -> None:
    """Suma lo que anotó la publicación anterior (``antes``: su ``news/feeds.json``): de cada aviso, la última vez que una
    respuesta del SENAMHI lo traía; y la hora de la última lista entera. Una lectura fallida volvería a encender los rojos ya
    terminados, y la copia de un recolector puede ser de horas antes de la última lectura (el 27-12-2026 la de las 21:32 usó
    una de las 03:53)."""
    st, previo = _de_la_capa(estados), _de_la_capa((antes or {}).get("feeds"))
    if not st or not previo.get("seen"):
        return
    suyos, de_antes = st.get("seen") or {}, previo["seen"]
    todos = {n: _la_mas_nueva(suyos.get(n), de_antes.get(n)) for n in {**de_antes, **suyos}}
    desde = _hora(_la_mas_nueva(*todos.values())) - timedelta(days=VISTO_DIAS)
    st["seen"] = {n: t for n, t in todos.items() if _hora(t) >= desde}
    st["listedAt"] = _la_mas_nueva(st.get("listedAt"), previo.get("listedAt"))


def _horas(vistos: Optional[dict]) -> dict[int, datetime]:
    return {int(n): _hora(t) for n, t in (vistos or {}).items()}


@dataclass(frozen=True)
class Lecturas:
    """Lo que se sabe de la capa: de cada aviso, la última vez que una respuesta del SENAMHI lo traía, entera o no
    (``vistos``); la hora de la última lista entera (``lista``); y lo que trae ahora la copia del INDECI (``copia``), que
    alarga lo que el SENAMHI tenía y no enciende nada."""
    vistos: dict[int, datetime] = field(default_factory=dict)
    lista: Optional[datetime] = None
    copia: dict[int, datetime] = field(default_factory=dict)

    def lo_tenia(self, n: Optional[int]) -> Optional[datetime]:
        """Cuándo lo tenía el SENAMHI por última vez, si ninguna lista entera posterior salió sin él."""
        visto = self.vistos.get(n)
        return visto if visto and (self.lista is None or visto >= self.lista) else None

    def ya_no(self, n: int, conocido: datetime) -> Optional[datetime]:
        """La hora de la última lista entera, si salió sin él después de verlo. De uno que ninguna respuesta con hora traía
        cuenta desde que el sitio lo conoce: los avisos llegan a la capa horas después de la medición (6 de los 31 del 23 al
        28-12-2026 faltaban en una lista posterior a la suya), y que falte en una de antes no dice nada."""
        return self.lista if self.lista and not self.lo_tenia(n) and self.vistos.get(n, conocido) <= self.lista else None


def lecturas(estados: Optional[list[dict]]) -> Lecturas:
    st = _de_la_capa(estados)
    return Lecturas(_horas(st.get("seen")), _hora(st["listedAt"]) if st.get("listedAt") else None, _horas(st.get("mirror")))


def sin_leer(st: dict, now: datetime) -> str:
    """Por qué no se sabe si la capa tiene otro aviso en curso, o "": el sitio lo dice junto a las fuentes que no
    respondieron. Una copia de hace más de 24 horas no dice nada de hoy, y sus avisos ya no se muestran en curso. Vacía es una duda solo mientras vale una respuesta que tenía avisos: fuera de la temporada de lluvias la
    capa puede pasar semanas vacía."""
    if st.get("id") != CAPA:
        return ""
    if st.get("truncated"):
        return f"llegó incompleta: {st['truncated']}"
    horas = list(_horas(st.get("seen")).values())
    ultima = max(horas, default=None)
    vale = ultima is not None and now - ultima <= timedelta(hours=LECTURA_HORAS)
    if vale and st.get("items"):
        return _congelada(st, now)
    if vale:
        return f"llegó vacía, y el {_hora_de_lima(ultima)} tenía {horas.count(ultima)} avisos"
    if not st.get("items"):
        return ""
    # Vino en la copia de un recolector o en la del INDECI (GEOSINPAD).
    return f"lo último que se tiene del SENAMHI es del {_hora_de_lima(ultima)}" if ultima else "no se sabe de cuándo es la copia que se leyó"


def _congelada(st: dict, now: datetime) -> str:
    ultimo = _hora(st["latest"]) if st.get("latest") else now
    return "" if now - ultimo <= timedelta(days=CONGELADA_DIAS) else \
        f"no trae ningún aviso posterior al {_hora_de_lima(ultimo)}: puede haberse quedado sin actualizar"


def en_lista(feed: str, titulo: str, cuando: str, leidas: Optional[Lecturas]) -> bool:
    """Si es un aviso de la capa que el SENAMHI aún tenía en curso en la última lectura, sea cual sea su fecha."""
    visto = leidas.lo_tenia(numero(titulo)) if leidas and feed == CAPA else None
    return visto is not None and _hora(cuando) >= visto - timedelta(days=LISTA_DIAS)


def _hora(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


@dataclass
class _Aviso:
    """Lo que las dos fuentes dicen de un aviso."""
    estacion: str = ""
    #: Desde cuándo lo conoce el sitio, si lo vio en la capa (o en su copia del INDECI).
    conocido: Optional[datetime] = None
    hasta: Optional[datetime] = None
    con_nivel: bool = False
    #: Cuándo lo publicó el INDECI por última vez, si lo publicó, y de cuándo es el boletín que dio la vigencia.
    difundido: Optional[datetime] = None
    vigencia_de: Optional[datetime] = None

    def suma(self, feed: str, titulo: str, cuando: datetime, conocido: datetime, nivel: dict) -> None:
        self.estacion = self.estacion or estacion(titulo)
        self.con_nivel = self.con_nivel or nivel.get("severity") is not None
        if feed == CAPA:
            self.conocido = min(conocido, self.conocido or conocido)
            return
        self.difundido = max(cuando, self.difundido or cuando)
        hasta = _vigencia(nivel.get("valid"), cuando)
        if hasta and (self.vigencia_de is None or cuando > self.vigencia_de):  # la del último boletín que la imprime
            self.vigencia_de, self.hasta = cuando, hasta


def _vigencia(valid: Optional[dict], publicado: datetime) -> Optional[datetime]:
    """El fin de la vigencia que imprime el boletín del INDECI, si es de esos días. Un año mal escrito dejaba un aviso en curso un
    año entero, o terminado antes de empezar."""
    if not valid:
        return None
    desde, hasta = _hora(valid["from"]), _hora(valid["until"])
    buena = abs(publicado - desde) <= VIGENCIA_DESDE and timedelta(0) < hasta - desde <= VIGENCIA_DURA
    return hasta if buena else None


def _lee(filas: list[tuple[tuple, dict]]) -> dict[int, _Aviso]:
    avisos: dict[int, _Aviso] = {}
    for (i, f, cuando), nivel in filas:
        n = numero(i["title"])
        if n is not None:
            avisos.setdefault(n, _Aviso()).suma(f.id, i["title"], _hora(cuando), _hora(i["first_seen"]), nivel)
    return avisos


def _posterior(m: int, n: int) -> bool:
    """Si el aviso ``m`` salió después que el ``n``. El número vuelve a empezar cada enero: el N° 5 es posterior al 1995."""
    return (m > n) != (abs(m - n) > VUELTA)


def _posteriores(n: int, avisos: dict[int, _Aviso]) -> list[int]:
    """Los avisos con nivel leído que la misma estación tuvo después del ``n``."""
    suya = avisos[n].estacion
    return [m for m, o in avisos.items() if suya and o.estacion == suya and o.con_nivel and _posterior(m, n)]


def _reemplazo(n: int, avisos: dict[int, _Aviso], leidas: Lecturas) -> Optional[int]:
    """El último aviso de la misma estación que reemplaza a este, o ``None``. Uno sin nivel leído no reemplaza: apagaría un
    rojo sin decir a qué bajó (N° 1781 y 1791, el 4-12-2026)."""
    otros, visto = _posteriores(n, avisos), leidas.lo_tenia(n)
    if visto:  # y que se supo de él después: lo difundió el INDECI, o lo trajo una respuesta (incompleta) del SENAMHI
        otros = [m for m in otros if any(t and t > visto for t in (avisos[m].difundido, leidas.vistos.get(m)))]
    return reduce(lambda a, b: b if _posterior(b, a) else a, otros) if otros else None


def _hora_de_lima(t: datetime) -> str:
    return f"{t - timedelta(hours=5):%d-%m a las %H:%M} h"


@dataclass
class _Fin:
    """Hasta cuándo se muestra en curso un aviso y lo que se le dice a quien lo ve. ``hasta`` y ``termino`` vacíos: el plazo
    de la fuente. ``nota`` cuenta hechos con su hora, que siguen siendo ciertos cuando el sitio se lee horas después."""
    hasta: Optional[datetime] = None
    termino: bool = False
    nota: str = ""
    #: Se dejó de mostrar en curso porque nadie pudo leer la lista, no porque la fuente lo terminara.
    sin_leer: bool = False
    #: Cuándo se leyó por última vez, si estaba en la lista.
    leida: Optional[datetime] = None


def _fin(n: int, avisos: dict[int, _Aviso], leidas: Lecturas, now: datetime) -> _Fin:
    yo, visto = avisos[n], leidas.lo_tenia(n)
    otro = _reemplazo(n, avisos, leidas)
    if otro is not None:
        return _Fin(termino=True, nota=f"Terminó: lo reemplazó el aviso N° {otro}, de la misma estación.")
    if visto:
        return _en_la_lista(visto, leidas.copia.get(n), yo.hasta, now)
    if yo.hasta:
        return _Fin(yo.hasta, yo.hasta < now, ("Terminó: el" if yo.hasta < now else "El") + _impresa(yo.hasta))
    salio = leidas.ya_no(n, yo.conocido) if yo.conocido else None
    if salio:
        return _Fin(termino=True, nota="Terminó: el SENAMHI ya no lo tenía en su lista pública de avisos hidrológicos el "
                                       f"{_hora_de_lima(salio)}.")
    return _Fin()


def _impresa(hasta: datetime) -> str:
    return f" INDECI le dio vigencia hasta el {_hora_de_lima(hasta)}."


def _en_la_lista(visto: datetime, copia: Optional[datetime], impresa: Optional[datetime], now: datetime) -> _Fin:
    copia = copia if copia and visto < copia <= visto + timedelta(days=VISTO_DIAS) else None  # la del INDECI puede ser de antes
    leida = copia or visto
    fin = max(filter(None, (leida + timedelta(hours=LECTURA_HORAS), impresa)))
    luego = "; desde entonces no se pudo leer esa lista." if copia or now > fin else "."
    nota = f"El SENAMHI lo tenía en su lista pública de avisos hidrológicos el {_hora_de_lima(visto)}{luego}"
    if copia:
        nota += f" La copia del INDECI aún lo traía el {_hora_de_lima(copia)}."
    if impresa:
        nota += f" El{_impresa(impresa)}" if impresa >= visto else \
            f" El{_impresa(impresa)[:-1]}; después de esa hora seguía en la lista del SENAMHI."
    return _Fin(fin, nota=nota, sin_leer=now > fin, leida=leida)


def _expuestos(filas: list[tuple[tuple, dict]], avisos: dict[int, _Aviso]) -> dict[str, dict[str, dict]]:
    """Por estación, los lugares que el INDECI nombra en sus boletines (código → lugar). Por estación y no por aviso: el
    boletín sale horas después que el aviso, y mientras tanto la ciudad de Tumbes se quedaba sin ninguno."""
    out: dict[str, dict[str, dict]] = {}
    for (i, f, _), _ in filas:
        n = numero(i["title"])
        if n is None or f.id == CAPA or not avisos[n].estacion:
            continue
        suyos = [p for p in (i.get("geo") or {}).get("places") or [] if p.get("method") in NOMBRADO]
        out.setdefault(avisos[n].estacion, {}).update({p["code"]: p for p in suyos})
    return out


def _con_departamento(lugar: dict) -> str:
    """«Las Lomas (Piura)»; «Tumbes» cuando se llaman igual."""
    return lugar["name"] if lugar["name"] == lugar.get("department") else f"{lugar['name']} ({lugar.get('department')})"


def _con_expuestos(i: dict, expuestos: dict[str, dict]) -> tuple[dict, str]:
    """La entrada de la capa con los lugares que le faltan, y la frase que dice de dónde salen."""
    geo = i.get("geo") or {}
    suyos = geo.get("places") or []
    mas = [p for c, p in sorted(expuestos.items()) if c not in {s["code"] for s in suyos}]
    if not mas:
        return i, ""
    i = {**i, "geo": {**geo, "places": suyos + mas}, "places": [*(i.get("places") or []), *mas]}
    return i, f"En sus boletines de esta estación, el INDECI avisa también a: {', '.join(map(_con_departamento, mas))}."


def _nivel(nivel: dict, cuando: datetime, fin: _Fin, now: datetime) -> dict:
    # ``valid`` se quita: las vistas cuentan lo que está en curso desde ``date``, y el fin ya va en ``currentHours``.
    nivel = {**nivel, "valid": None, **({"note": fin.nota} if fin.nota else {})}
    if fin.termino:
        return {**nivel, "currentHours": YA_NO, "phaseAtPublication": "terminado", "ended": True}
    if fin.hasta is None:
        return nivel
    horas = max(YA_NO, round((fin.hasta - cuando).total_seconds() / 3600, 2))
    nivel = {**nivel, "unread": True, "readAt": fin.leida.isoformat(timespec="seconds")} if fin.sin_leer else nivel
    return {**nivel, "currentHours": horas, "phaseAtPublication": "en-curso" if now <= fin.hasta else "reciente"}


def rige(filas: list[tuple[tuple, dict]], leidas: Lecturas, now: datetime) -> list[tuple[tuple, dict]]:
    """``filas`` de ``sourcefeed.alerts`` (entrada y nivel), con los avisos hidrológicos en curso solo mientras rigen."""
    avisos = _lee(filas)
    expuestos = _expuestos(filas, avisos)
    out = []
    for (i, f, cuando), nivel in filas:
        n = numero(i["title"])
        if n is not None and nivel["kind"] == "en-curso":
            fin = _fin(n, avisos, leidas, now)
            if f.id == CAPA and not fin.termino:
                i, frase = _con_expuestos(i, expuestos.get(avisos[n].estacion, {}))
                fin.nota = " ".join(filter(None, (fin.nota, frase)))
            nivel = _nivel(nivel, _hora(cuando), fin, now)
        out.append(((i, f, cuando), nivel))
    return out


def _rango(a: dict) -> int:
    return (a.get("severity") or {}).get("rank") or 0


def _en_curso_en_la_capa(alertas: list[dict]) -> dict[int, dict]:
    """Por número; de dos con el mismo, el de nivel más alto."""
    suyas = [a for a in alertas if a["source"] == f"news-{CAPA}" and a["phaseAtPublication"] == "en-curso"]
    return {n: a for a in sorted(suyas, key=_rango) if (n := numero(a["title"])) is not None}


def _otro_nivel(a: dict, suyo: dict) -> bool:
    """El boletín del COEN ya se comparó con el mapa (``sourcefeed.cross_level``); la capa y su copia, aquí."""
    return bool(a.get("levelConflict")) or (a["source"] == suyo["source"] and _rango(a) != _rango(suyo))


def junta_copias(alertas: list[dict], copia) -> list[dict]:
    """Lo que repite un aviso en curso de la capa va dentro de él (``copies``): el boletín del COEN y la copia del INDECI. Si su
    nivel no es el mismo se ven los dos: un naranja no puede guardarse un rojo."""
    capa = _en_curso_en_la_capa(alertas)
    out = []
    for a in alertas:
        suyo = capa.get(numero(a["title"]))
        if suyo is None or suyo is a or _otro_nivel(a, suyo):
            out.append(a)
        else:
            suyo["copies"] = [*(suyo.get("copies") or []), copia(a)]
    return out
