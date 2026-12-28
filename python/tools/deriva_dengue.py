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
import gzip
import json
import re
import shutil
import sys
import tempfile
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
ALLOWLIST: dict[tuple[str, str], str] = {("enero", "semanas-corridas-y-cortadas"): _ENERO, ("enero-tarde", "semanas-corridas-y-cortadas"): _ENERO}

Datos = dict[str, list]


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


def _sin_departamento(sala: dict) -> dict:
    """Un departamento deja de salir, en la tabla nacional y en la suya."""
    pais = sala["tablas"][PAIS]["datos"]
    i = pais["Departamento"].index("PIURA")
    nacional = {**sala["tablas"][PAIS], "datos": {k: v[:i] + v[i + 1:] for k, v in pais.items()}}
    return {**sala, "tablas": {**{n: t for n, t in sala["tablas"].items() if not n.startswith("PIURA")}, PAIS: nacional}}


def _otro_anio(cuanto: int) -> Callable[[dict], dict]:
    """El título dice otro año y los casos son los mismos: en enero la página puede cambiar de año antes que su tabla, o después."""
    def cambia(sala: dict) -> dict:
        return {**sala, "tablas": {n: {**t, "titulo": re.sub(r"(?<=, )\d{4}", lambda m: str(int(m[0]) + cuanto), t["titulo"])} for n, t in sala["tablas"].items()}}
    return cambia


CUADRAN: dict[str, Callable[[dict], dict]] = {
    "acumulados": _por_tabla(_acumulados), "al-reves": _por_tabla(_al_reves), "por-diez": _por_tabla(_por(10)), "por-dos": _por_tabla(_por(2)),
    "sin-casos": _por_tabla(_por(0)), "sin-la-ultima-semana": _por_tabla(_sin_la_ultima), "repite-la-anterior": _por_tabla(_repite_la_anterior),
    "ultima-en-cero": _por_tabla(_ultima_en_cero), "nombres-corridos": _por_tabla(_nombres_corridos),
    "sin-un-departamento": _sin_departamento, "titulo-del-anio-que-viene": _otro_anio(1), "titulo-del-anio-pasado": _otro_anio(-1)}


def _de_forma(cuerpo: bytes) -> list[tuple[str, Callable[[bytes], bytes]]]:
    """Los de cualquier respuesta. Las tablas de cada lugar y las semanas tienen la misma forma: se renombra una de cada una."""
    una = {"PIURA", "1"}
    return [(n, f) for n, f in de_forma(cuerpo) if not (c := n.partition("renombra:")[2]) or c in una | {PAIS} or not (c.isupper() or c.isdigit())]


# --- Las lecturas de cada escena --------------------------------------------------------------------------------------------

class Escena(NamedTuple):
    """La lectura ya archivada y la de hoy, con la hora de cada corrida, y la de hoy con las semanas mal numeradas."""
    antes: dict
    ayer: datetime
    ahora: dict
    hoy: datetime
    corridas: dict[str, dict]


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


def _muestra() -> dict:
    return json.loads(gzip.decompress(MUESTRA.read_bytes()))


def _todo_2026(sala: dict) -> dict:
    """La última lectura de 2026, con sus 52 semanas. La muestra tiene 50 cerradas: las dos últimas llevan los casos de la 48 y la 49."""
    return _con_semanas(sala, "2027-01-04", 2026, [*range(1, 51), 48, 49])


def _corridas(sala: dict, corte: str, anio: int, de: list[int], previa: int) -> dict[str, dict]:
    """La fuente empieza a contar una semana antes, una después, o una antes y sin la que quedaría más allá del corte."""
    formas = {"semanas-corridas": [previa, *de], "semanas-adelantadas": de[1:], "semanas-corridas-y-cortadas": [previa, *de[:-1]]}
    return {n: _con_semanas(sala, corte, anio, x) for n, x in formas.items()}


def escenas() -> dict[str, Escena]:
    """Un día cualquiera y dos de enero, cuando la sala ya solo trae el año nuevo y no hay un corte de ese año con qué compararla: el primero
    en que una semana suya entra al cálculo, y dos semanas después, si la sala no se pudo leer hasta entonces."""
    sala = _muestra()

    def enero(dia: str, desde: int) -> Escena:
        de = list(range(desde, 52))
        return Escena(_todo_2026(sala), _hora("2027-01-04"), _con_semanas(sala, dia, 2027, de), _hora(dia), _corridas(sala, dia, 2027, de, desde - 1))
    return {"diciembre": Escena(sala, _hora("2026-12-24"), {**sala, "corte": "2026-12-28"}, _hora("2026-12-28"),
                                _corridas(sala, "2026-12-28", 2026, list(range(1, 52)), 2)),
            "enero": enero("2027-01-14", 50), "enero-tarde": enero("2027-01-28", 48)}


def cambios(e: Escena) -> list[tuple[str, bytes]]:
    cuerpo = _bytes(e.ahora)
    return ([(n, f(cuerpo)) for n, f in _de_forma(cuerpo)] + [(n, _bytes(f(json.loads(cuerpo)))) for n, f in CUADRAN.items()]
            + [(n, _bytes(s)) for n, s in e.corridas.items()])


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

Casos = dict[str, list[int]]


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
        dengue.arma(den_sala.matriz(_bytes(e.antes)), Path(t), e.ayer)
        antes = _arma(Path(t), e.hoy, _bytes(e.ahora))
        return [_caso(nombre, n, lambda c=c: veredicto(antes, _arma(Path(t), e.hoy, c))) for n, c in cambios(e)]


def simula() -> list[Caso]:
    return [c for nombre, e in escenas().items() for c in _escena(nombre, e)] + cierres()


def malos(casos: list[Caso]) -> list[Caso]:
    return [c for c in casos if c.veredicto == SILENT and (c.clave, c.cambio) not in ALLOWLIST]


# --- Cuántas veces habría avisado sin motivo ----------------------------------------------------------------------------------

AVISOS = (den_lista.salto_del_pais, den_lista.silencios, den_lista.saltos)


def _razon(pais: list[int], g: int) -> float:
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


def _ventanas(semanas: list[tuple[int, int]], casos: Casos, pais: list[int]) -> Iterator[tuple[int, den_lista.Ventana]]:
    """Lo que habría mirado la lista al final de cada semana, ya con todos sus casos."""
    tapados = {c: [den_lista.tapa(n) for n in v] for c, v in casos.items()}
    contados = {c: [den_lista.TAPADO if n is None else float(n) for n in v] for c, v in tapados.items()}
    for t in range(12, len(semanas) + 1):
        yield t, den_lista.Ventana(semanas[t - 1], _tramo(contados, t, 12), _tramo(tapados, t, 12), pais[t - 12:t], [])


def umbrales(semanas: list[tuple[int, int]], casos: Casos) -> dict:
    """Pasa por los años ya cerrados los mismos avisos que mira la lista cada día, y cuenta en cuántas semanas habría salido cada uno. La
    copia se busca en dos semanas solas, como a mediados de enero."""
    columnas = list(zip(*casos.values()))
    pais, sale = [sum(c) for c in columnas], Counter({"den-pais-salta": 0, "den-silencio": 0, "den-salto": 0, "copiada": 0})
    for t, v in _ventanas(semanas, casos, pais):
        sale.update({a["codigo"] for f in AVISOS for a in f(v)}.union(_copiada(_tramo(casos, t, 2))))
    return {"semanas": len(semanas) - 11, **sale, "elPaisCambio": [round(_razon(pais, g), 2) for g in (1, 2, 3)], "menosCasos": min(pais),
            "menosDistritos": min(sum(map(bool, c)) for c in columnas)}


def _historia(carpeta: Path, corte: str) -> dict:
    from tools import dengue_entrena  # pide numpy y scipy: solo para esto

    p = dengue_entrena.lee_libros(carpeta, tuple(map(int, corte.split("-"))))
    return umbrales(p.semanas, {c: list(map(int, p.casos[:, i])) for i, c in enumerate(p.codigos)})


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--umbrales", type=Path, metavar="CARPETA")
    ap.add_argument("--corte", default="2026-49", help="con --umbrales: última semana con datos del Observatorio (año-semana)")
    a = ap.parse_args(argv)
    if a.umbrales:
        print(json.dumps(_historia(a.umbrales, a.corte), ensure_ascii=False))
        return 0
    casos = simula()
    for c in casos if a.show else malos(casos):
        print(f"{c.veredicto:13} {c.clave:12} {c.cambio:26} {c.detalle[:150]}")
    print(f"{len(casos)} cambios: {dict(Counter(c.veredicto for c in casos))}; {len(malos(casos))} por arreglar")
    return 1 if malos(casos) else 0


if __name__ == "__main__":
    sys.exit(main())
