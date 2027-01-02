"""La señal de posible desabastecimiento de GLP vehicular por provincia, a prueba hasta febrero de 2027 (docs/tablero/glp-senal.md).

    python -m enso.tablero.glp leer --doc senal.json              # lee la lista y pone al día el documento
    python -m enso.tablero.glp leer --doc senal.json --archivo A.csv --archivo B.csv   # lo mismo con listas ya bajadas
    python -m enso.tablero.glp sitio --doc senal.json --salida public/tablero/glp/senal.json

Solo salen cuentas por provincia y día. Una falla de la red deja el documento anterior y anota el intento; un archivo cortado,
con otro formato o con cuentas que no se creen esconde la señal y dice por qué. ``config/senal-glp.json`` tiene dos interruptores:
``encendida``, la señal, y ``cuentas``, lo que se guarda para el año siguiente. Con los dos apagados no se pide nada.
Salida: 0 bien (también si no había nada nuevo), 1 si la lectura falló, la señal quedó escondida o ``cuentas.json`` no se pudo guardar.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Iterable, Iterator, NamedTuple

from . import glp_diario as diario, glp_regla as regla
from .ext_base import LIMA, desde_iso, iso
from .glp_cuenta import ArchivoRaro, Lector, lee

RAIZ = Path(__file__).resolve().parents[3]
SEMILLA = Path(__file__).resolve().parent / "datos" / "glp_semilla.csv"
INTERRUPTOR = RAIZ / "config" / "senal-glp.json"
ESQUEMA, MUESTRA = "glp-senal/1", 14
#: Junto al documento quedan las cuentas que pasan de un año al otro (``glp_diario``). El sitio no las publica.
CUENTAS = "cuentas.json"
NOTA = ("Señal a prueba de este observatorio, no oficial. Dice en qué provincias menos grifos de lo habitual registraron su precio de GLP vehicular en "
        "OSINERGMIN dos días seguidos: un posible desabastecimiento, sin confirmar. No ve un desabastecimiento de todo el país, ni balones, gasolina o diésel. "
        "Que una provincia no salga no quiere decir que haya gas.")
#: Un día está completo si tiene registros a esta hora: la lista se genera a mediodía, y del último día puede traer la mañana.
HORA_COMPLETO = 20
#: Un día con menos de la décima parte de los registros de uno normal es una fecha suelta mal escrita.
SUELTO = 10
MALAS, FUERA_DE_LISTA = .02, .05
ENTRE_LECTURAS, TRAS_NEGATIVA = timedelta(hours=20), timedelta(days=7)
#: Pasados estos días la pantalla la esconde (``VIGENCIA`` en senal-glp.js). Desde el segundo se busca si la lista cambió de nombre.
VIGENCIA, QUIETA = timedelta(days=4), timedelta(days=3)


class NoSeCree(RuntimeError):
    """Se leyó, pero no se muestra. ``motivo``: uno de los del contrato."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class Tramo(NamedTuple):
    """De qué día a qué día sirve lo leído, y en cuáles hubo registros."""

    inicio: int
    fin: int
    vistos: frozenset


# --- De lo leído a los días ------------------------------------------------------------------------------------------

def _dia(n: int) -> str:
    return date.fromordinal(n).isoformat()


def _recien_empieza(dias: dict, hoy: date) -> bool:
    """La lista nueva de un año: solo trae registros de hoy o, en la primera quincena de enero, ninguno."""
    return min(dias) == hoy.toordinal() if dias else hoy.month == 1 and hoy.day <= 15


def tramo(lector: Lector, hoy: date, a_medias: bool = False) -> Tramo:
    """``a_medias``: el primer día llegó incompleto (se pidió solo el final del archivo)."""
    total, dias = sum(lector.por_dia.values()), lector.por_dia
    if _recien_empieza(dias, hoy):
        return Tramo(hoy.toordinal(), hoy.toordinal() - 1, frozenset())
    buenos = [d for d, n in dias.items() if d < hoy.toordinal() and n * len(dias) * SUELTO >= total]
    if not buenos:
        raise NoSeCree("formato", f"ningún día con registros que se puedan usar, en {lector.filas} filas")
    fin = max(buenos)
    if lector.horas[fin] < HORA_COMPLETO:
        fin -= 1
    return Tramo(min(buenos) + a_medias, fin, frozenset(d for d in dias if min(buenos) <= d <= fin))


def revisa(lector: Lector) -> None:
    """Lo que delata un cambio de formato aunque las columnas sigan ahí."""
    malas = sum(lector.malas.values())
    if malas > MALAS * lector.filas:
        raise NoSeCree("formato", f"{malas} de {lector.filas} filas no se entienden: {dict(lector.malas)}")
    fuera = sum(1 for lugar, _ in lector.registros if lugar is None)
    if fuera > FUERA_DE_LISTA * len(lector.registros):
        raise NoSeCree("formato", f"{fuera} de {len(lector.registros)} grifos en provincias que no están en la lista del INEI")


# --- El documento ----------------------------------------------------------------------------------------------------

def _fila_dia(dia: int, cuenta: regla.Dia | None) -> dict:
    """Un día de la historia. Sin juzgar, ``juzgadas`` es null: no es lo mismo que «ninguna»."""
    juzgadas = regla.juzga(cuenta.lugares, cuenta.pais) if cuenta and not regla.no_creible(cuenta) else None
    return {"dia": _dia(dia), "juzgadas": len(juzgadas or ()) or None, "posibles": regla.posibles(juzgadas or {})}


def _provincias(cuenta: regla.Dia) -> list[dict]:
    puntos = regla.juzga(cuenta.lugares, cuenta.pais)
    alarma = set(regla.posibles(puntos))
    return [{"ubigeo": k, "habituales": cuenta.lugares[k][0], "sin2": cuenta.lugares[k][1], "puntos": round(100 * p), "posible": k in alarma}
            for k, p in sorted(puntos.items())]


def _vacio(estado: str, motivo: str | None = None, **mas) -> dict:
    return {"schema": ESQUEMA, "nota": NOTA, "estado": estado, "motivo": motivo, "origen": None, "leidoEn": None, "datosHasta": None, "desde": None,
            "intento": None, "marca": None, "pais": None, "provincias": [], "dias": [], "lector": None, "relevo": None, "difieren": None, "lecturas": None} | mas


def _historia(dias: dict[int, regla.Dia], hasta: int, antes: Iterable[dict] = ()) -> list[dict]:
    """Los últimos ``MUESTRA`` días. Los que esta lectura no alcanza a juzgar quedan como los dejó la anterior."""
    previos = {d["dia"]: d for d in antes}
    return [_fila_dia(d, dias.get(d)) if d in dias else previos.get(_dia(d)) or _fila_dia(d, None) for d in range(hasta - MUESTRA + 1, hasta + 1)]


def arma(dias: dict[int, regla.Dia], antes: Iterable[dict] = ()) -> dict:
    """El documento con lo que se pudo juzgar. El último día tiene que ser creíble."""
    ultimo = max(dias)
    motivo = regla.no_creible(dias[ultimo])
    if motivo:
        (todos, sin), callados = dias[ultimo].pais, dias[ultimo].callados
        raise NoSeCree(motivo, f"{_dia(ultimo)}: {todos} grifos habituales en el país, {callados} callados ese día y {sin} dos días seguidos")
    (todos, sin), provincias = dias[ultimo].pais, _provincias(dias[ultimo])
    return _vacio("bien", datosHasta=_dia(ultimo), pais={"habituales": todos, "sin2": sin}, provincias=provincias,
                  dias=_historia(dias, ultimo, antes))


def dias_de_lectura(lector: Lector, hoy: date, a_medias: bool) -> tuple[Tramo, dict[int, regla.Dia]]:
    t = tramo(lector, hoy, a_medias)
    return t, {d: regla.cuenta(lector.registros, d) for d in regla.juzgables(t.vistos, t.inicio, t.fin - MUESTRA + 1, t.fin)}


def de_lectura(t: Tramo, dias: dict[int, regla.Dia], antes: dict | None) -> dict:
    """Lo que dice una lectura. Con menos de 29 días en el archivo todavía no hay con qué comparar, y eso no es «ninguna señal»."""
    previos = (antes or {}).get("dias") or []
    _no_retrocede(t.fin, antes)
    if dias:
        return arma(dias, previos)
    if t.fin - t.inicio >= regla.ATRAS:  # historia hay: lo que faltan son los últimos días
        raise NoSeCree("cortado", f"faltan días en la lista: llega al {_dia(t.fin)} y no hay dos seguidos que se puedan juzgar")
    return _vacio("sin_historia", desde=_dia(t.inicio + regla.ATRAS), datosHasta=_dia(t.fin) if t.fin >= t.inicio else None, dias=_historia({}, t.fin, previos))


def de_cuentas(c: dict, dias: dict[int, regla.Dia], hoy: date, antes: dict) -> dict:
    """Lo mismo, con lo que ya contó el equipo del Perú (``glp_equipo``)."""
    fin = date.fromisoformat(c["hasta"]).toordinal() if c["hasta"] else hoy.toordinal() - 1
    _no_retrocede(fin, antes)
    # Con ``desde``, el último día no se pudo juzgar: uno anterior solo sirve si sigue vigente.
    if dias and (not c["desde"] or hoy - date.fromordinal(max(dias)) <= VIGENCIA):
        return arma(dias, antes["dias"])
    return _vacio("sin_historia", desde=c["desde"] or _dia(fin + 1 + regla.ATRAS), datosHasta=c["hasta"], dias=_historia({}, fin, antes["dias"]))


def _no_retrocede(fin: int, antes: dict | None) -> None:
    """Un archivo que termina antes que el anterior es una copia vieja. Uno que empieza de nuevo (año nuevo) termina después."""
    visto = (antes or {}).get("datosHasta")
    if visto and _dia(fin) < visto:
        raise NoSeCree("atras", f"la lista llega al {_dia(fin)} y ya se había visto el {visto}")


def de_semilla(ruta: Path = SEMILLA) -> dict[int, regla.Dia]:
    """Las cuentas de septiembre a diciembre de 2026 que hizo el propietario en su computadora: {día: cuenta}."""
    dias: dict[int, dict] = {}
    with open(ruta, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            dias.setdefault(date.fromisoformat(r["dia"]).toordinal(), {})[r["ubigeo"]] = (int(r["habituales"]), int(r["sin2"]))
    # «PE» es el total: lo que no está en una provincia de la lista va junto, sin provincia.
    out = {}
    for d, lugares in dias.items():
        todos, sin = lugares.pop("PE")
        lugares[None] = todos - sum(u for u, _ in lugares.values()), sin - sum(s for _, s in lugares.values())
        out[d] = regla.Dia(lugares, 0)
    return out


def inicial() -> dict:
    """El documento de antes de la primera lectura."""
    return arma(de_semilla()) | {"origen": "semilla"}


# --- La corrida de cada día ------------------------------------------------------------------------------------------

def encendida(ruta: Path = INTERRUPTOR, *, que: str = "encendida") -> bool:
    """La señal o, con ``que="cuentas"``, lo que se guarda para el año siguiente. Solo ``true`` enciende: si falta o no se entiende, apagada."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8")).get(que) is True
    except (OSError, ValueError, AttributeError):
        return False


def lee_el_peru(ruta: Path = INTERRUPTOR) -> bool:
    """Si la computadora del Perú es el primer lector (``glp_equipo``)."""
    return encendida(ruta, que="equipo")


def _abre(ruta: Path) -> dict | None:
    try:
        doc = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) and doc.get("schema") == ESQUEMA else None


def _guarda(ruta: Path, doc: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = ruta.with_suffix(".tmp")
    nuevo.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    nuevo.replace(ruta)


def toca_esperar(doc: dict | None, ahora: datetime, forzar: bool = False) -> str | None:
    """Por qué no se pide hoy desde GitHub: ya se leyó, o el servidor dijo que no hace menos de una semana."""
    lecturas = (doc or {}).get("lecturas")  # sin ellas, el documento es de cuando solo leía GitHub
    intento = lecturas["github"] if lecturas else (doc or {}).get("intento")
    if not intento:
        return None
    hace = ahora - desde_iso(intento["en"])
    if intento["motivo"] == "negado":
        return "OSINERGMIN no dejó leer la lista hace menos de siete días" if hace < TRAS_NEGATIVA and not forzar else None
    return "la lista ya se pidió en las últimas 20 horas" if hace < ENTRE_LECTURAS else None


def _de_archivos(rutas: Iterable[Path]) -> Iterator[Lector]:
    for ruta in rutas:
        with open(ruta, "rb") as f:
            yield lee(iter(lambda: f.read(1 << 20), b""))


def junta(lectores: Iterable[Lector]) -> Lector:
    """Varias listas como una sola: con la de 2026 y la de 2027, enero se puede juzgar desde el primer día."""
    primero, *otros = lectores
    for otro in otros:
        for clave, dias in otro.registros.items():
            primero.registros.setdefault(clave, set()).update(dias)
        primero.filas += otro.filas
        primero.malas += otro.malas
        primero.por_dia += otro.por_dia
        primero.horas = {d: max(primero.horas.get(d, 0), otro.horas.get(d, 0)) for d in {*primero.horas, *otro.horas}}
    return primero


def _lee(base: dict, hoy: date, archivos: list[Path], baja: Callable) -> tuple[Lector | None, str, dict | None]:
    if archivos:
        return junta(_de_archivos(archivos)), "entero", None
    hasta = base["datosHasta"]
    r = baja(base["marca"], bool(hasta) and hoy - date.fromisoformat(hasta) > QUIETA)
    print(f"lectura: {r.como}, {r.bytes / 1e6:.1f} MB, última modificación {r.marca.get('modificado') or 's/d'}")
    return r.lector, r.como, r.marca


def _vale_la_de_antes(nuevo: dict, antes: dict, hoy: date) -> bool:
    """La lista de enero sola todavía no alcanza, y lo último que se juzgó sigue vigente: se muestra eso, con su fecha."""
    return nuevo["estado"] == "sin_historia" and antes["estado"] == "bien" and hoy - date.fromisoformat(antes["datosHasta"]) <= VIGENCIA


def _concuerda(doc: dict, lecturas: dict | None, lector: str, dias: dict[int, regla.Dia]) -> dict:
    """Si el otro lector contó otra cosa el mismo día, se dice; si ni los grifos son los mismos, no se sabe a cuál creerle."""
    from .glp_orden import compara
    difieren = compara(lecturas, lector, dias)
    if difieren and not difieren["provincias"]:
        raise NoSeCree("discrepan", f"del {difieren['dia']}, una lectura desde el Perú y otra desde GitHub no cuentan los mismos grifos")
    return doc | {"difieren": difieren}


class _Noche(NamedTuple):
    """Con qué se arma el documento: quién leyó, cuándo y por qué no leyó el primero."""

    base: dict
    ahora: datetime
    lector: str
    en: str
    relevo: str | None
    apunta: Callable  # recibe las cuentas para el año siguiente de cada lectura que se cree

    def cierra(self, como: str, motivo: str | None, dias: dict | None = None) -> dict:
        from .glp_orden import anota
        return {"intento": {"en": self.en, "como": como, "motivo": motivo}, "lecturas": anota(self.base.get("lecturas"), self.lector, self.en, motivo, dias)}

    def no_llego(self, motivo: str, dice: object) -> dict:  # lo de antes sigue siendo cierto, con su fecha
        print(f"::warning::GLP: no se pudo leer la lista ({motivo}): {dice}")
        return self.base | self.cierra("nada", motivo)

    def esconde(self, motivo: str, dice: object, dias: dict | None = None) -> dict:
        print(f"::warning::GLP: la señal se esconde ({motivo}): {dice}")
        return _vacio("oculto", motivo, datosHasta=self.base["datosHasta"], dias=self.base["dias"], leidoEn=self.en, origen="osinergmin",
                      lector=self.lector, relevo=self.relevo) | self.cierra("nada", motivo, dias)

    def muestra(self, nuevo: dict, como: str, marca: dict | None, dias: dict[int, regla.Dia]) -> dict:
        base, cierre = self.base, self.cierra(como, None, dias)
        if _vale_la_de_antes(nuevo, base, self.ahora.date()):
            return base | {"marca": None} | cierre  # sin marca: mañana se vuelve a leer aunque la lista no cambie
        return nuevo | {"origen": "osinergmin", "leidoEn": self.en, "marca": marca, "lector": self.lector, "relevo": self.relevo} | cierre


def _desde_github(n: _Noche, archivos: list[Path], baja: Callable) -> dict:
    from .glp_red import NoLlego
    dias, hoy = {}, n.ahora.date()
    try:
        lector, como, marca = _lee(n.base, hoy, archivos, baja)
        if lector is None:
            return n.base | n.cierra(como, None)
        revisa(lector)
        t, dias = dias_de_lectura(lector, hoy, como == "final")
        nuevo = _concuerda(de_lectura(t, dias, n.base), n.base.get("lecturas"), n.lector, dias)
        n.apunta(diario.por_dia(lector.registros, t.inicio, t.vistos))
        return n.muestra(nuevo, como, marca, dias)
    except NoLlego as e:
        return n.no_llego(e.motivo, e)
    except (ArchivoRaro, NoSeCree) as e:
        return n.esconde(e.motivo, e, dias)


def _desde_el_peru(n: _Noche, peru) -> dict:
    from .glp_orden import LA_LISTA_ESTA_MAL, dias_de, registraron
    if peru.motivo in LA_LISTA_ESTA_MAL:
        return n.esconde(peru.motivo, "lo dice el equipo del Perú")
    if peru.motivo:
        return n.no_llego(peru.motivo, "lo dice el equipo del Perú")
    dias = dias_de(peru.cuentas)
    try:
        nuevo = _concuerda(de_cuentas(peru.cuentas, dias, n.ahora.date(), n.base), n.base.get("lecturas"), n.lector, dias)
        n.apunta(registraron(peru.cuentas))
        # La marca de GitHub queda: si la lista no cambió desde su última lectura, no hace falta que la baje entera.
        return n.muestra(nuevo, peru.cuentas["como"], n.base["marca"], dias)
    except NoSeCree as e:
        return n.esconde(e.motivo, e, dias)


def _relevo(base: dict, peru) -> str | None:
    """Por qué lee GitHub y no el equipo del Perú. Si ese equipo no lee, o nunca leyó, GitHub no releva a nadie."""
    if peru is None:
        return None
    if peru.motivo:
        return peru.motivo
    return "sin_llegar" if (base.get("lecturas") or {}).get("peru") else None


def corre(antes: dict | None, ahora: datetime, archivos: list[Path], baja: Callable, peru=None, apunta: Callable = lambda por_dia: None) -> dict:
    """El documento de hoy. ``antes``: el de la última corrida; ``ahora``: con la zona de Lima; ``peru``: lo que dejó esta noche el
    equipo del Perú (``glp_orden.Peru``), o None si ese equipo no lee."""
    from .glp_orden import anota, le_toca_a_github
    base = antes or inicial()
    if not le_toca_a_github(peru):
        return _desde_el_peru(_Noche(base, ahora, "peru", peru.en, None, apunta), peru)
    if peru and peru.motivo:  # no leyó, y dijo por qué
        base = base | {"lecturas": anota(base.get("lecturas"), "peru", peru.en, peru.motivo)}
    return _desde_github(_Noche(base, ahora, "github", iso(ahora), _relevo(base, peru), apunta), archivos, baja)


def _anotador(ruta: Path) -> tuple[Callable, list]:
    """Lo que guarda las cuentas de dos días junto al documento, y la lista de sus fallas. Una falla suya no toca la señal."""
    fallas: list[str] = []

    def apunta(por_dia: dict) -> None:
        if not encendida(que="cuentas"):
            return
        try:
            print(f"GLP: {diario.anota(ruta, por_dia)} días en {ruta.name}")
        except (diario.NoSeEntiende, OSError) as e:
            fallas.append(type(e).__name__)
            print(f"::error::GLP: las cuentas para enero no se guardaron y el archivo queda como estaba: {e}")
    return apunta, fallas


def _hay_para_que() -> bool:
    """La lista se pide para la señal o para las cuentas. Con la señal apagada lo dice, para que nadie tome la corrida por un descuido."""
    if encendida():
        return True
    cuentas = encendida(que="cuentas")
    print(f"::notice::GLP: señal apagada en config/senal-glp.json; {'se lee solo para guardar las cuentas' if cuentas else 'no se pide nada'}.")
    return cuentas


def leer(a: argparse.Namespace, ahora: datetime, baja: Callable) -> int:
    if not _hay_para_que():
        return 0
    from .glp_orden import del_peru, le_toca_a_github
    antes, peru = _abre(a.doc), del_peru(getattr(a, "peru", None), ahora) if lee_el_peru() else None
    espera = None if a.archivo or not le_toca_a_github(peru) else toca_esperar(antes, ahora, a.forzar)
    if espera:
        print(f"::notice::GLP: hoy no se pide: {espera}.")
        return int(bool(antes["intento"]["motivo"]))  # si la última falló, esto no la arregla
    apunta, fallas = _anotador(a.doc.with_name(CUENTAS))
    doc = corre(antes, ahora, a.archivo, baja, peru, apunta)
    _guarda(a.doc, doc)
    print(f"GLP: {doc['estado']}, datos hasta {doc['datosHasta']}, {len(doc['provincias'])} provincias, posibles: {[p['ubigeo'] for p in doc['provincias'] if p['posible']]}")
    return 1 if doc["intento"]["motivo"] or fallas else 0


def sitio(a: argparse.Namespace) -> int:
    """El documento que se publica: el de la rama; si todavía no hay ninguno, el de la semilla; apagada, uno que no dibuja nada."""
    _guarda(a.salida, (_abre(a.doc) or inicial()) if encendida() else _vacio("apagado"))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="que", required=True)
    lectura, publica = s.add_parser("leer"), s.add_parser("sitio")
    for x in (lectura, publica):
        x.add_argument("--doc", type=Path, required=True)
    lectura.add_argument("--archivo", type=Path, action="append", default=[])
    lectura.add_argument("--peru", type=Path, help="la rama data-peru, con lo que contó esta noche el equipo del Perú")
    lectura.add_argument("--forzar", action="store_true", help="pide aunque la última vez dijeran que no hace menos de siete días")
    publica.add_argument("--salida", type=Path, required=True)
    a = p.parse_args(argv)
    if a.que == "sitio":
        return sitio(a)
    from .glp_red import descarga
    return leer(a, datetime.now(LIMA), descarga)


if __name__ == "__main__":
    sys.exit(main())
