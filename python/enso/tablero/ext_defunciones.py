"""Muertes por toda causa, por mes y departamento, para el tablero. La causa no se conoce: no son muertes por lluvias.

El registro es el SINADEF, del Minsa. Su archivo abierto no se puede leer desde el robot: los servidores del Estado le responden
con un bloqueo (HTTP 418 y 403) y no se rodea. Se lee la cuenta de un sitio independiente que dice usar esos mismos datos, y se
dice así en la pantalla: ni el Minsa ni el SINADEF publican estas cifras (``docs/tablero/externo.md``).

Cuatro reglas:

* Se compara un mes ya cerrado con el mismo mes del año anterior. Los certificados se registran tarde: el mes en curso y
  los primeros días del siguiente cuentan de menos, y una baja que solo es atraso parecería una mejora.
* Cada cambio va con lo que ese mismo cambio dio en los 12 meses anteriores. Un 33 % es raro en Áncash y ya pasó en Madre de
  Dios, donde mueren unas 100 personas al mes.
* Si los departamentos no suman el total del país, o un mes trae menos muertes que en la última lectura buena, no se publica
  nada, tampoco lo leído antes. La lectura buena se recuerda aunque haya fallas de por medio: es contra lo que se compara.
  Si el sitio no responde, sigue lo anterior con su fecha y vence solo.
* No hay nivel ni color: ningún umbral oficial dice cuántas muertes son demasiadas.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from .ext_base import (LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, departamentos, desde_iso,
                       horas, hueco, indicador, iso, numero)
from .ext_defensoria import MESES

SITIO = "https://sinadef.appsbi.net/"
#: El sitio carga cada mañana los datos hasta la víspera. Tres días sin uno nuevo ya no es «el corte de ayer».
DEFUNCIONES = Fuente("defunciones", "sinadef.appsbi.net, sitio independiente",
                     "Muertes por toda causa: cuenta de un tercero, según él, sobre los datos abiertos del SINADEF (Minsa)", SITIO,
                     "El sitio no publica condiciones de uso. El archivo del Minsa, según su copia en Zenodo, es ODC-BY 1.0", "reporte", 3 * 24,
                     "salud")
CADA_HORAS = 6
#: Días del mes siguiente que tienen que estar cargados para dar un mes por cerrado.
MARGEN_DIAS = 7
#: Con 50 muertes al mes, el puro azar mueve el cambio unos 20 puntos. Con menos, un porcentaje no dice nada.
MIN_MUERTES = 50
#: Muertes del país en un mes. En noviembre de 2017 fueron 8599; en abril de 2021, el peor de la pandemia, unas 37 000.
CREIBLE = (8_000, 60_000)
#: El archivo solo crece: tenía 1 628 318 registros el 24 de diciembre de 2026, y suma unos 180 000 al año.
REGISTROS, PARTE_QUE_QUEDA = (1_600_000, 10_000_000), 0.99
#: Lo que un mes puede cambiar entre dos lecturas: perder 10 muertes o el 1 %, lo que sea mayor, y un mes cerrado, ganar 10
#: muertes más el 10 % en el país o el 25 % en un departamento. Más que eso no es un certificado corregido o atrasado: es una
#: carga a medias o repetida.
HOLGURA, PIERDE, GANA_PAIS, GANA_DEP = 10, 0.01, 0.10, 0.25
#: El certificado con DNI electrónico es obligatorio desde el 1 de mayo de 2024: Lambayeque pasó de 233 muertes registradas en
#: abril a 503 en mayo. Una comparación que use meses de antes mide el registro, no las muertes.
COMPARABLE_DESDE = "2024-05"
#: Sube si cambia lo que se guarda, o si el registro corrige de verdad sus meses hacia abajo: la lectura siguiente parte de cero.
VERSION = 2
#: Muertes sin departamento del Perú: cuentan en el total y no tienen fila.
SIN_LUGAR = ("SIN REGISTRO", "EXTRANJERO")
SIN_CAUSA = "causa del cambio no establecida"


# --- Meses ---------------------------------------------------------------------------------------------------------------

def _antes(mes: str, n: int) -> str:
    """El mes ``AAAA-MM`` que está ``n`` meses antes."""
    anio, m = divmod(int(mes[:4]) * 12 + int(mes[5:7]) - 1 - n, 12)
    return f"{anio}-{m + 1:02d}"


def _cerrado(hasta: date) -> str:
    return _antes((hasta - timedelta(days=MARGEN_DIAS - 1)).isoformat()[:7], 1)


def _desde(mes: str) -> str:
    """El primer mes que hace falta: el cambio de cada uno de los 12 meses anteriores se compara con sus propios 12."""
    return max(COMPARABLE_DESDE, _antes(mes, 36))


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
        raise FuenteCaida("su último día no es una fecha legible", str(meta["fecha_max"])[:40]) from exc
    if dia > hoy:
        raise FuenteCaida(f"su último día tiene una fecha futura: {dia.isoformat()}")
    return dia


def _codigo(serie: str) -> str:
    return serie if serie in SIN_LUGAR else codigo_dep(serie)


def _mes(fila: dict) -> str:
    mes = campo(fila, "mes")
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", str(mes)):
        raise FuenteCaida("trae un mes que no se lee", str(mes)[:40])
    return mes


def _muertes(fila: dict) -> float:
    n = numero(campo(fila, "n"), "muertes")
    if n < 0 or n != int(n):
        raise FuenteCaida("trae un conteo de muertes que no es un número entero", str(n)[:40])
    return n


def _series(deps: dict, pais: dict) -> dict[str, dict[str, float]]:
    """Código → mes → muertes. Los departamentos tienen que sumar el total del país en cada mes."""
    total = {_mes(f): _muertes(f) for f in campo(pais, "datos")}
    series: dict[str, dict[str, float]] = {}
    for f in campo(deps, "datos"):
        series.setdefault(_codigo(campo(f, "serie")), {})[_mes(f)] = _muertes(f)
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


def _lugares(series: dict, mes: str) -> dict[str, Optional[list[float]]]:
    return {c: _comparado(series.get(c, {}), mes) for c in ("PE", *departamentos())}


def _contados(lugares: dict) -> dict[str, list[float]]:
    """Los departamentos con muertes suficientes para dar un porcentaje."""
    return {c: x for c, x in lugares.items() if c != "PE" and x and min(x[:2]) >= MIN_MUERTES}


def _subieron(lugares: dict) -> list[tuple[float, str]]:
    """(cambio, departamento), de mayor a menor, donde el cambio pasa del mayor de sus 12 meses anteriores."""
    return sorted(((_cambio(*x[:2]), c) for c, x in _contados(lugares).items() if _cambio(*x[:2]) > x[3]), reverse=True)


def _previos(series: dict, mes: str) -> list[int]:
    """[menor, mayor, meses]: cuántos departamentos daba la misma cuenta en cada mes del último año que se puede comparar."""
    antes = [_antes(mes, k) for k in range(1, 13) if _antes(mes, k + 24) >= _desde(mes)]
    cuentas = [len(_subieron(_lugares(series, m))) for m in antes]
    return [min(cuentas), max(cuentas), len(cuentas)]


def _creible(total: dict[str, float], mes: str) -> None:
    meses = [total.get(_antes(mes, k)) for k in range(37) if _antes(mes, k) >= _desde(mes)]
    if None in meses:
        raise FuenteCaida("el total del país no trae todos los meses que se comparan")
    # El mes en curso empieza en cero: solo tiene techo.
    raro = next((n for n in [*meses, max(CREIBLE[0], *total.values())] if not CREIBLE[0] <= n <= CREIBLE[1]), None)
    if raro is not None:
        raise FuenteCaida(f"un mes con {_n(raro)} muertes en el país está fuera de lo creíble")


def lee(corte: date, deps: dict, pais: dict) -> dict:
    """Lo que se guarda entre corridas: el mes cerrado, la comparación de cada lugar y el mes que sigue."""
    if campo(deps, "meses")[-1:] != [corte.isoformat()[:7]]:
        raise FuenteCaida("sus respuestas no son del mismo corte")
    series, mes = _series(deps, pais), _cerrado(corte)
    _creible(series["PE"], mes)
    sigue = _antes(mes, -1)
    return {"mes": mes, "lugares": _lugares(series, mes), "previos": _previos(series, mes), "series": series,
            "sin_lugar": sum(series.get(s, {}).get(mes, 0) for s in SIN_LUGAR),
            "curso": [series["PE"].get(sigue), series["PE"][_antes(sigue, 12)]]}


# --- Memoria entre corridas ----------------------------------------------------------------------------------------------

def _vale(guardado: dict) -> dict:
    if "falla" in guardado:
        raise FuenteCaida(*guardado["falla"])
    return guardado


def _registros(filas: float, guardado: dict) -> None:
    if filas < max(REGISTROS[0], guardado.get("filas", 0) * PARTE_QUE_QUEDA):
        raise FuenteCaida(f"trae menos registros que antes: {_n(filas)}")
    if filas > REGISTROS[1]:
        raise FuenteCaida(f"dice tener {_n(filas)} registros: está fuera de lo creíble")


def _salto(lugar: str, n: float, ahora: float, cerrado: bool) -> str:
    """«menos», «muchas más» o nada: si las muertes de un mes cambiaron más de lo que cambia un registro que se completa."""
    if ahora < n - max(HOLGURA, n * PIERDE):
        return "menos"
    gana = GANA_PAIS if lugar == "PE" else GANA_DEP
    return "muchas más" if cerrado and ahora > n * (1 + gana) + HOLGURA else ""


def _como_antes(nuevo: dict, guardado: dict) -> None:
    """Compara mes por mes con la última lectura buena. El total de registros no basta: la octava parte de las muertes de
    noviembre es el 0,1 % del archivo, y sin ella un 20 % más parecería un 5 %."""
    for lugar, meses in guardado.get("series", {}).items():
        if lugar in SIN_LUGAR:  # una muerte sin lugar puede pasar a su departamento: esta fila sí baja, y el total no
            continue
        for mes in (m for m in meses if m >= min(nuevo["series"]["PE"])):
            salto = _salto(lugar, meses[mes], nuevo["series"].get(lugar, {}).get(mes, 0), mes <= guardado["mes"])
            if salto:
                raise FuenteCaida(f"trae {salto} muertes de {_nombre_mes(mes)} de {mes[:4]} que antes en {ambito(lugar)['nombre']}")


def _pide(ctx: Contexto, guardado: dict) -> dict:
    """Primero el último día y el número de registros, que pesan 2 kB; las series, solo si algo cambió."""
    meta = _datos(ctx, "defunciones-meta", "api/meta")
    corte, filas = _corte(meta, ctx.ahora.astimezone(LIMA).date()), numero(campo(meta, "filas"), "registros")
    nuevo = {"version": VERSION, "pedido": iso(ctx.ahora), "hasta": corte.isoformat(), "filas": filas}
    if (guardado.get("hasta"), guardado.get("filas")) == (nuevo["hasta"], filas):
        return {**{k: v for k, v in guardado.items() if k != "falla"}, **nuevo}
    serie = f"api/serie-mensual?desde={_desde(_cerrado(corte))[:4]}"
    deps, pais = (_datos(ctx, f"defunciones-{c}", serie + mas) for c, mas in
                  (("departamentos", "&serie_por=departamento"), ("pais", "")))
    try:
        _registros(filas, guardado)
        leido = lee(corte, deps, pais)
        _como_antes(leido, guardado)
        return {**nuevo, **leido}
    except FuenteCaida as exc:
        return {**guardado, "version": VERSION, "pedido": nuevo["pedido"], "falla": [str(exc), exc.tecnico]}


def _lectura(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(lo leído, avisos). Si el sitio no responde sigue lo anterior; si respondió y no cuadra, nada."""
    guardado = ctx.estado.get("defunciones", {})
    if guardado.get("version") != VERSION:
        guardado = {}
    if guardado and horas(ctx.ahora, desde_iso(guardado["pedido"])) < CADA_HORAS:
        return _vale(guardado), []
    try:
        ctx.estado["defunciones"] = guardado = _pide(ctx, guardado)
    except FuenteCaida as exc:
        if "hasta" not in guardado or "falla" in guardado:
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
        if motivo:
            return hueco(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), motivo)
        return indicador(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), valor, self.hasta, atrasado=self.atrasado, **mas)

    def cambio(self, codigo: str, cifras: Optional[list[float]]) -> dict:
        id_, nombre = f"defunciones-cambio:{codigo}", f"Muertes por toda causa en {self.par}"
        if not cifras:
            return self.dato(id_, f"{nombre}, {SIN_CAUSA}", "%", codigo, None, "El sitio no trae todos los meses que se comparan")
        n, antes, menor, mayor = cifras
        if min(n, antes) < MIN_MUERTES:
            return self.dato(id_, f"{nombre}, {SIN_CAUSA}", "%", codigo, None, f"Menos de {MIN_MUERTES} muertes en uno de los dos meses: son muy pocas "
                             "para comparar")
        rango = f"de {round(menor)} % a {round(mayor)} % en los 12 meses anteriores"
        return self.dato(id_, f"{nombre} ({_n(n)} contra {_n(antes)}; {rango}), {SIN_CAUSA}", "%", codigo, round(_cambio(n, antes)))

    def suben(self) -> dict:
        """Cuántos departamentos suben más que en cualquiera de sus 12 meses anteriores: lo que ya les pasaba no cuenta. Alguno
        siempre llega a su mayor cambio: se dice cuántos fueron en los meses anteriores, con la misma cuenta."""
        lugares, (menor, mayor, meses) = self.leido["lugares"], self.leido["previos"]
        suben, antes = _subieron(lugares), f"de {menor} a {mayor}" if menor != mayor else str(menor)
        cuales = ": " + ", ".join(f"{ambito(c)['nombre']} ({round(v)} %)" for v, c in suben) if suben else ""
        return self.dato("defunciones-suben:PE", f"Departamentos donde las muertes de {self.mes} subieron más que en cualquiera de sus "
                         f"12 meses anteriores (en los {meses} meses previos fueron {antes}){cuales}, {SIN_CAUSA}",
                         "departamentos", "PE", len(suben), denominador=len(_contados(lugares)))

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
        f"Cuenta de un tercero, no del Minsa. Cada muerte va en el departamento donde ocurrió; en {e.mes}, {leido['sin_lugar']} "
        "no dicen en cuál")
    return Lectura([cambios[0], e.suben(), e.curso(), *cambios[1:]], e.hasta, (len(cambios) - 1, con_dato), detalle, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DEFUNCIONES, muertes)]
