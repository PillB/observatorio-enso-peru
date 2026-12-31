"""Saca de los archivos grandes la historia que usan los umbrales propuestos y que la página de umbrales no trae: los daños por
semana de lluvias y de huaicos, y lo que publica cada mes la Defensoría. Escribe ``historia.json``, que ``calcula.mjs`` lee.

Uso: ``python historia.py`` desde cualquier carpeta. Las cifras de la Defensoría se copiaron de los cuadros mensuales de sus reportes 251, 262 y 270."""

from __future__ import annotations

import collections
import csv
import datetime as dt
import io
import json
import zipfile
from pathlib import Path

AQUI = Path(__file__).parent
CATALOGO = AQUI.parents[2] / "public/assets/historico/eventos.zip"
PELIGROS = {
    "lluvias": {"Lluvias intensas", "Inundacion", "Inundacion pluvial", "Inundacion fluvial", "Desborde de rio", "Tormenta electrica"},
    "huaicos": {"Huayco/Alud", "Deslizamiento"},
}
DANOS = {"fallecidos": "Fallecidos", "desaparecidos": "Desaparecidos", "heridos": "Heridos", "afectados": "Afectados", "damnificados": "Damnificados", "viviendas-destruidas": "ViviendasDestruidas"}
MESES_DE_LLUVIA = {11, 12, 1, 2, 3, 4}
DESDE, HASTA = dt.date(2016, 1, 3), dt.date(2026, 10, 25)  # el catálogo llega hasta octubre de 2026
MENSUAL = {
    "conflictos": {"2024-01": [214, 206, 209, 208, 209, 212, 209, 206, 206, 209, 194, 196, 197, 191, 193, 197, 195, 195, 199, 195, 199, 197, 204, 204, 193, 192, 193, 190, 195, 197, 191, 188]},
    "conflictos-activos": {"2024-01": [169, 164, 166, 168, 166, 164, 159, 157, 161, 163, 154, 148, 146, 144, 144, 143, 145, 145, 150, 148, 160, 166, 168, 164, 164, 165, 161, 159, 153, 151, 150, 138]},
    "protestas-mes": {"2024-01": [219, 202, 213, 218, 312, 268, 287, 224, 150, 181, 236, 166, 202, 183, 224, 256, 242, 248, 267, 250, 230, 257, 277, 243, 205, 158, 222, 202, 192, 211, 159, 187]},
}


def semana_de(dia: dt.date) -> dt.date:
    """El domingo con que empieza su semana epidemiológica."""
    return dia - dt.timedelta((dia.weekday() + 1) % 7)


def grupo_de(fila: dict[str, str]) -> str | None:
    """Si el evento cuenta con las lluvias, con los huaicos o con ninguno. Sin el día exacto no se sabe su semana."""
    if fila["ImpactoEnTotales"] == "no" or fila["PrecisionFecha"] not in ("dia", "día", ""):
        return None
    return next((g for g, tipos in PELIGROS.items() if fila["DangerType"] in tipos), None)


def por_semana(filas) -> dict[str, collections.Counter]:
    """{«fallecidos-lluvias»: {domingo: total}}."""
    suma: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    for fila in filas:
        grupo = grupo_de(fila)
        if grupo and fila["Date"][:10] >= DESDE.isoformat():
            semana = semana_de(dt.date.fromisoformat(fila["Date"][:10]))
            for dano, columna in DANOS.items():
                suma[f"{dano}-{grupo}"][semana] += float(fila[columna] or 0)
    return suma


def semanas_de_lluvia() -> list[dt.date]:
    todas = [DESDE + dt.timedelta(7 * k) for k in range((HASTA - DESDE).days // 7 + 1)]
    return [s for s in todas if s.month in MESES_DE_LLUVIA]


def meses(inicio: str, valores: list[int]) -> list[list]:
    a, m = map(int, inicio.split("-"))
    return [[f"{a + (m - 1 + k) // 12}-{(m - 1 + k) % 12 + 1:02d}-01", v] for k, v in enumerate(valores)]


def main() -> None:
    with zipfile.ZipFile(CATALOGO) as z, z.open("eventos.csv") as f:
        suma = por_semana(csv.DictReader(io.TextIOWrapper(f, "utf-8-sig")))
    semanas = semanas_de_lluvia()
    series = {k: [[s.isoformat(), round(v[s])] for s in semanas] for k, v in sorted(suma.items())}
    series |= {k: meses(*next(iter(v.items()))) for k, v in MENSUAL.items()}
    (AQUI / "historia.json").write_text(json.dumps(series, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
