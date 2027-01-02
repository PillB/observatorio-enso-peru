"""Escribe el clima semanal por provincia, junto y por alimento, para «Cómo se conecta».

    python -m enso.cadenas.cultivos aprende CARPETA SALIDA      # cuando el SENAMHI publique otro PISCOt
    python -m enso.cadenas.cultivos limites CARPETA SALIDA
    python -m enso.cadenas.cultivos lluvia CARPETA SALIDA
    python -m enso.cadenas.cultivos temperatura CARPETA SALIDA
    python -m enso.cadenas.cultivos siembras CARPETA SALIDA

``CARPETA`` trae lo ya bajado: ``hectareas.csv`` (alimento, ubigeo, hectáreas), ``imerg.npz`` (lo deja ``cultivos_rapida``) y ``temperatura.npz``
(lo deja ``cultivos_piscot``). Para ``siembras``, los Excel del MIDAGRI en
``boletines/AAAA-MM.xlsx`` y ``anuarios/AAAA.xls``, y ``siea-origen.csv.gz``, lo que cada departamento manda a Lima. Para ``aprende``, todo lo anterior menos los Excel, y lo ya
entregado: ``clima-lluvia-imerg``, ``clima-temperatura-estimada`` y ``clima-temperatura-pisco`` (cada uno también ``-alimento``), ``cultivos-siembras.csv.gz`` y
``clima-provincias-servibles.csv``, y ``siea-origen.csv.gz``. Para ``limites``, los dos de temperatura, ``clima-usual.csv`` y ``cultivos-calendario.csv``. Lo de cada tres horas no pasa por aquí:
es ``cultivos_diario``. Qué es cada fuente y sus trampas: docs/tablero/cadenas/cultivos.md.
"""

from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable, Iterator, NamedTuple

import numpy as np

from enso.cadenas import cultivos_abasto as abasto
from enso.cadenas import cultivos_boletin as midagri
from enso.cadenas import cultivos_cosecha as cosecha
from enso.cadenas import cultivos_diario as diario
from enso.cadenas import cultivos_frescas as fres
from enso.cadenas import cultivos_limites as lim
from enso.cadenas import cultivos_pantalla as pantalla
from enso.cadenas import cultivos_receta as receta
from enso.cadenas import cultivos_siembras as siem
from enso.cadenas import cultivos_temperatura as temp
from enso.cadenas.cultivos_rejilla import DIA, Distrito, celda, escribe, por_provincia, por_semana

LUGARES = Path(__file__).resolve().parents[1] / "data" / "ubigeo.json"
ALIMENTOS = ("papa", "tomate", "cebolla", "zanahoria", "limon")
#: De estos, una provincia que siembra abajo y arriba tiene además la temperatura de su valle solo. Qué distritos son valle: ``VALLES``.
DE_VALLE, VALLES = ("papa-valle",), Path(__file__).resolve().parents[1] / "data" / "cadenas" / "cultivos-valles.csv"
#: Todo el IMERG es de la versión rápida (``cultivos_rapida``), que sale a los dos días.
TARDA_LLUVIA = 2 * DIA
TARDA_ESTIMADA = 3 * DIA
#: La temperatura de un alimento sale en las provincias con estas hectáreas de él o más en 2012. La lluvia, en todas las que tienen alguna.
MINIMO_HA = 50.0
CONTRATO, LLUVIA = "serie,lugar,fecha,valor,publicado", "lluvia.total.imerg"
#: Dónde la lluvia del satélite sirve para estimar, juzgado mirando solo la lluvia.
SERVIBLES = "clima-provincias-servibles.csv"
#: Desde cuándo guarda historia la ronda (``ronda.INICIO``).
DESDE = "2018-12-31"
Filas = Iterator[tuple[str, str, np.ndarray, np.ndarray, np.ndarray]]


class Campo(NamedTuple):
    distritos: list[Distrito]
    hectareas: dict[str, dict[str, float]]
    """alimento → ubigeo → hectáreas de 2012."""
    valles: frozenset[str] = frozenset()
    """Los distritos que el INEI cuenta como costa, en las provincias que también siembran en la sierra."""

    def de(self, campos: str) -> dict[str, float]:
        """De ``papa``, todas sus hectáreas. De ``papa-valle``, solo las de ``valles``."""
        alimento, _, valle = campos.partition("-")
        return {u: ha for u, ha in self.hectareas[alimento].items() if not valle or u in self.valles}

    def juntas(self) -> dict[str, float]:
        suma: dict[str, float] = {}
        for por_distrito in self.hectareas.values():
            for u, ha in por_distrito.items():
                suma[u] = suma.get(u, 0.0) + ha
        return suma


def _valles(ruta: Path = VALLES) -> frozenset[str]:
    with open(ruta, encoding="utf-8", newline="") as f:
        return frozenset(x["ubigeo"] for x in csv.DictReader(f))


def campo(carpeta: Path, lugares: Path = LUGARES) -> Campo:
    distritos = [Distrito(d["ubigeo"], d["lat"], d["lon"]) for d in json.loads(lugares.read_text("utf-8"))["districts"] if d.get("lat")]
    con_lugar, ha = {d.ubigeo for d in distritos}, {a: {} for a in ALIMENTOS}
    with open(carpeta / "hectareas.csv", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            if fila["ubigeo"] in con_lugar:
                ha[fila["alimento"]][fila["ubigeo"]] = float(fila["hectareas"])
    return Campo(distritos, ha, _valles())


def publicado_lluvia(semanas: np.ndarray) -> np.ndarray:
    return semanas + 6 * DIA + TARDA_LLUVIA


def publicado_temperatura(semanas: np.ndarray, piscot: np.datetime64) -> np.ndarray:
    """La estimada aprende del PISCOt que salió ese día: antes nadie pudo conocerla."""
    return np.maximum(piscot, semanas + 6 * DIA + TARDA_ESTIMADA)


def _donde_hay(hectareas: dict[str, float], minimo: float) -> dict[str, float]:
    """Los distritos de las provincias que llegan al mínimo."""
    suma: dict[str, float] = defaultdict(float)
    for u, ha in hectareas.items():
        suma[u[:4]] += ha
    return {u: ha for u, ha in hectareas.items() if suma[u[:4]] >= minimo}


def reparte(serie: str, semanas: np.ndarray, x: np.ndarray, c: Campo, publicado: np.ndarray, alimentos: tuple[str, ...] = (), minimo: float = 0.0) -> Filas:
    """Sin ``alimentos``, los cinco juntos y todas las provincias. Con ellos, una serie por alimento, solo donde se siembra."""
    grupos = [(f"{serie}-{a}", _donde_hay(c.de(a), minimo)) for a in alimentos] or [(serie, c.juntas())]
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
    return {nombre: escribe(salida / nombre, reparte(LLUVIA, semanas, x, c, publicado, alimentos))
            for nombre, alimentos in (("clima-lluvia-imerg.csv.gz", ()), ("clima-lluvia-imerg-alimento.csv.gz", ALIMENTOS))}


def _por_distrito(carpeta: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Las semanas, y por variable una columna por distrito."""
    with np.load(carpeta / "temperatura.npz") as r:
        t = {v: temp.todos_los_anios(_fuentes(r, v), int(r["hasta"])) for v in diario.VARIABLE}
        return r["semanas"], {**t, "media": (t["maxima"] + t["minima"]) / 2}


def _medida(carpeta: Path) -> tuple[np.datetime64, np.ndarray, dict[str, np.ndarray]]:
    """Qué día salió el PISCOt, y su temperatura por distrito desde 1981."""
    with np.load(carpeta / "temperatura.npz") as r:
        t = {v: r[f"piscot_{v}"].astype("float64") for v in diario.VARIABLE}
        return np.datetime64(str(r["publicada"])), r["piscot_semanas"], {**t, "media": (t["maxima"] + t["minima"]) / 2}


def temperatura(carpeta: Path, salida: Path) -> dict[str, int]:
    """La del SENAMHI, ``pisco``, y la que sigue hasta hoy, ``estimada``."""
    c, n = campo(carpeta), {}
    salio, medidas, medida = _medida(carpeta)
    semanas, estimada = _por_distrito(carpeta)
    for cual, sem, t, publicado in (("pisco", medidas, medida, np.full(len(medidas), salio)), ("estimada", semanas, estimada, publicado_temperatura(semanas, salio))):
        for sufijo, alimentos in (("", ()), ("-alimento", (*ALIMENTOS, *DE_VALLE))):
            nombre = f"clima-temperatura-{cual}{sufijo}.csv.gz"
            n[nombre] = escribe(salida / nombre, (f for v, x in t.items() if not (alimentos and v == "media")
                                                  for f in reparte(f"temperatura.{v}.{cual}", sem, x, c, publicado, alimentos, MINIMO_HA)))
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


def _de_la_ronda(filas: Filas) -> Filas:
    """La papa de las tres regiones que la ronda sigue mes a mes (``cultivos_cosecha``)."""
    return (f for f in filas if f[0].endswith(f".{cosecha.ALIMENTO}") and f[1] in cosecha.LUGARES)


def siembras(carpeta: Path, salida: Path) -> dict[str, int]:
    acumulados = [a for f in sorted((carpeta / "boletines").glob("*.xlsx")) for a in midagri.boletin(f.stem, midagri.hojas(f))]
    anuarios = {k: v for f in sorted((carpeta / "anuarios").glob("*.xls*")) for k, v in midagri.anuario(int(f.stem), midagri.hojas(f)).items()}
    mensual = siem.por_mes(acumulados)
    primera, ultima = siem.departamento(mensual[0]), siem.departamento(siem.cierre(mensual[1], anuarios))
    dudas, hasta = siem.con_lo_que_llego(siem.en_duda(primera, ultima), _toneladas(carpeta / "siea-origen.csv.gz")), max(a.edicion for a in acumulados)
    campana = f"{midagri.ciclo('siembra', hasta)[0]}-08"
    filas = [c for desde in (campana, siem.siguiente(hasta, -5)) for c in siem.compara(primera, dudas, desde, hasta)]
    return {n: _tabla(salida, n, cabecera, que) for n, cabecera, que in (
        ("cultivos-siembras.csv.gz", CONTRATO, _cifras(primera, ultima, ("siembra",))),
        ("cultivos-cosechas.csv.gz", CONTRATO, _cifras(primera, ultima, ("cosecha", "produccion"))),
        (f"{cosecha.ARCHIVO}.csv.gz", CONTRATO, _de_la_ronda(_cifras(primera, ultima, ("cosecha", "produccion")))),
        ("cultivos-siembras-dudosas.csv", ",".join(siem.Duda._fields), dudas),
        ("cultivos-siembras-campana.csv", ",".join(siem.Comparacion._fields) + ",cambio_pct", ((*c, round(c.cambio, 1)) for c in filas)))}


def _fuentes(r: Any, variable: str) -> temp.Fuentes:
    return temp.Fuentes(r["semanas"], *(r[f"{variable}_{k}"] for k in temp.Fuentes._fields[1:]))


def _sirven(carpeta: Path) -> list[dict[str, str]]:
    with open(carpeta / SERVIBLES, encoding="utf-8", newline="") as f:
        return [x for x in csv.DictReader(f) if x["pisco"] in ("sirve", "duda")]


def _candidatas(carpeta: Path, c: Campo) -> list[fres.Candidata]:
    """Las provincias que mandan a Lima el alimento de una regla y no están en ella."""
    _, t = _por_distrito(carpeta)
    sale = []
    for r in lim.reglas():
        if r.se_calcula and r.alimento in c.hectareas:
            ha = _donde_hay(c.de(r.alimento), MINIMO_HA)
            manda = fres.mandan(abasto.lee(carpeta, r.alimento))
            sale += [fres.Candidata(r.regla, p, round(v, 1), _de_mas(t[r.variable], c, ha, p)) for p, v in sorted(manda.items(), key=lambda x: -x[1]) if p not in r.lugares]
    return sale


def _de_mas(x: np.ndarray, c: Campo, hectareas: dict[str, float], provincia: str) -> float | None:
    suyos = [(k, hectareas[d.ubigeo]) for k, d in enumerate(c.distritos) if d.ubigeo[:4] == provincia and hectareas.get(d.ubigeo)]
    return fres.de_mas(x[:, [k for k, _ in suyos]], np.array([ha for _, ha in suyos])) if suyos else None


def _necesarias(carpeta: Path, c: Campo, candidatas: Iterable[fres.Candidata]) -> dict[str, set[str]]:
    """serie → provincias, solo las que miran la pantalla y «Efectos»: las de las reglas, las que podrían estar frescas y la lluvia donde se juzgó que sirve."""
    con_serie, rs = {a: {u[:4] for u in _donde_hay(c.de(a), MINIMO_HA)} for a in (*c.hectareas, *DE_VALLE)}, {r.regla: r for r in lim.reglas()}
    pide: dict[str, set[str]] = defaultdict(set, receta.de_las_reglas(rs.values(), con_serie))
    for x in candidatas:
        if x.de_mas is not None:
            for serie in receta.series(rs[x.regla].variable, f"-{rs[x.regla].alimento}"):
                pide[serie].add(x.lugar)
    for x in _sirven(carpeta):
        pide[f"{LLUVIA}-{x['alimento']}"].add(x["lugar"])
    return dict(pide)


def _pesos(c: Campo, series: Iterable[str]) -> dict[str, dict[str, np.ndarray]]:
    """serie → provincia → cuánto pesa cada distrito: por las hectáreas de ese alimento, o por las de los cinco."""
    return {s: receta.pesos(c.distritos, c.de(a) if (a := s.partition("-")[2]) else c.juntas()) for s in series}


def _receta(carpeta: Path, c: Campo, pide: dict[str, set[str]]) -> dict:
    w = _pesos(c, pide)
    with np.load(carpeta / "temperatura.npz") as r:
        hasta = int(r["hasta"])
        sabe = temp.anio(r["semanas"]) <= hasta
        sabido = {v: temp.ajusta(_fuentes(r, v), sabe) for v in diario.VARIABLE}
    with np.load(carpeta / "imerg.npz") as r:
        lat, lon, vale = r["lat"], r["lon"], np.isfinite(r["valores"][-400:]).mean(axis=0) > 0.5
    salen: dict[str, Any] = {"aprendida_hasta": hasta, "aeropuertos": {v: receta.curvas(a) for v, a in sabido.items()}, "temperatura": {}, "lluvia": {}}
    for s, lugares in sorted(pide.items()):
        que, cual, _ = s.split(".")
        salen[que][s] = {p: receta.lluvia(lat, lon, vale, c.distritos, w[s][p]) if que == "lluvia" else receta.temperatura(sabido[cual], c.distritos, w[s][p])
                         for p in sorted(lugares)}
    return salen


def _usuales(carpeta: Path, pide: dict[str, set[str]]) -> Iterator[tuple]:
    """Lo usual de las provincias que miran las reglas, del PISCOt."""
    miran = {(s.partition("-")[2] or "campo", p) for s, lugares in pide.items() if s.startswith("temperatura") for p in lugares}
    historia = lim.semanal(pantalla.cuatro(pantalla.filas(carpeta, "clima-temperatura-pisco.csv.gz", "clima-temperatura-pisco-alimento.csv.gz")))
    for (variable, campos, lugar), u in sorted(lim.usuales(historia).items()):
        if (campos, lugar) in miran:
            yield from ((variable, campos, lugar, m, round(v, 2)) for m, v in sorted(u.items()))


def _inicio(carpeta: Path, pide: dict[str, set[str]]) -> Iterator[tuple]:
    """Las semanas ya leídas: sin ellas, la primera ronda pediría ocho años a la NASA."""
    for x in pantalla.filas(carpeta, *(f"{a}.csv.gz" for a in sorted({diario.archivo(s) for s in pide}))):
        if x["fecha"] >= DESDE and x["lugar"] in pide.get(x["serie"], ()):
            yield x["serie"], x["lugar"], x["fecha"], x["valor"], x["publicado"]


def aprende(carpeta: Path, salida: Path) -> dict[str, int]:
    """Lo que la ronda necesita de la historia, en archivos chicos que van con el código (``enso/data/cadenas``)."""
    c = campo(carpeta)
    candidatas = _candidatas(carpeta, c)
    pide = _necesarias(carpeta, c, candidatas)
    (salida / diario.RECETA).write_text(json.dumps(_receta(carpeta, c, pide), ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")
    siembra = lim.calendario(pantalla.cuatro(pantalla.filas(carpeta, "cultivos-siembras.csv.gz")))
    miran = {(r.alimento, lugar[:2]) for r in lim.reglas() for lugar in r.lugares}
    return {diario.RECETA: sum(map(len, pide.values())),
            diario.INICIO: _tabla(salida, diario.INICIO, CONTRATO, _inicio(carpeta, pide)),
            fres.TABLA: _tabla(salida, fres.TABLA, ",".join(fres.Candidata._fields), candidatas),
            pantalla.USUAL: _tabla(salida, pantalla.USUAL, "variable,campos,lugar,mes,valor", _usuales(carpeta, pide)),
            pantalla.CALENDARIO: _tabla(salida, pantalla.CALENDARIO, "alimento,lugar,mes,hectareas", (
                (a, p, m, f"{ha:g}") for (a, p), meses in sorted(siembra.items()) if (a, p) in miran for m, ha in sorted(meses.items())))}


def limites(carpeta: Path, salida: Path) -> dict[str, int]:
    """Las tablas de ``cultivos_limites`` para quien hace modelos. La pantalla las recibe de la ronda (``cultivos_pantalla``)."""
    rs, x = lim.reglas(), pantalla.lee(carpeta)
    desde = siem.siguiente(max(x.salio)[:7], -pantalla.MESES_ATRAS)
    return {n: _tabla(salida, n, cabecera, que) for n, cabecera, que in (
        ("cultivos-limites-ahora.csv", ",".join(lim.Ahora._fields), lim.ahora(x.semanal, x.normales, x.siembra, rs)),
        ("cultivos-limites-cosecha.csv", ",".join(lim.Cosecha._fields), lim.cosechas(x.semanal, x.normales, x.siembra, rs, desde)),
        ("cultivos-distancia.csv.gz", CONTRATO, ((*f, x.salio[f[2]]) for f in lim.distancia(x.semanal, rs))))}


def main(argv: list[str]) -> int:
    que = {"lluvia": lluvia, "temperatura": temperatura, "siembras": siembras, "limites": limites, "aprende": aprende}.get(argv[0] if argv else "")
    if que is None or len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    for nombre, filas in que(Path(argv[1]), Path(argv[2])).items():
        print(f"{nombre}: {filas} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
