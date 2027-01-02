"""El Niño y la economía del país: baja las series y mide qué se alcanzaría a ver con ellas.

    python -m tools.cadenas_macro baja CARPETA ICEN.txt      # macro-mensual.csv: lo del BCRP y el índice de la costa
    python -m tools.cadenas_macro potencia CARPETA           # macro-potencia.csv: de cada 100 veces, en cuántas se vería un efecto de cada tamaño
    python -m tools.cadenas_macro vecino CARPETA             # macro-vecino.csv: lo que creció Chile cada año
    python -m tools.cadenas_macro efecto CARPETA             # macro-efecto.csv: lo que sale de verdad, con todas las versiones
    python -m tools.cadenas_macro elige CARPETA              # macro-elige.csv: cada modelo de pronóstico en los orígenes de 2005 a 2016
    python -m tools.cadenas_macro insumo CARPETA TABLA.xlsx  # macro-insumo.csv: lo que se va con el campo y la pesca, por la tabla del INEI

El diseño y la regla, escrita antes de mirar, están en ``docs/tablero/cadenas/macro.md``.
"""

from __future__ import annotations

import csv
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from functools import partial
from pathlib import Path

import numpy as np

from enso.cadenas import macro_datos as d
from enso.cadenas import macro_efecto as e
from enso.cadenas import macro_insumo as mi
from enso.cadenas import macro_pronostico as pr
from enso.cadenas import macro_versiones as ve

MENSUAL, POTENCIA, VECINO, EFECTO = "macro-mensual.csv", "macro-potencia.csv", "macro-vecino.csv", "macro-efecto.csv"
ELIGE, INSUMO = "macro-elige.csv", "macro-insumo.csv"
#: Actividad de la tabla del INEI: (código del BCRP, cómo llama a su volumen).
ACTIVIDADES = {"001001": ("PN01756AM", "Agropecuario - Agrícola"), "001002": ("PN01757AM", "Agropecuario - Pecuario"), "002001": ("PN01758AM", "Pesca"),
               "007001": ("PN02024AM", "Procesadores de Recursos Primarios - Harina y Aceite de Pescado")}
#: Los doce meses que empiezan en cada uno, contra los doce de antes.
CASOS = {"1998": d.mes(1998, 1), "2023": d.mes(2023, 1), "noviembre de 2025 a octubre de 2026": d.mes(2025, 11)}
#: Chile: cobre, como el Perú, y las mismas crisis de afuera en 1998. Escogido antes de bajarlo.
BANCO_MUNDIAL = "https://api.worldbank.org/v2/country/CHL/indicator/NY.GDP.MKTP.KD.ZG?format=json&per_page=200&date=1990:{}"
#: De qué mes a qué mes se borra cada El Niño: desde que empieza hasta que se va.
NINOS = {"1997-98": (d.mes(1997, 3), d.mes(1998, 9)), "2015-16": (d.mes(2015, 4), d.mes(2016, 7)), "2017": (d.mes(2017, 1), d.mes(2017, 5)),
         "2023-24": (d.mes(2023, 2), d.mes(2024, 2)), "2026": (d.mes(2026, 2), d.mes(2026, 12))}
PREGUNTAS = {0: "pbi", 1: "campo", 2: "pesca", 4: "comida"}
COLUMNAS_VAR = ("pbi", "campo", "pesca", "industria")
DESDE, ENCIERRO = d.mes(1994, 1), (d.mes(2020, 3), d.mes(2021, 12))
#: Dos años antes, para el calor de los años anteriores.
ANTES = 24
#: Los cinco que se juzgan juntos, y qué daños se prueban en cada uno: puntos por cada grado sostenido un año. La comida sube; lo demás baja.
TAMANOS = {"pbi": (-0.5, -1, -1.5, -2, -3), "campo": (-1, -2, -3, -5), "pesca": (-5, -10, -20, -30), "industria": (-2, -3, -5, -8), "comida": (1, 2, 3, 4)}
#: La comida, sobre lo que no es comida: si se divide por todos los precios, parte de la subida se divide a sí misma.
PRECIOS = {"comida": "ipc-alimentos"}
#: Cómo llega el daño de un grado: se va al año siguiente, se queda, o llega recién al año siguiente y luego se va.
FORMAS = {"vuelve": (1, -1, 0), "dura": (1, 0, 0), "tarde": (0, 1, -1)}
#: Del PBI, lo que dicen otros, en puntos por grado de ese año, del anterior y del de más atrás (Métodos, ``macro-revision-metodos.md``): el Banco Central, que pierde 0,4 y luego 0,5; y el estudio BIS 1276.
PUBLICADOS = {"Banco Central": (-0.4, -0.1, 0), "BIS 1276": (-0.35, -3.55, 0)}


def _pide(url: str) -> dict:
    return json.loads(subprocess.run(["curl", "-sSf", "-m", "90", url], capture_output=True, text=True, check=True).stdout)


def baja(carpeta: Path, icen: Path) -> None:
    series = {"icen": d.lee_icen(icen.read_text())}
    for grupo in d.GRUPOS:
        series |= d.lee(_pide(d.pregunta(grupo, date.today().year)), grupo)
    with (carpeta / MENSUAL).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["serie", "fecha", "valor"])
        w.writerows([k, f"{m // 12}-{m % 12 + 1:02d}-01", repr(float(v))] for k, s in series.items() for m, v in enumerate(s.valor, s.desde))


def lee(carpeta: Path) -> dict[str, d.Serie]:
    meses: dict[str, dict[int, float]] = {}
    with (carpeta / MENSUAL).open() as f:
        for r in csv.DictReader(f):
            meses.setdefault(r["serie"], {})[d.mes(int(r["fecha"][:4]), int(r["fecha"][5:7]))] = float(r["valor"])
    return {k: d.seguida(v, k) for k, v in meses.items()}


def resultado(series: dict[str, d.Serie], cual: str, con_pandemia: bool = False) -> np.ndarray:
    """Desde dos años antes de la primera producción, sin la pandemia salvo que se pida."""
    a, b = DESDE - ANTES, series["pbi"].hasta
    if cual in PRECIOS:
        y = e.sube(d.nivel(series[PRECIOS[cual]]).tramo(a, b) / series["sin-alimentos"].tramo(a, b))
    else:
        y = e.crece(series[cual].tramo(a, b))
    return y if con_pandemia else e.sin_tramo(y, ENCIERRO[0] - a, ENCIERRO[1] - a)


def indice(series: dict[str, d.Serie]) -> tuple[np.ndarray, list[np.ndarray]]:
    """El verdadero en ese tramo, y los de otros años."""
    s = series["icen"]
    a, largo = DESDE - ANTES - s.desde, series["pbi"].hasta - DESDE + ANTES + 1
    return s.valor[a:a + largo], e.corridas(s.valor, a, largo)


def resultados(series: dict[str, d.Serie]) -> dict[str, np.ndarray]:
    return {k: resultado(series, k) for k in TAMANOS}


def _danios(cual: str) -> dict[tuple[str, float], tuple[float, ...]]:
    suyos = {(f, x): tuple(x * c for c in forma) for f, forma in FORMAS.items() for x in TAMANOS[cual]}
    return {("nada", 0.0): (0, 0, 0)} | suyos | ({(k, c[0] + c[1]): c for k, c in PUBLICADOS.items()} if cual == "pbi" else {})


def _potencia(series: dict[str, d.Serie], cual: str) -> list[float]:
    return e.potencia(resultados(series), cual, *indice(series), list(_danios(cual).values()))


def potencia(carpeta: Path) -> None:
    with ProcessPoolExecutor() as varios:
        salen = list(varios.map(partial(_potencia, lee(carpeta)), TAMANOS))
    with (carpeta / POTENCIA).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["resultado", "llega", "puntos_por_grado", "de_cada_100"])
        w.writerows([k, *caso, round(v)] for k, s in zip(TAMANOS, salen) for caso, v in zip(_danios(k), s))


# --- Lo que sale de verdad -----------------------------------------------------------------------------------------------------

def vecino(carpeta: Path) -> None:
    filas = [(int(r["date"]), r["value"]) for r in _pide(BANCO_MUNDIAL.format(date.today().year))[1] if r["value"] is not None]
    with (carpeta / VECINO).open("w", newline="") as f:
        csv.writer(f).writerows([("anio", "crece"), *sorted(filas)])


def _chile(carpeta: Path) -> dict[int, float]:
    with (carpeta / VECINO).open() as f:
        return {int(r["anio"]): float(r["crece"]) for r in csv.DictReader(f)}


def versiones(series: dict[str, d.Serie], chile: dict[int, float]) -> dict[str, dict[str, ve.Dato]]:
    """La principal y las que van a su lado. Todas con la misma regla."""
    a, y, (x, falsos) = DESDE - ANTES, resultados(series), indice(series)
    largo, entera = len(x), {k: resultado(series, k, True) for k in TAMANOS}
    cambio = e.crece(series["intercambio"].tramo(a, a + largo - 1))
    return {
        "principal": ve.version(y, x, falsos),
        "sin ondas": ve.version(y, x, falsos, np.zeros((largo, 0))),
        **{f"sin {k}": ve.version(ve.sin(y, i - a, j - a), x, falsos) for k, (i, j) in NINOS.items()},
        "solo calor": ve.version(y, ve.calor(x), [ve.calor(f) for f in falsos]),
        "con términos de intercambio": ve.version(y, x, falsos, ve.con([cambio], largo)),
        "con Chile": ve.version(y, x, falsos, ve.con([ve.por_ventana(chile, a, largo)], largo)),
        "con pandemia": ve.version(entera, x, falsos),
        "desde 2002": ve.version(ve.sin(y, 0, d.mes(2001, 12) - a), x, falsos),
        "frescos": ve.version({"frescos": e.sin_tramo(e.sube(d.nivel(series["ipc-frescos"]).tramo(a, a + largo - 1) / series["sin-alimentos"].tramo(a, a + largo - 1)),
                                                      ENCIERRO[0] - a, ENCIERRO[1] - a)}, x, falsos),
    }


def otras_cuentas(series: dict[str, d.Serie]) -> dict[str, dict[str, np.ndarray]]:
    """Mes por mes y con el VAR: lo mismo por otros dos caminos, sin rango."""
    a, b = DESDE, series["pbi"].hasta
    x, historia = series["icen"].tramo(a, b), series["icen"].valor
    y = {k: series[k].tramo(a, b) for k in COLUMNAS_VAR}
    tapadas = {k: np.where((np.arange(a, b + 1) >= ENCIERRO[0]) & (np.arange(a, b + 1) <= ENCIERRO[1]), np.nan, v) for k, v in y.items()}
    precios = [series["sin-alimentos"].tramo(a, b), d.nivel(series["ipc-alimentos"]).tramo(a, b)]
    logaritmos = np.log(np.column_stack([*tapadas.values(), *precios]))
    logaritmos[np.isnan(logaritmos).any(axis=1)] = np.nan
    var = ve.con_var(logaritmos, x, historia, a)
    return {"mes por mes": {k: ve.mes_por_mes(v, x, historia) for k, v in tapadas.items()},
            "VAR": {**{k: var[i] for i, k in enumerate(COLUMNAS_VAR)}, "comida": var[5] - var[4]}}


def _de_version(nombre: str, hechas: dict[str, ve.Dato]) -> list[list]:
    return [[nombre, k, lectura, *(round(float(v), 3) for v in (s.valor[i], *s.rango[i], s.p)), s.filas]
            for k, s in hechas.items() for i, lectura in enumerate(("ese año", "al segundo", "al tercero"))]


def _sin_rango(nombre: str, hechas: dict[str, np.ndarray]) -> list[list]:
    return [[nombre, k, lectura, round(float(v), 3), "", "", "", ""] for k, par in hechas.items() for lectura, v in zip(("ese año", "al segundo"), par)]


def _juicio(principal: dict[str, ve.Dato], viene: dict[str, tuple[float, float]]) -> list[list]:
    placebo = [["el año que viene", k, "debe dar casi nada", *(round(x, 3) for x in (v, v - 2 * s, v + 2 * s)), "", ""] for k, (v, s) in viene.items()]
    return placebo + [["veredicto", k, ve.veredicto(s, viene[k]), "", "", "", round(s.p, 3), s.filas] for k, s in principal.items()]


def efecto(carpeta: Path) -> None:
    series = lee(carpeta)
    todas, x = versiones(series, _chile(carpeta)), indice(series)[0]
    filas = [f for n, hechas in todas.items() for f in _de_version(n, hechas)] + [f for n, hechas in otras_cuentas(series).items() for f in _sin_rango(n, hechas)]
    filas += _juicio(todas["principal"], {k: ve.anio_que_viene(y, x) for k, y in resultados(series).items()})
    with (carpeta / EFECTO).open("w", newline="") as f:
        csv.writer(f).writerows([("version", "resultado", "lectura", "puntos_por_grado", "desde", "hasta", "p", "filas"), *filas])


# --- El pronóstico, solo para elegir -------------------------------------------------------------------------------------------

def mundo(series: dict[str, d.Serie]) -> pr.Mundo:
    a, b = DESDE, series["ipc-todo"].hasta
    precios = [d.nivel(series[k]).tramo(a, b) for k in ("ipc-alimentos", "ipc-todo")]
    return pr.Mundo(a, np.log(np.column_stack([*(series[k].tramo(a, b) for k in COLUMNAS_VAR), *precios])), series["icen"].valor, series["icen"].desde)


def _un_origen(m: pr.Mundo, origen: int) -> dict:
    return pr.centros(m, [origen], tuple(PREGUNTAS))


def _contra(notas: list[pr.Nota], serie: int, modelo: str, rival: str) -> list:
    return ["", "", ""] if rival == modelo else [round(x, 1) for x in pr.compara(notas, serie, modelo, rival)]


def _resume(notas: list[pr.Nota], serie: int, modelo: str) -> list:
    suyas = [n for n in notas if (n.serie, n.modelo) == (serie, modelo)]
    dentro = [100 * np.mean([n.cuantiles[i] <= n.real <= n.cuantiles[-1 - i] for n in suyas]) for i in (1, 2)]
    return [PREGUNTAS[serie], modelo, len(suyas), round(float(np.mean([n.perdida for n in suyas])), 4), *(round(float(x)) for x in dentro),
            *_contra(notas, serie, modelo, "autorregresion"), *_contra(notas, serie, modelo, "var")]


def elige(carpeta: Path) -> None:
    """Solo resultados anteriores a 2017: lo demás es del examen."""
    m = mundo(lee(carpeta))
    with ProcessPoolExecutor() as varios:
        hechos = {o: c for x in varios.map(partial(_un_origen, m), range(pr.CALIENTA, pr.EXAMEN), chunksize=6) for o, c in x.items()}
    notas = [n for n in pr.notas(m, hechos, pr.ELEGIR) if n.origen + n.distancia < pr.EXAMEN]
    with (carpeta / ELIGE).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pregunta", "modelo", "casos", "perdida", "cubre80", "cubre50", "gana_ar", "gana_ar_desde", "gana_ar_hasta", "gana_var", "gana_var_desde", "gana_var_hasta"])
        w.writerows(_resume(notas, s, modelo) for s in PREGUNTAS for modelo in (*pr.REGLAS, "var", "var-nino"))


# --- Insumo y producto ---------------------------------------------------------------------------------------------------------

def _volumen(codigo: str, nombre: str) -> d.Serie:
    """Una serie suelta, comprobada por el final de su nombre."""
    doc = _pide(f"{d.SITIO}/{codigo}/json/1994-1/{date.today().year}-12/esp")
    if not doc["config"]["series"][0]["name"].endswith(f" - {nombre}"):
        raise ValueError(f"{codigo} ya no es «{nombre}»: {doc['config']['series'][0]['name']}")
    return d.seguida({d._cuando(p["name"]): float(p["values"][0]) for p in doc["periods"] if p["values"][0] != d.SIN_DATO}, nombre)


def _usual(s: d.Serie) -> float:
    """Cuánto creció por año de 2009 a 2019."""
    return float((s.tramo(d.mes(2019, 1), d.mes(2019, 12)).mean() / s.tramo(d.mes(2009, 1), d.mes(2009, 12)).mean()) ** 0.1 - 1)


def _cambio(t: mi.Tabla, volumen: dict[str, d.Serie], mes: int, contra_usual: bool) -> dict[str, float]:
    """Cuánto cambió cada una, en millones de soles de 2007: su índice vale 100 en ese año, como la tabla. Contra el año de antes, o contra lo que habría sido creciendo como solía."""
    def uno(c: str, s: d.Serie) -> float:
        espera = s.tramo(mes - 12, mes - 1).mean() * (1 + _usual(s) * contra_usual)
        return t.produccion[t.codigos.index(c)] * float(s.tramo(mes, mes + 11).mean() - espera) / 100

    return {c: uno(c, s) for c, s in volumen.items()}


def _en_puntos(t: mi.Tabla, cambio: dict[str, float], pbi_antes: float) -> list[tuple[str, float]]:
    p = mi.reparte(t, cambio)
    solas = [(ACTIVIDADES[c][1], t.valor_agregado[i] / t.produccion[i] * x) for c, x in cambio.items() for i in [t.codigos.index(c)]]
    todo = [*solas, ("lo suyo", p.suya), ("lo que dejan de comprar", p.por_compras), ("lo que dejan de entregar", p.por_entregas)]
    return [(que, round(100 * x / (t.pbi * pbi_antes / 100), 3)) for que, x in todo]


def insumo(carpeta: Path, tabla: Path) -> None:
    from openpyxl import load_workbook

    t = mi.lee(list(load_workbook(tabla, data_only=True, read_only=True).worksheets[0].iter_rows(values_only=True)))
    volumen, pbi = {c: _volumen(*x) for c, x in ACTIVIDADES.items()}, lee(carpeta)["pbi"]
    filas = [(caso, contra, *f) for caso, mes in CASOS.items() for contra in ("el año de antes", "lo que solía crecer")
             for f in _en_puntos(t, _cambio(t, volumen, mes, contra != "el año de antes"), pbi.tramo(mes - 12, mes - 1).mean())]
    with (carpeta / INSUMO).open("w", newline="") as f:
        csv.writer(f).writerows([("caso", "contra", "que", "puntos_de_pbi"), *filas])


def main(args: list[str]) -> int:
    hace = {("baja", 2): baja, ("potencia", 1): potencia, ("vecino", 1): vecino, ("efecto", 1): efecto,
            ("elige", 1): elige, ("insumo", 2): insumo}.get((args[0] if args else "", len(args) - 1))
    if hace is None:
        print(__doc__, file=sys.stderr)
        return 2
    hace(*map(Path, args[1:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
