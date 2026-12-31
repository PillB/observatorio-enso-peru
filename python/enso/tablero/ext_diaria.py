"""La sala diaria del CDC Perú (MINSA), de dengue y de leptospirosis: casos, hospitalizados y muertes por departamento y semana.

Se actualiza de lunes a viernes con corte de las 08:00, y responde en un segundo. Es la misma sala que ``den_sala`` lee por distrito;
aquí bastan sus tres tablas nacionales. Va por delante de la sala semanal de dengue y del PDF de leptospirosis, que quedan de
respaldo. Solo trae el año en curso: al cambiar de año, la última lectura del que terminó se guarda en ``antes`` y vale, con su
fecha, hasta que la nueva tenga una semana cerrada (``ext_salud.diaria_de``).

``lee`` entrega lo recibido, recortado, que es también lo que se archiva para las pruebas::

    {"corte": "2026-12-28", "tablas": {"casos": {"titulo": …, "datos": {"Departamento": […], "1": […], …, "Total": […]}}, …},
     "detalle": {"Relacionados a dengue": […], "Total de fallecidos": […]}, "tipos": {"Conf.": [98, …], "Prob.": [40, …]}}

``tipos`` son los casos de cada semana, confirmados y probables, de la figura «Tendencias»: las tablas solo dan la suma. Se pide al final, y si
no llega o no suma lo mismo que la tabla, la lectura sale igual, sin esa separación.

Una tabla omite las semanas sin ningún caso y los departamentos sin ninguno en el año: son ceros, y la columna «Total» de cada
fila lo comprueba.

La página dice su corte. Si es el que ya se tiene, no se abre la sesión: ``{"corte": "2026-12-28", "igual": true}``.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time
from typing import Callable, NamedTuple, Optional

import httpx

from . import den_sala, ext_cdc
from .ext_base import LIMA, UTC, Contexto, FuenteCaida, codigo_dep, departamentos, iso, reciente
from .ext_base import _gaz as gazetteer

ENFERMEDADES = ("dengue", "leptospirosis")
#: Qué cuenta → (la tabla y su título en la página, cómo empieza ese título).
SALIDAS = {"casos": ("tab-tbl_casos_sem", "tab-tit_casos_sem", "Casos"), "hospital": ("tab-tbl_hosp_sem", "tab-tit_hosp_sem", "Hospitalizados"),
           "muertes": ("tab-tbl_def_sem", "tab-tit_def_sem", "Defunciones")}
#: La tabla por dirección de salud. Su columna de confirmados se llama igual en las dos enfermedades.
DETALLE, CONFIRMADAS, FALLECIDOS = "tab-tbl_dep", "Relacionados a dengue", "Total de fallecidos"
#: La figura de casos por semana y cómo se llaman sus dos barras, detrás del año.
FIGURA, TIPOS, ESPERA_FIGURA_S = "tab-fig_tendencia", ("Conf.", "Prob."), 15
#: Hora de Lima del corte que dice la página.
HORA_CORTE = time(8)
TOPE_S, ESPERA_S = 60, 45
#: Las que puede tener un año.
SEMANAS = 53
#: Cada cuántas horas se vuelven a leer las tablas de un mismo corte, por si el CDC corrige una sin cambiar la fecha.
RELEE_H = 6
#: Desde cuántos casos en el año ya no se cree que un departamento pase a no tener ninguno. Con menos, pueden haberlos descartado todos.
NO_SE_BORRAN = 20


class Diaria(NamedTuple):
    corte: date
    #: El de las tablas, según su título. En enero puede ser el que terminó.
    anio: int
    #: Qué cuenta → código de departamento → valores de la semana 1 a la última. Todos los departamentos, con ceros.
    tablas: dict[str, dict[str, list[int]]]
    #: Muertes confirmadas en el país. Las demás se investigan (dengue) o son probables (leptospirosis).
    confirmadas: int
    #: Casos confirmados del país en cada semana; los demás son probables. ``None``: la sala no dio la separación.
    confirmados: Optional[list[int]] = None

    def pais(self, que: str) -> list[int]:
        return [sum(c) for c in zip(*self.tablas[que].values())]

    @property
    def hasta(self) -> datetime:
        return datetime.combine(self.corte, HORA_CORTE, LIMA).astimezone(UTC)


# --- Pedir ---------------------------------------------------------------------------------------------------------------

def pagina(enfermedad: str) -> str:
    return f"{den_sala.APLICACION}?enf={enfermedad}"


def _inicio(enfermedad: str) -> dict:
    return {**den_sala._inicio(), "tab-sel_enf": enfermedad.upper(), ".clientdata_url_search": f"?enf={enfermedad}",
            **{f".clientdata_output_{s}_hidden": False for tabla, titulo, _ in SALIDAS.values() for s in (tabla, titulo)},
            f".clientdata_output_{DETALLE}_hidden": False}


def _tipos(figura, anio: int) -> dict[str, list]:
    """Las semanas que todavía no llegan vienen vacías."""
    barras = {str(s.get("name")): s["data"] for s in ext_cdc._opts(figura).get("series", [])}
    return {t: [int(v) for _, v in (p["value"] for p in barras[f"{anio} {t}"]) if str(v or "").strip()] for t in TIPOS}


def _pide_tipos(s: ext_cdc.Sesion, anio: int) -> dict[str, list]:
    """Una figura más de la misma sesión. Es un detalle: que falle no deja sin casos a nadie."""
    try:
        s.manda("update", {f".clientdata_output_{FIGURA}_hidden": False, f".clientdata_output_{FIGURA}_width": 900, f".clientdata_output_{FIGURA}_height": 500})
        return _tipos(s.espera({FIGURA}, ESPERA_FIGURA_S)[FIGURA], anio)
    except (FuenteCaida, httpx.HTTPError, LookupError, TypeError, ValueError):
        return {}


def _o_vacia(tabla) -> dict:
    """En enero todavía no hay muertes ni hospitalizados: esa tabla no llega."""
    return {"Departamento": [], "Total": []} if tabla is None else den_sala._datos(tabla)


def lector(enfermedad: str, sesion: Callable[..., ext_cdc.Sesion] = ext_cdc.Sesion) -> Callable:
    def lee(fetcher, url: str) -> bytes:
        """Tras ``#`` va el corte que ya se tiene, si basta con saber que no cambió."""
        m = den_sala._CORTE.search(fetcher.get([pagina(enfermedad)], archive=False).text)
        if not m:
            raise FuenteCaida("su página ya no dice el corte diario")
        corte = f"{m[3]}-{m[2]}-{m[1]}"
        if corte == url.partition("#")[2]:
            return json.dumps({"corte": corte, "igual": True}).encode()
        s = sesion(fetcher, pagina=den_sala.APLICACION, tope_s=TOPE_S)
        s.manda("init", _inicio(enfermedad))
        v = s.espera({DETALLE} | {x for tabla, titulo, _ in SALIDAS.values() for x in (tabla, titulo)}, ESPERA_S)
        tablas = {k: {"titulo": v[titulo], "datos": _o_vacia(v[tabla])} for k, (tabla, titulo, _) in SALIDAS.items()}
        detalle = {k: den_sala._datos(v[DETALLE]).get(k) for k in (CONFIRMADAS, FALLECIDOS)}
        return json.dumps({"corte": corte, "tablas": tablas, "detalle": detalle, "tipos": _pide_tipos(s, _anio_de(v[SALIDAS["casos"][1]], date.fromisoformat(corte)))}, ensure_ascii=False, separators=(",", ":")).encode()
    return lee


DIALOGOS = {f"cdc-diaria-{e}": lector(e) for e in ENFERMEDADES}


# --- Convertir y comprobar -----------------------------------------------------------------------------------------------

def _totales(datos: dict, filas: int) -> list:
    """Con menos totales que departamentos, los últimos quedarían en cero sin que nada lo note."""
    totales = datos.get("Total") or []
    if len(totales) != filas:
        raise FuenteCaida(f"una tabla trae {filas} departamentos y {len(totales)} totales")
    return totales


def _tabla(tabla: dict, semanas: int) -> dict[str, list[int]]:
    datos = tabla["datos"]
    if any(k.isdigit() and int(k) > semanas for k in datos):
        raise FuenteCaida("una tabla trae semanas que la de casos no tiene")
    out = {d: [0] * semanas for d in departamentos()}
    filas = den_sala._filas(tabla, "Departamento", semanas)
    if len({codigo_dep(n) for n, _ in filas}) != len(filas):
        raise FuenteCaida("un departamento viene dos veces")
    for (nombre, valores), total in zip(filas, _totales(datos, len(filas))):
        if sum(valores) != total:
            raise FuenteCaida(f"las semanas de {nombre[:40]} no suman su total")
        out[codigo_dep(nombre)] = valores
    return out


def _anio_de(titulo: str, corte: date) -> int:
    """El año de las tablas: el del corte o, en enero, el que terminó, si la página todavía lo muestra."""
    m = re.search(r", (\d{4})\b", str(titulo))
    if not m or int(m[1]) not in {corte.year, corte.year - (corte.month == 1)}:
        raise FuenteCaida(f"la tabla de casos no es la de {corte.year}: {str(titulo)[:80]!r}")
    return int(m[1])


def _titulo_de(que: str, titulo: str, enfermedad: str, anio: int) -> bool:
    return bool(re.match(rf"{SALIDAS[que][2]} de {enfermedad} según semana epidemiológica - Perú, {anio}\b", str(titulo), re.I))


def _confirmados(tipos: dict, pais: list[int]) -> Optional[list[int]]:
    """Solo si confirmados y probables suman, semana por semana, lo que dice la tabla."""
    conf, prob = (tipos.get(t) or [] for t in TIPOS)
    return conf if conf and [a + b for a, b in zip(conf, prob)] == pais and len(conf) == len(prob) else None


def convierte(crudo: bytes, enfermedad: str) -> Diaria:
    d = json.loads(crudo)
    corte, tablas = date.fromisoformat(d["corte"]), d["tablas"]
    anio = _anio_de(tablas["casos"]["titulo"], corte)
    for que in SALIDAS:
        if not _titulo_de(que, tablas[que]["titulo"], enfermedad, anio):
            raise FuenteCaida(f"la tabla de {que} no es la de {enfermedad} de {anio}: {str(tablas[que]['titulo'])[:80]!r}")
    semanas = den_sala._ultima(tablas["casos"]["datos"], SEMANAS)  # aquí todas tienen que venir seguidas
    leidas = {que: _tabla(tablas[que], semanas) for que in SALIDAS}
    pais = [sum(c) for c in zip(*leidas["casos"].values())]
    den_sala._en_fecha(anio, pais, corte)
    confirmadas = _confirmadas(d["detalle"], sum(map(sum, leidas["muertes"].values())))
    return Diaria(corte, anio, leidas, confirmadas, _confirmados(d.get("tipos") or {}, pais))


def _confirmadas(detalle: dict, muertes: int) -> int:
    if not muertes and not any(detalle[FALLECIDOS] or []):
        return 0
    confirmadas = sum(detalle[CONFIRMADAS])
    if muertes != sum(detalle[FALLECIDOS]) or not 0 <= confirmadas <= muertes:
        raise FuenteCaida("las muertes por dirección de salud no suman las de las semanas")
    return confirmadas


def _de(guardada: dict) -> Diaria:
    return Diaria(date.fromisoformat(guardada["corte"]), anio_de(guardada), guardada["tablas"], guardada["confirmadas"], guardada.get("confirmados"))


def anio_de(guardada: dict) -> int:
    """El de sus tablas. Lo guardado antes de anotarlo es del año de su corte."""
    return guardada.get("anio", int(guardada["corte"][:4]))


def _antes(guardada: Optional[dict], anio: int) -> dict:
    """La última lectura del año que terminó, para guardarla junto a la nueva."""
    if not guardada:
        return {}
    if anio_de(guardada) < anio:
        return {"antes": {k: v for k, v in guardada.items() if k != "antes"}}
    return {"antes": guardada["antes"]} if "antes" in guardada else {}


def del_anio_anterior(ctx: Contexto, enfermedad: str) -> Optional[Diaria]:
    antes = (ctx.estado.get(f"cdc-diaria-{enfermedad}") or {}).get("antes")
    return _de(antes) if antes else None


def _comprueba_que_esten(leida: Diaria, guardada: Optional[dict]) -> None:
    """La tabla omite al departamento sin casos, y uno que falta por error se ve igual: sus casos quedarían en cero, y el país con menos. Un total del año no
    vuelve a cero: el que ya tenía casos tiene que seguir ahí."""
    if not guardada or anio_de(guardada) != leida.anio:
        return
    ahora = leida.tablas["casos"]
    faltan = [gazetteer().deps[c]["name"] for c, v in guardada["tablas"]["casos"].items() if sum(v) >= NO_SE_BORRAN and not any(ahora.get(c, []))]
    if faltan:
        raise FuenteCaida(f"la tabla del {leida.corte.isoformat()} ya no trae a {', '.join(sorted(faltan))}, que tenía casos")


def _pide(ctx: Contexto, clave: str, enfermedad: str) -> Diaria:
    guardada = ctx.estado.get(clave)
    tengo = guardada["corte"] if reciente(guardada, "leido", ctx.ahora, RELEE_H) else ""
    crudo = ctx.pedir(clave, pagina(enfermedad) + (f"#{tengo}" if tengo else ""))
    dice = json.loads(crudo)
    if dice == {"corte": tengo, "igual": True}:
        return _de(guardada)
    leida = convierte(crudo, enfermedad)
    if leida.corte > ctx.ahora.astimezone(LIMA).date():
        raise FuenteCaida("dice un corte que todavía no llega")
    _comprueba_que_esten(leida, guardada)
    ctx.estado[clave] = {"corte": leida.corte.isoformat(), "anio": leida.anio, "leido": iso(ctx.ahora), "tablas": leida.tablas,
                         "confirmadas": leida.confirmadas, "confirmados": leida.confirmados,
                         "sin_separar": "tipos" in dice and leida.confirmados is None, **_antes(guardada, leida.anio)}
    return leida


def _sin_separar(guardada: dict) -> list[tuple[str, str]]:
    """Sin esto, el cuadro de confirmados y probables se iría sin que nadie lo sepa."""
    if not guardada.get("sin_separar"):
        return []
    return [("tablero-fuente-caida", f"el corte del {guardada['corte']} no se pudo separar en confirmados y probables: ¿cambió la figura {FIGURA}?")]


def lee(ctx: Contexto, enfermedad: str) -> tuple[Diaria, list[tuple[str, str]]]:
    """(lectura, avisos). Si hoy no responde o no se entiende, vale la última, con su fecha: vence sola."""
    clave = f"cdc-diaria-{enfermedad}"
    try:
        return _pide(ctx, clave, enfermedad), _sin_separar(ctx.estado[clave])
    except (FuenteCaida, LookupError, TypeError, ValueError) as exc:
        guardada = ctx.estado.get(clave)
        if not guardada:
            raise exc if isinstance(exc, FuenteCaida) else FuenteCaida("su sala diaria cambió de forma") from exc
        return _de(guardada), [("tablero-fuente-caida", f"se sigue con el corte del {guardada['corte']}: {exc}")]
