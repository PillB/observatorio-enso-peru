"""La «Sala situacional diaria» de dengue del CDC Perú (MINSA): casos por distrito y semana del año en curso.

    python -m enso.tablero.den_sala --salida sala.json

La página se actualiza de lunes a viernes. Como la sala semanal (``ext_cdc``), es una aplicación Shiny: se le piden las
tablas por el mismo canal que usa su página. Son unas 40 consultas y tardan cerca de 20 segundos.

``lee`` entrega lo recibido, recortado, que es también lo que se archiva para las pruebas::

    {"corte": "2026-12-24", "tablas": {"TODOS": {"titulo": …, "datos": {"Departamento": […], "1": […]}}, "PIURA": {…},
     "PIURA - PAITA": {…}}}

``matriz`` lo convierte en casos por código de distrito, y lo rechaza si algo no cuadra: los distritos de cada
departamento tienen que sumar lo que dice la tabla nacional. La tabla de un departamento junta a los distritos que se llaman
igual (dos «Salitral» en Piura); esos se piden por provincia.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Callable, Iterable, NamedTuple, Optional

import httpx

from ..geo import gazetteer
from ..textnorm import fold
from . import ext_cdc
from .den_modelo import al_codigo_de_la_serie
from .ext_base import FuenteCaida
from .ext_salud import previa, se_de

PAGINA = "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue"
APLICACION = PAGINA.partition("?")[0]
TABLA, TITULO, AMBITO = "tab-tbl_casos_sem", "tab-tit_casos_sem", "tab-ctx_ambito"
PAIS = "TODOS"
SIN_CASOS = "No se presentan casos"
#: La sesión entera y cada consulta. Medido el 24-12-2026: 11 s y 0,4 s.
TOPE_S, ESPERA_INICIO_S, ESPERA_S = 240, 60, 25
#: Cuánto puede faltar sin invalidar la lectura: casos en distritos que no se reconocen, y diferencia de sumas.
TOLERANCIA = 0.01
#: Una casilla con menos casos que estos no se publica: podría señalar a una persona.
PRIVADO = 5
#: Desde cuántas casillas se mira si la tabla está copiada. Desde 2018, la semana con menos distritos con casos tuvo 12.
CASILLAS = 12
#: Y en un solo departamento o provincia: desde 2018, con ocho o más nunca fueron todas múltiplos de un mismo número.
CASILLAS_LUGAR = 8
#: Cuántos nombres que no se reconocen se dicen; de los demás, solo cuántos son.
NOMBRA = 10
_CORTE = re.compile(r"Corte diario:\s*(\d{2})-(\d{2})-(\d{4})")
_TITULO = re.compile(r"Casos de dengue según semana epidemiológica - (?P<lugar>.+?), (?P<anio>\d{4})")

#: Cómo escribe el CDC a estos distritos → su código. Sale de cruzar por código la lista de su Observatorio con la del INEI.
#: Los recién creados llevan su propio código del censo 2025; ``al_codigo_de_la_serie`` los devuelve al distrito de origen.
OTROS_NOMBRES = {
    ("01", "milpucc"): "010608", ("02", "pampas grande"): "020109", ("03", "ihuayllo"): "030407", ("03", "sana"): "030412",
    ("03", "huaillati"): "030704", ("03", "mariscal gamarra"): "030703", ("05", "hualla"): "051010", ("08", "kimbiri"): "080907",
    ("12", "san juan de iscos"): "120906", ("12", "san pedro de sano"): "120132", ("12", "sangani"): "120307",
    ("16", "santa rosa de loreto"): "160405"}


class Lectura(NamedTuple):
    corte: date
    anio: int
    #: Código → casos de las semanas 1 a la última. Solo los distritos con algún caso en el año.
    casos: dict[str, list[int]]
    #: Total del país por semana, según la tabla nacional.
    pais: list[int]
    avisos: list[dict]


def aviso(codigo: str, texto: str) -> dict:
    return {"codigo": codigo, "texto": texto}


# --- Pedir ---------------------------------------------------------------------------------------------------------------

def _inicio() -> dict:
    cliente = {**ext_cdc._CLIENTE, "url_pathname": "/maps2/shiny_sala_diaria_web/", "url_search": "?enf=dengue"}
    return {"tab-tend_modo": "SEMANAL", "tab-edad_tipo": "CASOS", "tab-sel_enf": "DENGUE", "tab-tabs_main": "Matrices semanales",
            "tab-pills_tendencias": "Tendencia general", "tab-pills_indicadores": "pill_dep", "tab-pills_matrices": "casos_sem",
            "tab-run:shiny.action": 0, "tab-sel_dep": PAIS, "tab-sel_prov": "TODAS", "tab-sel_dist": "TODOS",
            "tab-sel_diresa": "LIMA REGIÓN", "tab-sel_ambito": "DEP",
            **{f".clientdata_output_{s}_hidden": False for s in (TABLA, TITULO, AMBITO)},
            **{f".clientdata_{k}": v for k, v in cliente.items()}}


def _lugar(titulo: str) -> str:
    m = _TITULO.search(str(titulo))
    if not m:
        raise FuenteCaida(f"el título de la tabla cambió: {str(titulo)[:80]!r}")
    return m["lugar"]


def _es_de(titulo: str, *lugar: str) -> bool:
    """El título prueba de qué lugar es la tabla: la de la consulta anterior puede llegar tarde."""
    return fold(_lugar(titulo)) == fold(" - ".join(lugar))


def _datos(valor) -> dict:
    try:
        return valor["x"]["tag"]["attribs"]["data"]
    except (KeyError, TypeError) as exc:
        raise FuenteCaida("la tabla por distrito y semana cambió de forma") from exc


def _partes(mensaje: dict) -> dict:
    """Los valores de un mensaje. Donde no hay casos, la aplicación no manda la tabla: manda un error que lo dice."""
    vacia = SIN_CASOS in str((mensaje.get("errors") or {}).get(TABLA))
    return {**(mensaje.get("values") or {}), **({TABLA: None} if vacia else {})}


class Sala(ext_cdc.Sesion):
    """Una sesión con la sala diaria: primero la tabla nacional; después, la de cada lugar que se pida."""

    def __init__(self, fetcher, **reloj):
        super().__init__(fetcher, pagina=APLICACION, tope_s=TOPE_S, **reloj)
        self.manda("init", _inicio())

    def tabla(self, departamento: str = PAIS, provincia: Optional[str] = None) -> dict:
        if departamento == PAIS:
            return self._recibe(ESPERA_INICIO_S, "Perú")
        self.clics += 1
        if provincia:  # la lista de provincias depende del departamento: van en dos mensajes, como en la página
            self.manda("update", {"tab-sel_dep": departamento})
            self.manda("update", {"tab-sel_prov": provincia})
        else:
            self.manda("update", {"tab-sel_dep": departamento, "tab-sel_prov": "TODAS", "tab-sel_dist": "TODOS"})
        self.manda("update", {"tab-run:shiny.action": self.clics})
        return self._recibe(ESPERA_S, *(n for n in (departamento, provincia) if n))

    def _recibe(self, segundos: float, *lugar: str) -> dict:
        fin, vistos = min(self.tope, self.reloj() + segundos), {}
        while self.reloj() < fin:
            for m in ext_cdc._mensajes(self._llega()):
                vistos.update(_partes(m))
            if {TITULO, TABLA} <= set(vistos) and _es_de(vistos[TITULO], *lugar):
                return {"titulo": vistos[TITULO], "datos": vistos[TABLA] and _datos(vistos[TABLA]) or {"Distrito": []}}
        raise FuenteCaida(f"no llegó la tabla de {' - '.join(lugar)}")


def _repetidos(departamento: str, datos: dict) -> list[str]:
    """Las provincias que hay que pedir aparte: las de los distritos con casos que comparten nombre en el departamento."""
    dep = _departamento(departamento)
    codigos = [c for n in datos.get("Distrito", []) for c in (_codigos(dep, n) if len(_codigos(dep, n)) > 1 else [])]
    return sorted({gazetteer().provs[c[:4]]["name"] for c in codigos})


def lee(fetcher, sesion: Callable[..., Sala] = Sala) -> bytes:
    """La página primero, con las reglas del observatorio (robots.txt, verificaciones, plazos); después, su sesión."""
    m = _CORTE.search(fetcher.get([PAGINA], archive=False).text)
    if not m:
        raise FuenteCaida("su página ya no dice el corte diario")
    s = sesion(fetcher)
    tablas = {PAIS: s.tabla()}
    for dep in tablas[PAIS]["datos"].get("Departamento", []):
        tablas[dep] = s.tabla(dep)
        for prov in _repetidos(dep, tablas[dep]["datos"]):
            tablas[f"{dep} - {prov}"] = s.tabla(dep, _en_mayusculas(prov))
    corte = date(int(m[3]), int(m[2]), int(m[1]))
    return json.dumps({"corte": corte.isoformat(), "tablas": tablas}, ensure_ascii=False, separators=(",", ":")).encode()


def _en_mayusculas(nombre: str) -> str:
    """Como la lista de la página: en mayúsculas y sin tildes, pero con eñe («CAÑETE»)."""
    return "Ñ".join(fold(t).upper() for t in re.split("[ñÑ]", nombre))


# --- Nombres ---------------------------------------------------------------------------------------------------------------

def _limpio(nombre: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", fold(re.sub(r"\(.*?\)", "", nombre))).strip()


@lru_cache(maxsize=1)
def _indice() -> dict[tuple[str, str], tuple[str, ...]]:
    out: dict[tuple[str, str], tuple[str, ...]] = {k: (c,) for k, c in OTROS_NOMBRES.items()}
    for c, d in gazetteer().dists.items():
        clave = (c[:2], _limpio(d["name"]))
        out[clave] = (*out.get(clave, ()), c)
    return out


def _codigos(dep: str, nombre: str) -> tuple[str, ...]:
    """Los códigos de ese nombre en ese departamento. Solo nombres oficiales y los de ``OTROS_NOMBRES``: nada parecido."""
    return _indice().get((dep, _limpio(nombre)), ())


@lru_cache(maxsize=64)
def _departamento(nombre: str) -> str:
    codigos = [c for c, d in gazetteer().deps.items() if _limpio(d["name"]) == _limpio(nombre)]
    if len(codigos) != 1:
        raise FuenteCaida(f"departamento desconocido: {nombre[:40]!r}")
    return codigos[0]


# --- Convertir y comprobar -----------------------------------------------------------------------------------------------

def _filas(tabla: dict, columna: str, semanas: int) -> list[tuple[str, list[int]]]:
    """(nombre, casos de la semana 1 a la última). Una semana sin casos no trae columna: es un cero, y la suma con la tabla
    nacional lo comprueba. Un hueco o un texto dentro de una columna no lo es: la tabla cambió."""
    d = tabla["datos"]
    if columna not in d:
        raise FuenteCaida(f"la tabla ya no trae la columna «{columna}»")
    filas = []
    for i, nombre in enumerate(d[columna]):
        casos = [d[str(s)][i] if str(s) in d else 0 for s in range(1, semanas + 1)]
        if any(isinstance(n, bool) or not isinstance(n, int) or n < 0 for n in casos):
            raise FuenteCaida(f"{_legible(str(nombre))}: una semana no trae un número de casos")
        filas.append((str(nombre), casos))
    return filas


def _suma(filas) -> list[int]:
    return [sum(c) for c in zip(*filas)]


def _ultima(datos: dict, empezadas: int) -> int:
    """La última que trae. Las que ya habían empezado vienen seguidas; de las demás, un caso con la fecha mal escrita puede dejar un hueco."""
    semanas = sorted(int(k) for k in datos if k.isdigit())
    ya = [s for s in semanas if s <= empezadas]
    if not semanas or ya != list(range(1, len(ya) + 1)) or semanas[-1] > 53:
        raise FuenteCaida(f"las semanas de la tabla nacional no son seguidas: {semanas[:3]}…{semanas[-3:]}")
    return semanas[-1]


class _Pais:
    """Arma los casos por código, departamento por departamento, y anota lo que no se pudo ubicar."""

    def __init__(self, tablas: dict, semanas: int):
        self.tablas, self.semanas = tablas, semanas
        self.casos: dict[str, list[int]] = {}
        self.perdidos: list[tuple[str, int]] = []

    def _pon(self, codigo: str, casos: list[int]) -> None:
        c = al_codigo_de_la_serie(codigo)
        self.casos[c] = _suma([self.casos[c], casos]) if c in self.casos else casos

    def departamento(self, nombre: str, esperado: list[int]) -> Optional[int]:
        """Devuelve en cuántos casos se aparta de la tabla nacional (0 si cuadra)."""
        dep, propio = _departamento(nombre), [0] * self.semanas
        for distrito, casos in _filas(self.tablas[nombre], "Distrito", self.semanas):
            propio = _suma([propio, casos])
            codigos = _codigos(dep, distrito)
            if len(codigos) == 1:
                self._pon(codigos[0], casos)
            elif codigos:
                self._homonimos(nombre, distrito, codigos, casos)
            else:
                self.perdidos.append((f"{distrito} ({nombre})", sum(casos)))
        return sum(abs(a - b) for a, b in zip(propio, esperado))

    def _homonimos(self, departamento: str, distrito: str, codigos: tuple[str, ...], juntos: list[int]) -> None:
        partes = {}
        for c in codigos:
            tabla = self.tablas.get(f"{departamento} - {gazetteer().provs[c[:4]]['name']}")
            filas = _filas(tabla, "Distrito", self.semanas) if tabla else []
            partes[c] = next((casos for n, casos in filas if _limpio(n) == _limpio(distrito)), [0] * self.semanas)
        if _suma(partes.values()) != juntos:
            self.perdidos.append((f"{distrito} ({departamento}, dos distritos con ese nombre)", sum(juntos)))
            return
        for c, casos in partes.items():
            if any(casos):
                self._pon(c, casos)


def _avisa_sumas(malas: dict[str, int], total: int) -> list[dict]:
    if sum(malas.values()) > TOLERANCIA * total:
        raise FuenteCaida(f"los distritos no suman lo que dice la tabla nacional: {', '.join(malas)}", str(malas))
    return [aviso("den-suma", f"{n}: sus distritos se apartan en {d} casos de la tabla nacional.") for n, d in malas.items()]


def _legible(nombre: str) -> str:
    """Un nombre que no se reconoce va al registro de la corrida y a una incidencia pública: solo letras, números, comas,
    paréntesis y guiones, en un renglón y corto. Así no lleva órdenes, menciones ni enlaces."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s(),'-]", " ", nombre)).strip()[:60]


def _avisa_perdidos(perdidos: list[tuple[str, int]], total: int) -> list[dict]:
    dichos, mas = sorted(perdidos, key=lambda p: -p[1])[:NOMBRA], len(perdidos) - NOMBRA
    if sum(n for _, n in perdidos) > TOLERANCIA * total:
        raise FuenteCaida("hay distritos que no se reconocen con más del 1 % de los casos: " + "; ".join(_legible(n) for n, _ in dichos))
    return [aviso("den-sin-codigo", f"{_legible(n)}: no está en la lista de distritos y no entra en el orden"
                  f" ({f'{c} casos' if c >= PRIVADO else 'menos de 5 casos'} en el año).") for n, c in dichos] + (
        [aviso("den-sin-codigo", f"Otros nombres que no están en la lista de distritos y no entran en el orden: {mas}.")] if mas > 0 else [])


def _empezadas(anio: int, corte: date) -> int:
    """Cuántas semanas de ese año habían empezado el día del corte."""
    hoy = se_de(corte)
    return hoy[1] if hoy[0] == anio else (previa(anio + 1, 1)[1] if hoy[0] > anio else 0)


def _en_fecha(anio: int, pais: list[int], corte: date) -> tuple[int, list[dict]]:
    """Cuántas semanas valen. Una que no había empezado el día del corte, o que ese año no tiene, no puede traer casos: con unos pocos es una
    fecha mal escrita y no se cuentan; con más, la tabla es de otro año. En enero la página puede cambiar de año en el título y seguir con la
    tabla del que terminó: cuadra todo, y diciembre pasaría por el año nuevo."""
    valen = min(len(pais), _empezadas(anio, corte))
    if sum(pais[valen:]) > TOLERANCIA * sum(pais) or not valen:
        raise FuenteCaida(f"trae hasta la semana {len(pais)} de {anio} y su corte es del {corte}")
    return valen, [aviso("den-semana-futura", f"La fuente trae unos pocos casos en semanas de {anio} que no habían empezado el {corte:%d/%m/%Y}: "
                         "no se cuentan.")] * any(pais[valen:])


def _veces(casillas: Iterable[int], desde: int) -> int:
    """Por cuánto está multiplicado todo: 1 si nada, o si hay muy pocas casillas para saberlo (``tools.deriva_dengue --umbrales``). Solo con las que se
    publican: si se miraran también las de 1 a 4, decir que todas son múltiplos de 3 diría que cada una de esas es un 3."""
    con = [n for n in casillas if n >= PRIVADO]
    return math.gcd(*con) if len(con) >= desde and len(set(con)) > 1 else 1


def _contada_una_vez(casos: dict[str, list[int]]) -> None:
    """Un cruce que repite cada fila al armar la tabla deja todas las sumas cuadrando, y cada casilla sale por dos."""
    if _veces((n for v in casos.values() for n in v), CASILLAS) > 1:
        raise FuenteCaida("los casos de todos los distritos son múltiplos de un mismo número: la fuente los está contando varias veces")


def por_lugar(casos: dict[str, list], largo: int) -> dict[str, list]:
    """Las series de cada departamento (``largo`` 2) o de cada provincia (4)."""
    out: dict[str, list] = {}
    for codigo, v in sorted(casos.items()):
        out.setdefault(codigo[:largo], []).append(v)
    return out


def nombra(codigo: str) -> str:
    """El departamento, o la provincia con el suyo."""
    dep = gazetteer().deps[codigo[:2]]["name"]
    return dep if len(codigo) == 2 else f"Provincia de {gazetteer().provs[codigo]['name']}, {dep}"


def sin_repetir(lugares: Iterable[str]) -> list[str]:
    """Si sale el departamento entero, sus provincias ya no se dicen."""
    todos = set(lugares)
    return sorted(c for c in todos if len(c) == 2 or c[:2] not in todos)


def _avisa_dobles(casos: dict[str, list[int]]) -> list[dict]:
    """La sala se pide departamento por departamento: uno solo puede venir repetido, o una de sus provincias."""
    dobles = [c for largo in (2, 4) for c, filas in por_lugar(casos, largo).items() if _veces((n for v in filas for n in v), CASILLAS_LUGAR) > 1]
    return [aviso("den-doble", f"{nombra(c)}: todas las cifras de 5 casos o más de sus distritos son múltiplos de un mismo número. La fuente puede estar contándolos "
                  "varias veces: compruébelo antes de usar su lugar en la lista.") for c in sin_repetir(dobles)]


def matriz(crudo: bytes) -> Lectura:
    d = json.loads(crudo)
    tablas, corte = d["tablas"], date.fromisoformat(d["corte"])
    anios = {_TITULO.search(t["titulo"])["anio"] for t in tablas.values()}
    if len(anios) != 1:
        raise FuenteCaida(f"las tablas son de años distintos: {sorted(anios)}")
    anio = int(anios.pop())
    semanas = _ultima(tablas[PAIS]["datos"], _empezadas(anio, corte))
    nacional = _filas(tablas[PAIS], "Departamento", semanas)
    if not nacional:
        raise FuenteCaida("la tabla nacional llegó vacía")
    pais, armado = _suma([c for _, c in nacional]), _Pais(tablas, semanas)
    malas = {_legible(n): dif for n, casos in nacional if (dif := armado.departamento(n, casos))}
    avisos = _avisa_sumas(malas, sum(pais)) + _avisa_perdidos(armado.perdidos, sum(pais))
    valen, sobran = _en_fecha(anio, pais, corte)
    casos = {c: v[:valen] for c, v in armado.casos.items()}
    _contada_una_vez(casos)
    return Lectura(corte, anio, casos, pais[:valen], avisos + sobran + _avisa_dobles(casos))


def main(argv: Optional[list[str]] = None) -> int:
    from ..fetch import Fetcher, FetchError

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--salida", type=Path, required=True)
    o = ap.parse_args(argv)
    fetcher = Fetcher(timeout=60, retries=2, polite_delay=0.25, allow_archive=False, max_seconds=120, robots=True)
    try:
        crudo = lee(fetcher)
        m = matriz(crudo)
    except (FuenteCaida, FetchError, httpx.HTTPError) as exc:
        print(f"::error::den-sala-caida: {' '.join(str(exc).split())}", file=sys.stderr)
        return 2
    o.salida.write_bytes(crudo)
    print(f"Corte {m.corte}, {m.anio} hasta la SE {len(m.pais)}: {sum(m.pais)} casos en {len(m.casos)} distritos")
    for a in m.avisos:
        print(f"::warning::{a['codigo']}: {a['texto']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
