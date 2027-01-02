"""La lista de GLP leída por el recolector del Perú: cada noche cuenta en ese equipo y sube solo cuentas por provincia.

Es el primer lector (``glp_orden``; docs/tablero/glp-senal.md, «Dos lectores y su orden»). Puede algo que una corrida en la nube no
puede: recordar. OSINERGMIN borra la lista cada enero y la regla mira de cada grifo sus 28 días anteriores, así que este equipo anota qué
días registró cada uno en ``MEMORIA``, un archivo que no sale de él: 45 días, con el código de cada grifo cambiado por una huella que solo
ese archivo puede repetir. Lo que sube no dice de qué grifo es nada, y quien decide si hay señal es la nube, con la regla de siempre.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, NamedTuple

from . import glp_diario as diario
from . import glp_regla as regla
from .ext_base import desde_iso, iso
from .glp import MUESTRA, QUIETA, TRAS_NEGATIVA, NoSeCree, revisa, tramo
from .glp_cuenta import ArchivoRaro, Lector
from .glp_red import ARCHIVO, DIAS_FINAL, Medida, MuyPesada, NoLlego, SinTiempo

#: Con qué dirección queda el resultado en el índice del recolector: no es la lista, es lo que se contó en ella.
RESUMEN, GRUPO, ESQUEMA = f"{ARCHIVO}#cuentas", "glp", "glp-equipo/1"
MEMORIA, ESQUEMA_MEMORIA = ".glp-memoria.json", "glp-memoria/1"
#: Los 28 de atrás, los 14 que se muestran y tres por si el equipo estuvo apagado.
RECUERDA = regla.ATRAS + MUESTRA + 3
#: De los 28 días anteriores pueden faltar dos: el 31 de diciembre y el 1 de enero nunca llegan enteros.
HUECO = 2
#: Con menos segundos que estos por delante no se empieza: una descarga a medias no sirve y OSINERGMIN la paga igual.
MINIMO_S = 300
#: Lo más que espera la lista. Si no llegó en todo este tiempo, no llegará mañana; si tuvo menos, quizá sí.
ENTERO_S = 600
#: Lo más que baja en una noche, en MB: es la conexión de una casa. Se cambia desde GitHub, con ``equipoMB`` en config/senal-glp.json.
TOPE_MB, MB = 300, 1_000_000
#: Con memoria no hacen falta 43 días: los que pasaron desde el último y estos, por lo que se registra tarde o se corrige.
CORRIGE = 5
#: Cuándo lee este equipo: de noche y antes que GitHub, que empieza a las 22:45 (``glp-senal.yml``).
DESDE, HASTA, DOMINGO, FIN_DE_ANO = 20, (22, 30), 6, (12, 1)


#: Lo que puede decir este equipo de una noche sin cuentas. «plazo»: la lista no alcanza a llegar en lo que dura la corrida; «peso»: pasa de
#: lo que puede bajar; «turno»: le tocaba a GitHub; «espera»: los siete días después de una negativa.
MOTIVOS = ("negado", "mudado", "red", "formato", "cortado", "atras", "plazo", "peso", "turno", "espera")


class Apagada(RuntimeError):
    """Este equipo no lee la lista, o no se pudo saber si debe leerla."""


class Omitida(RuntimeError):
    """Hoy no le toca leer a este equipo. ``motivo``: «turno», «espera», «plazo» o «peso»."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class Memoria(NamedTuple):
    sal: bytes
    registros: dict  # {(provincia, huella): los días en que registró}
    vistos: frozenset  # los días enteros con registros
    marca: dict  # la de la última lectura, para no bajar otra vez lo mismo
    intento: dict | None  # el último pedido de este equipo, y si después de él descansa siete días

    @property
    def hasta(self) -> int:
        return max(self.vistos, default=0)


def _nueva() -> Memoria:
    return Memoria(secrets.token_bytes(16), {}, frozenset(), {}, None)


# --- La memoria del equipo ---------------------------------------------------------------------------------------------

def abre(ruta: Path) -> Memoria:
    """Si falta o está dañada se empieza de nuevo: la lista de este año alcanza, salvo en enero, y entonces se dice que faltan datos."""
    try:
        d = json.loads(ruta.read_text(encoding="utf-8"))
        if d["esquema"] != ESQUEMA_MEMORIA:
            return _nueva()
        registros = {(lugar or None, quien): {date.fromisoformat(x).toordinal() for x in dias} for lugar, quien, dias in d["registros"]}
        vistos = frozenset(date.fromisoformat(x).toordinal() for x in d["vistos"])
        return Memoria(bytes.fromhex(d["sal"]), registros, vistos, dict(d["marca"]), d["intento"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return _nueva()


def _dias(dias) -> list[str]:
    return [date.fromordinal(d).isoformat() for d in sorted(dias)]


def guarda(ruta: Path, m: Memoria) -> None:
    """Entera o nada, y solo para quien usa este equipo."""
    d = {"esquema": ESQUEMA_MEMORIA, "sal": m.sal.hex(), "marca": m.marca, "intento": m.intento, "vistos": _dias(m.vistos),
         "registros": [[lugar or "", quien, _dias(dias)] for (lugar, quien), dias in m.registros.items()]}
    nuevo = ruta.with_suffix(".tmp")
    with open(os.open(nuevo, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(d, f, separators=(",", ":"))
    os.replace(nuevo, ruta)


def huella(sal: bytes, quien: object) -> str:
    return hashlib.blake2b(repr(quien).encode(), key=sal, digest_size=8).hexdigest()


def _entre(dias, desde: int, hasta: int) -> set[int]:
    return {d for d in dias if desde <= d <= hasta}


def recuerda(m: Memoria, lector: Lector, hoy: date, a_medias: bool) -> Memoria:
    """Lo recordado con lo leído hoy. La lista manda desde su primer día entero; de antes solo queda lo que ya se sabía."""
    t = tramo(lector, hoy, a_medias)
    if t.fin < t.inicio:  # la lista nueva de enero, que todavía no trae un día entero
        return m
    if t.fin < m.hasta:
        raise NoSeCree("atras", f"la lista llega al {date.fromordinal(t.fin)} y ya se había visto el {date.fromordinal(m.hasta)}")
    desde = t.fin - RECUERDA + 1
    registros = {clave: _entre(dias, desde, t.inicio - 1) for clave, dias in m.registros.items()}
    for (lugar, quien), dias in lector.registros.items():
        registros.setdefault((lugar, huella(m.sal, quien)), set()).update(_entre(dias, max(desde, t.inicio), t.fin))
    vistos = _entre(m.vistos, desde, t.inicio - 1) | _entre(t.vistos, max(desde, t.inicio), t.fin)
    return m._replace(registros={k: v for k, v in registros.items() if v}, vistos=frozenset(vistos))


# --- Las cuentas -------------------------------------------------------------------------------------------------------

def _con_historia(vistos: frozenset, dia: int) -> bool:
    return sum(dia - k in vistos for k in range(1, regla.ATRAS + 1)) >= regla.ATRAS - HUECO


def _desde(m: Memoria) -> int:
    """El primer día que se podrá juzgar, si desde mañana no falta ninguno."""
    vistos, dia = set(m.vistos), m.hasta + 1
    while not (min(vistos) + regla.ATRAS <= dia and dia - 1 in vistos and _con_historia(vistos, dia)):
        vistos.add(dia)
        dia += 1
    return dia


def _cuenta(cuenta: regla.Dia) -> dict:
    """Las provincias con menos de ``MINIMO`` habituales solo van en el total: la cuenta de uno señalaría a un negocio."""
    lugares = {k: list(c) for k, c in sorted(cuenta.lugares.items(), key=str) if k and c[0] >= regla.MINIMO}
    return {"PE": [*cuenta.pais, cuenta.callados], **lugares}


def _registraron(m: Memoria) -> dict:
    """{día: {provincia: cuántos registraron ese día o el anterior}}, para el año siguiente (``glp_diario``): sin esto, las noches en que
    lee este equipo serían días que faltan allá. No necesita 28 días de historia, y de enero de 2027 no dice nada."""
    return diario.publicables({d: c for d, c in diario.por_dia(m.registros, 0, m.vistos).items() if d > m.hasta - MUESTRA})


def cuentas(m: Memoria) -> dict:
    """Lo que sube: {día: {provincia: [habituales, callados dos días]}} de los últimos ``MUESTRA``, desde cuándo habrá si no hay, y
    lo que se anota para el año siguiente."""
    fin = m.hasta
    dias = regla.juzgables(m.vistos, min(m.vistos, default=fin), fin - MUESTRA + 1, fin)
    juzga = [d for d in dias if _con_historia(m.vistos, d)]
    return {"schema": ESQUEMA, "hasta": date.fromordinal(fin).isoformat() if fin else None,
            "desde": None if fin in juzga or not fin else date.fromordinal(_desde(m)).isoformat(),
            "dias": {date.fromordinal(d).isoformat(): _cuenta(regla.cuenta(m.registros, d)) for d in juzga},
            "registraron": _registraron(m)}


# --- Una noche ---------------------------------------------------------------------------------------------------------

def _se_niega_a_github(lecturas: dict, ahora: datetime) -> bool:
    """GitHub está esperando sus siete días desde una noche anterior: esta noche no va a pedir nada."""
    suya = lecturas.get("github") or {}
    return suya.get("motivo") == "negado" and timedelta(hours=12) <= ahora - desde_iso(suya["en"]) < TRAS_NEGATIVA


def _su_turno(ahora: datetime, lecturas: dict) -> str | None:
    """Por qué esta noche no lee este equipo. Nunca los dos a la vez: a las 22:45 empieza GitHub."""
    if ahora.hour < DESDE:
        return f"solo de noche, desde las {DESDE}:00"
    if _se_niega_a_github(lecturas, ahora):
        return None
    if (ahora.hour, ahora.minute) >= HASTA:
        return "pasadas las 22:30 le toca a GitHub"
    if ahora.weekday() == DOMINGO and ahora.month not in FIN_DE_ANO:
        return "los domingos lee GitHub, para saber que todavía puede"
    suya = lecturas.get("github") or {}
    return "GitHub ya la pidió esta noche" if suya and ahora - desde_iso(suya["en"]) < timedelta(hours=12) else None


def _tope(interruptor: dict) -> int:
    """Los bytes que se pueden bajar en una noche. Un valor que no se entiende es el de siempre, no «sin límite»."""
    mb = interruptor.get("equipoMB")
    return (mb if type(mb) is int and mb > 0 else TOPE_MB) * MB


def _encendida(trae: Callable[[str, str], dict]) -> int:
    """Los interruptores se miran en GitHub: así se apaga sin tocar este equipo, y si no se pueden leer no se pide nada. Lee para la señal
    o, si está apagada, para las cuentas del año siguiente. Devuelve cuánto puede bajar."""
    try:
        interruptor = trae("main", "config/senal-glp.json")
    except Exception as e:  # noqa: BLE001 — sin saber si sigue encendida no se pide
        raise Apagada("no se pudo leer config/senal-glp.json") from e
    if interruptor.get("equipo") is not True or True not in (interruptor.get("encendida"), interruptor.get("cuentas")):
        raise Apagada("apagada en config/senal-glp.json")
    return _tope(interruptor)


def _descansa(m: Memoria, ahora: datetime) -> None:
    """Después de una negativa o de una descarga que no cabe en la corrida, siete días sin pedir. Una sola lectura por noche ya la
    aseguran ``_ya_esta_noche`` y ``DESDE``: entre dos noches pasan más de 20 horas."""
    if not m.intento:
        return
    hace, motivo = ahora - desde_iso(m.intento["en"]), m.intento["motivo"]
    if m.intento.get("descansa") and hace < TRAS_NEGATIVA:
        raise Omitida("espera" if motivo == "negado" else "plazo", "no se vuelve a pedir hasta que pasen siete días")


def _le_toca(trae: Callable[[str, str], dict], m: Memoria, ahora: datetime) -> None:
    """Un solo lector por día."""
    _descansa(m, ahora)
    try:
        lecturas = trae("data-glp", "senal.json").get("lecturas") or {}
        turno = _su_turno(ahora, lecturas)
    except Exception:  # noqa: BLE001 — la rama no existe todavía, GitHub no contesta o no se entiende: como si GitHub no hubiera leído
        turno = _su_turno(ahora, {})
    if turno:
        raise Omitida("turno", turno)


def _ya_esta_noche(m: Memoria, ahora: datetime) -> dict | None:
    """El recolector repite la corrida si no pudo subir la copia: la lista no se pide otra vez, se dice lo mismo que antes."""
    if not m.intento or ahora - desde_iso(m.intento["en"]) >= timedelta(hours=12):
        return None
    if m.intento["motivo"]:
        raise NoSeCree(m.intento["motivo"], "ya se pidió esta noche, y falló")
    return cuentas(m) | {"como": "igual"}


def _dias_que_faltan(m: Memoria, hoy: date) -> int:
    """Cuántos días del final de la lista hay que pedir: con memoria, pocos. Así se baja la cuarta parte."""
    return min(DIAS_FINAL, hoy.toordinal() - m.hasta + CORRIGE) if m.vistos else DIAS_FINAL


def _no_cabe(e: NoLlego, queda: float) -> tuple[str, bool]:
    """(motivo, si descansa). Un intento corto no dice nada de mañana: descansar siete días borraría los 28 que necesita la regla en enero.
    Cortar antes de recibirla no le cuesta a nadie, y mañana se vuelve a mirar."""
    if isinstance(e, MuyPesada):
        return "peso", False
    return "plazo", e.tope or queda >= ENTERO_S


def noche(ruta: Path, ahora: datetime, trae: Callable[[str, str], dict], baja: Callable, queda: float = float("inf")) -> dict:
    """Lee, recuerda y cuenta. ``ahora``, con la zona de Lima; ``queda``: los segundos que le quedan a la corrida.
    Una falla sale como ``NoLlego``, ``NoSeCree`` u ``Omitida``, con su motivo."""
    m = abre(ruta)
    tope = _encendida(trae)
    repite = _ya_esta_noche(m, ahora)
    if repite:
        return repite
    _le_toca(trae, m, ahora)
    if queda < MINIMO_S:
        raise Omitida("turno", "a esta corrida le queda muy poco tiempo")
    guarda(ruta, m._replace(intento={"en": iso(ahora), "motivo": "red"}))  # antes de pedir: si la corrida muere, no se pide otra vez hoy
    motivo, descansa = "red", False
    try:
        quieta = bool(m.hasta) and ahora.date() - date.fromordinal(m.hasta) > QUIETA
        r = baja(m.marca, quieta, Medida(min(queda, ENTERO_S), tope, _dias_que_faltan(m, ahora.date())))
        if r.lector is not None:
            revisa(r.lector)
            m = recuerda(m, r.lector, ahora.date(), r.como == "final")._replace(marca=r.marca)
        sale = cuentas(m) | {"como": r.como}
        motivo = None
        return sale
    except (SinTiempo, MuyPesada) as e:
        motivo, descansa = _no_cabe(e, queda)
        raise Omitida(motivo, str(e)) from e
    except (NoLlego, ArchivoRaro, NoSeCree) as e:
        motivo, descansa = e.motivo, e.motivo == "negado"
        raise
    finally:
        guarda(ruta, m._replace(intento={"en": iso(ahora), "motivo": motivo, "descansa": descansa}))


def motivo_de(entrada: dict) -> str:
    """Por qué el índice del recolector no trae cuentas de esta noche: el primer término del error, que escribe ``error``."""
    dicho = re.match(r"GLP (\w+):", str((entrada.get("last_attempt") or entrada).get("error") or ""))
    return dicho[1] if dicho and dicho[1] in MOTIVOS else "red"


def error(e: Exception) -> str:
    """Se publica: el motivo y lo que dice este programa, nunca el texto de un error ajeno."""
    motivo = getattr(e, "motivo", None)
    return f"GLP {motivo}: {e}"[:200] if motivo else f"GLP red: {type(e).__name__}"
