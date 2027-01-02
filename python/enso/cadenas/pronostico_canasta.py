"""Cuánto subirá lo básico en cada departamento: las cuatro semanas que siguen contra las cuatro que terminaron.

De los precios del puesto sale una serie por departamento, ``canasta.<código>``: cuánto cuestan esas cuatro semanas si las cuatro de antes costaron 100. La fila de una
semana es la de las cuatro que terminan en ella. Así un pronóstico «a cuatro semanas» de esa serie es la pregunta, y sirven la misma corrida, las mismas notas y el mismo
rango que se corrige (``pronostico_banco.py``, ``pronostico_rango.py``).

Receta, rivales y qué cuenta como ganar: ``docs/tablero/cadenas/pronostico-canasta.md``, escrito antes de la primera nota.

    python -m enso.cadenas.pronostico_canasta CARPETA INTENTOS
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache, partial
from pathlib import Path
from typing import Iterator, NamedTuple, Sequence

import numpy as np

from . import pronostico_banco as banco
from .efectos_ciudad import ALIMENTOS as FRESCOS
from .pronostico_arboles import AJUSTES, RONDAS, entre
from .pronostico_bases import Modelo, Pregunta
from .pronostico_lineal import elige, limpia, pesos_de, predice
from .pronostico_notas import CON_NOTA, ventaja
from .pronostico_panel import SEMANA, DatosNoSirven, Tabla, Uso, Vista, _filas, lunes_de
from .pronostico_prueba import gana, rangos
from .pronostico_rango import que_corrige, que_corrige_lo_propio
from .pronostico_rasgos import TOPE, de_causa

KILOS = Path(__file__).parents[1] / "data" / "cadenas" / "canasta-kilos.csv"
ARCHIVOS = ("siea-precio-ciudad.csv.gz", "siea-precio-lima.csv.gz")
PUESTO, MAYOR, SERIE = "precio-consumidor", "precio-mayor", "canasta"
#: Lo que la fuente da por envase: cuántos kilos trae. Los mismos de ``alimentos-costo.js``.
ENVASE = {"leche": 0.395, "aceite": 0.83}
#: Cuántas semanas son un mes, cuántas de ellas tienen que traer precio, y qué parte de los básicos tiene que entrar.
MES, CON_PRECIO, ENTRAN = 4, 2, 0.8
#: Con menos casos no se aprende.
FILAS = 500
CORTES = (5, 10)
SIN = "-sin-mayorista"

#: departamento → alimento → lo que se paga al mes por cada sol del precio.
Pesos = dict[str, dict[str, float]]


@lru_cache(maxsize=1)
def pesos() -> Pesos:
    sale: Pesos = defaultdict(dict)
    with open(KILOS, encoding="utf-8", newline="") as f:
        for x in csv.DictReader(f):
            sale[x["departamento"]][x["alimento"]] = float(x["kilos"]) / 12 / ENVASE.get(x["alimento"], 1.0)
    return dict(sale)


def pregunta() -> Pregunta:
    return Pregunta(tuple((f"{SERIE}.{d}", d) for d in sorted(pesos())), horizontes=(MES,))


# --- Del precio de cada alimento a lo que cuestan juntos -------------------------------------------------------------------

def del_mes(semanas: np.ndarray) -> np.ndarray:
    """(..., semana) → la media de esa semana y las tres anteriores, si al menos dos traen precio."""
    relleno = np.concatenate([np.full((*semanas.shape[:-1], MES - 1), np.nan), semanas], -1)
    ventanas = np.lib.stride_tricks.sliding_window_view(relleno, MES, axis=-1)
    hay = np.isfinite(ventanas)
    return np.divide(np.where(hay, ventanas, 0.0).sum(-1), hay.sum(-1), out=np.full(semanas.shape, np.nan), where=hay.sum(-1) >= CON_PRECIO)


def cada_uno(antes: np.ndarray, despues: np.ndarray, pesan: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(ciudad, alimento, semana) → (alimento, semana): lo que se pagaba por cada uno, lo que se paga y si entra en la cuenta. De cada alimento, la ciudad del medio entre las que
    tienen los dos precios: si una entrara o saliera, su diferencia con las otras parecería un cambio. El que no entra va en cero."""
    dos = np.isfinite(antes) & np.isfinite(despues)
    hay = dos.any(0)
    a, b = (np.where(hay, del_medio(np.where(dos, x, np.nan)), 0.0) * pesan[:, None] for x in (antes, despues))
    return a, b, hay


def cambio(antes: np.ndarray, despues: np.ndarray, pesan: np.ndarray, entran: float = ENTRAN) -> np.ndarray:
    """(ciudad, alimento, semana) → cuánto cambió lo que cuestan juntos, en logaritmo. Con pocos alimentos, nada."""
    a, b, hay = cada_uno(antes, despues, pesan)
    a, b, sirve = a.sum(0), b.sum(0), (hay.mean(0) >= entran) & (a.sum(0) > 0)
    return np.log(np.divide(b, a, out=np.full(a.shape, np.nan), where=sirve))


def _antes(x: np.ndarray, n: int) -> np.ndarray:
    return np.concatenate([np.full((*x.shape[:-1], n), np.nan), x[..., :-n]], -1)


def _ciudades(claves: Sequence[tuple[str, str]], departamento: str) -> list[str]:
    """La del departamento y las de provincia: «03» y «0302»."""
    return sorted({lugar for serie, lugar in claves if serie.startswith(PUESTO) and lugar[:2] == departamento})


def del_medio(por: np.ndarray) -> np.ndarray:
    """(ciudad, ...) → la ciudad del medio, entre las que traen precio."""
    sale, hay = np.full(por.shape[1:], np.nan), np.isfinite(por).any(0)
    sale[hay] = np.nanmedian(por[:, hay], axis=0)
    return sale


def _por_ciudad(vista: Vista, departamento: str, alimentos: Sequence[str], de) -> np.ndarray:
    """(ciudad, alimento, semana). ``de`` saca de la vista lo que se quiere de una serie."""
    claves, vacia = set(vista.claves), np.full(len(vista.semanas), np.nan)
    return np.array([[de(vista, f"{PUESTO}.{a}", c) if (f"{PUESTO}.{a}", c) in claves else vacia for a in alimentos] for c in _ciudades(vista.claves, departamento)])


def _semanal(vista: Vista, serie: str, lugar: str) -> np.ndarray:
    return vista.de(serie, lugar)


def resultados(t: Tabla) -> Iterator[tuple[str, str, date, float, date]]:
    """Las filas de ``canasta.*``: cada una se conoce cuando se publicó el último precio que usa, y nunca antes de que termine su semana."""
    verdad = t.verdad()
    sabido = _publicado(t)
    for departamento, kilos in pesos().items():
        mes = del_mes(_por_ciudad(verdad, departamento, list(kilos), _semanal))
        y = cambio(_antes(mes, MES), mes, np.array(list(kilos.values())))
        for k in np.flatnonzero(np.isfinite(y)):
            lunes = lunes_de(int(verdad.semanas[k]))
            yield f"{SERIE}.{departamento}", departamento, lunes, 100 * float(np.exp(y[k])), max(sabido[int(verdad.semanas[k])], lunes + timedelta(days=SEMANA - 1))


def _publicado(t: Tabla) -> dict[int, date]:
    """semana → el día en que se conoció el último precio de un puesto de las ocho semanas que usa su fila."""
    del_puesto = np.array([serie.startswith(PUESTO) for serie, _ in t.claves])[t.clave]
    semana, dia = (t.dia[del_puesto] - lunes_de(0).toordinal()) // SEMANA, t.publicado[del_puesto]
    semanas = np.arange(semana.min(), semana.max() + 1)
    por = np.array([dia[semana == s].max(initial=1) for s in semanas])
    return {int(s): date.fromordinal(int(por[max(0, k + 1 - 2 * MES):k + 1].max())) for k, s in enumerate(semanas)}


def del_puesto(serie: str, lugar: str) -> bool:
    """Los precios del puesto que se leen de cada departamento: sus básicos, que entran en la cuenta, y los frescos, que dicen si su precio se actualiza
    (``pronostico_canasta_quieto.py``). La ronda guarda estos mismos (``ronda.SIEA``)."""
    grupo, _, alimento = serie.partition(".")
    return grupo == PUESTO and lugar[:2] in pesos() and (alimento in FRESCOS or alimento in pesos()[lugar[:2]])


def filas(carpeta: Path, uso: Uso) -> list[tuple]:
    """Los precios de los dos archivos y lo que cuestan juntos en cada departamento."""
    basicos = {a for k in pesos().values() for a in k}
    ciudad, lima = (carpeta / a for a in ARCHIVOS)
    salen = [*_filas(ciudad, del_puesto),
             *_filas(lima, lambda s, lugar: s.split(".", 1)[0] == MAYOR and s.split(".", 1)[1] in basicos and lugar == "lima-mayor")]
    return [*salen, *resultados(Tabla(salen, uso))]


def tabla(carpeta: Path, uso: Uso = Uso.ELEGIR) -> Tabla:
    return Tabla(filas(carpeta, uso), uso)


# --- Lo que se mira un lunes -----------------------------------------------------------------------------------------------

ANIO, MINIMO_MUEVE = 52, 0.005
RASGOS = ("impulso", "mes", "anio", "epoca", "otros", "mayorista")


class Mirada(NamedTuple):
    """(departamento, semana). Todo en veces lo que ese departamento suele moverse, menos ``mueve``, que es ese tamaño."""

    x: np.ndarray  # (departamento, semana, rasgo)
    z: np.ndarray  # lo que pasó en las cuatro semanas siguientes. Lo que no se sabe, nan
    mueve: np.ndarray


def _ultimo_dia(vista: Vista, serie: str, lugar: str) -> np.ndarray:
    """El último precio conocido al terminar cada semana. Uno de hace más de un mes no llega a contar: esa ciudad ya no tiene mes con que compararlo."""
    plano = vista.dias_como_hoy(serie, lugar).reshape(-1)
    cual = np.maximum.accumulate(np.where(np.isfinite(plano), np.arange(len(plano)), -1))[SEMANA - 1::SEMANA]
    return np.where(cual >= 0, plano[cual], np.nan)


def _como_hoy(vista: Vista, serie: str, lugar: str) -> np.ndarray:
    return vista.como_hoy(serie, lugar)


def _media_movil(y: np.ndarray, n: int, pide: int) -> np.ndarray:
    relleno = np.concatenate([np.full((*y.shape[:-1], n - 1), np.nan), y], -1)
    v = np.lib.stride_tricks.sliding_window_view(relleno, n, axis=-1)
    hay = np.isfinite(v)
    return np.divide(np.where(hay, v, 0.0).sum(-1), hay.sum(-1), out=np.full(y.shape, np.nan), where=hay.sum(-1) >= pide)


def _empuja_el_mayorista(vista: Vista, alimentos: Sequence[str], gasta: np.ndarray) -> np.ndarray:
    """Cuánto está el mayorista de Lima de hoy sobre su mes, pesando cada alimento por lo que se gasta en él."""
    claves, vacia = set(vista.claves), np.full(len(vista.semanas), np.nan)
    hoy, mes = (np.array([de(vista, f"{MAYOR}.{a}", "lima-mayor") if (f"{MAYOR}.{a}", "lima-mayor") in claves else vacia for a in alimentos]) for de in (_ultimo_dia, _como_hoy))
    sube = np.log(hoy / del_mes(mes))
    hay = np.isfinite(sube) & np.isfinite(gasta)
    pesan = np.where(hay, gasta, 0.0)
    return np.divide((pesan * np.where(hay, sube, 0.0)).sum(0), pesan.sum(0), out=vacia.copy(), where=pesan.sum(0) > 0)


def _un_departamento(vista: Vista, departamento: str, y: np.ndarray) -> dict[str, np.ndarray]:
    alimentos, pesan = list(pesos()[departamento]), np.array(list(pesos()[departamento].values()))
    hoy, semana = (_por_ciudad(vista, departamento, alimentos, de) for de in (_ultimo_dia, _como_hoy))
    mes = del_mes(semana)
    return {"impulso": cambio(mes, hoy, pesan), "mes": cambio(_antes(mes, MES), mes, pesan), "anio": cambio(_media_movil(semana, ANIO, ANIO // 2), mes, pesan),
            "epoca": _de_la_epoca(y), "mayorista": _empuja_el_mayorista(vista, alimentos, del_medio(mes) * pesan[:, None])}


def _de_la_epoca(y: np.ndarray) -> np.ndarray:
    """Lo que cambió en esas mismas cuatro semanas en los años anteriores, con una semana de juego a cada lado."""
    anios = [_antes(y, ANIO * k - MES + lado) for k in range(1, 1 + len(y) // ANIO) for lado in (-1, 0, 1)]
    if not anios:
        return np.full(len(y), np.nan)
    v = np.array(anios)
    hay = np.isfinite(v)
    return np.divide(np.where(hay, v, 0.0).sum(0), hay.sum(0), out=np.full(len(y), np.nan), where=hay.any(0))


def mira(vista: Vista) -> Mirada:
    departamentos = sorted(pesos())
    y = np.array([np.log(vista.de(f"{SERIE}.{d}", d) / 100) for d in departamentos])
    por = [_un_departamento(vista, d, y[k]) for k, d in enumerate(departamentos)]
    crudos = {n: np.array([r[n] for r in por]) for n in por[0]}
    hay = np.isfinite(crudos["impulso"])
    crudos["otros"] = np.broadcast_to(np.where(hay, crudos["impulso"], 0.0).sum(0) / np.maximum(hay.sum(0), 1), y.shape)
    mueve = np.maximum(1.25 * _antes(_media_movil(np.abs(y), ANIO, ANIO // 4), 1), MINIMO_MUEVE)
    despues = np.concatenate([y[:, MES:], np.full((len(y), MES), np.nan)], 1)
    return Mirada(np.stack([crudos[n] for n in RASGOS], -1) / mueve[..., None], despues / mueve, mueve)


# --- Quiénes contestan -----------------------------------------------------------------------------------------------------

def _sale(m: Mirada, z: np.ndarray) -> np.ndarray:
    """De (departamento, cuantil) en veces lo normal a la unidad de la serie. Del que no tiene un año de historia se usa el tamaño del departamento del medio."""
    mueve = np.where(np.isfinite(m.mueve[:, -1]), m.mueve[:, -1], np.nanmedian(m.mueve[:, -1]))
    return 100 * np.exp(z * mueve[:, None])[:, None]


def _filas_utiles(m: Mirada) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    sirve = np.isfinite(m.z) & np.isfinite(m.x[..., 0])
    if sirve.sum() < FILAS:
        raise DatosNoSirven(f"solo {int(sirve.sum())} casos para aprender; hacen falta {FILAS}")
    return m.x[sirve], m.z[sirve], np.broadcast_to(np.arange(m.z.shape[1]), m.z.shape)[sirve]


def _regla(sigue: float, vista: Vista, p: Pregunta) -> np.ndarray:
    """``sigue``: qué parte del impulso de hoy se queda. Con 0, todo vuelve al mes que terminó; con 1, cada precio se queda donde está."""
    m = mira(vista)
    x, z, _ = _filas_utiles(m)
    return _sale(m, sigue * np.nan_to_num(m.x[:, -1, :1]) + np.quantile(z - sigue * x[:, 0], p.niveles))


def _sin(m: Mirada, con_mayor: bool) -> Mirada:
    return m if con_mayor else m._replace(x=m.x[..., [k for k, n in enumerate(RASGOS) if n != "mayorista"]])


def _con(vista: Vista, m: Mirada, causas: Sequence[str]) -> Mirada:
    """Con causas de fuera (``pronostico_canasta_senales.py``): cada una, una serie por departamento, contra lo usual de su propio año. Un departamento puede no tenerla; si
    no le llega a ninguno desde hace un mes, el modelo que la pide no contesta: vacía pasaría por «lo de siempre»."""
    claves, vacia = set(vista.claves), np.full(len(vista.semanas), np.nan)
    for serie in causas:
        ys = np.array([vista.de(serie, d) if (serie, d) in claves else vacia for d in sorted(pesos())])
        if not np.isfinite(ys[:, -MES:]).any():
            raise DatosNoSirven(f"de «{serie}» no hay nada en las últimas {MES} semanas")
        x = [[*de_causa(y, serie).values()] for y in ys]
        m = m._replace(x=np.concatenate([m.x, np.moveaxis(np.array(x), 1, -1)], -1))
    return m


def _lineal(con_mayor: bool, vista: Vista, p: Pregunta, causas: Sequence[str] = ()) -> np.ndarray:
    m = _con(vista, _sin(mira(vista), con_mayor), causas)
    x, z, semana = _filas_utiles(m)
    x, z = limpia(x), np.clip(z, -TOPE, TOPE)
    pena, errores = elige(x, z, semana, MES)
    centro = predice(limpia(m.x[:, -1]), pesos_de(x, z, pena))
    return _sale(m, centro[:, None] + np.quantile(errores, p.niveles))


def _arboles(con_mayor: bool, vista: Vista, p: Pregunta, causas: Sequence[str] = ()) -> np.ndarray:
    import lightgbm as lgb

    m = _con(vista, _sin(mira(vista), con_mayor), causas)
    x, z, _ = _filas_utiles(m)
    datos = lgb.Dataset(x, np.clip(z, -TOPE, TOPE), params={"verbose": -1}, free_raw_data=False)
    return _sale(m, entre(np.stack([lgb.train({**AJUSTES, "alpha": t}, datos, RONDAS).predict(m.x[:, -1]) for t in CON_NOTA], -1), p.niveles))


MODELOS: dict[str, Modelo] = {
    "nada": partial(_regla, 0.0), "ultimo": partial(_regla, 1.0),
    **{n + cual: partial(de, con) for n, de in (("lineal", _lineal), ("arboles", _arboles)) for con, cual in ((True, ""), (False, SIN))}}
SIMPLES = ("nada", "ultimo")
MEDIAS = {"junta": ("ultimo", "lineal", "arboles"), f"junta{SIN}": ("ultimo", f"lineal{SIN}", f"arboles{SIN}")}


# --- Poner nota ------------------------------------------------------------------------------------------------------------

def corre(t: Tabla, lunes: Sequence[date], procesos: int = 4, cuales: Sequence[str] = (*MODELOS, *MEDIAS)) -> banco.Corrida:
    """``cuales``, con los dos anchos. ``ultimo`` va siempre: es lo que se dice donde otro calla."""
    medias = {m: MEDIAS[m] for m in cuales if m in MEDIAS}
    sueltos = dict.fromkeys(["ultimo", *(x for m in cuales for x in medias.get(m, (m,)))])
    c = banco.repite(t, {m: MODELOS[m] for m in sueltos}, lunes, pregunta(), procesos)
    for nombre, suyos in medias.items():
        c = banco.promedia(c, nombre, suyos)
    c, chica = banco.suple(c, "ultimo"), t.solo_de(pregunta().objetivos)
    return banco.desde(banco.une(que_corrige(c, chica), que_corrige_lo_propio(c, chica)))


def girada(t: Tabla, pasos: int = 1) -> Tabla:
    """La misma tabla con el mayorista de cada alimento puesto en otro. Si con ella la ayuda del mayorista es la misma, no venía de ese alimento."""
    return t.girada(lambda serie, _: serie.startswith(MAYOR), pasos)


def pasa(q: np.ndarray, niveles: Sequence[float], corte: float) -> np.ndarray:
    """(..., cuantil) → la probabilidad de subir ``corte`` % o más. Entre cuantiles, en línea recta. Más allá del primero y del último se apaga a la mitad cada vez que
    avanza lo que hay entre los dos últimos: parar en 5 % sería decir que un alza de 10 % pasa una de cada veinte veces, y pasó 4 de 2506."""
    arriba, x = np.log(1 + corte / 100), np.log(q / 100)
    return np.where(arriba > x[..., -1], _cola(arriba, x, niveles), np.where(arriba < x[..., 0], 1 - _cola(-arriba, -x[..., ::-1], niveles),
                                                                          1 - np.apply_along_axis(lambda v: np.interp(arriba, v, niveles), -1, x)))


def _cola(arriba: float, x: np.ndarray, niveles: Sequence[float]) -> np.ndarray:
    """Lo que queda por encima de ``arriba``, que está más allá del último cuantil. Los niveles son parejos a los dos lados."""
    queda, antes = 1 - niveles[-1], 1 - niveles[-2]
    largo = np.maximum(x[..., -1] - x[..., -2], 1e-9) / np.log(antes / queda)
    return queda * np.exp(-np.maximum(arriba - x[..., -1], 0) / largo)


class Aviso(NamedTuple):
    """Qué tan buena es la probabilidad de pasar de un corte: la pérdida (Brier) contra decir siempre la frecuencia conocida ese lunes."""

    modelo: str
    corte: int
    casos: int
    pasaron: int
    brier: float
    ventaja: object


def avisos(c: banco.Corrida, t: Tabla) -> list[Aviso]:
    y = banco.lo_que_paso(t.verdad(), c.origenes, c.pregunta)[..., 0]
    hay, salen = np.isfinite(y), []
    for corte in CORTES:
        paso = np.where(hay, y >= 100 + corte, np.nan)
        siempre = np.array([_frecuencia(t, o, corte) for o in c.origenes])[:, None]
        rival = np.nanmean((paso - siempre) ** 2, 1)
        for k, modelo in enumerate(c.modelos):
            suya = np.nanmean((paso - pasa(c.cuantiles[k, :, :, 0], c.pregunta.niveles, corte)) ** 2, 1)
            salen.append(Aviso(modelo, corte, int(hay.sum()), int(np.nansum(paso)), float(np.nanmean(suya)), ventaja(suya, rival)))
    return salen


def _frecuencia(t: Tabla, origen: date, corte: int) -> float:
    vista = t.vista(origen)
    y = np.array([vista.de(*o) for o in pregunta().objetivos])
    return float((y[np.isfinite(y)] >= 100 + corte).mean())


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    t = tabla(Path(argv[0]))
    c, chica = corre(t, banco.origenes()), t.solo_de(pregunta().objetivos)
    n = banco.pon_notas(c, chica)
    mejor = min((m + banco.CORRIGE for m in SIMPLES), key=lambda m: float(np.nanmean(n.perdida[c.modelos.index(m)])))
    registro = banco.Registro(Path(argv[1]), "Modelos", "costo de lo básico en 19 departamentos, 4 semanas contra 4", "lista cerrada en pronostico-canasta.md")
    filas = banco.resultados(c, chica, mejor, registro)
    print(banco.muestra(filas))
    for f in filas:
        medido = rangos(c, n, f.modelo)
        print(f"{f.modelo:32s} {'GANA' if gana(f, medido) else '    '} {'cumple' if medido['cumple'] else 'no cumple'} {medido['juntos']} {medido['cada']}")
    for a in avisos(c, chica):
        print(f"{a.modelo:32s} {a.corte:3d} % pasaron {a.pasaron} de {a.casos}  Brier {a.brier:.4f} contra decir siempre lo mismo {100 * a.ventaja.valor:+.1f} % [{100 * a.ventaja.li95:+.1f}, {100 * a.ventaja.ls95:+.1f}]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
