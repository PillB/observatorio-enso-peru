"""Dengue por departamento para el tablero: acumulado, muertes, incidencia y cambio de la última semana cerrada.

Tres reglas que la fuente obliga a cuidar:

* La última semana que publica la sala siempre está incompleta: el 23 de diciembre de 2026 la 50 iba en 15 540 casos y la
  49 en 20 849, porque los casos se notifican tarde. El cambio semanal compara las dos anteriores, ya cerradas.
* Un departamento sin fila, o una semana sin valor, es un hueco: nunca cero casos.
* De 1 a 4 personas no se da el número (regla del tablero para todo dato de personas, aunque la sala sí lo publique).
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, departamentos,
                       horas, hueco, indicador, numero)
from .ext_cdc import PAGINA, nombre_limpio

#: La sala cierra los sábados y se publica el miércoles o jueves siguiente: el dato más viejo que es normal ver tiene 12
#: días. Con 13 ya faltó una publicación.
DENGUE = Fuente("cdc-dengue", "MINSA, CDC Perú", "Sala situacional de dengue", PAGINA,
                "Información pública (Ley N° 27806)", "reporte", 13 * 24, "salud")
MIN_CASOS = 20
#: Corridas en que se vuelve a pedir la serie de un departamento que no llegó: cada una le cuesta una sesión al CDC.
MAX_INTENTOS = 5
UN_DIA = timedelta(days=1)
_CORTE = re.compile(r"(\d{2})-(\d{2})-(\d{4})\s*\(SE\s*(\d{1,2})\)")


# --- Semana epidemiológica -----------------------------------------------------------------------------------------------

def _domingo_1(anio: int) -> date:
    """El domingo en que empieza la semana 1: la primera con al menos cuatro días de enero (la que tiene el 4)."""
    d = date(anio, 1, 4)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def fechas_se(anio: int, semana: int) -> tuple[date, date]:
    """(domingo, sábado) de una semana epidemiológica."""
    inicio = _domingo_1(anio) + timedelta(weeks=semana - 1)
    if semana < 1 or inicio >= _domingo_1(anio + 1):
        raise ValueError(f"{anio} no tiene semana epidemiológica {semana}")
    return inicio, inicio + 6 * UN_DIA


def se_de(d: date) -> tuple[int, int]:
    """(año, semana) de un día. Los primeros días de enero pueden ser de la última semana del año anterior."""
    anio = next(a for a in (d.year + 1, d.year, d.year - 1) if _domingo_1(a) <= d)
    return anio, (d - _domingo_1(anio)).days // 7 + 1


# --- Lectura -------------------------------------------------------------------------------------------------------------

def _corte(pagina: str) -> tuple[date, int, int]:
    """(día, año, semana) hasta donde llega la sala. La fecha y la semana tienen que ser la misma."""
    m = _CORTE.search(pagina)
    if not m:
        raise FuenteCaida("la sala ya no dice su fecha de corte")
    try:
        dia = date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError as exc:
        raise FuenteCaida(f"fecha de corte ilegible: {m[0]}") from exc
    anio, semana = se_de(dia)
    if semana != int(m[4]):
        raise FuenteCaida(f"la sala dice {m[0]}, pero ese día es de la semana {semana}")
    return dia, anio, semana


def _tasa(casos: float, poblacion: float) -> float:
    return round(casos / poblacion * 100_000, 2)


def _filas(tabla: dict) -> dict[str, dict]:
    """Departamento → casos, población, muertes. La tasa publicada tiene que salir de los casos y la población de su misma
    fila: si no, las columnas se desalinearon y cada cifra sería de otro departamento."""
    columnas = {c: campo(tabla, c) for c in ("geo", "q_cne", "pob", "q_cne_t", "q_def")}
    if len({len(v) for v in columnas.values()}) != 1:
        raise FuenteCaida("la tabla por departamento trae columnas de distinto largo")
    out = {}
    for geo, casos, pob, tasa, muertes in zip(*columnas.values()):
        casos, pob = numero(casos, "casos"), numero(pob, "población")
        if pob <= 0 or abs(_tasa(casos, pob) - numero(tasa, "incidencia")) > 0.02:
            raise FuenteCaida(f"la incidencia de {nombre_limpio(geo)} no sale de sus casos y su población")
        out[codigo_dep(nombre_limpio(geo))] = {"casos": casos, "poblacion": pob, "muertes": numero(muertes, "muertes")}
    if not out:
        raise FuenteCaida("la tabla por departamento llegó vacía")
    return out


def _acumulados(anios: dict, anio: int) -> dict[int, Optional[float]]:
    return {int(s): v for s, v in anios.get(str(anio), [])}


def casos_semana(anios: dict, anio: int, semana: int) -> Optional[float]:
    """Los casos de una semana, de la serie acumulada. ``None`` si falta esa semana o la anterior."""
    acumulado = _acumulados(anios, anio)
    este, antes = acumulado.get(semana), 0 if semana == 1 else acumulado.get(semana - 1)
    if este is None or antes is None:
        return None
    return numero(este, "acumulado") - numero(antes, "acumulado")


def previa(anio: int, semana: int) -> tuple[int, int]:
    return se_de(fechas_se(anio, semana)[0] - UN_DIA)


def cambio(antes: Optional[float], ahora: Optional[float]) -> tuple[Optional[int], Optional[str]]:
    """(cambio en %, por qué no hay). Con pocos casos, un porcentaje dice más de la suerte que del brote."""
    if antes is None or ahora is None:
        return None, "La sala no trae una de las dos semanas que se comparan"
    if min(antes, ahora) < 0:
        return None, "La sala corrigió sus acumulados hacia abajo: el cambio semanal no se puede calcular"
    if min(antes, ahora) < MIN_CASOS:
        return None, f"Menos de {MIN_CASOS} casos en una de las dos semanas: el porcentaje no es confiable"
    return round((ahora - antes) / antes * 100), None


# --- Indicadores ---------------------------------------------------------------------------------------------------------

def _dia(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


class _Boletin:
    """Los indicadores de una edición de la sala: todos llevan su fecha de corte y dicen su semana."""

    def __init__(self, dia: date, anio: int, semana: int, ahora: datetime):
        self.hasta = datetime.combine(dia, time(23, 59, 59), LIMA).astimezone(UTC)
        self.cerrada = previa(anio, semana)
        self.anterior = previa(*self.cerrada)
        self.hasta_se = f"{anio}, hasta la SE {semana}"
        tarde = horas(ahora, self.hasta) > DENGUE.max_horas
        self.atrasado = f"La sala llega hasta el {_dia(dia)}: falta la edición de la última semana" if tarde else None

    def dato(self, id_: str, nombre: str, unidad: str, donde: dict, valor, motivo: Optional[str] = None, **mas) -> dict:
        if valor is None:
            return hueco(id_, "salud", nombre, unidad, DENGUE, donde, motivo)
        return indicador(id_, "salud", nombre, unidad, DENGUE, donde, valor, self.hasta, atrasado=self.atrasado, **mas)

    def personas(self, id_: str, nombre: str, donde: dict, n: float, **mas) -> dict:
        if 0 < n < 5:
            return self.dato(id_, nombre, "personas", donde, None, "Menos de 5 personas: no se da el número")
        return self.dato(id_, nombre, "personas", donde, n, **mas)

    def totales(self, codigo: str, donde: dict, fila: dict) -> list[dict]:
        """Casos sobre la población (de ahí sale la incidencia de cada departamento) y muertes."""
        return [self.personas(f"dengue-casos:{codigo}", f"Casos de dengue de {self.hasta_se}", donde, fila["casos"],
                              denominador=fila["poblacion"]),
                self.personas(f"dengue-muertes:{codigo}", f"Muertes por dengue de {self.hasta_se}, con las que se investigan",
                              donde, fila["muertes"])]

    def incidencia(self, total: dict) -> dict:
        return self.dato("dengue-incidencia:PE", f"Incidencia de dengue de {self.hasta_se}", "casos por 100 mil habitantes",
                         dict(PERU), _tasa(total["casos"], total["poblacion"]))

    def semana(self, codigo: str, donde: dict, anios: dict) -> list[dict]:
        ultima, antes = casos_semana(anios, *self.cerrada), casos_semana(anios, *self.anterior)
        inicio, fin = fechas_se(*self.cerrada)
        pct, motivo = cambio(antes, ultima)
        nombre = f"Casos de dengue de la SE {self.cerrada[1]}, del {_dia(inicio)} al {_dia(fin)}"
        if ultima is None or ultima < 0:
            casos = self.dato(f"dengue-se:{codigo}", nombre, "personas", donde, None, motivo)
        else:
            casos = self.personas(f"dengue-se:{codigo}", nombre, donde, ultima)
        return [casos, self.dato(f"dengue-cambio:{codigo}", f"Dengue: SE {self.cerrada[1]} frente a la SE {self.anterior[1]}",
                                 "%", donde, pct, motivo)]


def _nacional(filas: dict[str, dict]) -> dict:
    return {k: sum(f[k] for f in filas.values()) for k in ("casos", "poblacion", "muertes")}


def _series(crudas: dict) -> dict[str, dict]:
    return {("PE" if n == "NACIONAL" else codigo_dep(n)): campo(s, "anios") for n, s in crudas.items()}


def _faltan(sala: dict) -> list[str]:
    """Los departamentos de la tabla cuya serie semanal todavía no llegó."""
    return [n for n in map(nombre_limpio, campo(campo(sala, "tabla"), "geo")) if n not in campo(sala, "series")]


def _pide_sala(ctx: Contexto, semana: int, faltan: list[str]) -> dict:
    sala = json.loads(ctx.pedir("dengue", f"{PAGINA}#{','.join(faltan)}" if faltan else PAGINA))
    if f"(SE {semana})" not in campo(sala, "hasta"):
        raise FuenteCaida(f"la página anuncia la semana {semana} y su tabla dice «{sala['hasta']}»")
    return sala


def _completa(ctx: Contexto, guardada: dict, semana: int) -> list[tuple[str, str]]:
    """Pide lo que faltó de una edición que ya se tiene. Si vuelve a fallar, lo que hay sigue valiendo."""
    sala, faltan = guardada["sala"], _faltan(guardada["sala"])
    if not faltan or guardada["intentos"] >= MAX_INTENTOS:
        return []
    guardada["intentos"] += 1
    try:
        sala["series"] |= _pide_sala(ctx, semana, faltan)["series"]
    except FuenteCaida as exc:
        return [("tablero-fuente-caida", f"no llegó la serie semanal de {len(faltan)} departamentos: {exc}")]
    return []


def _sala(ctx: Contexto) -> tuple[tuple[date, int, int], dict, list[tuple[str, str]]]:
    """(corte, sala, avisos). La edición ya leída sale de la memoria; una nueva se consulta (de uno a tres minutos). Si la
    nueva no llega, sigue la anterior con su fecha: vence sola."""
    guardada = ctx.estado.get("dengue")
    try:
        corte = _corte(ctx.pedir("dengue-pagina.html", PAGINA).decode("utf-8", errors="replace"))
        if not guardada or guardada["corte"] != corte[0].isoformat():
            guardada = {"corte": corte[0].isoformat(), "sala": _pide_sala(ctx, corte[2], []), "intentos": 0}
            ctx.estado["dengue"] = guardada
            return corte, guardada["sala"], []
        return corte, guardada["sala"], _completa(ctx, guardada, corte[2])
    except FuenteCaida as exc:
        if not guardada:
            raise
        dia = date.fromisoformat(guardada["corte"])
        return (dia, *se_de(dia)), guardada["sala"], [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]


def dengue(ctx: Contexto) -> Lectura:
    corte, sala, dichos = _sala(ctx)
    boletin = _Boletin(*corte, ctx.ahora)
    filas, series = _filas(campo(sala, "tabla")), _series(campo(sala, "series"))
    total = _nacional(filas)
    out = [boletin.incidencia(total), *boletin.totales("PE", dict(PERU), total),
           *boletin.semana("PE", dict(PERU), series.get("PE", {}))]
    for d in departamentos():
        if d in filas:
            out += boletin.totales(d, ambito(d), filas[d])
        out += boletin.semana(d, ambito(d), series.get(d, {}))
    return Lectura(out, boletin.hasta, (len(departamentos()), len(filas)), boletin.atrasado, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DENGUE, dengue)]
