"""Los datos generales de «Alimentos»: cuánto suben, cuánto pesan en el sueldo, cuánto se sembró y qué cosechas corren riesgo.

Cálculo puro: quien baja y escribe es ``tools/alimentos_generales.py``. Cada cifra lleva su fuente, hasta qué día llega y a los cuántos días vence.
Fuentes y lo que se descartó: ``docs/tablero/alimentos-periodos.md``.

* **El riesgo de las cosechas se vuelve a leer** del SENAMHI. **Lo que solo está en un PDF va en ``DE_DOCUMENTO``** y lo del BCRP en
  ``datos/bcrp_alimentos.json``, porque su servidor rechaza al programa. Se escriben a mano: vencen y la página lo dice.
* **La canasta es una estimación del equipo** y se llama así: la línea del INEI es de 2025 y se lleva a hoy con el índice de alimentos.
"""

from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from calendar import monthrange
from datetime import date
from pathlib import Path
from typing import NamedTuple, Optional

from .ext_base import FuenteCaida

ESQUEMA = "tablero-alimentos-generales/1"
BCRP = "https://estadisticas.bcrp.gob.pe/estadisticas/series/"
#: Índice de alimentos y bebidas de Lima, su cambio en un año, el de todos los precios, el sueldo mínimo y el ingreso formal privado.
SERIES = ("PN39445PM", "PN09822PM", "PN01273PM", "PN02124PM", "PN37696PM")
LEIDO = Path(__file__).with_name("datos") / "bcrp_alimentos.json"
MESES = {m: n for n, m in enumerate(("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"), 1)}
#: INEI, pobreza monetaria 2025: línea de pobreza extrema de Lima Metropolitana y Callao, soles por persona al mes. Es lo que cuesta comer lo mínimo.
LINEA_LIMA, HOGAR = 307, 4
PEOR = {"muy bajo": 0, "bajo": 1, "medio": 2, "alto": 3, "muy alto": 4}
#: Capa del SENAMHI (IDESEP) → cultivo. El frijol no entra: su capa pasa de 50 000 filas y el servidor la corta sin avisar.
CULTIVOS = {"01": "Arroz", "02": "Maíz", "03": "Papa", "07": "Quinua", "08": "Palta"}
TOPE_SENAMHI = 50_000


class Mes(NamedTuple):
    fin: date
    valor: float


def _mes(texto: str, valor: float) -> Mes:
    m, a = MESES[texto[:3]], int(texto[-4:])
    return Mes(date(a, m, monthrange(a, m)[1]), float(valor))


def series(leido: dict) -> dict[str, list[Mes]]:
    """Los meses de cada serie del BCRP, del más antiguo al más nuevo, de ``datos/bcrp_alimentos.json``."""
    salen = {c: [_mes(m, v) for m, v in leido["series"].get(c, {}).items()] for c in SERIES}
    if faltan := [c for c, l in salen.items() if len(l) < 2]:
        raise FuenteCaida("faltan series del BCRP", ", ".join(faltan))
    return salen


def riesgo(texto: str) -> dict[str, dict[str, float]]:
    """departamento → nivel → área, de la capa de un cultivo. «PE» suma todo. El SENAMHI escribe «Muy bajo» y «muy bajo»."""
    filas = list(csv.DictReader(io.StringIO(texto)))
    if not filas or not {"nivel", "iddpto", "area"} <= set(filas[0]):
        raise FuenteCaida("la capa de cultivos del SENAMHI cambió de forma")
    if len(filas) >= TOPE_SENAMHI:
        raise FuenteCaida("la capa de cultivos del SENAMHI vino cortada", str(len(filas)))
    salen: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for f in filas:
        nivel, area = f["nivel"].strip().lower(), float(f["area"] or 0)
        if nivel not in PEOR:
            raise FuenteCaida("el SENAMHI usa un nivel que no se conoce", nivel)
        for donde in ("PE", *([f"{int(float(f['iddpto'])):02d}"] if f["iddpto"] else [])):  # un distrito sin departamento cuenta solo en el país
            salen[donde][nivel] += area
    return salen


def mes_de(texto: str) -> str:
    """«2026-12»: a qué mes se refiere la capa."""
    return max(f["fecha"][:7] for f in csv.DictReader(io.StringIO(texto)))


def en_alto(areas: dict[str, float]) -> Optional[float]:
    """Qué parte del cultivo está en riesgo alto o muy alto."""
    todo = sum(areas.values())
    return round(100 * sum(v for n, v in areas.items() if PEOR[n] >= 3) / todo, 1) if todo else None


def _del_bcrp(ident: str, que: str, codigo: str, valor: float, unidad: str, fin: date, **mas) -> dict:
    return {"id": ident, "que": que, "valor": round(valor, 2), "unidad": unidad, "hasta": fin.isoformat(), "maxDias": 75, "malo": 1,
            "fuente": mas.pop("fuente", "INEI, en las series del BCRP"), "url": f"{BCRP}mensuales/resultados/{codigo}/html", **mas}


def del_bolsillo(s: dict[str, list[Mes]], base: float) -> list[dict]:
    """Cuánto suben los alimentos y cuánto pesan frente a lo que se gana. ``base``: el índice de alimentos, promedio de 2025."""
    alimentos, general, indice, minimo, formal = (s[c] for c in ("PN09822PM", "PN01273PM", "PN39445PM", "PN02124PM", "PN37696PM"))
    canasta, sueldo = HOGAR * LINEA_LIMA * indice[-1].valor / base, minimo[-1]
    como = f"Línea de pobreza extrema de Lima y Callao en 2025 (S/ {LINEA_LIMA} por persona, INEI) por {HOGAR} personas y por el alza de los alimentos desde entonces."
    return [
        _del_bcrp("inflacion", "alza de los alimentos en un año, en Lima", "PN09822PM", alimentos[-1].valor, "%", alimentos[-1].fin, signo=True, antes=[alimentos[-2].fin.isoformat(), round(alimentos[-2].valor, 2)],
                  serie=[round(m.valor, 2) for m in alimentos[-13:]], nota="Índice de precios de alimentos y bebidas de Lima Metropolitana. Fuera de Lima no se publica solo de alimentos."),
        _del_bcrp("inflacion-general", "alza de todos los precios en un año, en Lima", "PN01273PM", general[-1].valor, "%", general[-1].fin, signo=True, antes=[general[-2].fin.isoformat(), round(general[-2].valor, 2)], serie=[round(m.valor, 2) for m in general[-13:]],
                  nota="Todos los productos y servicios. Si los alimentos suben más que esto, pesan más en el gasto."),
        _del_bcrp("canasta", "cuesta comer lo mínimo un mes, cuatro personas en Lima", "PN39445PM", canasta, "S/", indice[-1].fin, estimado=True, nota=f"Estimación del equipo. {como} No es la canasta que publica el INEI."),
        _del_bcrp("canasta-minimo", "de un sueldo mínimo se va en comer lo mínimo, cuatro personas en Lima", "PN02124PM", 100 * canasta / sueldo.valor, "%", min(indice[-1].fin, sueldo.fin), estimado=True,
                  nota=f"Estimación del equipo: la comida de un mes (S/ {canasta:.0f}) entre el sueldo mínimo (S/ {sueldo.valor:.0f}). Más de 100 % quiere decir que un solo sueldo mínimo no alcanza. {como}"),
        _del_bcrp("canasta-formal", "del ingreso formal privado se va en comer lo mínimo, cuatro personas", "PN37696PM", 100 * canasta / formal[-1].valor, "%", formal[-1].fin, estimado=True, fuente="BCRP y SUNAT; INEI", maxDias=100,
                  nota=f"Estimación del equipo: la comida de un mes en Lima (S/ {canasta:.0f}) entre el ingreso promedio del sector formal privado (S/ {formal[-1].valor:.0f}). La mayoría de quienes trabajan es informal y gana menos."),
        _del_bcrp("sueldo-minimo", "al mes, el sueldo mínimo", "PN02124PM", sueldo.valor, "S/", sueldo.fin, malo=-1, fuente="BCRP", maxDias=120, nota="Remuneración mínima vital, al mes, antes de descuentos."),
    ]


def de_cosechas(capas: dict[str, str]) -> tuple[list[dict], dict[str, dict[str, float]]]:
    """Qué parte de cada cultivo está en riesgo alto por el clima del mes, en el país y en cada departamento."""
    salen, mapa = [], {}
    for capa, texto in sorted(capas.items()):
        cultivo, areas, mes = CULTIVOS[capa], riesgo(texto), mes_de(texto)
        a, m = int(mes[:4]), int(mes[5:7])
        mapa[cultivo] = {d: v for d, x in sorted(areas.items()) if d != "PE" and (v := en_alto(x)) is not None}
        salen.append({"id": f"riesgo-{cultivo.lower().replace('í', 'i')}", "que": f"del cultivo de {cultivo.lower()} está en riesgo alto o muy alto por el clima", "valor": en_alto(areas["PE"]), "unidad": "%", "malo": 1, "hasta": date(a, m, monthrange(a, m)[1]).isoformat(),
                      "maxDias": 40, "fuente": "SENAMHI, pronóstico de riesgo agroclimático", "url": "https://idesep.senamhi.gob.pe/portalidesep/", "nota": "Es un pronóstico para el mes, no un daño medido. Se suma el área cultivada que el SENAMHI pone en alto o muy alto."})
    return salen, mapa


_ALERTA = {"fuente": "MIDAGRI, Alerta Agropecuaria N° 5", "url": "https://www.gob.pe/institucion/midagri/informes-publicaciones/8748807-efen", "hasta": "2026-12-17", "maxDias": 21, "malo": 1, "unidad": "ha"}
_SIEMBRAS = {"fuente": "MIDAGRI, Reporte de siembras N° 08-2026", "url": "https://www.gob.pe/institucion/midagri/informes-publicaciones/7645562", "hasta": "2026-10-31", "maxDias": 100, "malo": -1, "unidad": "%", "signo": True}
_VS5 = "Agosto a octubre de 2026 frente al promedio de las últimas cinco campañas."
#: Lo que solo está en un documento. Se escribe a mano al salir el siguiente.
DE_DOCUMENTO = [
    {"id": "siembras", "que": "siembras de los principales cultivos, frente a lo usual", "valor": -15.3, "nota": f"{_VS5} Son 491 210 hectáreas y lo usual son 579 811. Lo que no se siembra ahora falta en los mercados desde marzo.", **_SIEMBRAS},
    {"id": "siembras-papa", "que": "siembras de papa, frente a lo usual", "valor": -12.3, "nota": _VS5, **_SIEMBRAS},
    {"id": "siembras-arroz", "que": "siembras de arroz, frente a lo usual", "valor": -15.6, "nota": _VS5, **_SIEMBRAS},
    {"id": "siembras-maiz", "que": "siembras de maíz amiláceo, frente a lo usual", "valor": -26.7, "nota": _VS5, **_SIEMBRAS},
    {"id": "hectareas-afectadas", "que": "de cultivos afectadas por lluvias en Piura y Tumbes, preliminar", "valor": 10000, "nota": "Aproximado y preliminar. Los gremios hablan de hasta 40 000, sin evaluación de campo.", **_ALERTA},
    {"id": "hectareas-perdidas", "que": "de cultivos perdidas por lluvias en Piura y Tumbes, preliminar", "valor": 1000, "nota": "Aproximado y preliminar. Son parte de las afectadas.", **_ALERTA},
    {"id": "inseguridad", "que": "de la población tuvo inseguridad alimentaria moderada o severa en 2025", "valor": 30.5, "unidad": "%", "malo": 1, "hasta": "2025-12-31", "maxDias": 600, "fuente": "INEI, 2025", "url": "https://www.gob.pe/institucion/inei/noticias/1405139-inseguridad-alimentaria-afecto-al-30-5-de-la-poblacion-en-el-ano-2025", "nota": "Dato anual de todo el país: es de antes de las lluvias de esta temporada."},
]


def cosechas(capas: dict[str, str]) -> dict:
    """Lo del SENAMHI, listo para guardar: así una lectura fallida sigue con la anterior."""
    indicadores, mapa = de_cosechas(capas)
    return {"indicadores": indicadores, "riesgo": mapa}


def une(leido: dict, campo: dict, extraido: date) -> dict:
    """``leido``: las series del BCRP. ``campo``: lo que da ``cosechas``."""
    return {"schema": ESQUEMA, "extraido": extraido.isoformat(), "indicadores": [*del_bolsillo(series(leido), leido["promedio2025"]["PN39445PM"]), *DE_DOCUMENTO, *campo["indicadores"]], "riesgo": campo["riesgo"]}


def documento(leido: dict, capas: dict[str, str], extraido: date) -> dict:
    return une(leido, cosechas(capas), extraido)


#: Los documentos que se copian a mano: su página, qué edición está copiada y cómo la nombra la página. Una más nueva se avisa.
EDICIONES = {"midagri-siembras": ("MIDAGRI, siembras", _SIEMBRAS["url"], 8, r"Reporte alertivo - N\.\s*°\s*(\d+)"),
             "midagri-alerta": ("MIDAGRI, alerta agropecuaria", _ALERTA["url"], 5, r"Alerta N\.\s*°\s*(\d+)")}


def edicion(texto: str, patron: str) -> int:
    """El número de la última edición que lista la página."""
    if not (hay := [int(n) for n in re.findall(patron, texto)]):
        raise FuenteCaida("la página de un documento del MIDAGRI ya no lista sus ediciones")
    return max(hay)
