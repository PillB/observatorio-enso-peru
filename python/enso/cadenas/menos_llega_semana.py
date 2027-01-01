"""Una semana después de que llega menos de una verdura, ¿cuánto más arriba está su precio al por mayor, por lo menos?

``menos_llega.py`` miró esa misma semana en cinco alimentos y salió «no se ve». Al mirar por qué, se vio que el precio tarda unos cinco días. Como de ahí salió la idea, esos
cinco ya no la pueden probar: aquí se mira en otras 25 verduras. Todo se escribió antes de juntar sus toneladas con sus precios (``docs/tablero/cadenas/metodos.md``, sección 7).

**Es un piso**, por lo mismo que en la primera. Lo que se publica es el más bajo de tres bordes: la cuenta simple; la que solo usa lo que llegó lunes y martes, que salió antes
de saber el precio de la semana; y la simple sin lo que les pasó a todas a la vez.

**Lo más que puede decir es «van juntos».** Una noticia grande que suba el precio y haga esperar a los que mandan daría lo mismo sin que falte nada, y aquí nada la separa:
la lechuga no se guarda en un almacén, pero espera en la tierra. Para decir que una cosa trae la otra haría falta una causa de afuera, como una vía cortada.

**No se suma al pronóstico del precio**, que ya parte del último precio y lleva buena parte de esto adentro.

Uso, desde ``python/``: ``python -m enso.cadenas.menos_llega_semana CARPETA``; con ``antes`` al final, solo lo que se puede saber sin juntar nada. No lee 2026: ese año lo abre quien valida.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .escasez import ALIMENTOS
from .menos_llega import (
    BLOQUES,
    DESDE,
    DIAS,
    FALTA,
    HABILES,
    HASTA,
    LARGO,
    LIMA,
    PISO,
    REZAGOS,
    TOPE,
    VECES,
    Alimento,
    Calendario,
    Cifra,
    Limpio,
    _bloques,
    _centro,
    _descuenta,
    _iguales,
    _pendientes,
    _plano,
    _recorta,
    _sorteados,
    _sumas,
    atras,
    calendario,
    causa,
    con_los_demas,
    corridos,
    de_antes,
    faltas,
    junta,
    limpia,
    por10,
    por_semana_comun,
    semanas_de_crisis,
    ya_faltaba,
)
from .pronostico_panel import Tabla, Uso, lunes_entre, solo

#: Duran menos de cuatro semanas aun en frío: nadie las guarda una semana para esperar mejor precio (Kader, «Postharvest Technology», cap. 4; las que no nombra, con sus parecidas).
NO_SE_GUARDAN = ("aji-fresco", "albahaca", "apio", "arveja-verde", "choclo", "coliflor", "culantro", "espinaca", "haba-grano-verde", "huacatay", "lechuga", "maracuya", "pepinillo", "perejil",
                 "pimiento-fresco", "poro", "vainita")
SE_GUARDAN = ("ajo", "beterraga", "camote", "nabo", "olluco", "rabanito", "yuca", "zapallo")
#: Maduran y se pasan en días aun en la planta: ni en el campo esperan. Choclo, arveja, pepinillo y coliflor, por la guía de cosecha de la Universidad de Georgia; haba y vainita, por parecidas.
SE_PASAN = ("arveja-verde", "choclo", "coliflor", "haba-grano-verde", "pepinillo", "vainita")
VERDURAS = tuple(sorted(NO_SE_GUARDAN + SE_GUARDAN))
#: Los días de la semana que empujan: lunes y martes. A cuántas semanas se mira el precio.
TEMPRANO, DESPUES = 2, 1
#: Una semana es de falta general si les pasó a nueve o más de las 25. Cuántas faltas separadas se piden, cuántas preguntas van, y cuántos aceleradores.
GENERAL, CASOS, PREGUNTAS, CUANTOS = 9, 8, 12, 4
#: La fuerza que necesita lo de lunes y martes para empujar la cuenta (F). Y hasta cuántas semanas después se sigue una falta.
FUERZA, SIGUE = 10, 4
#: Lo que puede pesar todavía la falta vieja a las cuatro semanas, contra la primera, para decir que el precio vuelve. En mundos inventados: 0,19 a 0,44 si vuelve y 0,53 a 0,62 si no vuelve nunca.
VUELVE = 0.5
FALTABA, SOBRA, MUCHAS, NO_DURA = "ya venía faltando", "lo que falta contra lo que sobra", "faltan muchas a la vez", "lo que no se guarda contra lo que se guarda"


class Parte(NamedTuple):
    vale: float
    rango: tuple[float, float]

    def __str__(self) -> str:
        return f"{self.vale:.2f} ({self.rango[0]:.2f} a {self.rango[1]:.2f})"


# --- La cuenta -------------------------------------------------------------------------------------------------------------

def cierre(a: Alimento) -> np.ndarray:
    """Cómo cerró la semana de antes: su último precio contra su promedio. Lo que ya venía subiendo el sábado no es de la falta del lunes."""
    dias = np.log(a.dias_precio[:, :HABILES])
    hay = np.isfinite(dias)
    ultimo = dias[np.arange(len(dias)), HABILES - 1 - hay[:, ::-1].argmax(1)]
    return atras(ultimo - np.log(a.precio), 1)


def descuenta(x: np.ndarray, a: Alimento, desde: int = 1) -> np.ndarray:
    return np.column_stack([_descuenta(x, a, desde), np.nan_to_num(atras(cierre(a), desde - 1))])


def cambia(a: Alimento, cal: Calendario, despues: int = DESPUES) -> np.ndarray:
    """El precio de ``despues`` semanas más tarde contra el de la semana de antes. Si esa semana es de fiesta, no."""
    log = np.log(a.precio)
    return np.where(atras(cal.sirve.astype(float), -despues) == 1, atras(log, -despues) - atras(log, 1), np.nan)


def simple(a: Alimento, cal: Calendario, despues: int = DESPUES) -> Limpio:
    x = causa(a.llega, cal.sirve)
    return limpia(cambia(a, cal, despues), x[:, None], descuenta(x, a), cal)


def temprano(a: Alimento, cal: Calendario) -> Limpio:
    """Empuja solo lo que llegó lunes y martes, contra los lunes y martes de las cuatro semanas de antes: salió sin saber el precio de esta semana."""
    x, z = causa(a.llega, cal.sirve), causa(a.dias_llega[:, :TEMPRANO].sum(1), cal.sirve)
    l = limpia(cambia(a, cal), np.column_stack([x, z]), descuenta(x, a), cal)
    return Limpio(l.semana, l.y, l.x[:, :1], l.x[:, 1:])


def antes(a: Alimento, cal: Calendario) -> Limpio:
    """E2: lo que cambió el precio en las dos semanas **anteriores** a la falta. De lo que se descuenta, lo del precio empieza antes de ellas: si no, saldría cero por álgebra.
    Y se descuenta lo que llegó en cada una de las cuatro de antes: llegar menos que antes también es que antes llegó más, y eso ya había bajado el precio."""
    x, log = causa(a.llega, cal.sirve), np.log(a.precio)
    llego = np.log(np.where(cal.sirve, a.llega, np.nan))
    usual = np.array([np.nanmean(llego[max(0, s - LARGO):s]) if s >= LARGO else np.nan for s in range(len(llego))])
    previas = [np.nan_to_num(atras(llego, n) - usual) for n in range(1, REZAGOS + 2)]
    return limpia(atras(log, 1) - atras(log, 3), x[:, None], np.column_stack([descuenta(x, a, 3), *previas]), cal)


def fuerza(a: Alimento, cal: Calendario) -> float:
    """Cuánto mueve lo de lunes y martes a la semana entera (F). Solo toneladas."""
    l = temprano(a, cal)
    x, z = l.x[:, 0], l.empuja[:, 0]
    explica = (x @ z) ** 2 / (z @ z)
    return float(explica / ((x @ x - explica) / (len(x) - 1)))


def una_semana_vieja(a: Alimento, cal: Calendario, despues: int) -> Limpio:
    """E9: el precio de ``despues`` semanas más tarde, con lo que llegó en cada semana desde la falta, todas contra las mismas cuatro de antes. La primera causa es la falta
    vieja: si el precio sigue a lo que hay en el mercado, con las semanas pesa menos."""
    x = causa(a.llega, cal.sirve)
    with np.errstate(divide="ignore"):
        llego, usual = np.log(np.where(cal.sirve, a.llega, np.nan)), np.log(de_antes(a.llega, cal.sirve))
    cada = [np.clip(atras(llego, -k) - usual, -TOPE, TOPE) for k in range(despues + 1)]
    return limpia(cambia(a, cal, despues), np.column_stack(cada), descuenta(x, a), cal)


def se_olvida(varias: Sequence[Alimento], cal: Calendario) -> list[Cifra]:
    """Lo que pesa la falta vieja a una, dos, tres y cuatro semanas."""
    return [ancha([una_semana_vieja(a, cal, k) for a in varias], cal, _iguales(len(varias), k + 1)) for k in range(1, SIGUE + 1)]


def de_las_otras(varias: Sequence[Alimento], n: int, cal: Calendario) -> Limpio:
    """E3: lo que cambia, en promedio, el precio de las otras 24."""
    x = causa(varias[n].llega, cal.sirve)
    cambio = np.mean([cambia(a, cal) for k, a in enumerate(varias) if k != n], axis=0)
    return limpia(cambio, x[:, None], descuenta(x, varias[n]), cal)


def _pesos_viejos(varias: Sequence[Alimento], cal: Calendario, despues: int, semanas: np.ndarray) -> np.ndarray:
    """Por cada sorteo de semanas, lo que pesa la falta vieja, en promedio."""
    return _sorteados([_sumas(una_semana_vieja(a, cal, despues), len(cal.mes)) for a in varias], semanas)[:, :, 0].mean(1)


def lo_que_queda(varias: Sequence[Alimento], cal: Calendario, veces: int = VECES) -> Parte:
    """E9: cuánto pesa la falta vieja a las cuatro semanas, contra la primera. El rango, con los mismos bloques de semanas para las dos: el más ancho de los de 4, 8 y 13."""
    semanas, rng = len(cal.mes), np.random.default_rng(1)
    def parte(sorteos: np.ndarray) -> np.ndarray:
        return _pesos_viejos(varias, cal, SIGUE, sorteos) / _pesos_viejos(varias, cal, 1, sorteos)
    bordes = np.array([np.quantile(parte(_bloques(largo, semanas, veces, rng)), [0.025, 0.975]) for largo in BLOQUES])
    return Parte(float(parte(np.arange(semanas)[None])[0]), (float(bordes[:, 0].min()), float(bordes[:, 1].max())))


def _student(libres: int) -> float:
    return 1.96 + 2.37 / libres + 2.8 / libres ** 2


def _por_alimento(limpios: Sequence[Limpio], pesa: np.ndarray) -> float:
    """El error que sale de que las verduras no son iguales: cada una contra las de su grupo, que son las que pesan para el mismo lado."""
    w = pesa.sum(1)
    b = np.array([_pendientes(l.empuja.T @ l.x, l.empuja.T @ l.y) @ p / s for l, p, s in zip(limpios, pesa, w)])
    varia = [(len(g) / (len(g) - 1) * (w[g] ** 2 * (b[g] - b[g].mean()) ** 2).sum(), len(g)) for g in (np.flatnonzero(w > 0), np.flatnonzero(w < 0)) if len(g) > 1]
    return _student(min(n for _, n in varia) - 1) * float(np.sqrt(sum(v for v, _ in varia)))


def ancha(limpios: Sequence[Limpio], cal: Calendario, pesa: np.ndarray | None = None) -> Cifra:
    """La cifra, y el rango más ancho entre los de siempre (bloques de semanas y campañas) y el de las verduras."""
    pesa = _iguales(len(limpios), limpios[0].x.shape[1]) if pesa is None else pesa
    c = junta(limpios, cal, pesa)
    b, lado = np.log1p(c.sube / 100) / -np.log(0.9), _por_alimento(limpios, pesa)
    return Cifra(c.sube, (min(c.rango[0], por10(b - lado)), max(c.rango[1], por10(b + lado))))


# --- Sin cada cosa ---------------------------------------------------------------------------------------------------------

def generales(varias: Sequence[Alimento], cal: Calendario) -> np.ndarray:
    return np.sum([causa(a.llega, cal.sirve) <= FALTA for a in varias], axis=0) >= GENERAL


def _solo_en(varias: Sequence[Alimento], cal: Calendario, semanas: np.ndarray) -> float:
    """Las semanas de antes se siguen comparando con todas: solo se deja de contar el caso."""
    ls = [simple(a, cal) for a in varias]
    return _centro([Limpio(l.semana[q], l.y[q], l.x[q]) for l in ls if (q := semanas[l.semana]).any()])


def sin_cada(varias: Sequence[Alimento], cal: Calendario) -> dict[str, float]:
    """E5: sin cada campaña y sin las semanas en que faltaron muchas; la verdura del medio en vez del promedio; cada una con sus toneladas; y solo las semanas de menos."""
    salen = {f"sin {c - 1}-{c}": _solo_en(varias, cal, cal.campania != c) for c in np.unique(cal.campania).tolist()}
    salen["sin las semanas en que faltaron nueve o más"] = _solo_en(varias, cal, ~generales(varias, cal))
    cada = np.array([_centro([simple(a, cal)]) for a in varias])
    toneladas = np.array([np.nanmean(a.llega) for a in varias])
    return {**salen, "la verdura del medio": float(np.median(cada)), "cada una con lo que pesa": float(cada @ toneladas / toneladas.sum()), "solo las semanas de menos": _centro_de_menos(varias, cal)}


def _centro_de_menos(varias: Sequence[Alimento], cal: Calendario) -> float:
    """La frase habla de que llegue menos, y la cuenta usa también las semanas de más."""
    ls = [acelera(a, cal, [causa(a.llega, cal.sirve) < 0]) for a in varias]
    return por10(float(np.mean([_pendientes(l.x.T @ l.x, l.x.T @ l.y).sum() for l in ls])))


def noticia(limpios: Sequence[Limpio]) -> float:
    """De qué tamaño, en %, tendría que ser una noticia distinta cada semana en cada verdura, que suba el precio y haga guardar lo mismo, para que la cifra entera fuera eso."""
    return 100 * float(np.mean([np.sqrt(max(0.0, -(l.x[:, 0] @ l.y)) / len(l.y)) for l in limpios]))


# --- Los aceleradores ------------------------------------------------------------------------------------------------------

def acelera(a: Alimento, cal: Calendario, cuales: Sequence[np.ndarray]) -> Limpio:
    """Lo que llegó, y lo mismo solo en las semanas de cada acelerador. La segunda causa en adelante es cuánto más pesa en ellas."""
    x, d = causa(a.llega, cal.sirve), np.array(cuales, float).T
    return limpia(cambia(a, cal), np.column_stack([x, x[:, None] * d]), np.column_stack([descuenta(x, a), d]), cal)


def aceleradores(alimentos: dict[str, Alimento], cal: Calendario) -> dict[str, Cifra]:
    """Cuánto más sube con cada uno, por cada 10 %. La falta y que falten muchas van en la misma cuenta: de a una se contagian. El cuarto no es de semanas sino de verduras."""
    varias = list(alimentos.values())
    muchas, n = generales(varias, cal), len(varias)
    una = [acelera(a, cal, [ya_faltaba(a, cal)]) for a in varias]
    dos = [acelera(a, cal, [causa(a.llega, cal.sirve) < 0, muchas]) for a in varias]
    grupo = np.array([a in NO_SE_GUARDAN for a in alimentos])
    pesa = np.where(grupo, 1 / grupo.sum(), -1 / (~grupo).sum())[:, None]
    return {FALTABA: _con_azar(una, cal, _iguales(n, 2, 1)), SOBRA: _con_azar(dos, cal, _iguales(n, 3, 1)), MUCHAS: _con_azar(dos, cal, _iguales(n, 3, 2)),
            NO_DURA: _con_azar([simple(a, cal) for a in varias], cal, pesa)}


def _con_azar(limpios: Sequence[Limpio], cal: Calendario, pesa: np.ndarray | None = None) -> Cifra:
    return ancha(limpios, cal, pesa)._replace(p=corridos(limpios, cal, pesa))


# --- Lo que se decide, escrito antes ---------------------------------------------------------------------------------------

def _caminos(varias: Sequence[Alimento], ls: Sequence[Limpio], cal: Calendario) -> dict[str, Cifra]:
    return {"cifra": _con_azar(ls, cal), "lunes y martes": ancha([temprano(a, cal) for a in varias], cal), "sin lo de todas": ancha(por_semana_comun(ls, len(cal.mes)), cal)}


def _lo_quieto(varias: Sequence[Alimento], cal: Calendario) -> dict[str, Cifra]:
    return {"E2": ancha([antes(a, cal) for a in varias], cal), "E3": ancha([de_las_otras(varias, n, cal) for n in range(len(varias))], cal)}


def _grupo(ls: dict[str, Limpio], cuales: Sequence[str], cal: Calendario) -> Cifra:
    return ancha([l for n, l in ls.items() if n in cuales], cal)


def resume(alimentos: dict[str, Alimento], cal: Calendario, crisis: np.ndarray) -> dict:
    """Todo lo que la pregunta escribió."""
    varias = con_los_demas(list(alimentos.values()), cal)
    alimentos = dict(zip(alimentos, varias))
    ls = {n: simple(a, cal) for n, a in alimentos.items()}
    return {**_caminos(varias, list(ls.values()), cal), **_lo_quieto(varias, cal), "E1": {n: faltas(a, cal) for n, a in alimentos.items()}, "E5": sin_cada(varias, cal),
            "sin paros ni vías cortadas": _solo_en(varias, cal, ~crisis), "no se guardan": _grupo(ls, NO_SE_GUARDAN, cal), "se pasan en la planta": _grupo(ls, SE_PASAN, cal), "se guardan": _grupo(ls, SE_GUARDAN, cal),
            "E9": se_olvida(varias, cal), "lo que queda": lo_que_queda(varias, cal), "F de lunes y martes": {n: fuerza(a, cal) for n, a in alimentos.items()},
            "noticia": noticia(list(ls.values())), "aceleradores": aceleradores(alimentos, cal), **historia(varias, ls, cal)}


def historia(varias: Sequence[Alimento], ls: dict[str, Limpio], cal: Calendario) -> dict:
    """Sin prueba, para contarlo: esa semana y las cuatro siguientes, y cada verdura."""
    return {"a cada semana": [ancha([simple(a, cal, k) for a in varias], cal) for k in range(5)], "por verdura": {n: junta([l], cal) for n, l in ls.items()}}


def piso(r: dict) -> float:
    return min(r[k].rango[0] for k in ("cifra", "lunes y martes", "sin lo de todas"))


def quieta(c: Cifra, sube: float) -> bool:
    """Lo que no debía moverse no se movió, y se habría visto un tercio de la cifra: una prueba que no podía fallar no cuenta."""
    return abs(c.sube) < sube / 3 and (c.rango[1] - c.rango[0]) / 2 < sube / 3


def _grupos(r: dict, sube: float) -> bool:
    return all(r[g].sube >= sube / 2 and r[g].rango[0] > 0 for g in ("no se guardan", "se pasan en la planta"))


def fallas(r: dict) -> list[str]:
    """Lo que no pasó. Con una basta para no publicar."""
    sube = r["cifra"].sube
    pide = {"E1": min(r["E1"].values()) >= CASOS, "E2": quieta(r["E2"], sube), "E3": quieta(r["E3"], sube), "E4": r["cifra"].p < 0.05 / PREGUNTAS, "E5": min(r["E5"].values()) >= sube / 2,
            "sin paros": r["sin paros ni vías cortadas"] >= 2 * sube / 3, "E6": _grupos(r, sube),
            "F": min(r["F de lunes y martes"].values()) >= FUERZA, "piso": piso(r) >= PISO}
    return [nombre for nombre, pasa in pide.items() if not pasa]


def palabra(r: dict) -> str:
    """Nunca ``efecto``: una noticia grande daría lo mismo."""
    return "no-se-ve" if fallas(r) else "asociacion"


def vuelve(r: dict) -> bool:
    """E9: si el precio baja cuando la comida vuelve. No decide la cifra, que habla solo de la semana siguiente. Si no, no se dice nada de después, ni se puede subir la palabra:
    un precio que se queda arriba con la comida de vuelta es lo que haría una noticia. En los cinco fue 0,54, y ya se sabía al escribir esto."""
    return r["lo que queda"].rango[1] < VUELVE


def se_ven(r: dict) -> list[str]:
    """Los aceleradores que se pueden decir: solo si la cifra pasa, corregidos entre los cuatro, y solo los que **suben**. Uno hacia abajo no se dice: después de unas semanas
    flojas casi siempre llega más, eso se espera y el precio se mueve menos, así que «ya venía faltando» sale bajo sin que signifique nada."""
    if palabra(r) == "no-se-ve":
        return []
    return [n for n, c in r["aceleradores"].items() if c.p < 0.05 / CUANTOS and c.rango[0] > 0]


# --- Los archivos ----------------------------------------------------------------------------------------------------------

def _serie(carpeta: Path, archivo: str, prefijo: str, cuales: Sequence[str], desde: date, hasta: date) -> Callable[[str], tuple[np.ndarray, np.ndarray]]:
    """De cada verdura, por semana y por día. Lo de después de ``hasta`` no se guarda."""
    filas = [f for f in solo(carpeta / archivo, {f"{prefijo}.{a}" for a in cuales}, LIMA) if f[2] <= hasta + timedelta(days=DIAS - 1)]
    vista, semanas = Tabla(filas, Uso.PUBLICAR).verdad(), len(lunes_entre(desde, hasta))
    return lambda a: (_recorta(vista.de(f"{prefijo}.{a}", LIMA), vista, desde, semanas), _recorta(vista.dias(f"{prefijo}.{a}", LIMA), vista, desde, semanas))


def lee(carpeta: Path, cuales: Sequence[str] = VERDURAS, desde: date = DESDE, hasta: date = HASTA) -> dict[str, Alimento]:
    llega, precio = _serie(carpeta, "siea-ingreso.csv.gz", "ingreso", cuales, desde, hasta), _serie(carpeta, "siea-precio-lima.csv.gz", "precio-mayor", cuales, desde, hasta)
    salen = {}
    for a in cuales:
        (toneladas, por_dia), (vale, cada_dia) = llega(a), precio(a)
        salen[a] = Alimento(toneladas, vale, vale, np.zeros(0), por_dia, cada_dia)
    return salen


def los_cinco(carpeta: Path, cal: Calendario) -> dict:
    """Aparte y sin que decida: de ellos salió la idea."""
    cinco = lee(carpeta, ALIMENTOS)
    ls = {n: simple(a, cal) for n, a in zip(cinco, con_los_demas(list(cinco.values()), cal))}
    return {"cifra": ancha(list(ls.values()), cal), **{n: junta([l], cal) for n, l in ls.items()}}


def antes_de_abrir(carpeta: Path, cal: Calendario, corre: Sequence[int] = (26, 78, 130)) -> dict:
    """Lo que se puede saber sin juntar nada: la fuerza de lunes y martes, solo con toneladas; y de qué ancho salen E2 y E3 con los precios de verdad corridos medio año o más.
    Da anchos y no cifras: con los precios corridos la cifra no dice nada."""
    verduras = lee(carpeta)
    def ancho(atrasado: int, cual: Callable[[Sequence[Alimento]], list[Limpio]]) -> float:
        corridas = [a._replace(precio=np.roll(a.precio, atrasado), dias_precio=np.roll(a.dias_precio, atrasado, 0)) for a in verduras.values()]
        menos, mas = ancha(cual(con_los_demas(corridas, cal)), cal).rango
        return (mas - menos) / 2
    return {"F de lunes y martes": {n: fuerza(a, cal) for n, a in zip(verduras, con_los_demas(list(verduras.values()), cal))},
            "E2": [ancho(k, lambda v: [antes(a, cal) for a in v]) for k in corre], "E3": [ancho(k, lambda v: [de_las_otras(v, n, cal) for n in range(len(v))]) for k in corre]}


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__)
        return 2
    carpeta, cal = Path(argv[0]), calendario()
    if argv[1:] == ["antes"]:
        print(json.dumps(_plano(antes_de_abrir(carpeta, cal)), ensure_ascii=False, indent=1))
        return 0
    r = resume(lee(carpeta), cal, semanas_de_crisis(carpeta))
    print(json.dumps(_plano({"palabra": palabra(r), "piso": piso(r), "no pasan": fallas(r), "el precio vuelve": vuelve(r), "aceleradores que se ven": se_ven(r), **r, "lo que queda": str(r["lo que queda"]), "los cinco": los_cinco(carpeta, cal)}), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
