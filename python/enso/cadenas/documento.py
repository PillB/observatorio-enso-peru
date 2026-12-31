"""Arma el documento de «Cómo se conecta» (``tablero-cadenas/1``) con lo que haya, y dice lo que falta.

Junta las series semanales con lo que entreguen los modelos. Aquí no se estima ni se pronostica nada: sin un efecto probado, todo el cambio
queda «sin explicar», y sin un pronóstico examinado no va ninguno. Qué puede decir cada parte lo decide ``documento.js``, la misma revisión
de la página; ``revisa`` la llama con Node.

Uso, desde ``python/``::

    python -m enso.cadenas.documento CARPETA salida.json     # CARPETA: siea-ingreso.csv.gz y siea-precio-lima.csv.gz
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
from typing import Iterable, NamedTuple, Optional

REPO = Path(__file__).resolve().parents[3]
REVISION = REPO / "public/assets/js/tablero/cadenas/documento.js"
ESQUEMA = "tablero-cadenas/1"
SIEA = {"institucion": "MIDAGRI, tablero de abastecimiento y precios (SIEA)", "url": "https://siea.midagri.gob.pe/"}
#: Los cinco de la primera cadena: se guardan poco, vienen de pocos lugares y pesan mucho.
ALIMENTOS = {"papa": "Papa", "limon": "Limón", "cebolla": "Cebolla", "zanahoria": "Zanahoria", "tomate": "Tomate"}
#: Con menos días, la suma de la semana parecería una caída. El precio se toma de lunes a sábado y aguanta más huecos.
DIAS_INGRESO, DIAS_PRECIO = 7, 3
ANIOS, SEMANAS_SERIE, ANTES, MAX_DIAS = 5, 104, 4, 14
SEMANA = timedelta(days=7)


class Medida(NamedTuple):
    archivo: str
    serie: str
    grupo: str
    nombre: str
    unidad: str
    minimo: int
    junta: object
    decimales: int


MEDIDAS = {
    "abasto": Medida("siea-ingreso.csv.gz", "ingreso", "abasto", "{} que llega a Lima", "toneladas por semana", DIAS_INGRESO, sum, 0),
    "precio": Medida("siea-precio-lima.csv.gz", "precio-mayor", "precio", "{}, precio al por mayor en Lima", "soles por kilo", DIAS_PRECIO, fmean, 2),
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


def semanas(por_dia: dict[date, float], minimo: int, junta) -> dict[date, Optional[float]]:
    """Lunes → lo de esa semana. Con menos días que ``minimo`` queda en None: la semana existe y no se sabe cuánto fue."""
    grupos: dict[date, list[float]] = defaultdict(list)
    for dia, v in por_dia.items():
        grupos[lunes(dia)].append(v)
    desde, hasta = min(grupos), max(grupos)
    todas = [desde + SEMANA * n for n in range((hasta - desde).days // 7 + 1)]
    return {s: junta(grupos[s]) if len(grupos.get(s, ())) >= minimo else None for s in todas}


def usual(por_semana: dict[date, Optional[float]], semana: date) -> Optional[dict]:
    """La mediana de la misma época (dos semanas a cada lado) en los cinco años anteriores. Con menos de tres años, no se dice."""
    valores, anios = [], set()
    for n in range(1, ANIOS + 1):
        centro = semana - timedelta(days=364 * n)
        for k in range(-2, 3):
            v = por_semana.get(centro + SEMANA * k)
            if v is not None:
                valores.append(v)
                anios.add(centro.year)
    if len(anios) < 3:
        return None
    return {"valor": median(valores), "como": f"mediana de la misma época en los {len(anios)} años anteriores"}


# --- Las partes del documento -----------------------------------------------------------------------------------------------

def cerrada(por_semana: dict[date, Optional[float]], corte: date) -> dict[date, Optional[float]]:
    """Solo semanas que ya terminaron el día del corte: una a medias se lee como una caída."""
    return {s: v for s, v in por_semana.items() if s + timedelta(days=6) <= corte}


def nodo(ident: str, m: Medida, alimento: str, por_semana: dict[date, Optional[float]]) -> dict:
    """Cada semana lleva la fecha de su domingo: hasta ese día llega lo que dice."""
    ultima = max(por_semana)
    fin = {s: (s + timedelta(days=6)).isoformat() for s in por_semana}
    red = lambda v: None if v is None else round(v, m.decimales)  # noqa: E731
    v, normal = red(por_semana[ultima]), usual(por_semana, ultima)
    hoy = {"valor": v, "fecha": fin[ultima]} if v is not None else {"valor": None, "motivo": "la última semana vino con días sin reportar"}
    return {"id": ident, "nombre": m.nombre.format(alimento), "grupo": m.grupo, "lugar": "lima-mayor", "unidad": m.unidad, "hoy": hoy,
            "normal": normal and {**normal, "valor": red(normal["valor"])}, "fuente": SIEA, "maxDias": MAX_DIAS,
            "serie": [[fin[s], red(por_semana[s])] for s in sorted(por_semana)[-SEMANAS_SERIE:]]}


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
    nodos, aportes, enlaces, hasta = [], [], [], []
    for tipo, m in MEDIDAS.items():
        leidas = dias(carpeta / m.archivo, [f"{m.serie}.{c}" for c in ALIMENTOS])
        for clave, alimento in ALIMENTOS.items():
            serie = cerrada(semanas(leidas[f"{m.serie}.{clave}"], m.minimo, m.junta), corte)
            nodos.append(nodo(f"{tipo}-{clave}", m, alimento, serie))
            aportes.append(aporte(f"{tipo}-{clave}", serie))
            hasta.append(max(serie) + timedelta(days=6))
    for clave, alimento in ALIMENTOS.items():
        enlaces += pendientes(clave, alimento)
    return {"schema": ESQUEMA, "demo": False, "examen": None, "generado": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "datosHasta": max(hasta).isoformat(), "nodos": [*(vacio(i) for i in FALTAN), *nodos], "enlaces": enlaces, "juntos": [],
            "aportes": [a for a in aportes if a], "pronosticos": [], "respuestas": []}


def revisa(ruta: Path) -> str:
    """Lo que responde la revisión de la página: vacío si el documento sirve, o la regla que rompe."""
    orden = "import(process.argv[1]).then(async (m) => m.revisa(JSON.parse(await (await import('node:fs/promises')).readFile(process.argv[2], 'utf8')))).catch((e) => { console.error(e.message); process.exit(1); })"
    r = subprocess.run(["node", "-e", orden, REVISION.as_uri(), str(ruta)], capture_output=True, text=True, timeout=60, check=False)
    return "" if r.returncode == 0 else r.stderr.strip() or f"node terminó con {r.returncode}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    ahora, salida = datetime.now(timezone.utc), Path(argv[1])
    # La lectura del día puede estar a medias: se corta en ayer, hora de Lima.
    doc = arma(Path(argv[0]), (ahora - timedelta(hours=5)).date() - timedelta(days=1), ahora)
    salida.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if falla := revisa(salida):
        print(f"::error::El documento de «Cómo se conecta» no sirve: {falla}")
        return 1
    print(f"{len(doc['nodos'])} nodos, {len(doc['enlaces'])} vínculos, datos hasta {doc['datosHasta']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
