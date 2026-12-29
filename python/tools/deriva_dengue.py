"""Simulador de deriva de la lista de dengue: ¿algún cambio de la sala del CDC publica otra lista sin que nadie se entere?

Hermano de ``tools.deriva_tablero``. Ese mira los indicadores que se envían a la API; la lista de dengue se arma aparte
(``enso.tablero.dengue``) y su salida son tres listas de distritos. Parte de la lectura de muestra: la guarda como la de ayer,
la cambia, y arma con ella la de hoy, un día cualquiera y tres de enero. También cambia el año del Observatorio con que se cierra 2026.

A los cambios de forma (una clave renombrada, el archivo cortado, una página web) se suman los de una fuente que sigue entera y
cuadra, pero dice otra cosa: las semanas corridas un lugar, los casos acumulados, un departamento que falta. Mira las dos corridas del día del cambio:
la primera guarda lo que leyó, y un aviso que sale al compararlo con lo de antes puede perderse en la segunda.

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
import contextlib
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
from itertools import accumulate, product, takewhile
from pathlib import Path
from typing import Callable, Iterator, NamedTuple, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enso.tablero import den_archivo, den_lista, den_sala, dengue  # noqa: E402
from enso.tablero.ext_base import FuenteCaida  # noqa: E402
from tools.deriva_tablero import BENIGN, LOUD, SILENT, cambios as de_forma  # noqa: E402

MUESTRA = ROOT / "tests/fixtures/tablero/dengue/sala-2026-12-24.json.gz"
PAIS = den_sala.PAIS
#: Lo que no puede cambiar en silencio.
DICE = ("corte", "semana", "periodo", "pais", "alto", "entra", "otros")
#: Las provincias de Lima y de Piura.
PROVINCIAS = ("1501", "2001")
_ENERO = ("Las primeras semanas del año no tienen con qué compararse, y la única señal, la semana que todavía no empieza, también falta. Los números "
          "son creíbles: el país casi no cambia, pero cada semana es la de antes, y «puede empezar» sale con la mitad de otros distritos. Se vería "
          "comparándola a mano con otra fuente.")
_CHICO = ("Tiene menos de 40 casos en cuatro semanas, menos de 20 esperados en lo que va de enero, o menos de ocho casillas con 5 casos o más. Con tan pocos, "
          "que falte o que cuente doble no se distingue de una semana tranquila o de una mala.")
_CHICOS = {"diciembre": ["doble-HUANCAVELICA"],
           "enero": ["sin-AYACUCHO", "doble-AYACUCHO", "sin-PUNO", "doble-PUNO", "sin-APURIMAC", "doble-APURIMAC", "sin-HUANCAVELICA", "doble-HUANCAVELICA",
                     "doble-MADRE DE DIOS", "doble-PASCO", "doble-AREQUIPA"],
           "enero-seguido": ["doble-PUNO", "doble-HUANCAVELICA", "doble-AYACUCHO", "doble-APURIMAC"],
           "enero-tarde": ["sin-APURIMAC", "doble-APURIMAC", "sin-HUANCAVELICA", "doble-HUANCAVELICA", "doble-PUNO"]}
#: (escena, cambio) → cuántos distritos puede mover, a lo más, sin que nadie se entere, y por qué se acepta.
ALLOWLIST: dict[tuple[str, str], tuple[int, str]] = {
    ("enero", "semanas-corridas-y-cortadas"): (90, _ENERO),
    **{(e, c): (3, _CHICO) for e, cambios_ in _CHICOS.items() for c in cambios_}}

Datos = dict[str, list]
Casos = dict[str, list[int]]


class Caso(NamedTuple):
    clave: str
    cambio: str
    veredicto: str
    detalle: str
    #: Cuántos distritos entran o salen de «más casos» y de «puede empezar».
    mueve: int = 0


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


def _de_provincia(provincia: str, veces: int) -> Callable[[dict], dict]:
    """Los distritos de esa provincia dejan de traer casos (``veces`` 0) o los cuentan dos veces (2), en todas las tablas que los suman."""
    dep, prov = (den_sala._en_mayusculas(x) for x in reversed(den_sala.nombra(provincia).removeprefix("Provincia de ").split(", ")))

    def cambia(sala: dict) -> dict:
        otra = copy.deepcopy(sala)
        suya, pais = otra["tablas"][dep]["datos"], otra["tablas"][PAIS]["datos"]
        propia = next((t["datos"] for n, t in otra["tablas"].items() if den_sala._en_mayusculas(n) == f"{dep} - {prov}"), {"Distrito": []})
        for s in _semanas(suya):
            sobran = [(veces - 1) * n for n in _en_la_provincia(provincia, suya, propia, s)]
            suya[s] = [a + b for a, b in zip(suya[s], sobran)]
            pais[s][pais["Departamento"].index(dep)] += sum(sobran)
        propia.update({s: [veces * n for n in propia[s]] for s in _semanas(propia)})
        return otra
    return cambia


def _en_la_provincia(provincia: str, suya: Datos, propia: Datos, s: str) -> list[int]:
    """De cada fila del departamento, los casos que son de esa provincia: si dos distritos se llaman igual, la fila los trae sumados."""
    def de(nombre: str, casos: int) -> int:
        codigos = den_sala._codigos(provincia[:2], nombre)
        if len(codigos) == 1:
            return casos if codigos[0][:4] == provincia else 0
        return propia[s][propia["Distrito"].index(nombre)] if nombre in propia["Distrito"] and s in propia else 0
    return [de(n, c) for n, c in zip(suya["Distrito"], suya[s])]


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
    diciembre, viernes = (_todo_2026(sala), _hora("2027-01-04")), (_con_semanas(sala, "2027-01-08", 2027, [50]), _hora("2027-01-08"))

    def escena(antes: list[tuple[dict, datetime]], dia: str, anio: int, de: list[int], previa: int) -> Escena:
        ahora = _con_mas(_con_semanas(sala, dia, anio, de), 1, 7)
        return Escena(antes, ahora, _hora(dia), {**_corridas(sala, dia, anio, de, previa), "misma-tabla-otra-fecha": {**antes[-1][0], "corte": dia}})
    jueves = (_con_semanas(sala, "2027-01-21", 2027, [49, 50, 51]), _hora("2027-01-21"))
    return {"diciembre": escena([(sala, _hora("2026-12-24"))], "2026-12-28", 2026, list(range(1, 52)), 2),
            "enero": escena([diciembre, viernes], "2027-01-14", 2027, [50, 51], 49),
            "enero-seguido": escena([diciembre, viernes, jueves], "2027-01-22", 2027, [49, 50, 51], 48),
            "enero-tarde": escena([diciembre], "2027-01-28", 2027, [48, 49, 50, 51], 47)}


def _lugares(sala: dict) -> dict[str, Callable[[dict], dict]]:
    """Los departamentos, uno por uno: a uno chico se le nota menos. Y dos provincias grandes: su departamento no queda vacío, y tampoco doble."""
    deps = {f"{que}-{d}": f(d) for d in sala["tablas"][PAIS]["datos"]["Departamento"] for que, f in (("sin", _sin), ("doble", _doble))}
    return deps | {f"{que}-provincia-de-{den_sala.gazetteer().provs[p]['name'].upper()}": _de_provincia(p, n) for p in PROVINCIAS for que, n in (("sin", 0), ("doble", 2))}


def cambios(e: Escena) -> list[tuple[str, bytes]]:
    """Los que de verdad cambian la respuesta: los de forma que esta no tiene (una coma decimal, una hora) no prueban nada."""
    cuerpo = _bytes(e.ahora)
    todos = ([(n, f(cuerpo)) for n, f in _de_forma(cuerpo)] + [(n, _bytes(f(json.loads(cuerpo)))) for n, f in {**CUADRAN, **_lugares(e.ahora)}.items()]
             + [(n, _bytes(s)) for n, s in e.otras.items()])
    return [(n, c) for n, c in todos if c != cuerpo]


# --- Corrida y veredicto ----------------------------------------------------------------------------------------------------

def _arma(guardado: Path, hoy: datetime, cuerpo: bytes) -> list[dict]:
    """Las listas de hoy con esa respuesta, por el mismo camino que la corrida diaria."""
    with tempfile.TemporaryDirectory() as t:
        sala = Path(t) / "sala.json"
        sala.write_bytes(cuerpo)
        return _con_lo_guardado(guardado, hoy, dengue._lectura(sala))


def _con_lo_guardado(guardado: Path, hoy: datetime, m: den_sala.Lectura) -> list[dict]:
    """Las de las dos corridas del día, sobre una copia: lo que un cambio guarda no llega al siguiente."""
    with tempfile.TemporaryDirectory() as t:
        shutil.copytree(guardado, Path(t) / "archivo")
        return [dengue.arma(m, Path(t) / "archivo", hoy) for _ in range(2)]


def _se_mueven(antes: dict, despues: dict) -> int:
    return sum(len({f["codigo"] for f in antes[k]} ^ {f["codigo"] for f in despues[k]}) for k in ("alto", "entra"))


def veredicto(antes: dict, despues: dict) -> tuple[str, str, int]:
    nuevos, mueve = [a["texto"] for a in despues["avisos"] if a not in antes["avisos"]], _se_mueven(antes, despues)
    if nuevos:
        return LOUD, f"{len(nuevos)} avisos; {nuevos[0]}", mueve
    distinto = [k for k in DICE if antes[k] != despues[k]]
    return (SILENT, f"entran o salen {mueve} distritos; cambia {', '.join(distinto)}", mueve) if distinto else (BENIGN, "", 0)


def el_peor(antes: list[dict], despues: list[dict]) -> tuple[str, str, int]:
    """De las dos corridas, la que menos avisa."""
    return max(map(veredicto, antes, despues), key=lambda v: (BENIGN, LOUD, SILENT).index(v[0]))


def _caso(escena: str, cambio: str, corre: Callable[[], tuple]) -> Caso:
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


@contextlib.contextmanager
def _guardado(e: Escena) -> Iterator[Path]:
    """El archivo como estaba antes de la lectura de hoy."""
    with tempfile.TemporaryDirectory() as t:
        for sala, dia in e.antes:
            dengue.arma(den_sala.matriz(_bytes(sala)), Path(t), dia)
        yield Path(t)


def _escena(nombre: str, e: Escena) -> list[Caso]:
    with _guardado(e) as t:
        antes = _arma(t, e.hoy, _bytes(e.ahora))
        return [_caso(nombre, n, lambda c=c: el_peor(antes, _arma(t, e.hoy, c))) for n, c in cambios(e)]


# --- Cambios que se sabe que pueden pasar callados ----------------------------------------------------------------------------

def _entre(n: int) -> Callable[[Casos], Casos]:
    return lambda casos: _parte(casos, 1, n)


def _doble_salvo_uno(casos: Casos) -> Casos:
    """Basta una casilla impar para que ya no sean todas múltiplos de dos: la mayor, porque las que se tapan no se miran."""
    otros = {c: [2 * n for n in v] for c, v in casos.items()}
    mayor, tope = max(otros, key=lambda c: max(otros[c])), max(map(max, otros.values()))
    return {**otros, mayor: [n + (n == tope) for n in otros[mayor]]}


A_MEDIAS: dict[str, Callable[[Casos], Casos]] = {"a-un-quinto": _entre(5), "a-un-tercio": _entre(3), "doble-salvo-uno": _doble_salvo_uno}


def _solo_en(m: den_sala.Lectura, departamento: str, cambia: Callable[[Casos], Casos]) -> den_sala.Lectura:
    casos = {**m.casos, **cambia({c: v for c, v in m.casos.items() if c[:2] == departamento})}
    return m._replace(casos=casos, pais=[sum(c) for c in zip(*casos.values())], avisos=m.avisos + den_sala._avisa_dobles(casos))


def a_medias(nombre: str) -> dict[str, dict]:
    """En esa escena, cuántos departamentos pasan callados si traen una quinta o una tercera parte de sus casos, o si cuentan doble menos en una casilla,
    y a cuántos distritos mueve el que más. No son excepciones que se aceptan una por una: dicen hasta dónde se ve."""
    e = escenas()[nombre]
    m = den_sala.matriz(_bytes(e.ahora))
    deps = sorted({c[:2] for c, v in m.casos.items() if any(v)})
    with _guardado(e) as t:
        antes = _con_lo_guardado(t, e.hoy, m)
        casos = {n: [_caso(nombre, d, lambda d=d, f=f: el_peor(antes, _con_lo_guardado(t, e.hoy, _solo_en(m, d, f)))) for d in deps] for n, f in A_MEDIAS.items()}
    callan = {n: [c for c in x if c.veredicto == SILENT] for n, x in casos.items()}
    return {n: {"callan": f"{len(x)} de {len(deps)}", "mueven": max((c.mueve for c in x), default=0)} for n, x in callan.items()}


def corridas() -> dict[str, Callable[[], list[Caso]]]:
    """Cada escena por su cuenta, para poder correrlas a la vez."""
    return {**{nombre: lambda n=nombre, e=e: _escena(n, e) for nombre, e in escenas().items()}, "cierre": cierres}


def simula() -> list[Caso]:
    return [c for corre in corridas().values() for c in corre()]


def malos(casos: list[Caso]) -> list[Caso]:
    """Los que pasan callados sin estar aceptados, o moviendo más distritos de los que se aceptaron."""
    return [c for c in casos if c.veredicto == SILENT and c.mueve > ALLOWLIST.get((c.clave, c.cambio), (-1,))[0]]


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


def _raras(casos: Casos) -> list[str]:
    """Si la segunda de esas dos semanas parecería vacía o copiada, o el país contado varias veces."""
    dos = den_lista.Anio(date.max, 2, casos, [sum(v) for v in zip(*casos.values())])
    return ["semana-rara"] * bool(den_lista.rara(dos, 2)) + ["pais-doble"] * (den_sala._veces((n for v in casos.values() for n in v), den_sala.CASILLAS) > 1)


def dobles(semanas: list[tuple[int, int]], casos: Casos) -> dict[str, str]:
    """En cuántas tablas del año, de su primera semana a cada una de las demás, un departamento o una provincia habría parecido contado dos veces."""
    out = {}
    for nombre, largo in (("departamentos", 2), ("provincias", 4)):
        vistas = [_doble_en(filas, semanas, a) for filas in den_sala.por_lugar(casos, largo).values() for a in sorted({a for a, _ in semanas})]
        out[nombre] = f"{sum(x for x, _ in vistas)} de {sum(n for _, n in vistas)}"
    return out


def _doble_en(filas: list[list[int]], semanas: list[tuple[int, int]], anio: int) -> tuple[int, int]:
    """(cuántas lo habrían parecido, cuántas tenían casillas para mirarlo)."""
    todas, si, hay = [], 0, 0
    for t in (t for t, (a, _) in enumerate(semanas) if a == anio):
        todas += [f[t] for f in filas if f[t] >= den_sala.PRIVADO]
        hay += len(todas) >= den_sala.CASILLAS_LUGAR
        si += den_sala._veces(todas, den_sala.CASILLAS_LUGAR) > 1
    return si, hay


def sin_ese_anio(semanas: list[tuple[int, int]], pais: list[float]) -> list[str]:
    """El límite sale de lo más que cambió el país en estas mismas semanas, y por eso con ellas no avisa nunca. Aquí cada año se mira con un límite
    sacado de los demás, con el mismo margen: cuántas semanas habrían avisado, seguidas, con una sin leer en medio y con dos."""
    def pasos(g: int, cuales: Callable[[int], bool]) -> list[float]:
        return [max(b / a, a / b) for a, b, (y, _) in zip(pais, pais[g:], semanas[g:]) if a >= den_lista.COMPARA_DESDE and cuales(y)]
    out = []
    for g, limite in enumerate(den_lista.SALTA_PAIS, 1):
        margen, anios = limite / max(pasos(g, lambda _: True), default=1.0), sorted({a for a, _ in semanas})
        avisan = [sum(x > margen * max(pasos(g, lambda y, fuera=a: y != fuera), default=1.0) for x in pasos(g, lambda y, este=a: y == este)) for a in anios]
        out.append(f"{sum(avisan)} de {len(pasos(g, lambda _: True))}")
    return out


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


def calla_en_feriados(semanas: list[tuple[int, int]], casos: Casos) -> dict[str, str]:
    """Lo mismo con el aviso de que un departamento trae menos de la mitad, si además la última semana del año no se alcanzó a leer: cuántos lo tendrían
    sin motivo, de los que se comparan en cada cambio de año."""
    deps = [[sum(map(_contado, c)) for c in zip(*filas)] for filas in den_sala.por_lugar(casos, 2).values()]
    pasos = [(d[t - 2], d[t]) for t, (_, s) in enumerate(semanas) if s == 1 and t > 1 for d in deps if d[t - 2] >= den_lista.COMPARA_DESDE]
    return {str(parte): f"{sum(den_lista._cae([a, a, parte * b], [0, 2]) is not None for a, b in pasos)} de {len(pasos)}" for parte in (1, 0.8, 0.7, 0.6, 0.5)}


def no_empiezan(semanas: list[tuple[int, int]], casos: Casos) -> dict[str, str]:
    """Cuántos departamentos y provincias habrían parecido faltar en la primera, las dos o las tres primeras semanas del año, de los que en diciembre tenían
    bastantes casos para mirarlos."""
    si, miran = Counter(), Counter()
    for t, _ in _cambios_de_anio(semanas, 4, 3):
        tenia = {c: x / 4 for c, x in den_archivo._cuantos(_tramo(casos, t, 4), range(1, 5)).items()}
        for n in (1, 2, 3):
            miran.update(len(c) for c, x in tenia.items() if n * x >= den_archivo.FALTA_ENERO)
            si.update(map(len, den_archivo._en_enero(_tramo(casos, t + 3, 3), n, tenia)))
    return {nombre: f"{si[largo]} de {miran[largo]}" for nombre, largo in (("departamentos", 2), ("provincias", 4))}


def traen_poco(semanas: list[tuple[int, int]], casos: Casos) -> dict[str, dict[str, dict[str, str]]]:
    """Cuántos departamentos y provincias parecerían traer pocos casos en la primera semana del año, con todos los suyos y con una parte, de los que tenían
    bastantes para mirarlos: si se leyó la última semana de diciembre, y si no se alcanzó a leer."""
    si, miran = Counter(), Counter()
    for (t, _), g in product(_cambios_de_anio(semanas, 4, 3), (1, 2)):
        antes, enero = den_archivo._cuantos(_tramo(casos, t + 1 - g, 1), [1]), _tramo(casos, t + 1, 1)
        for c in antes:
            miran[len(c), g] += _parece_poco(c, antes, enero, 0, 1)
            si.update((len(c), g, nombre) for nombre, parte in PARTES.items() if _parece_poco(c, antes, enero, *parte))
    return {leida: {nombre: {parte: f"{si[largo, g, parte]} de {miran[largo, g]}" for parte in PARTES} for nombre, largo in (("departamentos", 2), ("provincias", 4))}
            for leida, g in (("seguidas", 1), ("con una sin leer", 2))}


#: Lo que trae el lugar en ``traen_poco``.
PARTES = {"entero": (1, 1), "un tercio": (1, 3), "un quinto": (1, 5)}


def _parece_poco(lugar: str, antes: dict[str, float], enero: Casos, num: int, den: int) -> bool:
    """Si a ese lugar, y a nadie más, le llega esa parte de sus casos. Se le compara solo con los departamentos."""
    ahora = {**den_archivo._cuantos(enero, [1]), **{lugar: den_archivo._cuantos(_parte(_suyos(enero, lugar), num, den), [1]).get(lugar, 0.0)}}
    return lugar in den_archivo._traen_poco({c: n for c, n in antes.items() if len(c) == 2 or c == lugar}, ahora, ())


#: Con cuántas semanas del año nuevo se mira si volvió un lugar que faltaba en diciembre.
EN_ENERO = (1, 2, 4, 8)
#: Lo que trae en enero un lugar, lo que traen los demás, lo que trae el mayor de los demás, y con cuántas semanas se mira: todo; la quinta parte; la quinta
#: parte cuando el mayor trae la cuarta y no se nota; o todo cuando, por los feriados, a la primera semana le llega en todo el país menos de lo que se supone.
VUELVE_CON = {"entero": ((1, 1), (1, 1), (1, 1), EN_ENERO), "a un quinto": ((1, 5), (1, 1), (1, 1), EN_ENERO),
              "a un quinto, y el mayor a un cuarto": ((1, 5), (1, 1), (1, 4), EN_ENERO),
              **{f"entero, y llega {n / 10}": ((n, 10), (n, 10), (n, 10), EN_ENERO[:1]) for n in (8, 7, 5)}}


def _cambios_de_anio(semanas: list[tuple[int, int]], antes: int, despues: int) -> list[tuple[int, int]]:
    """Dónde empieza cada año, si tiene esas semanas antes y después."""
    return [(t, a) for t, (a, s) in enumerate(semanas) if s == 1 and antes <= t <= len(semanas) - despues]


def cruza_el_anio(semanas: list[tuple[int, int]], casos: Casos) -> dict[str, dict[str, list[str]]]:
    """Un lugar que faltaba en diciembre: en enero ya no están las mismas semanas con que se vería si volvió, y se mira al paso de las cuatro últimas y de lo
    que cambiaron los demás. De los que en las doce últimas se habrían notado, cuántos se siguen diciendo con una, dos, cuatro y ocho semanas del año
    nuevo, según lo que traigan."""
    miran, siguen, ocho = Counter(), Counter(), max(EN_ENERO)
    for t, anio in _cambios_de_anio(semanas, 12, ocho):
        diciembre, enero = _tramo(casos, t, 12), _tramo(casos, t + ocho, ocho)
        faltaban = _se_notaban(anio, diciembre)
        miran.update(map(len, faltaban))
        for nombre, (suya, los_demas, el_mayor, _) in VUELVE_CON.items():
            demas = _parte(enero, *los_demas)
            siguen.update((nombre, len(c), n) for c, x in faltaban.items() for n in _se_dice(
                anio, c, x, _parte(_suyos(enero, c), *suya), {**demas, **_parte(_suyos(enero, _mayor(diciembre, c[:2])), *el_mayor)}, diciembre))
    return {largo_: {nombre: [f"{siguen[nombre, largo, n]} de {miran[largo]}" for n in cuales] for nombre, (_, _, _, cuales) in VUELVE_CON.items()}
            for largo_, largo in (("departamentos", 2), ("provincias", 4))}


def _mayor(diciembre: Casos, sin: str) -> str:
    """El departamento con más casos en las cuatro últimas semanas, sin contar ese."""
    tenian = den_archivo._cuantos(diciembre, range(9, 13))
    return max((d for d in tenian if len(d) == 2 and d != sin), key=tenian.get)


def _suyos(casos: Casos, lugar: str) -> Casos:
    return {c: v for c, v in casos.items() if c.startswith(lugar)}


def _parte(casos: Casos, num: int, den: int) -> Casos:
    """Esa parte de los casos de cada semana, repartida entre los distritos sin perder las fracciones. Con la división de cada casilla, las de 1 a 4 quedan
    en cero, y de un departamento con pocos casos, un quinto era un octavo."""
    van = [[(2 * num * n + den) // (2 * den) for n in accumulate(semana)] for semana in zip(*casos.values())]
    return {c: [v[i] - (v[i - 1] if i else 0) for v in van] for i, c in enumerate(casos)}


def _se_notaban(anio: int, diciembre: Casos) -> dict[str, dict]:
    """Los lugares con bastantes casos en las doce últimas semanas para notar que faltan, y lo que se guardaría de cada uno. El aviso es de hoy, y todo ya
    llegó."""
    hoy, doce = date(anio, 12, 31), range(1, 13)
    antes, m = den_lista.Anio(hoy, 12, diciembre, []), den_sala.Lectura(hoy, anio, {}, [], [])
    return {c: den_archivo._traia(m, c, antes, anio - 1, doce) for c, trae in den_archivo._cuantos(diciembre, doce).items() if trae >= den_archivo.FALTA_DESDE}


def _se_dice(anio: int, lugar: str, faltaba: dict, trae: Casos, demas: Casos, diciembre: Casos) -> list[int]:
    """Con cuántas semanas de enero se sigue diciendo que falta. El programa lo olvida la primera vez que pasa el límite, y ya no lo vuelve a decir."""
    hoy, viejo = date(anio, 12, 31), {"corte": f"{anio}-12-31", "semanas": 12, "casos": diciembre, "pais": []}

    def sigue(n: int) -> bool:
        m = den_sala.Lectura(hoy, anio, demas, [0] * n, [])
        return den_archivo._sigue(m._replace(casos=trae), lugar, faltaba, den_archivo._los_demas(m, faltaba, viejo, [lugar[:2]]))
    return [n for n in takewhile(sigue, range(1, max(EN_ENERO) + 1)) if n in EN_ENERO]


def umbrales(semanas: list[tuple[int, int]], casos: Casos) -> dict:
    """Pasa por los años ya cerrados los mismos avisos que mira la lista cada día, y cuenta en cuántas semanas habría salido cada uno. Lo que
    detiene la lista se busca en dos semanas solas, como a mediados de enero."""
    columnas = list(zip(*casos.values()))
    sale = Counter({"den-pais-salta": 0, "den-silencio": 0, "den-salto": 0, "semana-rara": 0, "pais-doble": 0})
    for t, v in _ventanas(semanas, casos):
        sale.update({a["codigo"] for f in AVISOS for a in f(v)}.union(_raras(_tramo(casos, t, 2))))
    pais = [sum(map(_contado, c)) for c in columnas]
    return {"semanas": len(semanas) - 11, **sale, "elPaisCambio": [round(_razon(pais, g), 2) for g in (1, 2, 3)], "menosCasos": min(map(sum, columnas)),
            "menosDistritos": min(sum(map(bool, c)) for c in columnas), "loVe": cuanto_ve(casos), "conFeriados": con_feriados(semanas, pais), "sinEseAnio": sin_ese_anio(semanas, pais),
            "callaEnFeriados": calla_en_feriados(semanas, casos), "noEmpiezan": no_empiezan(semanas, casos),
            "traenPoco": traen_poco(semanas, casos), "cruzaElAnio": cruza_el_anio(semanas, casos),
            "dobles": dobles(semanas, casos)}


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
    ap.add_argument("--a-medias", action="store_true", help="hasta dónde se ve un departamento que trae parte de sus casos, o que cuenta doble casi todos")
    ap.add_argument("--umbrales", type=Path, metavar="CARPETA")
    ap.add_argument("--corte", default="2026-49", help="con --umbrales: última semana con datos del Observatorio (año-semana)")
    ap.add_argument("--sala", type=Path, help="con --umbrales: una lectura de ``enso.tablero.den_sala`` para compararla con los libros")
    a = ap.parse_args(argv)
    if a.umbrales:
        print(json.dumps(_historia(a.umbrales, a.corte, a.sala), ensure_ascii=False))
        return 0
    if a.a_medias:
        print(json.dumps({n: a_medias(n) for n in escenas()}, ensure_ascii=False))
        return 0
    casos = simula()
    for c in casos if a.show else malos(casos):
        print(f"{c.veredicto:13} {c.clave:12} {c.cambio:26} {c.detalle[:150]}")
    print(f"{len(casos)} cambios: {dict(Counter(c.veredicto for c in casos))}; {len(malos(casos))} por arreglar")
    return 1 if malos(casos) else 0


if __name__ == "__main__":
    sys.exit(main())
