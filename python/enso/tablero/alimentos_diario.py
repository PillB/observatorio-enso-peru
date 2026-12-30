"""Lo que dicen los boletines diarios de precios de alimentos, en una sola forma: qué, dónde, a qué nivel, cuánto y de qué día.

Aquí solo se lee texto; bajar cada PDF es de ``ext_midagri.ultimo`` y ``ext_coen.texto``. Qué da cada boletín, a qué ritmo y sus trampas:
``docs/tablero/alimentos-diario.md``.

* **Nunca se mezclan niveles ni mercados.** Cada dato lleva el suyo, y mayorista y minorista no se promedian.
* **Un hueco no es un cero.** Sin precio o sin toneladas, el campo va vacío.
* **Si el cuadro cambia, falla y dice qué falta.** Una fila que desaparece, otra unidad de venta o un precio fuera de lo posible
  detienen la lectura de ese boletín, para que quien llama siga con el último bueno y su fecha.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import NamedTuple, Optional

from . import ext_midagri
from .ext_base import FuenteCaida

MAYORISTA, MINORISTA = "mayorista", "minorista"
#: S/ por kilo, litro o lata: fuera de aquí se leyó otra columna.
CREIBLE = (0.1, 90)
_N = r"(\d[\d,]*(?:\.\d+)?|:)"
_P = r"(\d+\.\d\d|:)"


class Dato(NamedTuple):
    alimento: str
    variedad: str
    nivel: str
    mercado: str
    unidad: str
    dia: date
    precio: Optional[float]
    toneladas: Optional[float]


class Fila(NamedTuple):
    """Una fila de los cuadros de ingreso y precios: toneladas de hoy y precio de hoy por kilo."""

    toneladas: Optional[float]
    precio: Optional[float]


def _numero(s: str) -> Optional[float]:
    """«:», «-» y, en PRODUCE, «0.0» quieren decir que no hubo dato."""
    return None if s in (":", "-", "0.0") else float(s.replace(",", ""))


def _creible(que: str, soles: Optional[float]) -> Optional[float]:
    if soles is not None and not CREIBLE[0] < soles < CREIBLE[1]:
        raise FuenteCaida("un precio salió fuera de lo posible", f"{que}: S/ {soles}")
    return None if soles is None else round(soles, 2)


def con_fecha(t: str, dia: date) -> str:
    """El mismo texto, si lleva la fecha con que se publicó. Un PDF repetido bajo otro nombre no pasa."""
    if not re.search(rf"\b0?{dia.day} de {ext_midagri.mes(dia)} del? {dia.year}", " ".join(t.split()), re.I):
        raise FuenteCaida(f"el boletín no lleva la fecha de su nombre ({dia.isoformat()})")
    return t


def _pide(filas: dict, nombres, cuadro: str) -> None:
    if faltan := sorted(set(nombres) - set(filas)):
        raise FuenteCaida(f"{cuadro} cambió de forma", f"sin fila: {', '.join(faltan)}")


# --- Gran Mercado Mayorista de Lima y Mercado Mayorista de Frutas ----------------------------------------------------------

#: producto, toneladas de ayer, de hoy, promedio de 7 días y de 4 semanas; unidad, kilos; precio de ayer, de hoy y promedio de 7 días.
_FILA = re.compile(rf"^\s*(\S.*?)\s{{2,}}{_N}\s+{_N}\s+{_N}\s+{_N}\s+[A-Z][A-Za-z ]*?\s+(\d+\.\d\d)\s+{_P}\s+{_P}\s+{_P}\s*$", re.M)
GMML, MMF2 = "Gran Mercado Mayorista de Lima", "Mercado Mayorista de Frutas N° 2 de Lima"
#: alimento → (fila del precio, filas cuyas toneladas se suman).
DEL_GMML = {"Papa": ("Papa Blanca", r"Papa "), "Zanahoria": ("Zanahoria", r"Zanahoria$"),
            "Cebolla": ("Cebolla Cabeza Roja", r"Cebolla Cabeza (?:Roja|Blanca)$"), "Zapallo": ("Zapallo Macre", r"Zapallo Macre$"),
            "Camote": ("Camote Amarillo", r"Camote "), "Ajo": ("Ajo Criollo O Napuri", r"Ajo "), "Tomate": ("Tomate", r"Tomate$"),
            "Limón": ("Limon Sutil Bolsa", r"Limon Sutil"), "Yuca": ("Yuca Amarilla", r"Yuca"),
            "Choclo": ("Choclo (Tipo Cusco)", r"Choclo"), "Arveja verde": ("Arveja Verde Blanca Serrana", r"Arveja")}
DEL_MMF2 = {"Plátano": ("Platano Bellaco", r"Platano")}


def cuadro(t: str) -> dict[str, Fila]:
    """Todas las filas de un cuadro. El precio va por bolsa, cajón, ciento o kilo: se divide por los kilos que da la misma fila."""
    return {m[1]: Fila(_numero(m[3]), None if m[8] == ":" else _creible(m[1], float(m[8]) / float(m[6]))) for m in _FILA.finditer(t.replace("\f", ""))}


def _suma(filas: dict[str, Fila], cuales: str) -> Optional[float]:
    hay = [f.toneladas for n, f in filas.items() if re.match(cuales, n) and f.toneladas is not None]
    return sum(hay) if hay else None


def mercado(t: str, dia: date, alimentos: dict[str, tuple[str, str]], donde: str) -> list[Dato]:
    filas = cuadro(con_fecha(t, dia))
    _pide(filas, (fila for fila, _ in alimentos.values()), f"el cuadro del {donde}")
    return [Dato(a, fila, MAYORISTA, donde, "kg", dia, filas[fila].precio, _suma(filas, suma)) for a, (fila, suma) in alimentos.items()]


# --- Mercado de Productores de Santa Anita ---------------------------------------------------------------------------------

SANTA_ANITA = "Mercado de Productores de Santa Anita, Lima"


class Envase(NamedTuple):
    """Cómo se vende: la unidad que debe decir la fila, cuántos kilos, litros o latas trae y cómo se nombra el precio."""

    fila: str
    dice: str
    trae: float
    unidad: str


#: Los huevos dicen «Bandeja 14 kilos» y el precio ya va por kilo: el boletín de huevo trae la misma cifra en «S/ x kg».
ENVASES = {"Arroz": Envase("Superior", "Saco de 49 kg", 49, "kg"), "Azúcar": Envase("Cartavio (rubia)", "Bolsa de 50 kg", 50, "kg"),
           "Fideos": Envase("Molitalia en bolsa (paquetes)", "10 pqtes. de 1kg", 10, "kg"),
           "Aceite": Envase("Alsol (veg.)", "Lata de 18 L", 18, "litro"),
           "Leche": Envase("Gloria evaporada (Etiqueta azul)", "Caja de 48 tarros", 48, "lata"),
           "Huevos": Envase("Huevos rosados", "Bandeja 14 kilos", 1, "kg"), "Frijol seco": Envase("Frijol Canario", "1 kilo", 1, "kg"),
           "Lenteja": Envase("Lenteja", "1 kilo", 1, "kg")}
_ENVASADO = re.compile(r"^\s*(\S.*?)\s{2,}(\S.*?)\s{2,}(?:\d+\.\d\d|\.\.\.|S\.I\.)\s+(?:\d+\.\d\d|\.\.\.|S\.I\.)\s+(\d+\.\d\d|\.\.\.|S\.I\.)\s+-?[\d.]+%\s*$", re.M)


def productores(t: str, dia: date) -> list[Dato]:
    filas: dict[str, tuple[str, str]] = {}
    for m in _ENVASADO.finditer(con_fecha(t, dia)):
        filas.setdefault(m[1], (m[2], m[3]))  # el primer cuadro es el del día
    _pide(filas, (e.fila for e in ENVASES.values()), "el cuadro del Mercado de Productores")
    if otras := [f"{e.fila}: «{filas[e.fila][0]}»" for e in ENVASES.values() if filas[e.fila][0] != e.dice]:
        raise FuenteCaida("un producto se vende ahora en otra unidad", "; ".join(otras))
    precio = {a: float(p) / e.trae if (p := filas[e.fila][1])[0].isdigit() else None for a, e in ENVASES.items()}
    return [Dato(a, e.fila, MAYORISTA, SANTA_ANITA, e.unidad, dia, _creible(a, precio[a]), None) for a, e in ENVASES.items()]


# --- Aves y huevo ----------------------------------------------------------------------------------------------------------

_POLLO = {MAYORISTA: re.compile(r"Mayorista \(centros[^)]*\)\s+[\d.]+\s+[\d.]+\s+([\d.]+)"),
          MINORISTA: re.compile(r"Consumidor \(mercados minoristas\)\s+[\d.]+\s+[\d.]+\s+([\d.]+)")}
_VIVO = re.compile(r"S/\.?\s*\d+\.\d+\s+([\d,]+\.\d+)\s*t\b")
_HUEVO = re.compile(r"^\s+([a-z]{3}) (\d\d)\s+[\d,]+\s+[\d,]+\s+[\d,]+\s+[\d,]+\s+[\d,]+\s+([\d,]+)\s", re.M)
_MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "set", "oct", "nov", "dic")


def aves(t: str, dia: date) -> list[Dato]:
    halla = {n: rx.search(con_fecha(t, dia)) for n, rx in {**_POLLO, "toneladas": _VIVO}.items()}
    if faltan := [n for n, m in halla.items() if not m]:
        raise FuenteCaida("el boletín de aves cambió de forma", f"sin {', '.join(faltan)}")
    precio = {n: _creible("pollo", float(m[1])) for n, m in halla.items() if n != "toneladas"}
    return [Dato("Pollo", "vivo", MAYORISTA, "centros de distribución de Lima", "kg", dia, precio[MAYORISTA], _numero(halla["toneladas"][1])),
            Dato("Pollo", "eviscerado", MINORISTA, "mercados de Lima", "kg", dia, precio[MINORISTA], None)]


def _el_mas_cercano(mes: int, d: int, hasta: date) -> date:
    """El último día con ese mes y ese número que no pasa de ``hasta``: los cuadros no dicen el año."""
    visto = date(hasta.year, mes, d)
    return visto if visto <= hasta else date(hasta.year - 1, mes, d)


def toneladas_de_huevo(t: str, dia: date) -> dict[date, float]:
    """Día → toneladas. Los últimos días están incompletos y suben en los boletines siguientes: se guardan todos y vale el más nuevo."""
    dias = {_el_mas_cercano(_MESES.index(m[1]) + 1, int(m[2]), dia): _numero(m[3]) / 1000 for m in _HUEVO.finditer(con_fecha(t, dia))}
    if len(dias) < 5:
        raise FuenteCaida("el cuadro de oferta de huevo cambió de forma", f"{len(dias)} días")
    return dias


# --- Resumen diario: el mismo precio, ya por kilo, de los últimos ocho días ------------------------------------------------

_RESUMEN = re.compile(r"^\d+\s+(\S.*?)\s{2,}(GMML|MMF2)\s+\d+\.\d\d\s+\d+\.\d\d\s+-?[\d.]+%\s+((?:\d+\.\d\d\s+){8})-?[\d.]+%\s*$", re.M)
#: alimento → cómo empieza su fila en el resumen, que nombra distinto las mismas variedades.
EN_RESUMEN = {"Papa": "PAPA BLANCA", "Zanahoria": "ZANAHORIA", "Cebolla": "CEBOLLA CABEZA ROJA", "Zapallo": "ZAPALLO MACRE",
              "Camote": "CAMOTE AMARILLO", "Ajo": "AJO CRIOLLO", "Tomate": "TOMATE KATIA", "Limón": "LIMON SUTIL BOLSA", "Yuca": "YUCA AMARILLA",
              "Choclo": "CHOCLO TIPO CUSCO", "Arveja verde": "ARVEJA VERDE BLANCA", "Plátano": "PLATANO BELLACO"}


def resumen(t: str, dia: date) -> dict[str, dict[date, float]]:
    """Alimento → precio de cada uno de los últimos ocho días. **Los domingos y feriados repiten el precio anterior:** nadie lo tomó."""
    filas = [(m[1], [float(x) for x in m[3].split()]) for m in _RESUMEN.finditer(con_fecha(t, dia).replace("\f", ""))]
    halla = {a: next((p for n, p in filas if n.startswith(como)), None) for a, como in EN_RESUMEN.items()}
    _pide({a: p for a, p in halla.items() if p}, EN_RESUMEN, "el resumen diario")
    return {a: {dia - timedelta(days=7 - n): _creible(a, v) for n, v in enumerate(p)} for a, p in halla.items()}


# --- Pescado: PRODUCE ------------------------------------------------------------------------------------------------------

#: Cada reporte trae seis especies en Lima y Callao y seis en regiones: los 31 leídos, del 29 de octubre al 28 de diciembre de 2026.
ESPECIES = 6
LIMA_CALLAO, REGIONES = "terminales pesqueros de Lima y Callao", "mercados pesqueros de regiones"
_ESPECIE = re.compile(r"([A-ZÁÉÍÓÚ][a-záéíóúñ]+(?: [A-ZÁÉÍÓÚa-z][a-záéíóúñ]+)*)\s{2,}((?:(?:\d+\.\d+|-)\s+){3}(?:\d+\.\d+|-))(?=\s|$)")
_DIA = re.compile(r"\b(?:Lun|Mar|Mi[eé]|Jue|Vie|S[aá]b|Dom)-(\d\d)\b")


def _dia_de(numero: str, hasta: date) -> date:
    return next(d for n in range(31) if (d := hasta - timedelta(days=n)).day == int(numero))


def _fechas(lineas: list[str], dia: date) -> list[date]:
    """Los cuatro días de las columnas: dos de la semana anterior y dos de esta, en ese orden aunque vengan en renglones distintos."""
    vistos = sorted({_dia_de(m[1], dia) for x in lineas[:8] for m in _DIA.finditer(x)})
    if len(vistos) != 4 or vistos[-1] != dia:
        raise FuenteCaida("el cuadro de precios de PRODUCE cambió de forma", f"días {[d.isoformat() for d in vistos]}")
    return vistos


def _cuadro_de_especies(t: str) -> list[str]:
    """Los renglones del cuadro de precios. Va a la derecha de otro, el de toneladas por región: se corta antes de su primera columna."""
    lineas = t.split("\n")
    titulo = next((n for n, x in enumerate(lineas) if re.search(r"\bEspecies?\b", x)), None)
    if titulo is None:
        raise FuenteCaida("PRODUCE ya no trae el cuadro de precios por especie")
    nombres = [m.start() for x in lineas[titulo:] if (m := re.search(r"\b(?:Lima y Callao|Regiones|Pota)\b(?=\s*$|\s{3})", x[40:]))]
    if not nombres:
        raise FuenteCaida("el cuadro de precios de PRODUCE cambió de forma", "sin Lima y Callao ni Regiones")
    return [x[max(0, min(nombres) + 32):] for x in lineas[titulo - 2:]]


def _por_lugar(renglones: list[str]) -> dict[str, dict[str, list[Optional[float]]]]:
    """Lugar → especie → sus cuatro precios."""
    lugar, salen = None, {LIMA_CALLAO: {}, REGIONES: {}}
    for x in renglones:
        lugar = LIMA_CALLAO if "Lima y Callao" in x else REGIONES if re.search(r"\bRegiones\s*$", x) else lugar
        if lugar and (m := _ESPECIE.search(x)):
            salen[lugar][m[1]] = [_numero(p) for p in m[2].split()]
    return salen


def pescado(t: str, dia: date) -> list[Dato]:
    """Precio por especie de sus cuatro días. Solo trae las que más ingresaron: una que falta no bajó a cero."""
    renglones = _cuadro_de_especies(con_fecha(t, dia))
    dias, lugares = _fechas(renglones, dia), _por_lugar(renglones)
    if any(len(especies) != ESPECIES for especies in lugares.values()):
        cuantas = "; ".join(f"{lugar}: {len(especies)} de {ESPECIES} especies" for lugar, especies in lugares.items())
        raise FuenteCaida("el cuadro de precios de PRODUCE perdió filas o cambió de forma", cuantas)
    return [Dato("Pescado", especie, MAYORISTA, lugar, "kg", d, _creible(especie, p), None)
            for lugar, especies in lugares.items() for especie, precios in especies.items() for d, p in zip(dias, precios) if p is not None]
