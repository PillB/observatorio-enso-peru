"""Datos INVENTADOS para ver el Tablero lleno en el mapa interactivo (``tools.tablero_mapa``).

Los ejemplos del contrato son mínimos: con ellos, media pantalla dice «Ninguna fuente conectada» y parece que sobra
sitio. Aquí van los mismos tres documentos con la cantidad de cosas de un día cargado. Todo es fijo, también la hora, para
que dos copias de la misma pantalla sean iguales. Lo de adentro sale de ``tablero_demo``; cada institución dice
«(ejemplo)» y cada documento lleva ``demo: true``, así que ninguna cifra se puede tomar por un aviso real.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from tools import tablero_demo

AHORA = datetime(2027, 1, 4, 12, 10, tzinfo=timezone.utc)  # lunes 4 de enero, 07:10 en Lima
_LEIDO = AHORA - timedelta(minutes=4)
_CORTE = AHORA - timedelta(minutes=10)

_LUGAR = {
    "PE": "Perú", "20": "Piura", "24": "Tumbes", "14": "Lambayeque", "13": "La Libertad", "06": "Cajamarca", "02": "Áncash",
    "2001": "Piura", "2002": "Ayabaca", "2004": "Morropón", "2006": "Sullana", "2401": "Tumbes", "1401": "Chiclayo", "1403": "Lambayeque",
}
# fuente: institución, producto, clase, atraso máximo en horas
_FUENTES = {
    "avisos": ("SENAMHI (ejemplo)", "Aviso meteorológico por día", "aviso", 24),
    "umbrales": ("SENAMHI (ejemplo)", "Umbrales de precipitación", "observado", 3),
    "rios": ("SENAMHI (ejemplo)", "Estaciones hidrológicas", "observado", 4),
    "sunass": ("SUNASS (ejemplo)", "Cortes de agua", "reporte", 24),
    "luz": ("OSINERGMIN (ejemplo)", "Cortes de luz", "reporte", 9600),
    "mtc": ("MTC (ejemplo)", "Emergencias en vías nacionales", "reporte", 48),
    "minem": ("MINEM (ejemplo)", "Emergencias de suministro", "reporte", 9600),
    "contraloria": ("Contraloría (ejemplo)", "Visitas a establecimientos de salud", "reporte", 9600),
    "inei": ("INEI (ejemplo)", "Informe mensual de precios", "reporte", 864),
    "dengue": ("CDC Perú (ejemplo)", "Sala de dengue", "reporte", 504),
    "defensoria": ("Defensoría (ejemplo)", "Reporte de conflictos", "reporte", 1440),
    "midagri": ("MIDAGRI (ejemplo)", "Abastecimiento de Lima", "reporte", 96),
    "enfen": ("ENFEN (ejemplo)", "Comunicado oficial", "reporte", 720),
}
_NIVEL = ["Sin aviso", "Nivel 2 (amarillo)", "Nivel 3 (naranja)", "Nivel 4 (rojo)"]
_AVISOS = {"2001": 3, "2004": 3, "2006": 3, "2002": 2, "2401": 2, "1401": 2, "1403": 1, "20": 3, "24": 2, "14": 2, "13": 1, "06": 1, "02": 0}
# id, tema, nombre, unidad, fuente, lugar, valor, denominador, nivel, valor de ayer, horas de antigüedad
_CONTEOS = [
    ("umbral-lluvia:20", "lluvia", "Estaciones que superaron su umbral en 24 h", "estaciones", "umbrales", "20", 6, 24, None, 2, 0),
    ("agua-cortes:PE", "agua", "Cortes de agua en curso", "cortes", "sunass", "PE", 18, None, None, 14, 2),
    ("agua-cortes:20", "agua", "Cortes de agua en curso", "cortes", "sunass", "20", 7, None, None, 4, 2),
    ("agua-cortes:14", "agua", "Cortes de agua en curso", "cortes", "sunass", "14", 3, None, None, None, 2),
    ("luz-cortes:PE", "transporte", "Cortes de luz que empezaron en las últimas 24 horas", "cortes", "luz", "PE", 6, None, None, None, 1),
    ("luz-abiertos:PE", "transporte", "Cortes de luz imprevistos sin hora de retorno", "cortes de las últimas 24 horas", "luz", "PE", 1, 6, None, None, 1),
    ("luz-sin-retorno:1-14", "transporte", "Corte imprevisto por fenómenos naturales, empresa de ejemplo. Sin hora de retorno informada", "usuarios en todo el corte", "luz", "14", 56000, None, None, None, 3),
    ("vias:PE", "transporte", "Vías nacionales interrumpidas", "tramos afectados", "mtc", "PE", 9, None, None, 6, 8),
    ("vias:20", "transporte", "Vías nacionales interrumpidas", "tramos afectados", "mtc", "20", 4, None, None, None, 8),
    ("vias:06", "transporte", "Vías nacionales interrumpidas", "tramos afectados", "mtc", "06", 2, None, None, None, 8),
    ("combustible:PE", "transporte", "Emergencias abiertas de suministro", "declaratorias", "minem", "PE", 1, None, None, None, 0),
    ("emergencia-suministro:1-13", "transporte", "Suministro de gas natural en emergencia, norma de ejemplo", "declaratoria", "minem", "13", None, None, None, None, 30),
    ("medicinas:PE", "salud", "Notas sobre faltantes de medicinas en 30 días", "notas", "contraloria", "PE", 1, None, None, None, 0),
    ("medicina-falta:1", "salud", "Hospital de ejemplo: falta de vacunas", "nota", "contraloria", "06", None, None, None, None, 120),
    ("precios-anual:PE", "alimentos", "Alza de precios en un año", "%", "inei", "PE", 5.1, None, None, None, 100),
    ("precios-anual:2001", "alimentos", "Alza de precios en un año, ciudad de Piura", "%", "inei", "2001", 7.2, None, None, None, 100),
    ("dengue-se:PE", "salud", "Casos de dengue notificados en la semana", "casos", "dengue", "PE", 2140, None, None, None, 200),
    ("dengue-cambio:PE", "salud", "Cambio semanal del dengue", "%", "dengue", "PE", 12.5, None, None, None, 200),
    ("dengue-se:20", "salud", "Casos de dengue notificados en la semana", "casos", "dengue", "20", 612, None, None, None, 200),
    ("conflictos:PE", "social", "Conflictos sociales activos, noviembre", "conflictos", "defensoria", "PE", 142, None, None, None, 900),
    ("conflictos:20", "social", "Conflictos sociales activos, noviembre", "conflictos", "defensoria", "20", 9, None, None, None, 900),
    ("mercado-ingreso:15", "alimentos", "Ingreso de alimentos al mercado mayorista", "toneladas", "midagri", "PE", 6900, None, None, 7400, 20),
    ("enfen-estado:PE", "enfen", "Alerta de El Niño costero (ejemplo)", "estado", "enfen", "PE", None, None, None, None, 300),
]
# estación: caudal, umbral, caudal de ayer
_RIOS = [("EST-DEMO-1", "Río de ejemplo 1 (Piura)", 1180, 2, 940), ("EST-DEMO-2", "Río de ejemplo 2 (Tumbes)", 860, 1, 790), ("EST-DEMO-3", "Río de ejemplo 3 (Lambayeque)", 140, 0, 150)]
# zona: probabilidad de más de 20 mm y de 50 mm, hoy a día 7, y de más de 20 mm del día 8 al 14
_LLUVIA = {
    "2001": ("Piura", [44, 62, 74, 51, 38, 30, 22, 25], [9, 18, 27, 12, 8, 6, 3, 4], [38, 31, 24]),
    "2004": ("Chulucanas", [40, 58, 69, 47, 35, 28, 21, 19], [7, 16, 22, 10, 6, 5, 2, 2], [33, 29, 22]),
    "2401": ("Tumbes", [30, 41, 55, 46, 33, 27, 20, 18], [4, 9, 15, 11, 5, 4, 2, 2], [30, 28, 21]),
    "1401": ("Chiclayo", [12, 22, 31, 24, 15, 12, 9, 8], [1, 3, 6, 4, 1, 1, 0, 0], [14, 12, 10]),
    "1301": ("Trujillo", [4, 9, 14, 11, 7, 5, 4, 4], [0, 1, 2, 1, 0, 0, 0, 0], [6, 5, 5]),
    "0601": ("Cajamarca", [33, 36, 42, 39, 35, 31, 28, 30], [3, 4, 6, 5, 4, 3, 2, 3], [36, 34, 31]),
    "0218": ("Chimbote", [1, 3, 5, 4, 2, 2, 1, 1], [0, 0, 0, 0, 0, 0, 0, 0], [3, 2, 2]),
}


def _z(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _dia(en: int) -> str:
    return (AHORA - timedelta(hours=5) + timedelta(days=en)).strftime("%Y-%m-%d")


def _ambito(codigo: str) -> dict:
    nivel = "nacional" if codigo == "PE" else {2: "departamento", 4: "provincia"}[len(codigo)]
    return {"nivel": nivel, "codigo": codigo, "nombre": _LUGAR[codigo]}


def _nivel(rango: int | None, escala: str = "Escala de ejemplo (0 a 3)") -> dict | None:
    return None if rango is None else {"rango": rango, "texto": _NIVEL[rango], "escala": escala, "original": rango}


def _indicador(id_, tema, nombre, unidad, fuente, ambito, valor, *, denominador=None, rango=None, ayer=None, horas=0) -> dict:
    hasta = _CORTE - timedelta(hours=horas)
    return {"id": id_, "dimension": tema, "nombre": nombre, "unidad": unidad, "fuente": fuente, "ambito": ambito, "valor": valor,
            "denominador": denominador, "nivel": _nivel(rango), "datosHasta": _z(hasta), "estado": "vigente", "motivo": None,
            "anterior": None if ayer is None else {"valor": ayer, "datosHasta": _z(hasta - timedelta(days=1))}, "enlace": None}


def _fuente(id_: str, institucion: str, producto: str, clase: str, horas: int) -> dict:
    return {"id": id_, "institucion": institucion, "producto": producto, "url": f"https://example.org/{id_}", "licencia": "ejemplo", "clase": clase,
            "estado": "ok", "leidoEn": _z(_LEIDO), "datosHasta": _z(_CORTE), "maxAtrasoHoras": horas, "censo": None, "detalle": None}


def _externo() -> dict:
    filas = [_indicador(f"aviso-lluvia:{c}", "lluvia", "Aviso meteorológico vigente", "nivel", "avisos", _ambito(c), r + 1, rango=r) for c, r in _AVISOS.items()]
    filas += [_indicador(f"aviso-quebradas:{c}", "quebradas", "Aviso de quebradas", "nivel", "avisos", _ambito(c), r + 1, rango=r) for c, r in {"20": 2, "24": 1, "06": 1}.items()]
    filas += [_indicador(f"rio-estacion:{e}", "rios", "Caudal", "m3/s", "rios", {"nivel": "estacion", "codigo": e, "nombre": n}, v, rango=r, ayer=a) for e, n, v, r, a in _RIOS]
    filas += [_indicador(i, t, n, u, f, _ambito(c), v, denominador=d, rango=r, ayer=a, horas=h) for i, t, n, u, f, c, v, d, r, a, h in _CONTEOS]
    return {"schema": "tablero-externo/1", "demo": True, "generadoEn": _z(_LEIDO), "corte": _z(_CORTE),
            "fuentes": [_fuente(k, *v) for k, v in _FUENTES.items()], "indicadores": filas}


def _registro(tipo: str, fila: dict) -> dict:
    llave = fila.get("clave") or ":".join(fila[k] for k in tablero_demo.LLAVE.get(tipo, ("sede",)))
    return {"tipo": tipo, "id": f"{tipo}:{llave}", "rev": 1, "autor": "demo", **{k: v for k, v in fila.items() if k != "clave"}}


def _interno(hasta: datetime, configuracion: dict) -> dict:
    """Lo último de cada registro al corte ``hasta``. Lo que carga ``tablero_demo`` ya viene de lo más viejo a lo más nuevo."""
    ultimo: dict[str, dict] = {}
    for tipo, filas in tablero_demo.envios(AHORA):
        for r in (_registro(tipo, f) for f in filas):
            if tipo == "sede":  # el catálogo ya existía ayer, aunque la demostración lo cargue hoy
                r["corte"] = min(r["corte"], _z(hasta))
            if r["corte"] <= _z(hasta):
                ultimo[r["id"]] = r
    return {"schema": "tablero-interno/1", "demo": True, "generadoEn": _z(hasta), "configuracion": configuracion, "registros": list(ultimo.values()),
            "faltantes": []}


def _tramo(en: int) -> str:
    return "1-3" if en <= 3 else "4-7" if en <= 7 else "8-14"


def _pronostico(codigo: str, nombre: str, en: int, fuerte: int, extrema: int) -> dict:
    return {"id": f"lluvia:{codigo}:{_dia(en)}", "peligro": "lluvia", "ambito": {"nivel": "provincia", "codigo": codigo, "nombre": nombre}, "dia": _dia(en),
            "horizonte": en, "tramo": _tramo(en), "clase": "modelo_externo", "fuente": "ecmwf-ens", "nivel": None,
            "probabilidades": [{"evento": "lluvia24h>20mm", "p": fuerte / 100, "pVecindad": min(fuerte + 6, 100) / 100}, {"evento": "lluvia24h>50mm", "p": extrema / 100, "pVecindad": None}],
            "calibrado": False, "lectura": "Pronóstico de ejemplo"}


def _rio(codigo: str, rango: int, en: int) -> dict:
    return {"id": f"rio:{codigo}:{_dia(en)}", "peligro": "inundacion_fluvial", "ambito": _ambito(codigo), "dia": _dia(en), "horizonte": en, "tramo": _tramo(en),
            "clase": "modelo_oficial", "fuente": "senamhi-sonics", "nivel": _nivel(rango), "probabilidades": [], "calibrado": False, "lectura": "Crecida de ejemplo"}


def _prospectiva() -> dict:
    lluvias = []
    for codigo, (nombre, fuerte, extrema, lejos) in _LLUVIA.items():
        lluvias += [_pronostico(codigo, nombre, en, f, x) for en, (f, x) in enumerate(zip(fuerte, extrema, strict=True))]
        lluvias += [_pronostico(codigo, nombre, en, f, 0) for en, f in zip((8, 11, 14), lejos, strict=True)]
    corridas = [{"fuente": f, "modelo": m, "corrida": _z(AHORA.replace(hour=0, minute=0)), "licencia": "ejemplo", "estado": "ok", "detalle": None}
                for f, m in (("ecmwf-ens", "Modelo de lluvia (ejemplo)"), ("senamhi-sonics", "Modelo de ríos (ejemplo)"))]
    expuestos = [{"ambito": _ambito(c), "dia": _dia(2), "que": q, "cantidad": n, "total": t, "nivelMinimo": k, "fuente": "senamhi-sonics"}
                 for c, q, n, t, k in (("20", "establecimientos_salud", 10, 440, 3), ("20", "centros_poblados", 86, 2800, 3), ("24", "centros_poblados", 12, 190, 2))]
    return {"schema": "tablero-prospectiva/1", "demo": True, "generadoEn": _z(_LEIDO), "corridas": corridas, "pronosticos": [*lluvias, _rio("20", 3, 2), _rio("24", 2, 2), _rio("14", 1, 3)],
            "expuestos": expuestos, "verificacion": [{"evento": "lluvia24h>20mm", "tramo": "1-3", "casos": 0, "brier": None, "brierClimatologia": None, "desde": _dia(-7), "hasta": _dia(0)}]}


def documentos(configuracion: dict) -> dict:
    """Lo que daría la API: ``estado`` con los tres documentos y ``ayer`` con lo de adentro hace 24 horas.
    ``configuracion`` es la del ejemplo del contrato: los plazos y los peligros no se inventan dos veces."""
    return {"estado": {"externo": _externo(), "interno": _interno(_LEIDO, configuracion), "prospectiva": _prospectiva()},
            "ayer": _interno(AHORA - timedelta(hours=24), configuracion)}


_PUBLICO = re.compile(r"/tablero/([a-z-]+)/([a-z-]+)\.json$")
_INVENTADO = {"codigo": "ejemplo", "texto": "Datos de ejemplo, inventados. No sirven para decidir."}


def publico(raiz: Path, url: str) -> Optional[dict]:
    """El documento público que pide una subpestaña o una línea propia. Los escriben los robots y no están en el repositorio:
    aquí sale el ejemplo de su contrato, con el corte de ayer y dicho que es inventado. ``None`` si no hay ejemplo."""
    pedido = _PUBLICO.search(url)
    if not pedido:
        return None
    carpeta, nombre = pedido.groups()
    archivo = raiz / "docs/tablero/contrato/ejemplos" / (f"{carpeta}.json" if nombre == "lista" else f"{carpeta}-{nombre}.json")
    if not archivo.exists():
        return None
    return {**json.loads(archivo.read_text(encoding="utf-8")), "corte": (AHORA - timedelta(days=1)).date().isoformat(), "avisos": [_INVENTADO]}
