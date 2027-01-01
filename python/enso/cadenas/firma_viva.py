"""La firma que se renueva sola: cada lunes mira lo que se selló y lo que pasó, y renueva, baja o retira, con su motivo en palabras.

Un pronóstico no se aprueba para siempre. La primera firma de cada pregunta la pone quien valida (``pronostico_firma.json``, con su examen); desde ahí decide
esta cuenta, cada lunes antes de pronosticar, y nadie tiene que venir:

* **Renueva** por 14 días si el rango de 80 % contuvo 65 o más de cada 100 valores en las últimas 26 semanas y 50 o más en las últimas 8.
* **Retira** si no, o si en el año ese rango salió de 70 a 90. Vuelve solo cuando contiene 75 en 8 semanas nuevas.
* **Baja** un modelo a la regla simple si en las últimas 52 semanas no perdió menos que ella. Se mira cada 13. Bajado, no vuelve solo: compite.
* **No dibuja** un rango que en el año salió de sus límites por más de 5 puntos, ni un alimento que contuvo menos de 45 en sus últimas 26 semanas.
* **No renueva** si faltan 3 sellos de los últimos 13 lunes, o si no se sabe qué pasó en la mitad de las semanas: la firma anterior vence sola.

Ajustar otra vez el mismo modelo cada lunes no es un modelo nuevo: el examen se corrió así. No son automáticos la primera firma de una pregunta, un vínculo que
sube a ``efecto`` ni un cambio de estos límites. Por qué estos números, y cuántas veces se equivocan: ``docs/tablero/cadenas/validacion.md``.

Uso, desde ``python/``, con los archivos del SIEA recién leídos::

    python -m enso.cadenas.firma_viva CARPETA CARPETA_DE_SELLOS firma.json 2027-01-11
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Iterable, NamedTuple, Optional, Sequence

from . import firma_cuentas as cuentas
from .firma_cuentas import DEL_EXAMEN, PRIMERO, SELLO, SEMANA, Cuenta
from .pronostico_firma import FIRMA
from .pronostico_panel import DatosNoSirven, Uso, Vista

LARGA, CORTA, ANIO, CADA, AHORA = 26, 8, 52, 13, 4
#: Lo mínimo que contiene el rango de 80 %, en la ventana larga y en la corta, y en un solo alimento.
PIDE_LARGA, PIDE_CORTA, UN_ALIMENTO = 65, 50, 45
#: Para volver: cuántas semanas nuevas, y cuánto tiene que contener en ellas. Con 65, uno que de verdad contiene 65 entraría y saldría tres veces en dos años.
NUEVAS, VUELVE = 8, 75
#: rango → de cuánto a cuánto puede contener en un año, y cuántos puntos se le perdonan. Sin ellos, uno bueno perdería un rango 35 a 45 de cada 100 años.
LIMITES, PERDONA = {50: (43, 57), 80: (75, 85), 90: (85, 95)}, 5
FALTAN, DURA = 3, timedelta(days=14)
FIRMADA, RETIRADA, BAJADA = "firmada", "retirada", "bajada"


class Estado(NamedTuple):
    """``cuenta``: desde qué semana se cuenta, después de haber sido retirada. ``sueltos``: alimentos sin pronóstico, con el lunes en que lo perdieron."""

    es: str
    desde: date
    cuenta: date
    sueltos: dict[str, date]


class Ventana(NamedTuple):
    """Lo que se sabe de una regla en unas semanas."""

    cuentas: list[Cuenta]

    @property
    def casos(self) -> int:
        return sum(c.casos for c in self.cuentas)

    @property
    def semanas(self) -> int:
        return len({c.semana for c in self.cuentas})

    def contuvo(self, rango: int = 80) -> float:
        """De cada 100 valores, cuántos cayeron dentro."""
        return 100 * sum(getattr(c, f"en{rango}") for c in self.cuentas) / self.casos

    def de(self, alimento: str) -> "Ventana":
        return Ventana([c for c in self.cuentas if c.alimento == alimento])


class Hoy(NamedTuple):
    """Todo lo que hace falta para decidir sobre una regla, el lunes en que se decide."""

    lunes: date
    todas: list[Cuenta]
    cuenta: date

    def ultimas(self, n: int, regla: str) -> Ventana:
        desde = max(self.lunes - n * SEMANA, self.cuenta)
        return Ventana([c for c in self.todas if c.regla == regla and desde <= c.semana < self.lunes])


def _n(x: float) -> str:
    return f"{x:.0f}"


# --- Las preguntas de cada lunes -------------------------------------------------------------------------------------------

def no_se_sabe(hoy: Hoy, regla: str, malos: dict[date, str]) -> str:
    """Por qué hoy no se puede decidir, o vacío."""
    ultimos = [(d, m) for d, m in sorted(malos.items()) if d >= hoy.lunes - CADA * SEMANA]
    if len(ultimos) >= FALTAN:
        cuales = "; ".join(f"{d}, {m}" for d, m in ultimos)
        return f"no cuentan {len(ultimos)} sellos de los últimos {CADA} lunes ({cuales})"
    hay, pide = hoy.ultimas(CORTA, regla).semanas, CORTA // 2
    return "" if hay >= pide else f"solo se sabe qué pasó en {hay} de las últimas {CORTA} semanas, y se piden {pide}"


def no_sostiene(hoy: Hoy, regla: str) -> str:
    """Por qué el rango ya no es cierto, o vacío. Una racha corta no basta: la corta pide menos que la larga."""
    for n, pide in ((LARGA, PIDE_LARGA), (CORTA, PIDE_CORTA)):
        if (contuvo := hoy.ultimas(n, regla).contuvo()) < pide:
            return f"en las últimas {n} semanas el rango de 80 % contuvo {_n(contuvo)} de cada 100 valores, y se piden {pide}"
    if 80 in rangos(hoy, regla):
        return ""
    return f"en el último año el rango de 80 % contuvo {_n(hoy.ultimas(ANIO, regla).contuvo())} de cada 100 valores, y se piden de 70 a 90"


def rangos(hoy: Hoy, regla: str) -> list[int]:
    """Los que contienen lo que prometen. Con menos de medio año no se juzga un año: quedan los del examen."""
    anio = hoy.ultimas(ANIO, regla)
    if anio.semanas < LARGA:
        return list(LIMITES)
    return [r for r, (de, a) in LIMITES.items() if de - PERDONA <= anio.contuvo(r) <= a + PERDONA]


def _mismas(hoy: Hoy, regla: str, simple: str) -> list[tuple[Cuenta, Cuenta]]:
    """Las del último año en que respondieron las dos, sobre los mismos casos. Con otras, perdería la que se atrevió en las semanas difíciles."""
    suyas, otras = ({(c.alimento, c.semana, c.de): c for c in hoy.ultimas(ANIO, r).cuentas} for r in (regla, simple))
    return [(c, otras[k]) for k, c in suyas.items() if k in otras and c.casos == otras[k].casos]


def ya_no_gana(hoy: Hoy, regla: str, simple: str) -> bool:
    """Si en el último año el modelo no perdió menos que la regla simple. Una vez por trimestre: mirándolo cada lunes, caería por azar."""
    if (hoy.lunes - PRIMERO) // SEMANA % CADA:
        return False
    parejas = _mismas(hoy, regla, simple)
    return len({c.semana for c, _ in parejas}) >= LARGA and sum(c.perdida - otra.perdida for c, otra in parejas) >= 0


def sueltos(hoy: Hoy, regla: str, antes: dict[str, date], alimentos: Iterable[str]) -> dict[str, date]:
    """Los alimentos cuyo rango falla más de la mitad de las veces. Uno suelto vuelve igual que una regla retirada: con semanas nuevas."""
    quedan = {}
    for a in alimentos:
        if a in antes:
            suelto = not _sostiene_de_nuevo(hoy.ultimas(ANIO, regla).de(a), antes[a])
        else:
            suya = hoy.ultimas(LARGA, regla).de(a)
            suelto = suya.semanas >= CORTA and suya.contuvo() < UN_ALIMENTO
        if suelto:
            quedan[a] = antes.get(a, hoy.lunes)
    return quedan


def _sostiene_de_nuevo(v: Ventana, desde: date) -> bool:
    nuevas = Ventana([c for c in v.cuentas if c.semana >= desde])
    return nuevas.semanas >= NUEVAS and nuevas.contuvo() >= VUELVE


# --- La decisión -----------------------------------------------------------------------------------------------------------

def siguiente(antes: Estado, hoy: Hoy, modelo: str, simple: Optional[str]) -> tuple[Estado, str]:
    """El estado de esta semana, y por qué cambió o sigue."""
    regla = simple if antes.es == BAJADA and simple else modelo
    if antes.es == RETIRADA:
        if not _sostiene_de_nuevo(hoy.ultimas(ANIO, regla), antes.desde):
            return antes, f"retirada desde el {antes.desde}: todavía no contiene {VUELVE} de cada 100 en {NUEVAS} semanas nuevas"
        return Estado(FIRMADA, hoy.lunes, antes.desde, antes.sueltos), f"vuelve: desde el {antes.desde} el rango de 80 % contuvo {VUELVE} o más de cada 100 valores"
    if motivo := no_sostiene(hoy, regla):
        return Estado(RETIRADA, hoy.lunes, hoy.cuenta, antes.sueltos), motivo
    if simple and regla != simple and ya_no_gana(hoy, regla, simple):
        return Estado(BAJADA, hoy.lunes, hoy.cuenta, antes.sueltos), f"en el último año {regla} no perdió menos que {simple}: se usa la regla simple"
    larga, corta = (_n(hoy.ultimas(n, regla).contuvo()) for n in (LARGA, CORTA))
    return antes, f"el rango de 80 % contuvo {larga} de cada 100 valores en las últimas {LARGA} semanas y {corta} en las últimas {CORTA}"


def _leido(base: dict, anterior: Optional[dict]) -> Estado:
    """El de la semana pasada, si es de esta misma firma. Una firma nueva empieza de cero."""
    v = (anterior or {}).get("viva")
    if not v or v["de"] != _cual(base):
        return Estado(FIRMADA, PRIMERO, date.min, {})
    return Estado(v["es"], date.fromisoformat(v["desde"]), date.fromisoformat(v["cuenta"]), {a: date.fromisoformat(d) for a, d in v["sueltos"].items()})


def _cual(base: dict) -> str:
    return f"{base['modelo']} {base['codigo']}, {base['firma']}"


def _ahora(hoy: Hoy, regla: str, base: dict) -> dict:
    """Cómo le fue a cada alimento en las últimas cuatro semanas: el margen de dos años puede estar fallando justo hoy, y eso se dice."""
    v = hoy.ultimas(AHORA, regla)
    va = {"desde": (hoy.lunes - AHORA * SEMANA).isoformat(), "hasta": (hoy.lunes - timedelta(days=1)).isoformat()}
    suyas = {a: v if a == "juntos" else v.de(a) for a in base["ahora"]}
    return {**base["ahora"], **{a: {**va, "casos": s.casos, "cobertura80": round(s.contuvo(), 1)} for a, s in suyas.items() if s.casos}}


def _viva(base: dict, e: Estado, hoy: Hoy, hizo: str, porque: str) -> dict:
    semanas = {de: len({c.semana for c in hoy.ultimas(LARGA, base["modelo"]).cuentas if c.de == de}) for de in (SELLO, DEL_EXAMEN)}
    return {"de": _cual(base), "es": e.es, "desde": e.desde.isoformat(), "cuenta": e.cuenta.isoformat(), "sueltos": {a: d.isoformat() for a, d in e.sueltos.items()},
            "revisado": hoy.lunes.isoformat(), "hizo": hizo, "porque": porque, "semanas": semanas}


def _hizo(antes: Estado, es: str) -> str:
    return "renueva" if es == antes.es != RETIRADA else {FIRMADA: "vuelve", RETIRADA: "sigue retirada" if antes.es == RETIRADA else "retira", BAJADA: "baja"}[es]


def _ancha(movidas: Optional[dict], hoy: Hoy) -> Optional[dict]:
    """La regla de rango más ancho sigue mientras ella misma se sostenga. Se mira en todos sus casos: los agitados de medio año son muy pocos."""
    return None if movidas and (not hoy.ultimas(CORTA, movidas["modelo"]).casos or no_sostiene(hoy, movidas["modelo"])) else movidas


def _firmada(base: dict, e: Estado, hoy: Hoy) -> dict:
    """La firma por dos semanas más, con lo que hoy se puede dibujar. Bajada, lleva la regla simple con el examen de ella."""
    con = {**base, **base["simple"]} if e.es == BAJADA else base
    motivo = f"en sus últimas {LARGA} semanas el rango de 80 % contuvo menos de {UN_ALIMENTO} de cada 100 valores"
    return {**con, "vence": (hoy.lunes + DURA).isoformat(), "dibuja": [r for r in rangos(hoy, con["modelo"]) if r in con["dibuja"]],
            "ahora": _ahora(hoy, con["modelo"], con), "movidas": _ancha(con.get("movidas"), hoy),
            "firmados": [a for a in con["firmados"] if a not in e.sueltos], "sinFirma": {**con["sinFirma"], **dict.fromkeys(e.sueltos, motivo)}}


def decide(base: dict, anterior: Optional[dict], todas: Sequence[Cuenta], malos: dict[date, str], lunes: date) -> dict:
    """La firma de esta semana. ``base``: la primera, puesta por quien valida. ``anterior``: la que dejó esta misma función el lunes pasado."""
    antes = _leido(base, anterior)
    simple = base["simple"]["modelo"] if base.get("simple") else None
    regla = simple if antes.es == BAJADA and simple else base["modelo"]
    hoy = Hoy(lunes, list(todas), antes.cuenta)
    if motivo := no_se_sabe(hoy, regla, malos):
        return {**(anterior or base), "viva": _viva(base, antes, hoy, "no renueva", motivo)}
    ahora, porque = siguiente(antes, hoy, base["modelo"], simple)
    hizo = _hizo(antes, ahora.es)
    if ahora.es == RETIRADA:
        return {"modelo": base["modelo"], "firma": None, "rechazados": [{"modelo": regla, "motivo": porque}], "viva": _viva(base, ahora, hoy, hizo, porque)}
    hoy = hoy._replace(cuenta=ahora.cuenta)
    ahora = ahora._replace(sueltos=sueltos(hoy, simple if ahora.es == BAJADA else regla, antes.sueltos, base["firmados"]))
    return {**_firmada(base, ahora, hoy), "viva": _viva(base, ahora, hoy, hizo, porque)}


# --- Leer y escribir -------------------------------------------------------------------------------------------------------

def verdades(carpeta: Path) -> dict[str, Vista]:
    """Lo que pasó, con la última versión de cada precio y la misma definición de semana que usan los modelos."""
    from . import pronostico_consumo, pronostico_publica
    return {"precio-mayor": pronostico_publica.tabla(carpeta, "precio-mayor", Uso.PUBLICAR).verdad(),
            "precio-consumidor": pronostico_consumo.tabla(carpeta, Uso.PUBLICAR).verdad()}


def frenos(bases: dict) -> dict[tuple[str, str], float]:
    """El de cada regla firmada, y el mismo para la simple a la que bajaría. El rango más ancho es justo para los frenados: no lleva."""
    return {(p, r["modelo"]): b["freno"] for p, b in bases.items() if b.get("firma") for r in (b, b.get("simple")) if r}


def renueva(bases: dict, anteriores: dict, todas: Sequence[Cuenta], malos: dict[date, str], lunes: date) -> dict:
    """Cada pregunta con firma, por separado. La que nunca se firmó sigue como estaba: la primera firma no es automática."""
    return {p: decide(b, anteriores.get(p), [c for c in todas if c.pregunta == p], malos, lunes) if b.get("firma") else b for p, b in bases.items()}


def _json(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def deja(carpeta: Path, de_sellos: Path, salida: Path, lunes: date) -> dict:
    """Lo que llama la ronda (``ronda.py``), antes de sellar. Si no se puede, un error de valor con el motivo, y la firma anterior sigue hasta que vence."""
    if lunes.weekday():
        raise DatosNoSirven(f"la firma se revisa los lunes, y el {lunes} no lo es")
    buenos, malos = cuentas.sellos(de_sellos, lunes)
    bases = _json(FIRMA)
    firmas = renueva(bases, _json(salida), [*cuentas.del_examen(), *cuentas.de_sellos(buenos, verdades(carpeta), frenos(bases))], malos, lunes)
    salida.write_text(json.dumps(firmas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return firmas


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    try:
        firmas = deja(Path(argv[0]), Path(argv[1]), Path(argv[2]), date.fromisoformat(argv[3]))
    except (DatosNoSirven, KeyError, ValueError) as exc:
        print(f"::error::No se revisó la firma, y la anterior vence sola. {type(exc).__name__}: {exc}")
        return 1
    for p, f in firmas.items():
        print(f"{p}: {f['viva']['hizo']}. {f['viva']['porque']}" if "viva" in f else f"{p}: sin firma")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
