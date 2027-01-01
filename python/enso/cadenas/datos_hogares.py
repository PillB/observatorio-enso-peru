"""Cómo le va a la gente: cuánta trabaja en el campo, la pesca y la minería, y cuánta vive donde la comida no da las calorías que necesita. De dos informes del INEI, de cada tres meses.

* **Se buscan en gob.pe,** no en la biblioteca del INEI: el de condiciones de vida salió allá el 24 de diciembre de 2026, y ocho días después la biblioteca seguía con el anterior.
* **El hambre se compara con el informe de hace un año,** los dos recién salidos, como hace el INEI. Con una cifra ya corregida, no: los cuatro trimestres de 2015 decían 32,4 % al salir, y el
  año corregido quedó en 23,9 %.
* **Las dos cifras son de encuestas.** Solo se dice que hay más o menos gente si el cambio pasa de su error. Si no, van las dos cifras.
* **Junto al hambre va cuánto subía la comida en esos meses y cuánto sube ahora.** La encuesta sale tres meses tarde: la de setiembre de 2026 es de antes del salto de los precios, y «casi las
  mismas», sin eso, se lee como si el salto no hubiera hecho daño.
* **El trabajo va en doce meses:** la cosecha mueve de un trimestre a otro más gente que un mal año. El renglón junta tres actividades porque el INEI no las publica por separado. La pesca es
  una de cada cuarenta personas.
* **Si cambia una palabra de la frase, o el orden de una columna, se detiene:** los cinco grupos de trabajo tienen que sumar el total, y el renglón tiene que decir lo mismo en las dos tablas.
"""

from __future__ import annotations

import html
import re
from datetime import date
from statistics import fmean
from typing import Callable, Iterable, NamedTuple, Optional

from ..feeds import MONTHS_ES
from .datos_ultimos import NOMBRES, UNIDAD, cuanto, mas
from .refresco import FuenteCambio

SITIO = "https://www.gob.pe"


class Lista(NamedTuple):
    pagina: str
    #: Cuántos meses después del último medido sale el informe.
    tarda: int


class Informe(NamedTuple):
    url: str
    dia: date
    #: El último de los tres meses que mide.
    mes: date


TRABAJO = Lista(f"{SITIO}/institucion/inei/colecciones/6107-empleo-a-nivel-nacional-y-ciudades", 2)
VIDA = Lista(f"{SITIO}/institucion/inei/colecciones/6059-condiciones-de-vida", 3)
#: Cuántas personas de cada cien, y cuánto por ciento, puede moverse cada cifra solo por el error de la encuesta: el intervalo que publica el INEI, por la raíz de dos, que son dos años.
#: El hambre: 1,8 puntos en cada trimestre de 2016. El trabajo: 3 966,0 a 4 267,7 miles en 2024.
ERROR_VIDA, ERROR_TRABAJO = 2.6, 5.2
#: Lee el informe que se le pide, hoja por hoja.
Trae = Callable[[Informe], Iterable[str]]
#: Cuánto subía la comida de la casa en Lima ese mes, contra un año antes, en por ciento. Sin mes, el último que salió.
Sube = Callable[[Optional[date]], tuple[date, float]]


# --- La lista -----------------------------------------------------------------------------------------------------------------

_TARJETA = re.compile(r'>\s*(\d{1,2}) de ([a-z]+) de (20\d\d)\s*</div>\s*<a[^>]*\shref="(/institucion/inei/informes-publicaciones/[^"]+)"[^>]*>(.*?)</a>', re.S)
ORDEN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "primer": 1, "segundo": 2, "tercer": 3, "cuarto": 4}
#: Otras veces el título nombra los tres meses: «Enero - Febrero - Marzo 2025», «Oct - Nov - Dic 2022».
TERMINA = {"mar": 1, "jun": 2, "set": 3, "sep": 3, "dic": 4}
_TERMINA = rf"({'|'.join(TERMINA)})[a-z]*"
_TITULO = re.compile(rf"\b(?:({'|'.join(ORDEN)}) trimestre|{_TERMINA})(?: del?)?(?: año)? (20\d\d)\b", re.I)


def _fin(trimestre: int, ano: int) -> date:
    return date(ano, 3 * trimestre, 1)


def _de_cual(titulo: str) -> Optional[date]:
    m = _TITULO.search(titulo)
    return m and _fin(ORDEN[m[1].lower()] if m[1] else TERMINA[m[2].lower()], int(m[3]))


def informes(pagina: str, de: Lista) -> dict[date, Informe]:
    """Los de la primera página de la lista, por el último mes que miden. El más nuevo tiene que decir de cuándo es: si no, la página se quedaría con el anterior sin que nadie lo note."""
    hay = [(date(int(ano), MONTHS_ES[mes], int(dia)), SITIO + url, " ".join(html.unescape(titulo).split())) for dia, mes, ano, url, titulo in _TARJETA.findall(pagina)]
    if not hay:
        raise FuenteCambio(f"gob.pe ya no trae la lista de informes: {de.pagina}")
    if not _de_cual(ultimo := max(hay)[2]):
        raise FuenteCambio(f"el INEI ya no dice en el título de qué trimestre es su último informe: «{ultimo}»")
    return {mes: Informe(url, dia, mes) for dia, url, titulo in sorted(hay) if (mes := _de_cual(titulo))}


def vence(mes: date, de: Lista) -> date:
    """El último día del mes en que tenía que salir el que sigue, tres meses después."""
    return mas(mes, de.tarda + 4) - date.resolution


def documento(pagina: str) -> str:
    """El PDF del informe, de la página que lo presenta."""
    hallados = re.findall(r'https://cdn\.www\.gob\.pe/uploads/document/file/[^"\s]+?\.pdf', pagina)
    if not hallados:
        raise FuenteCambio("la página del informe del INEI en gob.pe ya no trae el PDF")
    return hallados[0]


# --- El hambre ----------------------------------------------------------------------------------------------------------------

_DEFICIT = re.compile(r"En el (primer|segundo|tercer|cuarto) trimestre del? (20\d\d), el (\d\d?,\d) ?% de la población del país,? presentó déficit calórico")
CAMBIA = "el informe de condiciones de vida del INEI ya no dice cuánta gente tiene déficit calórico"


def deficit(hojas: Iterable[str], mes: date) -> float:
    """De cada cien personas, cuántas."""
    for hoja in hojas:
        if m := _DEFICIT.search(" ".join(hoja.split())):
            if (dice := _fin(ORDEN[m[1]], int(m[2]))) != mes:
                raise FuenteCambio(f"el informe de condiciones de vida es de {dice:%Y-%m} y se esperaba {mes:%Y-%m}")
            return float(m[3].replace(",", "."))
    raise FuenteCambio(f"{CAMBIA} en {mes:%Y-%m}")


def _entero(x: float) -> str:
    """Sin decimales, y la mitad hacia arriba: ``round`` haría 38 de 38,5."""
    return str(int(x + 0.5))


def _los_tres(fin: date) -> str:
    return f"{NOMBRES[fin.month - 2]} a {NOMBRES[fin.month]}"


def _la_comida(sube: Sube, mes: date) -> str:
    """Solo si subía entonces y sube ahora: la frase es para quien vea los precios de hoy junto a una encuesta de hace meses."""
    (_, entonces), (ultimo, ahora) = sube(mes), sube(None)
    if min(entonces, ahora) < 0.5:
        return ""
    return f" En Lima, la comida subía {_entero(entonces)} % al año en {NOMBRES[mes.month]} y {_entero(ahora)} % en {NOMBRES[ultimo.month]}."


def vida(trae: Trae, hay: dict[date, Informe], sube: Sube) -> dict:
    este = hay[max(hay)]
    if (antes := mas(este.mes, -12)) not in hay:
        raise FuenteCambio(f"gob.pe no trae el informe de condiciones de vida de {antes:%Y-%m}, para comparar")
    ahora, entonces = (deficit(trae(x), x.mes) for x in (este, hay[antes]))
    compara = "casi las mismas" if abs(round(ahora - entonces, 1)) <= ERROR_VIDA else _entero(entonces)
    dice = (f"De {_los_tres(este.mes)} de {este.mes.year}, {_entero(ahora)} de cada 100 personas vivían en casas donde la comida no da las calorías que necesitan. "
            f"Un año antes, {compara}.{_la_comida(sube, este.mes)} Lo de {_los_tres(mas(este.mes, 3))} sale en {NOMBRES[mas(este.mes, 3 + VIDA.tarda).month]}.")
    return _parte("pobreza", ahora, "% de la gente", "Gente que vive donde la comida no da las calorías que necesita", dice, este, VIDA, unAnoAntes=entonces)


# --- El trabajo ---------------------------------------------------------------------------------------------------------------

TABLA, RENGLON = "POBLACIÓNOCUPADAPORRAMADEACTIVIDAD,SEGÚNTRIMESTRE", r"Agricultura/ ?Pesca/ ?Minería"
_MILES = r"\d{1,2} \d{3},\d"
_ANO, _CIFRA = re.compile(r"20\d\d(?: P/)?"), re.compile(rf"{_MILES}|\d{{1,3}},\d")
_FILA = re.compile(rf"\w+-\w+-{_TERMINA} ((?:(?:{_CIFRA.pattern}) ?){{6}})", re.I)
#: Cuánto pueden faltar o sobrar los grupos al sumarlos, por redondeo, en miles de personas.
REDONDEO = 0.35


def _numero(x: str) -> float:
    return float(x.replace(" ", "").replace(",", "."))


def _filas(hoja: str) -> dict[date, float]:
    """Cada trimestre de la tabla y la gente del campo, la pesca y la minería, en miles."""
    sale, ano = {}, 0
    for x in map(str.strip, hoja.splitlines()):
        if _ANO.fullmatch(x):
            ano = int(x[:4])
        elif m := _FILA.fullmatch(x):
            total, campo, *otros = map(_numero, _CIFRA.findall(m[2]))
            if abs(total - campo - sum(otros)) > REDONDEO:
                raise FuenteCambio(f"en la tabla de trabajo del INEI, los grupos no suman el total: {x}")
            sale[_fin(TERMINA[m[1].lower()], ano)] = campo
    return sale


def _en_miles(x: float) -> str:
    return f"{x:,.1f}".replace(",", " ").replace(".", ",")


def ocupados(hojas: Iterable[str], mes: date) -> dict[date, float]:
    leidas = [*hojas]
    for hoja in leidas:
        if TABLA in "".join(hoja.split()).upper() and (sale := _filas(hoja)):
            break
    else:
        raise FuenteCambio("el informe de trabajo del INEI ya no trae la tabla de cada trimestre por actividad")
    if falta := [f"{m:%Y-%m}" for i in range(8) if (m := mas(mes, -3 * i)) not in sale]:
        raise FuenteCambio(f"a la tabla de trabajo del INEI le falta {', '.join(falta)}")
    renglon = rf"{RENGLON} {_en_miles(sale[mas(mes, -12)])} {_en_miles(sale[mes])} "
    if not any(re.search(renglon, x) for x in leidas):
        raise FuenteCambio("la tabla del trimestre y la de todos los trimestres, del mismo informe de trabajo del INEI, no dicen lo mismo del campo, la pesca y la minería")
    return sale


def _millones(miles: float) -> str:
    return f"{miles / 1000:.1f}".replace(".", ",")


def _contra(valor: float, ahora: str, antes: str) -> str:
    """«Más» o «menos» solo si pasa del error de la encuesta."""
    if abs(round(valor, 1)) > ERROR_TRABAJO:
        return f", {cuanto(valor)} en los doce anteriores."
    return ", casi las mismas que en los doce anteriores." if ahora == antes else f"; en los doce anteriores, {antes} millones."


def trabajo(trae: Trae, hay: dict[date, Informe]) -> dict:
    este = hay[max(hay)]
    miles = ocupados(trae(este), este.mes)
    ahora, antes = (fmean(miles[mas(este.mes, -3 * i)] for i in range(k, k + 4)) for k in (0, 4))
    valor = 100 * (ahora / antes - 1)
    dice = (f"En los doce meses hasta {NOMBRES[este.mes.month]} de {este.mes.year} trabajaban en el campo, la pesca y la minería {_millones(ahora)} millones de personas"
            + _contra(valor, _millones(ahora), _millones(antes)))
    return _parte("empleo", valor, UNIDAD, "Gente que trabaja en el campo, la pesca y la minería", dice, este, TRABAJO)


def _parte(k: str, valor: float, unidad: str, que: str, dice: str, x: Informe, de: Lista, **mas_cosas: float) -> dict:
    return {"ultimos": [{"caja": k, "valor": round(valor, 1), **mas_cosas, "unidad": unidad, "mes": f"{x.mes:%Y-%m}", "que": que, "dice": dice, "quien": "INEI", "url": x.url,
                         "vence": vence(x.mes, de).isoformat()}]}
