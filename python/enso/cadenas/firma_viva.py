"""La firma que se renueva sola: cada lunes mira lo que se selló y lo que pasó, y renueva, baja o retira, con su motivo en palabras.

Un pronóstico no se aprueba para siempre. La primera firma de cada pregunta la pone quien valida (``pronostico_firma.json``, con su examen); desde ahí decide
esta cuenta, cada lunes antes de pronosticar, y nadie tiene que venir:

* **Renueva** por 14 días si el rango de 80 % contuvo 65 o más de cada 100 valores en las últimas 26 semanas y 50 o más en las últimas 8.
* **Retira** si no, o si en el año ese rango salió de 70 a 90. Vuelve sola cuando, desde que se retiró y en sus últimas 26 semanas, contuvo de 75 a 90 en 8 o más. Con
  uno o dos alimentos no se juzgan las 26 ni las 8 juntas: por azar se retiraría uno bueno 59 o 21 de cada 100 años. Queda lo que se pide a cada uno, y el año.
* **Baja** un modelo a la regla simple si en las últimas 52 semanas no perdió menos que ella. Se mira cada 13. Bajado, sigue bajado aunque se retire y vuelva: para
  volver a ser el modelo, compite.
* **No dibuja** un rango que en el año salió de sus límites por más de 5 puntos.
* **Aparta un alimento** que contuvo menos de 45 en sus últimas 26 semanas, o del que solo se sabe qué pasó en menos de 4 de las últimas 8. Los demás siguen, y él ya
  no cuenta contra ellos.
* **No renueva** si faltan 3 de los últimos 4 sellos, o si de ningún alimento se sabe qué pasó: la firma anterior vence sola.

**No guarda memoria.** Cada lunes vuelve a contar desde el primero, con los sellos y con lo que hoy se sabe que pasó. Si el archivo se pierde, queda a medias, ese
lunes no corrió o la fuente corrige un dato, el lunes siguiente sale lo que tenía que salir.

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
from typing import Iterator, NamedTuple, Optional, Sequence

from . import firma_canasta as canasta
from . import firma_cuentas as cuentas
from .firma_cuentas import DEL_EXAMEN, MOVIDOS, PRIMERO, SELLO, SEMANA, Cuenta, Tramo, Tramos
from .pronostico_firma import FIRMA
from .pronostico_panel import DatosNoSirven, Uso, Vista, lunes_entre
from .pronostico_salto import limite

LARGA, CORTA, ANIO, CADA, AHORA = 26, 8, 52, 13, 4
#: Lo mínimo que contiene el rango de 80 %, en la ventana larga y en la corta, y en un solo alimento.
PIDE_LARGA, PIDE_CORTA, UN_ALIMENTO = 65, 50, 45
#: Desde cuántos alimentos y cuántos casos se juzgan juntos. Cuando el freno calla casi todo, un solo precio que se movió apagaría los cinco.
JUNTOS, CASOS = 3, 40
#: Para volver: cuántas semanas desde que se retiró, y cuánto tiene que contener en ellas. Con 65, uno que de verdad contiene 65 entraría y saldría tres veces en dos
#: años. Sin el 90, uno que contiene 97 volvería cada ocho semanas: un rango que no falla nunca tampoco dice la verdad. Se miran las últimas ``LARGA``: contando todo lo
#: de después de retirarse, tras una crisis de veinte semanas uno ya curado seguía apagado más de un año.
NUEVAS, VUELVE = 8, (75, 90)
#: rango → de cuánto a cuánto puede contener en un año, y cuántos puntos se le perdonan. Sin ellos, uno bueno perdería un rango 35 a 45 de cada 100 años.
LIMITES, PERDONA = {50: (43, 57), 80: (75, 85), 90: (85, 95)}, 5
#: Faltando ``FALTAN`` de los últimos ``SELLOS`` lunes, lo que hay en pantalla ya es viejo y la ronda está rota. Un sello que falta no se vio: no dice nada del rango.
FALTAN, SELLOS = 3, 4
#: El rango más ancho, en los casos agitados en que de verdad se usa: desde cuántos se juzga, y cuánto tiene que contener.
AGITADOS, PIDE_AGITADOS = 20, 60
DURA = timedelta(days=14)
FIRMADA, RETIRADA, BAJADA = "firmada", "retirada", "bajada"


class Estado(NamedTuple):
    """``baja``: si lleva la regla simple. ``desde``: el lunes en que se firmó, se bajó o se retiró. ``sueltos``: los alimentos apartados por fallar, con el lunes en
    que lo fueron. ``cuentan``: desde qué semana cuenta cada uno de los que volvieron: lo de antes ya lo pagaron."""

    es: str
    baja: bool
    desde: date
    sueltos: dict[str, date]
    cuentan: dict[str, date]


class Ventana(NamedTuple):
    """Lo que se sabe de una regla en unas semanas."""

    cuentas: list[Cuenta]

    @property
    def casos(self) -> int:
        return sum(c.casos for c in self.cuentas)

    @property
    def semanas(self) -> int:
        """Las que tienen algún caso publicado."""
        return len({c.semana for c in self.cuentas if c.casos})

    @property
    def sabidas(self) -> int:
        """Las que se sabe qué pasó, también si el freno no dejó publicar."""
        return len({c.semana for c in self.cuentas})

    @property
    def alimentos(self) -> int:
        return len({c.alimento for c in self.cuentas if c.casos})

    def contuvo(self, rango: int = 80) -> float:
        """De cada 100 valores, cuántos cayeron dentro."""
        return 100 * sum(getattr(c, f"en{rango}") for c in self.cuentas) / self.casos

    def de(self, alimento: str) -> "Ventana":
        return Ventana([c for c in self.cuentas if c.alimento == alimento])


class Hoy(NamedTuple):
    """Todo lo que hace falta para decidir un lunes. ``quienes``: los alimentos que cuentan."""

    lunes: date
    todas: list[Cuenta]
    quienes: tuple[str, ...]
    cuentan: dict[str, date]

    def ultimas(self, n: int, regla: str) -> Ventana:
        desde = {a: max(self.lunes - n * SEMANA, self.cuentan.get(a, date.min)) for a in self.quienes}
        return Ventana([c for c in self.todas if c.regla == regla and desde.get(c.alimento, date.max) <= c.semana < self.lunes])


def _n(x: float) -> str:
    """Con un decimal: «contuvo 65 y se piden 65» no explica por qué se retiró uno de 64,6."""
    return f"{x:.1f}".replace(".", ",")


# --- Las preguntas de cada lunes -------------------------------------------------------------------------------------------

def sin_sellos(malos: dict[date, str], lunes: date) -> str:
    """Por qué hoy no se puede renovar, o vacío."""
    ultimos = [(d, m) for d, m in sorted(malos.items()) if lunes - SELLOS * SEMANA <= d < lunes]
    cuales = "; ".join(f"{d}, {m}" for d, m in ultimos)
    return f"no cuentan {len(ultimos)} de los últimos {SELLOS} sellos ({cuales})" if len(ultimos) >= FALTAN else ""


def callados(hoy: Hoy, regla: str) -> dict[str, str]:
    """Los alimentos de los que casi no se sabe qué pasó, con su motivo. La fuente puede dejar de traer uno, y los aciertos de otro no dicen nada de él."""
    todo = hoy._replace(cuentan={}).ultimas(CORTA, regla)
    sabe = {a: todo.de(a).sabidas for a in hoy.quienes}
    return {a: f"solo se sabe qué pasó con su precio en {n} de las últimas {CORTA} semanas" for a, n in sabe.items() if n < CORTA // 2}


def sueltos(hoy: Hoy, regla: str, antes: dict[str, date]) -> dict[str, date]:
    """Los alimentos cuyo rango falla más de la mitad de las veces. Uno apartado vuelve con semanas nuevas, como una regla retirada."""
    quedan = {a: d for a, d in antes.items() if a not in hoy.quienes}
    for a in hoy.quienes:
        suya = hoy.ultimas(LARGA, regla).de(a)
        if a in antes:
            suelto = not _de_nuevo(suya, antes[a], VUELVE[0])
        else:
            suelto = suya.semanas >= CORTA and suya.contuvo() < UN_ALIMENTO
        if suelto:
            quedan[a] = antes.get(a, hoy.lunes)
    return quedan


def _de_nuevo(v: Ventana, desde: date, pide: float, tope: float = 100) -> bool:
    nuevas = Ventana([c for c in v.cuentas if c.semana >= desde])
    return nuevas.semanas >= NUEVAS and pide <= nuevas.contuvo() <= tope


def no_sostiene(hoy: Hoy, regla: str) -> str:
    """Por qué el rango ya no es cierto, o vacío. Una racha corta no basta: la corta pide menos que la larga. Sin ningún caso publicado no hay de qué acusarlo."""
    for n, pide in ((LARGA, PIDE_LARGA), (CORTA, PIDE_CORTA)):
        v = hoy.ultimas(n, regla)
        if v.alimentos >= JUNTOS and v.casos >= CASOS and v.contuvo() < pide:
            return f"en las últimas {n} semanas el rango de 80 % contuvo {_n(v.contuvo())} de cada 100 valores, y se piden {pide}"
    if 80 in rangos(hoy, regla):
        return ""
    return f"en el último año el rango de 80 % contuvo {_n(hoy.ultimas(ANIO, regla).contuvo())} de cada 100 valores, y se piden de 70 a 90"


def rangos(hoy: Hoy, regla: str) -> list[int]:
    """Los que contienen lo que prometen. Para volver solo se mira el de 80 %, así que solo a él se le olvida lo de antes: uno de 90 que era falso lo sigue siendo."""
    entero = hoy._replace(cuentan={}).ultimas(ANIO, regla)
    return [r for r in LIMITES if _cabe(hoy.ultimas(ANIO, regla) if r == 80 else entero, r)]


def _cabe(anio: Ventana, rango: int) -> bool:
    """Con menos de medio año no se juzga un año: queda lo que dijo el examen."""
    de, a = LIMITES[rango]
    return anio.semanas < LARGA or de - PERDONA <= anio.contuvo(rango) <= a + PERDONA


def _mismas(hoy: Hoy, regla: str, simple: str) -> list[tuple[Cuenta, Cuenta]]:
    """Las del último año en que respondieron las dos, sobre los mismos casos. Con otras, perdería la que se atrevió en las semanas difíciles."""
    suyas, otras = ({(c.alimento, c.semana, c.de): c for c in hoy.ultimas(ANIO, r).cuentas if c.casos} for r in (regla, simple))
    return [(c, otras[k]) for k, c in suyas.items() if k in otras and c.casos == otras[k].casos]


def ya_no_gana(hoy: Hoy, regla: str, simple: str, empieza: date) -> bool:
    """Si en el último año el modelo no perdió menos que la regla simple. Una vez por trimestre: mirándolo cada lunes, caería por azar. La simple también tiene que
    sostener su rango: bajar a una que se retira el lunes siguiente es apagar el pronóstico."""
    if (hoy.lunes - empieza) // SEMANA % CADA or no_sostiene(hoy, simple):
        return False
    parejas = _mismas(hoy, regla, simple)
    return len({c.semana for c, _ in parejas}) >= LARGA and sum(c.perdida - otra.perdida for c, otra in parejas) >= 0


# --- La decisión -----------------------------------------------------------------------------------------------------------

def _simple(base: dict) -> Optional[str]:
    return (base.get("simple") or {}).get("modelo")


def _regla(base: dict, baja: bool) -> str:
    return _simple(base) if baja else base["modelo"]


def siguiente(antes: Estado, hoy: Hoy, base: dict) -> tuple[Estado, str]:
    """El estado de esta semana, y por qué cambió o sigue. ``antes`` ya trae los alimentos apartados de hoy."""
    regla, simple, lunes = _regla(base, antes.baja), _simple(base), hoy.lunes
    if antes.es == RETIRADA:
        de, a = VUELVE
        desde = max(antes.desde, _vistas(lunes))
        if hoy.quienes and _de_nuevo(hoy.ultimas(LARGA, regla), desde, de, a):
            cuentan = _cuentan(hoy.cuentan, dict.fromkeys(hoy.quienes, desde))
            return antes._replace(es=FIRMADA, desde=lunes, cuentan=cuentan), f"desde el {desde} el rango de 80 % contuvo de {de} a {a} de cada 100 valores"
        return antes, f"retirada desde el {antes.desde}: todavía no contiene de {de} a {a} de cada 100 en {NUEVAS} semanas o más"
    if motivo := no_sostiene(hoy, regla) if hoy.quienes else f"ningún alimento contuvo {UN_ALIMENTO} de cada 100 valores":
        return antes._replace(es=RETIRADA, desde=lunes), motivo
    if simple and not antes.baja and ya_no_gana(hoy, regla, simple, _empieza(base)):
        return antes._replace(baja=True, desde=lunes), f"en el último año {regla} no perdió menos que {simple}: se usa la regla simple"
    return antes, _sigue(hoy, regla)


def _sigue(hoy: Hoy, regla: str) -> str:
    """Si en las últimas ocho el freno no dejó publicar nada, no hay cifra que dar."""
    va = [(n, hoy.ultimas(n, regla)) for n in (LARGA, CORTA)]
    return "el rango de 80 % contuvo " + " y ".join(f"{_n(v.contuvo())} de cada 100 valores en las últimas {n} semanas" for n, v in va if v.casos)


def _vistas(lunes: date) -> date:
    """Desde qué semana se mira a uno que quiere volver. Lo de antes no cuenta después contra él: volvería para irse el lunes siguiente."""
    return lunes - LARGA * SEMANA


def _empieza(base: dict) -> date:
    """El primer lunes que cuenta esta firma. Una nueva, de quien valida, empieza firmada, pero lo que ese mismo modelo hizo antes sigue contando: firmar otra vez no
    borra una mala racha."""
    return date.fromisoformat(base["empieza"]) if "empieza" in base else PRIMERO


def _ahora(hoy: Hoy, regla: str, base: dict) -> dict:
    """Cómo le fue a cada alimento en las últimas cuatro semanas: el margen de dos años puede estar fallando justo hoy, y eso se dice."""
    v = hoy.ultimas(AHORA, regla)
    va = {"desde": (hoy.lunes - AHORA * SEMANA).isoformat(), "hasta": (hoy.lunes - timedelta(days=1)).isoformat()}
    suyas = {a: v if a == "juntos" else v.de(a) for a in base["ahora"]}
    return {**base["ahora"], **{a: {**va, "casos": s.casos, "cobertura80": round(s.contuvo(), 1)} for a, s in suyas.items() if s.casos}}


def _viva(e: Estado, hoy: Hoy, regla: str, hizo: str, porque: str) -> dict:
    semanas = {de: len({c.semana for c in hoy.ultimas(LARGA, regla).cuentas if c.de == de}) for de in (SELLO, DEL_EXAMEN)}
    return {"es": BAJADA if e.baja and e.es == FIRMADA else e.es, "baja": e.baja, "desde": e.desde.isoformat(), "sueltos": {a: d.isoformat() for a, d in e.sueltos.items()},
            "revisado": hoy.lunes.isoformat(), "hizo": hizo, "porque": porque, "semanas": semanas}


def _hizo(antes: Estado, ahora: Estado) -> str:
    if antes.es == ahora.es:
        return "sigue retirada" if ahora.es == RETIRADA else "renueva" if antes.baja == ahora.baja else "baja"
    return "retira" if ahora.es == RETIRADA else "vuelve"


def _ancha(movidas: Optional[dict], hoy: Hoy) -> Optional[dict]:
    """La regla de rango más ancho sigue mientras se sostenga en todos sus casos. Los agitados de un año son pocos: solo la quitan si falla en muchos de ellos."""
    if not movidas:
        return None
    usados, calla = hoy.ultimas(ANIO, movidas["modelo"] + MOVIDOS), not hoy.ultimas(CORTA, movidas["modelo"]).casos
    falla = usados.casos >= AGITADOS and usados.contuvo() < PIDE_AGITADOS
    return None if calla or falla or no_sostiene(hoy, movidas["modelo"]) else movidas


def _firmada(base: dict, e: Estado, hoy: Hoy, aparte: dict[str, str]) -> dict:
    """La firma por dos semanas más, con lo que hoy se puede dibujar. Bajada, lleva la regla simple con el examen de ella."""
    con = {**base, **base["simple"]} if e.baja else base
    return {**con, "vence": (hoy.lunes + DURA).isoformat(), "dibuja": [r for r in rangos(hoy, con["modelo"]) if r in con["dibuja"]],
            "ahora": _ahora(hoy, con["modelo"], con), "movidas": _ancha(con.get("movidas"), hoy._replace(quienes=tuple(base["firmados"]))),
            "firmados": [a for a in hoy.quienes if a not in con["sinFirma"]], "sinFirma": {**con["sinFirma"], **aparte}}


def _cuentan(antes: dict[str, date], nuevas: dict[str, date]) -> dict[str, date]:
    return {**antes, **{a: max(d, antes.get(a, d)) for a, d in nuevas.items()}}


def _sin(hoy: Hoy, fuera: dict, vuelven: dict[str, date]) -> Hoy:
    return hoy._replace(quienes=tuple(a for a in hoy.quienes if a not in fuera), cuentan=_cuentan(hoy.cuentan, vuelven))


def _aparta(antes: Estado, hoy: Hoy, regla: str) -> tuple[Estado, Hoy]:
    """Saca de la cuenta a los que fallan y devuelve a los que ya se sostienen, sin lo malo de antes."""
    fuera = sueltos(hoy, regla, antes.sueltos)
    vuelven = {a: max(d, _vistas(hoy.lunes)) for a, d in antes.sueltos.items() if a not in fuera}
    return antes._replace(sueltos=fuera, cuentan=_cuentan(antes.cuentan, vuelven)), _sin(hoy, fuera, vuelven)


def _un_lunes(base: dict, anterior: dict, antes: Estado, hoy: Hoy, motivo: str) -> tuple[dict, Estado]:
    """La firma de ese lunes y cómo queda. ``motivo``: por qué faltan sellos, o vacío."""
    regla = _regla(base, antes.baja)
    callan = callados(hoy, regla)
    if not motivo and len(callan) == len(hoy.quienes):
        motivo = f"no se sabe qué pasó en {CORTA // 2} de las últimas {CORTA} semanas con ningún alimento"
    if motivo:
        return {**anterior, "viva": _viva(antes, hoy, regla, "no renueva", motivo)}, antes
    antes, hoy = _aparta(antes, _sin(hoy, callan, {}), regla)
    ahora, porque = siguiente(antes, hoy, base)
    viva = {"viva": _viva(ahora, hoy, regla, _hizo(antes, ahora), porque)}
    if ahora.es == RETIRADA:
        return {"modelo": base["modelo"], "firma": None, "rechazados": [{"modelo": regla, "motivo": porque}], **viva}, ahora
    fallan = dict.fromkeys(ahora.sueltos, f"en sus últimas {LARGA} semanas el rango de 80 % contuvo menos de {UN_ALIMENTO} de cada 100 valores")
    return {**_firmada(base, ahora, hoy, {**fallan, **callan}), **viva}, ahora


def cada_lunes(base: dict, todas: Sequence[Cuenta], malos: dict[date, str], lunes: date) -> Iterator[dict]:
    """La firma de cada lunes, desde el primero hasta ese. ``base``: la que puso quien valida. ``malos``: los lunes sin un sello que cuente."""
    firma, estado, todas, quienes = base, Estado(FIRMADA, False, _empieza(base), {}, {}), list(todas), tuple(base["firmados"])
    for cada in lunes_entre(_empieza(base), lunes):
        cuentan = _cuentan(estado.cuentan, dict.fromkeys(quienes, estado.desde)) if estado.es == RETIRADA else estado.cuentan
        firma, estado = _un_lunes(base, firma, estado, Hoy(cada, todas, quienes, cuentan), sin_sellos(malos, cada))
        yield firma


def decide(base: dict, todas: Sequence[Cuenta], malos: dict[date, str], lunes: date) -> dict:
    """La de ese lunes. Antes del primero, la de quien valida."""
    return [base, *cada_lunes(base, todas, malos, lunes)][-1]


# --- Leer y escribir -------------------------------------------------------------------------------------------------------

def verdades(carpeta: Path, preguntas: Sequence[str]) -> dict[str, Vista]:
    """Lo que pasó, con la última versión de cada precio y la misma definición de semana que usan los modelos. Si no se puede leer una pregunta, las demás siguen: la
    que falta deja de saberse, y a las cuatro semanas deja de renovarse."""
    from .pronostico_cuestiones import tabla
    salen = {}
    for p in preguntas:
        try:
            salen[p] = tabla(carpeta, p, Uso.PUBLICAR).verdad()
        except (DatosNoSirven, OSError) as exc:
            print(f"::warning::No se sabe qué pasó con {p}. {type(exc).__name__}: {exc}")
    return salen


def tramos(bases: dict) -> Tramos:
    """De cada regla firmada, los casos que se publicaron: los que dejó pasar el freno y no venían de un salto. Lo mismo de la simple a la que bajaría. La de rango más
    ancho, todos, y aparte los que de verdad usa."""
    salen = {}
    for p, b in bases.items():
        if b.get("firma"):
            salen |= {(p, r): (Tramo(r, hasta=b["freno"], salto=limite(r)),) for r in (_simple(b), b["modelo"]) if r}
        if m := b.get("movidas"):
            salen[p, m["modelo"]] = (Tramo(m["modelo"]), Tramo(m["modelo"] + MOVIDOS, max(b["freno"], m["masDe"]), m["hasta"], limite(m["modelo"])))
    return salen


def renueva(bases: dict, todas: Sequence[Cuenta], malos: dict[date, str], lunes: date) -> dict:
    """Cada pregunta con firma, por separado. La que nunca se firmó sigue como estaba: la primera firma no es automática."""
    return {p: decide(b, [c for c in todas if c.pregunta == p], malos, lunes) if b.get("firma") else b for p, b in bases.items()}


def de_lo_basico(carpeta: Path, rama: Path, lunes: date) -> dict:
    """La de lo básico por departamento, con las mismas reglas. Va aparte porque sus sellos y su primera firma van aparte. Retirada, lleva igual su examen: sin él no se
    podría seguir sellando, y sin sellos no volvería nunca."""
    base = canasta.primera()
    if not base.get("firma"):
        return base
    return {**{k: base[k] for k in canasta.SU_EXAMEN}, **decide(base, *canasta.todas(carpeta, rama, lunes), lunes)}


def _las_primeras(salida: Path) -> dict:
    """Las firmas de quien valida. Escribir encima de ellas haría que una retirada fuera para siempre."""
    bases = json.loads(FIRMA.read_text(encoding="utf-8"))
    if salida.name == FIRMA.name or any("viva" in b for b in bases.values()):
        raise DatosNoSirven(f"{FIRMA.name} lo escribe quien valida, y nunca esta cuenta")
    return bases


def deja(carpeta: Path, de_sellos: Path, salida: Path, lunes: date) -> dict:
    """Lo que llama la ronda (``ronda.py``), antes de sellar. Si no se puede, un error de valor con el motivo, y la firma anterior sigue hasta que vence."""
    if lunes.weekday():
        raise DatosNoSirven(f"la firma se revisa los lunes, y el {lunes} no lo es")
    bases = _las_primeras(salida)
    como = tramos(bases)
    buenos, malos = cuentas.sellos(de_sellos, lunes, como)
    todas = [*cuentas.del_examen(), *cuentas.de_sellos(buenos, verdades(carpeta, [p for p, b in bases.items() if b.get("firma")]), como)]
    firmas = {**renueva(bases, todas, malos, lunes), canasta.PREGUNTA: de_lo_basico(carpeta, de_sellos.parent, lunes)}
    a_medias = salida.with_suffix(".nueva")
    a_medias.write_text(json.dumps(firmas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    a_medias.replace(salida)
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
