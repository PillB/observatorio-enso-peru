"""Caudales de los ríos Chira y Piura, represa de Poechos y lluvia, del informe diario de quien opera el sistema: el Proyecto
Especial Chira Piura (PECHP), que publica el Gobierno Regional de Piura con un CSV por día desde 2015.

El SENAMHI dice si una estación pasó su umbral, pero no cuántos metros cúbicos lleva el río ni cuánto suelta Poechos, que es
lo que llega después a Sullana y a la desembocadura. Su lluvia tampoco es la misma: el operador mide en otros puntos.

* **Es una foto de las 07:00**, no un dato en vivo. La lluvia, el máximo y lo que entró a Poechos son de las 24 horas anteriores.
* **No lleva nivel.** El informe no trae umbrales y aquí no se pone ninguno: el color del río sigue siendo el del SENAMHI.
* **Una casilla vacía no es un cero.** El informe deja en blanco igual el día seco y el pluviómetro que nadie leyó: esa lluvia no
  sale. Un caudal en blanco sale sin dato.
* **El operador se comprueba a sí mismo:** lo que entró a Poechos menos lo que salió tiene que ser lo que cambió su volumen. El 28 de
  diciembre de 2026 no lo era (8,4 contra 1,5 hm³), y ese día lo que entró sale sin dato.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta
from typing import NamedTuple, Optional

from .ext_base import LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, hueco, indicador, no_futura

PAGINA = "https://servicios.regionpiura.gob.pe/datosh"
CLAVE = "pechp.csv"
#: 36 h desde las 07:00 del informe: hasta las 19:00 del día siguiente. No se midió a qué hora sale.
PECHP = Fuente("pechp-chira-piura", "PECHP, Gobierno Regional de Piura", "Informe hidrometeorológico diario de los ríos Chira y Piura", PAGINA,
               "Información pública (Ley N° 27806)", "observado", 36, "rios")
HORA = 7
COLUMNAS = ("FECHA", "CUENCA", "ESTACION", "UNIDAD_MEDIDA", "CAUDAL07H", "PROMEDIO24H", "MAXIMO24H", "PRECIP24H")
Clave = tuple[str, str]


class Punto(NamedTuple):
    codigo: str
    nombre: str


#: (cuenca, estación) tal como las escribe el informe → el punto. Las 27 filas fueron las mismas de 2017 a 2026.
RIOS: dict[Clave, Punto] = {
    ("PRESA EJIDOS", "PTE. SÁNCHEZ CERRO"): Punto("PECHP-SANCHEZ-CERRO", "Río Piura, puente Sánchez Cerro (Piura)"),
    ("RÍO PIURA", "TAMBOGRANDE"): Punto("PECHP-TAMBOGRANDE", "Río Piura, Tambogrande (Piura)"),
    ("RÍO PIURA", "PTE. ÑACARA"): Punto("PECHP-NACARA", "Río Piura, puente Ñácara (Piura)"),
    ("PRESA SULLANA", "RÍO CHIRA(SULLANA)"): Punto("PECHP-SULLANA", "Río Chira, Sullana (Piura)"),
    ("RÍO CHIRA", "ARDILLA"): Punto("PECHP-ARDILLA", "Río Chira, Ardilla (Piura)"),
    ("RÍO CHIRA", "EL CIRUELO"): Punto("PECHP-EL-CIRUELO", "Río Chira, El Ciruelo (Piura)"),
    ("RÍO MACARA", "PUENTE INTERNACIONAL"): Punto("PECHP-MACARA", "Río Macará, puente Internacional (Piura)"),
    ("RÍO QUIROZ", "PARAJE GRANDE"): Punto("PECHP-PARAJE-GRANDE", "Río Quiroz, Paraje Grande (Piura)"),
}
SALIDA, ENTRADA = ("SALIDA DE RESERVORIO", "TOTAL RIO CHIRA"), ("RESERVORIO POECHOS", "ENTRADA")
VOLUMEN, CAMBIO, SALE = ("RESERVORIO POECHOS", "VOLUMEN"), ("RESERVORIO POECHOS", "INCREMENTO VOL"), ("SALIDA DE RESERVORIO", "TOTAL SALIDA")
POECHOS = Punto("PECHP-POECHOS", "Represa Poechos (Piura)")
#: Dónde mide lluvia. Los que no son un río llevan el nombre de la presa, del canal o de la central.
LLUVIA: dict[Clave, Punto] = {
    **RIOS,
    ("PRESA EJIDOS", "COTE EMBALSE"): Punto("PECHP-EJIDOS", "Presa Los Ejidos (Piura)"),
    ("PUNTOS DE CONTROL CD", "CHECK(KM 29+900)"): Punto("PECHP-CANAL-KM29", "Canal de derivación, km 29+900 (Piura)"),
    ("PUNTOS DE CONTROL CD", "CURUMUY"): Punto("PECHP-CURUMUY", "Curumuy (Piura)"),
    ("SALIDA DE RESERVORIO", "RÍO CHIRA - ALIVIADERO"): POECHOS,
}
#: Unidad que debe traer cada fila de la que sale una cifra: otra unidad es otro dato.
UNIDADES = {**dict.fromkeys((*RIOS, SALIDA, ENTRADA, SALE), "m3/s"), VOLUMEN: "mmc", CAMBIO: "mmc"}
#: Topes puestos por nosotros, muy por encima de lo visto en los informes leídos (4200 m³/s, 330 hm³ y 188 mm): más que esto es una cifra mal escrita.
TOPE = {"m3/s": 15_000, "mmc": 1_000, "mm": 800}
#: Lo que pueden diferir entrada menos salida y el cambio de volumen, en hm³. En 19 de los 20 informes leídos que traen los tres datos difieren en menos de 0,1.
DESCUADRE = 1.0
HM3_POR_M3S = 0.0864
#: Se pide el informe de hoy y, si no está, el de ayer.
DIAS = 2


def dialogo(fetcher, url: str) -> bytes:
    """El informe de hoy o, si aún no sale (404), el de ayer. Cada uno trae su fecha adentro."""
    hoy = datetime.now(LIMA).date()
    return fetcher.get([f"{url}/csv/{hoy - timedelta(days=n)}" for n in range(DIAS)], archive=False).body


DIALOGOS = {CLAVE: dialogo}


def _tabla(cuerpo: bytes) -> list[dict]:
    """Las filas del CSV, si trae las columnas de siempre y ninguna llegó cortada."""
    try:
        lector = csv.DictReader(io.StringIO(cuerpo.decode("utf-8-sig"), newline=""))
        filas, columnas = list(lector), lector.fieldnames or []
    except (UnicodeDecodeError, csv.Error) as exc:
        raise FuenteCaida("su informe no es la tabla de siempre", type(exc).__name__) from exc
    faltan = [c for c in COLUMNAS if c not in columnas]
    if faltan:
        raise FuenteCaida("su informe cambió de columnas", f"faltan {faltan}")
    if any(None in f.values() or None in f for f in filas):
        raise FuenteCaida("su informe llegó cortado")
    return filas


def _filas(cuerpo: bytes) -> dict[Clave, dict]:
    out: dict[Clave, dict] = {}
    for f in _tabla(cuerpo):
        clave = (f["CUENCA"].strip(), f["ESTACION"].strip())
        if out.setdefault(clave, f) != f:
            raise FuenteCaida("su informe trae dos veces la misma estación", repr(clave)[:80])
    return out


def _fecha(filas: dict[Clave, dict]) -> date:
    fechas = {f["FECHA"].strip() for f in filas.values()}
    if len(fechas) != 1:
        raise FuenteCaida("su informe está vacío o mezcla días", str(sorted(fechas))[:80])
    try:
        return datetime.strptime(fechas.pop(), "%d/%m/%Y").date()
    except ValueError as exc:
        raise FuenteCaida("la fecha de su informe no se lee", str(exc)[:80]) from exc


def _valor(texto: str, unidad: str) -> Optional[float]:
    """El número de una casilla, o ``None`` si está vacía."""
    if not texto.strip():
        return None
    try:
        v = float(texto)
    except ValueError as exc:
        raise FuenteCaida("trae una cifra que no se lee", repr(texto)[:40]) from exc
    if not abs(v) <= TOPE[unidad]:
        raise FuenteCaida("trae una cifra imposible", f"{texto[:20]} {unidad}")
    return v


class Informe:
    def __init__(self, filas: dict[Clave, dict], hora: datetime):
        self.filas, self.hora = filas, hora

    def dato(self, clave: Clave, columna: str) -> Optional[float]:
        """Lo que dice una casilla de caudal o de volumen. ``None`` si está vacía o si la fila no vino."""
        fila = self.filas.get(clave)
        if fila is None:
            return None
        if fila["UNIDAD_MEDIDA"].strip() != UNIDADES[clave]:
            raise FuenteCaida("cambió la unidad de una estación", f"{clave[1]}: {fila['UNIDAD_MEDIDA'][:20]!r}")
        v = _valor(fila[columna], UNIDADES[clave])
        if v is not None and v < 0 and clave != CAMBIO:
            raise FuenteCaida("trae un caudal o un volumen negativo", clave[1])
        return v

    def lluvia(self, clave: Clave) -> Optional[float]:
        v = _valor(self.filas[clave]["PRECIP24H"], "mm") if clave in self.filas else None
        if v is not None and v < 0:
            raise FuenteCaida("trae una lluvia negativa", clave[1])
        return v


def _donde(p: Punto) -> dict:
    return {"nivel": "estacion", "codigo": p.codigo, "nombre": p.nombre}


def _sale(inf: Informe, base: tuple, valor: Optional[float], motivo: str = "El informe de hoy no trae este dato") -> dict:
    return hueco(*base, motivo) if valor is None else indicador(*base, valor, inf.hora)


def _caudales(inf: Informe, clave: Clave, p: Punto, que: str) -> list[dict]:
    """El caudal de las 07:00 y el mayor de las 24 horas: el río pudo crecer y bajar en la noche."""
    maximo, ahora = inf.dato(clave, "MAXIMO24H"), inf.dato(clave, "CAUDAL07H")
    if None not in (maximo, ahora) and maximo < ahora:
        raise FuenteCaida("trae un máximo del día menor que el caudal de las 07:00", clave[1])
    return [_sale(inf, (f"caudal:{p.codigo}", "rios", f"{que}, a las 07:00", "m3/s", PECHP, _donde(p)), ahora),
            _sale(inf, (f"caudal-maximo:{p.codigo}", "rios", f"{que}, máximo en 24 horas", "m3/s", PECHP, _donde(p)), maximo)]


def _descuadre(inf: Informe) -> Optional[float]:
    """Hm³ que separan lo que entró menos lo que salió y lo que cambió el volumen, o ``None`` si falta alguno."""
    entra, sale, cambio = (inf.dato(k, "PROMEDIO24H") for k in (ENTRADA, SALE, CAMBIO))
    return None if None in (entra, sale, cambio) else abs((entra - sale) * HM3_POR_M3S - cambio)


def _poechos(inf: Informe) -> tuple[list[dict], list[tuple[str, str]]]:
    """Lo que suelta, lo que le entró y lo que guarda la represa, y el aviso si sus cuentas no cuadran."""
    base = ("caudal-entrada:PECHP-POECHOS", "rios", "Caudal medio que entró a la represa en 24 horas", "m3/s", PECHP, _donde(POECHOS))
    descuadre, entra = _descuadre(inf), inf.dato(ENTRADA, "PROMEDIO24H")
    avisos = []
    if descuadre is not None and descuadre > DESCUADRE:
        entra = None
        avisos = [("tablero-fila-ilegible", f"Poechos: entrada menos salida y cambio de volumen difieren en {descuadre:.1f} hm³; no se publica lo que entró")]
    motivo = "El informe se contradice: lo que entró menos lo que salió no es lo que cambió el volumen" if avisos else "El informe de hoy no trae este dato"
    volumen = ("embalse-volumen:PECHP-POECHOS", "rios", "Agua guardada en la represa", "hm³", PECHP, _donde(POECHOS))
    return [*_caudales(inf, SALIDA, POECHOS, "Caudal que la represa suelta al río Chira"), _sale(inf, base, entra, motivo),
            _sale(inf, volumen, inf.dato(VOLUMEN, "CAUDAL07H"))], avisos


def _lluvias(inf: Informe) -> list[dict]:
    medidas = [(p, inf.lluvia(clave)) for clave, p in LLUVIA.items()]
    return [indicador(f"lluvia-dia:{p.codigo}", "lluvia", "Lluvia en 24 horas, hasta las 07:00", "mm", PECHP, _donde(p), mm, inf.hora)
            for p, mm in medidas if mm is not None]


def _al_dia(filas: list[dict], hora: datetime, ahora: datetime) -> list[dict]:
    """Las mismas filas. Si el informe pasó de su plazo, atrasadas y con el día del que son."""
    if ahora - hora > timedelta(hours=PECHP.max_horas):
        tarde = {"estado": "atrasado", "motivo": f"El PECHP no publica un informe más nuevo que el del {hora.astimezone(LIMA):%d/%m}"}
        return [{**i, **tarde} if i["estado"] == "vigente" else i for i in filas]
    return filas


def lee(ctx: Contexto) -> Lectura:
    filas = _filas(ctx.pedir(CLAVE, PAGINA))
    dia = _fecha(filas)
    hora = no_futura(datetime(dia.year, dia.month, dia.day, HORA, tzinfo=LIMA).astimezone(UTC), ctx.ahora)
    inf = Informe(filas, hora)
    rios = [i for clave, p in RIOS.items() for i in _caudales(inf, clave, p, "Caudal")]
    if all(i["valor"] is None for i in rios):
        raise FuenteCaida("su informe no trae el caudal de ningún río")
    poechos, avisos = _poechos(inf)
    lluvias = _lluvias(inf)
    leidos = sum(i["valor"] is not None for i in rios if i["id"].startswith("caudal:"))
    detalle = f"Informe del {dia:%d/%m} a las 07:00: caudal en {leidos} de {len(RIOS)} puntos y lluvia en {len(lluvias)} de {len(LLUVIA)}. Donde no hay lluvia anotada no se sabe si no llovió o no se midió"
    return Lectura(_al_dia([*rios, *poechos, *lluvias], hora, ctx.ahora), hora, (len(RIOS), leidos), detalle, avisos)


LECTORES = [(PECHP, lee)]
