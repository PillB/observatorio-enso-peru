"""Cuántos cortes de agua, cortes de luz, cierres de vía y daños por huaico **distintos** hubo cada día, para sumarlos desde el 1 de noviembre.

Las cifras de estas filas son una foto: cuántos hay ahora. Sumar las fotos de cada día contaría varias veces un corte que dura tres.
Aquí cada uno se cuenta una vez, el día en que empezó, desde las tablas que los flujos del equipo guardan en ramas de solo datos. Va en
la fila del país que ya existe, sin agregar otra::

    "acumula": {"nuevos": {"desde": "2026-12-01", "dias": 1, "valores": [50, 52, …]}}

* **Desde cuándo.** ``desde`` es el primer día con datos, y nunca antes del 1 de noviembre. Si es posterior, el total es parcial y la pantalla dice desde qué día.
* **Hasta el último día completo de su tabla**, y nunca hoy, que está a medias. Una tabla que dejó de actualizarse no dice que después no hubo ninguno: sus
  días que faltan no son ceros. ``atraso`` es cuántos días le faltan para llegar a ayer, y la pantalla dice entonces hasta qué día cuenta.
* **Agua.** Cada código de la SUNASS es un corte: si la empresa lo partió en dos códigos, son dos (cerca del 3 %). Uno anunciado que no empezó
  no cuenta. La tabla empieza el 1 de diciembre; noviembre y el año pasado salen de ``series-referencia.json``, contados igual, de la misma fuente.
  Es un mínimo: hay empresas que dejan de registrar.
* **Luz.** Los registros repetidos y los que la fuente retiró no cuentan. Una falla del sistema nacional deja un registro por empresa y por zona: el 26 de
  diciembre fueron 65 entre las 00:04 y las 00:06. Cuentan todos, porque así los da la fuente, y ``juntos`` dice qué día y cuántos, para que el cambio se mida sin ellos.
* **Vías.** Un tramo cuenta el primer día en que un reporte lo da por interrumpido. El primer reporte es del 20 de diciembre: ese día entran
  también los que ya estaban cerrados.
* **Huaicos.** Tramos con un huaico, por la fecha del hecho. Es un mínimo: lo que se reparó antes del 20 de diciembre no está en la tabla. Un tramo cerrado
  por un huaico está en las dos cuentas, y por eso no se suman entre sí.
* **Por departamento.** ``deptos`` trae la misma cuenta en cada departamento, para el mapa y la lista del periodo. Sale solo de la tabla: la referencia de noviembre
  es un total del país, y por eso ``deptos`` puede empezar después que ``desde``. Un corte de luz que toca dos departamentos cuenta en los dos.
"""

from __future__ import annotations

import csv
import io
from bisect import bisect_right
from collections import Counter
from datetime import date, datetime, timedelta
from typing import Callable, Iterable, NamedTuple

from . import ext_luz, ext_mtc_tabla, ext_sunass_detalle
from .ext_base import LIMA, Contexto, FuenteCaida, codigo_dep, departamentos
from .ext_serie import referencia

INICIO = date(2026, 11, 1)
HISTORICO = ext_mtc_tabla.CSV.replace("vias_mtc.csv", "vias_mtc_historico.csv")
UN_ANIO = timedelta(days=364)
#: Lo anterior a las tablas y el año pasado, contado igual (``series-referencia.json``).
REFERENCIA = {"agua-cortes:PE/nuevos": "agua-cortes-nuevos:PE"}


#: Registros de luz que empiezan en estos minutos, y desde cuántos se tratan como un solo hecho del sistema.
MINUTOS_JUNTOS, SON_JUNTOS = timedelta(minutes=10), 20


class Cuenta(NamedTuple):
    """El día en que empezó cada hecho, el último día que la tabla llegó a ver, que puede estar a medias, los hechos anotados muchas veces y, de cada
    hecho, sus departamentos. Sin ``donde`` no se sabe el de ninguno."""

    dias: list[date]
    ultimo: date
    juntos: dict[date, int] = {}
    donde: list[Iterable[str]] = []


def _filas(cuerpo: bytes, columnas: set[str], que: str) -> list[dict]:
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    if faltan := columnas - set(lector.fieldnames or []):
        raise FuenteCaida(f"la tabla de {que} ya no trae {sorted(faltan)[:3]}")
    filas = list(lector)
    if not filas or any(None in f or None in f.values() for f in filas):
        raise FuenteCaida(f"la tabla de {que} llegó vacía o cortada")
    return filas


def _hora(texto: str) -> datetime:
    try:
        return datetime.fromisoformat(texto)
    except ValueError as exc:
        raise FuenteCaida(f"una hora de la tabla no se lee: {texto[:30]!r}") from exc


def agua(cuerpo: bytes, hoy: date) -> Cuenta:
    """El día en que empezó cada corte de agua. Un corte es un código de la fuente, sin los que su empresa volvió a anotar. Hasta dónde llega la tabla lo dicen los cortes imprevistos: hay unos
    treinta al día, y los programados se anotan con semanas de anticipación."""
    filas = _filas(cuerpo, {"codigo", "inicio", "tipo", *ext_sunass_detalle.IGUALES, "estado_registro"}, "cortes de agua")
    vistos = [d for f in filas if f["tipo"] == "imprevista" and (d := _hora(f["inicio"]).date()) <= hoy]
    if not vistos:
        raise FuenteCaida("la tabla de cortes de agua no trae ninguno imprevisto y no se sabe hasta qué día llega")
    unicos = ext_sunass_detalle.sin_repetidos({f["codigo"]: f for f in filas})
    return Cuenta([_hora(f["inicio"]).date() for f in unicos.values()], max(vistos), donde=[(f["ubigeo"][:2],) for f in unicos.values()])


def _juntos(inicios: list[datetime]) -> dict[date, int]:
    """{día: cuántos} de los que empezaron casi a la vez: los que caen en alguna ventana de diez minutos con veinte o más, cada uno en su día. Contar desde el
    primero del grupo partía la falla en dos si un corte suelto empezaba justo antes. Los programados no entran: que veinte empiecen a las 6 de la mañana es
    costumbre, y no una falla."""
    orden, suyos = sorted(inicios), set()
    for k, t in enumerate(orden):
        fin = bisect_right(orden, t + MINUTOS_JUNTOS)
        if fin - k >= SON_JUNTOS:
            suyos.update(range(k, fin))
    return Counter(orden[k].astimezone(LIMA).date() for k in sorted(suyos))


def luz(cuerpo: bytes, _hoy: date) -> Cuenta:
    cortes, registrado = ext_luz.tabla(cuerpo)
    inicios = [c["inicio"] for c in cortes]
    return Cuenta([t.astimezone(LIMA).date() for t in inicios], registrado.astimezone(LIMA).date(), _juntos([c["inicio"] for c in cortes if c["motivo"] != "Programado"]),
                  [c["zonas"] for c in cortes])


def _primer_cierre(cuerpo: bytes) -> tuple[dict[str, date], date]:
    """(tramo → el primer reporte que lo da por interrumpido, el último reporte)."""
    primero: dict[str, date] = {}
    filas = [(_hora(f["reporte"][:10]).date(), f) for f in _filas(cuerpo, {"reporte", "codigo", "estado"}, "reportes de vías")]
    for dia, f in filas:
        if f["estado"] == "interrumpido":
            primero[f["codigo"]] = min(dia, primero.get(f["codigo"], dia))
    return primero, max(dia for dia, _ in filas)


def vias(cuerpo: bytes, _hoy: date) -> Cuenta:
    primero, ultimo = _primer_cierre(cuerpo)
    return Cuenta(list(primero.values()), ultimo)


def _del_depto(f: dict) -> tuple[str, ...]:
    """El código del departamento de una fila de vías, o nada si no lo dice o no se reconoce: el tramo cuenta igual en el país."""
    try:
        return (codigo_dep(f["departamento"]),) if f.get("departamento") else ()
    except FuenteCaida:
        return ()


def _donde_las_vias(historico: bytes, tabla: bytes) -> list[Iterable[str]]:
    """El departamento de cada tramo: el histórico solo trae su código, y la tabla dice dónde está. Uno que no figura en ella no se ubica."""
    suyos = {f["codigo"]: _del_depto(f) for f in _filas(tabla, {"codigo", "departamento"}, "vías")}
    return [suyos.get(codigo, ()) for codigo in _primer_cierre(historico)[0]]


_HUAICO = "huaico"


def huaicos(cuerpo: bytes, _hoy: date) -> Cuenta:
    filas = _filas(cuerpo, {"codigo", "evento", "fecha_evento", "ocurrencia", "ultimo_reporte"}, "vías")
    suyas = {f["codigo"]: f for f in filas if f["fecha_evento"] and _HUAICO in ext_mtc_tabla.con_huaicos(f["evento"], f["ocurrencia"]).lower()}
    return Cuenta([_hora(f["fecha_evento"]).date() for f in suyas.values()], max(_hora(f["ultimo_reporte"][:10]).date() for f in filas),
                  donde=[_del_depto(f) for f in suyas.values()])


#: Fila del país → (nombre de la cuenta, clave, dirección, lector).
CUENTAS: tuple[tuple[str, str, str, str, Callable], ...] = (
    ("agua-cortes:PE", "nuevos", ext_sunass_detalle.CLAVE, ext_sunass_detalle.CSV, agua),
    ("luz-cortes:PE", "nuevos", "cortes-luz-copia.csv", ext_luz.CSV, luz),
    ("vias:PE", "nuevos", "vias-mtc-historico.csv", HISTORICO, vias),
    ("vias:PE", "huaicos", ext_mtc_tabla.CLAVE, ext_mtc_tabla.CSV, huaicos),
)


def _antes(cual: str, van: dict[date, int]) -> dict[date, int]:
    """Lo de la referencia, solo en los días anteriores al primero de la tabla."""
    antes = {date.fromisoformat(d): n for d, n in referencia().get(REFERENCIA.get(cual, ""), {}).items()}
    return {d: n for d, n in antes.items() if INICIO <= d and (not van or d < min(van))}


def _hace_un_anio(cual: str, dias: list[date]) -> dict:
    antes = referencia().get(REFERENCIA.get(cual, ""), {})
    hace = [antes.get((d - UN_ANIO).isoformat()) for d in dias]
    return {"haceUnAno": hace} if any(n is not None for n in hace) else {}


def _ubicados(cuenta: Cuenta) -> list[tuple[date, str]]:
    """(día, departamento) de cada hecho. Uno con un código que no existe no se ubica: con él, el sitio rechazaría el documento entero."""
    valen = set(departamentos())
    return [(d, dep) for d, deps in zip(cuenta.dias, cuenta.donde) for dep in deps if dep in valen]


def _por_depto(cuenta: Cuenta, fin: date) -> dict:
    """``{"deptos": {"desde", "son": {código: [los de cada día]}}}``, o nada si no se sabe dónde fue ninguno."""
    suyos = [(d, dep) for d, dep in _ubicados(cuenta) if INICIO <= d < fin]
    if not suyos:
        return {}
    van, desde = Counter(suyos), min(d for d, _ in suyos)
    son = [desde + timedelta(n) for n in range((fin - desde).days)]
    return {"deptos": {"desde": desde.isoformat(), "son": {dep: [van[d, dep] for d in son] for dep in sorted({dep for _, dep in suyos})}}}


def por_dia(cual: str, cuenta: Cuenta, hoy: date) -> dict | None:
    """Los de cada día, del primero con datos desde noviembre hasta el último completo. Un día sin ninguno, entre medio, es un cero."""
    fin = min(hoy, cuenta.ultimo)
    van = Counter(d for d in cuenta.dias if INICIO <= d < fin)
    van.update(_antes(cual, van))
    if not van:
        return None
    desde = min(van)
    son = [desde + timedelta(n) for n in range((fin - desde).days)]
    juntos = [{"dia": d.isoformat(), "cuantos": n} for d, n in cuenta.juntos.items() if desde <= d < fin]
    return {"desde": desde.isoformat(), "dias": 1, "valores": [van[d] for d in son], **_hace_un_anio(cual, son), **({"juntos": juntos} if juntos else {}),
            **_por_depto(cuenta, fin)}


def _cuenta(ctx: Contexto, cual: tuple[str, str], clave: str, url: str, lee_: Callable, hoy: date) -> Cuenta:
    """La cuenta de una tabla. La de las vías saca de otra tabla el departamento; si esa no llega, queda el total del país, sin repartir."""
    cuerpo = ctx.pedir(clave, url)
    cuenta = lee_(cuerpo, hoy)
    if cual != ("vias:PE", "nuevos"):
        return cuenta
    try:
        return cuenta._replace(donde=_donde_las_vias(cuerpo, ctx.pedir(ext_mtc_tabla.CLAVE, ext_mtc_tabla.CSV)))
    except FuenteCaida:
        return cuenta


def lee(ctx: Contexto) -> list[str]:
    """Actualiza las cuentas en la memoria. Si una tabla no llega, queda la anterior, que termina en su propio día. Devuelve lo que falló.
    Va antes que los demás lectores: son cuatro archivos chicos, y al final de una corrida larga ya no quedaba tiempo para pedirlos."""
    memoria, fallas = ctx.estado.setdefault("acumulado", {}), []
    hoy = ctx.ahora.astimezone(LIMA).date()
    for id_, que, clave, url, cuenta in CUENTAS:
        try:
            memoria[f"{id_}/{que}"] = por_dia(f"{id_}/{que}", _cuenta(ctx, (id_, que), clave, url, cuenta, hoy), hoy)
        except FuenteCaida as exc:
            fallas.append(f"{id_} ({que}): {exc}")
    return fallas


def _con_atraso(serie: dict, hoy: date) -> dict:
    """Se calcula al publicar: una cuenta que quedó en la memoria envejece aunque su tabla no llegue."""
    falta = (hoy - date.fromisoformat(serie["desde"])).days - len(serie["valores"])
    return {**serie, **({"atraso": falta} if falta > 0 else {})}


def agrega(estado: dict, indicadores: list[dict], hoy: date) -> None:
    """Pone ``acumula`` en las filas del país que tienen una cuenta."""
    por_id = {i["id"]: i for i in indicadores}
    for cual, serie in estado.get("acumulado", {}).items():
        id_, _, que = cual.partition("/")
        if serie and id_ in por_id:
            por_id[id_].setdefault("acumula", {})[que] = _con_atraso(serie, hoy)
