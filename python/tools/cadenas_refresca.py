"""Una ronda de «Ruta de los alimentos»: pregunta a cada fuente si trae algo nuevo, lo junta, sella el pronóstico si es lunes y deja el documento de la pantalla.

    cd python && python -m tools.cadenas_refresca --rama /tmp/cadenas

La carpeta es la rama ``data-cadenas`` (``.github/workflows/cadenas-datos.yml``). Si está vacía lee ocho años, unos diez minutos. Las reglas están en
``enso/cadenas/ronda.py``; aquí solo está la red. Termina con 1 si no quedó un documento al día o si ninguna fuente respondió, y dice por qué cada una.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path
from types import ModuleType
from typing import Callable, Iterable, Optional, TypeVar

import httpx

from enso.cadenas import cultivos_cosecha, cultivos_diario, cultivos_piscot, datos_agua, datos_calido, datos_caminos, datos_duracion, datos_hogares, datos_hoy, datos_inei, datos_riego, datos_ultimos, firma_viva, inflacion, limon_lluvia, origenes, pronostico_sello, reemplazo, refresco, ronda
from enso.cadenas.refresco import Filas, FuenteCambio
from enso.fetch import ssl_context
from enso.nombre import UA
from enso.tablero import ext_pechp
from enso.tablero.alimentos_refresco import Falla, Fuente, _por_codigo, de_que, revisa_respuesta
from enso.tablero.ext_base import LIMA, FuenteCaida
from enso.tablero.ext_sitio import SITIO

from . import cadenas_agua, cadenas_datos, cadenas_hoy, cadenas_respaldo

FIJOS = Path(__file__).resolve().parents[1] / "enso" / "data" / "cadenas"
FIRMADAS = FIJOS / "partes"
#: Lo que hace falta de la historia para saber qué parte de lo usual viene por cada vía.
DE_CAMINOS = ("siea-ingreso", "siea-origen")
#: Quien calcula la temperatura y la lluvia de cada lugar, y de qué lugares.
DEL_CLIMA = (Path(cultivos_diario.__file__), FIJOS / cultivos_diario.RECETA)
#: Quien calcula las partes de vías, caminos y diésel.
CUENTAN = tuple(Path(m.__file__) for m in (origenes, datos_caminos, datos_hoy, cadenas_hoy))
#: Quien lee los informes del INEI y escribe su frase.
DEL_INEI = tuple(Path(m.__file__) for m in (datos_inei, datos_ultimos))
#: Quien lee los dos informes de cada tres meses sobre la gente.
DE_LA_GENTE = tuple(Path(m.__file__) for m in (datos_hogares, datos_inei, datos_ultimos))
#: Quien lee el informe del canal.
DEL_RIEGO = tuple(Path(m.__file__) for m in (ext_pechp, datos_agua, datos_riego))
T = TypeVar("T")


# --- Por qué falló ------------------------------------------------------------------------------------------------------------

def _causa(tecnico: str) -> str:
    """Una dirección que ya no existe la arregla el equipo; una fuente que no contesta, el tiempo. Un 200 que no trae lo que debe es otra forma."""
    codigo = re.search(r"HTTP (\d{3})", tecnico)
    return "caida" if not codigo else "forma" if codigo[1] == "200" else _por_codigo(int(codigo[1]))


def con_causa(hace: Callable[[], T]) -> Callable[[], T]:
    """Los lectores dicen ``FuenteCaida`` si la fuente calló y un error de valor si cambió. El estado dice, además, quién actúa."""
    def intenta() -> T:
        try:
            return hace()
        except FuenteCaida as e:
            raise Falla(_causa(e.tecnico), f"{e}. {e.tecnico}".strip(" .")[:300]) from e
        except subprocess.SubprocessError as e:
            raise Falla("caida", f"{type(e).__name__}: {e}"[:300]) from e
    return intenta


# --- Las fuentes con historia -------------------------------------------------------------------------------------------------

def _cuenta(archivos: Iterable[Path]) -> str:
    """La huella del programa que calcula algo de una fuente. Sin ella, si cambia una regla o entra un lugar, lo viejo queda hasta la próxima entrega, al lado de lo nuevo."""
    return hashlib.sha256(b"".join(x.read_bytes() for x in archivos)).hexdigest()[:8]


def _clima(cliente: httpx.Client, hoy: date, que: str, nombre: str, lee: Callable, hace_falta: bool) -> ronda.DeDias:
    """La NASA rehace semanas enteras de una vez: se acepta que vengan todas corregidas."""
    archivos = {cultivos_diario.archivo(s): lambda k: True for s in cultivos_diario._receta(FIJOS / cultivos_diario.RECETA)[que]}
    return ronda.DeDias(que, nombre, "una vez al día", con_causa(lambda: f"{cultivos_diario.marca(cliente, hoy, que)} {_cuenta(DEL_CLIMA)}"),
                        lambda desde, hasta: con_causa(lambda: lee(cliente, desde, hasta))(), archivos, reescritas=1.0, hace_falta=hace_falta, guarda=_cuenta([FIJOS / cultivos_diario.RECETA]))


def de_dias(cliente: httpx.Client, hoy: date) -> list[ronda.DeDias]:
    """La lluvia puede faltar: con ella se dice cuánto está hoy bajo agua, y nada más depende de eso. La temperatura no: trae el calor de los valles de Lima."""
    return [ronda.DeDias(ronda.SIEA_ID, "MIDAGRI, SIEA", "una vez al día", con_causa(lambda: cadenas_datos.marca(cliente)),
                         lambda desde, hasta: con_causa(lambda: cadenas_datos.lee_siea(cliente, desde, hasta))(), ronda.SIEA, guarda=ronda.que_guarda()),
            _clima(cliente, hoy, "temperatura", "NASA y aeropuertos, temperatura", cultivos_diario.lee_temperatura, True),
            _clima(cliente, hoy, "lluvia", "NASA, lluvia por satélite", cultivos_diario.lee_lluvia, False)]


def del_gran_mercado(cliente: httpx.Client) -> reemplazo.Reemplazo:
    """Los días que el SIEA todavía no da. La pregunta corta son dos páginas; los PDF se bajan solo si salió uno más."""
    return reemplazo.Reemplazo("siea-reemplazo", "MIDAGRI, reporte diario del Gran Mercado", "un reporte cada día hábil",
                               lambda desde, hoy: con_causa(lambda: cadenas_respaldo.marca_boletin(cliente, desde, hoy))(),
                               lambda desde, hoy: con_causa(lambda: cadenas_respaldo.lee_boletin(cliente, desde, hoy, _avisa))())


def _avisa(que: str) -> None:
    print(f"::warning::{que}", flush=True)


# --- Las otras ----------------------------------------------------------------------------------------------------------------

def _del_bcrp(cliente: httpx.Client, hoy: date, de: ModuleType) -> Filas:
    return de.filas(revisa_respuesta(cliente.get(f"{de.URL}{hoy.year}-12", headers={"User-Agent": UA})).json())


def _del_indice(cliente: httpx.Client, hoy: date) -> Filas:
    """Del BCRP; si no contesta o pide comprobar que no es un programa, del INEI, que es quien lo calcula (96 de 96 meses iguales). Si cambió de forma no se busca
    en otro lado: eso se mira."""
    try:
        return _del_bcrp(cliente, hoy, inflacion)
    except (Falla, httpx.HTTPError, json.JSONDecodeError) as e:  # lo último, una página con un 200: no es un índice que cambió de forma
        try:
            filas = cadenas_respaldo.lee_ipc(cliente)
        except (FuenteCaida, FuenteCambio, httpx.HTTPError) as otra:
            raise Falla(de_que(e).causa, f"{de_que(e).detalle}; y el INEI: {type(otra).__name__}: {otra}"[:300]) from e
        print(f"::warning::El BCRP no dio el índice de precios ({de_que(e).detalle}): va el del INEI.")
        return filas


def _mensual(ident: str, nombre: str, lee: Callable[[], Filas]) -> Fuente:
    """Cien líneas, o doscientas: la pregunta corta es la misma lectura, y la marca, su huella. También ve una corrección vieja."""
    leido: dict[str, Filas] = {}

    def marca() -> str:
        leido["filas"] = lee()
        return hashlib.sha256(repr(sorted(leido["filas"].items())).encode()).hexdigest()[:16]
    return Fuente(ident, nombre, "una vez al mes", marca, lambda: dict(leido), lambda d: max(k.fecha for k in d["filas"]), lambda d: len(d["filas"]))


def _papa(cliente: httpx.Client, rama: Path, hoy: date) -> Fuente:
    """La papa cosechada, una edición al mes. Lo que viene con el código llega hasta octubre de 2026; encima va lo que la ronda ya leyó."""
    def trae(url: str) -> bytes:
        return revisa_respuesta(cliente.get(url, headers={"User-Agent": UA})).content

    def lee() -> dict:
        antes = refresco.lee(FIJOS / f"{cultivos_cosecha.ARCHIVO}.csv.gz") | ronda.historia(rama, cultivos_cosecha.ARCHIVO)
        return {"filas": cultivos_cosecha.lee(trae, antes, hoy)}
    return Fuente(cultivos_cosecha.ARCHIVO, "MIDAGRI, papa cosechada por región", "una vez al mes", con_causa(lambda: cultivos_cosecha.marca(trae)), con_causa(lee),
                  lambda d: max(k.fecha for k in d["filas"]), lambda d: len(d["filas"]))


def _riego(cliente: httpx.Client, rama: Path, hoy: date) -> Fuente:
    """El canal de Poechos a Piura. La pregunta corta baja el último informe, de tres kilobytes, y quien lee lo vuelve a usar. No insiste: la ronda que sigue es en tres
    horas, y un servidor lento no puede gastar el tiempo de las demás fuentes."""
    trae = cache(lambda dia: cadenas_agua.un_informe(cliente, dia, esperas=(), limite=30))

    def marca() -> str:
        dia, cuerpo = datos_riego.el_ultimo(trae, hoy)
        return f"{dia} {hashlib.sha256(cuerpo).hexdigest()[:8]} {_cuenta(DEL_RIEGO)}"

    def lee() -> dict:
        antes = refresco.lee(FIJOS / f"{datos_riego.ARCHIVO}.csv.gz") | ronda.historia(rama, datos_riego.ARCHIVO)
        return {"filas": datos_riego.lee(trae, antes, hoy, _avisa)}
    return Fuente(datos_riego.ARCHIVO, "PECHP, canal de Poechos a Piura", "un informe al día", con_causa(marca), con_causa(lee), lambda d: max(k.fecha for k in d["filas"]), lambda d: len(d["filas"]))


def _duracion(cliente: httpx.Client, rama: Path, hoy: date) -> Fuente:
    """Cuánto puede durar El Niño, de lo que el sitio ya publica del ENFEN y de lo que se leyó aparte y vino con el código. La copia del sitio se escribe varias veces al día aunque el
    ENFEN no diga nada nuevo: la marca mira solo lo que se usa. Si lo más nuevo ya venció, es una falla: la página se queda sin esto y el estado dice por qué."""
    @cache
    def copia(ruta: str, de: str) -> dict:
        r = cliente.get(f"{SITIO}/{ruta}")
        if r.status_code != 200:
            raise FuenteCaida(f"no se pudo leer lo que el sitio publica del {de}", f"HTTP {r.status_code}")
        return r.json()

    def calido(termina: Optional[list[str]], avisa: Callable[[str], None]) -> Optional[dict]:
        """Sin el ICEN, la tabla del ENFEN sale igual."""
        try:
            return datos_calido.calido(datos_calido.serie(copia(datos_calido.COPIA, "IGP")), termina, datos_duracion.ANO, hoy)
        except (FuenteCaida, FuenteCambio, httpx.HTTPError) as e:
            avisa(f"sin los meses cálidos seguidos: {de_que(e).detalle}")
            return None

    def lee(avisa: Callable[[str], None] = _avisa) -> dict:
        partes = [carpeta / "duracion.json" for carpeta in (FIRMADAS, rama / "partes")]
        antes = [x for p in partes if p.exists() for x in json.loads(p.read_text(encoding="utf-8"))["duracion"]]
        return datos_duracion.arma(copia(datos_duracion.COPIA, "ENFEN"), antes, avisa, lambda termina: calido(termina, avisa))

    def marca() -> str:
        (x,) = lee(lambda _: None)["duracion"]
        if x["vence"] < hoy.isoformat():
            raise FuenteCaida("el ENFEN no da un informe nuevo, o no llegó al sitio", f"el último es el N.° {x['numero']}, con datos al {x['fecha']}, y venció el {x['vence']}")
        return f"{x['numero']} {x['comunicado']['numero']} {hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:8]}"
    return ronda.fuente_parte("duracion", "ENFEN, Informe Técnico", "unas dos veces al mes", con_causa(marca), con_causa(lee), lambda d: d["duracion"][0]["fecha"])


def _del_inei(cliente: httpx.Client, de: datos_inei.Informe, lee: Callable[[Iterable[str], datos_inei.Salida], dict], hoy: date) -> tuple[Callable[[], str], Callable[[], dict]]:
    """(La pregunta corta, que es la lista de la página; la lectura, que baja el PDF.) Si el informe que tocaba no salió, lo dice: la página se queda sin él."""
    def salida() -> datos_inei.Salida:
        s = datos_inei.mas_nuevo(revisa_respuesta(cliente.get(de.pagina, headers={"User-Agent": UA})).text, de)
        if datos_ultimos.vence(s.mes, de.tarda) < hoy:
            raise FuenteCaida("el INEI no da el informe que sigue", f"{de.nombre}: el último es del {s.dia}, con datos de {s.mes:%Y-%m}")
        return s

    def entero() -> dict:
        s = salida()
        return lee(datos_inei.paginas(revisa_respuesta(cliente.get(s.url, headers={"User-Agent": UA})).content), s)
    return lambda: "{0.dia} {0.url} {1}".format(salida(), _cuenta(DEL_INEI)), entero


def _del_banco(cliente: httpx.Client, hoy: date, cuales: Iterable[str]) -> dict:
    """La producción en la copia del BCRP. La pregunta corta es la misma lectura, y se guarda: a dos pedidos iguales seguidos, el segundo responde con la revisión contra programas."""
    sale = datos_ultimos.arma(revisa_respuesta(cliente.get(datos_ultimos.pregunta(hoy, cuales), headers={"User-Agent": UA})).json(), cuales)
    if tarde := [x for x in sale["ultimos"] if x["vence"] < hoy.isoformat()]:
        raise FuenteCaida("el BCRP no da el mes que sigue", "; ".join(f"{x['que']}: el último es {x['mes']}" for x in tarde))
    return sale


def _siguen(rama: Path, nombre: str, hoy: date) -> bool:
    """Si lo último que se leyó todavía se puede mostrar: lo de la rama o, si no hay, lo que vino con el código."""
    ruta = next((x for c in (rama / "partes", FIRMADAS) if (x := c / f"{nombre}.json").exists()), None)
    return ruta is not None and all(x["vence"] >= hoy.isoformat() for x in json.loads(ruta.read_text(encoding="utf-8"))["ultimos"])


def _o_del_banco(rama: Path, hoy: date, del_inei: Callable[[], T], del_banco: Callable[[], T]) -> T:
    """El BCRP entra solo si el INEI no se pudo leer y lo que se mostraba ya venció. Antes no: copia ocho días después, y la página volvería un mes atrás."""
    try:
        return del_inei()
    except (Falla, FuenteCaida, FuenteCambio, httpx.HTTPError) as e:
        if _siguen(rama, "ultimos", hoy):
            raise
        try:
            sale = del_banco()
        except (Falla, FuenteCaida, FuenteCambio, httpx.HTTPError, json.JSONDecodeError) as otra:
            raise Falla(de_que(e).causa, f"{de_que(e).detalle}; y el BCRP: {de_que(otra).detalle}"[:300]) from e
        print(f"::warning::El INEI no dio la producción del mes ({de_que(e).detalle}): va la del BCRP.")
        return sale


def _ultimos(cliente: httpx.Client, rama: Path, hoy: date) -> Fuente:
    """Lo último medido en el campo, la pesca y todo el país: del INEI, que es quien lo calcula."""
    marca, lee = _del_inei(cliente, datos_inei.PRODUCCION, datos_inei.produccion, hoy)

    @cache
    def del_banco() -> dict:
        return _del_banco(cliente, hoy, [*datos_inei.FILAS])

    def huella() -> str:
        return _huella(del_banco())
    return ronda.fuente_parte("ultimos", "INEI, producción nacional", "una vez al mes", con_causa(lambda: _o_del_banco(rama, hoy, marca, huella)),
                              con_causa(lambda: _o_del_banco(rama, hoy, lee, del_banco)), _desde_cuando)


def _industria(cliente: httpx.Client, hoy: date) -> Fuente:
    """La que procesa pescado, azúcar, metales y petróleo. Sin respaldo: el INEI no publica sus doce meses."""
    @cache
    def lee() -> dict:
        return _del_banco(cliente, hoy, ["industria"])
    return ronda.fuente_parte("ultimos-industria", "BCRP, industria de recursos primarios", "una vez al mes", con_causa(lambda: _huella(lee())), con_causa(lee), _desde_cuando)


def _comida(cliente: httpx.Client, hoy: date) -> Fuente:
    """Cuánto más cuesta la comida de la casa que hace un año. Sin respaldo: el BCRP solo la da junto con lo que se come fuera, que es otra cifra."""
    marca, lee = _del_inei(cliente, datos_inei.PRECIOS, datos_inei.precios, hoy)
    return ronda.fuente_parte("ultimos-precios", "INEI, informe de precios", "el primer día del mes", con_causa(marca), con_causa(lee), _desde_cuando)


def _lo_que_sube(cliente: httpx.Client) -> tuple[Callable[[], str], datos_hogares.Sube]:
    """(Cuándo salió el último informe de precios; cuánto subía la comida en un mes que esté en la lista.)"""
    def pide(url: str) -> httpx.Response:
        return revisa_respuesta(cliente.get(url, headers={"User-Agent": UA}))

    @cache
    def salidas() -> dict[date, datos_inei.Salida]:
        return datos_inei.salidas(pide(datos_inei.PRECIOS.pagina).text, datos_inei.PRECIOS)

    def sube(mes: Optional[date]) -> tuple[date, float]:
        hay = salidas()
        if not (s := hay.get(mes or max(hay))):
            raise FuenteCambio(f"el INEI ya no da el informe de precios de {mes:%Y-%m}, para decir cuánto subía la comida entonces")
        return s.mes, datos_inei.sube_la_comida(datos_inei.paginas(pide(s.url).content), s)
    return lambda: f"{max(salidas().values(), key=lambda s: s.mes).dia}", sube


def _de_la_gente(cliente: httpx.Client, hoy: date, ident: str, nombre: str, de: datos_hogares.Lista, lee: Callable[[datos_hogares.Trae, dict[date, datos_hogares.Informe]], dict],
                 ademas: Callable[[], str] = lambda: "") -> Fuente:
    """Un informe del INEI de cada tres meses, de gob.pe: la lista, la página de cada informe y su PDF. La pregunta corta es la lista, y ``ademas`` lo que cambia entre un informe y otro."""
    def pagina(url: str) -> httpx.Response:
        return revisa_respuesta(cliente.get(url, headers={"User-Agent": UA}))

    def hay() -> dict[date, datos_hogares.Informe]:
        sale = datos_hogares.informes(pagina(de.pagina).text, de)
        if datos_hogares.vence(ultimo := max(sale), de) < hoy:
            raise FuenteCaida("el INEI no da el informe que sigue", f"{nombre}: el último es del {sale[ultimo].dia}, con datos hasta {ultimo:%Y-%m}")
        return sale

    def trae(x: datos_hogares.Informe) -> Iterable[str]:
        return datos_inei.paginas(pagina(datos_hogares.documento(pagina(x.url).text)).content)

    def marca() -> str:
        x = max(hay().values(), key=lambda x: x.mes)
        return " ".join(filter(None, (f"{x.dia}", x.url, ademas(), _cuenta(DE_LA_GENTE))))
    return ronda.fuente_parte(ident, nombre, "cada tres meses", con_causa(marca), con_causa(lambda: lee(trae, hay())), _desde_cuando)


def _vida(cliente: httpx.Client, hoy: date) -> Fuente:
    """Se rehace también cada vez que sale un informe de precios: su frase dice cuánto sube la comida ahora."""
    cuando, sube = _lo_que_sube(cliente)
    return _de_la_gente(cliente, hoy, "ultimos-vida", "INEI, condiciones de vida", datos_hogares.VIDA, lambda trae, hay: datos_hogares.vida(trae, hay, sube), cuando)


def _huella(parte: dict) -> str:
    return hashlib.sha256(json.dumps(parte, sort_keys=True).encode()).hexdigest()[:16]


def _desde_cuando(parte: dict) -> str:
    return f"{min(x['mes'] for x in parte['ultimos'])}-01"


def _dia(nodos: list[dict]) -> str:
    return max(n["hoy"]["fecha"] for n in nodos)


def _vias(trae: cadenas_hoy.Trae, rama: Path, hoy: date) -> dict:
    """Los cortes y los caminos salen del mismo reporte y van en una sola parte: nunca hablan de días distintos."""
    with tempfile.TemporaryDirectory() as tmp:
        carpeta = ronda.como_archivos({a: ronda.historia(rama, a) for a in DE_CAMINOS}, Path(tmp))
        sale = cadenas_hoy.caminos_y_vias(trae, carpeta, hoy)
    return {**sale["vias"], **sale["caminos"]}


def _diesel(trae: cadenas_hoy.Trae, rama: Path, hoy: date) -> dict:
    """La rama de combustibles solo guarda el último día: la serie sigue de la parte anterior."""
    ruta = rama / "partes" / "diesel.json"
    return cadenas_hoy.diesel(trae, hoy, json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None)["diesel"]


def otras(cliente: httpx.Client, rama: Path, hoy: date) -> list[Fuente]:
    trae = cadenas_hoy.de_github(cliente)

    def parte(ident: str, nombre: str, publica: str, de: str, lee: Callable[[cadenas_hoy.Trae, Path, date], dict]) -> Fuente:
        """La marca es el número de la última entrega de su rama y la huella del programa que la lee."""
        return ronda.fuente_parte(ident, nombre, publica, con_causa(lambda: f"{cadenas_hoy._entrega(de)} {_cuenta(CUENTAN)}"), con_causa(lambda: lee(trae, rama, hoy)), lambda d: _dia(d["nodos"]))
    return [_mensual(ronda.IPC, "Índice de precios de Lima, BCRP o INEI", lambda: _del_indice(cliente, hoy)),
            _mensual(limon_lluvia.COSECHA, "BCRP, cosecha de limón", lambda: _del_bcrp(cliente, hoy, limon_lluvia)),
            _papa(cliente, rama, hoy),
            _riego(cliente, rama, hoy),
            _duracion(cliente, rama, hoy),
            _ultimos(cliente, rama, hoy),
            _industria(cliente, hoy),
            _comida(cliente, hoy),
            _de_la_gente(cliente, hoy, "ultimos-trabajo", "INEI, mercado laboral", datos_hogares.TRABAJO, datos_hogares.trabajo),
            _vida(cliente, hoy),
            parte("vias", "MTC, reporte de vías nacionales", "dos veces al día", cadenas_hoy.VIAS, _vias),
            parte("diesel", "OSINERGMIN, precio del diésel", "una vez al día", cadenas_hoy.COMBUSTIBLES, _diesel)]


# --- El lunes -----------------------------------------------------------------------------------------------------------------

def firma(datos: Path, rama: Path, lunes: date) -> None:
    """Antes de sellar: con lo que dijeron los sellos anteriores y lo que pasó, qué pronóstico se puede publicar esta semana."""
    firma_viva.deja(datos, rama / "sellos", rama / "firma.json", lunes)


# --- La ronda -----------------------------------------------------------------------------------------------------------------

def piezas(cliente: httpx.Client, rama: Path, hoy: date) -> ronda.Piezas:
    return ronda.Piezas(de_dias(cliente, hoy), otras(cliente, rama, hoy), firma, pronostico_sello.en_la_rama, FIJOS, FIRMADAS, del_gran_mercado(cliente))


def otro_piscot(cliente: httpx.Client, hoy: date) -> str:
    """Los lunes, si el SENAMHI publicó una temperatura más larga que la de la receta. Nada se detiene por eso ni por no poder preguntarlo: la receta aguanta años."""
    if hoy.weekday():
        return ""
    try:
        dice = cultivos_piscot.hay_otro(cultivos_piscot.de_la_red(cliente), cultivos_diario._receta(FIJOS / cultivos_diario.RECETA)["aprendida_hasta"])
    except (httpx.HTTPError, ValueError, LookupError, TypeError, AttributeError) as e:
        dice = f"No se pudo preguntar si hay otro PISCOt: {type(e).__name__}: {e}"[:300]
    return f"::warning::{dice}" if dice else "PISCOt: no hay uno más nuevo"


def _renglon(x: dict) -> str:
    falla = x["falla"]
    if x.get("enEspera"):
        return f"{x['nombre']}: no hizo falta preguntarle"
    return f"::warning::{x['nombre']}: {falla['que']}. {falla['detalle']} (desde {falla['desde']}). {falla['quien']}" if falla else f"{x['nombre']}: al día, hasta {x['hasta']}"


def sirve(estado: dict) -> bool:
    """¿Quedó un documento al día y respondió alguna fuente? Una sola caída no es una ronda perdida."""
    de = {x["id"]: x["falla"] for x in estado["fuentes"]}
    fuentes = [x["falla"] for x in estado["fuentes"] if x["id"] not in ronda.PROPIAS and not x.get("enEspera")]
    return not de["documento"] and not all(fuentes)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--rama", type=Path, required=True, help="la carpeta con la rama data-cadenas")
    a, ahora = p.parse_args(argv), datetime.now(UTC)
    with httpx.Client(timeout=180, headers={"User-Agent": UA}, follow_redirects=True, verify=ssl_context()) as cliente:
        hoy = ahora.astimezone(LIMA).date()
        estado = ronda.corre(a.rama, piezas(cliente, a.rama, hoy), ahora)
        print(otro_piscot(cliente, hoy), flush=True)
    for x in estado["fuentes"]:
        print(_renglon(x), flush=True)
    return 0 if sirve(estado) else 1


if __name__ == "__main__":
    sys.exit(main())
