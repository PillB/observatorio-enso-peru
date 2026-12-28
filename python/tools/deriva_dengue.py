"""Simulador de deriva de la lista de dengue: ¿algún cambio de la sala del CDC publica otra lista sin que nadie se entere?

Hermano de ``tools.deriva_tablero``. Ese mira los indicadores que se envían a la API; la lista de dengue se arma aparte
(``enso.tablero.dengue``) y su salida son tres listas de distritos. Parte de la lectura de muestra: la guarda como la de ayer,
la cambia, y arma con ella la de hoy, un día cualquiera y dos de enero. También cambia el año del Observatorio con que se cierra 2026.

A los cambios de forma (una clave renombrada, el archivo cortado, una página web) se suman los de una fuente que sigue entera y
cuadra, pero dice otra cosa: las semanas corridas un lugar, los casos acumulados, un departamento que falta.

* **LOUD**: la lectura se rechaza y queda la lista anterior, o la lista trae un aviso nuevo.
* **BENIGN**: las tres listas y los totales quedan iguales.
* **SILENT-WRONG**: algo de eso cambió y no hay aviso.

Uso (desde python/):
    python -m tools.deriva_dengue [--show]
    python -m tools.deriva_dengue --umbrales CARPETA    # los 25 libros de ``tools.dengue_fuentes observatorio``

Sale con 1 si hay SILENT-WRONG fuera de ``ALLOWLIST``. La prueba ``tests/test_deriva_dengue.py`` corre lo mismo. ``--umbrales`` cuenta
cuántas veces, desde 2018, cada aviso habría salido con datos que no tenían nada malo.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import json
import re
import shutil
import sys
import tempfile
import zlib
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enso.tablero import den_archivo, den_lista, den_sala, dengue  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools.deriva_tablero import BENIGN, LOUD, SILENT, Caso, cambios as de_forma  # noqa: E402

MUESTRA = ROOT / "tests/fixtures/tablero/dengue/sala-2026-12-24.json.gz"
PAIS = den_sala.PAIS
#: Lo que no puede cambiar en silencio.
DICE = ("corte", "semana", "periodo", "pais", "alto", "entra", "otros")
#: (escena, cambio) → por qué se acepta que no avise.
_ENERO = ("Las primeras semanas del año no tienen con qué compararse, y la única señal, la semana que todavía no empieza, también falta. Los números "
          "son creíbles y la lista queda atrasada una semana. Se vería comparándola a mano con otra fuente.")
_CHICO = ("Tiene menos de 40 casos en cuatro semanas, o menos de ocho casillas con casos en el año que empieza. Con tan pocos, que falte o que cuente doble "
          "no se distingue de una semana tranquila o de una mala. Sus distritos sí se comparan con el corte anterior del mismo año.")
_CHICOS = {"diciembre": ["doble-HUANCAVELICA"],
           "enero": ["sin-AYACUCHO", "doble-AYACUCHO", "sin-PUNO", "doble-PUNO", "sin-APURIMAC", "doble-APURIMAC", "sin-HUANCAVELICA", "doble-HUANCAVELICA"],
           "enero-seguido": ["doble-PUNO", "doble-HUANCAVELICA"],
           "enero-tarde": ["sin-AYACUCHO", "sin-PUNO", "sin-APURIMAC", "sin-HUANCAVELICA", "doble-HUANCAVELICA"]}
ALLOWLIST: dict[tuple[str, str], str] = {**{(e, "semanas-corridas-y-cortadas"): _ENERO for e in ("enero", "enero-tarde")},
                                         **{(e, c): _CHICO for e, cambios_ in _CHICOS.items() for c in cambios_}}

Datos = dict[str, list]
Casos = dict[str, list[int]]


# --- Cambios de una sala que sigue cuadrando ------------------------------------------------------------------------------

def _semanas(datos: Datos) -> list[str]:
    return sorted((k for k in datos if k.isdigit()), key=int)


def _acumulados(d: Datos, ultima: int) -> Datos:
    out, suma = {k: v for k, v in d.items() if not k.isdigit()}, [0] * len(next(iter(d.values())))
    for s in range(1, ultima + 2):
        suma = out[str(s)] = [a + b for a, b in zip(suma, d.get(str(s), [0] * len(suma)))]
    return out


def _al_reves(d: Datos, ultima: int) -> Datos:
    return {(str(ultima + 2 - int(k)) if k.isdigit() else k): v for k, v in d.items()}


def _por(n: int) -> Callable[[Datos, int], Datos]:
    return lambda d, _: {k: [x * n for x in v] if k.isdigit() else v for k, v in d.items()}


def _sin_la_ultima(d: Datos, ultima: int) -> Datos:
    return {k: v for k, v in d.items() if k != str(ultima)}


def _repite_la_anterior(d: Datos, ultima: int) -> Datos:
    """La última semana cerrada trae otra vez los casos de la anterior."""
    anterior = d.get(str(ultima - 1))
    return {**_sin_la_ultima(d, ultima), **({str(ultima): anterior} if anterior else {})}


def _ultima_en_cero(d: Datos, ultima: int) -> Datos:
    return {k: [0] * len(v) if k == str(ultima) else v for k, v in d.items()}


def _nombres_corridos(d: Datos, _: int) -> Datos:
    """Los nombres se ordenan de otra forma y los números no: cada distrito queda con los casos de otro."""
    return {**d, "Distrito": d["Distrito"][1:] + d["Distrito"][:1]} if "Distrito" in d else d


def _por_tabla(cambia: Callable[[Datos, int], Datos]) -> Callable[[dict], dict]:
    def en_todas(sala: dict) -> dict:
        ultima = int(_semanas(sala["tablas"][PAIS]["datos"])[-2])  # la que corre no entra al cálculo: se cambia la última cerrada
        return {**sala, "tablas": {n: {**t, "datos": cambia(t["datos"], ultima)} for n, t in sala["tablas"].items()}}
    return en_todas


def _es_de(tabla: str, departamento: str) -> bool:
    return tabla == departamento or tabla.startswith(f"{departamento} - ")


def _sin(departamento: str) -> Callable[[dict], dict]:
    """Ese departamento deja de salir, en la tabla nacional y en la suya."""
    def cambia(sala: dict) -> dict:
        pais = sala["tablas"][PAIS]["datos"]
        i = pais["Departamento"].index(departamento)
        nacional = {**sala["tablas"][PAIS], "datos": {k: v[:i] + v[i + 1:] for k, v in pais.items()}}
        return {**sala, "tablas": {**{n: t for n, t in sala["tablas"].items() if not _es_de(n, departamento)}, PAIS: nacional}}
    return cambia


def _doble(departamento: str) -> Callable[[dict], dict]:
    """Ese departamento cuenta cada caso dos veces, en la tabla nacional y en la suya."""
    def cambia(sala: dict) -> dict:
        def filas(nombre: str, d: Datos) -> Datos:
            toca = [_es_de(departamento if nombre != PAIS else x, departamento) for x in d[next(k for k in d if not k.isdigit())]] if d else []
            return {k: [n * (1 + si) for n, si in zip(v, toca)] if k.isdigit() else v for k, v in d.items()}
        return {**sala, "tablas": {n: {**t, "datos": filas(n, t["datos"])} if n == PAIS or _es_de(n, departamento) else t for n, t in sala["tablas"].items()}}
    return cambia


def _con_mas(sala: dict, semana: int, casos: int) -> dict:
    """La misma sala con más casos en un distrito de Tumbes en esa semana, en la tabla nacional y en la suya."""
    otra = copy.deepcopy(sala)
    for tabla, columna, fila in ((PAIS, "Departamento", "TUMBES"), ("TUMBES", "Distrito", "TUMBES")):
        datos = otra["tablas"][tabla]["datos"]
        datos.setdefault(str(semana), [0] * len(datos[columna]))[datos[columna].index(fila)] += casos
    return otra


def _otro_anio(cuanto: int) -> Callable[[dict], dict]:
    """El título dice otro año y los casos son los mismos: en enero la página puede cambiar de año antes que su tabla, o después."""
    def cambia(sala: dict) -> dict:
        return {**sala, "tablas": {n: {**t, "titulo": re.sub(r"(?<=, )\d{4}", lambda m: str(int(m[0]) + cuanto), t["titulo"])} for n, t in sala["tablas"].items()}}
    return cambia


CUADRAN: dict[str, Callable[[dict], dict]] = {
    "acumulados": _por_tabla(_acumulados), "al-reves": _por_tabla(_al_reves), "por-diez": _por_tabla(_por(10)), "por-dos": _por_tabla(_por(2)),
    "sin-casos": _por_tabla(_por(0)), "sin-la-ultima-semana": _por_tabla(_sin_la_ultima), "repite-la-anterior": _por_tabla(_repite_la_anterior),
    "ultima-en-cero": _por_tabla(_ultima_en_cero), "nombres-corridos": _por_tabla(_nombres_corridos),
    "un-caso-adelantado": lambda s: _con_mas(s, int(_semanas(s["tablas"][PAIS]["datos"])[-1]) + 2, 1),
    "titulo-del-anio-que-viene": _otro_anio(1), "titulo-del-anio-pasado": _otro_anio(-1)}


def _de_forma(cuerpo: bytes) -> list[tuple[str, Callable[[bytes], bytes]]]:
    """Los de cualquier respuesta. Las tablas de cada lugar y las semanas tienen la misma forma: se renombra una de cada una."""
    una = {PAIS, "PIURA", "1"}
    return [(n, f) for n, f in de_forma(cuerpo) if not (c := n.partition("renombra:")[2]) or c in una or c.islower() or c in ("Departamento", "Distrito")]


# --- Las lecturas de cada escena --------------------------------------------------------------------------------------------

class Escena(NamedTuple):
    """Lo ya leído en cortes anteriores y la lectura de hoy, con la hora de cada corrida, y la de hoy con las semanas mal numeradas o repetida."""
    antes: list[tuple[dict, datetime]]
    ahora: dict
    hoy: datetime
    otras: dict[str, dict]


def _bytes(sala: dict) -> bytes:
    return json.dumps(sala, ensure_ascii=False).encode()


def _con_semanas(sala: dict, corte: str, anio: int, de: list[int]) -> dict:
    """La misma sala con otro corte y otro año: la semana 1 lleva los casos de la primera de ``de``, y así."""
    def cambia(d: Datos, _: int) -> Datos:
        return {**{k: v for k, v in d.items() if not k.isdigit()}, **{str(n): d[str(s)] for n, s in enumerate(de, 1) if str(s) in d}}
    otra = _por_tabla(cambia)(sala)
    return {"corte": corte, "tablas": {n: {**t, "titulo": t["titulo"].replace("2026", str(anio))} for n, t in otra["tablas"].items()}}


def _hora(dia: str) -> datetime:
    return datetime.fromisoformat(f"{dia}T22:00:00-05:00")


def _inventa(d: Datos, sumas: dict[str, list[int]]) -> Datos:
    """Un número de 1 a 5, siempre el mismo para ese distrito y esa semana, en cada casilla que dice 5."""
    nombres = d.get("Distrito", [])
    return {k: [sumas[n][int(k) - 1] if n in sumas else 1 + zlib.crc32(f"{n} {k}".encode()) % 5 if x == 5 else x for n, x in zip(nombres, v)]
            if k.isdigit() else v for k, v in d.items()}


def _muestra() -> dict:
    """La lectura de muestra lleva un 5 en cada casilla de 1 a 4 casos, y así ningún departamento chico se parece al de verdad: todas sus casillas
    son múltiplos de 5. Aquí llevan números inventados, y los totales se rehacen."""
    sala = json.loads(gzip.decompress(MUESTRA.read_bytes()))
    tablas, ultima = sala["tablas"], int(_semanas(sala["tablas"][PAIS]["datos"])[-1])
    de_provincia = {n: {**t, "datos": _inventa(t["datos"], {})} for n, t in tablas.items() if " - " in n}
    nacional = copy.deepcopy(tablas[PAIS]["datos"])
    otras = {}
    for i, dep in enumerate(nacional["Departamento"]):
        partes = [t["datos"] for n, t in de_provincia.items() if _es_de(n, dep)]
        otras[dep] = {**tablas[dep], "datos": _inventa(tablas[dep]["datos"], _juntos(dep, partes, ultima))}
        for s in _semanas(nacional):
            nacional[s][i] = sum(otras[dep]["datos"].get(s, []))
    return {**sala, "tablas": {**tablas, **de_provincia, **otras, PAIS: {**tablas[PAIS], "datos": nacional}}}


def _juntos(departamento: str, provincias: list[Datos], semanas: int) -> dict[str, list[int]]:
    """Los casos de los distritos con el mismo nombre, que la tabla del departamento trae sumados."""
    dep = den_sala._departamento(departamento)
    repetidos = {n for d in provincias for n in d["Distrito"] if len(den_sala._codigos(dep, n)) > 1}
    return {n: [sum(d.get(str(s), [0] * len(d["Distrito"]))[i] for d in provincias for i, m in enumerate(d["Distrito"]) if m == n)
                for s in range(1, semanas + 1)] for n in repetidos}


def _todo_2026(sala: dict) -> dict:
    """La última lectura de 2026, con sus 52 semanas. La muestra tiene 50 cerradas: las dos últimas llevan los casos de la 48 y la 49."""
    return _con_semanas(sala, "2027-01-04", 2026, [*range(1, 51), 48, 49])


def _corridas(sala: dict, corte: str, anio: int, de: list[int], previa: int) -> dict[str, dict]:
    """La fuente empieza a contar una semana antes, una después, o una antes y sin la que quedaría más allá del corte."""
    formas = {"semanas-corridas": [previa, *de], "semanas-adelantadas": de[1:], "semanas-corridas-y-cortadas": [previa, *de[:-1]]}
    return {n: _con_semanas(sala, corte, anio, x) for n, x in formas.items()}


def escenas() -> dict[str, Escena]:
    """Un día cualquiera y tres de enero, cuando la sala ya solo trae el año nuevo: el primero en que una semana suya entra al cálculo; el segundo
    de la semana siguiente, cuando el año ya tiene un corte guardado; y dos semanas después, si la sala no se pudo leer hasta entonces."""
    sala = _muestra()
    diciembre = (_todo_2026(sala), _hora("2027-01-04"))

    def escena(antes: list[tuple[dict, datetime]], dia: str, anio: int, de: list[int], previa: int) -> Escena:
        ahora = _con_mas(_con_semanas(sala, dia, anio, de), 1, 7)
        return Escena(antes, ahora, _hora(dia), {**_corridas(sala, dia, anio, de, previa), "misma-tabla-otra-fecha": {**antes[-1][0], "corte": dia}})
    jueves = (_con_semanas(sala, "2027-01-21", 2027, [49, 50, 51]), _hora("2027-01-21"))
    return {"diciembre": escena([(sala, _hora("2026-12-24"))], "2026-12-28", 2026, list(range(1, 52)), 2),
            "enero": escena([diciembre], "2027-01-14", 2027, [50, 51], 49),
            "enero-seguido": escena([diciembre, jueves], "2027-01-22", 2027, [49, 50, 51], 48),
            "enero-tarde": escena([diciembre], "2027-01-28", 2027, [48, 49, 50, 51], 47)}


def _departamentos(sala: dict) -> dict[str, Callable[[dict], dict]]:
    """Uno por uno: a uno chico se le nota menos."""
    return {f"{que}-{d}": f(d) for d in sala["tablas"][PAIS]["datos"]["Departamento"] for que, f in (("sin", _sin), ("doble", _doble))}


def cambios(e: Escena) -> list[tuple[str, bytes]]:
    """Los que de verdad cambian la respuesta: los de forma que esta no tiene (una coma decimal, una hora) no prueban nada."""
    cuerpo = _bytes(e.ahora)
    todos = ([(n, f(cuerpo)) for n, f in _de_forma(cuerpo)] + [(n, _bytes(f(json.loads(cuerpo)))) for n, f in {**CUADRAN, **_departamentos(e.ahora)}.items()]
             + [(n, _bytes(s)) for n, s in e.otras.items()])
    return [(n, c) for n, c in todos if c != cuerpo]


# --- Corrida y veredicto ----------------------------------------------------------------------------------------------------

def _arma(guardado: Path, hoy: datetime, cuerpo: bytes) -> dict:
    """La lista de hoy con esa respuesta y una copia de lo que ya estaba guardado, por el mismo camino que la corrida diaria."""
    with tempfile.TemporaryDirectory() as t:
        sala, archivo = Path(t) / "sala.json", Path(t) / "archivo"
        sala.write_bytes(cuerpo)
        shutil.copytree(guardado, archivo)
        return dengue.arma(dengue._lectura(sala), archivo, hoy)


def veredicto(antes: dict, despues: dict) -> tuple[str, str]:
    nuevos = [a["texto"] for a in despues["avisos"] if a not in antes["avisos"]]
    if nuevos:
        return LOUD, f"{len(nuevos)} avisos; {nuevos[0]}"
    distinto = [k for k in DICE if antes[k] != despues[k]]
    return (SILENT, f"cambia {', '.join(distinto)}") if distinto else (BENIGN, "")


def _caso(escena: str, cambio: str, corre: Callable[[], tuple[str, str]]) -> Caso:
    try:
        return Caso(escena, cambio, *corre())
    except FuenteCaida as exc:
        return Caso(escena, cambio, LOUD, f"rechazada: {exc}")


# --- El cierre del año con el Observatorio ----------------------------------------------------------------------------------

def _un_lugar(casos: Casos) -> Casos:
    codigos = sorted(casos)
    return dict(zip(codigos, [casos[c] for c in codigos[1:] + codigos[:1]]))


DEL_ANIO: dict[str, Callable[[Casos], Casos]] = {
    "semanas-corridas": lambda c: {k: v[:1] + v[:-1] for k, v in c.items()}, "semanas-adelantadas": lambda c: {k: v[1:] + v[-1:] for k, v in c.items()},
    "acumulados": lambda c: {k: [sum(v[:s + 1]) for s in range(len(v))] for k, v in c.items()},
    "por-dos": lambda c: {k: [2 * n for n in v] for k, v in c.items()}, "nombres-corridos": _un_lugar,
    "sin-un-departamento": lambda c: {k: v for k, v in c.items() if k[:2] != "20"},
    "una-semana-en-cero": lambda c: {k: [*v[:45], 0, *v[46:]] for k, v in c.items()}}


def _cierra(m: den_sala.Lectura, casos: Casos, igual: Casos) -> tuple[str, str]:
    with tempfile.TemporaryDirectory() as t:
        dengue.arma(m, Path(t), _hora("2027-01-04"))
        den_archivo.cierra(Path(t), m.anio, date(2027, 1, 20), casos)
    return (BENIGN, "") if casos == igual else (SILENT, f"queda guardado como el año {m.anio}")


def cierres() -> list[Caso]:
    """El año que terminó, con cada cambio. Lo que se guarda aquí es diciembre para las listas de enero, y con lo que se comprueban las de antes."""
    m = den_sala.matriz(_bytes(_todo_2026(_muestra())))
    return [_caso("cierre", n, lambda f=f: _cierra(m, f(m.casos), m.casos)) for n, f in {"sin-cambio": dict, **DEL_ANIO}.items()]


def _escena(nombre: str, e: Escena) -> list[Caso]:
    with tempfile.TemporaryDirectory() as t:
        for sala, dia in e.antes:
            dengue.arma(den_sala.matriz(_bytes(sala)), Path(t), dia)
        antes = _arma(Path(t), e.hoy, _bytes(e.ahora))
        return [_caso(nombre, n, lambda c=c: veredicto(antes, _arma(Path(t), e.hoy, c))) for n, c in cambios(e)]


def corridas() -> dict[str, Callable[[], list[Caso]]]:
    """Cada escena por su cuenta, para poder correrlas a la vez."""
    return {**{nombre: lambda n=nombre, e=e: _escena(n, e) for nombre, e in escenas().items()}, "cierre": cierres}


def simula() -> list[Caso]:
    return [c for corre in corridas().values() for c in corre()]


def malos(casos: list[Caso]) -> list[Caso]:
    return [c for c in casos if c.veredicto == SILENT and (c.clave, c.cambio) not in ALLOWLIST]


# --- Cuántas veces habría avisado sin motivo ----------------------------------------------------------------------------------

AVISOS = (den_lista.salto_del_pais, den_lista.silencios, den_lista.saltos)
#: Lo que le haría la fuente a cada casilla de una semana, con lo que traía y lo que traía la anterior.
FACTORES: dict[str, Callable[[int, int], int]] = {
    "triple": lambda n, _: 3 * n, "doble": lambda n, _: 2 * n, "mitad": lambda n, _: n // 2, "tercio": lambda n, _: n // 3, "acumulados": lambda n, antes: n + antes}


def _contado(n: int) -> float:
    return den_lista.TAPADO if den_lista.tapa(n) is None else float(n)


def _razon(pais: list[float], g: int) -> float:
    """Lo más que cambió el país en ``g`` semanas, hacia arriba o hacia abajo, desde 100 casos."""
    return max((max(b / a, a / b) for a, b in zip(pais, pais[g:]) if a >= den_lista.COMPARA_DESDE), default=1.0)


def _copiada(casos: Casos) -> list[str]:
    try:
        den_sala._no_copiada(casos, len(next(iter(casos.values()))))
    except FuenteCaida:
        return ["copiada"]
    return []


def _tramo(casos: dict[str, list], hasta: int, semanas: int) -> dict[str, list]:
    return {c: v[hasta - semanas:hasta] for c, v in casos.items()}


def _ventanas(semanas: list[tuple[int, int]], casos: Casos) -> Iterator[tuple[int, den_lista.Ventana]]:
    """Lo que habría mirado la lista al final de cada semana, ya con todos sus casos."""
    tapados = {c: [den_lista.tapa(n) for n in v] for c, v in casos.items()}
    contados = {c: [_contado(n) for n in v] for c, v in casos.items()}
    for t in range(12, len(semanas) + 1):
        yield t, den_lista.Ventana(semanas[t - 1], _tramo(contados, t, 12), _tramo(tapados, t, 12), [1] * 12, [])


def _lo_ve(antes: float, ahora: float, g: int) -> bool:
    """Si el salto del país avisa, con ``g - 1`` semanas sin leer en medio."""
    leidas = [1, *[None] * (g - 1), 1]
    return bool(den_lista.salto_del_pais(den_lista.Ventana((2026, 50), {"150101": [antes, *[antes] * (g - 1), ahora]}, {}, leidas, [])))


def cuanto_ve(casos: Casos) -> dict[str, list[str]]:
    """De cada cambio de la fuente entre una semana y otra, en cuántas de las que lo sufrirían avisa el salto del país: seguidas, y con una sin leer
    en medio. Casilla por casilla y antes de tapar, como llegaría."""
    columnas = list(zip(*casos.values()))
    pais = [sum(map(_contado, c)) for c in columnas]
    mal = {n: [0.0] + [sum(map(_contado, map(f, ahora, antes))) for antes, ahora in zip(columnas, columnas[1:])] for n, f in FACTORES.items()}

    def cuantas(n: str, g: int) -> str:
        toca = [_lo_ve(pais[t - g], mal[n][t], g) for t in range(g, len(pais)) if pais[t - g] >= den_lista.COMPARA_DESDE]
        return f"{sum(toca)} de {len(toca)}"
    return {n: [cuantas(n, g) for g in (1, 2)] for n in FACTORES}


def con_feriados(semanas: list[tuple[int, int]], pais: list[float]) -> dict[str, str]:
    """En cuántos cambios de año el salto del país avisaría sin motivo si a la primera semana, por los feriados, le hubieran llegado menos casos de
    los que se suponen: esa parte de ellos."""
    pasos = [(pais[t - 1], pais[t]) for t, (_, s) in enumerate(semanas) if s == 1 and t and pais[t - 1] >= den_lista.COMPARA_DESDE]
    return {str(parte): f"{sum(_lo_ve(a, parte * b, 1) for a, b in pasos)} de {len(pasos)}" for parte in (0.8, 0.7, 0.6, 0.5)}


def umbrales(semanas: list[tuple[int, int]], casos: Casos) -> dict:
    """Pasa por los años ya cerrados los mismos avisos que mira la lista cada día, y cuenta en cuántas semanas habría salido cada uno. La
    copia se busca en dos semanas solas, como a mediados de enero."""
    columnas = list(zip(*casos.values()))
    sale = Counter({"den-pais-salta": 0, "den-silencio": 0, "den-salto": 0, "copiada": 0})
    for t, v in _ventanas(semanas, casos):
        sale.update({a["codigo"] for f in AVISOS for a in f(v)}.union(_copiada(_tramo(casos, t, 2))))
    pais = [sum(map(_contado, c)) for c in columnas]
    return {"semanas": len(semanas) - 11, **sale, "elPaisCambio": [round(_razon(pais, g), 2) for g in (1, 2, 3)], "menosCasos": min(map(sum, columnas)),
            "menosDistritos": min(sum(map(bool, c)) for c in columnas), "loVe": cuanto_ve(casos), "conFeriados": con_feriados(semanas, pais)}


def contra_la_sala(semanas: list[tuple[int, int]], casos: Casos, m: den_sala.Lectura) -> dict:
    """Cuánto se aparta una lectura de la sala de los libros del Observatorio, en cada tramo de doce semanas del año en curso."""
    del_anio = {c: [n for n, (a, _) in zip(v, semanas) if a == m.anio] for c, v in casos.items()}
    n = min(len(m.pais), len(next(iter(del_anio.values()))))
    sala, libros = ({c: [_contado(x) for x in v] for c, v in d.items()} for d in (m.casos, del_anio))
    aparta = [den_archivo._aparta(_tramo(sala, t, min(t, 12)), _tramo(libros, t, min(t, 12))) for t in range(6, n + 1)]
    return {"tramos": len(aparta), "aparta": [round(min(aparta), 3), round(max(aparta), 3)]}


def _historia(carpeta: Path, corte: str, sala: Optional[Path]) -> dict:
    from tools import dengue_entrena  # pide numpy y scipy: solo para esto

    p = dengue_entrena.lee_libros(carpeta, tuple(map(int, corte.split("-"))))
    casos = {c: list(map(int, p.casos[:, i])) for i, c in enumerate(p.codigos)}
    return {**umbrales(p.semanas, casos), **(contra_la_sala(p.semanas, casos, den_sala.matriz(sala.read_bytes())) if sala else {})}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--umbrales", type=Path, metavar="CARPETA")
    ap.add_argument("--corte", default="2026-49", help="con --umbrales: última semana con datos del Observatorio (año-semana)")
    ap.add_argument("--sala", type=Path, help="con --umbrales: una lectura de ``enso.tablero.den_sala`` para compararla con los libros")
    a = ap.parse_args(argv)
    if a.umbrales:
        print(json.dumps(_historia(a.umbrales, a.corte, a.sala), ensure_ascii=False))
        return 0
    casos = simula()
    for c in casos if a.show else malos(casos):
        print(f"{c.veredicto:13} {c.clave:12} {c.cambio:26} {c.detalle[:150]}")
    print(f"{len(casos)} cambios: {dict(Counter(c.veredicto for c in casos))}; {len(malos(casos))} por arreglar")
    return 1 if malos(casos) else 0


if __name__ == "__main__":
    sys.exit(main())
