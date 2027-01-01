"""Renueva «Alimentos»: pregunta a cada fuente si trae algo nuevo, lee solo lo que cambió y deja los archivos en una carpeta.

    cd python && python -m tools.alimentos_refresca --carpeta /tmp/alimentos

La carpeta es la rama ``data-alimentos`` (``.github/workflows/tablero.yml``); si está vacía, parte de lo publicado en el repositorio. Deja
``estado.json`` siempre, y ``periodos.json``, ``precios.json`` y ``generales.json`` con lo último bueno. Termina con 0 si alguna fuente respondió y con 1 si
ninguna; cada falla sale con su causa y quién actúa. Las reglas: ``enso/tablero/alimentos_refresco.py``.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import html
import json
import os
import re
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

import httpx

from enso.nombre import UA
from enso.tablero import alimentos_bcrp as bcrp
from enso.tablero import alimentos_generales as generales
from enso.tablero import alimentos_mes as del_mes
from enso.tablero import alimentos_periodos as periodos
from enso.tablero import alimentos_refresco as refresco
from enso.tablero import alimentos_siea as siea
from enso.tablero.ext_base import LIMA

from . import alimentos_generales, alimentos_periodos

PUBLICADO = Path(__file__).resolve().parents[2] / "public/assets/tablero/alimentos"
#: Kilos por persona al año de cada básico, por departamento, y en qué parte de los hogares del país se come. Cambia una vez al año.
CONSUMO = Path(del_mes.__file__).parent / "datos/consumo_alimentos.json"


# --- Las preguntas cortas -----------------------------------------------------------------------------------------------------

def marca_siea(cliente: httpx.Client) -> str:
    """La hora en que el MIDAGRI renovó su tablero. Son 109 kB comprimidos, contra 20 segundos de la lectura entera."""
    r = cliente.get(f"{siea.API}{siea.RECURSO}/modelsAndExploration", params={"preferReadOnlySession": "true"}, headers={"X-PowerBI-ResourceKey": siea.RECURSO})
    return refresco.revisa_respuesta(r).json()["models"][0]["LastRefreshTime"]


def marca_senamhi(cliente: httpx.Client) -> str:
    """Mes y filas de cada capa: una fila en vez de todas."""
    return ", ".join(f"{capa}:{_de_capa(cliente, capa)}" for capa in generales.CULTIVOS)


def _de_capa(cliente: httpx.Client, capa: str) -> str:
    url, tipo = f"https://idesep.senamhi.gob.pe/geoserver/g_11_{capa}/ows", f"g_11_{capa}:11_{capa}_001_03_001_531_0000_00_00"
    pide = {"service": "WFS", "request": "GetFeature", "typeName": tipo}
    una = refresco.revisa_respuesta(cliente.get(url, params={**pide, "version": "1.0.0", "propertyName": "fecha", "outputFormat": "csv", "maxFeatures": "1"}))
    cuantas = refresco.revisa_respuesta(cliente.get(url, params={**pide, "version": "1.1.0", "resultType": "hits"}))
    n = re.search(r'numberOfFeatures="(\d+)"', cuantas.text)
    if not n:
        raise refresco.Falla("forma", f"la capa {capa} no dice cuántas filas tiene")
    return f"{generales.mes_de(una.text)}/{n[1]}"


# --- Las fuentes --------------------------------------------------------------------------------------------------------------

def _filas_siea(cliente: httpx.Client, hoy: date) -> dict[str, list[list]]:
    """Las 176 000 filas. De una sola bajada salen ``periodos.json`` y ``precios.json``: hablan de los mismos días."""
    return {t: list(alimentos_periodos.todo(cliente, t, hoy)) for t in (siea.CIUDADES, siea.PRECIOS_LIMA, siea.INGRESO_LIMA)}


def _siea(filas: dict[str, list[list]], hoy: date) -> dict:
    return periodos.documento(filas[siea.CIUDADES], filas[siea.PRECIOS_LIMA], filas[siea.INGRESO_LIMA], hoy)


def _de_donde(cliente: httpx.Client, t: periodos.Tramo) -> list[list]:
    pide = siea.consulta_origen(t.desde, t.hasta + timedelta(days=1))
    return siea.origenes(alimentos_periodos.pregunta(cliente, pide))


def _mes(cliente: httpx.Client, filas: dict[str, list[list]], hoy: date) -> dict:
    """El cuadro del último mes. Los cultivos y los enlaces salen de lo publicado en el repositorio, que se cambia con una PR."""
    ciudades, ingreso = filas[siea.CIUDADES], filas[siea.INGRESO_LIMA]
    corte = del_mes.corte(periodos.precios(ciudades)[0], ingreso, hoy)
    return del_mes.documento(ciudades, ingreso, tuple(_de_donde(cliente, t) for t in corte.lima), corte, _publicado("precios.json"), _publicado(CONSUMO), hoy)


def _hasta_mes(d: dict) -> str:
    return next(f["datosHasta"] for f in d["fuentes"] if f["id"] == "precio")


def _no_baja_siea(d: dict) -> dict:
    """Una respuesta a medias trae el mismo día al por mayor y le faltan ciudades, o los últimos días de una de las tablas."""
    return {"precios en las ciudades hasta": d["datosHasta"], "lo que llega a Lima hasta": d["limaHasta"], "departamentos con precio": len(d["hasta"])}


def _bcrp(cliente: httpx.Client, hoy: date) -> dict:
    return bcrp.lee(refresco.revisa_respuesta(cliente.get(bcrp.direccion(hoy.year))).json())


def _hasta_bcrp(d: dict) -> str:
    return max(m.fin for m in generales.series(d)["PN39445PM"]).isoformat()


def _senamhi(cliente: httpx.Client) -> dict:
    return generales.cosechas({n: alimentos_generales.capa(cliente, n) for n in generales.CULTIVOS})


def _copiada(ident: str) -> dict:
    """La edición cuya cifra está en el código, y hasta qué día habla."""
    _nombre, url, copiada, _patron = generales.EDICIONES[ident]
    return {"edicion": copiada, "hasta": next(x["hasta"] for x in generales.DE_DOCUMENTO if x["url"] == url)}


def _de_edicion(cliente: httpx.Client, ident: str) -> refresco.Fuente:
    nombre, url, copiada, patron = generales.EDICIONES[ident]

    def marca() -> str:
        ultima = generales.edicion(html.unescape(refresco.revisa_respuesta(cliente.get(url)).text), patron)
        if ultima > copiada:
            raise refresco.Falla("edicion", f"está la N° {ultima} y la copiada es la N° {copiada}")
        return f"N° {ultima}"

    return refresco.Fuente(ident, nombre, "cuando sale un documento", marca, lambda: _copiada(ident), lambda d: d["hasta"], lambda d: 1)


def fuentes(cliente: httpx.Client, hoy: date) -> list[refresco.Fuente]:
    def serie() -> str:  # la respuesta entera pesa 5 kB: la pregunta corta es la misma lectura, y la marca, su huella: también ve una corrección vieja
        guarda["bcrp"] = _bcrp(cliente, hoy)
        return hashlib.sha256(json.dumps(guarda["bcrp"], sort_keys=True).encode()).hexdigest()[:16]

    guarda: dict[str, dict] = {}
    marca = functools.cache(lambda: marca_siea(cliente))  # una falla no se guarda: cada quien la vuelve a pedir y la cuenta
    filas = functools.cache(lambda: _filas_siea(cliente, hoy))
    return [
        refresco.Fuente("siea", "MIDAGRI, SIEA", "una vez al día; cada ciudad, tres por semana", lambda: f"{marca()}, cuenta {periodos.CUENTA}", lambda: _siea(filas(), hoy),
                        lambda d: d["mayorHasta"], lambda d: len(d["periodos"]["semanas4"]["alimentos"]), _no_baja_siea),
        refresco.Fuente("mes", "MIDAGRI, SIEA: último mes", "una vez al día", marca, lambda: _mes(cliente, filas(), hoy), _hasta_mes, lambda d: len(d["alimentos"])),
        refresco.Fuente("bcrp", "BCRP e INEI", "una vez al mes", serie, lambda: guarda["bcrp"], _hasta_bcrp, lambda d: sum(map(len, d["series"].values()))),
        refresco.Fuente("senamhi", "SENAMHI, riesgo de cultivos", "una vez al mes", lambda: marca_senamhi(cliente), lambda: _senamhi(cliente),
                        lambda d: max(x["hasta"] for x in d["indicadores"]), lambda d: sum(map(len, d["riesgo"].values()))),
        *(_de_edicion(cliente, i) for i in generales.EDICIONES),
    ]


# --- La carpeta ---------------------------------------------------------------------------------------------------------------

def _json(ruta: Path) -> Optional[dict]:
    """None si no está o no se entiende: una copia rota se vuelve a leer de la fuente y no detiene la corrida."""
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _publicado(archivo: str | Path) -> dict:
    return json.loads((PUBLICADO / archivo).read_text(encoding="utf-8"))


def guardado(carpeta: Path) -> dict[str, dict]:
    """Lo último bueno de cada fuente; lo que falta en la carpeta sale de lo publicado en el repositorio."""
    publicado = _publicado("generales.json")
    campo = {"indicadores": [x for x in publicado["indicadores"] if x["id"].startswith("riesgo-")], "riesgo": publicado["riesgo"]}
    parte: dict[str, Callable[[], dict]] = {
        "siea": lambda: _json(carpeta / "periodos.json") or _publicado("periodos.json"),
        "mes": lambda: _json(carpeta / "precios.json") or _publicado("precios.json"),
        "bcrp": lambda: _json(carpeta / "bcrp.json") or json.loads(generales.LEIDO.read_text(encoding="utf-8")),
        "senamhi": lambda: _json(carpeta / "cultivos.json") or campo}
    return {**{k: f() for k, f in parte.items()}, **{i: _copiada(i) for i in generales.EDICIONES}}


def _escribe(ruta: Path, doc: dict) -> None:
    ruta.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def deja(carpeta: Path, r: refresco.Ronda, hoy: date) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    unido, previo = generales.une(r.datos["bcrp"], r.datos["senamhi"], hoy), _json(carpeta / "generales.json")
    if refresco.sin_fecha(unido) != refresco.sin_fecha(previo):
        _escribe(carpeta / "generales.json", unido)
    for ident, archivo in (("siea", "periodos.json"), ("mes", "precios.json"), ("bcrp", "bcrp.json"), ("senamhi", "cultivos.json")):
        if ident in r.nuevos or not (carpeta / archivo).exists():
            _escribe(carpeta / archivo, r.datos[ident])
    _escribe(carpeta / "estado.json", r.estado)


def cuenta(r: refresco.Ronda) -> None:
    aviso = "::warning title=Alimentos::" if os.environ.get("GITHUB_ACTIONS") else "AVISO: "
    for x in r.estado["fuentes"]:
        como = "nuevo" if x["id"] in r.nuevos else "sin cambios"
        print(f"{x['nombre']}: {como}, al {x['hasta']}" if not x["falla"] else f"{aviso}{x['nombre']}: {x['falla']['que']}, desde {x['falla']['desde']} ({x['falla']['causa']}: {x['falla']['detalle']}). {x['falla']['quien']}. Sigue lo del {x['hasta'] or 's/d'}")


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("--carpeta", type=Path, required=True)
    carpeta, ahora = pieza.parse_args(argv).carpeta, datetime.now(UTC)
    hoy = ahora.astimezone(LIMA).date()
    with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=True) as cliente:
        r = refresco.todas(fuentes(cliente, hoy), _json(carpeta / "estado.json"), guardado(carpeta), ahora)
    deja(carpeta, r, hoy)
    cuenta(r)
    return int(all(x["falla"] and x["falla"]["causa"] != "edicion" for x in r.estado["fuentes"]))


if __name__ == "__main__":
    sys.exit(main())
