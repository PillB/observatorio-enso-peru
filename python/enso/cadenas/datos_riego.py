"""El canal que trae agua de Poechos a Piura, al lado del limón: cuánto lleva, cuánto lleva otros años en estas semanas y desde qué día casi nada. La lista ``riego`` del documento.

Es un hecho: no habla del precio, que en los cortes largos de 2016 a 2026 se movió con ellos una vez de cuatro (``datos.md``).

* **Dónde se mira:** en el kilómetro 29,9. Cuando lo cierran, la salida de la represa viene en blanco y ahí no (``datos_agua.CANALES``).
* **Cuándo sale:** si lleva más de ``SEMANA`` días seguidos con menos de ``BAJO``, en una época en que suele llevar más. La limpieza de casi todos los años dura seis.
* **Si el informe viene sin ese canal,** ese día queda en blanco, que no es un cero, y vale el último medido con su fecha. A los ``VENCE`` días caduca: sale de la pantalla, y el
  renglón de la fuente dice desde cuándo no viene.
* **Con la lluvia al lado, siempre:** sola, la cifra del canal se lee «al limón le falta agua», y en diciembre de 2026 cayeron 390 mm en Cieneguillo. Sin la lluvia no sale.
* **De quién riega:** los limoneros de Cieneguillo, en Sullana (Correo, 3 de noviembre de 2024). San Lorenzo tiene 10 696 de las 18 353 hectáreas de limón de Piura y su propia
  represa (Dirección Regional de Agricultura, abril de 2024).
* **Por qué se cortó** solo se dice si está firmado para ese corte, con sus fuentes, y se va con él (``CORTES``). Del de diciembre de 2026 nadie discute qué tapa la toma; sí quién llevó
  el barro hasta ahí: unos dicen que las lluvias, y otros, que la represa soltó 68 hm³ en un día, lo que se ve en los informes del 6 y del 7. Por eso no se dice.

La historia hasta el 29 de diciembre de 2026 viene con el código. La ronda pide los informes que faltan y la sigue en la rama.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from typing import Callable, Iterator, NamedTuple, Optional

from ..tablero.ext_base import FuenteCaida
from ..tablero.ext_defensoria import MESES
from ..tablero.ext_pechp import PAGINA
from . import datos_agua, limon_lluvia
from .documento import lunes
from .refresco import Clave, Dato, Filas, FuenteCambio
from .refresco import lee as lee_filas

ARCHIVO = "pechp-riego"
SERIE, LUGAR = "riego.derivacion-km29", "20"
#: Quien repitió la cuenta aparte y leyó las frases, para cualquier corte. Si cambia una cifra de abajo o una frase, vuelve a ``None`` hasta que las firme otra vez.
FIRMA: Optional[str] = "Validación, 1 de enero de 2027: la cuenta repetida con otro programa y las dos frases, para cualquier corte"


class Firmado(NamedTuple):
    """Un corte que alguien miró. ``que``: la causa que nadie discute, con las fuentes que la dicen."""
    firma: Optional[str]
    que: str
    fuentes: tuple[dict, ...]


#: Por el primer día del corte.
CORTES = {date(2026, 12, 8): Firmado("Validación, 1 de enero de 2027: la cuenta repetida con otro programa y qué tapó la toma", "barro y palizada taparon la toma", (
    {"institucion": "Correo", "fecha": "2026-12-12", "url": "https://diariocorreo.pe/edicion/piura/no-hay-agua-para-la-poblacion-declaran-en-emergencia-el-sistema-chira-piura-por-obstruccion-de-captacion-en-poechos-noticia/"},
    {"institucion": "Andina", "fecha": "2026-12-24", "url": "https://andina.pe/agencia/noticia-ministerio-defensa-incorpora-dos-equipos-succion-y-buzos-para-descolmatar-poechos-1104986.aspx"}))}
#: m³/s. Por debajo está cerrado o casi: los 30 cortes de 2016 a 2026 llevaron de 0,5 a 2,5 en su día del medio.
BAJO = 5
#: Más días seguidos que estos. De los 30 cortes, 21 duraron seis o menos.
SEMANA = 7
#: Hasta cuántos días puede haber entre dos medidos sin que se corte la cuenta.
HUECO = 4
#: Días desde lo último medido. El informe habla del día anterior y sale uno después; en un feriado, dos.
VENCE = 5
#: Lo usual: los mismos días, ``LADO`` antes y ``LADO`` después, de cada uno de los ``ANOS`` anteriores. Un año con menos de la mitad de esos días no cuenta.
ANOS, LADO, MITAD, CON_ANOS = 10, 15, 16, 8
#: Los días que se dibujan antes del corte.
ANTES = 30
#: Cuántos días atrás se vuelve a pedir un informe que no estaba: a veces lo suben después.
INSISTE = 10
UN_DIA = timedelta(days=1)
FUENTE = {"institucion": "Proyecto Especial Chira Piura", "url": PAGINA}
NASA = {"institucion": "NASA, satélite IMERG", "url": "https://gpm.nasa.gov/data/imerg"}
#: Con menos milímetros que estos en todas esas semanas, «casi no llovió».
CASI_NADA = 10
PorDia = dict[date, float]
#: El informe de un día, o ``None`` si no está.
Trae = Callable[[date], Optional[bytes]]


# --- Los informes ---------------------------------------------------------------------------------------------------------------

def el_ultimo(trae: Trae, hoy: date) -> tuple[date, bytes]:
    """El último informe publicado."""
    for dia in (hoy - UN_DIA * n for n in range(VENCE + 1)):
        if (cuerpo := trae(dia)) is not None:
            return dia, cuerpo
    raise FuenteCaida("el PECHP no publicó su informe", f"ninguno del {hoy - UN_DIA * VENCE} al {hoy}")


def _medidos(filas: Filas) -> PorDia:
    return {date.fromisoformat(k.fecha): d.valor for k, d in filas.items() if k.serie == SERIE}


def faltan(medidos: PorDia, ultimo: date) -> list[date]:
    """Los informes que hay que pedir antes del último: el de un día habla del día anterior."""
    desde = min(max(medidos) + UN_DIA, ultimo - UN_DIA * INSISTE)
    return [dia + UN_DIA for dia in (desde + UN_DIA * n for n in range((ultimo - desde).days - 1)) if dia not in medidos]


def _del_canal(cuerpo: bytes, dia: date) -> PorDia:
    """De qué día habla y cuánto dice; vacío si ese día no trae el canal."""
    _, dice = datos_agua.informe(cuerpo, dia)
    return dict([dice[SERIE]]) if SERIE in dice else {}


def _si_se_lee(cuerpo: bytes, dia: date, avisa: Callable[[str], None]) -> PorDia:
    """Un informe viejo que no se puede leer no se lleva a los demás: se dice cuál y por qué."""
    try:
        return _del_canal(cuerpo, dia)
    except FuenteCaida as e:
        avisa(f"PECHP, informe del {dia}: {e}. {e.tecnico}")
        return {}


def lee(trae: Trae, antes: Filas, hoy: date, avisa: Callable[[str], None] = print) -> Filas:
    """``antes`` con los días nuevos. El último informe tiene que poder leerse; de él se vuelve a tomar la cifra, por si la corrigieron, y conserva el día en que se supo."""
    ultimo, cuerpo = el_ultimo(trae, hoy)
    leidos = [_del_canal(cuerpo, ultimo), *(_si_se_lee(c, dia, avisa) for dia in faltan(_medidos(antes), ultimo) if (c := trae(dia)) is not None)]
    nuevas = {Clave(SERIE, LUGAR, de.isoformat()): v for dice in leidos for de, v in dice.items()}
    filas = antes | {k: Dato(v, antes[k].publicado if k in antes else hoy.isoformat()) for k, v in nuevas.items()}
    if ultimo - (visto := max(_medidos(filas))) > VENCE * UN_DIA:
        raise FuenteCambio(f"los informes del PECHP llegan hasta el {ultimo} y no traen el canal desde el {visto}")
    return filas


# --- La cuenta ------------------------------------------------------------------------------------------------------------------

def _hace(dia: date, anos: int) -> date:
    """El mismo día, tantos años antes. El 29 de febrero, el 28."""
    return date(dia.year - anos, dia.month, 28 if (dia.month, dia.day) == (2, 29) else dia.day)


def usual(medidos: PorDia, dia: date) -> Optional[dict]:
    """Entre cuánto y cuánto llevó en estas semanas, sin el año que menos y el que más. ``None`` si no hay años con qué decirlo."""
    centros = (_hace(dia, k) for k in range(1, ANOS + 1))
    de_cada = ([medidos[d] for n in range(-LADO, LADO + 1) if (d := c + UN_DIA * n) in medidos] for c in centros)
    de_los_anos = sorted(median(suyos) for suyos in de_cada if len(suyos) >= MITAD)
    return {"desde": round(de_los_anos[1], 1), "hasta": round(de_los_anos[-2], 1), "anos": len(de_los_anos), "dentro": len(de_los_anos) - 2} if len(de_los_anos) >= CON_ANOS else None


def _hacia_atras(medidos: PorDia) -> Iterator[date]:
    """Los días medidos, del último al primero, hasta donde se pierde la cuenta."""
    orden = sorted(medidos, reverse=True)
    for dia, anterior in zip(orden, [*orden[1:], date.min]):
        yield dia
        if (dia - anterior).days > HUECO:
            return


def bajo_desde(medidos: PorDia) -> Optional[date]:
    """El primer día del corte que sigue, o ``None`` si el último día medido no lo está."""
    desde = None
    for dia in _hacia_atras(medidos):
        if medidos[dia] >= BAJO:
            break
        desde = dia
    return desde


# --- La parte -------------------------------------------------------------------------------------------------------------------

def _dia(d: date) -> str:
    return f"{d.day} de {MESES[d.month - 1]}"


def _del_mes(d: date, otro: date) -> str:
    """Sin repetir el mes si es el de al lado."""
    return str(d.day) if (d.year, d.month) == (otro.year, otro.month) else _dia(d)


def _lleva(valor: float, dia: date, desde: date, u: dict, que: str) -> str:
    cuanto = f"{min(valor, BAJO - 0.1):.1f}".replace(".", ",")
    return (f"El canal que trae agua de Poechos a Piura llevó {cuanto} m³/s el {_dia(dia)}, y menos de {BAJO} desde el {_del_mes(desde, dia)}{que and f': {que}'}. "
            f"En estas semanas, en {u['dentro']} de los {u['anos']} años anteriores, llevó de {u['desde']:.0f} a {u['hasta']:.0f}.")


def _riega(x: dict) -> str:
    desde, hasta = (date.fromisoformat(x[k]) for k in ("desde", "hasta"))
    llovio = f"llovieron cerca de {round(x['mm'], -1):.0f} mm" if x["mm"] >= CASI_NADA else "casi no llovió"
    return (f"De él riegan los limoneros de Cieneguillo, en Sullana, donde del {_del_mes(desde, hasta)} al {_dia(hasta)} {llovio}. "
            "San Lorenzo, el valle de Piura con más limón, riega de otra represa.")


def _llovio(carpeta: Path, desde: date, corte: date) -> dict:
    """Lo que cayó en los campos de limón de Sullana, en semanas enteras: desde la del primer día del corte hasta la última que ya se sabe."""
    x = limon_lluvia._lluvia(carpeta, json.loads(limon_lluvia.FIJO.read_text(encoding="utf-8")), corte)
    semanas = [lunes(desde) + 7 * n * UN_DIA for n in range((x.ultima - lunes(desde)).days // 7 + 1)]
    if not semanas or (faltan := [d for d in semanas if d not in x.mm]):
        raise ValueError(f"el canal lleva poca agua desde el {desde} y falta la lluvia de la semana del {faltan[0] if semanas else lunes(desde)}: sin ella no sale")
    return {"desde": semanas[0].isoformat(), "hasta": (semanas[-1] + 6 * UN_DIA).isoformat(), "mm": round(sum(x.mm[d] for d in semanas), 1), "fuente": NASA}


def _serie(medidos: PorDia, desde: date, hasta: date) -> list[list]:
    """Un día por fila. El que no se midió, sin cifra."""
    return [[d.isoformat(), medidos.get(d)] for d in (desde + UN_DIA * n for n in range((hasta - desde).days + 1))]


def _usuales(medidos: PorDia, desde: date, hasta: date) -> list[list]:
    """Lo usual de cada semana que se dibuja, de la última hacia atrás: de enero a febrero se triplica, y una sola banda mentiría."""
    semanas = [hasta - 7 * n * UN_DIA for n in range((hasta - desde).days // 7 + 1)]
    return [[d.isoformat(), u["desde"], u["hasta"]] for d in reversed(semanas) if (u := usual(medidos, d))]


class Corte(NamedTuple):
    """El que sigue hoy: hasta dónde se midió, desde cuándo y cuánto suele llevar en estas semanas."""
    dia: date
    desde: date
    dias: int
    normal: dict


def corte(medidos: PorDia, hoy: date) -> Optional[Corte]:
    """``None`` si no es para contarlo: lleva agua, es una limpieza, suele ser así en estas semanas o lo último medido ya es viejo."""
    dia, desde = max(medidos), bajo_desde(medidos)
    if desde is None or (dias := (dia - desde).days + 1) <= SEMANA or hoy - dia > VENCE * UN_DIA:
        return None
    return Corte(dia, desde, dias, u) if (u := usual(medidos, dia)) and u["desde"] > BAJO else None


def _a_la_pantalla(medidos: PorDia, c: Corte, lluvia: dict, firma: str) -> dict:
    suyo, dibuja = CORTES.get(c.desde), c.desde - ANTES * UN_DIA
    return {"id": "poechos-piura", "alimento": "limon", "evidencia": "cuenta", "firma": firma, "unidad": "m³/s", "hoy": {"valor": round(medidos[c.dia], 2), "fecha": c.dia.isoformat()},
            "bajo": {"de": BAJO, "desde": c.desde.isoformat(), "dias": c.dias}, "normal": c.normal, "usuales": _usuales(medidos, dibuja, c.dia), "serie": _serie(medidos, dibuja, c.dia),
            "vence": (c.dia + VENCE * UN_DIA).isoformat(), "lluvia": lluvia, "causa": {"que": suyo.que, "fuentes": [*suyo.fuentes]} if suyo else None, "fuente": FUENTE,
            "frases": {"lleva": _lleva(medidos[c.dia], c.dia, c.desde, c.normal, suyo.que if suyo else ""), "riega": _riega(lluvia)}}


def quien_firma(desde: date, firma: Optional[str]) -> Optional[str]:
    return (CORTES[desde].firma if desde in CORTES else None) or firma


def arma(carpeta: Path, hoy: date, firma: Optional[str] = FIRMA) -> dict:
    """La parte del documento. Casi siempre vacía, y eso borra la del corte anterior. Un corte que nadie firmó no sale, y se dice."""
    medidos = _medidos(lee_filas(carpeta / f"{ARCHIVO}.csv.gz"))
    if (c := corte(medidos, hoy)) is None:
        return {"riego": []}
    if (suya := quien_firma(c.desde, firma)) is None:
        raise ValueError(f"el canal lleva menos de {BAJO} m³/s desde el {c.desde} y nadie firmó sus frases: no sale")
    return {"riego": [_a_la_pantalla(medidos, c, _llovio(carpeta, c.desde, hoy - UN_DIA), suya)]}


def hasta_cuando(carpeta: Path) -> str:
    return max(_medidos(lee_filas(carpeta / f"{ARCHIVO}.csv.gz"))).isoformat()
