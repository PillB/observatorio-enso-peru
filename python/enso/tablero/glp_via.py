"""Si la Panamericana Sur figura cerrada donde pasa el GLP que va a Arequipa, Moquegua y Tacna (docs/tablero/glp-senal.md#la-carretera).

Es un hecho aparte: no suma ni resta nada a la señal de los grifos, y una vía abierta no quiere decir que haya GLP. Lee las tres
tablas de la rama ``data-vias-mtc``, que un flujo del equipo llena con los reportes del MTC de la mañana y de la noche. Lo que
falta o no cuadra sale como «sin datos» con su motivo, nunca como vía abierta.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple, Optional

from .ext_base import FuenteCaida, codigo_dep
from .ext_mtc_tabla import _REPORTE, NOMBRES, _filas, _via

#: De la salida sur de Nasca a la entrada a Arequipa. Más al sur un cierre no aísla a Arequipa.
DESDE_KM, HASTA_KM = 440, 980
#: Un cierre se muestra cuando lo dan dos reportes seguidos, y se retira cuando dos seguidos ya no lo dan.
SEGUIDOS = 2
#: Dos reportes con más días que estos entre uno y otro no son seguidos.
HUECO = 2
#: El flujo junta un tramo repetido, así que su cuenta puede diferir en una o dos filas de la del resumen del MTC (README de la rama).
TOLERA = 2
_SUR, _PANAMERICANA = NOMBRES["PE-1S"], ("PE-1S", "PE-1N")
_VIAS = {"codigo", "departamento", "ruta", "tramo", "km_inicio", "km_fin"}
_HISTORICO, _REPORTES = {"reporte", "codigo", "estado"}, {"reporte", "interrumpidos", "restringidos"}
#: (se avisa, el último reporte da un cierre) → qué se dice.
ESTADOS = {(True, True): "cerrada", (True, False): "reabriendo", (False, True): "un_reporte", (False, False): "abierta"}


class SinVia(RuntimeError):
    """No se puede decir cómo está la vía. ``motivo``: uno de los del contrato."""

    def __init__(self, motivo: str, dice: str):
        super().__init__(dice)
        self.motivo = motivo


class Reporte(NamedTuple):
    """Un reporte del MTC y los cortes que da en el tramo. ``sin_km``: ninguno se sabe ahí, y hay uno que no dice dónde está."""

    cuando: str
    cortes: tuple
    sin_km: bool

    @property
    def dia(self) -> date:
        return date.fromisoformat(self.cuando[:10])


def _tabla(carpeta: Path, nombre: str, columnas: set[str]) -> list[dict]:
    try:
        cuerpo = (carpeta / nombre).read_bytes()
    except OSError as e:
        raise SinVia("no_llego", f"no está {nombre}") from e
    try:
        return _filas(cuerpo, columnas)
    except FuenteCaida as e:
        raise SinVia("formato", f"{nombre}: {e}") from e


def _km(fila: dict) -> Optional[tuple[float, float]]:
    try:
        uno = float(fila["km_inicio"])
        otro = float(fila["km_fin"] or uno)
    except ValueError:
        return None
    return min(uno, otro), max(uno, otro)


def _es_sur(fila: dict) -> bool:
    """La Panamericana Sur, también cuando el MTC la escribe PE-1N en un departamento del sur. La costanera (PE-1SD) es otra vía."""
    ruta = fila["ruta"].upper().replace(" ", "")
    return ruta in _PANAMERICANA and _via(ruta, codigo_dep(fila["departamento"])) == _SUR


def _en_el_tramo(km: Optional[tuple[float, float]]) -> bool:
    return km is not None and km[1] >= DESDE_KM and km[0] <= HASTA_KM


def _cuadra(leido: dict, suyas: list[dict]) -> None:
    """El histórico tiene que traer lo que el propio reporte resumió. Si le faltan filas, un cierre podría no verse."""
    for estado, dicho in (("interrumpido", leido["interrumpidos"]), ("restringido", leido["restringidos"])):
        if not dicho.isdigit():
            raise SinVia("formato", "el resumen de un reporte no es un número")
        son = sum(1 for h in suyas if h["estado"] == estado)
        if abs(int(dicho) - son) > TOLERA:
            raise SinVia("a_medias", f"{leido['reporte']}: {son} tramos «{estado}» y el resumen dice {dicho}")


def _reporte(leido: dict, suyas: list[dict], sur: dict[str, dict]) -> Reporte:
    cerrados = [sur[h["codigo"]] for h in suyas if h["estado"] == "interrumpido" and h["codigo"] in sur]
    cortes = tuple(f for f in cerrados if _en_el_tramo(_km(f)))
    return Reporte(leido["reporte"], cortes, not cortes and any(_km(f) is None for f in cerrados))


def _misma_corrida(vias: list[dict], historico: list[dict], leidos: list[dict]) -> None:
    """Las tres tablas se escriben juntas: un tramo sin su fila, o un histórico más nuevo que la lista, delata una a medias."""
    if not leidos or not all(_REPORTE.fullmatch(x["reporte"]) for x in (*leidos, *historico)):
        raise SinVia("formato", "la lista de reportes de vías no se lee")
    sin_fila = {h["codigo"] for h in historico} - {v["codigo"] for v in vias}
    if sin_fila or max((h["reporte"] for h in historico), default="") > leidos[-1]["reporte"]:
        raise SinVia("a_medias", "el histórico y la tabla de vías no son de la misma corrida")


def serie(vias: list[dict], historico: list[dict], reportes: list[dict]) -> list[Reporte]:
    """Los reportes leídos, del más viejo al más nuevo, con los cortes que da cada uno en el tramo. «restringido» no es un corte."""
    leidos = sorted(reportes, key=lambda r: r["reporte"])
    _misma_corrida(vias, historico, leidos)
    de = defaultdict(list)
    for h in historico:
        de[h["reporte"]].append(h)
    for r in leidos[-SEGUIDOS:]:
        _cuadra(r, de[r["reporte"]])
    sur = {v["codigo"]: v for v in vias if _es_sur(v)}
    return [_reporte(r, de[r["reporte"]], sur) for r in leidos]


def _sigue(antes: Reporte, este: Reporte) -> bool:
    return bool(antes.cortes) == bool(este.cortes) and not antes.sin_km and not este.sin_km


def juzga(reportes: list[Reporte]) -> tuple[bool, int]:
    """(se avisa, cuántos reportes seguidos dicen lo mismo que el último). Un hueco de días empieza la cuenta de nuevo."""
    avisa, racha = False, 1
    for antes, este in pairwise(reportes):
        if (este.dia - antes.dia).days > HUECO:
            avisa, racha = False, 1
            continue
        racha = racha + 1 if _sigue(antes, este) else 1
        if racha >= SEGUIDOS:
            avisa = bool(este.cortes)
    return avisa, racha


def _cuando(r: Reporte) -> dict:
    dia, turno = r.cuando.split(" ")
    return {"dia": dia, "turno": turno}


def _donde(r: Reporte) -> dict:
    """Los tramos con el nombre que les da el MTC, de norte a sur, y de qué kilómetro a qué kilómetro hay cortes."""
    filas = sorted(r.cortes, key=_km)
    kms = [_km(f) for f in filas]
    return {"tramos": list(dict.fromkeys(" ".join(f["tramo"].split())[:60] for f in filas if f["tramo"])),
            "km": [int(min(a for a, _ in kms)), int(max(b for _, b in kms))]}


def _vacia(estado: str, **mas) -> dict:
    return {"estado": estado, "motivo": None, "reporte": None, "desde": None, "hasta": None, "tramos": [], "km": None} | mas


def arma(reportes: list[Reporte]) -> dict:
    """Lo que se dice de la vía con el último reporte."""
    ultimo = reportes[-1]
    if ultimo.sin_km:
        raise SinVia("sin_km", f"{ultimo.cuando}: un corte de la Panamericana Sur no trae su kilómetro")
    avisa, racha = juzga(reportes)
    estado = ESTADOS[avisa, bool(ultimo.cortes)]
    if estado == "abierta":
        return _vacia(estado, reporte=_cuando(ultimo))
    if estado == "reabriendo":
        antes = next(r for r in reversed(reportes) if r.cortes)
        return _vacia(estado, reporte=_cuando(ultimo), hasta=_cuando(antes)) | _donde(antes)
    return _vacia(estado, reporte=_cuando(ultimo), desde=_cuando(reportes[-racha])) | _donde(ultimo)


def lee(carpeta: Path) -> dict:
    """El estado de la vía según las tablas de ``carpeta``. Nunca levanta: lo que falta se dice con su motivo."""
    try:
        return arma(serie(_tabla(carpeta, "vias_mtc.csv", _VIAS), _tabla(carpeta, "vias_mtc_historico.csv", _HISTORICO),
                          _tabla(carpeta, "vias_mtc_reportes.csv", _REPORTES)))
    except (SinVia, FuenteCaida) as e:
        motivo = getattr(e, "motivo", "formato")
        print(f"::warning::GLP, carretera: sin datos ({motivo}): {e}")
        return _vacia("sin_datos", motivo=motivo)
