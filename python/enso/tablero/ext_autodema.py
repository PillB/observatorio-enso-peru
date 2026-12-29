"""Embalses de Arequipa, leídos de quien los opera: la AUTODEMA (Proyecto Especial Majes Siguas).

Su tablero público (SIMHEI) publica cada día el volumen útil de ocho represas de las cuencas Chili y Colca. El SENAMHI copia
esas mismas represas a su capa, a veces con semanas de atraso: el 28 de diciembre de 2026 su último dato de El Frayle era del
12 de noviembre y la AUTODEMA tenía el de ese día. De cada represa sale una sola fila, con el dato más nuevo de los dos.

* ``lectura`` viene en metros cúbicos aunque la unidad diga «Hm3»; ``lectura_max``, el volumen útil total, sí está en Hm3.
* El porcentaje se calcula aquí. En las mismas fechas difiere hasta 2,4 puntos del que publica el SENAMHI (El Frayle), que
  divide entre otro total: por eso la fila dice de quién es.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from .ext_base import (LIMA, Contexto, Fuente, FuenteCaida, Lectura, _json, campo, dia_lima, enviar, fila_a_fila, horas,
                       indicador, no_futura, numero)

PAGINA = "https://simhei.autodema.gob.pe/#/public/chili-1"
API = "https://simhei-api.autodema.gob.pe/reporte/lectura"
#: El mismo plazo que ``ext_senamhi.EMBALSES``: es el mismo indicador.
AUTODEMA = Fuente("autodema-embalses", "AUTODEMA", "Volumen de las represas de Arequipa (SIMHEI)", PAGINA,
                  "Información pública (Ley N° 27806)", "observado", 7 * 24, "agua")
#: Clave del pedido → número de la cuenca en su sistema.
CUENCAS = {"autodema-chili.json": 1, "autodema-colca.json": 2}
DIAS = 8
VOLUMEN, REPRESA = 2, 1
#: Represa en su sistema → (código en la capa del SENAMHI, nombre). Una represa nueva no se adivina: se avisa.
REPRESAS = {4: ("S_REP002", "Represa El Pañe (Cusco)"), 12: ("S_BAM001", "Bamputañe (Puno)"),
            5: ("S_DIQ001", "Dique Los Españoles (Arequipa)"), 6: ("S_PIL001", "Pillones (Arequipa)"),
            13: ("S_CHA001", "Chalhuanca (Arequipa)"), 7: ("S_EL-001", "El Frayle (Arequipa)"),
            8: ("S_AGU001", "Aguada Blanca (Arequipa)"), 1: ("S_REP001", "Represa Condoroma (Arequipa)")}
#: Ninguna de las ocho baja de aquí sin estar vacía: un número menor vendría en Hm3, y saldría como 0 %.
M3_MINIMO = 1000


def _pide(cuenca: int) -> Callable:
    def dialogo(fetcher, url: str) -> bytes:
        hoy = datetime.now(LIMA).date()
        filtro = {"fechadesde": (hoy - timedelta(days=DIAS)).isoformat(), "fechahasta": hoy.isoformat(), "cuenca": cuenca}
        r = enviar(fetcher, url, json={"filtro": filtro})
        if r.status_code != 200:
            raise FuenteCaida(f"no respondió (HTTP {r.status_code})")
        return r.content
    return dialogo


DIALOGOS = {clave: _pide(n) for clave, n in CUENCAS.items()}


def _listas(cuerpo: bytes, clave: str) -> tuple[list[dict], list[dict]]:
    reporte = _json(cuerpo, clave).get("reporte")
    listas = [reporte.get(k) for k in ("cabecera", "detalles")] if isinstance(reporte, dict) else [None]
    if not all(isinstance(x, list) and x and all(isinstance(f, dict) for f in x) for x in listas):
        raise FuenteCaida("su reporte llegó vacío o cambió de forma")
    return listas[0], listas[1]


def _lleno(represa: dict, lectura: dict) -> float:
    m3, total = numero(campo(lectura, "lectura"), "volumen útil"), numero(campo(represa, "lectura_max"), "volumen total")
    if 0 < m3 < M3_MINIMO:
        raise FuenteCaida("el volumen llegó en otra unidad")
    if total <= 0 or not 0 <= m3 / 1e6 / total <= 1.3:
        raise FuenteCaida("el volumen no cabe en la represa")
    return round(m3 / 1e4 / total, 2)


def _represa(p: dict, detalles: list[dict], ahora: datetime) -> dict:
    """La última lectura de volumen de una represa."""
    suyas = [d for d in detalles if (d.get("estructura"), d.get("medida")) == (p["codigo"], VOLUMEN) and d.get("lectura") is not None]
    if p["codigo"] not in REPRESAS:
        raise FuenteCaida("trae una represa que no conocemos")
    if not suyas:
        raise FuenteCaida("no trae el volumen de una represa")
    ultima = max(suyas, key=lambda d: str(campo(d, "fecha")))
    codigo, nombre = REPRESAS[p["codigo"]]
    return {"codigo": codigo, "nombre": nombre, "lleno": _lleno(p, ultima), "dia": no_futura(dia_lima(ultima["fecha"]), ahora)}


def _lee(ctx: Contexto) -> tuple[list[dict], list]:
    leidas, malas = [], []
    for clave in CUENCAS:
        cabecera, detalles = _listas(ctx.pedir(clave, API), clave)
        represas = [c for c in cabecera if campo(c, "tipoestructura") == REPRESA]
        bien, mal = fila_a_fila(represas, lambda p, d=detalles: _represa(p, d, ctx.ahora), "represas")
        leidas, malas = leidas + bien, malas + mal
    if not leidas:
        raise FuenteCaida("su reporte no trae ninguna represa")
    return leidas, malas


def leidas(ctx: Contexto) -> tuple[list[dict], list]:
    """(represas, las que no se leyeron). Se pide una vez por corrida, también si falla."""
    if "autodema" not in ctx.capas:
        try:
            ctx.capas["autodema"] = _lee(ctx)
        except FuenteCaida as exc:
            ctx.capas["autodema"] = exc
    if isinstance(ctx.capas["autodema"], FuenteCaida):
        raise ctx.capas["autodema"]
    return ctx.capas["autodema"]


def dias(ctx: Contexto) -> dict[str, datetime]:
    """Código del SENAMHI → día del dato de la AUTODEMA. Vacío si no se pudo leer: queda entonces la fila del SENAMHI."""
    try:
        return {r["codigo"]: r["dia"] for r in leidas(ctx)[0]}
    except FuenteCaida:
        return {}


def _fila(r: dict, ahora: datetime) -> dict:
    tarde = f"La AUTODEMA no actualiza esta represa desde el {r['dia'].astimezone(LIMA):%d/%m}" if horas(ahora, r["dia"]) > AUTODEMA.max_horas else None
    donde = {"nivel": "punto", "codigo": r["codigo"], "nombre": r["nombre"]}
    return indicador(f"embalse:{r['codigo']}", "agua", "Llenado del embalse", "%", AUTODEMA, donde, r["lleno"], r["dia"], atrasado=tarde)


def lector(del_senamhi: Callable[[Contexto], dict[str, datetime]]) -> Callable[[Contexto], Lectura]:
    """``del_senamhi``: código → día de su dato. Si la AUTODEMA no responde no deja huecos: esas represas siguen con la fila
    del SENAMHI, y su ficha dice la falla. Si tampoco responde el SENAMHI, sí los deja."""
    def embalses(ctx: Contexto) -> Lectura:
        otros = del_senamhi(ctx)
        try:
            suyas, malas = leidas(ctx)
        except FuenteCaida as exc:
            if not otros:
                raise
            return Lectura([], None, detalle=str(exc), avisos=[("tablero-fuente-caida", f"represas de Arequipa: {exc}")], leida=False)
        filas = [_fila(r, ctx.ahora) for r in suyas if r["codigo"] not in otros or r["dia"] >= otros[r["codigo"]]]
        dicho = [("tablero-fila-ilegible", f"represas de Arequipa: {len(malas)} sin leer; la primera: {malas[0][1]}")] if malas else []
        return Lectura(filas, max(r["dia"] for r in suyas), (len(suyas) + len(malas), len(suyas)), avisos=dicho)
    return embalses
