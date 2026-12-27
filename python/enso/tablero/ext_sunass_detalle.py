"""Lo que la lista de la SUNASS no trae de cada corte de agua: distrito, dirección, causa, conexiones y horas seguidas.

Sale de la ficha de cada corte. Un flujo del equipo las lee una vez al día y deja ``cortes_sunass.csv`` en la rama de solo
datos ``data-cortes-agua`` (su README explica cada columna). Qué cortes siguen en curso lo decide el registro, que se lee
cada hora: esta tabla solo les agrega detalle. Un corte que todavía no está en ella queda con su departamento.

El color es un acuerdo del equipo, no un nivel oficial: más de 8 horas seguidas es rojo; de 6 a 8, naranja en un distrito
denso y amarillo en otro; de 4 a 6, amarillo solo en uno denso.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta
from typing import Optional

from .ext_base import LIMA, PERU, UTC, Fuente, FuenteCaida, ambito, desde_iso, horas, indicador

CSV = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-cortes-agua/cortes_sunass.csv"
CLAVE = "cortes-agua.csv"
_COLUMNAS = {"codigo", "ubigeo", "distrito", "direccion", "inicio", "retorno_previsto", "tipo", "causa", "conexiones",
             "cifra_dudosa", "horario_dudoso", "empresa", "causa_origen", "horas_seguidas", "densidad"}
#: Habitantes por km² desde los que un distrito es denso.
DENSO = 1500
ESCALA = "Acuerdo del equipo: horas seguidas sin agua y densidad del distrito"
#: Los anunciados que se cuentan (días hacia adelante) y cuántos se nombran, del que afecta más conexiones al que menos.
DIAS_ANUNCIADOS, ANUNCIADOS = 4, 3
LARGO_DIRECCION = 90


def tabla(cuerpo: bytes) -> dict[str, dict]:
    """Código → fila. Sin una de sus columnas, la tabla entera deja de valer."""
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    faltan = _COLUMNAS - set(lector.fieldnames or [])
    if faltan:
        raise FuenteCaida(f"la tabla de cortes ya no trae {sorted(faltan)[:3]}")
    return {f["codigo"]: f for f in lector}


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


def _nivel(fila: dict, corte: Optional[dict]) -> Optional[dict]:
    """El color, sin rango: ``rango`` es de los niveles oficiales. Si la empresa corrió la hora después de la última lectura
    de la ficha, valen las horas del registro."""
    seguidas = _numero(fila["horas_seguidas"])
    if seguidas is None or fila["horario_dudoso"] == "si":
        return None
    if corte:
        seguidas = max(seguidas, horas(desde_iso(corte["fin"]), desde_iso(corte["inicio"])))
    return _dicho(seguidas, color(seguidas, _numero(fila["densidad"]) or 0))


def _dicho(seguidas: float, tono: str) -> dict:
    texto = f"{seguidas:.1f}".removesuffix(".0").replace(".", ",")
    return {"rango": None, "texto": f"{texto} horas seguidas", "escala": ESCALA, "original": tono}


def _sin_ficha(corte: dict) -> Optional[dict]:
    """Más de 8 horas es rojo en cualquier distrito. Con menos falta la densidad, y el color no se decide."""
    duran = horas(desde_iso(corte["fin"]), desde_iso(corte["inicio"]))
    return _dicho(duran, "rojo") if duran > 8 else None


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


def agrega(uno: dict, corte: dict, fila: Optional[dict]) -> dict:
    """Un corte en curso con lo que dice su ficha. Sin ficha, solo se sabe si pasa de 8 horas."""
    donde = lugar(fila) if fila else None
    if not donde:
        return {**uno, "nivel": _sin_ficha(corte)}
    direccion = _direccion(fila)
    nombre = uno["nombre"].replace(f"Motivo: {corte['motivo']}.", f"Motivo: {causa(fila)}.") if causa(fila) else uno["nombre"]
    return {**uno, "ambito": donde, "valor": conexiones(fila), "unidad": "conexiones", "nivel": _nivel(fila, corte),
            "nombre": f"{nombre}. Dirección: {direccion}" if direccion else nombre}


# --- Los anunciados ------------------------------------------------------------------------------------------------------

def _hora(texto: str) -> datetime:
    try:
        return datetime.strptime(texto, "%Y-%m-%d %H:%M").replace(tzinfo=LIMA).astimezone(UTC)
    except ValueError as exc:
        raise FuenteCaida(f"una hora de la tabla de cortes no se lee: {texto[:30]!r}") from exc


def _anunciado(fila: dict, fuente: Fuente, hasta: datetime) -> dict:
    empieza, vuelve = (_hora(fila[k]).astimezone(LIMA) for k in ("inicio", "retorno_previsto"))
    nombre = (f"Tipo: {fila['tipo']}. Servicio: agua potable. Motivo: {causa(fila) or 'no lo dice'}. {fila['empresa']}. "
              f"Empieza: {empieza:%d/%m %H:%M}. Reposición prevista: {vuelve:%d/%m %H:%M}")
    return indicador(f"corte-anunciado:{fila['codigo']}", "agua", nombre, "conexiones", fuente, lugar(fila), conexiones(fila),
                     hasta, nivel_=_nivel(fila, None))


def anunciados(filas: dict[str, dict], fuente: Fuente, ahora: datetime, hasta: datetime) -> list[dict]:
    """Cuántos cortes empiezan en los próximos días y los que afectan más conexiones. Su hora es la de la lectura: el
    contrato no admite una futura."""
    tope = ahora + timedelta(days=DIAS_ANUNCIADOS)
    suyos = [f for f in filas.values() if ahora < _hora(f["inicio"]) <= tope and lugar(f)]
    mayores = sorted(suyos, key=lambda f: (-(conexiones(f) or 0), f["inicio"], f["codigo"]))[:ANUNCIADOS]
    cuenta = indicador("cortes-anunciados:PE", "agua", f"Cortes de agua anunciados para los próximos {DIAS_ANUNCIADOS} días",
                       "cortes", fuente, dict(PERU), len(suyos), hasta)
    return [cuenta, *(_anunciado(f, fuente, hasta) for f in mayores)]
