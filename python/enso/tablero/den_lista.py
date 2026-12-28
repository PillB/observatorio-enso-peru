"""De la lectura de la sala a las dos listas: dónde se esperan más casos de dengue y dónde puede empezar un brote.

La última semana que se usa terminó hace cuatro días o más. Antes de eso falta más de un tercio de sus casos. Las que siguen
llegando se completan con lo que suele faltar según los días que pasaron (``COMPLETA``).

Regla del tablero para datos de personas: de 1 a 4 casos no se da el número. Las casillas se tapan (``tapa``) antes de todo: el
modelo cuenta 2 por cada una, este año y el anterior, así que ni una resta ni el pronóstico descubren lo que se ocultó. Eso vale
para lo que publica este programa: si en un departamento hay una sola casilla tapada, el total del departamento que publica el CDC
la descubre. Probado hacia atrás, taparlas no le quita acierto (``docs/tablero/dengue.md``).
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Iterable, NamedTuple, Optional

from ..geo import gazetteer
from . import den_modelo as dm
from .den_sala import CASILLAS, PRIVADO, aviso, nombra, por_lugar
from .ext_base import FuenteCaida
from .ext_salud import fechas_se, previa, se_de

#: Qué parte de los casos de una semana ya se conoce, según los días desde el sábado en que terminó. Medido con cinco cortes
#: de la sala diaria, del 18 al 24 de diciembre de 2026 (``docs/tablero/dengue.md``); el archivo de cortes permite rehacerlo.
COMPLETA = {4: 0.64, 5: 0.72, 6: 0.79, 7: 0.82, 8: 0.86, 9: 0.89, 10: 0.93, 11: 0.945, 12: 0.955, 13: 0.96, 14: 0.965, 15: 0.97,
            16: 0.98, 17: 0.99}
DIAS_MINIMOS = min(COMPLETA)
#: Lo que vale para el modelo una casilla tapada (1 a 4 casos).
TAPADO = 2.0
LISTA = 50
#: Un distrito entra en «puede empezar» desde esta probabilidad del modelo, que se pasa: hacia atrás empezó un brote en unos 14
#: de cada 100 así marcados (``retroprueba.publicada``).
P_MINIMA = 0.10
#: Cuánto más que antes hay que tener alrededor para decirlo.
CRECE = 1.25


class Anio(NamedTuple):
    """La última lectura de un año. Un ``None`` es una casilla tapada en el archivo: de 1 a 4 casos."""
    corte: date
    semanas: int
    casos: dict[str, list[Optional[int]]]
    #: El total del país por semana, según la fuente.
    pais: list[int]


class SinAnioAnterior(FuenteCaida):
    """En enero la sala ya no muestra diciembre, y al archivo del año anterior le faltan más de dos semanas."""


class Ventana(NamedTuple):
    semana: tuple[int, int]
    #: Código → las 12 semanas, completadas, de la más vieja a la más nueva.
    casos: dict[str, list[float]]
    #: Código → las mismas 12 semanas como las da la sala, tapadas; ``None`` también si la semana no se pudo leer.
    vistos: dict[str, list[Optional[int]]]
    #: Las mismas 12 semanas del país como las da la fuente; ``None`` si la semana no se pudo leer.
    pais: list[Optional[int]]
    avisos: list[dict]


# --- Semanas -------------------------------------------------------------------------------------------------------------

def dias(semana: tuple[int, int], corte: date) -> int:
    return (corte - fechas_se(*semana)[1]).days


def completa(d: int) -> float:
    return 1.0 if d > max(COMPLETA) else COMPLETA[d]


def _sirve(semana: tuple[int, int], anios: dict[int, Anio]) -> bool:
    a = anios.get(semana[0])
    return a is not None and semana[1] <= a.semanas and dias(semana, a.corte) >= DIAS_MINIMOS


def ultima(anios: dict[int, Anio]) -> tuple[int, int]:
    """La semana más nueva que terminó cuatro días o más antes del corte en que se leyó."""
    s = se_de(max(a.corte for a in anios.values()))
    for _ in range(8):
        if _sirve(s, anios):
            return s
        s = previa(*s)
    raise FuenteCaida("ninguna de las ocho últimas semanas está cerrada en la lectura")


def periodo(semana: tuple[int, int]) -> tuple[date, date]:
    """Las cuatro semanas que se pronostican: de la segunda a la quinta después de la última cerrada."""
    domingo = fechas_se(*semana)[0]
    return domingo + timedelta(weeks=2), domingo + timedelta(weeks=5, days=6)


def tapa(n: Optional[int]) -> Optional[int]:
    return None if n is None or 0 < n < PRIVADO else n


def rara(a: Anio, s: int) -> Optional[str]:
    """Por qué esa semana no puede ser, aunque la fuente la traiga. Desde 2018, la que menos tuvo trae 21 casos en 12 distritos, y ninguna fue
    igual a la anterior."""
    esta, anterior = ([tapa(v[i - 1]) for v in a.casos.values()] for i in (s, max(s - 1, 1)))
    con_casos = sum(n != 0 for n in esta)
    if not con_casos:
        return "no trae ningún caso en el país"
    repetida = s > 1 and con_casos >= CASILLAS and (esta, a.pais[s - 1]) == (anterior, a.pais[s - 2])
    return "trae los mismos casos que la anterior en todos los distritos" if repetida else None


def _falla(semana: tuple[int, int], anios: dict[int, Anio]) -> Optional[str]:
    """Por qué no se usa esa semana, si no se usa."""
    return rara(anios[semana[0]], semana[1]) if _sirve(semana, anios) else "no se pudo leer cerrada"


def _columna(semana: tuple[int, int], anios: dict[int, Anio], codigos: list[str]) -> Optional[list[Optional[int]]]:
    """Los casos de una semana, ya tapados: de aquí en adelante nadie ve un número de 1 a 4."""
    if _falla(semana, anios):
        return None
    casos = anios[semana[0]].casos
    return [tapa(casos[c][semana[1] - 1]) if c in casos else 0 for c in codigos]


def _completada(columna: Optional[list], semana: tuple[int, int], anios: dict[int, Anio]) -> Optional[list[float]]:
    if columna is None:
        return None
    parte = completa(dias(semana, anios[semana[0]].corte))
    return [(TAPADO if n is None else n) / parte for n in columna]


def _estimada(columnas: list, i: int) -> list[float]:
    """Una semana que no se usa: el promedio de la anterior y la siguiente que sí."""
    antes = next((c for c in reversed(columnas[:i]) if c), None)
    despues = next((c for c in columnas[i + 1:] if c), None)
    lados = [c for c in (antes, despues) if c]
    return [sum(v) / len(lados) for v in zip(*lados)]


def _sin_huecos(columnas: list) -> list[list[float]]:
    return [c or _estimada(columnas, i) for i, c in enumerate(columnas)]


def _doce(final: tuple[int, int]) -> list[tuple[int, int]]:
    semanas = [final]
    while len(semanas) < dm.SEMANAS:
        semanas.insert(0, previa(*semanas[0]))
    return semanas


def _se(s: tuple[int, int]) -> str:
    return f"SE {s[1]} de {s[0]}"


def _por_distrito(codigos: list[str], columnas: list[list]) -> dict[str, list]:
    return dict(zip(codigos, map(list, zip(*columnas))))


def _alcanza(huecos: dict[tuple[int, int], str], este: int) -> None:
    """Hasta dos semanas se estiman con las de los lados; con más, no hay lista. Las que no se pudieron leer son del año anterior: las de este
    vienen todas en la lectura, y si alguna no se usa es porque no puede ser."""
    if len(huecos) > 2:
        cuales = ", ".join(map(_se, huecos))
        raise FuenteCaida(f"más de dos de las doce últimas semanas no sirven: {cuales}") if any(a == este for a, _ in huecos) else SinAnioAnterior(
            f"faltan semanas anteriores: {cuales}")


def ventana(anios: dict[int, Anio], codigos: list[str]) -> Ventana:
    semanas = _doce(ultima(anios))
    vistas = [_columna(s, anios, codigos) for s in semanas]
    huecos = {s: por for s in semanas if (por := _falla(s, anios))}
    _alcanza(huecos, semanas[-1][0])
    completas = _sin_huecos([_completada(v, s, anios) for s, v in zip(semanas, vistas)])
    tapadas = [v or [None] * len(codigos) for v in vistas]
    pais = [anios[s[0]].pais[s[1] - 1] if v else None for s, v in zip(semanas, vistas)]
    avisos = [aviso("den-semana-hueco", f"La {_se(s)} {por}: se estimó con las de los lados.") for s, por in huecos.items()]
    return Ventana(semanas[-1], _por_distrito(codigos, completas), _por_distrito(codigos, tapadas), pais, avisos)


#: Desde cuántos casos en una semana se comparan un departamento, o el país, con su semana siguiente.
COMPARA_DESDE = 100
#: Un departamento que queda en menos de la mitad de una semana a la siguiente, o a la otra si la de en medio no se leyó: puede faltar notificación.
#: Eso último pasa en enero, y en los ocho cambios de año desde 2019 ninguno bajó tanto.
CALLA = 0.5
#: O que tenía 40 casos o más en cuatro semanas y pasa a no tener ninguno: pasó cinco veces desde 2018.
VACIO_DESDE = 40
#: Cuántas veces puede crecer (o caer) el país entre dos semanas seguidas, con una en medio que no se leyó y con dos. Desde 2018 lo más que
#: cambió fue 1,7, 2,3 y 3,3 veces. Con un límite sacado de los demás años, cada uno habría avisado sin motivo 1, 0 y 2 veces en unas 440 semanas
#: (``tools.deriva_dengue --umbrales``).
SALTA_PAIS = (1.8, 2.4, 3.5)


def _leidas(v: Ventana) -> list[int]:
    """Las semanas leídas. Las que se estimaron con las de los lados no cuentan: esconden la mitad de un salto."""
    return [i for i, n in enumerate(v.pais) if n is not None]


def _pasos(leidas: list[int]) -> list[tuple[int, int]]:
    """Cada una de las cuatro últimas con la leída antes."""
    ultimas = leidas[-5:]
    return list(zip(ultimas, ultimas[1:]))


def _termina(v: Ventana, i: int) -> str:
    return f"{fechas_se(*v.semana)[1] - timedelta(weeks=len(v.pais) - 1 - i):%d/%m/%Y}"


def _cae(casos: list[float], leidas: list[int]) -> Optional[int]:
    """Desde qué semana trae menos de la mitad de lo que venía trayendo, si no se ha recuperado."""
    return next((b for a, b in _pasos(leidas)
                 if casos[a] >= COMPARA_DESDE and casos[b] < CALLA * casos[a] and casos[-1] < CALLA * casos[a]), None)


def _se_vacia(casos: list[float], leidas: list[int]) -> Optional[int]:
    """Desde qué semana no trae ninguno, si en las cuatro de antes venía trayendo."""
    i = next((i for i in range(len(leidas)) if not any(casos[x] for x in leidas[i:])), 0)
    return leidas[i] if i >= len(leidas) - 4 and sum(casos[x] for x in leidas[max(0, i - 4):i]) >= VACIO_DESDE else None


def _y(nombres: list[str]) -> str:
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]] if nombres[1:] else nombres)


def silencios(v: Ventana, ya_dichos: Iterable[str] = ()) -> list[dict]:
    """Un departamento que deja de notificar parece una mejora: se avisa mientras siga así, hasta cuatro semanas. Mirando solo la última,
    el aviso duraba una semana y no salía si la sala estuvo sin leerse cuando empezó. Los que callan a la vez van en un solo aviso.
    ``ya_dichos``: los que faltan en la fuente, que tienen el suyo."""
    callan: dict[int, list[str]] = {}
    for d, filas in por_lugar(v.casos, 2).items():
        casos = [sum(c) for c in zip(*filas)]
        desde = [i for f in (_cae, _se_vacia) if (i := f(casos, _leidas(v))) is not None]
        if desde and d not in ya_dichos:
            callan.setdefault(min(desde), []).append(nombra(d))
    return [aviso("den-silencio", f"{_y(deps)}: desde la semana que terminó el {_termina(v, i)} la fuente trae menos de la mitad de los casos que venía "
                  "trayendo. No lo tome como una mejora: puede faltar notificación.") for i, deps in sorted(callan.items())]


def salto_del_pais(v: Ventana) -> list[dict]:
    """El total del país cambia de una semana a otra más de lo que cambió nunca. Dentro del año lo ve ``den_archivo.compara``, porque el corte
    anterior ya tenía esas semanas; en enero no hay un corte del año con qué comparar, y las semanas nuevas se ponen al lado de las de
    diciembre."""
    casos, leidas = [sum(c) for c in zip(*v.casos.values())], _leidas(v)
    saltan = [(a, b) for a, b in _pasos(leidas)
              if casos[a] >= COMPARA_DESDE and not 1 / SALTA_PAIS[b - a - 1] <= casos[b] / casos[a] <= SALTA_PAIS[b - a - 1]]
    return [aviso("den-pais-salta", f"El total que se estima para el país cambió entre la semana que terminó el {_termina(v, a)} y la que terminó el "
                  f"{_termina(v, b)} más de lo que cambió nunca desde 2018. Puede que falten por llegar más casos que de costumbre, como después de un "
                  "feriado, o que la fuente cuente de otra forma: compruébelo antes de usar la lista.") for a, b in saltan]


#: Un distrito con 100 casos o más en una semana, cinco veces los de cualquiera de las cuatro anteriores: pasó 3 veces en 455 semanas
#: entre 2018 y 2026. Lo más probable es una carga de casos atrasados o un error.
SALTA_DESDE, SALTA = 100, 5


def _salta(semanas: list[Optional[int]]) -> bool:
    return (semanas[-1] or 0) >= max(SALTA_DESDE, SALTA * max(x or 0 for x in semanas[-5:-1]))


def saltos(v: Ventana) -> list[dict]:
    """Un distrito que se dispara de una semana a otra entra primero en la lista: se avisa que hay que comprobarlo. Con los casos
    como llegaron, sin completar: si ya así son cinco veces más, no es por la corrección del atraso. Se miran las dos últimas semanas:
    si la fuente estuvo días sin responder, una carga en las dos no saltaría de una a la otra. Se dice cuál fue: si el mismo distrito
    salta un mes después, es otro aviso."""
    ultima = fechas_se(*v.semana)[1]
    saltan = [(lugar(c), ultima - timedelta(days=7 * atras)) for c, n in v.vistos.items() for atras in (0, 1) if _salta(n[:len(n) - atras])]
    return [aviso("den-salto", f"{d['nombre']}, {d['departamento']}: en la semana que terminó el {fin:%d/%m/%Y} tiene al menos {SALTA} veces los casos "
                  "de cualquiera de las cuatro anteriores. Puede ser una carga de casos atrasados o un error: compruébelo antes de usarlo.") for d, fin in saltan]


# --- Pronóstico ----------------------------------------------------------------------------------------------------------

class Fila(NamedTuple):
    distrito: dm.Distrito
    rasgos: dm.Rasgos
    esperado: dm.Esperado


def pronostico(v: Ventana, modelo: Optional[dm.Modelo] = None) -> list[Fila]:
    lugares, m = dm.distritos(), modelo or dm.modelo()
    r = dm.rasgos([v.casos[d.codigo] for d in lugares], v.semana[1], lugares, dm.cercanos())
    return [Fila(d, x, m.espera(x)) for d, x in zip(lugares, r)]


def mas_casos(filas: list[Fila]) -> list[Fila]:
    """Los que ya tienen 10 casos o más en cuatro semanas (2 por cada casilla tapada), por los casos que se esperan. Los que tienen
    menos van en ``puede_empezar``: ningún distrito sale en las dos listas."""
    return sorted((f for f in filas if f.rasgos.ult4 >= dm.POCOS), key=lambda f: (-f.esperado.casos, f.distrito.codigo))


def puede_empezar(filas: list[Fila]) -> list[Fila]:
    """Con menos de 10 casos en cuatro semanas, por la probabilidad de llegar a 30 en las cuatro del pronóstico."""
    return sorted((f for f in filas if f.rasgos.ult4 < dm.POCOS), key=lambda f: (-f.esperado.p_brote, f.distrito.codigo))


# --- Lo que se publica -----------------------------------------------------------------------------------------------------

def suma_visible(casillas: list[Optional[int]]) -> dict:
    """La suma de lo que se puede mostrar. ``oMas``: además hay alguna casilla tapada."""
    return {"casos": sum(n for n in casillas if n is not None), "oMas": None in casillas}


def redondo(x: float) -> int:
    """Dos cifras: lo que se espera no se conoce con más detalle."""
    if x < 10:
        return round(x)
    paso = 10 ** (len(str(int(x))) - 2)
    return int(round(x / paso) * paso)


def rango(esperado: float) -> list[int]:
    """Entre qué y qué cayó, casi 8 de cada 10 veces, lo ocurrido cuando se esperaba algo así y ya había casos
    (``den_modelo.json``). No vale para «puede empezar»: ahí se da la probabilidad."""
    bandas = dm.ficha()["retroprueba"]["rango"]
    b = [x for x in bandas if x["desde"] <= esperado][-1:] or bandas[:1]
    return [redondo(esperado * b[0]["p10"]), redondo(esperado * b[0]["p90"])]


def de_cada_100(p: float) -> Optional[int]:
    """En cuántos de cada 100 distritos marcados así empezó de verdad un brote, en la prueba hacia atrás."""
    for b in dm.ficha()["retroprueba"]["probabilidad"]:
        if b["desde"] <= p < b["hasta"] or p >= b["hasta"] == 1:
            return round(100 * b["empezaron"] / b["marcados"])
    return None


def _miles(n: float) -> str:
    return f"{round(n):,}".replace(",", " ")


class Alrededor(NamedTuple):
    ahora: int
    antes: int


def alrededor(v: Ventana) -> dict[str, Alrededor]:
    """Casos a menos de 60 km, sin contar los del propio distrito: las últimas cuatro semanas y las cuatro anteriores."""
    lugares = dm.distritos()
    u4 = [sum(v.casos[d.codigo][-4:]) for d in lugares]
    a4 = [sum(v.casos[d.codigo][-8:-4]) for d in lugares]
    return {d.codigo: Alrededor(redondo(sum(u4[j] for j, _ in c)), redondo(sum(a4[j] for j, _ in c)))
            for d, c in zip(lugares, dm.cercanos())}


def _razon_vecinos(a: Alrededor) -> Optional[str]:
    if a.ahora < 10:
        return None
    cola = f", y eran {_miles(a.antes)} en las cuatro anteriores" if a.antes >= PRIVADO and a.ahora >= CRECE * a.antes else ""
    return f"A menos de 60 km se estiman {_miles(a.ahora)} casos en cuatro semanas{cola}."


def razones(f: Fila, a: Alrededor) -> list[str]:
    """Por qué está en la lista, de lo que más aporta a lo que menos. Solo lo que el modelo usa y pesa 15 % o más."""
    *propias, vecinos, provincia, fondo = f.esperado.aportes
    crece = f.rasgos.propio[dm.MOD_PROPIO.index("ritmo")] > 0.1
    partes = [(sum(propias), "Ya tiene casos, y aumentaron en las dos últimas semanas." if crece else "Ya tiene casos."),
              (vecinos, _razon_vecinos(a)), (provincia, "Hay casos en otros distritos de su provincia."),
              (fondo, "Tuvo dengue en años anteriores.")]
    return [t for peso, t in sorted(partes, key=lambda x: -x[0]) if t and peso >= 0.15 * f.esperado.casos]


def lugar(codigo: str) -> dict:
    e = gazetteer().label(codigo)
    return {"codigo": codigo, "nombre": e["name"], "provincia": e["province"], "departamento": e["department"]}


def _pct(x: float) -> str:
    return f"{round(x)} %"


def agua(b: dict) -> str:
    """Qué dice el censo 2025 del agua en las viviendas del distrito. No ordena la lista: dice qué revisar en el lugar."""
    pilon = f" El {_pct(b['pilon'])} usa un pilón público." if b["pilon"] >= 5 else ""
    if b["guarda"] < 5:
        return "Casi todas las viviendas con red reciben agua todos los días, más de seis horas." + pilon
    motivos = [(b["sinRed"], "sin red"), (b["cisterna"], "con cisterna"), (b["noDiario"], "no todos los días"),
               (b["pocasHoras"], "seis horas o menos al día")]
    detalle = ", ".join(f"{t} {_pct(n)}" for n, t in sorted(motivos, key=lambda x: -x[0]) if n >= 0.15 * b["guarda"])
    return f"Unas {_miles(redondo(b['guarda'] * b['viviendas'] / 100))} viviendas, el {_pct(b['guarda'])}, tienen que guardar agua ({detalle}).{pilon}"


def _contexto(codigo: str) -> dict:
    b = dm.base()["distritos"][codigo]
    return {**{k: b[k] for k in ("poblacion", "viviendas", "guarda")}, "agua": agua(b)}


def _esperado(f: Fila) -> dict:
    return {**lugar(f.distrito.codigo), "esperado": redondo(f.esperado.casos), "rango": rango(f.esperado.casos)}


def fila_alto(f: Fila, v: Ventana) -> dict:
    vistos = v.vistos[f.distrito.codigo]
    ahora, antes = suma_visible(vistos[-4:]), suma_visible(vistos[-8:-4])
    return {**_esperado(f), "ultimas4": ahora, "anteriores4": antes, "por100mil": round(ahora["casos"] / f.distrito.poblacion * 1e5),
            "contexto": _contexto(f.distrito.codigo)}


def fila_entra(f: Fila, a: Alrededor) -> dict:
    """Sin su número de casos ni el esperado: con tan pocos, el número esperado se pasa y lo que sirve es la probabilidad."""
    return {**lugar(f.distrito.codigo), "de100": de_cada_100(f.esperado.p_brote), "razones": razones(f, a), "contexto": _contexto(f.distrito.codigo)}


def listas(v: Ventana, filas: list[Fila]) -> dict:
    """``alto``: donde ya hay casos, los 50 con más casos esperados. ``otros``: los demás donde ya hay, para que nadie crea que ahí no
    hay. ``entra``: donde hay menos de 10, todos los que llegan a ``P_MINIMA``."""
    cerca, con_casos = alrededor(v), mas_casos(filas)
    entran = [f for f in puede_empezar(filas) if f.esperado.p_brote >= P_MINIMA]
    return {"alto": [fila_alto(f, v) for f in con_casos[:LISTA]], "entra": [fila_entra(f, cerca[f.distrito.codigo]) for f in entran],
            "otros": [_esperado(f) for f in con_casos[LISTA:]]}
