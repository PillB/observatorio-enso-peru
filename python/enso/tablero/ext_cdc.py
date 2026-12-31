"""La sala de dengue del CDC Perú (MINSA), leída con el mismo diálogo que tiene su página.

La página es una aplicación Shiny: no hay un archivo que bajar, sino una sesión a la que se le piden tablas. Aquí se
habla su canal de respaldo por HTTP (SockJS, ``xhr``), sin navegador. Se midió contra el PDF semanal de la misma sala:
18,6 MB a unos 15 kB/s desde fuera del Perú y una semana más viejo (``docs/tablero/externo.md``).

``lee`` entrega un JSON propio, recortado, que es también lo que se archiva para las pruebas::

    {"hasta": "Casos acumulados hasta la (SE 50)", "tabla": {columna: [valores]},
     "series": {"PIURA": {"titulo": …, "anios": {"2026": [[semana, acumulado], …]}}}}

Es cerca de un minuto de consultas: ``ext_salud`` la pide solo cuando la página anuncia un corte nuevo.
"""

from __future__ import annotations

import json
import re
import secrets
import time
from typing import Callable, Iterator, Optional

import httpx

from ..textnorm import fold
from .ext_base import FuenteCaida, enviar

PAGINA = "https://app7.dge.gob.pe/maps2/shiny_metaxenicas_web/"
#: La sala diaria de dengue, que leen ``ext_diaria`` y ``den_sala``.
PAGINA_DIARIA = "https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue"
TABLA, SERIE = "ten-tbl06b-tbl", "ten-fig02b-echart"
#: Lo que la página declara al abrir. Sin todos sus controles, la aplicación termina la sesión.
_CONTROLES = {**{f"{p}-pn01": "Tendencias" for p in ("ten", "dir")}, **{f"{p}-run:shiny.action": 0 for p in ("ten", "dir")},
              **{f"{p}-fenfe": "DENGUE" for p in ("ten", "dir")}, **{f"{p}-fdepa-filter": "1" for p in ("ten", "dir")},
              "ten-fprov-filter": "0", "ten-fdist-filter": "0",
              **{f"{p}-tog{n}": "1" for p in ("ten", "dir") for n in ("01", "02a", "02b", "02c", "03a", "03b")}}
_CLIENTE = {"pixelratio": 1, "url_protocol": "https:", "url_hostname": "app7.dge.gob.pe", "url_port": "",
            "url_pathname": "/maps2/shiny_metaxenicas_web/", "url_search": "", "url_hash_initial": "", "url_hash": "",
            "singletons": ""}
#: La primera respuesta tardó hasta 24 s; cada departamento, 2 o 3.
ESPERA_INICIO_S, ESPERA_S = 60, 20
#: Tope de la sesión entera: la corrida tiene otras fuentes que leer.
TOPE_S = 150
#: Descanso antes de cada consulta de una sesión. Van de una en una: la siguiente espera la respuesta de la anterior.
PAUSA_S = 0.5
#: Cada cuántas horas se mira si una sala semanal trae una edición nueva.
MIRA_H = 3
#: Con qué empieza el error que manda en lugar de una tabla sin filas: «No se presentan casos», «defunciones»…
VACIA = "No se presentan "
_ANIO = re.compile(r'id="ten-fyear"[^>]*>\s*<option value="(\d{4})" selected')


def _visible(salida: str, si: bool) -> dict:
    return {f".clientdata_output_{salida}_hidden": not si}


def _inicio(anio: str) -> dict:
    datos = {**_CONTROLES, "ten-fyear": anio, "dir-fyear": anio, **{f".clientdata_{k}": v for k, v in _CLIENTE.items()}}
    for salida in (TABLA, SERIE):
        datos.update(_visible(salida, True))
    return {**datos, f".clientdata_output_{SERIE}_width": 465, f".clientdata_output_{SERIE}_height": 400}


def _mensajes(cuerpo: str) -> Iterator[dict]:
    """Los mensajes de una respuesta del canal: ``h`` es un latido; ``a[…]``, una lista; ``c[…]``, el cierre."""
    if cuerpo.startswith("a"):
        for texto in json.loads(cuerpo[1:]):
            canal, _, resto = texto.partition("|m|")
            if not resto:
                raise FuenteCaida(f"su aplicación cerró la sesión: {canal[:80]}")
            yield json.loads(resto)
    elif not cuerpo.startswith("h"):
        raise FuenteCaida(f"su aplicación cerró la sesión: {cuerpo[:80]!r}")


def _vacias(mensaje: dict) -> dict:
    """Las tablas sin ninguna fila llegan como un error que lo dice, y no como valor: ``None``."""
    return {k: None for k, e in (mensaje.get("errors") or {}).items() if VACIA in str(e)}


class Sesion:
    """Una sesión con la aplicación. ``fetcher`` es el cliente del observatorio: mismo nombre de agente y mismos plazos.

    Otra aplicación del CDC pasa su ``pagina`` y su ``tope_s`` (``den_sala``, la sala diaria)."""

    def __init__(self, fetcher, reloj: Callable[[], float] = time.monotonic, pagina: Optional[str] = None,
                 tope_s: Optional[float] = None, duerme: Callable[[float], None] = time.sleep):
        self.fetcher, self.reloj, self.duerme = fetcher, reloj, duerme
        self.base = f"{pagina or PAGINA}__sockjs__/{secrets.randbelow(1000):03d}/{secrets.token_hex(4)}"
        self.clics, self.tope = 0, reloj() + (tope_s or TOPE_S)
        self._post("/xhr")
        self._envia("0|o|")

    def _post(self, ruta: str, contenido: str = "") -> str:
        r = enviar(self.fetcher, self.base + ruta, segundos=self.tope - self.reloj(), content=contenido, headers={"Content-Type": "text/plain;charset=UTF-8"})
        if r.status_code not in (200, 204):
            raise FuenteCaida(f"su aplicación respondió HTTP {r.status_code}")
        return r.text

    def _llega(self) -> str:
        try:
            return self._post("/xhr")
        except httpx.TimeoutException:
            return "h"  # nada todavía: quien espera mira su propio reloj

    def _envia(self, mensaje: str) -> None:
        self._post("/xhr_send", json.dumps([mensaje]))

    def manda(self, metodo: str, datos: dict) -> None:
        if any(k.endswith("run:shiny.action") for k in datos) and metodo == "update":  # cada lugar que se pide es una consulta suya
            self.duerme(PAUSA_S)
        self._envia("0|m|" + json.dumps({"method": metodo, "data": datos}))

    def espera(self, salidas: set[str], segundos: float, sirve: Callable[[dict], bool] = lambda v: True) -> dict:
        """Los valores de ``salidas``, cuando llegaron todos y ``sirve`` los acepta. Una tabla sin filas vale ``None``."""
        fin, vistos = min(self.tope, self.reloj() + segundos), {}
        while self.reloj() < fin:
            for m in _mensajes(self._llega()):
                vistos.update({k: v for k, v in {**_vacias(m), **(m.get("values") or {})}.items() if k in salidas})
            if salidas <= set(vistos) and sirve(vistos):
                return vistos
        raise FuenteCaida("su aplicación no terminó de responder a tiempo")

    def departamento(self, nombre: str) -> dict:
        """La serie semanal de un departamento. El título de la figura prueba de cuál es: la anterior puede llegar tarde."""
        self.clics += 1
        self.manda("update", {"ten-fdepa-filter": nombre})
        self.manda("update", {"ten-run:shiny.action": self.clics})
        return _serie(self.espera({SERIE}, ESPERA_S, lambda v: _es_de(v[SERIE], nombre))[SERIE])


def _opts(figura) -> dict:
    try:
        return figura["x"]["opts"]
    except (KeyError, TypeError) as exc:
        raise FuenteCaida("la figura semanal cambió de forma") from exc


def _titulo(figura) -> str:
    titulos = _opts(figura).get("title") or [{}]
    return str(titulos[0].get("subtext") or "")


def _es_de(figura, nombre: str) -> bool:
    return fold(_titulo(figura)) == fold(f"DENGUE - {nombre}")


def _serie(figura) -> dict:
    anios = {str(s.get("name")): [p["value"] for p in s["data"]] for s in _opts(figura).get("series", [])}
    return {"titulo": _titulo(figura), "anios": anios}


def anio_de(pagina: str) -> str:
    m = _ANIO.search(pagina)
    if not m:
        raise FuenteCaida("su página ya no trae el selector de año")
    return m.group(1)


def _tabla(valor) -> tuple[dict, str]:
    """Las columnas de la tabla y el título de la de casos, que dice hasta qué semana llega."""
    try:
        a = valor["x"]["tag"]["attribs"]
        return a["data"], next(c["name"] for c in a["columns"] if c["id"] == "q_cne")
    except (KeyError, TypeError, StopIteration) as exc:
        raise FuenteCaida("la tabla por departamento cambió de forma") from exc


def nombre_limpio(geo: str) -> str:
    """«PIURA¹²» → «PIURA»: los índices remiten a notas al pie."""
    return re.sub(r"[¹²³*\s]+$", "", str(geo))


#: Con dos departamentos seguidos sin respuesta se deja de insistir: el resto se pide en la corrida siguiente.
FALLAS_SEGUIDAS = 2


def _series(s: "Sesion", nombres: list[str]) -> dict:
    """La serie de cada departamento que alcanzó a llegar."""
    out, fallas = {}, 0
    for n in nombres:
        try:
            out[n], fallas = s.departamento(n), 0
        except (FuenteCaida, httpx.HTTPError):
            fallas += 1
        if fallas == FALLAS_SEGUIDAS:
            break
    return out


def lee(fetcher, url: str = PAGINA, sesion: Optional[Callable[..., Sesion]] = None) -> bytes:
    """La página primero, con las reglas del observatorio (robots.txt, verificaciones, plazos); después, su sesión. Tras
    ``#`` van los departamentos que faltan, separados por comas; sin nada, todos. Llega lo que alcance a llegar."""
    pagina = fetcher.get([PAGINA], archive=False).text
    s = (sesion or Sesion)(fetcher)
    s.manda("init", _inicio(anio_de(pagina)))
    v = s.espera({TABLA, SERIE}, ESPERA_INICIO_S)
    tabla, hasta = _tabla(v[TABLA])
    s.manda("update", _visible(TABLA, False))
    faltan = [n for n in url.partition("#")[2].split(",") if n]
    series = {"NACIONAL": _serie(v[SERIE]), **_series(s, faltan or [nombre_limpio(g) for g in tabla.get("geo", [])])}
    return json.dumps({"hasta": hasta, "tabla": tabla, "series": series}, ensure_ascii=False).encode()
