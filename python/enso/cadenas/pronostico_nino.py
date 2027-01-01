"""¿Saber cómo viene El Niño ayuda a decir, seis o nueve meses antes, cuánto se cosechará, cuánto llegará a Lima o cuánto costará la comida?

Se empieza por lo más fácil: se le da a cada modelo el índice de la costa (ICEN) **que de verdad hubo** en los meses que siguen. Ningún pronóstico del ENFEN puede ser mejor que eso. Si
ni así le gana a lo usual, no hace falta juntar los pronósticos de entonces: la respuesta es no. Qué cuenta como ganar quedó escrito antes de correrlo, en
``docs/tablero/cadenas/pronostico-nino.md``.

Uso, desde ``python/``; ``baja`` trae del BCRP las series por mes::

    python -m enso.cadenas.pronostico_nino baja CARPETA
    python -m enso.cadenas.pronostico_nino examen CARPETA
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Sequence

import numpy as np

from . import pronostico_largo as largo
from .inflacion import MESES
from .pronostico_notas import Ventaja, ventaja
from .pronostico_panel import DatosNoSirven, solo

API = "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/{}/json/1992-1/2026-12/esp"
COSECHA, SIN_COMIDA = "Producción agropecuaria (miles de toneladas) - Agrícola - ", "Índice de precios Lima Metropolitana (índice Dic.2021 = 100) - IPC Sin Alimentos y Bebidas"
COMIDA = "Índice de precios al consumidor Lima Metropolitana: clasificación sectorial (variación porcentual) - Inflación No Subyacente - Alimentos"
CODIGOS = ("PN01308PM", "PN38706PM", *(f"PN0{n}AM" for n in range(1777, 1799)))
MESA = ("Papa", "Cebolla", "Tomate", "Limón")
#: Todos los demás que da el BCRP, sin escoger. La alfalfa no se come.
OTROS = ("Arroz Cáscara", "Mandarina", "Naranja", "Plátano", "Yuca", "Maíz Amiláceo", "Ajo", "Café", "Caña de Azúcar", "Maíz Amarillo Duro", "Espárrago", "Uva", "Aceituna", "Mango",
         "Cacao", "Palma Aceitera", "Quinua")
LLEGA = ("papa", "cebolla", "limon", "tomate", "zanahoria")
BASE = 12 * 1950
N = 12 * 77
#: El mes que corre es el primero: a 6 y 9 meses desde enero son junio y setiembre, hasta donde llega la tabla del ENFEN.
HORIZONTES = (6, 9)
#: Con cuántos años se dice lo usual, y cuántos hacen falta. Cuántos meses antes del que se pronostica cuentan para el calor.
ANIOS, MINIMO, CALOR = 5, 3, 5
VENTANAS = {"2016 y 2017": (2016, 2017), "2023 y 2024": (2023, 2024), "2026": (2026, 2026)}
#: Cuántos casos de «no pasa nada» pesa lo aprendido, y con cuántos casos se empieza a aprender.
FRENA, EMPIEZA, VECINOS = 24, 24, 5
GANA, SUERTE = 5, 95
#: Qué parte quitaría cada grado, para decir cuánto se alcanzaría a ver. Cero: cuántas veces pasaría uno que no sirve. Los dos últimos se agregaron después de ver que con 10 % no alcanzaba.
DANOS = (0.0, 0.02, 0.05, 0.1, 0.2, 0.3)


def mes(anio: int, m: int) -> int:
    return 12 * anio + m - 1 - BASE


class Serie(NamedTuple):
    """Un valor por mes desde enero de 1950. ``atraso``: el primer día de un mes se conoce hasta ``atraso`` meses antes. ``suma``: toneladas; si no, logaritmo de un precio."""

    nombre: str
    valor: np.ndarray
    atraso: int
    suma: bool


# --- Los datos -------------------------------------------------------------------------------------------------------------

def _por_mes(doc: dict) -> dict[str, np.ndarray]:
    """El BCRP las devuelve en otro orden que el pedido, y los meses también: se leen por su nombre."""
    nombres, salen = [s["name"] for s in doc["config"]["series"]], {}
    for p in doc["periods"]:
        corto, _, anio = p["name"].partition(".")
        cual = mes(int(anio), MESES.index(corto) + 1)
        for nombre, v in zip(nombres, p["values"]):
            salen.setdefault(nombre, np.full(N, np.nan))[cual] = np.nan if v == "n.d." else float(v)
    return salen


def _del_bcrp(ruta: Path) -> dict[str, np.ndarray]:
    salen = {}
    for doc in json.loads(ruta.read_text(encoding="utf-8")):
        salen |= _por_mes(doc)
    if faltan := [x for x in (COMIDA, SIN_COMIDA, *(COSECHA + c for c in (*MESA, *OTROS))) if x not in salen]:
        raise DatosNoSirven(f"el BCRP no trae {faltan[0]}")
    return salen


def icen(ruta: Path) -> np.ndarray:
    """El de la costa, ya corregido por el IGP."""
    salen = np.full(N, np.nan)
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        if linea.strip() and not linea.startswith("%"):
            anio, m, v = linea.split()
            salen[mes(int(anio), int(m))] = float(v)
    return salen


def _toneladas(carpeta: Path) -> Iterator[Serie]:
    """Las que llegaron al Gran Mercado en cada mes entero: las de EMMSA hasta 2018 y las del SIEA después son una sola serie."""
    series = {f"ingreso.{a}" for a in LLEGA}
    filas = [*largo.toneladas(carpeta, series), *solo(carpeta / "siea-ingreso.csv.gz", series)]
    for s in sorted(series):
        suma, dias = np.zeros(N), np.zeros(N)
        for serie, _, dia, valor, *_ in filas:
            if serie == s:
                suma[mes(dia.year, dia.month)] += valor
                dias[mes(dia.year, dia.month)] += 1
        yield Serie(s, np.where(dias >= 20, suma / np.maximum(dias, 1), np.nan), 1, True)


def lee(carpeta: Path) -> tuple[dict[str, list[Serie]], np.ndarray]:
    """Las cuatro preguntas, y el índice de la costa."""
    d = _del_bcrp(carpeta / "bcrp-mes.json")
    comida = np.full(N, np.nan)
    hay = np.isfinite(d[COMIDA]) & np.isfinite(d[SIN_COMIDA])
    comida[hay] = np.cumsum(np.log1p(d[COMIDA][hay] / 100)) - np.log(d[SIN_COMIDA][hay])
    return {"lo que cuesta la comida fresca": [Serie("comida", comida, 1, False)],
            "cosecha de papa, cebolla, tomate y limón": [Serie(c, d[COSECHA + c], 3, True) for c in MESA],
            "cosecha de otros 17": [Serie(c, d[COSECHA + c], 3, True) for c in OTROS],
            "lo que llega a Lima": [*_toneladas(carpeta)]}, icen(carpeta / "icen.txt")


# --- Lo usual y los modelos ------------------------------------------------------------------------------------------------

def _atras(v: np.ndarray, cuantos: int) -> np.ndarray:
    return np.concatenate([np.full(cuantos, np.nan), v[:-cuantos]]) if cuantos else v


def _media(v: np.ndarray, cuantos: int) -> np.ndarray:
    """De cada mes, el promedio de ese y los de antes. Si falta uno, nada."""
    return np.mean([_atras(v, n) for n in range(cuantos)], axis=0)


def lo_usual(v: np.ndarray) -> np.ndarray:
    """De cada mes, la mediana de ese mes en los cinco años de antes."""
    antes = np.stack([_atras(v, 12 * n) for n in range(1, ANIOS + 1)])
    hay, sale = np.isfinite(antes).sum(0), np.full(N, np.nan)
    sale[hay >= MINIMO] = np.nanmedian(antes[:, hay >= MINIMO], axis=0)
    return sale


def se_aparta(s: Serie) -> np.ndarray:
    """Cuánto se apartó cada mes de lo usual. Las toneladas, en partes de un mes promedio; los precios, en logaritmo."""
    u = lo_usual(s.valor)
    return (s.valor - u) / _media(u, 12) if s.suma else s.valor - u


class Casos(NamedTuple):
    """De una serie, a un horizonte: cada fila es un mes que se pronostica. ``de_antes``: lo que se apartaba en los últimos 3 y 12 meses conocidos. ``calor``: el de los meses que siguen, y
    ``calido``, el mismo sin contar el frío. Los dos, contra el de esos mismos meses en los años con que se dice lo usual: si entonces también hubo Niño, lo usual ya lo trae."""

    se_aparto: np.ndarray
    de_antes: np.ndarray  # (mes, 2)
    calor: np.ndarray
    calido: np.ndarray
    sabido: int  # cuántos meses antes del que se pronostica termina lo que se sabe


def _le_toca(s: Serie) -> np.ndarray:
    """Qué parte de un mes promedio suele traer cada mes: el calor quita de lo que iba a haber, y en un mes sin cosecha no quita nada."""
    u = lo_usual(s.valor)
    return u / _media(u, 12) if s.suma else np.ones(N)


def casos_de(s: Serie, h: int, calor: np.ndarray) -> Casos:
    return casos(se_aparta(s), s.atraso, h, calor, _le_toca(s))


def casos(aparta: np.ndarray, atraso: int, h: int, calor: np.ndarray, le_toca: np.ndarray | float = 1.0) -> Casos:
    """Si en esos meses falta alguno, no se sabe que se apartara: cero."""
    sabido = h - 1 + atraso
    return Casos(aparta, np.nan_to_num(np.stack([_atras(_media(aparta, n), sabido) for n in (3, 12)], axis=1)), *(le_toca * (x - lo_usual(x)) for x in (calor, np.maximum(calor, 0))), sabido)


def _frenada(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Mínimos cuadrados con ``FRENA`` casos más en que no pasa nada."""
    escala = np.sqrt((x ** 2).mean(0)) + 1e-9
    z = x / escala
    return np.linalg.solve(z.T @ z + FRENA * np.eye(z.shape[1]), z.T @ y) / escala


def _pesos(c: Casos, t: int, x: np.ndarray) -> np.ndarray:
    """Con los meses que ya se sabían cuando se pronosticó ``t``. Con pocos, ceros: dice lo usual."""
    hasta = t - c.sabido + 1
    van = np.isfinite(c.se_aparto[:hasta]) & np.isfinite(x[:hasta]).all(1)
    return _frenada(x[:hasta][van], c.se_aparto[:hasta][van]) if van.sum() >= EMPIEZA else np.zeros(x.shape[1])


def _aprende(c: Casos, t: int, x: np.ndarray) -> float:
    return float(x[t] @ _pesos(c, t, x))


def usual(c: Casos, t: int) -> float:
    return 0.0


def sigue(c: Casos, t: int) -> float:
    return float(c.de_antes[t, 0])


def arrastra(c: Casos, t: int) -> float:
    """La parte de lo que ya se apartaba que suele quedar."""
    return _aprende(c, t, c.de_antes)


def recta(c: Casos, t: int) -> float:
    return _aprende(c, t, np.column_stack([c.de_antes, c.calor]))


def calido(c: Casos, t: int) -> float:
    """El frío no cuenta."""
    return _aprende(c, t, np.column_stack([c.de_antes, c.calido]))


def parecidos(c: Casos, t: int) -> float:
    """A lo que arrastra le suma lo que pasó en los cinco meses más parecidos en calor, de esa época del año. Son pocos: pesan cinco contra tres en que no pasa nada."""
    b = _pesos(c, t, c.de_antes)
    sobra = (c.se_aparto - c.de_antes @ b)[:t - c.sabido + 1]
    suyos = np.flatnonzero(np.isfinite(sobra) & np.isfinite(c.calor[:len(sobra)]) & np.isin((np.arange(len(sobra)) - t) % 12, (0, 1, 11)))
    elegidos = suyos[np.argsort(np.abs(c.calor[suyos] - c.calor[t]), kind="stable")[:VECINOS]]
    return float(c.de_antes[t] @ b + sobra[elegidos].sum() / (VECINOS + 3))


SIMPLES: dict[str, Callable[[Casos, int], float]] = {"usual": usual, "sigue": sigue, "arrastra": arrastra}
MODELOS: dict[str, Callable[[Casos, int], float]] = {"recta": recta, "calido": calido, "parecidos": parecidos}


def como_hoy(indice: np.ndarray, h: int) -> np.ndarray:
    """El calor de los meses que siguen si el índice se quedara en el último que se conocía, el de dos meses antes: lo que se puede decir sin ningún pronóstico."""
    return _atras(indice, h + 1)


# --- El examen -------------------------------------------------------------------------------------------------------------

def meses_del_examen(indice: np.ndarray, series: Sequence[Serie]) -> np.ndarray:
    """Los de las tres ventanas en que se sabe el índice y de alguna cuánto se apartó."""
    todos = [mes(a, m) for de, hasta in VENTANAS.values() for a in range(de, hasta + 1) for m in range(1, 13)]
    hay = np.isfinite([se_aparta(s) for s in series]).any(0) & np.isfinite(indice)
    return np.array([t for t in todos if hay[t]])


def fallas(series: Sequence[Serie], cuales: dict[str, Callable], h: int, calor: np.ndarray, meses: np.ndarray) -> dict[str, np.ndarray]:
    """De cada regla y cada mes, cuánto falló en promedio de sus series."""
    todos = [casos_de(s, h, calor) for s in series]
    return {n: np.array([np.nanmean([abs(f(c, t) - c.se_aparto[t]) for c in todos]) for t in meses]) for n, f in cuales.items()}


class Nota(NamedTuple):
    modelo: str
    horizonte: int
    contra: str
    ventaja: Ventaja
    por_ventana: dict[str, float]
    suerte: float  # cuántas de cada 100 veces gana menos con el índice de otros años

    @property
    def cumple(self) -> bool:
        return 100 * self.ventaja.valor >= GANA and self.ventaja.li95 > 0 and min(self.por_ventana.values()) >= 0 and self.suerte >= SUERTE


def _gana(suya: np.ndarray, rival: np.ndarray) -> float:
    return 1 - float(suya.mean() / rival.mean())


def _por_ventana(meses: np.ndarray, suya: np.ndarray, rival: np.ndarray) -> dict[str, float]:
    anio = (meses + BASE) // 12
    return {n: round(100 * _gana(suya[van], rival[van]), 1) for n, (de, a) in VENTANAS.items() if (van := (anio >= de) & (anio <= a)).any()}


def girados(indice: np.ndarray) -> Iterator[np.ndarray]:
    """El índice de otros años, con su misma estación y sus mismas rachas: lo que ganaría un modelo por azar."""
    hay = np.where(np.isfinite(indice), indice, 0.0)
    return (np.roll(hay, 12 * n) for n in range(4, 74))


def _notas(series: Sequence[Serie], calor: np.ndarray, h: int, meses: np.ndarray, azar: Sequence[dict[str, np.ndarray]] = ()) -> list[Nota]:
    """Contra la regla simple que menos falla en estos mismos meses: la más difícil de ganar."""
    simples, suyas = (fallas(series, cuales, h, calor, meses) for cuales in (SIMPLES, MODELOS))
    contra = min(simples, key=lambda n: simples[n].mean())
    return [Nota(n, h, contra, ventaja(f, simples[contra]), _por_ventana(meses, f, simples[contra]), 100 * float(np.mean([a[n].mean() > f.mean() for a in azar])) if azar else 100.0)
            for n, f in suyas.items()]


def examina(series: Sequence[Serie], indice: np.ndarray, h: int) -> tuple[list[Nota], list[Nota]]:
    """Con el índice que de verdad hubo, y con el último que se conocía ese día. Esta segunda es solo para saberlo: no se gira, y sin esa prueba no cumple."""
    meses = meses_del_examen(indice, series)
    azar = [fallas(series, MODELOS, h, _media(x, CALOR), meses) for x in girados(indice)]
    return _notas(series, _media(indice, CALOR), h, meses, azar), [x._replace(suerte=float("nan")) for x in _notas(series, como_hoy(indice, h), h, meses)]


def con_dano(s: Serie, calor: np.ndarray, parte: float) -> Serie:
    """La misma serie, si cada grado de calor en la costa quitara esa parte de la cosecha o subiera en esa parte el precio."""
    quita = parte * np.maximum(calor, 0)
    return s._replace(valor=s.valor * np.maximum(1 - quita, 0.05) if s.suma else s.valor + quita)


def se_veria(series: Sequence[Serie], indice: np.ndarray, parte: float, cada: int = 5) -> float:
    """De 100 veces, en cuántas algún modelo cumpliría en los dos plazos si el calor hiciera ese daño: dice si un «no» quiere decir que no hay, o que no se alcanza a ver. Se pone el daño con el
    índice de otros años. Con ``parte`` 0, cuántas pasaría uno que no sirve. No pide la prueba de los giros, que aquí tendría que hacerse dentro de otra."""
    pasan = []
    for x in [*girados(indice)][::cada]:
        calor = _media(x, CALOR)
        danadas = [con_dano(s, calor, parte) for s in series]
        pasan.append(bool(ganan([y for h in HORIZONTES for y in _notas(danadas, calor, h, meses_del_examen(indice, danadas))])))
    return 100 * float(np.mean(pasan))


def ganan(notas: Sequence[Nota]) -> list[str]:
    """Los que cumplen a los seis meses y también a los nueve."""
    return [n for n in MODELOS if all(any(x.cumple for x in notas if (x.modelo, x.horizonte) == (n, h)) for h in HORIZONTES)]


# --- Las órdenes -----------------------------------------------------------------------------------------------------------

def trae(carpeta: Path) -> None:
    """De diez en diez, que es lo que admite el BCRP."""
    import httpx

    from enso.nombre import UA
    from enso.red_publica import only_public
    with only_public(httpx.Client(timeout=60, headers={"User-Agent": UA})) as cliente:
        docs = [cliente.get(API.format("-".join(CODIGOS[n:n + 10]))).raise_for_status().json() for n in range(0, len(CODIGOS), 10)]
    (carpeta / "bcrp-mes.json").write_text(json.dumps(docs, ensure_ascii=False), encoding="utf-8")


def _renglon(x: Nota) -> str:
    v, suerte = x.ventaja, "" if np.isnan(x.suerte) else f"  más que {x.suerte:.0f} de 100 giros"
    return f"    {x.horizonte} meses  {x.modelo:10s} {100 * v.valor:+6.1f} % contra {x.contra:8s} [{100 * v.li95:+.1f}, {100 * v.ls95:+.1f}]  {x.por_ventana}{suerte}{'  CUMPLE' if x.cumple else ''}"


def _dice(nombre: str, notas: Sequence[Nota]) -> None:
    print(f"  {nombre}")
    print("\n".join(map(_renglon, notas)))
    print("    PASA: " + ", ".join(g) if (g := ganan(notas)) else "    NO PASA ninguno en los dos plazos", flush=True)


def main(argv: Sequence[str]) -> int:
    if len(argv) != 2 or argv[0] not in ("baja", "examen"):
        print(__doc__)
        return 2
    if argv[0] == "baja":
        trae(Path(argv[1]))
        return 0
    preguntas, indice = lee(Path(argv[1]))
    for nombre, series in preguntas.items():
        print(f"\n{nombre}: {len(meses_del_examen(indice, series))} meses")
        for de_que, notas in zip(("Con el índice que de verdad hubo", "Con el último que se conocía"), zip(*(examina(series, indice, h) for h in HORIZONTES))):
            _dice(de_que, [x for l in notas for x in l])
        print("  Si cada grado hiciera este daño, se vería: " + ", ".join(f"{100 * p:.0f} % en {se_veria(series, indice, p):.0f} de 100" for p in DANOS), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
