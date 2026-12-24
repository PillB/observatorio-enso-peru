"""Indicadores del tablero a partir de los datos sobre El Niño reunidos el 24 de diciembre de 2026.

Lee ``data/tablero/fen-2026-12-24/`` (``tablas.json`` describe cada CSV de ``tablas/``: fuente, corte y cuánto vale) y
escribe ``externo-provisional.json``: las diez dimensiones externas del tablero, cada cifra con su fuente, su corte y
su estado. Es una foto: no consulta ninguna fuente. Ver ``docs/tablero/datos-fen-2026-12.md``.

El formato es provisional (``tablero-externo/0-provisional``) porque el contrato ``tablero-externo/1`` aún no está
en ``main``. Cuando esté, solo cambia ``indicador`` y ``documento``.

Uso:
    python -m tools.tablero_fen            # escribe el documento y la copia que lee la subpestaña «fen»
    python -m tools.tablero_fen --check    # 0 al día · 1 el documento o la copia no corresponden a las tablas
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Callable, Iterable, Optional

BASE = Path(__file__).resolve().parents[2] / "data" / "tablero" / "fen-2026-12-24"
OUT = BASE / "externo-provisional.json"
#: Copia que lee la subpestaña pública (``public/assets/js/tablero/publico/fen.js``).
PUBLICO = BASE.parents[2] / "public" / "assets" / "tablero" / BASE.name
SCHEMA = "tablero-externo/0-provisional"
#: Hora de Lima de la consulta del registro de Sunass: separa los cortes en curso de los que ya debían terminar.
CONSULTA_SUNASS = "2026-12-24 10:34"
DIMENSIONES = ("lluvia", "rios", "quebradas", "agua", "transporte", "salud", "impacto", "social", "alimentos", "enfen")
Filas = list[dict[str, str]]


def tabla(nombre: str) -> Filas:
    with (BASE / "tablas" / f"{nombre}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def estado(corte: str, consulta: str, max_dias: Optional[int]) -> str:
    """``vigente`` mientras el dato no pase de ``max_dias`` días al consultarlo; después, ``atrasado``."""
    dias = (date.fromisoformat(consulta[:10]) - date.fromisoformat(corte[:10])).days
    return "vigente" if max_dias is None or dias <= max_dias else "atrasado"


def mide_crecida(naranja: str, rojo: str) -> bool:
    """Falso sin umbrales, o si son de estiaje (rojo por debajo de naranja)."""
    return bool(naranja and rojo) and float(rojo) >= float(naranja)


def rango_rio(valor: str, naranja: str, rojo: str) -> Optional[int]:
    """2 (naranja) o 3 (rojo) en la escala común; ``None`` si no se sabe.

    La ANA no publica umbral amarillo: por debajo del naranja no se puede afirmar 0, «sin peligro».
    """
    if not (valor and mide_crecida(naranja, rojo)):
        return None
    if float(valor) >= float(rojo):
        return 3
    return 2 if float(valor) >= float(naranja) else None


def en_curso(corte: dict[str, str], ahora: str = CONSULTA_SUNASS) -> bool:
    return corte["inicio"] <= ahora < corte["retorno_previsto"]


def por_departamento(filas: Iterable[dict[str, str]]) -> dict[str, int]:
    return dict(sorted(Counter(f["ubigeo"][:2] for f in filas if f["ubigeo"]).items()))


def valores(filas: Filas, columna: str) -> dict[str, Optional[int]]:
    """{departamento: valor}; un conteo suprimido queda en ``None``, nunca en 0."""
    return {f["ubigeo"][:2]: int(f[columna]) if f[columna] else None for f in filas}


# --- Una función por indicador: devuelve los campos que cambian; el resto sale de tablas.json ---------------------

def _lluvia() -> dict:
    filas = tabla("riesgo_lluvias")
    return {"valor": sum(int(f["distritos_muy_alto"]) for f in filas), "unidad": "distritos en riesgo muy alto",
            "nivelFuente": "muy alto", "porDepartamento": valores(filas, "distritos_muy_alto"),
            "cuenta": "distritos en riesgo muy alto; los de riesgo alto no entran"}


def _rios() -> dict:
    filas = [f for f in tabla("rios") if mide_crecida(f["umbral_naranja"], f["umbral_rojo"])]
    peor: dict[str, Optional[int]] = {}
    sobre = []
    for f in filas:
        rango = rango_rio(f["valor"], f["umbral_naranja"], f["umbral_rojo"])
        peor[f["ubigeo"]] = max(rango or 0, peor.get(f["ubigeo"]) or 0) or None
        if rango:
            sobre.append((rango, f["estado_ana"]))
    rango, nivel = max(sobre, default=(None, "Normal"))
    return {"valor": len(sobre), "total": len(filas), "unidad": "estaciones sobre su umbral naranja o rojo",
            "rango": rango, "nivelFuente": nivel, "rangoPorDepartamento": dict(sorted(peor.items())),
            "cuenta": "el nivel más alto entre las estaciones que miden crecida",
            "motivoSinDato": "ninguna estación pasó su umbral naranja; por debajo, la ANA no publica un nivel de peligro."}


def _poechos() -> dict:
    fila = next(f for f in tabla("embalses") if f["embalse"] == "Poechos")
    return {"valor": float(fila["porcentaje"]), "unidad": "% de la capacidad total", "corte": fila["fecha"]}


def con_corte_reportado(situacion: Filas) -> Filas:
    return [f for f in situacion if f["estado"] == "corte"]


def resumen_cortes(registro: Filas, situacion: Filas) -> dict:
    """Los cortes en curso del registro. Un departamento con un corte que solo reportan otras fuentes sale en ``None``:
    el registro no lo muestra abierto, y sin él parecería que no tiene cortes."""
    filas = [f for f in registro if en_curso(f)]
    cuenta = por_departamento(filas)
    faltan = {f["ubigeo"][:2]: None for f in con_corte_reportado(situacion) if f["ubigeo"][:2] not in cuenta}
    conexiones = sum(int(f["conexiones"]) for f in filas if f["conexiones"] and f["cifra_dudosa"] == "no")
    return {"valor": len(filas), "unidad": "cortes en curso según su horario anunciado", "metodo": "cálculo propio",
            "conexiones": conexiones, "porDepartamento": dict(sorted({**cuenta, **faltan}.items())),
            "cuenta": "cortes en curso el 24 de diciembre a las 10:34, según su horario; los programados y los terminados no entran",
            "motivoSinDato": "hay un corte reportado que el registro no muestra abierto; ver «Localidades con corte de agua reportado»."}


def _cortes() -> dict:
    return resumen_cortes(tabla("cortes_sunass"), tabla("situacion_agua"))


def _cortes_reportados() -> dict:
    filas = con_corte_reportado(tabla("situacion_agua"))
    return {"valor": len(filas), "unidad": "localidades con corte, según Sunass, empresas y prensa",
            "metodo": "titulares", "corte": min(f["ultimo_dato"] for f in filas), "maxDias": 7,
            "cuenta": "localidades con corte; las que tienen servicio reducido, racionamiento u otra situación no entran",
            "porDepartamento": por_departamento(filas)}


def _deficit() -> dict:
    filas = tabla("deficit_hidrico_distritos")
    return {"valor": len(filas), "unidad": "distritos en emergencia", "porDepartamento": por_departamento(filas),
            "cuenta": "distritos en emergencia por el decreto"}


def _vias() -> dict:
    filas = [f for f in tabla("vias") if f["estado"] == "Interrumpido"]
    return {"valor": len(filas), "total": len(tabla("vias")), "unidad": "puntos con tránsito interrumpido",
            "cuenta": "puntos con tránsito interrumpido; los de tránsito restringido no entran",
            "porDepartamento": por_departamento(filas)}


def _dengue_nacional() -> dict:
    fila = tabla("dengue_nacional")[0]
    return {"valor": int(fila["casos"]), "unidad": "casos en 2026", "fallecidos": int(fila["fallecidos"]),
            "fallecidosEnInvestigacion": int(fila["fallecidos_investigacion"])}


def _dengue_departamento() -> dict:
    filas = tabla("dengue_departamento")
    mayor = max(filas, key=lambda f: int(f["casos_12dic"] or 0))
    return {"valor": int(mayor["casos_12dic"]), "unidad": f"casos en {mayor['departamento']}, el departamento con más",
            "porDepartamento": valores(filas, "casos_12dic"),
            "cuenta": "casos de 2026 acumulados hasta el 12 de diciembre",
            "motivoSinDato": "de 1 a 4 casos; la cifra se omite para no identificar a nadie."}


def _conflictos() -> dict:
    suma: dict[str, Optional[int]] = {}
    for f in tabla("regiones"):
        activos, dep = f["conflictos_activos_oct2026"], f["ubigeo"][:2]
        suma[dep] = (suma.get(dep) or 0) + int(activos) if activos else suma.get(dep)
    return {"valor": sum(n or 0 for n in suma.values()),
            "unidad": "conflictos activos de alcance departamental, sin multirregionales ni nacionales",
            "cuenta": "conflictos activos de alcance departamental; los latentes, los multirregionales y los nacionales no entran",
            "porDepartamento": dict(sorted(suma.items())),
            "motivoSinDato": "el cuadro por departamento de la Defensoría no lo trae; no es cero."}


def _protestas() -> dict:
    filas = [f for f in tabla("conflictos_agua") if f["origen"].startswith("Prensa")]
    return {"valor": len(filas), "unidad": "protestas de diciembre", "metodo": "titulares", "fuente": "prensa",
            "url": "", "corte": max(f["fecha"] for f in filas), "maxDias": 7,
            "cuenta": "protestas de diciembre que recogió la prensa; los conflictos del reporte de la Defensoría no entran",
            "porDepartamento": por_departamento(filas)}


def _inflacion() -> dict:
    fila = next(f for f in tabla("ipc_ciudades") if f["ciudad"] == "Nacional")
    return {"valor": float(fila["ipc_anual_nov2026"]), "unidad": "% en 12 meses"}


def _cultivos() -> dict:
    filas = [f for f in tabla("riesgo_cultivos") if f["nivel"] == "muy alto"]
    return {"valor": len(filas), "total": len(tabla("riesgo_cultivos")), "unidad": "cultivos y zonas en riesgo muy alto",
            "nivelFuente": "muy alto", "porDepartamento": por_departamento(filas),
            "cuenta": "cultivos y zonas en riesgo muy alto; los demás niveles no entran"}


INDICADORES: tuple[tuple[str, str, str, Callable[[], dict]], ...] = (
    ("lluvia-riesgo", "riesgo_lluvias", "Riesgo por lluvias, 24 al 26 de diciembre", _lluvia),
    ("rios-umbral", "rios", "Ríos sobre su umbral", _rios),
    ("embalse-poechos", "embalses", "Embalse Poechos", _poechos),
    ("agua-cortes", "cortes_sunass", "Cortes de agua en curso", _cortes),
    ("agua-cortes-reportados", "situacion_agua", "Localidades con corte de agua reportado", _cortes_reportados),
    ("agua-deficit", "deficit_hidrico_distritos", "Emergencia por déficit hídrico", _deficit),
    ("vias-interrumpidas", "vias", "Vías nacionales interrumpidas", _vias),
    ("dengue-nacional", "dengue_nacional", "Dengue en el país", _dengue_nacional),
    ("dengue-departamento", "dengue_departamento", "Dengue por departamento", _dengue_departamento),
    ("conflictos", "regiones", "Conflictos sociales activos", _conflictos),
    ("protestas-agua", "conflictos_agua", "Protestas por agua o daños de las lluvias", _protestas),
    ("inflacion", "ipc_ciudades", "Inflación nacional, noviembre", _inflacion),
    ("cultivos-riesgo", "riesgo_cultivos", "Cultivos en riesgo", _cultivos),
)


def indicador(ident: str, titulo: str, meta: dict, campos: dict) -> dict:
    """Un indicador completo. ``rango`` queda en ``None`` si la fuente no da un nivel de la escala común."""
    base = {"id": ident, "titulo": titulo, "valor": None, "unidad": "", "rango": None, "metodo": "oficial",
            "fuente": meta["fuente"], "url": meta["url"], "corte": meta["corte"], "consultado": meta["consultado"],
            "maxDias": meta["maxDias"], "motivo": None, "nota": meta["nota"], "tabla": f"tablas/{meta['id']}.csv", "anterior": None}
    propios = dict(campos)
    max_dias = propios.get("maxDias", meta["maxDias"])
    base["estado"] = estado(propios.get("corte", meta["corte"]), meta["consultado"], max_dias)
    base.update(propios)
    if base["estado"] == "atrasado" and not base["motivo"]:
        base["motivo"] = f"El dato es del {base['corte'][:10]}; la fuente publica con frecuencia {meta['frecuencia']}."
    return base


def sin_dato(falta: dict) -> dict:
    return {"id": falta["id"], "titulo": falta["titulo"], "valor": None, "rango": None, "estado": "sin_dato",
            "motivo": falta["motivo"], "url": falta["url"]}


def documento() -> dict:
    manifiesto = json.loads((BASE / "tablas.json").read_text(encoding="utf-8"))
    metas = {t["id"]: t for t in manifiesto["tablas"]}
    por_dim: dict[str, list[dict]] = {d: [] for d in DIMENSIONES}
    for ident, nombre, titulo, calcula in INDICADORES:
        por_dim[metas[nombre]["dimension"]].append(indicador(ident, titulo, metas[nombre], calcula()))
    for falta in manifiesto["sinDato"]:
        por_dim[falta["dimension"]].append(sin_dato(falta))
    return {"schema": SCHEMA, "demo": False, "corte": manifiesto["corte"],
            "aviso": "Foto del 24 de diciembre de 2026: no se actualiza sola y no es un aviso oficial. "
                     "El estado de cada indicador es el de ese día.",
            "dimensiones": [{"id": d, "indicadores": por_dim[d]} for d in DIMENSIONES]}


def texto() -> str:
    return json.dumps(documento(), ensure_ascii=False, indent=1) + "\n"


def copia() -> dict[Path, bytes]:
    """Cada archivo de la copia del sitio con el contenido que debe tener."""
    fuentes = [BASE / "tablas.json", *sorted((BASE / "tablas").glob("*.csv"))]
    return {PUBLICO / "externo-provisional.json": texto().encode("utf-8"),
            **{PUBLICO / p.relative_to(BASE): p.read_bytes() for p in fuentes}}


def desactualizados() -> list[Path]:
    """El documento y los archivos de la copia que faltan, sobran o no dicen lo mismo que las tablas."""
    debe = {OUT: texto().encode("utf-8"), **copia()}
    sobran = {p for p in PUBLICO.rglob("*") if p.is_file()} - set(debe)
    return sorted({p for p, b in debe.items() if not p.exists() or p.read_bytes() != b} | sobran)


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="no escribe: comprueba que el documento está al día")
    args = ap.parse_args(argv)
    if not args.check:
        (PUBLICO / "tablas").mkdir(parents=True, exist_ok=True)
        for p, contenido in {OUT: texto().encode("utf-8"), **copia()}.items():
            p.write_bytes(contenido)
        return 0
    mal = desactualizados()
    if not mal:
        return 0
    print(f"{', '.join(map(str, mal))}: no corresponde a tablas/ y tablas.json. Corra «python -m tools.tablero_fen» y suba el cambio.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
