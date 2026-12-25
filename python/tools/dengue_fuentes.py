"""Baja lo que ``tools.dengue_entrena`` necesita: los casos por distrito desde 2018 y el agua y la población del censo.

    python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue   # 25 libros del CDC, unos 12 minutos
    python -m tools.dengue_fuentes censo --carpeta /tmp/dengue          # cuatro tablas del INEI, medio minuto

* **Casos:** el botón «Descargar» del Observatorio de Clima y Salud del CDC Perú (MINSA), con el mismo diálogo de su
  página. Un libro por departamento, con distrito y semana. Lo que ya está en la carpeta no se vuelve a pedir.
* **Agua y población:** los Censos Nacionales 2025 en la consulta pública REDATAM del INEI. Cada tabla trae su total: si la
  suma de los distritos no da ese total, no se escribe nada.

Corre a mano, cuando se reajusta el modelo; el robot diario no lo usa.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import threading
import time
from pathlib import Path

import httpx

from enso.fetch import Fetcher
from enso.tablero import ext_cdc
from enso.tablero.den_modelo import al_codigo_de_la_serie
from enso.tablero.ext_base import FuenteCaida

OBSERVATORIO = "https://app7.dge.gob.pe/maps2/shiny_observatorio_web/"
REDATAM = "https://redatamcpv2025.inei.gob.pe"
DEPARTAMENTOS = ("AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA", "CALLAO", "CUSCO", "HUANCAVELICA",
                 "HUANUCO", "ICA", "JUNIN", "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO", "MADRE DE DIOS", "MOQUEGUA", "PASCO",
                 "PIURA", "PUNO", "SAN MARTIN", "TACNA", "TUMBES", "UCAYALI")
#: Con esto se rinde: la aplicación del CDC se cae a menudo y vuelve sola.
INTENTOS = 12


# --- Casos: Observatorio de Clima y Salud --------------------------------------------------------------------------------

def controles(desde: int, hasta: int) -> dict:
    """Lo que la página declara al abrir. Sin todos sus controles, la aplicación termina la sesión."""
    botones = ("main-boton_tendencias", "main-boton_mapa", "main-boton_clima", "main-boton_nino", "tendencias-btn_zona",
               "mapa-btn_mapa", "clima-act_prev", "clima-act_next", "clima-btn_clima")
    vacios = ("tendencias-sel_prov", "tendencias-sel_diris_lpi", "tendencias-sel_dist", "tendencias-sel_diris_notif",
              "tendencias-sel_ris_notif", "tendencias-sel_eess_notif", "mapa-sel_prov_mapa", "mapa-sel_dist_mapa",
              "mapa-sel_diris_notif", "mapa-sel_ris_notif", "mapa-sel_eess_notif", "clima-sel_prov_clima", "clima-sel_dist_clima")
    cliente = {**ext_cdc._CLIENTE, "url_pathname": "/maps2/shiny_observatorio_web/"}
    return {
        **{f"{b}:shiny.action": 0 for b in botones}, **{v: "" for v in vacios},
        "main-page": "tendencias", "clima-clima_carousel_nav": "slide_1",
        "tendencias-sel_criterio_tend": "lpi", "mapa-sel_criterio_mapa": "lpi",
        "tendencias-sel_enfermedad": "dengue", "mapa-sel_enfer_mapa": "dengue", "tendencias-sel_tipodx": "CONFIRMADO",
        "tendencias-sel_depa": "NACIONAL", "mapa-sel_depa_mapa": "Nacional", "clima-sel_depa_clima": "NACIONAL",
        "tendencias-sel_depa_notif": "LIMA METROPOLITANA", "mapa-sel_depa_notif": "AMAZONAS",
        "clima-sel_ano_principal": str(hasta), "clima-sel_ano_compa": "Promedio total",
        "tendencias-sel_ano": [desde, hasta], "mapa-sel_sem_mapa": [0, 49],
        **{f"tendencias-adjust_sizetext_{i}:shiny.number": 15 for i in range(1, 5)},
        ".clientdata_output_tendencias-down_climasalud_hidden": False, **{f".clientdata_{k}": v for k, v in cliente.items()}}


class Observatorio(ext_cdc.Sesion):
    def __init__(self, fetcher, desde: int, hasta: int):
        super().__init__(fetcher, pagina=OBSERVATORIO, tope_s=1500)
        self.anios = [desde, hasta]
        self.manda("init", controles(desde, hasta))
        self.id = self._mensaje(60, lambda m: "config" in m)["config"]["sessionId"]
        self._mensaje(60, _quieto)

    def _mensaje(self, segundos: float, sirve) -> dict:
        fin = self.reloj() + segundos
        while self.reloj() < fin:
            for m in ext_cdc._mensajes(self._llega()):
                if sirve(m):
                    return m
        raise FuenteCaida("el Observatorio no respondió a tiempo")

    def libro(self, departamento: str) -> bytes:
        self.clics += 1
        self.manda("update", {"tendencias-sel_depa": departamento, "tendencias-sel_prov": "", "tendencias-sel_dist": "",
                              "tendencias-sel_tipodx": "TOTAL", "tendencias-sel_ano": self.anios})
        self.manda("update", {"tendencias-btn_zona:shiny.action": self.clics})
        self._mensaje(90, _quieto)
        return self._escucha_mientras(f"{OBSERVATORIO}session/{self.id}/download/tendencias-down_climasalud?w=")

    def _escucha_mientras(self, url: str) -> bytes:
        """Baja el archivo sin dejar de escuchar: sin nadie en el canal, el servidor cierra la sesión a los segundos y
        la descarga da 404."""
        caja: dict = {}

        def pide():
            try:
                caja["r"] = self.fetcher.client.get(url, timeout=120)
            except httpx.HTTPError as exc:
                caja["falla"] = exc
        hilo = threading.Thread(target=pide)
        hilo.start()
        while hilo.is_alive():
            self._llega()
        if "falla" in caja:
            raise caja["falla"]
        if not caja["r"].content.startswith(b"PK"):
            raise FuenteCaida(f"HTTP {caja['r'].status_code} y no llegó un libro de Excel")
        return caja["r"].content


def _quieto(m: dict) -> bool:
    return m.get("busy") == "idle"


def observatorio(carpeta: Path, desde: int, hasta: int) -> None:
    fetcher = Fetcher(timeout=60, retries=1, polite_delay=0.25, allow_archive=False, max_seconds=120, robots=True)
    fetcher.get([OBSERVATORIO], archive=False)  # la página primero: ahí se aplican robots.txt y las páginas de bloqueo
    faltan = [d for d in DEPARTAMENTOS if not (carpeta / f"{d}_TOTAL.xlsx").is_file()]
    sesion, fallas = None, 0
    while faltan:
        try:
            sesion = sesion or Observatorio(fetcher, desde, hasta)
            (carpeta / f"{faltan[0]}_TOTAL.xlsx").write_bytes(sesion.libro(faltan[0]))
            print(faltan.pop(0), "listo", flush=True)
        except (FuenteCaida, httpx.HTTPError) as exc:
            sesion, fallas = None, fallas + 1
            print(faltan[0], "FALLA", type(exc).__name__, str(exc)[:160], flush=True)
            if fallas == INTENTOS:
                raise SystemExit(f"{INTENTOS} fallas: faltan {', '.join(faltan)}. Vuelva a correr; sigue donde quedó.") from exc
            time.sleep(4)


# --- Agua y población: Censos Nacionales 2025 ----------------------------------------------------------------------------

#: Consulta → (menú, entidad, variable, solo viviendas particulares).
CONSULTAS = {"agua": ("AREAVIV", "VIVIENDA", "S2_P5", True), "diario": ("AREAVIV", "VIVIENDA", "S2_P7", True),
             "horas": ("AREAVIV", "VIVIENDA", "S2_P7_1", True), "area": ("AREAPOB", "POBLACION", "PAREA", False)}


def _filas(tabla: str) -> list[list[str]]:
    def limpia(celda: str) -> str:
        return html.unescape(re.sub(r"<[^>]+>", "", celda)).replace("\xa0", " ").strip()
    return [[limpia(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", f, re.S | re.I)]
            for f in re.findall(r"<tr[^>]*>(.*?)</tr>", tabla, re.S | re.I)]


def _numero(celda: str) -> int:
    return 0 if celda in ("-", "") else int(celda.replace(" ", ""))


def lee_tabla(texto: str) -> dict[str, dict[str, int]]:
    """Una tabla REDATAM por distrito: código → {categoría: cantidad}. La suma tiene que dar la fila TOTAL que trae."""
    filas = {f[1]: f[3:] for f in _filas(texto) if len(f) > 4}
    if not {"Código", "TOTAL"} <= set(filas):
        raise FuenteCaida("la tabla del censo no trae su cabecera o su fila TOTAL")
    cabeza = filas["Código"]

    def fila(celdas: list[str]) -> dict[str, int]:
        return {n: _numero(c) for n, c in zip(cabeza, celdas) if n}
    out, total = {c: fila(f) for c, f in filas.items() if re.fullmatch(r"\d{6}", c)}, fila(filas["TOTAL"])
    malas = [n for n, t in total.items() if sum(d[n] for d in out.values()) != t]
    if malas:
        raise FuenteCaida(f"«{malas[0]}»: los distritos no suman el total de la tabla")
    return out


def pide_tabla(cliente: httpx.Client, consulta: tuple) -> str:
    menu, entidad, variable, particulares = consulta
    ruta = f"{REDATAM}/bininei/RpWebStats.exe/AreaList"
    cliente.get(ruta, params={"BASE": "CPV2025DI", "ITEM": menu, "lang": "esp"}).raise_for_status()
    r = cliente.post(ruta + "?", data={
        "MAIN": "WebServerMain.inl", "BASE": "CPV2025DI", "LANG": "esp", "CODIGO": "XXUSUARIOXX", "ITEM": menu, "MODE": "RUN",
        "VARIABLE": f"{entidad}.{variable}", "OUTPUT": "DISTRITO", "SELECTION": "ALL", "INLINESELECTION": "", "TOTCOL": "on",
        "FORMAT": "HTML", "UNIVERSE": "VIVIENDA.NS1P14P15 <= 8" if particulares else "", "TEXT_FILTER": "", "Submit": "Ejecutar"})
    marco = re.search(r'src="(/redatam[^"]+)"', r.text)
    if not marco:
        raise FuenteCaida(f"el censo no devolvió la tabla {variable} (HTTP {r.status_code})")
    return cliente.get(REDATAM + marco.group(1)).raise_for_status().text


def codigo_inei(codigo: str) -> str:
    """El censo separa Lima en 27 (la provincia) y 26 (el resto del departamento): vuelve al 15 de siempre."""
    return "15" + codigo[2:] if codigo[:2] in ("26", "27") else codigo


def _suma(tabla: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
    """Con los códigos de la serie de casos: un distrito recién creado vuelve al distrito del que salió."""
    out: dict[str, dict[str, int]] = {}
    for codigo, fila in tabla.items():
        d = out.setdefault(al_codigo_de_la_serie(codigo_inei(codigo)), {})
        for k, v in fila.items():
            d[k] = d.get(k, 0) + v
    return out


def resume(tablas: dict[str, dict[str, dict[str, int]]]) -> dict[str, dict]:
    """Por distrito: población y qué parte de las viviendas con gente tiene que guardar agua, y por qué."""
    t = {k: _suma(v) for k, v in tablas.items()}
    out = {}
    for c in sorted(t["agua"]):
        agua, viv = t["agua"][c], sum(t["agua"][c].values())
        red, pilon = agua["Red pública"], agua["Pilón o pileta de uso público"]
        no_diario = t["diario"][c]["No tiene servicio de agua todos los días de la semana"]
        pocas = sum(t["horas"][c][f"{h} hora{'s' * (h > 1)}"] for h in range(1, 7))
        partes = {"sinRed": viv - red, "cisterna": agua["Camión - cisterna u otro similar"], "noDiario": no_diario,
                  "pocasHoras": pocas, "guarda": viv - red - pilon + no_diario + pocas}
        out[c] = {"poblacion": sum(t["area"][c].values()), "viviendas": viv, **{k: round(100 * v / viv, 1) for k, v in partes.items()}}
    return out


def censo(carpeta: Path) -> None:
    with httpx.Client(timeout=90, follow_redirects=True) as cliente:
        tablas = {k: lee_tabla(pide_tabla(cliente, v)) for k, v in CONSULTAS.items()}
    d = resume(tablas)
    (carpeta / "censo.json").write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(d)} distritos, {sum(x['poblacion'] for x in d.values())} personas, {sum(x['viviendas'] for x in d.values())} viviendas")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("que", choices=("observatorio", "censo"))
    ap.add_argument("--carpeta", type=Path, required=True)
    ap.add_argument("--desde", type=int, default=2018)
    ap.add_argument("--hasta", type=int, default=2026)
    o = ap.parse_args(argv)
    o.carpeta.mkdir(parents=True, exist_ok=True)
    if o.que == "censo":
        censo(o.carpeta)
    else:
        observatorio(o.carpeta, o.desde, o.hasta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
