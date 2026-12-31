"""Lo que la lista de la SUNASS no trae de cada corte de agua: distrito, dirección, causa, conexiones y horas seguidas.

Sale de la ficha de cada corte. Un flujo del equipo las lee una vez al día y deja ``cortes_sunass.csv`` en la rama de solo
datos ``data-cortes-agua`` (su README explica cada columna). Qué cortes siguen en curso lo decide el registro, que se lee
cada hora: esta tabla solo les agrega detalle. Un corte que todavía no está en ella queda con su departamento.

Las horas seguidas se cuentan aquí, con los tramos de la tabla y las horas que el registro da ahora: si la empresa adelanta el
retorno, el color baja en la misma hora y no con la lectura del día siguiente.

El color es un acuerdo del equipo, no un nivel oficial: más de 8 horas seguidas es rojo; de 6 a 8, naranja en un distrito
denso y amarillo en otro; de 4 a 6, amarillo solo en uno denso.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import datetime, timedelta
from typing import Callable, NamedTuple, Optional

from ..textnorm import fold
from .ext_base import LIMA, PERU, UTC, Fuente, FuenteCaida, ambito, desde_iso, horas, indicador

CSV = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-cortes-agua/cortes_sunass.csv"
CLAVE = "cortes-agua.csv"
_COLUMNAS = {"codigo", "ubigeo", "distrito", "direccion", "inicio", "retorno_previsto", "tipo", "causa", "motivo", "conexiones",
             "cifra_dudosa", "horario_dudoso", "empresa", "estado_registro", "causa_origen", "horas_seguidas", "densidad"}
#: Habitantes por km² desde los que un distrito es denso.
DENSO = 1500
ESCALA = "Acuerdo del equipo: horas seguidas sin agua y densidad del distrito"
#: Los anunciados que se cuentan (días hacia adelante) y cuántos se nombran, del que afecta más conexiones al que menos.
DIAS_ANUNCIADOS, ANUNCIADOS = 4, 3
LARGO_DIRECCION = 90
#: La tabla se lee una vez al día. Con más horas que estas, se perdió una lectura.
HORAS_TABLA = 36
#: Con una hora o menos de agua entre dos tramos, la zona los vive como un solo corte.
PAUSA = timedelta(hours=1)
#: Cuántos códigos después puede estar la corrección. Los códigos siguen el orden en que se anota: de septiembre de 2025 a diciembre
#: de 2026, 33 de los 137 registros incompletos tienen otro completo e igual entre los 12 siguientes; el que sigue, 33 después (un
#: día). Al revés, uno completo que otro incompleto repite, hay 2: esos se cuentan los dos.
CERCA = 20
#: En la tabla de fichas, lo que tiene que coincidir para que sean el mismo corte.
IGUALES = ("empresa", "ubigeo", "retorno_previsto", "tipo", "motivo")


def repetidos(cortes: dict[str, dict], estado: str, iguales: Callable[[dict], tuple]) -> set[str]:
    """Los registros que la empresa dejó incompletos y volvió a anotar enseguida, completos, con un código nuevo. Con el 079644
    (SEDAPAL, 86 586 conexiones, «desde el 25/12») y el 079645 (igual, «desde el 27/12», ocho minutos después), contarlos a los
    dos duplicaba las conexiones y ponía en rojo un corte de menos de dos horas."""
    completos: dict[tuple, list[int]] = {}
    for k, c in cortes.items():
        if c[estado] == "completo":
            completos.setdefault(iguales(c), []).append(int(k))
    return {k for k, c in cortes.items()
            if c[estado] == "incompleto" and any(0 < n - int(k) <= CERCA for n in completos.get(iguales(c), []))}


def sin_repetidos(filas: dict[str, dict]) -> dict[str, dict]:
    """La tabla sin ellos."""
    fuera = repetidos(filas, "estado_registro", lambda f: tuple(f[c] for c in IGUALES))
    return {k: f for k, f in filas.items() if k not in fuera}


def tabla(cuerpo: bytes) -> dict[str, dict]:
    """Código → fila. Sin una de sus columnas, la tabla entera deja de valer."""
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    faltan = _COLUMNAS - set(lector.fieldnames or [])
    if faltan:
        raise FuenteCaida(f"la tabla de cortes ya no trae {sorted(faltan)[:3]}")
    return sin_repetidos({f["codigo"]: f for f in lector})


def _numero(texto: Optional[str]) -> Optional[float]:
    try:
        return float(texto or "")
    except ValueError:
        return None


def color(horas_seguidas: float, densidad: float) -> str:
    denso = densidad >= DENSO
    if horas_seguidas > 8:
        return "rojo"
    if horas_seguidas >= 6:
        return "naranja" if denso else "amarillo"
    return "amarillo" if denso and horas_seguidas >= 4 else "verde"


class Seguidas(NamedTuple):
    """Las horas seguidas sin agua de una zona. ``tramo``: desde cuándo, hasta cuándo y cuántos registros se juntaron, si van más allá de
    las horas del propio corte. Se dice aparte porque no se deduce de ellas: a un corte le puede seguir otro que vuelve después."""
    horas: float
    tramo: Optional[tuple[datetime, datetime, int]]


def _tramo(fila: dict, corte: Optional[dict], ahora: datetime) -> dict:
    """Desde y hasta cuándo falta el agua según el registro o, si el corte ya no está en él, según la tabla. Uno que la tabla
    da por abierto y el registro no trae se anuló o terminó hace días: dura cero y no se une a otro."""
    desde, hasta = (desde_iso(corte[k]) for k in ("inicio", "fin")) if corte else (_hora(fila[k]) for k in ("inicio", "retorno_previsto"))
    if not corte and desde < ahora < hasta:
        hasta = desde
    return {"desde": desde, "hasta": hasta, "lugar": re.sub(r"[^a-z0-9]", "", fold(fila["direccion"]).lower()),
            "igual": fila["conexiones"] and (fila["conexiones"], fila["motivo"])}


def _se_tocan(a: dict, b: dict) -> bool:
    """La misma dirección, o la misma cifra de conexiones y el mismo motivo con una hora o menos entre uno y otro."""
    return bool(a["lugar"]) and a["lugar"] == b["lugar"] or bool(a["igual"]) and a["igual"] == b["igual"] and abs(b["desde"] - a["hasta"]) <= PAUSA


def _sigue(bloque: dict, t: dict) -> bool:
    return t["desde"] - bloque["hasta"] <= PAUSA and any(_se_tocan(a, t) for a in bloque["tramos"].values())


def _bloque(previos: list[dict], codigo: str, t: dict) -> dict:
    """Los bloques que el tramo ``t`` une, y él."""
    todos = [*previos, {**t, "tramos": {codigo: t}}]
    return {"desde": min(b["desde"] for b in todos), "hasta": max(b["hasta"] for b in todos), "tramos": {k: a for b in todos for k, a in b["tramos"].items()}}


def _seguidas(bloque: dict, t: dict) -> Seguidas:
    desde, hasta = bloque["desde"], bloque["hasta"]
    return Seguidas(horas(hasta, desde), None if (desde, hasta) == (t["desde"], t["hasta"]) else (desde, hasta, len(bloque["tramos"])))


def _une(tramos: dict[str, dict]) -> dict[str, Seguidas]:
    """Código → horas seguidas del bloque al que pertenece. La misma regla con que el flujo del equipo arma ``horas_seguidas``."""
    bloques: list[dict] = []
    for codigo, t in sorted(tramos.items(), key=lambda x: x[1]["desde"]):
        previos = [b for b in bloques if _sigue(b, t)]
        bloques = [*(b for b in bloques if b not in previos), _bloque(previos, codigo, t)]
    return {k: _seguidas(b, t) for b in bloques for k, t in b["tramos"].items()}


def _creible(t: dict) -> bool:
    return t["hasta"] > t["desde"]


def seguidas(filas: dict[str, dict], registro: dict[str, dict], ahora: datetime) -> dict[str, Seguidas]:
    """Código → horas seguidas sin agua en su zona. ``registro``: todos sus cortes, también los que ya terminaron. Una hora de la tabla que no se lee deja sin color a ese corte, no a los demás."""
    zonas: dict[tuple, dict[str, dict]] = {}
    for codigo, f in filas.items():
        try:
            t = _tramo(f, registro.get(codigo), ahora)
        except FuenteCaida:
            continue
        if _creible(t):
            zonas.setdefault((f["empresa"], f["ubigeo"], f["distrito"]), {})[codigo] = t
    return {k: h for tramos in zonas.values() for k, h in _une(tramos).items()}


def _nivel(fila: dict, duran: dict[str, Seguidas]) -> Optional[dict]:
    """El color, sin rango: ``rango`` es de los niveles oficiales."""
    seguidas = duran.get(fila["codigo"])
    if seguidas is None or fila["horario_dudoso"] == "si":
        return None
    densidad = _numero(fila["densidad"])
    return _sin_densidad(seguidas) if densidad is None else _dicho(seguidas, color(seguidas.horas, densidad))


def _juntas(tramo: Optional[tuple[datetime, datetime, int]]) -> str:
    """Lo lee ``corteDe`` en cortes.js."""
    if not tramo:
        return ""
    desde, hasta = (t.astimezone(LIMA) for t in tramo[:2])
    return f", del {desde:%d/%m %H:%M} al {hasta:%d/%m %H:%M} en {tramo[2]} registros"


def _dicho(seguidas: Seguidas, tono: str) -> dict:
    texto = f"{seguidas.horas:.1f}".removesuffix(".0").replace(".", ",")
    return {"rango": None, "texto": f"{texto} horas seguidas{_juntas(seguidas.tramo)}", "escala": ESCALA, "original": tono}


def _sin_densidad(duran: Seguidas) -> dict:
    """Más de 8 horas es rojo en cualquier distrito. Con menos, el color depende de la densidad: se dicen las horas, sin color."""
    return _dicho(duran, "rojo" if duran.horas > 8 else "sin densidad")


def _sin_ficha(corte: dict) -> dict:
    return _sin_densidad(Seguidas(horas(desde_iso(corte["fin"]), desde_iso(corte["inicio"])), None))


def conexiones(fila: dict) -> Optional[int]:
    n = _numero(fila["conexiones"])
    return None if n is None or fila["cifra_dudosa"] == "si" else int(n)


def lugar(fila: dict) -> Optional[dict]:
    """«Mala (Cañete, Lima)». Si toca varios distritos, el código es el de la provincia y el nombre los dice."""
    try:
        donde, provincia, depto = (ambito(fila["ubigeo"][:n])["nombre"] for n in (6, 4, 2))
    except KeyError:
        return None
    nombre = donde if len(fila["ubigeo"]) == 6 else fila["distrito"].replace("; ", ", ")
    dentro = depto if provincia == depto else f"{provincia}, {depto}"
    return ambito(fila["ubigeo"]) | {"nombre": nombre if nombre == dentro else f"{nombre} ({dentro})"}


def causa(fila: dict) -> str:
    dicha = "" if fila["causa_origen"] == "pendiente" else fila["causa"].strip()
    return dicha[:1].lower() + dicha[1:]


def _direccion(fila: dict) -> str:
    texto = " ".join(fila["direccion"].split()).strip("(). ")
    return texto if len(texto) <= LARGO_DIRECCION else f"{texto[:LARGO_DIRECCION].rstrip()}…"


def agrega(uno: dict, corte: dict, fila: Optional[dict], duran: dict[str, Seguidas]) -> dict:
    """Un corte en curso con lo que dice su ficha. Sin ficha, solo se sabe si pasa de 8 horas."""
    donde = lugar(fila) if fila else None
    if not donde:
        return {**uno, "nivel": _sin_ficha(corte)}
    direccion = _direccion(fila)
    nombre = uno["nombre"].replace(f"Motivo: {corte['motivo']}.", f"Motivo: {causa(fila)}.") if causa(fila) else uno["nombre"]
    return {**uno, "ambito": donde, "valor": conexiones(fila), "unidad": "conexiones", "nivel": _nivel(fila, duran),
            "nombre": f"{nombre}. Dirección: {direccion}" if direccion else nombre}


# --- Los anunciados ------------------------------------------------------------------------------------------------------

def _hora(texto: str) -> datetime:
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=LIMA).astimezone(UTC)
    except ValueError as exc:
        raise FuenteCaida(f"una hora de la tabla de cortes no se lee: {texto[:30]!r}") from exc


def _anunciado(fila: dict, fuente: Fuente, hasta: datetime, duran: dict[str, Seguidas]) -> dict:
    empieza, vuelve = (_hora(fila[k]).astimezone(LIMA) for k in ("inicio", "retorno_previsto"))
    nombre = (f"Tipo: {fila['tipo']}. Servicio: agua potable. Motivo: {causa(fila) or 'no lo dice'}. {fila['empresa']}. "
              f"Empieza: {empieza:%d/%m %H:%M}. Reposición prevista: {vuelve:%d/%m %H:%M}")
    return indicador(f"corte-anunciado:{fila['codigo']}", "agua", nombre, "conexiones", fuente, lugar(fila), conexiones(fila),
                     hasta, nivel_=_nivel(fila, duran))


def al_dia(filas: dict[str, dict], registro: dict[str, dict], ahora: datetime) -> None:
    """La tabla no dice cuándo se leyó. Se sabe por su corte anotado más tarde en el registro, que recibe varios cada día. Una
    vieja no sirve para contar lo que viene: le faltarían los últimos anunciados y daría un cero falso."""
    ultimo = max((desde_iso(registro[k]["anotado"]) for k in filas if k in registro), default=None)
    if ultimo is None or horas(ahora, ultimo) > HORAS_TABLA:
        raise FuenteCaida(f"la tabla de cortes no tiene ninguno anotado en las últimas {HORAS_TABLA} horas")


def anunciados(filas: dict[str, dict], fuente: Fuente, ahora: datetime, hasta: datetime, duran: dict[str, Seguidas]) -> list[dict]:
    """Cuántos cortes empiezan en los próximos días y los que afectan más conexiones. Su hora es la de la lectura: el
    contrato no admite una futura."""
    tope = ahora + timedelta(days=DIAS_ANUNCIADOS)
    suyos = [f for f in filas.values() if ahora < _hora(f["inicio"]) <= tope and lugar(f)]
    mayores = sorted(suyos, key=lambda f: (-(conexiones(f) or 0), f["inicio"], f["codigo"]))[:ANUNCIADOS]
    cuenta = indicador("cortes-anunciados:PE", "agua", f"Cortes de agua anunciados para los próximos {DIAS_ANUNCIADOS} días",
                       "cortes", fuente, dict(PERU), len(suyos), hasta)
    return [cuenta, *(_anunciado(f, fuente, hasta, duran) for f in mayores)]
