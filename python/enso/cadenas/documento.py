"""Arma el documento de «Cómo se conecta» (``tablero-cadenas/1``) con lo que haya, y dice lo que falta.

Junta las series semanales con lo que entreguen los modelos. Aquí no se estima ni se pronostica nada: sin un efecto probado, todo el cambio
queda «sin explicar», y sin un pronóstico examinado no va ninguno. Qué puede decir cada parte lo decide ``documento.js``, la misma revisión
de la página; ``revisa`` la llama con Node. Cómo se junta una semana lo decide ``series.py``, igual que para los modelos.

Uso, desde ``python/``::

    python -m enso.cadenas.documento CARPETA salida.json [PARTES]

``CARPETA`` trae siea-ingreso.csv.gz, siea-origen.csv.gz y siea-precio-lima.csv.gz. ``PARTES``, si va, trae un JSON por equipo
(efectos.json, pronosticos.json…) con las listas del documento que ese equipo llena.
"""

from __future__ import annotations

import csv
import gzip
import json
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import fmean, median
from typing import Callable, Iterable, NamedTuple, Optional

import numpy as np

from . import origenes
from .series import DIAS, regla_de

REPO = Path(__file__).resolve().parents[3]
REVISION = REPO / "public/assets/js/tablero/cadenas/documento.js"
ESQUEMA = "tablero-cadenas/1"
SIEA = {"institucion": "MIDAGRI, tablero de abastecimiento y precios (SIEA)", "url": "https://siea.midagri.gob.pe/"}
#: Los cinco de la primera cadena: se guardan poco, vienen de pocos lugares y pesan mucho.
ALIMENTOS = {"papa": "Papa", "limon": "Limón", "cebolla": "Cebolla", "zanahoria": "Zanahoria", "tomate": "Tomate"}
SEMANAS_SERIE, ANTES, MAX_DIAS = 104, 4, 14
SEMANA = timedelta(days=7)


class Medida(NamedTuple):
    archivo: str
    serie: str
    grupo: str
    nombre: str
    unidad: str
    decimales: int
    #: Días que la semana tiene que traer para mostrarse. Un modelo puede completar las toneladas que faltan; la pantalla no: diría que llegaron.
    minimo: int
    #: Lo usual. En las toneladas, el promedio: lo usual de los lugares suma lo usual del total.
    resume: Callable
    como: str


MEDIDAS = {
    "abasto": Medida("siea-ingreso.csv.gz", "ingreso", "abasto", "{} que llega a Lima", "toneladas por semana", 0, DIAS, fmean, "promedio"),
    "precio": Medida("siea-precio-lima.csv.gz", "precio-mayor", "precio", "{}, precio al por mayor en Lima", "soles por kilo", 2, 0, median, "mediana"),
}
#: Lo que creemos que empuja y todavía no se mide. Se dibuja sin cifra: callarlo haría creer que no influye.
FALTAN = {"lluvia": ("clima", "Lluvia en los valles de origen", "mm por semana", -1), "vias": ("vias", "Vías cerradas desde el origen", "días cerrados", -1),
          "diesel": ("combustible", "Diésel", "soles por galón", 1)}


# --- De días a semanas ------------------------------------------------------------------------------------------------------

def lunes(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def dias(ruta: Path, series: Iterable[str]) -> dict[str, dict[date, float]]:
    """serie → día → valor, solo de las series pedidas. Que falte una entera es un error, no un hueco."""
    pide, salen = set(series), defaultdict(dict)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            if fila["serie"] in pide:
                salen[fila["serie"]][date.fromisoformat(fila["fecha"])] = float(fila["valor"])
    if faltan := sorted(pide - set(salen)):
        raise ValueError(f"{ruta.name} no trae {', '.join(faltan)}")
    return dict(salen)


def semanas(por_dia: dict[date, float], serie: str, minimo: int = 0) -> dict[date, Optional[float]]:
    """Lunes → lo de esa semana, con la regla de ``series.py``. Si no alcanza queda en None: la semana existe y no se sabe cuánto fue."""
    desde = lunes(min(por_dia))
    cubo = np.full(((max(por_dia) - desde).days // DIAS + 1, DIAS), np.nan)
    for dia, v in por_dia.items():
        cubo[divmod((dia - desde).days, DIAS)] = v
    juntas = np.where(np.isfinite(cubo).sum(1) >= minimo, regla_de(serie).junta(cubo, None), np.nan)
    return {desde + SEMANA * n: float(v) if np.isfinite(v) else None for n, v in enumerate(juntas)}


def usual(por_semana: dict[date, Optional[float]], semana: date, m: Medida) -> Optional[dict]:
    """La misma época (dos semanas a cada lado) en los cinco años anteriores. Con menos de tres años, no se dice."""
    hay = [s for s in origenes.vecinas(semana) if por_semana.get(s) is not None]
    anios = len({(semana - s).days // 350 for s in hay})
    if anios < 3:
        return None
    return {"valor": m.resume(por_semana[s] for s in hay), "como": f"{m.como} de la misma época en los {anios} años anteriores"}


# --- Las partes del documento -----------------------------------------------------------------------------------------------

def cerrada(por_semana: dict[date, Optional[float]], corte: date) -> dict[date, Optional[float]]:
    """Solo semanas que ya terminaron el día del corte: una a medias se lee como una caída."""
    return {s: v for s, v in por_semana.items() if s + timedelta(days=6) <= corte}


def nodo(ident: str, m: Medida, alimento: str, por_semana: dict[date, Optional[float]]) -> dict:
    """Cada semana lleva la fecha de su domingo: hasta ese día llega lo que dice."""
    ultima = max(por_semana)
    fin = {s: (s + timedelta(days=6)).isoformat() for s in por_semana}
    red = lambda v: None if v is None else round(v, m.decimales)  # noqa: E731
    v, normal = red(por_semana[ultima]), usual(por_semana, ultima, m)
    hoy = {"valor": v, "fecha": fin[ultima]} if v is not None else {"valor": None, "motivo": "la última semana vino con días sin reportar"}
    return {"id": ident, "nombre": m.nombre.format(alimento), "grupo": m.grupo, "lugar": "lima-mayor", "unidad": m.unidad, "hoy": hoy,
            "normal": normal and {**normal, "valor": red(normal["valor"])}, "fuente": SIEA, "maxDias": MAX_DIAS,
            "serie": [[fin[s], red(por_semana[s])] for s in sorted(por_semana)[-SEMANAS_SERIE:]]}


def ultimo_dia(por_dia: dict[date, float], corte: date, decimales: int) -> dict:
    """El último día con precio. Una media semanal llega tarde: el limón pasó de 2,17 a 5,72 soles de un día al otro, y la semana aún no lo decía."""
    dia = max(d for d in por_dia if d <= corte)
    return {"valor": round(por_dia[dia], decimales), "fecha": dia.isoformat()}


def vacio(ident: str) -> dict:
    grupo, nombre, unidad, _ = FALTAN[ident]
    return {"id": ident, "nombre": nombre, "grupo": grupo, "lugar": "PE", "unidad": unidad, "hoy": {"valor": None, "motivo": "todavía no está conectada su fuente"},
            "normal": None, "serie": [], "fuente": None, "maxDias": None}


def aporte(ident: str, por_semana: dict[date, Optional[float]]) -> Optional[dict]:
    """El cambio en cuatro semanas, en %. Mientras ningún efecto esté probado, entero sin explicar."""
    ultima = max(por_semana)
    antes, ahora = por_semana.get(ultima - SEMANA * ANTES), por_semana[ultima]
    if not antes or ahora is None:
        return None
    total = round(100 * (ahora / antes - 1), 1)
    return {"nodo": ident, "desde": (ultima - SEMANA * ANTES + timedelta(days=6)).isoformat(), "hasta": (ultima + timedelta(days=6)).isoformat(),
            "total": total, "partes": [], "sinExplicar": total}


def pendientes(clave: str, alimento: str) -> list[dict]:
    """Los vínculos de un alimento, todos sin medir."""
    def v(de: str, a: str, signo: int, frase: str) -> dict:
        return {"id": f"{de}>{a}", "de": de, "a": a, "signo": signo, "evidencia": "sin-dato", "frase": frase}
    ab, pr, n = f"abasto-{clave}", f"precio-{clave}", alimento.lower()
    return [v("lluvia", ab, -1, f"Creemos que la lluvia en el origen reduce lo que llega de {n}. Todavía no está medido"),
            v("vias", ab, -1, f"Creemos que una vía cerrada reduce lo que llega de {n}. Todavía no está medido"),
            v("diesel", pr, 1, f"Creemos que el diésel encarece el transporte de {n}. Todavía no está medido"),
            v(ab, pr, -1, f"Creemos que si llega menos {n} su precio cambia. Todavía no está medido")]


def arma(carpeta: Path, corte: date, ahora: datetime) -> dict:
    """``corte``: el último día con datos completos. Lo que sigue no entra."""
    nodos, aportes, enlaces, hasta, de_donde = [], [], [], [], []
    salidas = origenes.lee(carpeta, ALIMENTOS)
    for tipo, m in MEDIDAS.items():
        leidas = dias(carpeta / m.archivo, [f"{m.serie}.{c}" for c in ALIMENTOS])
        for clave, alimento in ALIMENTOS.items():
            serie = cerrada(semanas(leidas[f"{m.serie}.{clave}"], m.serie, m.minimo), corte)
            nodos.append(nodo(f"{tipo}-{clave}", m, alimento, serie))
            if tipo == "precio":
                nodos[-1]["reciente"] = ultimo_dia(leidas[f"{m.serie}.{clave}"], corte, m.decimales)
            aportes.append(aporte(f"{tipo}-{clave}", serie))
            hasta.append(max(serie) + timedelta(days=6))
            if tipo == "abasto":
                de_donde.append(origenes.arma(clave, salidas[clave], serie))
    for clave, alimento in ALIMENTOS.items():
        enlaces += pendientes(clave, alimento)
    return {"schema": ESQUEMA, "demo": False, "examen": None, "generado": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "datosHasta": max(hasta).isoformat(), "nodos": [*(vacio(i) for i in FALTAN), *nodos], "enlaces": enlaces, "juntos": [], "origenes": de_donde,
            "aportes": [a for a in aportes if a], "pronosticos": [], "respuestas": []}


#: Qué hace que dos cosas de una lista sean la misma. Lo que trae un equipo ocupa el lugar de lo que había.
MISMO = {"nodos": ("id",), "origenes": ("nodo",), "enlaces": ("de", "a"), "juntos": ("a", "b", "sobre"), "aportes": ("nodo",), "pronosticos": ("nodo",),
         "respuestas": ("de", "a")}


def une(doc: dict, parte: dict, nombre: str) -> dict:
    """El documento con lo que entregó un equipo. Dos respuestas a lo mismo dentro de una entrega no se eligen aquí: es un error de esa entrega."""
    if ajenas := sorted(set(parte) - set(MISMO) - {"examen"}):
        raise ValueError(f"{nombre} trae {', '.join(ajenas)}, que no es de ninguna lista del documento")
    salen = {**doc, "examen": parte.get("examen", doc["examen"])}
    for lista, claves in MISMO.items():
        nuevas = {tuple(x.get(k) for k in claves): x for x in parte.get(lista, [])}
        if len(nuevas) < len(parte.get(lista, [])):
            raise ValueError(f"{nombre} repite algo en «{lista}»: no se sabe cuál vale")
        quedan = {tuple(x.get(k) for k in claves): x for x in doc[lista]}
        salen[lista] = list({**quedan, **nuevas}.values())
    return salen


def con_partes(doc: dict, carpeta: Path) -> dict:
    for ruta in sorted(carpeta.glob("*.json")):
        doc = une(doc, json.loads(ruta.read_text(encoding="utf-8")), ruta.name)
    return doc


def revisa(ruta: Path) -> str:
    """Lo que responde la revisión de la página: vacío si el documento sirve, o la regla que rompe."""
    orden = "import(process.argv[1]).then(async (m) => m.revisa(JSON.parse(await (await import('node:fs/promises')).readFile(process.argv[2], 'utf8')))).catch((e) => { console.error(e.message); process.exit(1); })"
    r = subprocess.run(["node", "-e", orden, REVISION.as_uri(), str(ruta)], capture_output=True, text=True, timeout=60, check=False)
    return "" if r.returncode == 0 else r.stderr.strip() or f"node terminó con {r.returncode}"


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    ahora, salida = datetime.now(timezone.utc), Path(argv[1])
    # La lectura del día puede estar a medias: se corta en ayer, hora de Lima.
    doc = arma(Path(argv[0]), (ahora - timedelta(hours=5)).date() - timedelta(days=1), ahora)
    doc = con_partes(doc, Path(argv[2])) if len(argv) == 3 else doc
    salida.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if falla := revisa(salida):
        print(f"::error::El documento de «Cómo se conecta» no sirve: {falla}")
        return 1
    print(f"{len(doc['nodos'])} nodos, {len(doc['enlaces'])} vínculos, datos hasta {doc['datosHasta']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
