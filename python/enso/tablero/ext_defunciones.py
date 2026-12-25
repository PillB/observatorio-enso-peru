"""Muertes por toda causa, por mes y departamento, para el tablero. La causa no se conoce: no son muertes por lluvias.

El registro es el SINADEF, del Minsa. Su archivo abierto no se puede leer desde el robot: el portal del Estado responde a este
cliente con una página de bloqueo (HTTP 418) y no se rodea. Se lee la cuenta que publica un sitio independiente sobre esos
mismos datos, y se dice así en la pantalla: ni el Minsa ni el SINADEF publican estas cifras (``docs/tablero/externo.md``).

Cuatro reglas:

* Se compara un mes ya cerrado con el mismo mes del año anterior. Los certificados se registran tarde: el mes en curso y
  los primeros días del siguiente cuentan de menos, y una baja que solo es atraso parecería una mejora.
* Cada cambio va con lo que ese mismo cambio dio en los 12 meses anteriores. Un 33 % es raro en Áncash y ya pasó en Madre de
  Dios, donde mueren unas 100 personas al mes.
* Si los departamentos no suman el total del país, no se publica nada, tampoco lo leído antes. Si el sitio no responde, sigue
  lo anterior con su fecha y vence solo.
* No hay nivel ni color: ningún umbral oficial dice cuántas muertes son demasiadas.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from .ext_base import (LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, departamentos, desde_iso,
                       horas, hueco, indicador, iso, numero)
from .ext_defensoria import MESES

SITIO = "https://sinadef.appsbi.net/"
#: El sitio carga cada mañana los datos hasta la víspera. Tres días sin uno nuevo ya no es «el corte de ayer».
DEFUNCIONES = Fuente("defunciones", "sinadef.appsbi.net, sitio independiente",
                     "Muertes por toda causa: cuenta de un tercero sobre los datos abiertos del SINADEF (Minsa)", SITIO,
                     "Cuenta de un tercero sobre datos abiertos del Estado; el sitio no publica condiciones de uso", "reporte", 3 * 24,
                     "salud")
CADA_HORAS = 6
#: Días del mes siguiente que tienen que estar cargados para dar un mes por cerrado.
MARGEN_DIAS = 7
#: Con 50 muertes al mes, el puro azar mueve el cambio unos 20 puntos. Con menos, un porcentaje no dice nada.
MIN_MUERTES = 50
#: Muertes del país en un mes. En noviembre de 2017 fueron 8599; en abril de 2021, el peor de la pandemia, unas 35 000.
CREIBLE = (8_000, 60_000)
#: El archivo solo crece: tenía 1 628 318 registros el 24 de diciembre de 2026.
PISO_REGISTROS, PARTE_QUE_QUEDA = 1_600_000, 0.99
#: Muertes sin departamento del Perú: cuentan en el total y no tienen fila.
SIN_LUGAR = ("SIN REGISTRO", "EXTRANJERO")
SIN_CAUSA = "causa no establecida"


# --- Meses ---------------------------------------------------------------------------------------------------------------

def _antes(mes: str, n: int) -> str:
    """El mes ``AAAA-MM`` que está ``n`` meses antes."""
    anio, m = divmod(int(mes[:4]) * 12 + int(mes[5:7]) - 1 - n, 12)
    return f"{anio}-{m + 1:02d}"


def _cerrado(hasta: date) -> str:
    return _antes((hasta - timedelta(days=MARGEN_DIAS - 1)).isoformat()[:7], 1)


def _nombre_mes(mes: str) -> str:
    return MESES[int(mes[5:7]) - 1]


# --- Lectura -------------------------------------------------------------------------------------------------------------

def _datos(ctx: Contexto, clave: str, ruta: str) -> dict:
    try:
        datos = json.loads(ctx.pedir(clave, SITIO + ruta))
    except ValueError as exc:
        raise FuenteCaida(f"{clave}: respondió algo que no son datos") from exc
    return datos if isinstance(datos, dict) else {}


def _corte(meta: dict, hoy: date) -> date:
    try:
        dia = date.fromisoformat(str(campo(meta, "fecha_max")))
    except ValueError as exc:
        raise FuenteCaida(f"fecha ilegible: {str(meta['fecha_max'])[:40]!r}") from exc
    if dia > hoy:
        raise FuenteCaida(f"su último día tiene una fecha futura: {dia.isoformat()}")
    return dia


def _codigo(serie: str) -> str:
    return serie if serie in SIN_LUGAR else codigo_dep(serie)


def _series(deps: dict, pais: dict) -> dict[str, dict[str, float]]:
    """Código → mes → muertes. Los departamentos tienen que sumar el total del país en cada mes."""
    total = {campo(f, "mes"): numero(campo(f, "n"), "muertes") for f in campo(pais, "datos")}
    series: dict[str, dict[str, float]] = {}
    for f in campo(deps, "datos"):
        series.setdefault(_codigo(campo(f, "serie")), {})[campo(f, "mes")] = numero(campo(f, "n"), "muertes")
    for mes, n in total.items():
        suma = sum(s.get(mes, 0) for s in series.values())
        if suma != n:
            raise FuenteCaida(f"en {mes} los departamentos suman {_n(suma)} muertes y el total dice {_n(n)}")
    return {**series, "PE": total}


def _cambio(n: float, antes: float) -> float:
    return (n - antes) / antes * 100


def _comparado(serie: dict[str, float], mes: str) -> Optional[list[float]]:
    """[muertes del mes, un año antes, menor y mayor cambio de los 12 meses anteriores], o ``None`` si falta un mes."""
    meses = [serie.get(_antes(mes, k)) for k in range(25)]
    if not all(meses):
        return None
    previos = [_cambio(meses[k], meses[k + 12]) for k in range(1, 13)]
    return [meses[0], meses[12], min(previos), max(previos)]


def _creible(total: dict[str, float], mes: str) -> None:
    meses = [total.get(_antes(mes, k)) for k in range(25)]
    if None in meses:
        raise FuenteCaida("el total del país no trae los 25 meses que se comparan")
    raro = next((n for n in meses if not CREIBLE[0] <= n <= CREIBLE[1]), None)
    if raro is not None:
        raise FuenteCaida(f"un mes con {_n(raro)} muertes en el país está fuera de lo creíble")


def lee(corte: date, deps: dict, pais: dict) -> dict:
    """Lo que se guarda entre corridas: el mes cerrado, la comparación de cada lugar y el mes que sigue."""
    if campo(deps, "meses")[-1:] != [corte.isoformat()[:7]]:
        raise FuenteCaida("sus respuestas no son del mismo corte")
    series, mes = _series(deps, pais), _cerrado(corte)
    _creible(series["PE"], mes)
    sigue = _antes(mes, -1)
    return {"mes": mes, "lugares": {c: _comparado(series.get(c, {}), mes) for c in ("PE", *departamentos())},
            "sin_lugar": sum(series.get(s, {}).get(mes, 0) for s in SIN_LUGAR),
            "curso": [series["PE"].get(sigue), series["PE"][_antes(sigue, 12)]]}


# --- Memoria entre corridas ----------------------------------------------------------------------------------------------

def _vale(guardado: dict) -> dict:
    if "falla" in guardado:
        raise FuenteCaida(guardado["falla"])
    return guardado


def _sin_perdidas(filas: float, guardado: dict) -> float:
    if filas < max(PISO_REGISTROS, guardado.get("filas", 0) * PARTE_QUE_QUEDA):
        raise FuenteCaida(f"trae menos registros que antes: {_n(filas)}")
    return filas


def _pide(ctx: Contexto, guardado: dict) -> dict:
    """Primero el último día y el número de registros, que pesan 2 kB; las series, solo si algo cambió."""
    meta = _datos(ctx, "defunciones-meta", "api/meta")
    corte, filas = _corte(meta, ctx.ahora.astimezone(LIMA).date()), numero(campo(meta, "filas"), "registros")
    nuevo = {"pedido": iso(ctx.ahora), "hasta": corte.isoformat(), "filas": filas}
    if (guardado.get("hasta"), guardado.get("filas")) == (nuevo["hasta"], filas):
        return {**guardado, **nuevo}
    serie = f"api/serie-mensual?desde={_antes(_cerrado(corte), 24)[:4]}"
    deps, pais = (_datos(ctx, f"defunciones-{c}", serie + mas) for c, mas in
                  (("departamentos", "&serie_por=departamento"), ("pais", "")))
    try:
        _sin_perdidas(filas, guardado)
        return {**nuevo, **lee(corte, deps, pais)}
    except FuenteCaida as exc:
        return {"pedido": nuevo["pedido"], "falla": str(exc)}


def _lectura(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(lo leído, avisos). Si el sitio no responde sigue lo anterior; si respondió y no cuadra, nada."""
    guardado = ctx.estado.get("defunciones", {})
    if guardado and horas(ctx.ahora, desde_iso(guardado["pedido"])) < CADA_HORAS:
        return _vale(guardado), []
    try:
        ctx.estado["defunciones"] = guardado = _pide(ctx, guardado)
    except FuenteCaida as exc:
        if "hasta" not in guardado:
            raise
        return guardado, [("tablero-fuente-caida", f"se sigue con la lectura anterior: {exc}")]
    return _vale(guardado), []


# --- Indicadores ---------------------------------------------------------------------------------------------------------

def _n(n: float) -> str:
    """Como los escribe la pantalla: 5495 y 16.256."""
    return f"{n:,}".replace(",", ".") if n >= 10_000 else str(n)


class _Edicion:
    """Los indicadores de una lectura: todos llevan su último día."""

    def __init__(self, leido: dict, ahora: datetime):
        corte = date.fromisoformat(leido["hasta"])
        self.leido, self.dia, self.mes = leido, corte.day, _nombre_mes(leido["mes"])
        self.hasta = min(datetime.combine(corte, time(23, 59, 59), LIMA).astimezone(UTC), ahora)
        tarde = horas(ahora, self.hasta) > DEFUNCIONES.max_horas
        self.atrasado = f"El sitio solo llega hasta el {corte:%d/%m}" if tarde else None
        self.par = f"{self.mes} frente a {self.mes} de {int(leido['mes'][:4]) - 1}"

    def dato(self, id_: str, nombre: str, unidad: str, codigo: str, valor, motivo: Optional[str] = None, **mas) -> dict:
        nombre = f"{nombre}, {SIN_CAUSA}"
        if motivo:
            return hueco(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), motivo)
        return indicador(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), valor, self.hasta, atrasado=self.atrasado, **mas)

    def cambio(self, codigo: str, cifras: Optional[list[float]]) -> dict:
        id_, nombre = f"defunciones-cambio:{codigo}", f"Muertes por toda causa en {self.par}"
        if not cifras:
            return self.dato(id_, nombre, "%", codigo, None, "El sitio no trae todos los meses que se comparan")
        n, antes, menor, mayor = cifras
        if min(n, antes) < MIN_MUERTES:
            return self.dato(id_, nombre, "%", codigo, None, f"Menos de {MIN_MUERTES} muertes en uno de los dos meses: son muy pocas "
                             "para comparar")
        rango = f"de {round(menor)} % a {round(mayor)} % en los 12 meses anteriores"
        return self.dato(id_, f"{nombre} ({_n(n)} contra {_n(antes)}; {rango})", "%", codigo, round(_cambio(n, antes)))

    def suben(self) -> dict:
        """Cuántos departamentos suben más que en cualquiera de sus 12 meses anteriores: lo que ya les pasaba no cuenta. Aun sin
        que pase nada, a cada uno le toca su mayor cambio uno de cada 13 meses: se dice cuántos serían."""
        lugares = {c: x for c, x in self.leido["lugares"].items() if c != "PE" and x and min(x[:2]) >= MIN_MUERTES}
        suben = sorted(((_cambio(*x[:2]), c) for c, x in lugares.items() if _cambio(*x[:2]) > x[3]), reverse=True)
        primeros = [f"{ambito(c)['nombre']} ({round(v)} %)" for v, c in suben[:3]]
        resto = f" y {len(suben) - 3} más" if len(suben) > 3 else ""
        cuales = f": {', '.join(primeros)}{resto}" if suben else ""
        return self.dato("defunciones-suben:PE", f"Departamentos donde las muertes de {self.mes} subieron más que en cualquiera de sus "
                         f"12 meses anteriores (por azar serían unos {round(len(lugares) / 13)}){cuales}", "departamentos", "PE", len(suben), denominador=len(lugares))

    def curso(self) -> dict:
        """El mes que sigue al que se comparó, con el mismo mes del año anterior entero como única referencia."""
        n, antes = self.leido["curso"]
        sigue = _antes(self.leido["mes"], -1)
        mes, anio = _nombre_mes(sigue), int(sigue[:4]) - 1
        que = f"del 1 al {self.dia} de {mes}" if sigue == self.leido["hasta"][:7] else f"en {mes}, que aún puede subir"
        return self.dato("defunciones-curso:PE", f"Muertes por toda causa registradas {que} (todo {mes} de {anio}: {_n(antes)})",
                         "personas", "PE", n, None if n else "El sitio todavía no trae ese mes")


def muertes(ctx: Contexto) -> Lectura:
    leido, dichos = _lectura(ctx)
    e = _Edicion(leido, ctx.ahora)
    cambios = [e.cambio(c, cifras) for c, cifras in leido["lugares"].items()]
    con_dato = sum(i["valor"] is not None for i in cambios if i["ambito"]["codigo"] != "PE")
    detalle = (f"{e.atrasado}. " if e.atrasado else "") + (
        f"Cuenta de un tercero, no del Minsa. {leido['sin_lugar']} muertes de {e.mes} no dicen en qué departamento fueron")
    return Lectura([cambios[0], e.suben(), e.curso(), *cambios[1:]], e.hasta, (len(cambios) - 1, con_dato), detalle, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DEFUNCIONES, muertes)]
