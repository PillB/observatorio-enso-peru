"""La sala diaria del CDC Perú (MINSA), de dengue y de leptospirosis: casos, hospitalizados y muertes por departamento y semana.

Se actualiza de lunes a viernes con corte de las 08:00, y responde en un segundo. Es la misma sala que ``den_sala`` lee por distrito;
aquí bastan sus tres tablas nacionales. Va por delante de la sala semanal de dengue y del PDF de leptospirosis, que quedan de
respaldo. Solo trae el año en curso: las primeras semanas de enero no puede dar la semana anterior.

``lee`` entrega lo recibido, recortado, que es también lo que se archiva para las pruebas::

    {"corte": "2026-12-28", "tablas": {"casos": {"titulo": …, "datos": {"Departamento": […], "1": […], …, "Total": […]}}, …},
     "detalle": {"Relacionados a dengue": […], "Total de fallecidos": […]}}

Una tabla omite las semanas sin ningún caso y los departamentos sin ninguno en el año: son ceros, y la columna «Total» de cada
fila lo comprueba.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, time
from typing import Callable, NamedTuple

from . import den_sala, ext_cdc
from .ext_base import LIMA, UTC, Contexto, FuenteCaida, codigo_dep, departamentos

ENFERMEDADES = ("dengue", "leptospirosis")
#: Qué cuenta → (la tabla y su título en la página, cómo empieza ese título).
SALIDAS = {"casos": ("tab-tbl_casos_sem", "tab-tit_casos_sem", "Casos"), "hospital": ("tab-tbl_hosp_sem", "tab-tit_hosp_sem", "Hospitalizados"),
           "muertes": ("tab-tbl_def_sem", "tab-tit_def_sem", "Defunciones")}
#: La tabla por dirección de salud. Su columna de confirmados se llama igual en las dos enfermedades.
DETALLE, CONFIRMADAS, FALLECIDOS = "tab-tbl_dep", "Relacionados a dengue", "Total de fallecidos"
#: Hora de Lima del corte que dice la página.
HORA_CORTE = time(8)
TOPE_S, ESPERA_S = 60, 45
#: Las que puede tener un año.
SEMANAS = 53


class Diaria(NamedTuple):
    corte: date
    #: Qué cuenta → código de departamento → valores de la semana 1 a la última. Todos los departamentos, con ceros.
    tablas: dict[str, dict[str, list[int]]]
    #: Muertes confirmadas en el país. Las demás se investigan (dengue) o son probables (leptospirosis).
    confirmadas: int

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


def lector(enfermedad: str, sesion: Callable[..., ext_cdc.Sesion] = ext_cdc.Sesion) -> Callable:
    def lee(fetcher, url: str) -> bytes:
        m = den_sala._CORTE.search(fetcher.get([pagina(enfermedad)], archive=False).text)
        if not m:
            raise FuenteCaida("su página ya no dice el corte diario")
        s = sesion(fetcher, pagina=den_sala.APLICACION, tope_s=TOPE_S)
        s.manda("init", _inicio(enfermedad))
        v = s.espera({DETALLE} | {x for tabla, titulo, _ in SALIDAS.values() for x in (tabla, titulo)}, ESPERA_S)
        tablas = {k: {"titulo": v[titulo], "datos": den_sala._datos(v[tabla])} for k, (tabla, titulo, _) in SALIDAS.items()}
        detalle = {k: den_sala._datos(v[DETALLE]).get(k) for k in (CONFIRMADAS, FALLECIDOS)}
        return json.dumps({"corte": f"{m[3]}-{m[2]}-{m[1]}", "tablas": tablas, "detalle": detalle}, ensure_ascii=False, separators=(",", ":")).encode()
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


def _titulo_de(que: str, titulo: str, enfermedad: str, anio: int) -> bool:
    return bool(re.match(rf"{SALIDAS[que][2]} de {enfermedad} según semana epidemiológica - Perú, {anio}\b", str(titulo), re.I))


def convierte(crudo: bytes, enfermedad: str) -> Diaria:
    d = json.loads(crudo)
    corte, tablas = date.fromisoformat(d["corte"]), d["tablas"]
    for que in SALIDAS:
        if not _titulo_de(que, tablas[que]["titulo"], enfermedad, corte.year):
            raise FuenteCaida(f"la tabla de {que} no es la de {enfermedad} de {corte.year}: {str(tablas[que]['titulo'])[:80]!r}")
    semanas = den_sala._ultima(tablas["casos"]["datos"], SEMANAS)  # aquí todas tienen que venir seguidas
    leidas = {que: _tabla(tablas[que], semanas) for que in SALIDAS}
    confirmadas, muertes = sum(d["detalle"][CONFIRMADAS]), sum(d["detalle"][FALLECIDOS])
    if muertes != sum(map(sum, leidas["muertes"].values())) or not 0 <= confirmadas <= muertes:
        raise FuenteCaida("las muertes por dirección de salud no suman las de las semanas")
    return Diaria(corte, leidas, confirmadas)


def lee(ctx: Contexto, enfermedad: str) -> tuple[Diaria, list[tuple[str, str]]]:
    """(lectura, avisos). Si hoy no responde o no se entiende, vale la última, con su fecha: vence sola."""
    clave = f"cdc-diaria-{enfermedad}"
    try:
        crudo = ctx.pedir(clave, pagina(enfermedad))
        leida = convierte(crudo, enfermedad)
        if leida.corte > ctx.ahora.astimezone(LIMA).date():
            raise FuenteCaida("dice un corte que todavía no llega")
    except (FuenteCaida, LookupError, TypeError, ValueError) as exc:
        guardada = ctx.estado.get(clave)
        if not guardada:
            raise exc if isinstance(exc, FuenteCaida) else FuenteCaida("su sala diaria cambió de forma") from exc
        return Diaria(date.fromisoformat(guardada["corte"]), guardada["tablas"], guardada["confirmadas"]), [
            ("tablero-fuente-caida", f"se sigue con el corte del {guardada['corte']}: {exc}")]
    ctx.estado[clave] = {"corte": leida.corte.isoformat(), "tablas": leida.tablas, "confirmadas": leida.confirmadas}
    return leida, []
