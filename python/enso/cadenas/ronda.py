"""Una ronda de «Cómo se conecta»: juntar lo que trajo cada fuente, sellar el pronóstico si es lunes y dejar un documento que pase la revisión.

Aquí no hay red: las lecturas entran como funciones (``tools/cadenas_refresca.py``), y por eso las pruebas pueden romper cada fuente. Qué causa tiene una falla,
desde cuándo y quién actúa lo lleva ``enso.tablero.alimentos_refresco``, que ya lo hace para «Alimentos»: una fuente que falla no borra lo último bueno ni frena a
las otras.

La carpeta es la rama ``data-cadenas``::

    historia/<archivo>/<año>.csv   lo leído, con el día en que se supo cada fila
    revisiones.csv                 lo que la fuente corrigió o retiró después
    partes/<equipo>.json           lo que no sale de esa historia: pronósticos, caminos, vías, diésel, y lo que se calcula con ella: límites y flete
    sellos/<lunes>.json            cada pronóstico, antes de que existiera la semana que pronostica. No se reescribe
    sellos-canasta/<lunes>.json    lo mismo, de cuánto costará lo básico en cada departamento
    respaldo/                      lo que dijo el reporte diario del MIDAGRI mientras el SIEA callaba (``reemplazo.py``). No es historia
    firma.json                     qué pronóstico se puede publicar: se renueva, baja o retira sola cada lunes
    cadenas.json, estado.json      lo que toma la página, y lo que mira quien vigila

La historia va en texto y por año: cada ronda cambia unas líneas del año en curso, y Git guarda solo esas líneas.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import json
import subprocess
import tempfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Callable, Iterable, Mapping, NamedTuple, Optional

from enso.tablero.alimentos_refresco import Fuente, todas, una
from enso.tablero.ext_base import LIMA, iso

from . import alzas, caras_hoy, cultivos_calendario, cultivos_cosecha, cultivos_pantalla, datos_riego, documento, efectos_hoy, flete, limon_lluvia, pronostico_canasta
from . import pronostico_abasto, pronostico_canasta_sello, pronostico_sello, reemplazo, sustitutos
from .pronostico_panel import DatosNoSirven
from .refresco import CABECERA, REESCRITAS, Cambio, Clave, Dato, Filas, escribe, junta

ESQUEMA, CADA = "tablero-cadenas-estado/1", 180
#: Desde cuándo hay historia, y cuántos días se vuelven a pedir: del 30 al 31 de diciembre de 2026 la fuente corrigió toneladas de hasta 28 días antes.
INICIO, REPASA = date(2018, 12, 31), timedelta(days=35)
REVISIONES = ["visto", "archivo", "serie", "lugar", "fecha", "antes", "ahora"]


def _de_los_cinco(k: Clave) -> bool:
    return k.serie.split(".")[1] in documento.ALIMENTOS


def _del_puesto(k: Clave) -> bool:
    """De Lima, todos. De los demás departamentos, solo lo básico y los frescos: con eso se dice cuánto costará, y si su precio se actualiza. Guardarlo todo multiplicaría la rama por ocho."""
    return k.lugar == "15" or pronostico_canasta.del_puesto(k.serie, k.lugar)


#: Qué se guarda de cada archivo. Los precios y las toneladas de Lima, de todos: las reglas aprenden de otros alimentos, y cuánto crece lo que llega se mide con todos.
#: Si aquí o en los kilos de cada departamento entra algo más, cambia ``que_guarda``, y la ronda lee la historia entera otra vez: en cinco semanas vendría sin la suya.
SIEA: dict[str, Callable[[Clave], bool]] = {
    "siea-ingreso": lambda k: True, "siea-origen": _de_los_cinco, "siea-precio-lima": lambda k: True, "siea-precio-ciudad": _del_puesto}
SIEA_ID = "siea"


def que_guarda() -> str:
    """La huella de qué alimentos y de qué lugares se guardan del SIEA."""
    de = [sorted(documento.ALIMENTOS), sorted((lugar, sorted(kilos)) for lugar, kilos in pronostico_canasta.pesos().items()), sorted(pronostico_canasta.FRESCOS)]
    return hashlib.sha256(json.dumps(de, ensure_ascii=False).encode()).hexdigest()[:8]


#: (desde, hoy) → archivo → filas de la fuente, desde ese día y sin el de hoy.
LeeDesde = Callable[[date, date], Mapping[str, Iterable[tuple]]]
#: Lo que puede fallar sin que el programa esté mal escrito: un dato raro, un cálculo que no converge, un proceso que no termina. Un nombre mal escrito sí detiene la ronda.
_PROPIA = (ValueError, LookupError, TypeError, OSError, RuntimeError, ArithmeticError, subprocess.SubprocessError)


class DeDias(NamedTuple):
    """Una fuente de la que se guarda la historia entera y se pide solo lo último. ``archivos``: cada uno, con qué filas se queda."""

    id: str
    nombre: str
    publica: str
    marca: Callable[[], str]
    lee: LeeDesde
    archivos: Mapping[str, Callable[[Clave], bool]]
    #: Qué parte de lo ya sabido puede venir corregida: la NASA rehace semanas enteras de una vez; el MIDAGRI, casi nada.
    reescritas: float = REESCRITAS
    #: Sin su historia no hay documento.
    hace_falta: bool = True
    #: La huella de qué se guarda. Va en la marca: si no es la de la última lectura, se lee todo otra vez.
    guarda: str = ""


# --- La historia, en texto y por año ----------------------------------------------------------------------------------------

def _texto(filas: Filas) -> str:
    sale = io.StringIO()
    salida = csv.writer(sale, lineterminator="\n")
    salida.writerow(CABECERA)
    salida.writerows([*k, f"{d.valor:.10g}", d.publicado] for k, d in sorted(filas.items()))
    return sale.getvalue()


def _si_cambio(ruta: Path, texto: str) -> bool:
    """Escribir lo mismo no es una novedad: sin cambios no hay nada que subir."""
    if ruta.exists() and ruta.read_text(encoding="utf-8") == texto:
        return False
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return True


def guarda(rama: Path, archivo: str, filas: Filas) -> list[str]:
    """Los años que cambiaron."""
    por_anio: dict[str, Filas] = defaultdict(dict)
    for k, d in filas.items():
        por_anio[k.fecha[:4]][k] = d
    return [a for a, suyas in sorted(por_anio.items()) if _si_cambio(rama / "historia" / archivo / f"{a}.csv", _texto(suyas))]


def historia(rama: Path, archivo: str) -> Filas:
    filas: Filas = {}
    for ruta in sorted((rama / "historia" / archivo).glob("*.csv")):
        with open(ruta, encoding="utf-8", newline="") as f:
            lector = csv.reader(f)
            if next(lector, None) != CABECERA:
                raise ValueError(f"historia/{archivo}/{ruta.name} no trae las columnas de siempre")
            filas |= {Clave(s, lugar, dia): Dato(float(v), p) for s, lugar, dia, v, p in lector}
    return filas


def como_archivos(filas: Mapping[str, Filas], carpeta: Path) -> Path:
    """Lo que esperan el documento, los modelos y quien lee los caminos: un ``.csv.gz`` por archivo."""
    carpeta.mkdir(parents=True, exist_ok=True)
    for nombre, suyas in filas.items():
        escribe(carpeta / f"{nombre}.csv.gz", suyas)
    return carpeta


# --- Una fuente con historia: los archivos de una misma lectura -------------------------------------------------------------

class Lectura(NamedTuple):
    filas: dict[str, Filas]
    cambios: list[tuple[str, Cambio]]


def _leidas(vienen: Mapping[str, Iterable[tuple]], archivo: str, sirve: Callable[[Clave], bool]) -> Filas:
    if archivo not in vienen:
        raise ValueError(f"la lectura no trajo {archivo}")
    todas = {Clave(s, lugar, str(dia)): Dato(v, str(p)) for s, lugar, dia, v, p in vienen[archivo]}
    return {k: d for k, d in todas.items() if sirve(k)}


def _ultimo(filas: Mapping[str, Filas]) -> str:
    """Hasta qué día llega el archivo que va más atrás."""
    return min(max((k.fecha for k in suyas), default="") for suyas in filas.values())


def _por_primera_vez(f: DeDias, hoy: date) -> Lectura:
    vienen = f.lee(INICIO, hoy)
    todo = {a: _leidas(vienen, a, sirve) for a, sirve in f.archivos.items()}
    if vacios := [a for a, filas in todo.items() if not filas]:
        raise ValueError(f"la primera lectura de {', '.join(vacios)} vino sin filas")
    return Lectura(todo, [])


def _otra_vez_entera(f: DeDias, vieja: dict[str, Filas], hoy: date) -> Lectura:
    """Se guarda algo que antes no: eso entra con su historia y sus días de publicado. Lo que ya se tenía pasa por la revisión de siempre, y lo que ya no se guarda se va."""
    todo = _por_primera_vez(f, hoy).filas
    juntas = {a: junta({k: d for k, d in vieja[a].items() if sirve(k)}, {k: d.valor for k, d in todo[a].items()}, INICIO, hoy, f.reescritas) for a, sirve in f.archivos.items()}
    return Lectura({a: {k: d if k in vieja[a] else todo[a][k] for k, d in j.filas.items()} for a, j in juntas.items()}, [(a, c) for a, j in juntas.items() for c in j.cambios])


def lee_desde(f: DeDias, vieja: dict[str, Filas], hoy: date, entera: bool = False) -> Lectura:
    """La primera vez, todo. Después, cinco semanas antes de lo último que se tenía: si la ronda no corrió en diez días, se pone al día sola."""
    if not all(vieja.values()):
        return _por_primera_vez(f, hoy)
    if entera:
        return _otra_vez_entera(f, vieja, hoy)
    desde = min(hoy, date.fromisoformat(_ultimo(vieja))) - REPASA
    vienen = f.lee(desde, hoy)
    juntas = {a: junta(vieja[a], {k: d.valor for k, d in _leidas(vienen, a, sirve).items()}, desde, hoy, f.reescritas) for a, sirve in f.archivos.items()}
    return Lectura({a: j.filas for a, j in juntas.items()}, [(a, c) for a, j in juntas.items() for c in j.cambios])


def anota(rama: Path, cambios: list[tuple[str, Cambio]], hoy: date) -> None:
    """Lo que la fuente corrigió no se pierde: con esto se sabe qué decía el día en que se hizo un pronóstico."""
    ruta = rama / "revisiones.csv"
    nueva = not ruta.exists()
    if not cambios:
        return
    with open(ruta, "a", encoding="utf-8", newline="") as f:
        salida = csv.writer(f, lineterminator="\n")
        salida.writerows([REVISIONES] if nueva else [])
        salida.writerows([hoy, a, *c.clave, f"{c.antes:.10g}", "" if c.ahora is None else f"{c.ahora:.10g}"] for a, c in cambios)


# --- Las fuentes ------------------------------------------------------------------------------------------------------------

def fuente_de_dias(f: DeDias, vieja: dict[str, Filas], hoy: date, antes: Optional[dict] = None) -> Fuente:
    """``dato``: archivo → filas, y aparte lo que se corrigió. ``antes``: su renglón del estado, que dice con qué huella se leyó."""
    def marca() -> str:
        return f"{f.marca()} {f.guarda}".strip()

    def todo() -> dict:
        return lee_desde(f, vieja, hoy, entera=not str((antes or {}).get("marca")).endswith(f.guarda))._asdict()
    return Fuente(f.id, f.nombre, f.publica, marca, todo, lambda d: _ultimo(d["filas"]), lambda d: sum(map(len, d["filas"].values())))


def fuente_parte(ident: str, nombre: str, publica: str, marca: Callable[[], str], lee: Callable[[], dict], hasta: Callable[[dict], str]) -> Fuente:
    """Lo que llega ya como parte del documento: caminos, vías, diésel."""
    return Fuente(ident, nombre, publica, marca, lee, hasta, lambda d: sum(len(v) for v in d.values() if isinstance(v, list)))


def en_espera(f: Fuente, antes: Optional[dict]) -> dict:
    """El renglón de una fuente a la que no hizo falta preguntarle. Lleva lo de la última vez que se usó."""
    return {"id": f.id, "nombre": f.nombre, "publica": f.publica, **{k: (antes or {}).get(k) for k in ("revisado", "leido", "marca", "hasta")}, "falla": None, "enEspera": True}


# --- El documento -----------------------------------------------------------------------------------------------------------

def sin_hora(doc: Optional[dict]) -> Optional[dict]:
    return doc and {k: v for k, v in doc.items() if k != "generado"}


def _json(ruta: Path) -> Optional[dict]:
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def publica(rama: Path, doc: dict, revisa: Callable[[Path], str] = documento.revisa) -> bool:
    """Lo deja solo si pasa la revisión de la página y dice algo nuevo. Lo que no pasa no reemplaza a nada. Dice si cambió."""
    salida, prueba = rama / "cadenas.json", rama / "cadenas.nuevo"
    if sin_hora(_json(salida)) == sin_hora(doc):
        return False
    prueba.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    try:
        if falla := revisa(prueba):
            raise ValueError(falla)
        prueba.replace(salida)
    finally:
        prueba.unlink(missing_ok=True)
    return True


def _lluvia_de_hoy(datos: Path, corte: date) -> dict[str, dict]:
    """``lluvia>nodo`` → cuánto de ese alimento está hoy bajo lluvia dañina. Vacío si la lluvia no llegó."""
    try:
        return {f"lluvia>{grupo}-{a}": hoy for a, hoy in efectos_hoy.hoy_de_la_lluvia(datos, corte).items() for grupo in ("abasto", "precio")}
    except (FileNotFoundError, ValueError):
        return {}


def con_lo_de_hoy(doc: dict, hoy: Mapping[str, dict]) -> dict:
    """La medida de un vínculo viene con el código; lo de hoy, no. Lo que traía de otro día se quita siempre: si no llegó lo de hoy, se calla."""
    def uno(e: dict) -> dict:
        suyo = hoy.get(f"{e['de']}>{e['a']}") if "efecto" in e else None
        return {**{k: v for k, v in e.items() if k != "hoy"}, **({"hoy": suyo} if suyo else {})}
    return {**doc, "enlaces": [uno(e) for e in doc["enlaces"]]}


def _deja_parte(rama: Path, nombre: str, parte: dict) -> None:
    _si_cambio(rama / "partes" / f"{nombre}.json", json.dumps(parte, ensure_ascii=False, indent=1) + "\n")


class Incompleta(ValueError):
    """Lo que se pudo armar ya quedó; falta una parte, y eso no se calla. ``hasta``: hasta qué día llega lo que quedó."""

    def __init__(self, hasta: str, falta: str):
        super().__init__(falta)
        self.hasta = hasta


def _deja_limites(datos: Path, rama: Path, ahora: datetime) -> str:
    """Cuánto calor está pasando cada cultivo, como parte del documento. Una provincia sin sus últimas semanas sale de la lista hasta que vuelva, y las demás siguen al día."""
    limites, callan = cultivos_pantalla.arma_con_los_que_hay(datos, _ayer(ahora))
    _deja_parte(rama, "limites", {"limites": limites})
    hasta = max(x["hasta"] for x in limites if x["hasta"])
    if callan:
        raise Incompleta(hasta, f"sin temperatura de las cuatro semanas hasta el {hasta}: {', '.join(callan)}")
    return hasta


def _deja_calendario(datos: Path, rama: Path, ahora: datetime) -> str:
    """Lo que se siembra y se cosecha este año según cuánto dure El Niño. Un alimento al que le falta un lugar que pesa sale hasta que vuelva; si falla todo, lo que quedó caduca en dos semanas."""
    salen, faltan = cultivos_calendario.arma(datos, _ayer(ahora))
    _deja_parte(rama, "calendario", {"calendario": salen})
    hasta = max((x["hasta"] for x in salen), default=_ayer(ahora).isoformat())
    if faltan:
        raise Incompleta(hasta, "; ".join(faltan))
    return hasta


def _deja_flete(datos: Path, rama: Path, _ahora: datetime) -> str:
    """Cuánto pone el diésel en traer cada alimento y cuánto más si hay que dar la vuelta. Sin el precio de hoy queda lo anterior, con su fecha, hasta que caduque."""
    parte, hasta = flete.del_dia(datos, rama / "partes" / "diesel.json")
    _deja_parte(rama, "flete", parte)
    return hasta


def _deja_alzas(datos: Path, rama: Path, ahora: datetime) -> str:
    """Si saltó el precio de uno de los cinco. Cada aviso trae hasta cuándo vale: si esto falla, el de ayer se va solo."""
    _deja_parte(rama, "alzas", alzas.arma(datos, _ayer(ahora)))
    return alzas.hasta_cuando(datos, _ayer(ahora))


def _deja_limon(datos: Path, rama: Path, ahora: datetime) -> str:
    """Los años de lluvia en la costa de Piura y cómo va este. Si falla queda lo de la semana anterior, con su fecha."""
    parte = limon_lluvia.arma(datos, _ayer(ahora))
    _deja_parte(rama, "limon-lluvia", parte)
    return parte["repeticiones"][0]["ahora"]["hasta"]


def _deja_sustitutos(datos: Path, rama: Path, ahora: datetime) -> str:
    """Qué se come en lugar de lo que falta. Casi siempre va vacía, y eso borra lo de la semana anterior. Si falla, lo que quedó caduca en dos semanas."""
    _deja_parte(rama, "sustitutos", sustitutos.arma(datos, _ayer(ahora)))
    return sustitutos.hasta_cuando(datos, _ayer(ahora))


def _deja_riego(datos: Path, rama: Path, ahora: datetime) -> str:
    """El canal de Poechos a Piura, si lleva más de una semana casi sin agua. Casi siempre va vacía. Si falla, lo que quedó caduca a los cinco días de lo medido."""
    _deja_parte(rama, "riego", datos_riego.arma(datos, ahora.astimezone(LIMA).date()))
    return datos_riego.hasta_cuando(datos)


def _deja_caras(datos: Path, rama: Path, ahora: datetime) -> str:
    """Los que llevan un mes o más al doble de lo usual. Si este año ya no se parece a los otros, la frase se va y el estado lo dice; con otra falla queda lo anterior, que caduca en dos semanas."""
    try:
        parte = caras_hoy.arma(datos, _ayer(ahora))
    except caras_hoy.YaNoCabe:
        _deja_parte(rama, "caras", {"caras": []})
        raise
    _deja_parte(rama, "caras", parte)
    return caras_hoy.hasta_cuando(_ayer(ahora)).isoformat()


def _deja_abasto(_datos: Path, rama: Path, ahora: datetime) -> str:
    """Las toneladas que llegarán, de lo que selló su modelo. Vacía mientras esté apagado. Si no hay sello, lo de hace dos lunes no se queda en la pantalla."""
    try:
        salen, lunes = pronostico_abasto.del_dia(rama, ahora)
    except DatosNoSirven:
        _deja_parte(rama, "abasto", {"pronosticos": []})
        raise
    _deja_parte(rama, "abasto", {"pronosticos": salen})
    return lunes


def _ayer(ahora: datetime) -> date:
    """En Lima. El día de hoy está a medio informar."""
    return ahora.astimezone(LIMA).date() - timedelta(days=1)


class Base(NamedTuple):
    """Lo que tarda: el documento sin las partes, y la lluvia de hoy."""

    doc: dict
    lluvia: dict[str, dict]

    def con(self, rutas: Iterable[Path]) -> dict:
        """De dos partes con el mismo nombre manda la última."""
        with tempfile.TemporaryDirectory() as tmp:
            for ruta in rutas:
                (Path(tmp) / ruta.name).write_bytes(ruta.read_bytes())
            return con_lo_de_hoy(documento.con_partes(self.doc, Path(tmp)), self.lluvia)


def base(datos: Path, ahora: datetime) -> Base:
    """Con lo que se sabe hasta ayer."""
    corte = _ayer(ahora)
    return Base(documento.arma(datos, corte, ahora), _lluvia_de_hoy(datos, corte))


def _partes(carpeta: Path) -> list[Path]:
    return sorted(carpeta.glob("*.json"))


def arma(datos: Path, partes: Iterable[Path], ahora: datetime) -> dict:
    """Las partes del repositorio, primero; lo de la rama manda."""
    return base(datos, ahora).con([ruta for carpeta in partes for ruta in _partes(carpeta)])


def publica_lo_que_pase(rama: Path, de: Base, firmadas: Path) -> tuple[str, dict[str, str]]:
    """(Hasta qué día llega, las partes que se quedaron fuera y por qué.) Si la revisión rechaza el documento, se busca cuál de ellas lo rompe y sale sin esa: por una provincia sin
    temperatura se quedaban con el precio de otro día todos los alimentos. También las que vienen con el código, que a veces caducan por su fecha: si la de la rama no pasa y la del
    código sí, va la del código. Si tampoco pasa sin ninguna, el error es de otro lado y queda el documento que había."""
    todas = [*_partes(firmadas), *_partes(rama / "partes")]

    def con(rutas: list[Path]) -> str:
        publica(rama, doc := de.con(rutas))
        return doc["datosHasta"]
    try:
        return con(todas), {}
    except _PROPIA as de_todas:
        pasan, fuera = [], {}
        try:
            hasta = con(pasan)
        except _PROPIA:
            raise de_todas from None
        for ruta in todas:
            try:
                hasta = con([*pasan, ruta])
                pasan.append(ruta)
            except _PROPIA as e:
                fuera[ruta.stem] = str(e)
        return hasta, fuera


# --- El estado --------------------------------------------------------------------------------------------------------------


def etapa(ident: str, nombre: str, antes: Optional[dict], hace: Callable[[], str], ahora: datetime) -> dict:
    """Lo que no es una fuente, con el mismo renglón: armar el documento y sellar. ``hace`` dice hasta qué día llega lo que dejó. Si falla, lo anterior sigue valiendo."""
    previo = antes or {}
    renglon = {"id": ident, "nombre": nombre, "publica": "cada ronda", "marca": None, **{k: previo.get(k) for k in ("revisado", "leido", "hasta")}, "falla": None}
    try:
        return {**renglon, "hasta": hace(), "revisado": iso(ahora), "leido": iso(ahora)}
    except Incompleta as e:
        quedo = {"hasta": e.hasta, "revisado": iso(ahora), "leido": iso(ahora)}
        return {**renglon, **quedo, "falla": _falla(previo, f"{nombre}: incompleto", str(e), "El equipo: ver si la fuente dejó de darlo. Lo demás está al día", ahora)}
    except _PROPIA as e:
        return {**renglon, "falla": _falla(previo, f"{nombre}: no se pudo", f"{type(e).__name__}: {e}", "El equipo: leer la causa y corregir. La página sigue con lo último que pasó la revisión", ahora)}


def _falla(previo: dict, que: str, detalle: str, quien: str, ahora: datetime) -> dict:
    desde = (previo.get("falla") or {}).get("desde") or iso(ahora)
    return {"causa": "revision", "que": que, "detalle": detalle[:300], "desde": desde, "intento": iso(ahora), "marca": None, "quien": quien}


def con_rechazos(fuentes: list[dict], fuera: dict[str, str], antes: dict[str, dict], ahora: datetime) -> list[dict]:
    """El renglón de cada parte que la revisión rechazó dice por qué. Sin ``marca``, en la ronda siguiente se vuelve a leer. Las que vienen con el código no tienen uno: van en el del
    documento."""
    sin_renglon = [f"«{i}» {por}" for i, por in fuera.items() if i not in {PARTE_DE.get(x["id"], x["id"]) for x in fuentes}]
    suyo = {**fuera, **({"documento": "; ".join(sin_renglon)} if sin_renglon else {})}

    def uno(x: dict) -> dict:
        que = suyo.get(PARTE_DE.get(x["id"], x["id"]))
        quien = "El equipo: corregir el programa de esa parte. Mientras tanto la página sale sin ella"
        return x if que is None else {**x, "marca": None, "falla": _falla(antes.get(x["id"]) or {}, f"{x['nombre']}: la revisión no la acepta", que, quien, ahora)}
    return [uno(x) for x in fuentes]


# --- La ronda entera --------------------------------------------------------------------------------------------------------

#: El pronóstico se sella el lunes desde esta hora de Lima: la semana anterior ya cerró y todavía no hay un precio de esta.
HORA_DEL_SELLO = 4
IPC = "bcrp-ipc"
#: Lo que se baja entero cada vez y se guarda como historia. La cosecha de limón, la de papa y el canal pueden faltar: vienen con el código hasta el día en que se contaron.
ENTERAS = (IPC, limon_lluvia.COSECHA, cultivos_cosecha.ARCHIVO, datos_riego.ARCHIVO)


class Piezas(NamedTuple):
    """Todo lo que toca la red o tarda. ``de_dias``: las que guardan historia. ``otras``: el índice de precios (``{"filas": …}``) y lo que llega como parte del documento. Se leen cuando la historia
    del SIEA ya está guardada en la rama: los caminos dicen qué parte de lo usual viene por cada vía."""

    de_dias: list[DeDias]
    otras: list[Fuente]
    #: Las dos, (carpeta de datos, carpeta de la rama, lunes): ``firma`` renueva, baja o retira cada pronóstico y deja ``firma.json``; ``sella`` deja
    #: ``sellos/<lunes>.json`` y ``partes/pronosticos.json``.
    firma: Callable[[Path, Path, date], None]
    sella: Callable[[Path, Path, date], None]
    #: Lo que no cambia de un día a otro y viene con el código: archivos de datos y partes ya firmadas.
    fijos: Path
    firmadas: Path
    #: De dónde salen los días que el SIEA todavía no da.
    reemplazo: Optional[reemplazo.Reemplazo] = None
    #: Lo básico por departamento: deja ``sellos-canasta/<lunes>.json`` y ``partes/canasta.json``.
    sella_canasta: Callable[[Path, Path, date], None] = pronostico_canasta_sello.en_la_rama


def _guardado(rama: Path, p: Piezas) -> dict[str, dict]:
    """Lo último bueno de cada fuente. Si a una le falta un archivo, no tiene nada: se lee entera otra vez."""
    viejas = {f.id: {a: historia(rama, a) for a in f.archivos} for f in p.de_dias}
    partes = {f.id: _json(rama / "partes" / f"{f.id}.json") for f in p.otras}
    partes |= {i: {"filas": x} if (x := historia(rama, i)) else None for i in ENTERAS}
    return {k: v for k, v in {**{i: {"filas": x, "cambios": []} if all(x.values()) else None for i, x in viejas.items()}, **partes}.items() if v}


def _deja(rama: Path, ident: str, dato: dict, hoy: date) -> None:
    if "cambios" in dato:
        for a, filas in dato["filas"].items():
            guarda(rama, a, filas)
        anota(rama, dato["cambios"], hoy)
    elif "filas" in dato:
        guarda(rama, ident, dato["filas"])
    else:
        _deja_parte(rama, ident, dato)


def _carpeta_de_datos(tmp: Path, datos: dict[str, dict], p: Piezas) -> Path:
    hacen_falta = [*(f.id for f in p.de_dias if f.hace_falta), IPC]
    if faltan := [*itertools.filterfalse(datos.__contains__, hacen_falta)]:
        raise ValueError(f"todavía no hay historia de {' ni de '.join(faltan)}")
    for ruta in filter(Path.is_file, p.fijos.iterdir()):
        (tmp / ruta.name).write_bytes(ruta.read_bytes())
    de_dias = {a: filas for f in p.de_dias for a, filas in datos.get(f.id, {"filas": {}})["filas"].items()}
    enteras = {i: datos[i]["filas"] for i in {*ENTERAS} & {*datos}}
    if p.reemplazo and p.reemplazo.id in datos:
        como_archivos(datos[p.reemplazo.id]["filas"], tmp / reemplazo.CARPETA)
    return como_archivos({**de_dias, **enteras}, tmp)


def _toca_sellar(sellos: Path, ahora: datetime) -> Optional[date]:
    """El lunes de esta semana, si en esa carpeta falta su sello y todavía se puede: desde las cuatro de ese lunes y todo el martes (``pronostico_sello.TARDE``)."""
    desde_las_cuatro = ahora.astimezone(LIMA) - timedelta(hours=HORA_DEL_SELLO)
    lunes = documento.lunes(desde_las_cuatro.date())
    a_tiempo = (ahora.astimezone(LIMA).date() - lunes).days <= pronostico_sello.TARDE
    return lunes if a_tiempo and not (sellos / f"{lunes}.json").exists() else None


#: Lo que se vuelve a armar en cada ronda. Cada una por su lado: si una falla, la página sigue sin ella.
CADA_RONDA = (("limites", "Calor de cada cultivo", _deja_limites), ("calendario", "Siembras y cosechas del año", _deja_calendario), ("alzas", "Alzas de golpe", _deja_alzas),
              ("limon-lluvia", "El limón y la lluvia de Piura", _deja_limon),
              ("flete", "Diésel de cada viaje", _deja_flete), ("sustitutos", "Lo que se come en lugar de la papa", _deja_sustitutos),
              ("riego", "El canal de Poechos a Piura", _deja_riego), ("caras", "Cuánto dura un precio al doble", _deja_caras),
              *((("abasto", "Toneladas que llegarán", _deja_abasto),) if pronostico_abasto.prendido() else ()))
#: El renglón del estado que no se llama como su archivo.
PARTE_DE = {"pronostico": "pronosticos"}
#: Lo que hace la ronda por su cuenta. Su renglón no dice si alguna fuente respondió.
PROPIAS = {"firma", "pronostico", "canasta", "documento", *(x[0] for x in CADA_RONDA)}


def _etapas(rama: Path, datos: dict[str, dict], p: Piezas, antes: dict[str, dict], ahora: datetime) -> tuple[list[dict], dict[str, str]]:
    """(Los renglones, las partes que la revisión rechazó.)"""
    fuera: dict[str, str] = {}
    with tempfile.TemporaryDirectory() as tmp:
        @cache
        def carpeta() -> Path:
            return _carpeta_de_datos(Path(tmp), datos, p)

        def cada_lunes(hace: Callable[[Path, Path, date], None], lunes: date) -> str:
            hace(carpeta(), rama, lunes)
            return lunes.isoformat()

        def documenta() -> str:
            hasta, rechaza = publica_lo_que_pase(rama, base(carpeta(), ahora), p.firmadas)
            fuera.update(rechaza)
            return hasta
        # Cada sello se mira en su carpeta: uno que falla se intenta otra vez, y el otro ni se repite ni espera.
        de_precios, de_canasta = (_toca_sellar(rama / x, ahora) for x in ("sellos", pronostico_canasta_sello.SELLOS))
        del_lunes = (("firma", "Firma de cada pronóstico", p.firma, de_precios or de_canasta), ("pronostico", "Pronóstico del lunes", p.sella, de_precios),
                     ("canasta", "Lo básico por departamento", p.sella_canasta, de_canasta))
        salen = [etapa(i, nombre, antes.get(i), lambda: cada_lunes(hace, lunes), ahora) if lunes else antes.get(i) for i, nombre, hace, lunes in del_lunes]
        salen += [etapa(i, nombre, antes.get(i), lambda: deja(carpeta(), rama, ahora), ahora) for i, nombre, deja in CADA_RONDA]
        return [*filter(None, salen), etapa("documento", "Documento de la pantalla", antes.get("documento"), documenta, ahora)], fuera


def _lee(rama: Path, fuentes: list[Fuente], estado: Optional[dict], datos: dict[str, dict], ahora: datetime) -> tuple[list[dict], dict[str, dict]]:
    """Pregunta, guarda lo nuevo y dice cómo le fue a cada una."""
    r = todas(fuentes, estado, datos, ahora)
    for ident in r.nuevos:
        _deja(rama, ident, r.datos[ident], ahora.astimezone(LIMA).date())
    return r.estado["fuentes"], r.datos


def _del_reemplazo(rama: Path, p: Piezas, siea: Optional[dict], datos: dict[str, dict], antes: dict[str, dict], ahora: datetime) -> tuple[list[dict], dict[str, dict]]:
    """(su renglón del estado, los días que siguen al SIEA). Si no hace falta no se le pregunta, y no es una falla; lo que ya había dicho se usa hasta que el SIEA lo dé. Sin la
    historia del SIEA no hay a qué seguir."""
    if not (r := p.reemplazo) or not siea or SIEA_ID not in datos:
        return [], {}
    hoy, aparte, hasta = ahora.astimezone(LIMA).date(), rama / reemplazo.CARPETA, reemplazo.ultimos(datos[SIEA_ID]["filas"])
    tenia = {"filas": reemplazo.despues({a: historia(aparte, a) for a in hasta}, hasta)}
    fuente, previo = reemplazo.fuente(r, hasta, tenia["filas"], hoy), antes.get(r.id)
    if not reemplazo.hace_falta(hasta, siea["falla"], hoy):
        return [en_espera(fuente, previo)], {r.id: tenia}
    renglon, dato, _ = una(fuente, previo, tenia, ahora)
    for a, filas in dato["filas"].items():
        guarda(aparte, a, filas)
    return [renglon], {r.id: dato}


def _sellos_de_antes(rama: Path, fijos: Path) -> None:
    """Los que se hicieron a mano antes de que existiera la rama vienen con el código. Sin ellos, los primeros lunes contarían como perdidos. Uno que la rama ya tiene no se toca."""
    for ruta in (fijos / "sellos").glob("*.json"):
        if not (suyo := rama / "sellos" / ruta.name).exists():
            suyo.parent.mkdir(exist_ok=True)
            suyo.write_bytes(ruta.read_bytes())


def corre(rama: Path, p: Piezas, ahora: datetime) -> dict:
    """Una ronda. Se puede repetir cuantas veces se quiera: sin nada nuevo, solo cambia la hora del estado."""
    _sellos_de_antes(rama, p.fijos)
    estado, hoy = _json(rama / "estado.json"), ahora.astimezone(LIMA).date()
    datos = _guardado(rama, p)
    antes = {x["id"]: x for x in (estado or {}).get("fuentes", [])}
    de_dias = [fuente_de_dias(f, datos.get(f.id, {"filas": dict.fromkeys(f.archivos, {})})["filas"], hoy, antes.get(f.id)) for f in p.de_dias]
    primero, de_la_historia = _lee(rama, de_dias, estado, datos, ahora)
    seguido, encima = _del_reemplazo(rama, p, next((x for x in primero if x["id"] == SIEA_ID), None), de_la_historia, antes, ahora)
    despues, del_resto = _lee(rama, p.otras, estado, datos, ahora)
    etapas, fuera = _etapas(rama, de_la_historia | encima | del_resto, p, antes, ahora)
    nuevo = {"schema": ESQUEMA, "revisado": iso(ahora), "cada": CADA, "fuentes": con_rechazos([*primero, *seguido, *despues, *etapas], fuera, antes, ahora)}
    _si_cambio(rama / "estado.json", json.dumps(nuevo, ensure_ascii=False, indent=1) + "\n")
    return nuevo
