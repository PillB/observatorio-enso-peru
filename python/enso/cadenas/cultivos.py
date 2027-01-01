"""Escribe el clima semanal por provincia, junto y por alimento, para «Cómo se conecta».

    python -m enso.cadenas.cultivos lluvia CARPETA SALIDA
    python -m enso.cadenas.cultivos temperatura CARPETA SALIDA
    python -m enso.cadenas.cultivos siembras CARPETA SALIDA
    python -m enso.cadenas.cultivos limites CARPETA SALIDA

``CARPETA`` trae lo ya bajado: ``hectareas.csv`` (alimento, ubigeo, hectáreas), ``imerg.npz`` (lat, lon, dias, valores) y ``temperatura.npz``
(las ``Fuentes`` de ``cultivos_temperatura``, para maxima y minima). Para ``siembras``, los Excel del MIDAGRI en
``boletines/AAAA-MM.xlsx`` y ``anuarios/AAAA.xls``, y ``siea-origen.csv.gz``, lo que cada departamento manda a Lima. Para ``limites``, lo que dejan los otros tres:
``clima-temperatura-{estimada,pisco}[-alimento].csv.gz`` y ``cultivos-siembras.csv.gz``. Qué es cada fuente y sus trampas: docs/tablero/cadenas/cultivos.md.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

import numpy as np

from enso.cadenas import cultivos_boletin as midagri
from enso.cadenas import cultivos_limites as lim
from enso.cadenas import cultivos_siembras as siem
from enso.cadenas import cultivos_temperatura as temp
from enso.cadenas.cultivos_rejilla import DIA, Distrito, celda, escribe, por_provincia, por_semana

LUGARES = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"
ALIMENTOS = ("papa", "tomate", "cebolla", "zanahoria", "limon")
#: Hasta aquí llega el IMERG definitivo, que sale unos tres meses y medio después. Desde aquí es el rápido, que sale a los dos días.
DEFINITIVO, TARDA_DEFINITIVO, TARDA_RAPIDO = np.datetime64("2026-09-14"), 107 * DIA, 2 * DIA
#: La temperatura estimada aprende del PISCOt que salió este día: antes nadie pudo conocerla.
PISCOT, ULTIMO_PISCOT, TARDA_ESTIMADA = np.datetime64("2026-12-11"), 2025, 3 * DIA
#: Lo sembrado hace más de ocho meses ya se cosechó.
MESES_ATRAS = 8
Filas = Iterator[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]]


class Campo(NamedTuple):
    distritos: list[Distrito]
    hectareas: dict[str, dict[str, float]]
    """alimento → ubigeo → hectáreas de 2012."""

    def juntas(self) -> dict[str, float]:
        suma: dict[str, float] = {}
        for por_distrito in self.hectareas.values():
            for u, ha in por_distrito.items():
                suma[u] = suma.get(u, 0.0) + ha
        return suma


def campo(carpeta: Path, lugares: Path = LUGARES) -> Campo:
    distritos = [Distrito(d["ubigeo"], d["lat"], d["lon"]) for d in json.loads(lugares.read_text("utf-8"))["districts"] if d.get("lat")]
    ha: dict[str, dict[str, float]] = {a: {} for a in ALIMENTOS}
    with open(carpeta / "hectareas.csv", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            ha[fila["alimento"]][fila["ubigeo"]] = float(fila["hectareas"])
    return Campo(distritos, ha)


def publicado_lluvia(semanas: np.ndarray) -> np.ndarray:
    domingo = semanas + 6 * DIA
    return np.where(domingo <= DEFINITIVO, domingo + TARDA_DEFINITIVO, domingo + TARDA_RAPIDO)


def publicado_temperatura(semanas: np.ndarray) -> np.ndarray:
    return np.maximum(PISCOT, semanas + 6 * DIA + TARDA_ESTIMADA)


def reparte(serie: str, semanas: np.ndarray, x: np.ndarray, c: Campo, publicado: np.ndarray, alimentos: tuple[str, ...] = ()) -> Filas:
    """Sin ``alimentos``, los cinco juntos y todas las provincias. Con ellos, una serie por alimento, solo donde se siembra."""
    grupos = [(f"{serie}-{a}", c.hectareas[a]) for a in alimentos] or [(serie, c.juntas())]
    for nombre, ha in grupos:
        for provincia, valores in por_provincia(x, c.distritos, ha, iguales=not alimentos).items():
            yield nombre, provincia, semanas, valores, publicado


def lluvia_por_distrito(carpeta: Path, c: Campo) -> tuple[np.ndarray, np.ndarray]:
    r = np.load(carpeta / "imerg.npz")
    vale = np.isfinite(r["valores"][-400:]).mean(axis=0) > 0.5
    celdas = [celda(r["lat"], r["lon"], vale, d) for d in c.distritos]
    if sin := [d.ubigeo for d, k in zip(c.distritos, celdas) if k is None]:
        raise ValueError(f"distritos sin celda con dato: {', '.join(sin[:10])}")
    i, j = np.array(celdas).T
    return por_semana(r["dias"], r["valores"][:, i, j].astype("float64"), media=False)


def lluvia(carpeta: Path, salida: Path) -> dict[str, int]:
    c = campo(carpeta)
    semanas, x = lluvia_por_distrito(carpeta, c)
    publicado = publicado_lluvia(semanas)
    return {nombre: escribe(salida / nombre, reparte("lluvia.total.imerg", semanas, x, c, publicado, alimentos))
            for nombre, alimentos in (("clima-lluvia-imerg.csv.gz", ()), ("clima-lluvia-imerg-alimento.csv.gz", ALIMENTOS))}


def temperatura(carpeta: Path, salida: Path) -> dict[str, int]:
    c, n = campo(carpeta), {}
    with np.load(carpeta / "temperatura.npz") as r:
        semanas = r["semanas"]
        t = {v: temp.todos_los_anios(temp.Fuentes(semanas, *(r[f"{v}_{k}"] for k in temp.Fuentes._fields[1:])), ULTIMO_PISCOT) for v in ("maxima", "minima")}
    t["media"], publicado = (t["maxima"] + t["minima"]) / 2, publicado_temperatura(semanas)
    for nombre, alimentos in (("clima-temperatura-estimada.csv.gz", ()), ("clima-temperatura-estimada-alimento.csv.gz", ALIMENTOS)):
        filas = (f for v, x in t.items() for f in reparte(f"temperatura.{v}.estimada", semanas, x, c, publicado, alimentos))
        n[nombre] = escribe(salida / nombre, filas)
    return n


def _cifras(primera: dict[siem.Clave, siem.Cifra], ultima: dict[siem.Clave, siem.Cifra], variables: tuple[str, ...]) -> Iterator[tuple]:
    """Una fila por cifra, en el formato común. ``-cierre`` es la última que se conoce."""
    for sufijo, cifras in (("", primera), ("-cierre", ultima)):
        for (variable, alimento, lugar, mes), c in sorted(cifras.items()):
            if variable in variables:
                yield f"{variable}{sufijo}.{alimento}", lugar, f"{mes}-01", f"{c.valor:g}", c.publicado


def _tabla(salida: Path, nombre: str, cabecera: str, filas: Iterable[tuple]) -> int:
    abre = gzip.open if nombre.endswith(".gz") else open
    n = 0
    with abre(salida / nombre, "wt", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cabecera.split(","))
        for n, fila in enumerate(filas, 1):
            w.writerow(fila)
    return n


def _toneladas(ruta: Path) -> dict[tuple[str, str, str], float]:
    """{(alimento, departamento, mes): toneladas que llegaron a Lima}. El último mes cuenta solo si llega al día 28."""
    sale: dict[tuple[str, str, str], float] = defaultdict(float)
    hasta = ""
    with gzip.open(ruta, "rt", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            alimento = r["serie"].removeprefix("origen.")
            hasta = max(hasta, r["fecha"])
            if len(r["lugar"]) == 2 and "." not in alimento:
                sale[alimento, r["lugar"], r["fecha"][:7]] += float(r["valor"])
    return {k: v for k, v in sale.items() if k[2] < hasta[:7] or hasta[8:] >= "28"}


def siembras(carpeta: Path, salida: Path) -> dict[str, int]:
    acumulados = [a for f in sorted((carpeta / "boletines").glob("*.xlsx")) for a in midagri.boletin(f.stem, midagri.hojas(f))]
    anuarios = {k: v for f in sorted((carpeta / "anuarios").glob("*.xls*")) for k, v in midagri.anuario(int(f.stem), midagri.hojas(f)).items()}
    mensual = siem.por_mes(acumulados)
    primera, ultima = siem.departamento(mensual[0]), siem.departamento(siem.cierre(mensual[1], anuarios))
    dudas, hasta = siem.con_lo_que_llego(siem.en_duda(primera, ultima), _toneladas(carpeta / "siea-origen.csv.gz")), max(a.edicion for a in acumulados)
    campana = f"{midagri.ciclo('siembra', hasta)[0]}-08"
    filas = [c for desde in (campana, siem.siguiente(hasta, -5)) for c in siem.compara(primera, dudas, desde, hasta)]
    contrato = "serie,lugar,fecha,valor,publicado"
    return {n: _tabla(salida, n, cabecera, que) for n, cabecera, que in (
        ("cultivos-siembras.csv.gz", contrato, _cifras(primera, ultima, ("siembra",))),
        ("cultivos-cosechas.csv.gz", contrato, _cifras(primera, ultima, ("cosecha", "produccion"))),
        ("cultivos-siembras-dudosas.csv", ",".join(siem.Duda._fields), dudas),
        ("cultivos-siembras-campana.csv", ",".join(siem.Comparacion._fields) + ",cambio_pct", ((*c, round(c.cambio, 1)) for c in filas)))}


def _filas(carpeta: Path, *nombres: str) -> Iterator[dict[str, str]]:
    for nombre in nombres:
        with gzip.open(carpeta / nombre, "rt", encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f)


def _cuatro(filas: Iterable[dict[str, str]]) -> Iterator[tuple[str, str, str, float]]:
    return ((x["serie"], x["lugar"], x["fecha"], float(x["valor"])) for x in filas)


def limites(carpeta: Path, salida: Path) -> dict[str, int]:
    rs = lim.reglas()
    estimada = list(_filas(carpeta, "clima-temperatura-estimada.csv.gz", "clima-temperatura-estimada-alimento.csv.gz"))
    hoy, salio = lim.semanal(_cuatro(estimada)), {x["fecha"]: x["publicado"] for x in estimada}
    historia = lim.semanal(_cuatro(_filas(carpeta, "clima-temperatura-pisco.csv.gz", "clima-temperatura-pisco-alimento.csv.gz")))
    siembra = lim.calendario(_cuatro(_filas(carpeta, "cultivos-siembras.csv.gz")))
    desde = siem.siguiente(max(salio)[:7], -MESES_ATRAS)
    return {n: _tabla(salida, n, cabecera, que) for n, cabecera, que in (
        ("cultivos-limites-ahora.csv", ",".join(lim.Ahora._fields), lim.ahora(hoy, historia, siembra, rs)),
        ("cultivos-limites-cosecha.csv", ",".join(lim.Cosecha._fields), lim.cosechas(hoy, historia, siembra, rs, desde)),
        ("cultivos-distancia.csv.gz", "serie,lugar,fecha,valor,publicado", ((*f, salio[f[2]]) for f in lim.distancia(hoy, rs))))}


def main(argv: list[str]) -> int:
    que = {"lluvia": lluvia, "temperatura": temperatura, "siembras": siembras, "limites": limites}.get(argv[0] if argv else "")
    if que is None or len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    for nombre, filas in que(Path(argv[1]), Path(argv[2])).items():
        print(f"{nombre}: {filas} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
