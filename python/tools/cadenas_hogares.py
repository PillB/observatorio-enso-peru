"""Lee la Enaho del INEI para la cuenta de los hogares. Las filas de hogares se quedan en la máquina: solo salen totales.

    cd python && python -m tools.cadenas_hogares numero   --crudo /tmp/enaho --ano 2024
    cd python && python -m tools.cadenas_hogares potencia --crudo /tmp/enaho --precios CIUDAD.csv.gz
    cd python && python -m tools.cadenas_hogares pasos    --crudo /tmp/enaho --precios CIUDAD.csv.gz   (segundo modelo, sin kilos)
    cd python && python -m tools.cadenas_hogares regiones --crudo /tmp/enaho --precios CIUDAD.csv.gz   (segundo modelo)
    cd python && python -m tools.cadenas_hogares prediccion --crudo /tmp/enaho --precios CIUDAD.csv.gz   (2025, solo con precios)
    cd python && python -m tools.cadenas_hogares examen   --crudo /tmp/enaho --precios CIUDAD.csv.gz --validacion   (abre 2025, una vez)
    cd python && python -m tools.cadenas_hogares campo    --crudo /tmp/enaho --ano 2024   (quién gana y quién pierde si la comida sube)
    cd python && python -m tools.cadenas_hogares chacra   --crudo /tmp/enaho --precios CIUDAD.csv.gz --chacra CHACRA.csv.gz

`--crudo` guarda los ZIP de los módulos 07 (alimentos) y 34 (sumaria), y los baja si faltan.
"""
from __future__ import annotations

import argparse
import tempfile
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from enso.cadenas import hogares as h
from enso.cadenas import hogares_campo as campo
from enso.cadenas import hogares_regiones as r

URL = "https://proyectos.inei.gob.pe/iinei/srienaho/descarga/STATA/{codigo}-Modulo{modulo}.zip"
CODIGO = {2019: 687, 2022: 784, 2023: 906, 2024: 966, 2025: 1031}
ANOS = (2022, 2023, 2024)  # La muestra de 2019 tiene otros conglomerados: va en una versión aparte
EN_CASA = ["GRU11HD", "GRU14HD", "SG23", "SG27"]
AFUERA = ["G05HD", "G05HD1", "G05HD2", "G05HD3", "G05HD4", "G05HD5", "G05HD6", "SG25"]
NACIO_DESPUES = {"SG27"}  # ollas comunes: la Enaho 2019 no lo preguntaba
CLAVE = h.HOGAR[1:]


def _zip(crudo: Path, ano: int, modulo: str) -> Path:
    sitio = crudo / f"{CODIGO[ano]}-Modulo{modulo}.zip"
    if not sitio.exists():
        crudo.mkdir(parents=True, exist_ok=True)
        parte = sitio.with_suffix(".parte")
        urllib.request.urlretrieve(URL.format(codigo=CODIGO[ano], modulo=modulo), parte)
        parte.rename(sitio)
    return sitio


def _nombres(dta: str, columnas: list[str], de: str) -> list[str]:
    """Cómo se llama cada columna en este archivo. Una que falta detiene la lectura, salvo las que se sabe que nacieron después."""
    with pd.read_stata(dta, iterator=True) as f:
        suyo = {c.upper(): c for c in f.variable_labels()}
    faltan = [c for c in columnas if c not in suyo and c not in NACIO_DESPUES]
    if faltan:
        raise ValueError(f"{de}: faltan las columnas {faltan}; el INEI cambió el archivo")
    return [suyo[c] for c in columnas if c in suyo]


def _tabla(sitio: Path, termina: str, columnas: list[str], filtra=lambda t: t) -> pd.DataFrame:
    """Lee el .dta del ZIP por partes: entero ocupa más de un gigabyte."""
    with zipfile.ZipFile(sitio) as z, tempfile.TemporaryDirectory() as aqui:
        nombres = [n for n in z.namelist() if n.lower().endswith(termina)]
        if len(nombres) != 1:
            raise ValueError(f"{sitio.name}: se esperaba un solo «{termina}» y hay {nombres or 'ninguno'}")
        dta = z.extract(nombres[0], aqui)
        cuales = _nombres(dta, columnas, sitio.name)
        with pd.read_stata(dta, columns=cuales, convert_categoricals=False, chunksize=400_000) as partes:
            return pd.concat([filtra(p.rename(columns=str.upper)) for p in partes])


def lee(crudo: Path, ano: int, validacion: bool = False) -> pd.DataFrame:
    """Un hogar por fila: kilos comprados de cada alimento, lo que paga por comida, su gasto y su peso."""
    h.exige_abierto(ano, validacion)
    s = _tabla(_zip(crudo, ano, "34"), f"sumaria-{ano}.dta",
               [*CLAVE, "MES", "UBIGEO", "DOMINIO", "ESTRATO", "MIEPERHO", "FACTOR07", "GASHOG1D", "GASHOG2D", *EN_CASA, *AFUERA]).set_index(CLAVE)
    todos = {**h.ALIMENTOS, **h.SIN_ALCANCE}
    # El módulo trae cada alimento dos veces: la fila del grupo (código …00) y las de sus variedades.
    a = _tabla(_zip(crudo, ano, "07"), ".dta", [*CLAVE, "P601A", "I601B2", "I601C"],
               lambda t: t[t["P601A"].isin([*todos.values(), h.MASCOTAS])])
    nombre = {v: k for k, v in todos.items()}
    kilos = a.pivot_table(index=CLAVE, columns="P601A", values="I601B2", aggfunc="sum").rename(columns=nombre)
    soles = a.pivot_table(index=CLAVE, columns="P601A", values="I601C", aggfunc="sum").rename(columns=nombre)
    callan = [x for x in todos if x not in kilos]
    if callan:
        raise ValueError(f"Enaho {ano}: nadie compró {callan}; el INEI cambió los códigos de alimentos")
    mascotas = a[a["P601A"] == h.MASCOTAS].groupby(CLAVE)["I601C"].sum().reindex(s.index).fillna(0)
    pagada = s.reindex(columns=[*EN_CASA, *AFUERA]).fillna(0).sum(axis=1) - mascotas
    fila = pd.DataFrame({"dep": s["UBIGEO"].str[:2], "mes": f"{ano}-" + s["MES"].astype(str).str.zfill(2), "factor": s["FACTOR07"],
                         "personas": s["MIEPERHO"], "gasto": s["GASHOG2D"], "pagado": s["GASHOG1D"], "comida": pagada, "ano": ano,
                         "urbano": (s["ESTRATO"] <= 5) | (s["DOMINIO"] == 8), "campo": s["ESTRATO"] >= 6})
    return fila.join(kilos[list(todos)]).join(soles[list(todos)].add_prefix("soles_")).reset_index()


def precios(csv: Path, alimento: str) -> pd.DataFrame:
    """El precio al consumidor de cada departamento y mes: el del medio de sus días."""
    t = pd.read_csv(csv, dtype={"lugar": str})
    t = t[(t["serie"] == f"precio-consumidor.{alimento}") & (t["lugar"].str.len() == 2)]
    g = t.assign(mes=t["fecha"].str[:7]).groupby(["lugar", "mes"])["valor"].median()
    return g.rename("precio").reset_index().rename(columns={"lugar": "dep"})


VENTAS = (("22", "2100.dta", "P2100B", "P21002B"), ("23", "2200.dta", "P2200B", "P22002B"),
          ("26", "2500.dta", "P2500B", "P25002G2"), ("27", "2600.dta", "P2600B", "P26002B"))


def con_ventas(crudo: Path, f: pd.DataFrame, ano: int) -> pd.DataFrame:
    """Añade los soles de comida que vendió cada hogar en un año: cultivos, derivados, animales, leche y huevos."""
    partes = []
    for modulo, termina, codigo, soles in VENTAS:
        t = _tabla(_zip(crudo, ano, modulo), termina, [*CLAVE, codigo, soles])
        partes.append(t[campo.es_comida(t[codigo]) & (t[soles] > 0)].rename(columns={soles: "venta"})[[*CLAVE, "venta"]])
    venta = pd.concat(partes).groupby(CLAVE)["venta"].sum()
    return f.join(venta, on=CLAVE).fillna({"venta": 0.0})


def _campo(a: argparse.Namespace) -> str:
    t = con_ventas(a.crudo, lee(a.crudo, a.ano, a.validacion), a.ano)
    t["zona"] = np.where(t["campo"], "campo", "ciudad")
    rural = t[t["campo"]]
    return f"{campo.resumen(t, 'zona').round(1).to_string()}\n\nEn el campo ganan, según cuánto sube la chacra:\n{campo.ganan_si(rural).round(0).to_string()}"


def _cambios(a: argparse.Namespace) -> pd.DataFrame:
    """Cambio en 12 meses del precio en chacra y en la tienda, en log, en el país y hasta 2024."""
    c = pd.read_csv(a.chacra, dtype={"lugar": str})
    c = c[c["serie"].str.startswith("precio-chacra-cierre.") & (c["lugar"] == "PE")].assign(mes=c["fecha"].str[:7])
    filas = []
    for serie, d in c.groupby("serie"):
        alimento = serie.split(".")[1]
        p = precios(a.precios, alimento)
        if p.empty:
            continue
        x = np.log(p["precio"])
        t = pd.concat([np.log(d.groupby("mes")["valor"].median()), (x - x.groupby(p["dep"]).transform("mean")).groupby(p["mes"]).mean()], axis=1, keys=["chacra", "tienda"])
        t.index = pd.PeriodIndex(t.index, freq="M")
        t = t.reindex(pd.period_range(t.index.min(), t.index.max(), freq="M"))
        filas.append((t - t.shift(12)).loc[:"2024-12"].dropna().assign(alimento=alimento))
    return pd.concat(filas).rename_axis("mes").reset_index()


def _chacra(a: argparse.Namespace) -> str:
    """Las dos pendientes, todas juntas y por alimento, y lo más bajo y lo más alto al sacar un año o un alimento."""
    t = _cambios(a).assign(ano=lambda d: d["mes"].dt.year)
    dos = lambda d: campo.dos_pendientes(d["chacra"], d["tienda"], d["alimento"])
    sin = [dos(t[t[k] != v]) for k in ("ano", "alimento") for v in t[k].unique()]
    tabla = pd.DataFrame({"todos": dos(t), **{x: dos(d) for x, d in t.groupby("alimento")}}, index=["una", "la_otra"]).T
    return f"{tabla.round(2).to_string()}\nSin un año o sin un alimento: de {min(s[0] for s in sin):.2f} a {max(s[1] for s in sin):.2f}"


def _numero(a: argparse.Namespace) -> str:
    f = lee(a.crudo, a.ano, a.validacion)
    p = h.perdida(f)
    return f"{p.round(1).to_string()}\nEn total, S/ {p['total'].sum() / 1e9:.2f} mil millones al año con 10 % más."


def _todo(a: argparse.Namespace, anos: tuple[int, ...] = ANOS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hogares de ciudad de esos años, y los precios de todos los años."""
    f = pd.concat([lee(a.crudo, ano, a.validacion) for ano in anos], ignore_index=True)
    p = pd.concat([precios(a.precios, x).assign(alimento=x) for x in {**h.ALIMENTOS, **h.SIN_ALCANCE}], ignore_index=True)
    return f[f["urbano"]], p.assign(x=np.log(p["precio"]))


def _potencia(a: argparse.Namespace) -> str:
    """No calcula la respuesta verdadera: solo la dispersión con los precios de otro departamento."""
    f, p = _todo(a)
    t = h.panel(f, lambda x: p.loc[p["alimento"] == x, ["dep", "mes", "precio"]], tuple({**h.ALIMENTOS, **h.SIN_ALCANCE}))
    repartos = h.cambia_departamentos(sorted(t["dep"].unique()), 400)
    return h.alcance(h.por_azar(t, p[["alimento", "dep", "mes", "x"]], repartos, "dep")).round(2).sort_values().to_string()


def _regiones(a: argparse.Namespace, anos: tuple[int, ...] = ANOS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """La tabla del segundo modelo y el precio de cada región, también en los años que solo sirven para el azar.

    El peso de cada departamento sale siempre de los años abiertos, para que el examen no cambie lo que ya se calculó.
    """
    f, p = _todo(a, anos)
    abiertos = f[f["ano"].isin(ANOS)]
    gente = (abiertos["factor"] * abiertos["personas"]).groupby(abiertos["dep"]).sum()
    x = r.precio_region(p[p["alimento"].isin(h.ALIMENTOS)], gente)
    return r.tabla(f, x), x


def _pasos(a: argparse.Namespace) -> str:
    """Cuánto sigue lo pagado al mercado y cuántos casos hay. No toca los kilos."""
    t, _ = _regiones(a)
    return f"{r.pasos(t).round(3).to_string()}\n\n{r.casos(t).round(2).to_string()}"


def _modelo_regiones(a: argparse.Namespace) -> str:
    t, x = _regiones(a)
    return "\n\n".join(f"{k}\n{v.round(3).to_string()}" for k, v in r.informe(t, x).items())


def _prediccion(a: argparse.Namespace) -> str:
    """Lo que se espera en 2025, en %, escrito antes de abrirlo. Cada celda pesa los hogares que suele tener."""
    t, x = _regiones(a)
    hogares = t.assign(del_ano=t["mes"].str[5:]).groupby(["alimento", "region", "del_ano"])["n"].mean().rename("n")
    nuevo = x[x["mes"].str[:4] == str(h.EXAMEN)].assign(del_ano=lambda d: d["mes"].str[5:])
    nuevo = nuevo.merge(hogares.reset_index(), on=["alimento", "region", "del_ano"]).drop(columns="del_ano")
    return (100 * r.prediccion(t, nuevo)).round(1).to_string()


def _examen(a: argparse.Namespace) -> str:
    """Solo Validación, una vez. Sin `--validacion`, la lectura de 2025 se niega."""
    t, _ = _regiones(a, (*ANOS, h.EXAMEN))
    es_nuevo = t["mes"].str[:4] == str(h.EXAMEN)
    s, dice = r.examen_final(t[~es_nuevo].reset_index(drop=True), t[es_nuevo].reset_index(drop=True))
    return f"{s.to_string()}\n\nEl examen: {dice}"


CUENTAS = {"numero": _numero, "potencia": _potencia, "pasos": _pasos, "regiones": _modelo_regiones,
           "prediccion": _prediccion, "examen": _examen, "campo": _campo, "chacra": _chacra}
SIN_PRECIOS = {"numero", "campo"}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("que", choices=list(CUENTAS))
    p.add_argument("--crudo", type=Path, required=True)
    p.add_argument("--precios", type=Path)
    p.add_argument("--chacra", type=Path, help="precio-chacra.csv.gz, solo para «chacra»")
    p.add_argument("--ano", type=int, default=2024)
    p.add_argument("--validacion", action="store_true", help="abre la Enaho 2025: solo Validación, una sola vez")
    a = p.parse_args(argv)
    if a.que not in SIN_PRECIOS and a.precios is None:
        p.error(f"{a.que} necesita --precios")
    print(CUENTAS[a.que](a))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
