"""La competencia de cada semana: los candidatos vuelven a aprender con todo lo sabido y se comparan con el que está en uso y con repetir el último precio.

Aquí ningún modelo guarda lo que aprendió: cada lunes aprende otra vez desde cero, con lo publicado antes de ese lunes. Por eso la nota de un lunes siempre sale de
semanas que ese modelo no vio. Falta otra cosa: que tampoco las haya visto quien escribió la receta. Para eso cada pregunta dice ``desde`` qué lunes cuenta. Uno cuyo
examen no se ha corrido cuenta desde 2027: calificarlo antes sería abrir el examen.

Este programa pone notas y **no decide**. Decide la validación, con lo que queda aquí: ``notas.json``, con la pérdida de cada lunes, y ``detalle-*.csv``, con cada
pronóstico y lo que pasó, para volver a sacar las notas con otro código. Están todos, también los que pierden. La pérdida es la media de siete cuantiles sobre la
referencia; la validación usa el doble, que es la misma medida.

**Con la carpeta de la rama de datos** sabe qué firma sigue viva y pone nota además a lo que cada sello dijo de verdad (``sellados``). Es lo único que nadie pudo ajustar después: si no coincide con lo que
sale al repetir ese lunes, cambió el código o la fuente corrigió un dato.

Uso, desde ``python/``, con el lunes en que se hace::

    python -m enso.cadenas.pronostico_reentrena CARPETA CARPETA_DE_SALIDA 2027-01-11 [CARPETA_DE_LA_RAMA]
"""

from __future__ import annotations

import json
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple, Optional, Sequence

import numpy as np

from . import pronostico_banco as banco
from .pronostico_bases import Pregunta
from .pronostico_cuestiones import corrida, pregunta, tabla
from .pronostico_notas import CON_NOTA
from .pronostico_panel import DatosNoSirven, Tabla, Uso, Vista, semana_de
from .pronostico_publica import firmas_de, prueba_de
from .pronostico_sello import DE_AQUI, SE_NIEGA, Firmas, cifra, codigo, el_que_esta, por_grupo

CASO = ("lunes", "alimento", "semana", "real", "regla", "perdida", "en50", "en80", "en90")
#: Cuántos lunes se comparan, como mucho. Son los que pide la validación para aprobar a alguien.
LUNES = 104


class Compiten(NamedTuple):
    desde: date
    ultimo: str
    modelos: tuple[str, ...]


#: Las tres recetas se escribieron con datos hasta 2023 y ya tuvieron su examen. Una nueva cuenta desde el lunes siguiente al día en que se escribió.
COMPITEN = {"precio-mayor": Compiten(date(2024, 1, 22), "ultimo-dia+corrige", ("reciente+corrige",)),
            "ingreso": Compiten(date(2024, 1, 22), "ultimo", ("arima",)),
            "precio-consumidor": Compiten(date(2024, 1, 22), "ultimo-dia+corrige", ("reciente+corrige", "junta+corrige", "brecha+corrige", "brecha-sin-mayorista+corrige"))}


def en_uso(grupo: str, lunes: date, firmas: Firmas = None) -> Optional[str]:
    """El que la validación firmó, si su firma sigue al día."""
    prueba = prueba_de(grupo, lunes, firmas)
    return prueba["modelo"] if prueba["firma"] else None


def _un_modelo(c: banco.Corrida, n: banco.Notas, modelo: str) -> dict:
    k = c.modelos.index(modelo)
    por_alimento = {o[0].split(".")[1]: round(float(np.nanmean(n.en80[k][:, i])), 4) for i, o in enumerate(c.pregunta.objetivos)}
    return {"perdidas": [cifra(x) for x in banco.por_lunes(n.perdida)[k]], "casos": int(np.isfinite(n.perdida[k]).sum()),
            **{r: round(float(np.nanmean(getattr(n, r)[k])), 4) for r in ("en50", "en80", "en90")}, "en80PorAlimento": por_alimento,
            "callo": [f.origen.isoformat() for f in c.fallas if f.modelo == modelo]}


def casos(c: banco.Corrida, n: banco.Notas, sabido: Tabla, reglas: Sequence[str]) -> dict:
    """Uno por lunes, alimento, semana y regla, de las semanas que ya se saben. En columnas: son miles."""
    y, filas = banco.lo_que_paso(sabido.verdad(), c.origenes, c.pregunta), []
    for o, a, h in np.argwhere(np.isfinite(y)):
        caso = [c.origenes[o].isoformat(), c.pregunta.objetivos[a][0].split(".")[1], c.pregunta.horizontes[h], cifra(y[o, a, h])]
        filas += [[*caso, r, cifra(n.perdida[k, o, a, h]), *(int(x[k, o, a, h]) for x in (n.en50, n.en80, n.en90))] for r, k in ((r, c.modelos.index(r)) for r in reglas)]
    return {"columnas": list(CASO), "filas": filas}


def con_respuesta(sabido: Tabla, grupo: str, lunes: Sequence[date]) -> list[date]:
    """Los lunes de los que ya se conoce entera al menos la primera semana."""
    y = banco.lo_que_paso(sabido.verdad(), lunes, pregunta(grupo))
    return [x for x, hay in zip(lunes, np.isfinite(y).any((1, 2))) if hay]


def compite(t: Tabla, grupo: str, lunes: date, firmas: Firmas = None, procesos: int = 4) -> tuple[dict, Optional[banco.Corrida], Tabla]:
    """Las notas de una pregunta con lo que se sabía ese lunes, y con qué rehacerlas."""
    quienes, usa, sabido = COMPITEN[grupo], en_uso(grupo, lunes, firmas), t.sabida(lunes)
    if all(atrasos := [sabido.vista(lunes).atraso(*o) for o in pregunta(grupo).objetivos]):
        raise DatosNoSirven(atrasos[0])
    dice = {"enUso": usa, "ultimo": quienes.ultimo, "desde": quienes.desde.isoformat(), "lunes": [], "modelos": {}}
    van = con_respuesta(sabido, grupo, banco.lunes_entre(quienes.desde, lunes - timedelta(weeks=1)))[-LUNES:]
    if not van:
        return dice, None, sabido
    nombres = [*dict.fromkeys(x for x in (usa, quienes.ultimo, *quienes.modelos) if x)]
    c = banco.desde(corrida(sabido, grupo, van[0], van[-1], nombres, procesos), van[0])
    n = banco.pon_notas(c, sabido)
    return {**dice, "lunes": [x.isoformat() for x in van], "modelos": {m: _un_modelo(c, n, m) for m in nombres},
            "casos": casos(c, n, sabido, nombres)}, c, sabido


# --- Lo que dijo cada sello ------------------------------------------------------------------------------------------------

def _escala(vista: Vista, serie: str, lugar: str, parte: dict) -> float:
    """Cuánto cambió de nivel el índice desde que se selló: la mediana de varios días, para que una corrección de la fuente en uno solo no parezca otro índice."""
    dias, veces = vista.dias(serie, lugar), []
    for dia, antes in parte.get("ultimos", ()):
        d = date.fromisoformat(dia)
        ahora = dias[semana_de(d) - vista.primera, d.weekday()]
        veces += [ahora / antes] if np.isfinite(ahora) else []
    return float(np.median(veces)) if veces else 1.0


def _de_que_hablo(suyas: list[dict], grupo: str) -> Pregunta:
    """Un alimento que ese lunes venía atrasado no se selló."""
    dijo, p = {r["serie"] for r in suyas}, pregunta(grupo)
    return p._replace(niveles=CON_NOTA, objetivos=tuple(o for o in p.objetivos if o[0] in dijo))


def del_sello(sello: dict, grupo: str, sabido: Tabla) -> Optional[banco.Corrida]:
    """Lo que dijo el sello, como una corrida de un solo lunes y en el nivel de hoy."""
    suyas = [r for r in sello["respuestas"] if r["grupo"] == grupo]
    if not suyas:
        return None
    lunes, p, verdad = date.fromisoformat(sello["lunes"]), _de_que_hablo(suyas, grupo), sabido.verdad()
    dijo = {(r["regla"], r["serie"]): _escala(verdad, r["serie"], r["lugar"], r["parteDe"]) * np.array(r["semanas"]) for r in suyas}
    reglas, vista = [*dict.fromkeys(r["regla"] for r in suyas)], sabido.vista(lunes)
    q = np.array([[[dijo[regla, serie] for serie, _ in p.objetivos]] for regla in reglas])
    return banco.Corrida(reglas, [lunes], p, q, np.array([[banco.referencia(vista, o) for o in p.objetivos]]), [])


def sellados(carpeta: Path, tablas: dict[str, Tabla], lunes: date) -> dict[str, dict]:
    """Los casos de los sellos de antes de ``lunes`` que ya tienen respuesta. Un sello que alguien tocó detiene todo."""
    salen = {g: {"lunes": [], "columnas": list(CASO), "filas": []} for g in tablas}
    for sello in (el_que_esta(ruta) for ruta in sorted(carpeta.glob("????-??-??.json")) if ruta.stem < lunes.isoformat()):
        for g, sabido in tablas.items():
            c = del_sello(sello, g, sabido)
            suyos = casos(c, banco.pon_notas(c, sabido), sabido, c.modelos)["filas"] if c else []
            salen[g]["lunes"] += [sello["lunes"]] if suyos else []
            salen[g]["filas"] += suyos
    return salen


def _hace(carpeta: Path, lunes: date, rama: Optional[Path]) -> tuple[dict, dict]:
    """``notas.json``, y lo que salió de cada pregunta para rehacerlas."""
    firmas = firmas_de(rama / "firma.json" if rama else None, lunes)
    calla: dict[str, str] = {}
    hechas = por_grupo(COMPITEN, lambda g: compite(tabla(carpeta, g, Uso.EXAMEN), g, lunes, firmas), calla, DE_AQUI)
    if not hechas:
        raise DatosNoSirven(f"ninguna pregunta tiene datos al día: {calla}")
    de_sellos = sellados(rama / "sellos", {g: sabido for g, (*_, sabido) in hechas.items()}, lunes) if rama else {}
    return {"lunes": lunes.isoformat(), "commit": codigo(), "calla": calla, "preguntas": {g: dice for g, (dice, *_) in hechas.items()}, "sellados": de_sellos}, hechas


def main(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    salida = Path(argv[1])
    try:
        notas, hechas = _hace(Path(argv[0]), date.fromisoformat(argv[2]), Path(argv[3]) if argv[3:] else None)
    except (DatosNoSirven, ImportError, OSError) as exc:
        print(f"::error::No hubo competencia esta semana, y sigue el que está. {type(exc).__name__}: {exc}")
        return SE_NIEGA
    salida.mkdir(parents=True, exist_ok=True)
    for g, (dice, c, sabido) in hechas.items():
        print(f"{g}: {len(dice['lunes'])} lunes, {len(dice['modelos'])} modelos")
        if c is not None:
            banco.guarda_detalle(salida / f"detalle-{g}.csv", c, sabido)
    (salida / "notas.json").write_text(json.dumps(notas, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
