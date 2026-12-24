"""Arma ``enso/tablero/datos/pro_padrones.json``: los totales fijos de la pantalla «Lo que viene».

    python -m tools.build_tablero_padrones --salud cap06.txt --vias vias.xlsx --cuencas silvia.json

``--salud``    texto de ``pdftotext -layout`` del cuadro 6.2 del Compendio Estadístico Perú 2023 del INEI (año 2022).
``--vias``     libro del MTC «Red vial existente y proyectada… por jerarquía, según departamento», hoja «Nacional».
``--cuencas``  capa ``silvia:cuencas_nivel_12_prono1_silvia`` del SENAMHI en GeoJSON **con** geometría (13 MB, una vez).

Se corre a mano cuando el INEI o el MTC publican una edición nueva. Los totales no salen de las filas que manda el
SENAMHI cada día: esas capas solo listan lo afectado, y su número cambia de un día a otro (2369 y 1438 en la misma corrida).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from enso.geo import department_names, key
from enso.geopoly import load

SALIDA = Path(__file__).resolve().parents[1] / "enso" / "tablero" / "datos" / "pro_padrones.json"
URL_SALUD = "https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Compendio2023/cap06/cap06.pdf"
URL_VIAS = "https://www.gob.pe/institucion/mtc/informes-publicaciones/344790-estadistica-infraestructura-de-transportes-infraestructura-vial"
URL_CUENCAS = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&request=GetFeature&typeName=silvia:cuencas_nivel_12_prono1_silvia"
#: El INEI separa Lima en dos filas y el MTC deja un espacio delante del nombre.
ALIAS = {"prov const del callao": "Callao", "lima metropolitana": "Lima", "lima 1": "Lima", "lima 2": "Lima"}


def _codigo(nombre: str, por_nombre: dict[str, str]) -> str | None:
    limpio = key(re.sub(r"\s*\d/$", "", nombre.strip()))
    return por_nombre.get(key(ALIAS.get(limpio.replace(".", ""), limpio)))


def _numeros(texto: str) -> list[int]:
    """Los números de una fila. «22 060» lleva un espacio de miles, así que un trío suelto detrás de 1 o 2 cifras se une."""
    return [int(n.replace(" ", "")) for n in re.findall(r"(?<!\d)\d{1,2} \d{3}(?!\d)|\d+", texto)]


def salud(texto: str) -> dict[str, int]:
    """Hospitales, centros y puestos de salud de 2022 por departamento (sin consultorios ni centros odontológicos)."""
    por_nombre = {key(n): c for c, n in department_names().items()}
    bloque = texto[texto.index("Total de sector"):]
    general, resto = bloque.split("Centros de salud", 1)
    postas = resto.split("Instituto de Salud")[0]
    total: dict[str, int] = {}
    for tabla, columnas in ((general, (9,)), (postas, (4, 9))):
        for linea in tabla.splitlines():
            m = re.match(r"^(\D+?(?:\d/)?)\s{2,}(\d.*)$", linea)
            codigo = _codigo(m.group(1), por_nombre) if m else None
            numeros = _numeros(re.sub(r"\s{3,}", "   ", m.group(2))) if codigo else []
            if codigo:
                total[codigo] = total.get(codigo, 0) + sum(numeros[c] for c in columnas)
    return dict(sorted(total.items()))


def vias(ruta: Path) -> dict[str, float]:
    """Kilómetros existentes de la red vial nacional por departamento (la primera tabla de la hoja)."""
    import openpyxl

    por_nombre = {key(n): c for c, n in department_names().items()}
    filas = openpyxl.load_workbook(ruta, data_only=True)["Nacional"].iter_rows(values_only=True)
    limpias = [[c for c in f if c is not None] for f in filas]
    return dict(sorted((c, round(f[8], 1)) for f in limpias if len(f) > 9 and (c := _codigo(str(f[0]), por_nombre))))


def _centro(geometria: dict) -> tuple[float, float]:
    """El promedio de los vértices del polígono más largo: basta para decir en qué departamento cae una cuenca chica."""
    anillo = max((p[0] for p in geometria["coordinates"]), key=len)
    return sum(x for x, *_ in anillo) / len(anillo), sum(y for _, y, *_ in anillo) / len(anillo)


def cuencas(capa: dict, areas: list) -> dict[str, list[int]]:
    """Departamento → identificadores de cuenca. Lo que cae fuera del país (cuencas de frontera) no se cuenta."""
    fuera: dict[str, list[int]] = {}
    for f in capa["features"]:
        lon, lat = _centro(f["geometry"])
        codigo = next((a.code for a in areas if a.contains(lon, lat)), None)
        if codigo:
            fuera.setdefault(codigo, []).append(int(f["id"].rsplit(".", 1)[1]))
    return {c: sorted(ids) for c, ids in sorted(fuera.items())}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for nombre in ("--salud", "--vias", "--cuencas"):
        ap.add_argument(nombre, type=Path, required=True)
    a = ap.parse_args()
    areas = load(json.loads((SALIDA.parents[2] / "data" / "departamentos.geojson").read_text(encoding="utf-8")))
    doc = {
        "generadoPor": "python -m tools.build_tablero_padrones",
        "salud": {"fuente": "INEI, Compendio Estadístico Perú 2023, cuadro 6.2 (SUSALUD, 2022): hospitales, centros y puestos de salud",
                  "url": URL_SALUD, "total": salud(a.salud.read_text(encoding="utf-8"))},
        "vias": {"fuente": "MTC, red vial nacional existente al 30 de junio de 2026, en km", "url": URL_VIAS, "total": vias(a.vias)},
        "cuencas": {"fuente": "SENAMHI, SILVIA: cuencas de nivel 12 cuyo centro cae en el departamento", "url": URL_CUENCAS,
                    "de": cuencas(json.loads(a.cuencas.read_text(encoding="utf-8")), areas)},
    }
    SALIDA.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print({k: len(doc[k].get("total") or doc[k]["de"]) for k in ("salud", "vias", "cuencas")}, SALIDA.stat().st_size, "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
