"""Baja los casos de los años cerrados, y el agua y la población del censo.

    python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue   # 25 libros del CDC, unos 12 minutos
    python -m tools.dengue_fuentes censo --carpeta /tmp/dengue          # cuatro tablas del INEI, medio minuto
    python -m tools.dengue_fuentes cierre --archivo RAMA                # completa el año anterior, si le falta

* **Casos:** el botón «Descargar» del Observatorio de Clima y Salud del CDC Perú (MINSA), con el mismo diálogo de su
  página. Un libro por departamento, con distrito y semana. Lo que ya está en la carpeta no se vuelve a pedir.
* **Agua y población:** los Censos Nacionales 2025 en la consulta pública REDATAM del INEI. Cada tabla trae su total: si la
  suma de los distritos no da ese total, no se escribe nada.

Los dos primeros se corren a mano, para reajustar el modelo con ``tools.dengue_entrena``. ``cierre`` lo corre el robot cada
día: la sala diaria solo muestra el año en curso, y en enero las últimas semanas del anterior tienen que salir de otro lado.
Si no falta nada, no pide nada. Salidas de ``cierre``: 0 completo o todavía no toca; 2 no se pudo.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import tempfile
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable
from zipfile import ZipFile

import httpx

from enso.fetch import Fetcher, FetchError
from enso.nombre import UA
from enso.tablero import den_archivo, ext_cdc
from enso.tablero.den_modelo import al_codigo_de_la_serie, distritos
from enso.tablero.ext_base import LIMA, FuenteCaida
from enso.tablero.ext_salud import fechas_se, se_de

OBSERVATORIO = "https://app7.dge.gob.pe/maps2/shiny_observatorio_web/"
REDATAM = "https://redatamcpv2025.inei.gob.pe"
DEPARTAMENTOS = ("AMAZONAS", "ANCASH", "APURIMAC", "AREQUIPA", "AYACUCHO", "CAJAMARCA", "CALLAO", "CUSCO", "HUANCAVELICA",
                 "HUANUCO", "ICA", "JUNIN", "LA LIBERTAD", "LAMBAYEQUE", "LIMA", "LORETO", "MADRE DE DIOS", "MOQUEGUA", "PASCO",
                 "PIURA", "PUNO", "SAN MARTIN", "TACNA", "TUMBES", "UCAYALI")
#: Con esto se rinde: la aplicación del CDC se cae a menudo y vuelve sola.
INTENTOS = 12


# --- Casos: Observatorio de Clima y Salud --------------------------------------------------------------------------------

def controles(desde: int, hasta: int, enfermedad: str = "dengue") -> dict:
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
        "tendencias-sel_enfermedad": enfermedad, "mapa-sel_enfer_mapa": enfermedad, "tendencias-sel_tipodx": "CONFIRMADO",
        "tendencias-sel_depa": "NACIONAL", "mapa-sel_depa_mapa": "Nacional", "clima-sel_depa_clima": "NACIONAL",
        "tendencias-sel_depa_notif": "LIMA METROPOLITANA", "mapa-sel_depa_notif": "AMAZONAS",
        "clima-sel_ano_principal": str(hasta), "clima-sel_ano_compa": "Promedio total",
        "tendencias-sel_ano": [desde, hasta], "mapa-sel_sem_mapa": [0, 49],
        **{f"tendencias-adjust_sizetext_{i}:shiny.number": 15 for i in range(1, 5)},
        ".clientdata_output_tendencias-down_climasalud_hidden": False, **{f".clientdata_{k}": v for k, v in cliente.items()}}


class Observatorio(ext_cdc.Sesion):
    def __init__(self, fetcher, desde: int, hasta: int, enfermedad: str = "dengue"):
        super().__init__(fetcher, pagina=OBSERVATORIO, tope_s=1500)
        self.anios = [desde, hasta]
        self.manda("init", controles(desde, hasta, enfermedad))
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
        if not entero(caja["r"].content):
            raise FuenteCaida(f"HTTP {caja['r'].status_code} y no llegó un libro de Excel entero")
        return caja["r"].content


def entero(contenido: bytes) -> bool:
    """Si es un archivo de Excel que llegó completo. Uno cortado se pide de nuevo: no quiere decir que el Observatorio cambió."""
    try:
        return ZipFile(io.BytesIO(contenido)).testzip() is None
    except Exception:  # noqa: BLE001 — cada daño falla a su manera (BadZipFile, zlib.error, EOFError…), y todos dicen lo mismo
        return False


def renglon(exc: Exception) -> str:
    """El texto de una falla en un solo renglón: lo que mande el servidor no puede dar órdenes a la corrida. Actions las lee al empezar
    un renglón («::error::») y, en su forma vieja, en cualquier parte («##[error]»)."""
    return " ".join(str(exc).split()).replace("##[", "## [")


def _quieto(m: dict) -> bool:
    return m.get("busy") == "idle"


def fecha_de(pagina: str) -> date:
    """El día en que el CDC actualizó su Observatorio, como lo dice la página («Actualización: 16-12-2026»)."""
    m = re.search(r"Actualización:\s*</small>\s*<div[^>]*>\s*(\d{2})-(\d{2})-(\d{4})", pagina)
    if not m:
        raise FuenteCaida("el Observatorio ya no dice cuándo se actualizó")
    return date(int(m[3]), int(m[2]), int(m[1]))


def observatorio(carpeta: Path, desde: int, hasta: int, sirve=lambda _: True, enfermedad: str = "dengue") -> date | None:
    """Baja los 25 libros y devuelve la fecha del Observatorio; ``None`` si ``sirve(fecha)`` dice que todavía no."""
    fetcher = Fetcher(timeout=60, retries=1, polite_delay=0.25, allow_archive=False, max_seconds=120, robots=True)
    # La página primero: ahí se aplican robots.txt y las páginas de bloqueo.
    fecha = fecha_de(fetcher.get([OBSERVATORIO], archive=False).text)
    if not sirve(fecha):
        return None
    faltan = [d for d in DEPARTAMENTOS if not (carpeta / f"{d}_TOTAL.xlsx").is_file()]
    sesion, fallas = None, 0
    while faltan:
        try:
            sesion = sesion or Observatorio(fetcher, desde, hasta, enfermedad)
            (carpeta / f"{faltan[0]}_TOTAL.xlsx").write_bytes(sesion.libro(faltan[0]))
            print(faltan.pop(0), "listo", flush=True)
        except (FuenteCaida, httpx.HTTPError) as exc:
            sesion, fallas = None, fallas + 1
            print(faltan[0], "FALLA", type(exc).__name__, renglon(exc)[:160], flush=True)
            if fallas == INTENTOS:
                raise FuenteCaida(f"{INTENTOS} fallas: faltan {', '.join(faltan)}. Vuelva a correr; sigue donde quedó.") from exc
            time.sleep(4)
    return fecha


def libro(ruta: Path, columnas: tuple[str, ...], hoja_de: str = "Distrito") -> list[tuple]:
    """Esas columnas de una hoja de un libro."""
    import openpyxl

    hoja = openpyxl.load_workbook(ruta, read_only=True)[hoja_de].iter_rows(values_only=True)
    col = {str(n).strip(): i for i, n in enumerate(next(hoja, ()))}
    faltan = [n for n in columnas if n not in col]
    if faltan:
        raise FuenteCaida(f"{ruta.name}: la hoja {hoja_de} ya no trae {', '.join(faltan)}")
    return [tuple(r[col[n]] for n in columnas) for r in hoja]


# --- Cerrar el año que terminó ---------------------------------------------------------------------------------------------

def _con_hueco(semanas: list) -> bool:
    return any(not isinstance(x, (int, float)) for x in semanas)


def por_semana(filas: Iterable[tuple], anio: int) -> dict[str, list[int]]:
    """(ubigeo, año, semana, casos) → casos de cada semana de ese año por distrito. Un hueco no es un cero: se rechaza."""
    n = den_archivo.semanas_del(anio)
    out: dict[str, list] = {}
    for codigo, a, semana, casos in filas:
        if a == anio and semana <= n:
            out.setdefault(str(codigo).zfill(6), [None] * n)[semana - 1] = casos
    malos, faltan = sum(map(_con_hueco, out.values())), {d.codigo for d in distritos()} - set(out)
    if malos or faltan:
        raise FuenteCaida(f"los libros de {anio} vienen incompletos: {malos} distritos con huecos y {len(faltan)} que no están")
    return {c: list(map(int, v)) for c, v in out.items()}


#: Hasta cuándo hace falta el año anterior: el modelo mira 12 semanas atrás y las listas de diciembre se comprueban en febrero.
HASTA_SEMANA = 26


def _todavia_no(archivo: Path, anio: int, hoy: date) -> bool:
    """Antes de que lleguen todos los casos solo se cierra si faltan más de dos semanas: sin ellas no hay lista en enero."""
    d = den_archivo.lee(archivo / "casos" / f"{anio}.json", None)
    if d is None or hoy >= cierre_desde(anio):
        return False
    return den_archivo.semanas_del(anio) - den_archivo.usables(anio, d["semanas"], date.fromisoformat(d["corte"])) <= 2


def cierre(archivo: Path, hoy: date, baja=observatorio) -> str:
    """Completa ``casos/AAAA.json`` del año que terminó, si le falta. Devuelve qué hizo.

    Si lo bajado no sirve, anota de qué fecha era en ``cierre-rechazado.json``: son 25 libros de un servidor lento, y no se piden
    otra vez hasta que el Observatorio cambie."""
    este, semana = se_de(hoy)
    anio, nota = este - 1, archivo / "cierre-rechazado.json"
    if semana > HASTA_SEMANA or not den_archivo.sin_cerrar(archivo, anio):
        return f"{anio} ya está cerrado o ya no se necesita"
    if _todavia_no(archivo, anio, hoy):
        return f"{anio} se cierra desde el {cierre_desde(anio)}: antes faltan casos por llegar"
    visto = max(den_archivo.lee(archivo / "casos" / f"{anio}.json", {"corte": ""})["corte"], den_archivo.lee(nota, {"fecha": ""})["fecha"])
    with tempfile.TemporaryDirectory() as t:
        fecha = baja(Path(t), anio, anio, lambda f: f.isoformat() > visto)
        if fecha is None:
            return f"el Observatorio no es más nuevo que lo ya visto ({visto})"
        try:
            casos = por_semana((f for r in sorted(Path(t).glob("*_TOTAL.xlsx")) for f in libro(r, ("UBIGEO", "Ano", "Semana", "Casos"))), anio)
            den_archivo.cierra(archivo, anio, fecha, casos)
        except ImportError:  # falta openpyxl en esta computadora: los libros no tienen la culpa
            raise
        except Exception as exc:  # noqa: BLE001 — sea cual sea el tropiezo, sin la nota se pedirían los 25 libros dos veces al día
            falla = exc if isinstance(exc, FuenteCaida) else FuenteCaida(f"los libros de {anio} no tienen la forma esperada ({type(exc).__name__}: {exc})")
            den_archivo.escribe(nota, {"fecha": fecha.isoformat(), "motivo": renglon(falla)})
            raise falla from exc
    nota.unlink(missing_ok=True)
    return f"{anio} guardado con el Observatorio del {fecha}: {sum(map(sum, casos.values()))} casos"


def cierre_desde(anio: int) -> date:
    return fechas_se(anio, den_archivo.semanas_del(anio))[1] + timedelta(days=den_archivo.CIERRE_DIAS)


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
        cisterna = agua["Camión - cisterna u otro similar"]
        # Las preguntas sobre días y horas se hicieron a quien tiene red o pilón: las cuatro partes no se repiten.
        partes = {"sinRed": viv - red - pilon - cisterna, "cisterna": cisterna, "noDiario": no_diario, "pocasHoras": pocas}
        partes |= {"guarda": sum(partes.values()), "pilon": pilon}
        out[c] = {"poblacion": sum(t["area"][c].values()), "viviendas": viv, **{k: round(100 * v / viv, 1) for k, v in partes.items()}}
    return out


def censo(carpeta: Path) -> None:
    with httpx.Client(timeout=90, follow_redirects=True, headers={"User-Agent": UA}) as cliente:
        tablas = {k: lee_tabla(pide_tabla(cliente, v)) for k, v in CONSULTAS.items()}
    d = resume(tablas)
    (carpeta / "censo.json").write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(d)} distritos, {sum(x['poblacion'] for x in d.values())} personas, {sum(x['viviendas'] for x in d.values())} viviendas")


def _cierra(o) -> None:
    print(cierre(o.archivo, datetime.now(timezone.utc).astimezone(LIMA).date()))


def _baja(o) -> None:
    o.carpeta.mkdir(parents=True, exist_ok=True)
    print("Observatorio del", observatorio(o.carpeta, o.desde, o.hasta))


def _censo(o) -> None:
    o.carpeta.mkdir(parents=True, exist_ok=True)
    censo(o.carpeta)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(required=True)
    for nombre, hace, ruta in (("observatorio", _baja, "--carpeta"), ("censo", _censo, "--carpeta"), ("cierre", _cierra, "--archivo")):
        p = sub.add_parser(nombre)
        p.add_argument(ruta, type=Path, required=True)
        p.set_defaults(hace=hace)
        if nombre == "observatorio":
            p.add_argument("--desde", type=int, default=2018)
            p.add_argument("--hasta", type=int, default=2026)
    o = ap.parse_args(argv)
    try:
        o.hace(o)
    except (FuenteCaida, FetchError, httpx.HTTPError) as exc:
        print(f"::error::den-cierre-caido: {type(exc).__name__}: {renglon(exc)[:300]}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
