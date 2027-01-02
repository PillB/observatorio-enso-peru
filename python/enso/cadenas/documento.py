"""Arma el documento de «Cómo se conecta» (``tablero-cadenas/1``) con lo que haya, y dice lo que falta.

Junta las series semanales con lo que entreguen los modelos. Aquí no se estima ni se pronostica nada: sin un efecto probado, todo el cambio
queda «sin explicar», y sin un pronóstico examinado no va ninguno. Qué puede decir cada parte lo decide ``documento.js``, la misma revisión
de la página; ``revisa`` la llama con Node. Cómo se junta una semana lo decide ``series.py``, igual que para los modelos.

Uso, desde ``python/``::

    python -m enso.cadenas.documento CARPETA salida.json [PARTES]

``CARPETA`` trae siea-ingreso, siea-origen, siea-precio-lima, siea-precio-ciudad, el índice de precios (``inflacion.py``), la temperatura y las hectáreas de cada provincia. ``PARTES``, si va, trae un JSON por equipo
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
from statistics import fmean, median, quantiles
from typing import Callable, Iterable, NamedTuple, Optional

import numpy as np

from enso.tablero.ext_defensoria import MESES

from . import adaptacion, arrastre, calor, crecimiento, datos_duracion, inflacion, origenes, reemplazo, vuelta
from .series import DIAS, regla_de

REPO = Path(__file__).resolve().parents[3]
REVISION = REPO / "public/assets/js/tablero/cadenas/documento.js"
ESQUEMA = "tablero-cadenas/1"
SIEA = {"institucion": "MIDAGRI, tablero de abastecimiento y precios (SIEA)", "url": "https://siea.midagri.gob.pe/"}
#: Los cinco de la primera cadena: se guardan poco, vienen de pocos lugares y pesan mucho.
ALIMENTOS = {"papa": "Papa", "limon": "Limón", "cebolla": "Cebolla", "zanahoria": "Zanahoria", "tomate": "Tomate"}
SEMANAS_SERIE, ANTES, MAX_DIAS, IGUALES = 104, 4, 14, 5
#: Desde qué parte de lo usual de un alimento, el calor de los valles de la región Lima puede tener que ver con él. El limón viene de Piura y Tumbes.
DE_LOS_VALLES, REGION_LIMA = 0.1, "15"
SEMANA = timedelta(days=7)
#: Cuántos días de precios van uno por uno, para poner al lado el mayorista y el puesto.
VISITAS = timedelta(weeks=9)


class Lleva(NamedTuple):
    """Cómo se dice un valor de otro año en la semana que se mira: los soles, sin la inflación; las toneladas, al tamaño de hoy; los grados, tal cual."""

    lleva: Callable[[float, date, date], float]
    dice: Callable[[date], str]


TAL_CUAL = Lleva(lambda valor, desde, hasta: valor, lambda semana: "")


def al_tamanio_de_hoy(crece: dict[date, float]) -> Lleva:
    def dice(semana: date) -> str:
        mas = round(100 * (crece.get(semana, 1.0) - 1))
        return f", {'más' if mas > 0 else 'menos'} {abs(mas)} %, porque a Lima llega cada año {'más' if mas > 0 else 'menos'} comida" if mas else ""
    return Lleva(lambda valor, _desde, hasta: valor * crece.get(hasta, 1.0), dice)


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
    lugar: str = "lima-mayor"
    #: Con qué semanas de otros años se compara. En los precios, apartar el fin de año no acierta más.
    epoca: Callable[[date], list[date]] = origenes.vecinas


MEDIDAS = {
    "abasto": Medida("siea-ingreso.csv.gz", "ingreso", "abasto", "{} que llega a Lima", "toneladas por semana", 0, DIAS, fmean, "promedio", epoca=origenes.iguales),
    "precio": Medida("siea-precio-lima.csv.gz", "precio-mayor", "precio", "{}, precio al por mayor en Lima", "soles por kilo", 2, 0, median, "mediana"),
    "consumo": Medida("siea-precio-ciudad.csv.gz", "precio-consumidor", "consumo", "{}, precio al consumidor en Lima", "soles por kilo", 2, 0, median, "mediana", "15"),
}
CALOR = Medida(calor.TEMPERATURA, calor.SERIE, "clima", "Noches en los valles de Lima", "°C de mínima", 1, 0, fmean, "promedio")
#: La variedad que más toneladas trajo en 2025 y cómo se llama. Zanahoria y tomate vienen de una sola.
VARIEDAD = {"papa": ("papa.papa-blanca", "Papa blanca"), "limon": ("limon.limon-sutil-bolsa", "Limón sutil, en bolsa"),
            "cebolla": ("cebolla.cebolla-cabeza-roja", "Cebolla roja"), "zanahoria": ("zanahoria", "Zanahoria"), "tomate": ("tomate", "Tomate")}
#: La variedad con que se midió cuánto de un cambio al por mayor llega al puesto (``efectos_enlaces.PAREJAS``), al por mayor y en el puesto. Del puesto no hay
#: índice: se sigue esa serie.
MAYOR_DE = {"papa": "papa.papa-yungay", "limon": "limon.limon-sutil-bolsa", "cebolla": "cebolla.cebolla-cabeza-roja", "zanahoria": "zanahoria", "tomate": "tomate"}
DE_CONSUMO = {"papa": ("papa.papa-yungay", "Papa yungay"), "limon": ("limon.limon-sutil-bolsa", "Limón sutil"), "cebolla": ("cebolla", "Cebolla"),
              "zanahoria": ("zanahoria", "Zanahoria"), "tomate": ("tomate", "Tomate")}
#: De qué serie es la semana de cada alimento, y de qué variedad su último día.
PRECIOS = {"precio": ({c: c for c in ALIMENTOS}, VARIEDAD), "consumo": ({c: v for c, (v, _) in DE_CONSUMO.items()}, DE_CONSUMO)}
#: Lo que creemos que empuja y todavía no se mide. Se dibuja sin cifra: callarlo haría creer que no influye.
FALTAN = {"lluvia": ("clima", "Lluvia en los valles de origen", "mm por semana", -1), "vias": ("vias", "Vías cerradas desde el origen", "días cerrados", -1),
          "diesel": ("combustible", "Diésel", "soles por galón", 1)}


# --- De días a semanas ------------------------------------------------------------------------------------------------------

def lunes(dia: date) -> date:
    return dia - timedelta(days=dia.weekday())


def _leidos(ruta: Path, pide: set[str], lugar: str) -> dict[str, dict[date, float]]:
    salen: dict[str, dict[date, float]] = defaultdict(dict)
    with gzip.open(ruta, "rt", encoding="utf-8", newline="") as f:
        for fila in csv.DictReader(f):
            if fila["serie"] in pide and fila["lugar"] == lugar:
                salen[fila["serie"]][date.fromisoformat(fila["fecha"])] = float(fila["valor"])
    return dict(salen)


def dias(ruta: Path, series: Iterable[str], lugar: str) -> dict[str, dict[date, float]]:
    """serie → día → valor, solo de las series y del lugar pedidos. Que falte una entera es un error, no un hueco."""
    pide = set(series)
    salen = _leidos(ruta, pide, lugar)
    if faltan := sorted(pide - set(salen)):
        raise ValueError(f"{ruta.name} no trae {', '.join(faltan)}")
    return salen


class PorDia(NamedTuple):
    """Lo de una serie, día por día. ``entera``: lo que dio su fuente, y con eso se arman las semanas. ``todo``: además, los días que la fuente todavía no da y ya dijo el
    reporte diario (``reemplazo.py``). Esos no hacen semana: no dicen de dónde vino la carga, y les falta el sábado."""

    entera: dict[date, float]
    todo: dict[date, float]

    def fuente(self) -> dict:
        if not (extra := self.todo.keys() - self.entera.keys()):
            return SIEA
        d = min(extra)
        return {**SIEA, "institucion": f"{SIEA['institucion']} y, desde el {d.day} de {MESES[d.month - 1]}, su reporte diario del Gran Mercado"}


def con_reemplazo(carpeta: Path, m: Medida, series: Iterable[str]) -> dict[str, PorDia]:
    leidas, encima = dias(carpeta / m.archivo, series, m.lugar), carpeta / reemplazo.CARPETA / m.archivo
    extra = _leidos(encima, set(leidas), m.lugar) if encima.exists() else {}
    return {s: PorDia(v, {**extra.get(s, {}), **v}) for s, v in leidas.items()}


def semanas(por_dia: dict[date, float], serie: str, minimo: int = 0) -> dict[date, Optional[float]]:
    """Lunes → lo de esa semana, con la regla de ``series.py``. Si no alcanza queda en None: la semana existe y no se sabe cuánto fue."""
    desde = lunes(min(por_dia))
    cubo = np.full(((max(por_dia) - desde).days // DIAS + 1, DIAS), np.nan)
    for dia, v in por_dia.items():
        cubo[divmod((dia - desde).days, DIAS)] = v
    juntas = np.where(np.isfinite(cubo).sum(1) >= minimo, regla_de(serie).junta(cubo, None), np.nan)
    return {desde + SEMANA * n: float(v) if np.isfinite(v) else None for n, v in enumerate(juntas)}


def usual(por_semana: dict[date, Optional[float]], semana: date, m: Medida, lleva: Lleva = TAL_CUAL, este: Optional[int] = None) -> Optional[dict]:
    """La misma época (dos semanas a cada lado) en los cinco años anteriores. Con menos de tres años, no se dice. ``este``: el año del que se habla; si no, el del domingo."""
    hay = [s for s in m.epoca(semana) if por_semana.get(s) is not None]
    atras = {(semana - s).days // 350 for s in hay}
    if (anios := len(atras)) < 3:
        return None
    epoca = f"la semana de {cual}" if m.epoca is origenes.iguales and (cual := origenes.fiesta(semana)) else "la misma época"
    return {"valor": m.resume([lleva.lleva(por_semana[s], s, semana) for s in hay]), "como": f"{m.como} de {epoca} en los {anios} años anteriores{lleva.dice(semana)}",
            "anos": [(este or (semana + timedelta(days=6)).year) - n for n in (max(atras), min(atras))]}


def usuales(por_semana: dict[date, Optional[float]], cuales: Iterable[date], m: Medida, lleva: Lleva) -> list[list]:
    """Lo usual de cada una de esas semanas, con la fecha de su domingo."""
    hay = [(s, usual(por_semana, s, m, lleva)) for s in cuales]
    return [[(s + timedelta(days=6)).isoformat(), u and round(u["valor"], m.decimales)] for s, u in hay]


def que_vienen(ultima: date, cuantas: int = 4) -> list[date]:
    """Las semanas del pronóstico."""
    return [ultima + SEMANA * n for n in range(1, cuantas + 1)]


# --- Las partes del documento -----------------------------------------------------------------------------------------------

def cerrada(por_semana: dict[date, Optional[float]], corte: date) -> dict[date, Optional[float]]:
    """Solo semanas que ya terminaron el día del corte: una a medias se lee como una caída."""
    return {s: v for s, v in por_semana.items() if s + timedelta(days=6) <= corte}


def entera(por_semana: dict[date, Optional[float]]) -> date:
    """La última semana de la que se sabe cuánto fue. El lunes en la mañana falta el domingo: abrir ahí la página la dejaba sin una sola cifra."""
    return max((s for s, v in por_semana.items() if v is not None), default=max(por_semana))


def hasta(por_semana: dict[date, Optional[float]], semana: date) -> dict[date, Optional[float]]:
    return {s: v for s, v in por_semana.items() if s <= semana}


def enteras(por_dia: dict[date, float], m: Medida, corte: date) -> dict[date, Optional[float]]:
    """Sus semanas, hasta la última de la que se sabe cuánto fue."""
    serie = cerrada(semanas(por_dia, m.serie, m.minimo), corte)
    return hasta(serie, entera(serie))


def suele(por_semana: dict[date, Optional[float]], m: Medida, lleva: Lleva) -> Optional[list[float]]:
    """Entre cuántas veces y cuántas veces lo usual queda un precio en 8 de cada 10 semanas corrientes: el corte de 10 y el de 90, igual que ``origenes.suele`` en las
    toneladas, y cada semana contra lo usual que se podía decir entonces. Vale también para un día: un precio suelto no se aparta más que su semana (``datos.md``)."""
    antes_de = min(origenes.CALMA, max(por_semana))
    corrientes = [(v, usual(por_semana, s, m, lleva)) for s, v in por_semana.items() if v is not None and s < antes_de]
    veces = [v / u["valor"] for v, u in corrientes if u]
    if len(veces) < origenes.CASOS:
        return None
    cortes = quantiles(veces, n=10, method="inclusive")
    return [round(cortes[0], 2), round(cortes[-1], 2)]


def nodo(ident: str, m: Medida, alimento: str, por_semana: dict[date, Optional[float]], lleva: Lleva = TAL_CUAL) -> dict:
    """Cada semana lleva la fecha de su domingo: hasta ese día llega lo que dice. Un precio dice también lo usual de las semanas que vienen y entre qué y qué se mueve."""
    ultima = max(por_semana)
    fin = lambda s: (s + timedelta(days=6)).isoformat()  # noqa: E731
    red = lambda v: None if v is None else round(v, m.decimales)  # noqa: E731
    v, normal = red(por_semana[ultima]), usual(por_semana, ultima, m, lleva)
    hoy = {"valor": v, "fecha": fin(ultima), **({"motivo": "la última semana vino con días sin reportar"} if v is None else {})}
    return {"id": ident, "nombre": m.nombre.format(alimento), "grupo": m.grupo, "lugar": m.lugar, "unidad": m.unidad, "hoy": hoy,
            "normal": normal and {**normal, "valor": red(normal["valor"])}, "fuente": SIEA, "maxDias": MAX_DIAS,
            "usuales": usuales(por_semana, sorted(por_semana)[-origenes.SEMANAS:], m, lleva),
            **({"usualesQueVienen": usuales(por_semana, que_vienen(ultima), m, lleva), "suele": suele(por_semana, m, lleva)} if m.grupo in PRECIOS else {}),
            "serie": [[fin(s), red(por_semana[s])] for s in sorted(por_semana)[-SEMANAS_SERIE:]]}


def _el_de(por_dia: dict[date, float], corte: date, que: str) -> tuple[date, float]:
    if not (hay := [d for d in por_dia if d <= corte]):
        raise ValueError(f"«{que}» no trae ningún precio hasta el {corte}")
    return max(hay), por_dia[max(hay)]


def reciente(indice: dict[date, float], de_la_variedad: dict[date, float], variedad: str, corte: date) -> dict:
    """El último día con precio y el de cuatro semanas antes, de una variedad con nombre: ``precio-mayor.<alimento>`` es un índice y nadie lo pagó. ``indice``
    dice dónde quedó la serie que se pronostica. Una media semanal llega tarde: el 30 de diciembre el limón saltó de un día al otro y la semana no lo decía."""
    dia, ahora = _el_de(de_la_variedad, corte, variedad)
    _, serie = _el_de(indice, dia, variedad)
    antes, costaba = _el_de(de_la_variedad, dia - SEMANA * ANTES, variedad)
    return {"fecha": dia.isoformat(), "valor": round(ahora, 2), "variedad": variedad, "indice": round(serie, 2), "antes": {"fecha": antes.isoformat(), "valor": round(costaba, 2)}}


def _de_ese_dia(de_la_variedad: dict[date, float], dia: date, m: Medida, lleva: Lleva) -> Optional[dict]:
    """Lo usual de esa variedad en la época de ese día. Lo de la semana anterior no sirve al lado de su precio: el limón estaba en lo usual el 27 y el 30 no."""
    usual_ = usual(semanas(de_la_variedad, m.serie, m.minimo), lunes(dia), m, lleva, dia.year)
    return usual_ and {**usual_, "valor": round(usual_["valor"], m.decimales)}


def _el_ultimo_dia(indice: dict[date, float], suya: dict[date, float], variedad: str, corte: date, m: Medida, lleva: Lleva, semana: date) -> dict:
    """``reciente``, con lo usual a su lado. Si la variedad no tiene precio desde antes de la última semana entera no va: el alimento puede seguir vendiéndose en otras."""
    dia, _ = _el_de(suya, corte, variedad)
    if dia < semana:
        return {}
    return {"reciente": {**reciente(indice, suya, variedad, corte), "normal": _de_ese_dia(suya, dia, m, lleva), "usualesQueVienen": usuales(semanas(suya, m.serie, m.minimo), que_vienen(semana), m, lleva)}}


def sueltos(por_dia: dict[date, float], cerrado: date, corte: date) -> list[dict]:
    """Los días que siguen a la última semana entera, cada uno con lo que trajo ese mismo día en las cinco semanas anteriores: un lunes no se compara con
    un domingo, ni dos días con una semana."""
    salen = []
    for dia in sorted(d for d in por_dia if cerrado < d <= corte):
        iguales = [por_dia[e] for n in range(1, IGUALES + 1) if (e := dia - SEMANA * n) in por_dia]
        if len(iguales) == IGUALES:
            salen.append({"fecha": dia.isoformat(), "valor": round(por_dia[dia]), "desde": round(min(iguales)), "hasta": round(max(iguales))})
    return salen


def vacio(ident: str) -> dict:
    grupo, nombre, unidad, _ = FALTAN[ident]
    return {"id": ident, "nombre": nombre, "grupo": grupo, "lugar": "PE", "unidad": unidad, "hoy": {"valor": None, "motivo": "sin dato"},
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


def de_los_valles(origen: dict) -> float:
    """Qué parte de lo que suele llegar sale de la región Lima."""
    def pesa(lugares: list[dict]) -> float:
        return sum(v or 0 for x in lugares for v in x["usual"])
    return pesa([x for x in origen["departamentos"] if x["lugar"] == REGION_LIMA]) / (pesa(origen["departamentos"]) or 1)


def pendientes(clave: str, alimento: str, origen: dict) -> list[dict]:
    """Los vínculos de un alimento, todos sin medir."""
    def v(de: str, a: str, signo: int, motivo: str) -> dict:
        return {"id": f"{de}>{a}", "de": de, "a": a, "signo": signo, "evidencia": "sin-dato", "motivo": motivo}
    ab, pr, n = f"abasto-{clave}", f"precio-{clave}", alimento.lower()
    calor_ = [v("calor", ab, -1, f"Creemos que el calor en la costa daña el cultivo y reduce lo que llega de {n}. Todavía no está medido")]
    return [*(calor_ if de_los_valles(origen) >= DE_LOS_VALLES else []),
            v("lluvia", ab, -1, f"Creemos que la lluvia en el origen reduce lo que llega de {n}. Todavía no está medido"),
            v("vias", ab, -1, f"Creemos que una vía cerrada reduce lo que llega de {n}. Todavía no está medido"),
            v("diesel", pr, 1, f"Creemos que el diésel encarece el transporte de {n}. Todavía no está medido"),
            v(ab, pr, -1, f"Creemos que si llega menos {n} su precio cambia. Todavía no está medido"),
            v(pr, f"consumo-{clave}", 1, f"Creemos que lo que cambia el precio al por mayor de {n} llega al puesto del mercado. Todavía no está medido")]


def _abasto(carpeta: Path, corte: date) -> tuple[list[dict], list[dict], list[dict]]:
    """Los nodos, los cambios y los lugares de origen de las toneladas, hasta la última semana entera de cada alimento."""
    m, salidas, nodos, cambios, de_donde = MEDIDAS["abasto"], origenes.lee(carpeta, ALIMENTOS), [], [], []
    leidas, crece = con_reemplazo(carpeta, m, [f"{m.serie}.{c}" for c in ALIMENTOS]), crecimiento.carga(carpeta)
    for clave, alimento in ALIMENTOS.items():
        suya = leidas[f"{m.serie}.{clave}"]
        serie = enteras(suya.entera, m, corte)
        nodos.append({**nodo(f"abasto-{clave}", m, alimento, serie, al_tamanio_de_hoy(crece)), "fuente": suya.fuente(), "sueltos": sueltos(suya.todo, max(serie) + timedelta(days=6), corte)})
        cambios.append(aporte(f"abasto-{clave}", serie))
        de_donde.append(origenes.arma(clave, salidas[clave], serie, crece))
    return nodos, cambios, de_donde


def visitas(mayor: dict[date, float], puesto: dict[date, float], variedad: str, corte: date) -> dict:
    """Los dos precios de una misma variedad, día por día: cuándo se movió uno y cuándo el otro. No se restan."""
    def dias_de(serie: dict[date, float]) -> list[list]:
        return [[d.isoformat(), round(v, 2)] for d, v in sorted(serie.items()) if corte - VISITAS < d <= corte]
    return {"variedad": variedad, "mayor": dias_de(mayor), "puesto": dias_de(puesto)}


def promedio(de_cada: list[dict[date, Optional[float]]]) -> dict[date, Optional[float]]:
    """El de varios alimentos, semana por semana. Si falta uno, esa semana no se dice: sin la papa el promedio subiría solo."""
    juntas = [(s, [x.get(s) for x in de_cada]) for s in sorted(set().union(*de_cada))]
    return {s: fmean(v) if None not in v else None for s, v in juntas}


def _parejas(carpeta: Path, corte: date, lleva: Lleva) -> tuple[dict[str, dict], list[dict]]:
    """Las mismas variedades al por mayor y en el puesto: las visitas de cada alimento y el promedio de los cinco, que es para lo que vale lo medido."""
    series, cinco = {}, []
    for cual, de in (("precio", MAYOR_DE), ("consumo", PRECIOS["consumo"][0])):
        m = MEDIDAS[cual]
        leidas = con_reemplazo(carpeta, m, [f"{m.serie}.{v}" for v in de.values()])
        series[cual] = {c: leidas[f"{m.serie}.{v}"].entera for c, v in de.items()}
        juntas = promedio([cerrada(semanas(leidas[f"{m.serie}.{v}"].entera, m.serie, m.minimo), corte) for v in de.values()])
        cinco.append(nodo(f"{cual}-cinco", m, "Promedio de los cinco alimentos", juntas, lleva))
    return {f"consumo-{c}": visitas(series["precio"][c], series["consumo"][c], nombre, corte) for c, (_, nombre) in DE_CONSUMO.items()}, cinco


def _precios(carpeta: Path, corte: date, enteras: dict[str, date]) -> tuple[list[dict], list[dict]]:
    """Los del mayorista y los del puesto. ``enteras``: hasta qué semana van las toneladas de cada alimento."""
    lleva = Lleva(inflacion.carga(carpeta).lleva, lambda semana: ", descontada la inflación")
    de_cada = [_precio(carpeta, corte, cual, lleva, enteras if cual == "precio" else {}) for cual in PRECIOS]
    de_las_visitas, cinco = _parejas(carpeta, corte, lleva)
    nodos = [{**n, "visitas": de_las_visitas[n["id"]]} if n["id"] in de_las_visitas else n for suyos, _ in de_cada for n in suyos]
    return [*nodos, *cinco], [a for _, cambios in de_cada for a in cambios]


def _precio(carpeta: Path, corte: date, cual: str, lleva: Lleva, enteras: dict[str, date]) -> tuple[list[dict], list[dict]]:
    """Los nodos y los cambios de un precio, al por mayor o al consumidor, cada uno con el último día de una variedad con nombre. Las semanas del mayorista terminan
    donde terminan las de sus toneladas: van en la misma tira, y lo que costó después lo dice ``reciente``."""
    m, (de_la_semana, variedades), nodos, cambios = MEDIDAS[cual], PRECIOS[cual], [], []
    leidas = con_reemplazo(carpeta, m, [f"{m.serie}.{s}" for s in {*de_la_semana.values(), *(v for v, _ in variedades.values())}])
    for clave, alimento in ALIMENTOS.items():
        indice, (variedad, nombre) = leidas[f"{m.serie}.{de_la_semana[clave]}"], variedades[clave]
        serie = hasta(cerrada(semanas(indice.entera, m.serie, m.minimo), corte), enteras.get(clave, corte))
        ultimo = _el_ultimo_dia(indice.todo, leidas[f"{m.serie}.{variedad}"].todo, nombre, corte, m, lleva, max(serie))
        nodos.append({**nodo(f"{cual}-{clave}", m, alimento, serie, lleva), "fuente": indice.fuente(), **ultimo})
        cambios.append(aporte(f"{cual}-{clave}", serie))
    return nodos, cambios


def _calor(carpeta: Path, corte: date) -> dict:
    return {**nodo("calor", CALOR, "", calor.hasta(calor.noches(carpeta), corte)), "fuente": calor.FUENTE, "lugar": "valles-de-lima"}


def _ultimo_domingo(nodos: list[dict], corte: date) -> str:
    """El de la última semana que ya terminó y de la que se sabe algo, entera o no: con lo que costó ese viernes ya se pronostica. El precio de un martes dice que se llega
    al domingo de antes: sin eso, la fecha retrocedía cada martes que las semanas no se podían cerrar."""
    semana = timedelta(days=7)
    vistos = [lunes(date.fromisoformat(n["reciente"]["fecha"])) - timedelta(days=1) for n in nodos if n.get("reciente")]
    return max([n["serie"][-1][0] for n in nodos] + [(d + semana if d + semana <= corte else d).isoformat() for d in vistos])


def arma(carpeta: Path, corte: date, ahora: datetime) -> dict:
    """``corte``: el último día con datos completos. Lo que sigue no entra."""
    abasto, cambios, de_donde = _abasto(carpeta, corte)
    precio, otros = _precios(carpeta, corte, {c: lunes(date.fromisoformat(n["serie"][-1][0])) for c, n in zip(ALIMENTOS, abasto, strict=True)})
    return {"schema": ESQUEMA, "demo": False, "examen": None, "generado": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "datosHasta": _ultimo_domingo([*abasto, *precio], corte), "nodos": [_calor(carpeta, corte), *(vacio(i) for i in FALTAN), *abasto, *precio],
            "enlaces": [e for (c, a), o in zip(ALIMENTOS.items(), de_donde, strict=True) for e in pendientes(c, a, o)], "juntos": [], "origenes": de_donde, "caminos": [],
            "aportes": [a for a in [*cambios, *otros] if a], "pronosticos": [], "respuestas": []}


#: Qué hace que dos cosas de una lista sean la misma. Lo que trae un equipo ocupa el lugar de lo que había.
MISMO = {"nodos": ("id",), "origenes": ("nodo",), "caminos": ("nodo",), "enlaces": ("de", "a", "sentido"), "juntos": ("a", "b", "sobre"), "aportes": ("nodo",), "pronosticos": ("nodo",),
         "respuestas": ("de", "a"), "limites": ("regla",), "viajes": ("lugar",), "avisos": ("id",), "repeticiones": ("id",), "sustitutos": ("id",),
         "basicos": ("departamento",), "bloqueos": ("id",), "riego": ("id",), "caras": ("id",), "duracion": ("id",), "ultimos": ("caja",), "calendario": ("alimento",), "siembra": ("id",), "arrastre": ("id",), "adaptacion": ("id",), "vuelta": ("id",), "aceituna": ("id",)}
#: Lo que no es una lista: una cosa sola, que ocupa el lugar de la que había.
SUELTOS = ("examen", "menosLlega")


def une(doc: dict, parte: dict, nombre: str) -> dict:
    """El documento con lo que entregó un equipo. Dos respuestas a lo mismo dentro de una entrega no se eligen aquí: es un error de esa entrega."""
    if ajenas := sorted(set(parte) - {*MISMO, *SUELTOS}):
        raise ValueError(f"{nombre} trae {', '.join(ajenas)}, que no es nada que el documento lleve")
    salen = doc | {k: parte[k] for k in SUELTOS if k in parte}
    for lista, claves in MISMO.items():
        nuevas = {tuple(x.get(k) for k in claves): x for x in parte.get(lista, [])}
        if len(nuevas) < len(parte.get(lista, [])):
            raise ValueError(f"{nombre} repite algo en «{lista}»: no se sabe cuál vale")
        quedan = {tuple(x.get(k) for k in claves): x for x in doc.get(lista, [])}
        salen[lista] = list({**quedan, **nuevas}.values())
    return salen


def _lo_ultimo(nodo: dict) -> tuple[str, float]:
    """Lo último que se sabe: el día suelto de un precio; si no, la última semana con dato."""
    if visto := nodo.get("reciente"):
        return visto["fecha"], visto["indice"]
    return next(((f, v) for f, v in reversed(nodo["serie"]) if v is not None), ("", 0.0))


def contrasta(doc: dict) -> dict:
    """Lo que ya pasó después de hacerse cada pronóstico, al lado. ``dentro`` habla del rango que se dibuja, el de 8 de cada 10. Salirse de ese pasa 2 de cada 10 veces
    y no desmiente nada; salirse del de 9 de cada 10 (``dentro90``), sí, y ese pronóstico ya no se publica."""
    nodos = {n["id"]: n for n in doc["nodos"]}

    def uno(p: dict) -> dict:
        fecha, valor = _lo_ultimo(nodo := nodos[p["nodo"]])
        if p.get("publicable") and nodo["grupo"] in PRECIOS and not nodo.get("reciente"):
            return {**p, "publicable": False, "motivo": "la variedad que se sigue no tiene precio en la última semana: no se sabe si lo que pasó ya lo desmiente"}
        if fecha <= p["corte"]:
            return p
        s = next((x for x in p["semanas"] if x["fecha"] >= fecha), p["semanas"][-1])
        sale = {**p, "paso": {"fecha": fecha, "valor": valor, "dentro": s["p10"] <= valor <= s["p90"], "dentro90": s["p05"] <= valor <= s["p95"]}}
        return sale if sale["paso"]["dentro90"] else {**sale, "publicable": False, "motivo": f"lo que pasó el {fecha} se salió de su rango; el próximo lo toma en cuenta"}
    return {**doc, "pronosticos": [uno(p) for p in doc["pronosticos"]]}


#: Pasados estos días la temperatura de una semana no habla de hoy: es el ``VIEJO`` de la revisión de la página, que la rechaza.
VIEJO = 14
#: Una cuenta firmada que se vuelve a hacer cada enero. Pasados estos días desde que se hizo (``hecha``), la revisión de la página la rechaza.
CADA_ENERO = 400


def _de_estos_dias(doc: dict, fecha: str) -> bool:
    return (date.fromisoformat(doc["datosHasta"]) - date.fromisoformat(fecha)).days <= VIEJO


def vigente(doc: dict) -> dict:
    """Sin lo que caducó. Una fuente que calla un mes se lleva lo suyo y no la página entera: la revisión rechaza el documento completo por un solo pronóstico viejo.
    Un pronóstico vale mientras le quede una semana por venir: se examinó en las cuatro."""
    def de_ahora(x: dict) -> bool:
        return x["hasta"] is None or _de_estos_dias(doc, x["hasta"])
    de_dos_semanas = {k: [*filter(de_ahora, doc[k])] for k in ("limites", "sustitutos", "caras") if k in doc}
    doc = _con_su_tabla(_por_venir(_sin_cuentas_viejas(doc)))
    return {**doc, "pronosticos": [_sin_alza_vieja(p, doc) for p in doc["pronosticos"] if p["semanas"][-1]["fecha"] > doc["datosHasta"]], **de_dos_semanas,
            **({"avisos": [*filter(_vale_hoy(doc), doc["avisos"])]} if "avisos" in doc else {}),
            **{k: [x for x in doc[k] if x[hasta] >= _hoy(doc)] for k, hasta in (("basicos", "vale"), ("riego", "vence"), ("ultimos", "vence"), ("siembra", "vence"), ("aceituna", "vence")) if k in doc}}


def _por_venir(doc: dict) -> dict:
    """Cuánto puede durar El Niño, sin los meses que ya pasaron. El de ahora todavía cuenta. Sin un informe nuevo en cinco semanas, no se dice. Pasado el año de los caminos, se van."""
    if "duracion" not in doc:
        return doc
    hoy = _hoy(doc)
    suyos = [{**x, "meses": [m for m in x["meses"] if m["mes"] >= hoy[:7]]} for x in doc["duracion"] if x["vence"] >= hoy]
    return {**doc, "duracion": [{**x, "caminos": [c for c in x["caminos"] if x["meses"][0]["mes"] < f"{datos_duracion.ANO + 1}"]} for x in suyos if x["meses"]]}


def _con_su_tabla(doc: dict) -> dict:
    """El calendario de siembras, solo al lado de una tabla del ENFEN que hable de ese año: sin ella, el camino más largo quedaría sin su número. El 1 de enero que sigue la tabla ya no trae meses de ese año (``_por_venir``), y se calla.
    ``piso`` habla de enero a marzo: desde abril sobra. El limón trae solo lo que se cosechó en aquellos años, sin ``ano`` ni ``hasta``: no envejece, y sale mientras la tabla hable del año de los caminos."""
    de_que_ano = {m["mes"][:4] for tabla in doc.get("duracion", []) for m in tabla["meses"]}

    def vale(x: dict) -> bool:
        return str(x.get("ano", datos_duracion.ANO)) in de_que_ano and ("hasta" not in x or _de_estos_dias(doc, x["hasta"]))

    def de_hoy(x: dict) -> dict:
        return {k: v for k, v in x.items() if k != "piso" or _hoy(doc) <= f"{x['ano']}-03-31"}
    return {**doc, "calendario": [de_hoy(x) for x in doc["calendario"] if vale(x)]} if "calendario" in doc else doc


def _sin_cuentas_viejas(doc: dict) -> dict:
    x = doc.get("menosLlega")
    return doc if not x or (date.fromisoformat(_hoy(doc)) - date.fromisoformat(x["hecha"])).days <= CADA_ENERO else {k: v for k, v in doc.items() if k != "menosLlega"}


def _sin_alza_vieja(p: dict, doc: dict) -> dict:
    """La probabilidad de subir habla de una semana, y el pronóstico, de cuatro: caduca antes que él. Tampoco queda en uno que dejó de ser publicable."""
    return p if "alza" not in p or (p.get("publicable") and p["alza"]["vale"] >= _hoy(doc)) else {k: v for k, v in p.items() if k != "alza"}


def _hoy(doc: dict) -> str:
    """En Lima."""
    return (datetime.fromisoformat(doc["generado"]) - timedelta(hours=5)).date().isoformat()


def _vale_hoy(doc: dict) -> Callable[[dict], bool]:
    """Un aviso vale hasta su día. Y habla de un alza que el precio de la página ya muestra: si ese precio es de antes, los dos no hablan de lo mismo y el aviso espera."""
    hoy = _hoy(doc)
    ultimo = {n["id"]: (n.get("reciente") or {}).get("fecha", "") for n in doc["nodos"]}
    return lambda x: x["hasta"] >= hoy and ultimo.get(x["nodo"], "") >= x["salto"]["fecha"]


#: Dos puntos de la misma vía a menos de estos kilómetros son un solo cierre: entre ellos tampoco se pasa.
MISMO_CIERRE = 50


def _entre(puntos: list[dict]) -> dict:
    """«entre Atico y Ocoña, en La Planchada»: del tramo entero vale lo que dicen todos sus puntos. Si no coinciden, no se dice."""
    dicen = {p.get("entre", "").split(", en ")[0] for p in puntos}
    return {"entre": dicen.pop()} if len(dicen) == 1 and "" not in dicen else {}


def _cierre(puntos: list[dict]) -> dict:
    """Los puntos dañados de un tramo, dichos como lo que son para quien maneja: una vía cerrada de tal a tal kilómetro."""
    if len(puntos) == 1:
        return {**puntos[0], "puntos": 1}
    primero, ultimo = puntos[0], puntos[-1]
    return {"via": primero["via"], "lugar": primero["lugar"], "km": primero["km"], "hasta": ultimo["km"], "desde": min(p["desde"] for p in puntos),
            "que": f"{len(puntos)} puntos dañados", "puntos": len(puntos), **_entre(puntos), **({"protesta": True} if all(p.get("protesta") for p in puntos) else {})}


def cierres(cortes: list[dict]) -> list[dict]:
    """Once puntos dañados seguidos no son once cortes. Un punto sin kilómetro no se junta con nadie."""
    con_km = sorted((c for c in cortes if c.get("km")), key=lambda c: (c["via"], float(c["km"])))
    tramos: list[list[dict]] = []
    for c in con_km:
        if tramos and tramos[-1][-1]["via"] == c["via"] and float(c["km"]) - float(tramos[-1][-1]["km"]) <= MISMO_CIERRE:
            tramos[-1].append(c)
        else:
            tramos.append([c])
    return [_cierre(t) for t in [*tramos, *([c] for c in cortes if not c.get("km"))]]


def _con_cierres(doc: dict) -> dict:
    def juntos(o: dict) -> dict:
        return {**o, **{k: cierres(o[k]) for k in ("cortes", "restringida") if o.get(k)}}
    caminos = [{**x, "origenes": [juntos(o) for o in x["origenes"]]} for x in doc["caminos"]]
    return {**doc, "caminos": caminos}


def _pesan(origen: dict) -> dict[str, dict[str, float]]:
    """provincia → qué parte puso de lo que llegó en las últimas cuatro semanas (``ahora``) y qué parte suele poner en esas mismas (``suele``), en %. Es la cuenta de la tabla
    de «De dónde llega»: lo que llega sin lugar entra en lo que llegó, y lo usual es la suma de los departamentos."""
    def suma(serie: list) -> float:
        return sum(v or 0 for v in serie[-origenes.VENTANAS[0]:])
    todo = {"ahora": sum(suma(x["serie"]) for x in origen["departamentos"]) + suma(origen["sinLugar"]), "suele": sum(suma(x["usual"]) for x in origen["departamentos"])}
    return {x["lugar"]: {k: round(100 * suma(x[campo]) / todo[k], 1) for k, campo in (("ahora", "serie"), ("suele", "usual")) if todo[k]} for x in origen["provincias"]}


def _con_lo_que_pesan(doc: dict) -> dict:
    """Arequipa suele mandar 3 de cada 100 kilos de papa, y cubriendo lo que falta manda 13: con lo usual solo, su vía cortada parecería no importar."""
    pesan = {o["nodo"]: _pesan(o) for o in doc["origenes"]}
    return {**doc, "caminos": [{**x, "origenes": [{**o, **pesan.get(x["nodo"], {}).get(o["lugar"], {})} for o in x["origenes"]]} for x in doc["caminos"]]}


def _con_viaje(doc: dict) -> dict:
    """Cuánto más gasta un camión que tiene que dar la vuelta (``flete.py``), solo en los orígenes con la vía cortada y otra abierta: una vuelta que nadie tiene que dar no es
    noticia. Con un precio del diésel de hace más de dos semanas no se dice."""
    llegan = {v["lugar"]: {k: x for k, x in v.items() if k != "lugar"} for v in doc.get("viajes", []) if _de_estos_dias(doc, v["hoy"]["fecha"])}
    def uno(o: dict) -> dict:
        return {**o, "viaje": llegan[o["lugar"]]} if o["lugar"] in llegan and o.get("cortes") and o.get("desvio") == "abierto" else o
    return {**{k: v for k, v in doc.items() if k != "viajes"}, "caminos": [{**x, "origenes": [uno(o) for o in x["origenes"]]} for x in doc["caminos"]]}


def con_partes(doc: dict, carpeta: Path) -> dict:
    for ruta in sorted(carpeta.glob("*.json")):
        doc = une(doc, json.loads(ruta.read_text(encoding="utf-8")), ruta.name)
    doc = vigente(contrasta(_con_viaje(_con_lo_que_pesan(_con_cierres(doc)))))
    for parte in (arrastre, adaptacion, vuelta):
        doc = parte.al_dia(doc, _hoy(doc))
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
