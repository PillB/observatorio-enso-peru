"""Las salas interactivas de diarreas (EDA) y de infecciones respiratorias (IRA) del CDC Perú (MINSA).

Dicen lo mismo que los boletines en PDF (``ext_boletines``), pero antes: el 28 de diciembre de 2026 llegaban a la SE 50, los PDF
a la 48, y la de diarreas trae además cada departamento por semana. De las respiratorias se piden los episodios del país y la razón
de cada departamento, que viene en una sola figura; y la neumonía en sus cinco grupos de edad, que juntos cubren a toda la
población. Son aplicaciones Shiny: se habla con ellas como con la de dengue (``ext_cdc``).

``lee`` entrega un JSON propio, recortado, que es también lo que se archiva para las pruebas::

    {"hasta": 50, "indicadores": {"Episodios hasta la SE50": {"2025": 1887901, "2026": 1740291}, …},
     "series": {"PERÚ": {"2026-50": 31095, …}, "PIURA": {…}}, "otros": {"neumonias-5": {…}, …}, "razones": {"PERÚ": 7494.5, "PIURA": 8100.2, …}}

La serie semanal trae la última semana incompleta: la suma de las del boletín, que salen 10 a 12 días después de su cierre, ya se
había corregido hacia arriba en cerca del 10 % de una semana. Por eso «la semana» es la anterior a la del corte, como en el dengue.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Optional

import httpx

from ..textnorm import fold
from . import ext_cdc
from .ext_base import Contexto, FuenteCaida, departamentos, iso, numero, reciente
from .ext_base import _gaz as gazetteer
from .ext_salud import fechas_se

RAIZ = "https://app7.dge.gob.pe/maps2/"
PAIS = "PERÚ"
#: Medido el 28-12-2026: cada departamento tarda de 1 a 4 s y la sesión entera, de 30 a 64.
TOPE_S, ESPERA_INICIO_S, ESPERA_S = 90, 45, 15
#: Años que se guardan de cada serie: el del corte y el anterior.
ANIOS = 2
#: Corridas en que se vuelve a pedir lo que no llegó de una edición.
MAX_INTENTOS = 5
#: Cuánto pueden apartarse los departamentos del total del país.
TOLERANCIA = 0.01
_ANIO = re.compile(r'id="ten-fyear"[^>]*>\s*<option value="(\d{4})" selected')
_HASTA = re.compile(r"\(\*\) Hasta la SE ?(\d{1,2})\.")


@dataclass(frozen=True)
class Sala:
    """``departamentos``: si se piden uno por uno; son 25 consultas. ``otros``: lo que se pide además, solo del país: clave →
    (valor del filtro, cómo lo titula la página). ``razon``: la figura con la razón de cada departamento, si se lee."""
    clave: str
    aplicacion: str
    serie: str
    tabla: str
    controles: dict
    evento: str
    departamentos: bool
    otros: dict = field(default_factory=dict)
    razon: str = ""

    @property
    def pagina(self) -> str:
        return f"{RAIZ}{self.aplicacion}/"

    @property
    def figuras(self) -> list[str]:
        return [f for f in (self.serie, self.razon) if f]


EDA = Sala("sala-eda", "shiny_eda_web", "ten-fig02a-echart", "ten-tbl03c-tbl",
           {"ten-tog02a": "q_cne", "ten-tog02b": "1", "ten-fenfe": "1", "ten-fteda": "1"}, "EDA total", True)
IRA = Sala("sala-ira", "shiny_ira_web", "ten-fig01-echart", "ten-tbl04-tbl",
           {"ten-tog02": "1", "ten-tog06": "1", "ten-tog07": "1", "ten-fenfe": "ira_m5"}, "IRA", False,
           {"neumonias-5": ("neumo_m5", "Neumonía < 5 años"), "neumonias-5-9": ("neumo_5_9", "Neumonía 5 a 9 años"),
            "neumonias-10-19": ("neumo_10_19", "Neumonía 10 a 19 años"), "neumonias-20-59": ("neumo_20_59", "Neumonía 20 a 59 años"),
            "neumonias-60": ("neumo_m60", "Neumonía >= 60 años")}, "ten-fig03a-echart")
SALAS = {s.clave: s for s in (EDA, IRA)}


# --- Pedir ---------------------------------------------------------------------------------------------------------------

def _inicio(sala: Sala, anio: str) -> dict:
    cliente = {**ext_cdc._CLIENTE, "url_pathname": f"/maps2/{sala.aplicacion}/"}
    return {**sala.controles, "ten-pn01": "Tendencias", "ten-fyear": anio, "ten-fdepa-filter": "1", "ten-fprov-filter": "0",
            "ten-fdist-filter": "0", "ten-run:shiny.action": 0, **{f".clientdata_{k}": v for k, v in cliente.items()},
            **{f".clientdata_output_{o}_hidden": False for o in (*sala.figuras, sala.tabla)},
            **{f".clientdata_output_{f}_width": 600 for f in sala.figuras}, **{f".clientdata_output_{f}_height": 500 for f in sala.figuras}}


def _titulos(figura) -> list[str]:
    return [str(t.get("subtext") or "") for t in ext_cdc._opts(figura).get("title") or [{}]]


def _semanas(figura) -> dict[str, int]:
    """«2026-50» → episodios. Los números llegan como texto, alineados con espacios."""
    try:
        puntos = [p["value"] for p in ext_cdc._opts(figura)["series"][0]["data"]]
        serie = {str(s): int(str(v).strip()) for s, v in puntos}
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise FuenteCaida("la figura semanal cambió de forma") from exc
    ultimos = sorted({s[:4] for s in serie})[-ANIOS:]
    return {s: v for s, v in serie.items() if s[:4] in ultimos}


def _razones(figura) -> dict[str, float]:
    """Lugar → episodios por 10 mil habitantes en el año. La del país es la línea que cruza la figura."""
    try:
        serie = ext_cdc._opts(figura)["series"][0]
        pais = next(p["xAxis"] for p in serie["markLine"]["data"] if p["name"] == "Razón nacional")
        return {PAIS: float(pais), **{str(lugar): float(v) for v, lugar in (p["value"] for p in serie["data"])}}
    except (KeyError, IndexError, TypeError, ValueError, StopIteration) as exc:
        raise FuenteCaida("la figura por departamento cambió de forma") from exc


def _tabla(valor) -> dict[str, dict]:
    """Indicador → año → valor, de los dos últimos años."""
    try:
        datos = dict(valor["x"]["tag"]["attribs"]["data"])
        nombres = datos.pop("variable")
        return {n: {a: datos[a][k] for a in sorted(datos)[-ANIOS:]} for k, n in enumerate(nombres)}
    except (KeyError, IndexError, TypeError) as exc:
        raise FuenteCaida("la tabla de indicadores cambió de forma") from exc


class Sesion(ext_cdc.Sesion):
    def __init__(self, fetcher, sala: Sala, anio: str, **reloj):
        super().__init__(fetcher, pagina=sala.pagina, tope_s=TOPE_S, **reloj)
        self.sala = sala
        self.manda("init", _inicio(sala, anio))

    def recibe(self, segundos: float, salidas: set[str], evento: str, lugar: str = PAIS) -> dict:
        """El título de la figura prueba de qué es: la de la consulta anterior puede llegar tarde."""
        titulo = fold(f"{evento} - {lugar}")
        return self.espera(salidas, segundos, lambda v: fold(_titulos(v[self.sala.serie])[0]) == titulo)

    def cambia(self, **filtros) -> None:
        self.clics += 1
        self.manda("update", {f"ten-{k}": v for k, v in filtros.items()})
        self.manda("update", {"ten-run:shiny.action": self.clics})

    def lugar(self, nombre: str) -> dict[str, int]:
        self.cambia(**{"fdepa-filter": nombre})
        return _semanas(self.recibe(ESPERA_S, {self.sala.serie}, self.sala.evento, nombre)[self.sala.serie])

    def otro(self, valor: str, titulo: str) -> dict:
        self.cambia(fenfe=valor)
        v = self.recibe(ESPERA_S, {self.sala.serie, self.sala.tabla}, titulo)
        return {"indicadores": _tabla(v[self.sala.tabla]), "serie": _semanas(v[self.sala.serie])}


def nombres(sala: Sala = EDA) -> list[str]:
    """Los departamentos que se piden a la sala, como los escribe su filtro: en mayúsculas y sin tildes."""
    if not sala.departamentos:
        return []
    return [fold(gazetteer().deps[c]["name"]).upper() for c in departamentos()]


def _los_que_lleguen(piden: dict[str, Callable[[], dict]]) -> dict:
    """Con dos seguidos sin respuesta se deja de insistir: el resto se pide en la corrida siguiente."""
    out, fallas = {}, 0
    for clave, pide in piden.items():
        try:
            out[clave], fallas = pide(), 0
        except (FuenteCaida, httpx.HTTPError):
            fallas += 1
        if fallas == ext_cdc.FALLAS_SEGUIDAS:
            break
    return out


def _hasta(figura) -> int:
    m = _HASTA.search(" ".join(_titulos(figura)))
    if not m:
        raise FuenteCaida("la figura ya no dice hasta qué semana llega")
    return int(m[1])


def lector(sala: Sala, sesion: Callable[..., Sesion] = Sesion) -> Callable:
    """El diálogo de una sala. Tras ``#`` van los lugares que faltan, separados por comas; sin nada, todos."""
    def lee(fetcher, url: str) -> bytes:
        anio = _ANIO.search(fetcher.get([sala.pagina], archive=False).text)
        if not anio:
            raise FuenteCaida("su página ya no trae el selector de año")
        s = sesion(fetcher, sala, anio[1])
        v = s.recibe(ESPERA_INICIO_S, {*sala.figuras, sala.tabla}, sala.evento)
        faltan = set(filter(None, url.partition("#")[2].split(","))) or {*nombres(sala), *sala.otros}
        # Primero lo del país: cambiar de departamento lo dejaría en ese departamento.
        otros = _los_que_lleguen({k: lambda f=f: s.otro(*f) for k, f in sala.otros.items() if k in faltan})
        if otros and sala.departamentos:
            s.cambia(fenfe=sala.controles["ten-fenfe"])
        series = _los_que_lleguen({n: lambda n=n: s.lugar(n) for n in nombres(sala) if n in faltan})
        razones = _razones(v[sala.razon]) if sala.razon else {}
        return json.dumps({"hasta": _hasta(v[sala.serie]), "indicadores": _tabla(v[sala.tabla]), "otros": otros, "razones": razones,
                           "series": {PAIS: _semanas(v[sala.serie]), **series}}, ensure_ascii=False, separators=(",", ":")).encode()
    return lee


DIALOGOS = {clave: lector(sala) for clave, sala in SALAS.items()}


# --- Convertir y comprobar -----------------------------------------------------------------------------------------------

def acumulado(serie: dict[str, int], anio: int, semana: int) -> int:
    """La suma de las semanas 1 a ``semana``. Si falta una, el total no se puede saber."""
    try:
        return sum(serie[f"{anio}-{s:02d}"] for s in range(1, semana + 1))
    except KeyError as exc:
        raise FuenteCaida(f"a la serie semanal le falta la {exc.args[0]}") from exc


def fila(indicadores: dict[str, dict], nombre: str, anio: int) -> tuple[float, float]:
    """(este año, el anterior) de un indicador de la tabla, que a veces agrega «hasta la SE50» a su nombre."""
    suya = next((v for n, v in indicadores.items() if n.partition(" hasta la SE")[0] == nombre), None)
    if suya is None or not {str(anio), str(anio - 1)} <= set(suya):
        raise FuenteCaida(f"la tabla de indicadores ya no trae «{nombre}» de {anio} y {anio - 1}")
    return numero(suya[str(anio)], nombre), numero(suya[str(anio - 1)], nombre)


def _comprueba(d: dict, anio: int, semana: int) -> None:
    """La tabla y la serie son dos salidas distintas de la sala: tienen que contar lo mismo, este año y el anterior."""
    if d["hasta"] != semana:
        raise FuenteCaida(f"la página anuncia la semana {semana} y su figura llega a la {d['hasta']}")
    for partes in ({"indicadores": d["indicadores"], "serie": d["series"][PAIS]}, *d["otros"].values()):
        contados = tuple(acumulado(partes["serie"], a, semana) for a in (anio, anio - 1))
        if contados != fila(partes["indicadores"], "Episodios", anio):
            raise FuenteCaida("la serie semanal no suma los episodios que dice su tabla")


def _son_todas(d: dict, anio: int) -> None:
    """Las razones, si las hay, son las de todos los departamentos, y la del país es la misma de la tabla."""
    razones = d["razones"]
    if not razones:
        return
    if len(razones) != len(departamentos()) + 1:
        raise FuenteCaida(f"la figura por departamento trae {len(razones) - 1} de {len(departamentos())}")
    if abs(razones[PAIS] - fila(d["indicadores"], "Razón (x 10 mil Hab.)", anio)[0]) > 0.01:
        raise FuenteCaida("la razón del país no es la misma en la figura y en la tabla")


def _suman(d: dict, anio: int, semana: int) -> None:
    """Con todos los departamentos, su suma es la del país."""
    deps = [s for n, s in d["series"].items() if n != PAIS]
    if len(deps) < len(departamentos()):
        return
    pais, suma = acumulado(d["series"][PAIS], anio, semana), sum(acumulado(s, anio, semana) for s in deps)
    if abs(suma - pais) > TOLERANCIA * pais:
        raise FuenteCaida(f"los departamentos suman {suma} episodios y el total del país es {pais}")


def _son_semanas(d: dict) -> None:
    """Todas las semanas de todas las series existen. Una mal escrita quedaría en la memoria y dañaría cada corrida siguiente."""
    try:
        for s in {s for serie in (*d["series"].values(), *(o["serie"] for o in d["otros"].values())) for s in serie}:
            fechas_se(*map(int, s.split("-")))
    except (TypeError, ValueError) as exc:
        raise FuenteCaida("la serie semanal trae una semana que no existe", str(exc)) from exc


def _pide(ctx: Contexto, sala: Sala, corte: tuple, faltan: list[str]) -> dict:
    d = json.loads(ctx.pedir(sala.clave, f"{sala.pagina}#{','.join(faltan)}" if faltan else sala.pagina))
    _comprueba(d, *corte[1:])
    _son_semanas(d)
    _son_todas(d, corte[1])
    return d


def _faltan(sala: Sala, d: dict) -> list[str]:
    return [n for n in nombres(sala) if n not in d["series"]] + [k for k in sala.otros if k not in d["otros"]]


def _incompleta(sala: Sala, d: dict) -> list[tuple[str, str]]:
    """Un departamento o un grupo de edad que no vino no sale en el Tablero: quien mantiene el robot tiene que saberlo."""
    faltan = _faltan(sala, d)
    return [("tablero-fuente-caida", f"a la edición le faltan {len(faltan)} partes: {', '.join(faltan)}")] if faltan else []


def _pendiente(sala: Sala, guardada: dict) -> list[str]:
    """Lo que faltó de la edición y todavía se vuelve a pedir."""
    return _faltan(sala, guardada["datos"]) if guardada["intentos"] < MAX_INTENTOS else []


def _de_memoria(guardada: dict) -> tuple[tuple, dict]:
    return (date.fromisoformat(guardada["corte"]), *guardada["semana"]), guardada["datos"]


def _completa(ctx: Contexto, sala: Sala, corte: tuple, guardada: dict) -> list[tuple[str, str]]:
    """Pide lo que faltó de una edición que ya se tiene. Si vuelve a fallar, lo que hay sigue valiendo."""
    faltan = _pendiente(sala, guardada)
    if not faltan:
        return []
    guardada["intentos"] += 1
    try:
        nueva = _pide(ctx, sala, corte, faltan)
        junta = {**guardada["datos"], **{k: {**guardada["datos"][k], **nueva[k]} for k in ("series", "otros")}}
        _suman(junta, *corte[1:])
    except FuenteCaida as exc:
        return [("tablero-fuente-caida", f"no llegó una parte de la sala ({len(faltan)}): {exc}")]
    guardada["datos"] = junta
    return []


def edicion(ctx: Contexto, sala: Sala, corte_de: Callable[[str], tuple]) -> tuple[tuple, dict, list[tuple[str, str]]]:
    """((día, año, semana), datos, avisos). Una edición se consulta una vez y queda en la memoria; si la página no responde o la
    nueva no se entiende, sigue la anterior con su fecha: vence sola."""
    guardada: Optional[dict] = ctx.estado.get(sala.clave)
    if reciente(guardada, "visto", ctx.ahora, ext_cdc.MIRA_H) and not _pendiente(sala, guardada):
        return *_de_memoria(guardada), _incompleta(sala, guardada["datos"])
    try:
        corte = corte_de(ctx.pedir(f"{sala.clave}.html", sala.pagina).decode("utf-8", errors="replace"))
        if guardada and guardada["corte"] == corte[0].isoformat():
            guardada["visto"] = iso(ctx.ahora)
            dichos = _completa(ctx, sala, corte, guardada)
            return corte, guardada["datos"], dichos or _incompleta(sala, guardada["datos"])
        datos = _pide(ctx, sala, corte, [])
        _suman(datos, *corte[1:])
        ctx.estado[sala.clave] = {"corte": corte[0].isoformat(), "semana": list(corte[1:]), "datos": datos, "intentos": 0, "visto": iso(ctx.ahora)}
        return corte, datos, _incompleta(sala, datos)
    except FuenteCaida as exc:
        if not guardada:
            raise
        return *_de_memoria(guardada), [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]
