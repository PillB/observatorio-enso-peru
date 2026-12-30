"""Las alertas viales de la SUTRAN, según la última entrega del equipo: vías interrumpidas y restringidas, con su hora de corte.

El Tablero no le pide nada a la SUTRAN: su página rechaza a los programas. Alguien del equipo baja la lista en su computadora y deja
dos archivos en la rama de solo datos ``data-vias-sutran``: la tabla y su corte, que dice cómo se leyó y cuántas alertas trae. Aquí
solo se leen esos dos, y si no cuadran entre sí no sale ninguna alerta.

No se suman a los tramos del MTC: las dos listas pueden traer el mismo cierre con otro kilómetro. Por eso van sin valor ni nivel.
"""

from __future__ import annotations

import csv
import io
import json
import re
from datetime import date, datetime
from typing import Callable, Optional

from ..geo import key
from .ext_base import (LIMA, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, departamentos, desde_iso, distritos, horas, indicador,
                       no_futura, provincias)

RAMA = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-sutran/"
TABLA, CLAVE = RAMA + "vias_sutran.csv", "vias-sutran.csv"
CORTE, CLAVE_CORTE = RAMA + "vias_sutran_corte.json", "vias-sutran-corte.json"
PAGINA = "https://alertasviales.sutran.gob.pe/"
#: Pasado un día la entrega sale como atrasada; pasados tres, sus alertas ya no se listan.
HORAS_AL_DIA, HORAS_LISTA = 24, 72
SUTRAN = Fuente("sutran-alertas", "SUTRAN, alertas viales", "Alertas de vías interrumpidas y restringidas", PAGINA,
                "Información pública del Estado peruano (Ley N° 27806)", "reporte", HORAS_AL_DIA, "transporte")
ESQUEMA = "vias-sutran/1"
FAMILIA = "via-sutran"
SIN_ENTREGAS = "Sin entregas todavía: el equipo no ha dejado ninguna lista de la SUTRAN"
#: Cómo se leyó la página, dicho a quien mira. Un método que no está aquí detiene la entrega: no se publica sin decir de dónde salió.
METODOS = {"playwright-navegador-visible": "Un programa del equipo la leyó de la página de la SUTRAN, que rechaza a los programas",
           "manual-json": "Una persona la bajó de la página de la SUTRAN"}
MOTIVOS = {"fenomenos_naturales": "fenómeno natural", "infraestructura": "estado de la vía", "humano": "hecho humano", "accidentes": "accidente"}
SUBMOTIVOS = {"climatologico": "evento climatológico", "aumento_de_caudal_volumen_de": "aumento de caudal", "movimientos_en_masa": "movimiento en masa",
              "fenomeno_del_nino": "Fenómeno El Niño", "mejoramiento_de_la": "mejoramiento de la vía", "deterioro_de_la": "deterioro de la vía",
              "rehabilitacion_de_la_via": "rehabilitación de la vía", "mantenimiento_programado": "mantenimiento programado", "protestas": "protestas",
              "reclamos": "reclamos", "siniestro_vial": "siniestro vial", "vehiculo_averiado": "vehículo averiado"}
_FORMAS = {"codigo": r"SIGEA-\d{6}-\d{2,3}", "estado": r"interrumpido|restringido", "ruta": r"(?:[A-Z]{2}-[0-9A-Z]{1,6})?",
           "km": r"(?:km \d{1,4}(?:\+\d{3})?(?: a \d{1,4}(?:\+\d{3})?)?)?", "fecha_evento": r"(?:\d{4}-\d\d-\d\d)?", "vigente_hasta": r"(?:\d{4}-\d\d-\d\d)?",
           "submotivo": "(?:(?:" + "|".join(MOTIVOS) + r")\.(?:" + "|".join([*SUBMOTIVOS, "otros"]) + "))?", "lat": r"-\d{1,2}(?:\.\d+)?", "lng": r"-\d{2}(?:\.\d+)?",
           "ultima_accion": r"(?:\d{4}-\d\d-\d\dT[\d:.]+Z)?", "enlace": re.escape(PAGINA) + r"alerta/[A-Za-z0-9-]+"}
#: Los nombres del lugar, con cuántas cifras del ubigeo les tocan.
_NOMBRES = {"departamento": 2, "provincia": 4, "distrito": 6}
#: Todas las de la entrega, aunque aquí no se usen: la rama es pública y ninguna puede traer un texto libre.
_COLUMNAS = {*_FORMAS, *_NOMBRES, "motivo", "ubigeo"}


_CUENTAS = ("total", "visibles", "interrumpidas", "restringidas", "normales", "sin_distrito")
_CLAVES = {"esquema", "id_extraccion", "corte", "metodo", *_CUENTAS}
_HORAS = {"corte": r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)", "id_extraccion": r"\d{4}-\d\d-\d\dT\d\d-\d\d-\d\dZ"}


def _sin_texto_libre(c: dict) -> None:
    if set(c) - _CLAVES or not all(re.fullmatch(forma, str(c.get(k))) for k, forma in _HORAS.items()):  # como en la tabla: la rama es pública
        raise FuenteCaida("el corte de la entrega tiene otra forma", "sobra una clave, o «corte» o «id_extraccion» no son una hora: revisar que no sea texto libre y retirarla de la rama")


def _corte(cuerpo: bytes) -> dict:
    try:
        c = json.loads(cuerpo)
    except ValueError as exc:
        raise FuenteCaida("el corte de la entrega no es JSON") from exc
    if not isinstance(c, dict) or c.get("esquema") != ESQUEMA:
        raise FuenteCaida("el corte de la entrega tiene otra forma")
    _sin_texto_libre(c)
    if c.get("metodo") not in METODOS:
        raise FuenteCaida("la entrega no dice cómo se leyó la página")
    if not all(type(c.get(k)) is int and c[k] >= 0 for k in _CUENTAS):
        raise FuenteCaida("el corte de la entrega no dice cuántas alertas trae")
    if not c["visibles"] or c["visibles"] != c["interrumpidas"] + c["restringidas"] + c["normales"]:  # una página que no cargó muestra 0, 0 y 0
        raise FuenteCaida("la entrega de la SUTRAN llegó sin alertas o sus cuentas no suman: no quiere decir que no haya vías afectadas")
    return c


def _fecha(texto: str) -> str:
    try:
        return texto and date.fromisoformat(texto).isoformat()
    except ValueError as exc:
        raise FuenteCaida("una alerta trae una fecha que no existe") from exc


def _alerta(f: dict) -> dict:
    """Una fila con otra forma puede traer un texto libre, con nombres o teléfonos: no pasa a la pantalla."""
    mal = next((k for k, forma in _FORMAS.items() if not re.fullmatch(forma, f[k])), None)
    if mal or f["motivo"] not in MOTIVOS:
        raise FuenteCaida(f"una alerta trae «{mal or 'motivo'}» con otra forma")
    if f["ubigeo"] not in {*distritos(), *provincias(), *departamentos()}:
        raise FuenteCaida("una alerta trae un lugar que no existe")
    if any(key(f[k]) != key(ambito(f["ubigeo"][:n])["nombre"] if len(f["ubigeo"]) >= n else "") for k, n in _NOMBRES.items()):
        raise FuenteCaida("una alerta nombra un lugar que no es el de su código")
    return {**f, "fecha_evento": _fecha(f["fecha_evento"]), "vigente_hasta": _fecha(f["vigente_hasta"]),
            "causa": SUBMOTIVOS.get(f["submotivo"].rpartition(".")[2], MOTIVOS[f["motivo"]])}


def _tabla(cuerpo: bytes) -> list[dict]:
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    filas = list(lector)
    faltan = _COLUMNAS - set(lector.fieldnames or [])
    if faltan:
        raise FuenteCaida(f"la tabla de la SUTRAN ya no trae {sorted(faltan)[:3]}")
    if set(lector.fieldnames or []) - _COLUMNAS or any(None in f for f in filas):  # en pantalla no se dice qué hay de más: la rama es pública
        raise FuenteCaida("la tabla de la SUTRAN trae otra forma", "sobra una columna o una celda: revisar que no sea texto libre y retirarla de la rama")
    return [_alerta({k: (f[k] or "").strip() for k in _COLUMNAS}) for f in filas]


def lee(tabla: bytes, corte: bytes) -> tuple[dict, list[dict]]:
    """(corte, alertas). Los dos archivos van en un mismo envío: si no cuentan lo mismo, uno es de otra entrega."""
    c, filas = _corte(corte), _tabla(tabla)
    cuenta = [sum(f["estado"] == e for f in filas) for e in ("interrumpido", "restringido")]
    if cuenta != [c["interrumpidas"], c["restringidas"]] or len({f["codigo"] for f in filas}) != len(filas):
        raise FuenteCaida("la entrega de la SUTRAN quedó a medias: la tabla y su corte no cuentan lo mismo")
    return c, filas


def _donde(codigo: str) -> dict:
    """«Ocoña (Arequipa)», como en los tramos del MTC."""
    lugar = ambito(codigo)
    return lugar if len(codigo) == 2 else lugar | {"nombre": f"{lugar['nombre']} ({ambito(codigo[:2])['nombre']})"}


def _fila(f: dict, hasta: datetime, tarde: Optional[str]) -> dict:
    """Cuatro líneas: el estado, la vía con su kilómetro, la causa y desde cuándo. Así las lee ``sutran.js``."""
    via = f"{f['ruta'] or 'vía sin código'}, {f['km'] or 'sin kilómetro'}"
    return indicador(f"{FAMILIA}:{f['codigo']}", "transporte", f"{f['estado']}\n{via}\n{f['causa']}\n{f['fecha_evento'] or 'sin fecha'}", "alerta", SUTRAN,
                     _donde(f["ubigeo"]), None, hasta, enlace=f["enlace"], atrasado=tarde)


def _pide(ctx: Contexto) -> Optional[tuple[bytes, bytes]]:
    """Los dos archivos, o ``None`` antes de la primera entrega: la rama todavía no existe, y eso no es una falla."""
    try:
        corte = ctx.pedir(CLAVE_CORTE, CORTE)
    except FuenteCaida as exc:
        if "HTTP 404" in f"{exc} {exc.tecnico}" and not ctx.estado.get(SUTRAN.id):
            return None
        raise
    return ctx.pedir(CLAVE, TABLA), corte


def _termino(f: dict, corte: datetime, ahora: datetime) -> bool:
    """Si su plazo terminó después del corte. Uno que ya había pasado no la quita: la SUTRAN la seguía mostrando."""
    dia = [t.astimezone(LIMA).date().isoformat() for t in (corte, ahora)]
    return bool(f["vigente_hasta"]) and dia[0] <= f["vigente_hasta"] < dia[1]


def _omitidas(n: int) -> str:
    if not n:
        return ""
    return "1 alerta cuyo plazo terminó después del corte ya no se lista" if n == 1 else f"{n} alertas cuyo plazo terminó después del corte ya no se listan"


def alertas(ctx: Contexto) -> Lectura:
    cuerpos = _pide(ctx)
    if cuerpos is None:
        return Lectura([], None, None, SIN_ENTREGAS, leida=False)
    c, filas = lee(*cuerpos)
    hasta = no_futura(desde_iso(c.get("corte")), ctx.ahora)
    ctx.estado[SUTRAN.id] = {"corte": c["corte"]}
    edad, dicho = horas(ctx.ahora, hasta), f"{hasta.astimezone(LIMA):%d/%m a las %H:%M}"
    if edad > HORAS_LISTA:
        raise ListaAtrasada(hasta, f"La última entrega del equipo es del {dicho}")
    tarde = f"La última entrega del equipo es del {dicho}" if edad > HORAS_AL_DIA else None
    vigentes = [f for f in filas if not _termino(f, hasta, ctx.ahora)]
    return Lectura([_fila(f, hasta, tarde) for f in vigentes], hasta, None, ". ".join(x for x in (tarde, METODOS[c["metodo"]], _omitidas(len(filas) - len(vigentes))) if x))


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(SUTRAN, alertas)]
