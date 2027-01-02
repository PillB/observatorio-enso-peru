"""Cuántos datos pide una red: la misma red, entrenada con menos alimentos o con menos semanas, los mismos 104 lunes.

    python -m enso.cadenas.pronostico_curva corre DATOS CORRIDAS precio-mayor [brazo…]
    python -m enso.cadenas.pronostico_curva compara DATOS CORRIDAS precio-mayor INTENTOS

Un brazo cambia solo de qué filas aprende: los rasgos del mercado se calculan siempre con todos los alimentos. Los cinco que llevan nota están en todos los
brazos. Las semanas que deciden cuándo parar son las mismas para todos. No elige modelos ni abre el examen: dice si más datos del mismo tipo ayudarían.
"""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np

from . import pronostico_banco as banco
from . import pronostico_ajusta as ajustado
from . import pronostico_difusion as difusion
from . import pronostico_energia as energia
from . import pronostico_gan as gan
from . import pronostico_inventa as inventa
from . import pronostico_red as chica
from .pronostico_bases import ANIO, BASES, Modelo, Pregunta
from .pronostico_clasicos import CLASICOS
from .pronostico_cuestiones import ARCHIVOS, pregunta
from .pronostico_panel import Tabla, Uso, Vista, solo
from .pronostico_rasgos import desde_z, filas

SEMILLAS = 3
#: Con qué azar se sortean los alimentos que entran. Uno solo: los grupos van uno dentro del otro.
SORTEO = 20270102


class Brazo(NamedTuple):
    """``alimentos`` y ``semanas``: cuántos; ``None`` es todos. ``forma``: la red chica, la grande o la GAN."""

    alimentos: Optional[int] = None
    semanas: Optional[int] = None
    forma: str = "chica"


#: Las que aprendieron antes de alimentos inventados (``pronostico_inventa.py``), sin ver lo de verdad y viéndolo después.
INVENTADAS = ("inventada", "inventada-real")
_FORMAS = {**{n: Brazo(forma=n) for n in INVENTADAS}, "grande": Brazo(forma="grande"), "gan": Brazo(forma="gan"), "gan-52": Brazo(semanas=52, forma="gan"), "difusion": Brazo(forma="difusion"),
           "energia": Brazo(forma="energia")}
BRAZOS = {
    "precio-mayor": {"todo": Brazo(), **{f"alimentos-{n}": Brazo(n) for n in (5, 15, 45)}, **{f"semanas-{n}": Brazo(None, n) for n in (26, 52)}, **_FORMAS},
    "ingreso": {"todo": Brazo(), **{f"alimentos-{n}": Brazo(n) for n in (5, 15)}, **{f"semanas-{n}": Brazo(None, n) for n in (26, 52, 104, 208)}, **_FORMAS},
}
_hechas: dict[tuple, list] = {}


def elegidos(alimentos: list[str], objetivos: int, cuantos: Optional[int]) -> np.ndarray:
    """Cuáles entran: los objetivos primero y, de los demás, los que salen sorteados por su nombre, así el grupo no depende del orden ni de quién más haya."""
    if cuantos is None:
        return np.ones(len(alimentos), bool)
    azar = {a: np.random.default_rng([SORTEO, *a.encode()]).random() for a in alimentos[objetivos:]}
    van = {*alimentos[:objetivos], *sorted(azar, key=azar.__getitem__)[:max(0, cuantos - objetivos)]}
    return np.array([a in van for a in alimentos])


def parte(t: chica._Lote, corte: int, p: Pregunta, brazo: Brazo, van: np.ndarray) -> tuple[chica._Lote, chica._Lote]:
    """Con qué ajusta y con qué decide cuándo parar. Lo segundo no cambia con las semanas del brazo."""
    saltos = np.array(p.horizontes)
    conocidas = t._replace(z=np.where(t.semana[..., None] + saltos <= corte, t.z, np.nan))
    sirve = np.isfinite(conocidas.z).any(-1) & (t.semana >= ANIO) & van[:, None]
    hasta = corte - chica.PRUEBA - 2 * saltos.max()
    desde = ANIO if brazo.semanas is None else hasta - brazo.semanas + 1
    ajusta = sirve & (t.semana <= hasta) & (t.semana >= desde)
    return chica._filas_de(conocidas, ajusta), chica._filas_de(conocidas, sirve & (t.semana > corte - chica.PRUEBA - saltos.max()))


_ENTRENA = {"chica": chica._entrena, "grande": partial(chica._entrena, hace=gan.grande), "gan": gan.entrena, "difusion": difusion.entrena, "energia": energia.entrena}


def _redes(t: chica._Lote, corte: int, p: Pregunta, brazo: Brazo, van: np.ndarray, desde: int, pesos: Optional[Path]) -> list:
    """Se guardan por la fecha del corte: dentro de una corrida los datos son los mismos. La que solo vio lo inventado no se vuelve a entrenar."""
    if brazo.forma == "inventada":
        return list(inventa.carga(pesos))
    clave = (p, brazo, desde + corte)
    if clave not in _hechas:
        ajusta, prueba = parte(t, corte, p, brazo, van)
        entrena = partial(inventa.afina, pesos) if brazo.forma == "inventada-real" else _ENTRENA[brazo.forma]
        _hechas[clave] = [entrena(chica._tensores(ajusta), chica._tensores(prueba), p.niveles, s) for s in range(SEMILLAS)]
    return _hechas[clave]


def _pronostica(brazo: Brazo, pesos: Optional[Path], vista: Vista, p: Pregunta) -> np.ndarray:
    import torch

    torch.set_num_threads(1)
    f, cuantos = filas(vista, p, "P"), len(p.objetivos)
    t, ultima = chica._todo(f), f.z.shape[1] - 1
    corte = ultima - (vista.primera + ultima) % chica.CADA
    redes = _redes(t, corte, p, brazo, elegidos(f.alimentos, cuantos, brazo.alimentos), vista.primera, pesos)
    hoy = chica._tensores(chica._filas_de(t, (t.semana == ultima) & (np.arange(len(f.alimentos))[:, None] < cuantos)))
    with torch.no_grad():
        z = np.mean([r(*hoy[:2]).numpy() for r in redes], axis=0)
    return desde_z(f, z.astype(float), cuantos)


def corta(carpeta: Path, grupo: str) -> Tabla:
    """Desde 2019, y solo lo suyo: el juego P no mira otra cosa."""
    from .pronostico_rivales import _series

    ruta = carpeta / ARCHIVOS[grupo]
    return Tabla(solo(ruta, _series(ruta)), Uso.ELEGIR)


def tabla(carpeta: Path, grupo: str) -> Tabla:
    """La de los brazos: las toneladas, con su historia desde 2012."""
    from .pronostico_rivales import tabla_larga

    return tabla_larga(carpeta) if grupo == "ingreso" else corta(carpeta, grupo)


def modelos(grupo: str, pesos: Optional[Path] = None) -> dict[str, Modelo]:
    """Los brazos y las reglas simples a las que hay que ganarles. ``pesos``: lo que aprendieron las que empiezan por lo inventado."""
    return {**{n: m for n, m in {**BASES, **CLASICOS}.items() if n in ("ultimo-dia", "arima")}, **{n: partial(_pronostica, b, pesos) for n, b in BRAZOS[grupo].items()},
            **(ajustado.MODELOS if grupo == "ingreso" else {})}


def corre(carpeta: Path, corridas: Path, grupo: str, nombres: list[str], procesos: int = 4) -> None:
    from .pronostico_rivales import guarda

    pesos = corridas / "pesos" / f"{grupo}.pt"
    t, todos = tabla(carpeta, grupo), modelos(grupo, pesos)
    if not pesos.exists() and {*INVENTADAS} & {*(nombres or todos)}:
        inventa.aprende(grupo, pregunta(grupo), pesos)
    for n in nombres or todos:
        # La regla simple, con su historia de siempre: con la larga, ``arima`` pierde 3,6 % más y cualquiera le ganaría.
        suya = t if n in {*BRAZOS[grupo], *ajustado.MODELOS} else corta(carpeta, grupo)
        guarda(corridas, grupo, n, banco.repite(suya, {n: todos[n]}, banco.origenes(), pregunta(grupo), procesos))


# --- Hasta dónde llega la curva --------------------------------------------------------------------------------------------

POTENCIAS = np.arange(0.1, 2.01, 0.05)


def curva(semanas: np.ndarray, perdida: np.ndarray) -> tuple[float, float, float]:
    """``perdida = a + b·semanas^(-c)`` con ``a`` y ``b`` que no bajan de cero. ``b`` en cero: más semanas no ayudan. Con pocos puntos, ``c`` sale de probarlas todas."""
    mejor = (float("inf"), (float(perdida.mean()), 0.0, 1.0))
    for c in POTENCIAS:
        x = semanas ** -c
        b = max(0.0, float(np.cov(x, perdida, bias=True)[0, 1] / x.var()))
        a = float(perdida.mean() - b * x.mean())
        if a < 0:
            a, b = 0.0, float((x @ perdida) / (x @ x))
        error = float(((a + b * x - perdida) ** 2).sum())
        if error < mejor[0]:
            mejor = error, (a, b, float(c))
    return mejor[1]


def hacen_falta(semanas: np.ndarray, perdida: np.ndarray, meta: float) -> float:
    """Con cuántas semanas la curva llega a la ``meta``. Infinito si no llega nunca."""
    a, b, c = curva(semanas, perdida)
    return float("inf") if a >= meta or b == 0 else float((b / (meta - a)) ** (1 / c))


def hasta_donde(semanas: np.ndarray, lunes: np.ndarray, rival: np.ndarray, meta: float = 0.95, veces: int = 1000) -> dict:
    """``lunes``: (brazo, lunes). Lo medido y lo que sale al remuestrear los lunes en bloques de 8."""
    from .pronostico_notas import BLOQUE, _bloques

    una = hacen_falta(semanas, lunes.mean(1), meta * rival.mean())
    otras = np.array([hacen_falta(semanas, lunes[:, k].mean(1), meta * rival[k].mean()) for k in _bloques(lunes.shape[1], veces, BLOQUE, 0)])
    return {"semanas": una, "nunca": float(np.isinf(otras).mean()), "rango80": [float(x) for x in np.quantile(otras, [0.1, 0.9], method="nearest")]}


def compara(carpeta: Path, corridas: Path, grupo: str, intentos: Path) -> None:
    from .pronostico_rivales import con_rango, lee

    t = corta(carpeta, grupo).solo_de(pregunta(grupo).objetivos)
    c = con_rango(lee(corridas, grupo), t, grupo, banco.RIVAL[grupo])
    registro = banco.Registro(intentos, "Redes profundas", f"{grupo}: cuántos datos pide una red", "curva de aprendizaje, revision/profundo-diseno.md; solo informa")
    print(banco.muestra(banco.resultados(c, t, banco.RIVAL[grupo] + (banco.CORRIGE if grupo == "precio-mayor" else banco.PROPIO), registro)))
    lunes = banco.por_lunes(banco.pon_notas(c, t).perdida)
    np.savez(corridas / f"{grupo}-lunes.npz", modelos=c.modelos, perdida=lunes)


def main(argv: list[str]) -> int:
    if len(argv) < 4 or argv[0] not in ("corre", "compara") or argv[3] not in BRAZOS:
        print(__doc__)
        return 2
    carpeta, corridas, grupo = Path(argv[1]), Path(argv[2]), argv[3]
    if argv[0] == "corre":
        corre(carpeta, corridas, grupo, argv[4:])
    else:
        compara(carpeta, corridas, grupo, Path(argv[4]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
