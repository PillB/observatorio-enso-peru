"""¿Quién gana y quién pierde si la comida sube? El hogar que también la vende (docs/tablero/cadenas/hogares.md).

Es una cuenta con lo que cada hogar vendió y compró en un año. Supone que sigue comprando lo mismo: no es un efecto.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

COMESTIBLE = ("11", "13", "14", "15", "16")  # frutas, cereales, hortalizas, menestras y tubérculos; sin café, cacao, coca ni pastos
NO_ES_COMIDA = {"4102", "4103", "4107", "4108", "4115", "4124", "4128", "4129"}  # alcohol, lana, cuero y cochinilla
CABALLOS = "3600"


def es_comida(codigo: pd.Series) -> pd.Series:
    """Los códigos del INEI: 1xxx cultivos, 3xxx animales y 4xxx lo que se hace con ellos."""
    c = codigo.astype(str)
    return c.str[:2].isin(COMESTIBLE) | ((c.str[0] == "3") & (c != CABALLOS)) | ((c.str[0] == "4") & ~c.isin(NO_ES_COMIDA))


def cambio(t: pd.DataFrame, sube: float = 0.10, chacra: float = 1.0, cosecha: float = 1.0) -> pd.Series:
    """Soles que gana o pierde cada hogar. `chacra`: cuántas veces lo de la tienda sube en la chacra. `cosecha`: qué parte le queda para vender."""
    return t["venta"] * (cosecha * (1 + chacra * sube) - 1) - t["comida"] * sube


def _parte(t: pd.DataFrame, arriba: pd.Series, abajo: pd.Series) -> tuple[float, float]:
    """Una razón pesada y la mitad de su rango de 95 %, con cada conglomerado como un solo caso."""
    w, total = t["factor"], (t["factor"] * abajo).sum()
    r = (w * arriba).sum() / total
    notas = (w * (arriba - r * abajo)).groupby(t["CONGLOME"]).sum()
    return r, 1.96 * np.sqrt((notas ** 2).sum()) / total


def resumen(t: pd.DataFrame, por: str) -> pd.DataFrame:
    """Por grupo: cuántos venden más comida de la que compran, y cuánto cambia lo que les queda, de cada 100 soles que pagan."""
    sale = {}
    for g, d in t.groupby(por):
        uno = pd.Series(1.0, index=d.index)
        gana, mas = _parte(d, (d["venta"] > d["comida"]).astype(float), uno)
        queda, menos = _parte(d, cambio(d), d["pagado"])
        pierde, _ = _parte(d, cambio(d, cosecha=0.8), d["pagado"])
        sale[g] = {"venden_mas": 100 * gana, "mas_menos": 100 * mas, "venden_algo": 100 * _parte(d, (d["venta"] > 0).astype(float), uno)[0],
                   "de_cada_100": 100 * queda, "mas_menos_100": 100 * menos, "con_un_quinto_menos_de_cosecha": 100 * pierde,
                   "chacra_que_empata": (d["factor"] * d["comida"]).sum() / (d["factor"] * d["venta"]).sum()}
    return pd.DataFrame(sale).T


def ganan_si(t: pd.DataFrame, veces: tuple[float, ...] = (0.5, 1, 1.5, 2, 3)) -> pd.Series:
    """De cada 100 hogares, cuántos ganan si en la chacra sube ese número de veces lo que sube en la tienda."""
    return pd.Series({v: 100 * _parte(t, (cambio(t, chacra=v) > 0).astype(float), pd.Series(1.0, index=t.index))[0] for v in veces})


def dos_pendientes(chacra: pd.Series, tienda: pd.Series, alimento: pd.Series) -> tuple[float, float]:
    """Cuánto sube la chacra por cada 1 % de la tienda: por un lado, y por el otro dada vuelta. Si los dos precios traen ruido, lo cierto queda en medio."""
    f, r = (s - s.groupby(alimento).transform("mean") for s in (chacra, tienda))
    junto = (f * r).sum()
    return junto / (r * r).sum(), (f * f).sum() / junto
