"""Las vías del MTC según la tabla del equipo, que lee los dos reportes del día: el de la mañana y el de la noche.

Un flujo del equipo deja ``vias_mtc.csv`` en la rama de solo datos ``data-vias-mtc`` (su README explica cada columna). Aquí se
convierte a la misma forma que da el libro de Excel en ``ext_mtc``, que sigue siendo el respaldo. El estado es el que marcó el
MTC. Lo que un modelo entendió del texto (``paso_texto``) no se usa.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date
from typing import Callable, Optional

from .. import limites
from ..textnorm import fold
from .ext_base import FuenteCaida, ambito, codigo_dep, codigo_provincia, distritos, provincias

CSV = "https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/vias_mtc.csv"
CLAVE = "vias-mtc.csv"
#: El manifiesto: una fila por reporte leído, con el Excel del que salió y los totales de su hoja «Resumen», también si son cero.
REPORTES, CLAVE_REPORTES = CSV.replace("vias_mtc.csv", "vias_mtc_reportes.csv"), "vias-mtc-reportes.csv"
_DE_REPORTES = {"reporte", "fuente", "interrumpidos", "restringidos"}
_COLUMNAS = {"codigo", "vigente", "estado", "estado_desde", "estado_anterior", "ubigeo", "departamento", "provincia", "distrito", "ruta",
             "tramo", "sector", "km_inicio", "km_fin", "evento", "origen", "fecha_evento", "ocurrencia", "novedad", "ruta_alterna", "ultimo_reporte", "fuente"}
_REPORTE = re.compile(r"(\d{4}-\d\d-\d\d) (dia|noche)")
_LIBRO = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w-]+\.xlsx")
#: La tabla trae el código de la vía y no su nombre. Así las llama el MTC en sus reportes del 24 al 26 de diciembre de 2026.
_INTEROCEANICA = "Corredor Vial Interoceánico Sur"
NOMBRES = {"PE-1N": "Panamericana Norte", "PE-1S": "Panamericana Sur", "PE-22": "Carretera Central",
           **dict.fromkeys(("PE-30A", "PE-30C", "PE-34B", "PE-36A"), _INTEROCEANICA)}
#: La 1N va de Lima a Tumbes y la 1S, de Lima a Tacna. El 28 de diciembre de 2026 el MTC escribió PE-1N en Chala (Arequipa), y salía como Panamericana Norte.
_AL_SUR, _AL_NORTE = {"04", "11", "18", "23"}, {"02", "13", "14", "20", "24"}


_HUAICO = re.compile(r"\bhua[iy]cos?\b")
#: Lo que va antes de la palabra, en la misma frase, cuando el huaico se teme o se previene, no pasó, o es el nombre de un sitio.
_NO_OCURRIO = re.compile(r"\b(?:posib|probab|eventual|riesgo|peligro|amenaza|preven|evitar|propens|podria|en caso|descart)[^.]{0,80}$"
                         r"|\b(?:sin|ni|(?:no|sin que) se (?:han? |hayan? )?(?:registr|report|present|produ)\w*) (?:nuevos )?$"
                         r"|\b(?:quebrada|sector|puente|rio|caserio) (?:del |el |los )?$")
_ALTERNA = re.compile(r"ruta alterna\s*:[^\n]*", re.IGNORECASE)


def con_huaicos(que: str, relato: str) -> str:
    """La causa que marcó el MTC y, si solo el relato cuenta que hubo huaicos, también eso. El 28 de diciembre de 2026 los siete
    tramos cerrados de Arequipa figuraban como derrumbe, erosión o pérdida de plataforma, y ninguno como huaico."""
    texto = " ".join(fold(_ALTERNA.sub("", relato)).split())
    if _HUAICO.search(fold(que)) or not any(not _NO_OCURRIO.search(texto[:m.start()]) for m in _HUAICO.finditer(texto)):
        return que
    return f"{que} (hubo huaicos)"


def _filas(cuerpo: bytes, columnas: set[str]) -> list[dict]:
    lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig", errors="replace")))
    faltan = columnas - set(lector.fieldnames or [])
    if faltan:
        raise FuenteCaida(f"la tabla de vías ya no trae {sorted(faltan)[:3]}")
    return [{k: (v or "").strip() for k, v in f.items() if k} for f in lector]


def _del_ultimo(fila: dict, ultimo: str) -> bool:
    return fila["ultimo_reporte"] == ultimo and fila["estado"] in ("interrumpido", "restringido")


def _ultimo_leido(cuerpo: bytes) -> dict:
    """La fila del último reporte del manifiesto."""
    filas = _filas(cuerpo, _DE_REPORTES)
    if not filas or not all(_REPORTE.fullmatch(f["reporte"]) and f["interrumpidos"].isdigit() and f["restringidos"].isdigit() for f in filas):
        raise FuenteCaida("la lista de reportes de vías no se lee")
    return max(filas, key=lambda f: f["reporte"])


def _enlace(suyas: list[dict]) -> str:
    """El Excel del que salieron los tramos vigentes: uno solo para todos."""
    enlaces = {f["fuente"] for f in suyas}
    if len(enlaces) != 1 or not _LIBRO.fullmatch(min(enlaces)):
        raise FuenteCaida("los tramos vigentes de la tabla de vías no enlazan un mismo reporte del MTC")
    return enlaces.pop()


def _segun_manifiesto(filas: list[dict], leido: dict) -> tuple[str, str, list[dict]]:
    """(reporte, su Excel, tramos afectados). Solo un reporte que el MTC resumió en cero puede quedar sin tramos."""
    suyas = [f for f in filas if f["vigente"] == "si"]
    if not suyas and int(leido["interrumpidos"]) + int(leido["restringidos"]) == 0 and _LIBRO.fullmatch(leido["fuente"]):
        return leido["reporte"], leido["fuente"], []
    ultimo, suyas = _vigentes(filas)
    if (ultimo, _enlace(suyas)) != (leido["reporte"], leido["fuente"]):
        raise FuenteCaida("la tabla de vías quedó a medias: no es del último reporte de su lista")
    return ultimo, leido["fuente"], suyas


def _vigentes(filas: list[dict]) -> tuple[str, list[dict]]:
    """(último reporte, tramos afectados). Un tramo «vigente» de otro reporte, o en tránsito normal, delata una tabla a medias."""
    reportes = [f["ultimo_reporte"] for f in filas]
    if not reportes or not all(_REPORTE.fullmatch(r) for r in reportes):
        raise FuenteCaida("la tabla de vías no dice de qué reporte es")
    ultimo, suyas = max(reportes), [f for f in filas if f["vigente"] == "si"]
    if not suyas or not all(_del_ultimo(f, ultimo) for f in suyas):
        raise FuenteCaida("la tabla de vías quedó a medias: hay tramos vigentes que no son del último reporte")
    return ultimo, suyas


def _km(texto: str) -> str:
    """«255.66» es el kilómetro 255+660."""
    if not re.fullmatch(r"\d+(\.\d{1,3})?", texto):
        return ""
    entero, _, metros = texto.partition(".")
    return f"{int(entero)}+{metros:0<3}"


def _kilometros(fila: dict, del_texto: Callable) -> str:
    """Del sector, como en el libro: ``km_inicio`` y ``km_fin`` a veces mezclan los dos kilometrajes que el MTC da de un mismo punto."""
    if re.search(r"\d\+ ?\d{3}", fila["sector"]):
        return del_texto(fila["sector"])
    dichos = list(dict.fromkeys(k for k in (_km(fila["km_inicio"]), _km(fila["km_fin"])) if k))
    return f"km {' a '.join(dichos)}" if dichos else "sin kilómetro en el reporte"


def _fecha(texto: str) -> Optional[str]:
    try:
        return date.fromisoformat(texto[:10]).isoformat()
    except ValueError:
        return None


def _codigo(fila: dict) -> str:
    """El distrito o, si su código no existe o no es de ese departamento, solo el departamento."""
    dep = codigo_dep(fila["departamento"])
    return fila["ubigeo"] if fila["ubigeo"].startswith(dep) and fila["ubigeo"] in distritos() else dep


def _provincia(fila: dict) -> str:
    """La de su código, que a veces llega solo hasta ahí, o la que diga su nombre."""
    dep, codigo = codigo_dep(fila["departamento"]), fila["ubigeo"][:4]
    return codigo if codigo.startswith(dep) and codigo in provincias() else codigo_provincia(dep, fila["provincia"], fila["distrito"])


def panamericana(ruta: str, departamento: str) -> str:
    """El código de la vía, con la Panamericana que le toca a ese departamento."""
    if (ruta, True) in (("PE-1N", departamento in _AL_SUR), ("PE-1S", departamento in _AL_NORTE)):
        return "PE-1S" if ruta == "PE-1N" else "PE-1N"
    return ruta


def _via(ruta: str, departamento: str) -> str:
    ruta = panamericana(ruta, departamento)
    return NOMBRES.get(ruta, ruta) or "Vía nacional"


def _punto(fila: dict) -> Optional[list[float]]:
    """[latitud, longitud] del tramo, solo si cae en el distrito que dice su fila o en su borde. Uno que no es un número no cae en ninguno. El 31 de diciembre de 2026, 4 de 161
    caían en otro distrito: no se sabe cuál de los dos está mal, y la vía queda sin punto."""
    try:
        lat, lon = float(fila.get("latitud") or "nan"), float(fila.get("longitud") or "nan")
    except ValueError:
        return None
    bien = len(fila["ubigeo"]) >= 4 and limites.limits().touches(fila["ubigeo"], lat, lon)
    return [round(lat, 4), round(lon, 4)] if bien else None


def _hecho(fila: dict, clasifica: Callable, limpia: Callable, del_texto: Callable) -> dict:
    """La misma forma que ``ext_mtc._hecho``. Si el tramo cambió de estado, rige el reporte en que cambió; si no, la fecha del daño."""
    libro = _fecha(fila["fecha_evento"])
    dia = _fecha(fila["estado_desde"]) if fila["estado_anterior"] else libro
    relato = f"{fila['origen']} - {fila['evento']}\n{fila['ocurrencia']}\n{fila['novedad']}"
    familia, limite = clasifica(fila["estado"] == "interrumpido", relato)
    codigo = _codigo(fila)
    lugar = fila["distrito"] or fila["provincia"] or "lugar sin precisar"
    return {"id": fila["codigo"], "codigo": codigo, "provincia": _provincia(fila), "lugar": f"{lugar} ({ambito(codigo[:2])['nombre']})", "dia": dia, "libro": libro, "familia": familia,
            "limite": limite, "via": _via(fila["ruta"], codigo[:2]), "km": _kilometros(fila, del_texto), "que": con_huaicos(limpia(fila["evento"])[:80] or "causa no dicha", relato),
            "tramo": limpia(fila["tramo"]), "alterna": limpia(fila["ruta_alterna"]), "punto": _punto(fila)}


def _cuenta(suyas: list[dict]) -> dict[str, list[int]]:
    out: dict[str, list[int]] = {"PE": [0, 0]}
    for f in suyas:
        for lugar in ("PE", codigo_dep(f["departamento"])):
            out.setdefault(lugar, [0, 0])[f["estado"] == "restringido"] += 1
    return out


def lee(cuerpo: bytes, reportes: Optional[bytes], clasifica: Callable, limpia: Callable, del_texto: Callable) -> dict:
    """El reporte más nuevo de la tabla: ``{dia, turno, url, tramos, hechos}``. ``reportes``: el manifiesto, si existe."""
    filas = _filas(cuerpo, _COLUMNAS)
    if reportes is None:
        ultimo, suyas = _vigentes(filas)
        url = _enlace(suyas)
    else:
        ultimo, url, suyas = _segun_manifiesto(filas, _ultimo_leido(reportes))
    dia, turno = _REPORTE.fullmatch(ultimo).groups()
    return {"dia": dia, "turno": turno, "url": url, "tramos": _cuenta(suyas), "hechos": [_hecho(f, clasifica, limpia, del_texto) for f in suyas]}
