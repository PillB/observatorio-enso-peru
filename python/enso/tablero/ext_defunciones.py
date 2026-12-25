"""Muertes por toda causa, por mes y departamento, para el tablero. La causa no se conoce: no son muertes por lluvias.

El registro es el SINADEF, del Minsa. El Minsa no le responde a un servidor fuera del Perú (HTTP 418 y 403), y a un equipo en el
Perú sí: cada noche el recolector baja el archivo oficial, cuenta sus líneas (``enso.sinadef``) y sube solo los totales a la rama
``data-peru``. De ahí se leen (``docs/tablero/externo.md``).

Cuatro reglas:

* Se compara un mes ya cerrado con el mismo mes del año anterior. Los certificados se registran tarde: el mes en curso y
  los primeros días del siguiente cuentan de menos, y una baja que solo es atraso parecería una mejora.
* Cada cambio va con lo que ese mismo cambio dio en los 12 meses anteriores. Un 33 % es raro en Áncash y ya pasó en Madre de
  Dios, donde mueren unas 100 personas al mes.
* Si un mes trae menos muertes que en la última lectura buena, no se publica nada, tampoco lo leído antes. La lectura buena se
  recuerda aunque haya fallas de por medio: es contra lo que se compara. Si no hay archivo nuevo, sigue lo anterior con su
  fecha y vence solo. Los límites y lo que no atrapan: T53.
* No hay nivel ni color: ningún umbral oficial dice cuántas muertes son demasiadas.
"""

from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from .. import sinadef
from .ext_base import (LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, departamentos, desde_iso,
                       horas, hueco, indicador, iso, numero)
from .ext_defensoria import MESES

#: La rama donde el recolector del Perú deja lo que baja cada noche.
RAMA = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-peru/"
#: El archivo de anoche llega hasta la víspera. Con una noche sin recolectar todavía vale; con dos, ya no es «el corte de ayer».
DEFUNCIONES = Fuente("defunciones", "Minsa, SINADEF", "Certificados de defunción, datos abiertos: muertes por toda causa",
                     "https://www.datosabiertos.gob.pe/dataset/informaci%C3%B3n-de-fallecidos-del-sistema-inform%C3%A1tico-nacional-de-"
                     "defunciones-sinadef-ministerio", "Datos abiertos del Minsa, ODC-BY 1.0 según su copia en Zenodo", "reporte", 3 * 24,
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
#: Lo que un mes puede cambiar entre dos lecturas: perder 10 muertes o el 1 %, lo que sea mayor, y un mes que ya terminó, ganar
#: 10 muertes más el 10 % en el país o el 25 % en un departamento. Más que eso no es un certificado corregido o atrasado: es
#: una carga a medias o repetida.
HOLGURA, PIERDE, GANA_PAIS, GANA_DEP = 10, 0.01, 0.10, 0.25
#: El mes en curso crece cada día. En el país mueren unas 540 personas al día; en el peor mes de la pandemia, unas 1 230.
GANA_POR_DIA = 2_000
#: Sin una lectura anterior solo queda comparar un mes con el que lo antecede. De enero de 2024 a noviembre de 2026 el país
#: cambió de un mes a otro entre −11 % y 13 %.
MES_A_MES = 0.20
#: El certificado con DNI electrónico es obligatorio desde el 1 de mayo de 2024: Lambayeque pasó de 233 muertes registradas en
#: abril a 503 en mayo. Una comparación que use meses de antes mide el registro, no las muertes.
COMPARABLE_DESDE = "2024-05"
#: Sube si cambia lo que se guarda o una regla de cálculo, o si el registro corrige de verdad sus meses hacia abajo o muy hacia
#: arriba: la lectura siguiente parte de cero.
VERSION = 2
#: Muertes sin departamento del Perú: cuentan en el total y no tienen fila.
SIN_LUGAR = ("SIN REGISTRO", "EXTRANJERO")
SIN_CAUSA = "causa del cambio no establecida"
PRIMERA = [("tablero-primera-lectura", "no había una lectura anterior con que comparar: si al archivo le falta o le sobra hasta un "
            "20 % de un mes, esta lectura no lo sabe")]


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

def _json(cuerpo: bytes, que: str) -> dict:
    try:
        datos = json.loads(cuerpo)
    except ValueError as exc:
        raise FuenteCaida(f"{que} no se puede leer") from exc
    return datos if isinstance(datos, dict) else {}


def _copia(ctx: Contexto) -> dict:
    """La entrada de los totales en el índice del recolector: ``file``, ``sha256`` y cuándo se bajó."""
    indice = _json(ctx.pedir("peru-indice", f"{RAMA}index.json"), "el índice del equipo en el Perú")
    suya = next((e for e in campo(indice, "entries") if e.get("url") == sinadef.TOTALES), None)
    if suya is None:
        raise FuenteCaida("el equipo en el Perú todavía no cuenta las muertes: falta actualizar su programa")
    if not suya.get("file"):
        raise FuenteCaida("el equipo en el Perú no pudo traer el archivo del Minsa", str(suya.get("error") or suya.get("status"))[:160])
    return suya


def _totales(ctx: Contexto, copia: dict) -> dict:
    cuerpo = ctx.pedir("defunciones-totales", RAMA + copia["file"])
    if hashlib.sha256(cuerpo).hexdigest() != copia["sha256"]:  # GitHub guarda cada archivo unos minutos: puede ser el de antes
        raise FuenteCaida("los totales y el índice del equipo en el Perú no son de la misma noche")
    datos = _json(cuerpo, "la cuenta de las muertes")
    if datos.get("esquema") != sinadef.ESQUEMA:
        raise FuenteCaida("la cuenta de las muertes cambió de forma", str(datos.get("esquema"))[:40])
    return datos


def _corte(datos: dict, hoy: date) -> date:
    dia = date.fromisoformat(campo(datos, "hasta"))
    if dia > hoy:
        raise FuenteCaida(f"su último día tiene una fecha futura: {dia.isoformat()}")
    return dia


def _codigo(lugar: str) -> str:
    return lugar if lugar in SIN_LUGAR else codigo_dep(lugar)


def _series(datos: dict) -> dict[str, dict[str, int]]:
    """Código → mes → muertes, y el total del país en «PE». Dos nombres del mismo departamento se suman."""
    series: dict[str, dict[str, int]] = {"PE": {}}
    for lugar, meses in campo(datos, "series").items():
        for mes, n in meses.items():
            for donde in (series.setdefault(_codigo(lugar), {}), series["PE"]):
                donde[mes] = donde.get(mes, 0) + n
    return series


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


def lee(corte: date, datos: dict) -> dict:
    """Lo que se guarda entre corridas: el mes cerrado, la comparación de cada lugar y el mes que sigue."""
    series, mes = _series(datos), _cerrado(corte)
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


def _techo(lugar: str, n: float, dias: int) -> float:
    """Lo más que puede tener ahora un mes que antes tenía ``n``. ``dias``: los que se cargaron desde entonces si el mes seguía
    en curso, o 0 si ya había terminado."""
    if not dias:
        return n * (1 + (GANA_PAIS if lugar == "PE" else GANA_DEP)) + HOLGURA
    return n + GANA_POR_DIA * dias


def _salto(n: float, ahora: float, techo: float) -> str:
    """«menos», «muchas más» o nada: si las muertes de un mes cambiaron más de lo que cambia un registro que se completa."""
    return "menos" if ahora < n - max(HOLGURA, n * PIERDE) else "muchas más" if ahora > techo else ""


def _primera(total: dict[str, float], mes: str) -> None:
    """Sin una lectura buena que recordar, cada uno de los dos meses que se comparan se mide contra el mes que lo antecede."""
    for m in (mes, _antes(mes, 12)):
        n, antes = total[m], total[_antes(m, 1)]
        if abs(_cambio(n, antes)) > MES_A_MES * 100:
            raise FuenteCaida(f"{_nombre_mes(m)} de {m[:4]} trae {_n(n)} muertes y el mes anterior {_n(antes)}: puede estar incompleto "
                              "o repetido, y no hay una lectura anterior con que comprobarlo")


def _saltos(antes: dict, ahora: dict, en_curso: str, dias: int):
    """(salto, mes, lugar) de cada mes que ya se conocía y de los que empezaron después. ``en_curso``: el último que se conocía."""
    desde = min(ahora["PE"])
    for lugar in (c for c in antes if c not in SIN_LUGAR):  # una muerte sin lugar puede pasar a su departamento: esa fila sí baja
        meses, suyos = antes[lugar], ahora.get(lugar, {})
        for mes in sorted({m for m in meses if m >= desde} | {m for m in suyos if m > en_curso}):
            n = meses.get(mes, 0)
            yield _salto(n, suyos.get(mes, 0), _techo(lugar, n, dias if mes >= en_curso else 0)), mes, lugar


def _como_antes(nuevo: dict, guardado: dict, corte: date) -> None:
    """Compara mes por mes con la última lectura buena. El total de registros no basta: la octava parte de las muertes de
    noviembre es el 0,1 % del archivo, y sin ella un 20 % más parecería un 5 %."""
    if not guardado.get("series"):
        return _primera(nuevo["series"]["PE"], nuevo["mes"])
    dias = max(1, (corte - date.fromisoformat(guardado["hasta"])).days)
    for salto, mes, lugar in _saltos(guardado["series"], nuevo["series"], guardado["hasta"][:7], dias):
        if salto:
            raise FuenteCaida(f"trae {salto} muertes de {_nombre_mes(mes)} de {mes[:4]} que antes en {ambito(lugar)['nombre']}")


def _comprobado(datos: dict, guardado: dict, hoy: date) -> dict:
    """Lo leído, si cuadra. Un error del lector también es una cuenta que no cuadra, y se recuerda igual."""
    try:
        corte, filas = _corte(datos, hoy), numero(campo(datos, "filas"), "registros")
        _registros(filas, guardado)
        leido = lee(corte, datos)
        _como_antes(leido, guardado, corte)
        return {"hasta": corte.isoformat(), "filas": filas, **leido}
    except (TypeError, ValueError, KeyError, AttributeError) as exc:
        raise FuenteCaida("la cuenta de las muertes trae algo que el tablero no sabe leer", f"{type(exc).__name__}: {str(exc)[:120]}") from exc


def _pide(ctx: Contexto, guardado: dict) -> dict:
    """Primero el índice; los totales, solo si son otros."""
    copia = _copia(ctx)
    nuevo = {"version": VERSION, "pedido": iso(ctx.ahora), "sha256": copia["sha256"]}
    if guardado.get("sha256") == copia["sha256"]:
        return {**guardado, **nuevo}
    datos = _totales(ctx, copia)
    try:
        return {**nuevo, **_comprobado(datos, guardado, ctx.ahora.astimezone(LIMA).date())}
    except FuenteCaida as exc:
        return {**guardado, **nuevo, "falla": [str(exc), exc.tecnico]}


def _lectura(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(lo leído, avisos). Si no hay cuenta nueva sigue la anterior; si la hay y no cuadra, nada."""
    guardado = ctx.estado.get("defunciones", {})
    if guardado.get("version") != VERSION:
        guardado = {}
    if guardado and horas(ctx.ahora, desde_iso(guardado["pedido"])) < CADA_HORAS:
        return _vale(guardado), []
    primera = not guardado.get("series")
    try:
        ctx.estado["defunciones"] = guardado = _pide(ctx, guardado)
    except FuenteCaida as exc:
        if "hasta" not in guardado or "falla" in guardado:
            raise
        return guardado, [("tablero-fuente-caida", f"se sigue con la lectura anterior: {exc}")]
    return _vale(guardado), PRIMERA if primera else []


# --- Indicadores ---------------------------------------------------------------------------------------------------------

def _n(n: float) -> str:
    """Como los escribe la pantalla: 5495 y 16.256."""
    return f"{n:,}".replace(",", ".") if n >= 10_000 else str(n)


def _personas(n: int) -> str:
    """De 1 a 4 personas no se da el número (regla del tablero)."""
    return "menos de 5" if 0 < n < 5 else _n(n)


class _Edicion:
    """Los indicadores de una lectura: todos llevan su último día."""

    def __init__(self, leido: dict, ahora: datetime):
        corte = date.fromisoformat(leido["hasta"])
        self.leido, self.dia, self.mes = leido, corte.day, _nombre_mes(leido["mes"])
        self.hasta = min(datetime.combine(corte, time(23, 59, 59), LIMA).astimezone(UTC), ahora)
        tarde = horas(ahora, self.hasta) > DEFUNCIONES.max_horas
        self.atrasado = f"El archivo solo llega hasta el {corte:%d/%m}" if tarde else None
        self.par = f"{self.mes} frente a {self.mes} de {int(leido['mes'][:4]) - 1}"

    def dato(self, id_: str, nombre: str, unidad: str, codigo: str, valor, motivo: Optional[str] = None, **mas) -> dict:
        if motivo:
            return hueco(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), motivo)
        return indicador(id_, "salud", nombre, unidad, DEFUNCIONES, ambito(codigo), valor, self.hasta, atrasado=self.atrasado, **mas)

    def cambio(self, codigo: str, cifras: Optional[list[float]]) -> dict:
        donde = "" if codigo == "PE" else " ocurridas en el departamento"
        id_, nombre = f"defunciones-cambio:{codigo}", f"Muertes por toda causa{donde} en {self.par}"
        if not cifras:
            return self.dato(id_, f"{nombre}, {SIN_CAUSA}", "%", codigo, None, "El archivo no trae todos los meses que se comparan")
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
                         "personas", "PE", n, None if n else "El archivo todavía no trae ese mes")


def muertes(ctx: Contexto) -> Lectura:
    leido, dichos = _lectura(ctx)
    e = _Edicion(leido, ctx.ahora)
    cambios = [e.cambio(c, cifras) for c, cifras in leido["lugares"].items()]
    con_dato = sum(i["valor"] is not None for i in cambios if i["ambito"]["codigo"] != "PE")
    detalle = (f"{e.atrasado}. " if e.atrasado else "") + (
        "Certificados del archivo oficial, contados por el observatorio. Cada muerte va en el departamento donde ocurrió; en "
        f"{e.mes}, {_personas(leido['sin_lugar'])} no dicen en cuál")
    return Lectura([cambios[0], e.suben(), e.curso(), *cambios[1:]], e.hasta, (len(cambios) - 1, con_dato), detalle, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DEFUNCIONES, muertes)]
