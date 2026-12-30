"""Lluvia, ríos, embalses y quebradas del SENAMHI para el tablero, leídos de su GeoServer (IDESEP).

Cada lector recibe un ``Contexto`` y devuelve una ``Lectura``; las trampas de cada capa están medidas en
``docs/tablero/externo.md``. Dos reglas valen para todas:

* Una capa de inventario (estaciones, embalses, tramos) con cero elementos no es «todo normal»: es una capa rota.
  Una capa de avisos con cero elementos sí es normal.
* El campo ``control`` de los umbrales mide atraso, no peligro: aquí se compara la lluvia con su umbral.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from operator import itemgetter
from typing import Callable, Iterable, Optional

from .. import senamhi_idesep as idesep
from ..avisos_cerrados import SHARE
from ..geo import gazetteer, key
from ..zonas import by_unit
from . import ext_autodema, ext_avisos_dias
from .ext_base import (LIMA, PERU, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, codigo_distrito,
                       departamentos, desde_iso, dia_lima, dicho_de, distritos, elementos, fila_a_fila, horas, hueco,
                       indicador, iso, nivel, no_futura, numero, provincias)

OWS = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json"
LICENCIA = "Información pública (Ley N° 27806)"
#: La misma capa en un mapa que se abre desde cualquier país: al tocar un punto muestra sus valores. Las páginas de
#: ``www.senamhi.gob.pe`` y ``observatorio.senamhi.gob.pe`` no responden fuera del Perú.
MAPA = "https://idesep.senamhi.gob.pe/geoserver/wms/reflect?format=application/openlayers&layers="


def _capa(nombre: str, campos: str) -> str:
    return f"{OWS}&typeName={nombre}&propertyName={campos}"


def _mapa(url: str) -> str:
    """La página para una persona de una capa que el robot lee como datos."""
    return MAPA + url.split("&typeName=")[1].split("&")[0] if "&typeName=" in url else url


def _fuente(id_: str, producto: str, url: str, clase: str, max_horas: float, dimension: str) -> Fuente:
    return Fuente(id_, "SENAMHI", producto, _mapa(url), LICENCIA, clase, max_horas, dimension)


# --- 1. Avisos meteorológicos de lluvia por provincia ----------------------------------------------------------------------

AVISOS = _fuente("senamhi-avisos", "Avisos meteorológicos de lluvia, mapa de hoy", idesep.PAGE, "aviso", 3, "lluvia")
#: Fenómenos (``cod_fen``) que no son lluvia: se citan en el detalle y no colorean la dimensión «lluvia». Un código que
#: no está en ninguna de las dos listas cuenta como lluvia (el error ruidoso) y se avisa.
LLUVIA, OTROS = {"1", "2", "3"}, {"5": "temperatura", "7": "friaje", "10": "viento"}
#: El 7 es friaje: lo llevan los avisos 459 y 460, del 8 y el 9 de noviembre de 2026 en Madre de Dios, cuando llegó el decimoquinto del año.
#: Se miran los 15 números anteriores al último conocido (unos diez días de avisos) y los 5 siguientes al último hallado.
ATRAS, ADELANTE = 15, 5
#: Los últimos números se vuelven a pedir siempre: prueban que la capa sigue contestando avisos que ya se vieron.
TESTIGOS = 3
#: Números que faltan en la cuenta de la temporada y se leen en cada corrida, después de los que rigen hoy.
PENDIENTES_POR_CORRIDA = 10
#: Sin un aviso nuevo en 7 días, en temporada de lluvias, la capa probablemente dejó de actualizarse.
SILENCIO_HORAS = 7 * 24
_QRY = re.compile(r"viewparams=qry:(\d+)_(\d+)_(\d+)")


def clave_aviso(url: str) -> str:
    num, k, anio = _QRY.search(url).groups()
    return f"avisos/{anio}-{num}-{k}" + ("-geom" if "geom" in url.split("propertyName=")[1].split("&")[0] else "")


class _Avisos:
    """Los avisos de un año: cuáles existen y sus mapas. Guarda los terminados para no volver a pedirlos."""

    def __init__(self, ctx: Contexto, anio: int):
        self.ctx, self.anio = ctx, anio
        memoria = ctx.estado.setdefault("avisos", {}).setdefault(str(anio), {"ultimo": 0, "fin": {}})
        self.memoria = memoria
        self.vivos: dict[int, list[dict]] = {}

    def pedir(self, url: str) -> bytes:
        """La respuesta, si es una colección legible: un error del servidor no es «ese aviso no existe»."""
        clave = clave_aviso(url)
        cuerpo = self.ctx.pedir(clave, url)
        self.ctx.capas[clave] = elementos(cuerpo, clave)
        return cuerpo

    def mapas(self, num: int) -> list[dict]:
        maps, porque = idesep.read_maps(self.pedir, num, self.anio)
        if not maps and self.existe(num):
            raise FuenteCaida(f"aviso {num}-{self.anio}: existe, pero su mapa no se lee ({porque})")
        raros = sorted({u for m in maps for u in m["unread"]})
        if raros or any(m["from"] is None or m["until"] is None for m in maps):
            raise FuenteCaida(f"aviso {num}-{self.anio}: nivel u hora ilegible ({raros or 'sin horas'})")
        return maps

    def existe(self, num: int) -> bool:
        url = idesep.map_url(num, self.anio, 1, geometry=False)
        return bool(self.ctx.elementos(clave_aviso(url), url))

    def primer_ultimo(self) -> int:
        """Sin memoria, el último número por saltos y mitades: unas veinte preguntas en vez de cientos. Un hueco en la
        numeración puede dejarlo corto; ``leer`` sigue desde ahí hacia adelante."""
        alto = 1
        while self.existe(alto) or self.existe(alto + 1):
            alto *= 2
        bajo = alto // 2
        while alto - bajo > 1:
            medio = (alto + bajo) // 2
            bajo, alto = (medio, alto) if self.existe(medio) or self.existe(medio + 1) else (bajo, medio)
        return bajo

    def _terminado(self, num: int, ultimo: int) -> bool:
        fin = self.memoria["fin"].get(str(num))
        return bool(fin) and num <= ultimo - TESTIGOS and desde_iso(fin) < self.ctx.ahora and ext_avisos_dias.anotado(self.ctx.estado, self.anio, num)

    def _guarda(self, num: int, maps: list[dict]) -> None:
        self.vivos[num] = maps
        self.memoria["fin"][str(num)] = iso(max(m["until"] for m in maps))
        self.anota(num, maps)

    def anota(self, num: int, maps: list[dict]) -> None:
        """Junto con ``fin``: si la lectura se cae en un número posterior, este no se vuelve a pedir y se perdería de la cuenta."""
        ext_avisos_dias.anota(self.ctx.estado, self.anio, num, [m for m in maps if m["fen"] not in OTROS])

    def leer(self) -> dict[int, list[dict]]:
        conocido = self.memoria["ultimo"]
        ultimo = conocido or self.primer_ultimo()
        num = max(1, ultimo - ATRAS)
        while num <= ultimo + ADELANTE:
            if not self._terminado(num, ultimo) and (maps := self.mapas(num)):
                self._guarda(num, maps)
                ultimo = max(ultimo, num)
            num += 1
        if conocido and not self.vivos:
            raise FuenteCaida(f"la capa ya no devuelve los avisos conocidos de {self.anio} (último: {ultimo})")
        self.memoria["ultimo"] = ultimo if self.vivos else 0
        self.memoria["fin"] = {k: v for k, v in self.memoria["fin"].items() if int(k) >= ultimo - ATRAS}
        return self.vivos


def _anios(ahora: datetime) -> list[int]:
    """El año en curso y, cerca del 1 de enero, el otro: el número vuelve a 1 y los avisos del año que termina siguen
    vigentes varios días."""
    return sorted({(ahora + timedelta(days=d)).astimezone(LIMA).year for d in (-10, 1)})


def mapa_de_hoy(maps: list[dict], ahora: datetime) -> Optional[dict]:
    """El mapa cuyo día contiene la hora dada. El de mañana no colorea hoy."""
    return next((m for m in maps if m["from"] <= ahora < m["until"] + timedelta(seconds=1)), None)


def _separa(ctx: Contexto) -> tuple[list[tuple], list[tuple], datetime]:
    """(avisos de lluvia con mapa de hoy, otros vigentes, hora hasta la que llega el aviso más nuevo). Los de lluvia van también si
    el SENAMHI cerró el mapa de hoy: cuáles cuentan lo decide ``_rigen``. Los demás, que aquí no pintan nada, solo si rigen."""
    lluvia, otros, fines = [], [], []
    for anio in _anios(ctx.ahora):
        lector = _Avisos(ctx, anio)
        for num, maps in lector.leer().items():
            fines.append(max(m["until"] for m in maps))
            hoy = mapa_de_hoy(maps, ctx.ahora)
            if hoy and not (hoy["closed"] and hoy["fen"] in OTROS):
                (otros if hoy["fen"] in OTROS else lluvia).append((anio, num, hoy))
    if not fines:
        raise FuenteCaida(f"no se encontró ningún aviso de {' ni de '.join(map(str, _anios(ctx.ahora)))} en la capa")
    return lluvia, otros, max(fines)


def _zona(ctx: Contexto, anio: int, num: int, hoy: dict) -> dict[str, int]:
    """Distrito → nivel (1 a 3) que le da hoy ese aviso."""
    if not any(hoy["ranks"]):
        return {}
    zonas = idesep.zones_of(lambda u: ctx.pedir(clave_aviso(u), u), num, anio, hoy["k"])
    if not zonas:
        raise FuenteCaida(f"no se pudo leer la zona del aviso {num}-{anio}, mapa {hoy['k']}")
    return zonas


def _cerrado(aviso: tuple, zonas: dict[str, int], dibujos: list[tuple]) -> bool:
    """¿El SENAMHI canceló el mapa de hoy, o lo reemplazó y se ve el que lo reemplaza? Con la misma regla que el sitio
    (``avisos_cerrados``): un aviso posterior, del mismo fenómeno, que cubre al menos la mitad de sus distritos, aunque a ese también
    lo hayan cerrado después."""
    anio, num, hoy = aviso
    if hoy["closed"] != "replaced":
        return hoy["closed"] == "cancelled"
    return not zonas or any((a, n) > (anio, num) and m["fen"] == hoy["fen"] and len(zonas.keys() & z.keys()) >= SHARE * len(zonas)
                            for (a, n, m), z in dibujos)


def _rigen(ctx: Contexto, avisos: list[tuple]) -> tuple[list[tuple], dict[str, int]]:
    """(los avisos que rigen hoy, distrito → el nivel más alto, 1 a 3, que le da alguno de ellos)."""
    dibujos = [(aviso, _zona(ctx, *aviso)) for aviso in avisos]
    quedan = [(aviso, zonas) for aviso, zonas in dibujos if not _cerrado(aviso, zonas, dibujos)]
    total: dict[str, int] = {}
    for _, zonas in quedan:
        for codigo, rango in zonas.items():
            total[codigo] = max(total.get(codigo, 0), rango)
    return [aviso for aviso, _ in quedan], total


def _nivel_aviso(rango: int) -> dict:
    n = nivel("aviso", f"Nivel {rango + 1}")
    return n if rango else {**n, "texto": "Sin aviso de lluvia"}


def _detalle_avisos(lluvia: list[tuple], otros: list[tuple]) -> str:
    texto = "Avisos de lluvia vigentes: " + (", ".join(f"N° {n}" for _, n, _ in lluvia) or "ninguno")
    fuera = ", ".join(f"N° {n} ({OTROS[m['fen']]})" for _, n, m in otros)
    return texto + (f". Vigentes que no son de lluvia: {fuera}" if fuera else "")


NOMBRE_AVISO = "Aviso de lluvia vigente hoy"


def _lugares(por_lugar: dict[str, int]) -> list[str]:
    """Los 25 departamentos y las provincias de los que tienen algún aviso. Si un departamento está sin aviso, todas sus
    provincias lo están: repetirlo en cada una no agrega nada."""
    return departamentos() + [p for p in provincias() if por_lugar.get(p[:2])]


def _distintos(niveles: dict[str, int], por_lugar: dict[str, int]) -> dict[str, int]:
    """Los distritos cuyo nivel no es el de su provincia, que lleva el más alto de los suyos: el 24 de diciembre de 2026
    Chiclayo distrito estaba en amarillo y su provincia en rojo. Un distrito que no figura tiene el de su provincia."""
    todos = {d: niveles.get(d, 0) for d in distritos() if por_lugar.get(d[:4])}
    return {d: n for d, n in todos.items() if n != por_lugar[d[:4]]}


def _faltan(ctx: Contexto, anio: int, ultimo_anio: bool) -> list[int]:
    """Los números de ese año que faltan en la cuenta. Si se perdió la memoria de un año que ya terminó, antes se busca su último."""
    lector = _Avisos(ctx, anio)
    if not ultimo_anio and not lector.memoria["ultimo"]:
        lector.leer()
        if not lector.memoria["ultimo"]:
            raise FuenteCaida(f"no se encontró ningún aviso de {anio}")
    return ext_avisos_dias.pendientes(ctx.estado, anio, lector.memoria["ultimo"])


def _completa(ctx: Contexto) -> list[tuple[str, str]]:
    """Lee los avisos que faltan en la cuenta de la temporada y, si ya no falta ninguno, la actualiza. Una falla aquí no toca los de hoy."""
    este = ctx.ahora.astimezone(LIMA).year
    try:
        faltan = [(anio, num) for anio in range(ext_avisos_dias.INICIO.year, este + 1) for num in _faltan(ctx, anio, anio == este)]
        for anio, num in faltan[:PENDIENTES_POR_CORRIDA]:
            lector = _Avisos(ctx, anio)
            lector.anota(num, lector.mapas(num))
    except FuenteCaida as exc:
        return [("tablero-avisos-sin-contar", f"la cuenta desde noviembre no se actualiza: {exc}")]
    if quedan := faltan[PENDIENTES_POR_CORRIDA:]:
        return [("tablero-avisos-sin-contar", f"la cuenta desde noviembre no se actualiza: faltan leer {len(quedan)} avisos")]
    ext_avisos_dias.suma(ctx.estado, ctx.ahora)
    return []


def _cuantos(ctx: Contexto, lluvia: list[tuple], motivo: Optional[str]) -> dict:
    """La fila del país: cuántos rigen hoy, sin color propio. Lo sumado desde noviembre se le agrega al final (``ext_avisos_dias``)."""
    return indicador(ext_avisos_dias.FILA, "lluvia", "Avisos de lluvia vigentes", "avisos", AVISOS, dict(PERU), len(lluvia), ctx.ahora, atrasado=motivo)


def avisos(ctx: Contexto) -> Lectura:
    lluvia, otros, fin = _separa(ctx)
    lluvia, niveles = _rigen(ctx, lluvia)
    por_lugar = {**by_unit(niveles, 2), **by_unit(niveles, 4)}
    finos = _distintos(niveles, por_lugar)
    por_lugar.update(finos)
    silencio = horas(ctx.ahora, fin) > SILENCIO_HORAS
    motivo = "El SENAMHI no publica un aviso nuevo hace más de 7 días: puede que la capa no se actualice" if silencio else None
    filas = [indicador(f"aviso-lluvia:{c}", "lluvia", NOMBRE_AVISO, "nivel", AVISOS, ambito(c), por_lugar.get(c, 0) + 1,
                       ctx.ahora, nivel_=_nivel_aviso(por_lugar.get(c, 0)), atrasado=motivo)
             for c in [*_lugares(por_lugar), *finos]] + [_cuantos(ctx, lluvia, motivo)]
    raros = sorted({m["fen"] for _, _, m in lluvia} - LLUVIA)
    dicho = [("tablero-fenomeno-nuevo", f"cod_fen sin clasificar, contado como lluvia: {raros}")] if raros else []
    solos = [f"{num}-{anio}" for anio, num, m in lluvia if m["closed"]]
    dicho += [("tablero-reemplazo-sin-ver", f"reemplazado, y no se ve el aviso nuevo; sigue contando: {solos}")] if solos else []
    return Lectura(filas, ctx.ahora, detalle=_detalle_avisos(lluvia, otros), avisos=dicho + _completa(ctx))


# --- 2. Estaciones con umbral de lluvia -----------------------------------------------------------------------------------

UMBRALES_URL = _capa("g_umbrales:umbrales_precipitacion",
                     "nombre,pp,umbral,pp_acum,umb_acum,hora,fecha,departamento,provincia,distrito,control")
#: 3 h: la lectura viene por hora cerrada (hasta 1 h) y el tablero la vuelve a leer cada hora y media, más lo que tarda la corrida. Con 2 h
#: vencía en cada vuelta sin que nada fallara. Cuándo una estación cuenta como muda es otra cosa, y sigue en ``HORAS_ESTACION``.
UMBRALES = _fuente("senamhi-umbrales", "Umbrales de precipitación por estación", UMBRALES_URL, "observado", 3, "lluvia")
HORAS_ESTACION = 2
#: Una lluvia horaria o acumulada fuera de este rango es una falla del sensor (récord mundial en 24 h: 1825 mm, OMM).
MM_POSIBLES = (0, 1825)


def _codigo(p: dict) -> str:
    """El código de la estación o del embalse, que viene en el identificador del elemento. Sin él, dos se confundirían."""
    codigo = p["_id"].rsplit(".", 1)[-1]
    if not codigo:
        raise FuenteCaida("la capa ya no trae el identificador de cada elemento")
    return codigo


def _hora_umbral(p: dict) -> datetime:
    """``fecha`` «24/12/2026» y ``hora`` «09:00:00», en hora de Lima (medido: a las 10:08 decía 09:00 y 10:00)."""
    try:
        d = datetime.strptime(f"{campo(p, 'fecha')} {campo(p, 'hora')}", "%d/%m/%Y %H:%M:%S")
    except ValueError as exc:
        raise FuenteCaida(f"umbrales: hora ilegible {p.get('fecha')!r} {p.get('hora')!r}") from exc
    return d.replace(tzinfo=LIMA)


def _mm(p: dict, clave: str) -> Optional[float]:
    v = campo(p, clave)
    if v is None:
        return None
    v = numero(v, f"umbrales, {clave}")
    return v if MM_POSIBLES[0] <= v <= MM_POSIBLES[1] else None


def superada(p: dict) -> Optional[bool]:
    """Si la lluvia de la hora o la acumulada llegó a su umbral. ``None``: no hay ningún par completo que comparar."""
    pares = [(_mm(p, "pp"), _mm(p, "umbral")), (_mm(p, "pp_acum"), _mm(p, "umb_acum"))]
    completos = [(a, u) for a, u in pares if a is not None and u]
    return any(round(a, 6) >= round(u, 6) for a, u in completos) if completos else None


def _estacion_umbral(p: dict, ahora: datetime) -> dict:
    hora, pasa = no_futura(_hora_umbral(p), ahora), superada(p)
    al_dia = pasa is not None and horas(ahora, hora) <= HORAS_ESTACION
    return {"p": p, "hora": hora, "pasa": bool(pasa), "al_dia": al_dia, "dep": codigo_dep(campo(p, "departamento"))}


NOMBRE_UMBRAL = "Estaciones que llegaron a su umbral de lluvia (de la hora o acumulado)"


def _umbral_en(codigo: str, filas: list[dict]) -> dict:
    al_dia = [f for f in filas if f["al_dia"]]
    base = (f"umbral-lluvia:{codigo}", "lluvia", NOMBRE_UMBRAL, "estaciones", UMBRALES, ambito(codigo))
    if not filas:
        return hueco(*base, "Esta capa del SENAMHI no tiene estaciones aquí")
    if not al_dia:
        return hueco(*base, f"Sus {len(filas)} estaciones tienen más de 2 h de atraso o no traen lectura")
    return indicador(*base, sum(f["pasa"] for f in al_dia), max(f["hora"] for f in al_dia), denominador=len(al_dia))


def _nombre_id(p: dict) -> str:
    from ..textnorm import fold

    lugar = f"{campo(p, 'nombre')} {campo(p, 'distrito')}"
    return re.sub(r"[^A-Z0-9]+", "-", fold(lugar).upper()).strip("-")


def _estacion_superada(f: dict) -> dict:
    p = f["p"]
    donde = {"nivel": "estacion", "codigo": _nombre_id(p), "nombre": f"{p['nombre'].title()} ({p['departamento'].title()})"}
    nombre = f"Lluvia acumulada; umbral {p['umb_acum']:g} mm (última hora {p['pp']:g} de {p['umbral']:g} mm)"
    tarde = None if f["al_dia"] else "Llegó a su umbral y dejó de transmitir hace más de 2 h"
    return indicador(f"umbral-estacion:{donde['codigo']}", "lluvia", nombre, "mm", UMBRALES, donde, p["pp_acum"], f["hora"],
                     atrasado=tarde)


def _agrupa(filas: list[dict]) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for f in filas:
        out[f["dep"]].append(f)
    return out


def _con_mm(f: dict) -> bool:
    return f["pasa"] and None not in (f["p"]["pp"], f["p"]["pp_acum"])


def _detalle_umbrales(filas: list[dict], total: int) -> str:
    texto = f"{sum(f['al_dia'] for f in filas)} de {total} estaciones al día"
    mudas = sum(f["pasa"] and not f["al_dia"] for f in filas)
    return texto + (f"; {mudas} de las atrasadas habían llegado a su umbral en su última lectura" if mudas else "")


def umbrales(ctx: Contexto) -> Lectura:
    filas, malas = fila_a_fila(ctx.elementos("umbrales", UMBRALES_URL), lambda p: _estacion_umbral(p, ctx.ahora), "umbrales")
    if not filas:
        raise FuenteCaida("la capa de umbrales llegó sin ninguna estación")
    por_dep = _agrupa(filas)
    al_dia = [f for f in filas if f["al_dia"]]
    salida = [_umbral_en("PE", filas), *(_umbral_en(c, por_dep[c]) for c in departamentos())]
    salida.append(indicador("umbral-lluvia-atrasadas:PE", "lluvia", "Estaciones de lluvia con más de 2 h de atraso",
                            "estaciones", UMBRALES, dict(PERU), len(filas) - len(al_dia), ctx.ahora, denominador=len(filas)))
    salida += map(_estacion_superada, filter(_con_mm, filas))
    return Lectura(salida, max(f["hora"] for f in al_dia or filas), (len(filas) + len(malas), len(al_dia)),
                   _detalle_umbrales(filas, len(filas) + len(malas)), dicho_de(malas, "umbrales"))


# --- 3. Estaciones de río ---------------------------------------------------------------------------------------------------

RIOS_URL = _capa("g_dbphisis:estaciones_monitoreo",
                 "nom_estacion,fecha_hora,nivel,estado,nom_departamento,nom_provincia,nom_distrito,nom_cuenca,variable")
#: 26 h: las estaciones convencionales que se leen una vez al día, a las 06:00 de Lima, más dos horas de margen.
RIOS = _fuente("senamhi-rios", "Estaciones hidrológicas y su umbral", RIOS_URL, "observado", 26, "rios")
MARGEN, AUTOMATICA, RECUERDA = 2.0, 3.0, 8
_AUTOMATICA = re.compile(r"[0-9A-F]{8}")


def max_atraso(codigo: str, lecturas: list[str]) -> float:
    """Horas que una estación puede callar sin estar atrasada: el mayor intervalo entre sus lecturas vistas, más un
    margen, sin pasar de un día. Con menos de 4 intervalos vistos se usa su tipo: las automáticas llevan un código de
    transmisor de 8 cifras hexadecimales y envían cada hora; las convencionales las lee una persona."""
    horas_ = sorted(desde_iso(x) for x in lecturas)
    huecos = [horas(b, a) for a, b in zip(horas_, horas_[1:])]
    if len(huecos) >= 4:
        return min(max(huecos) + MARGEN, RIOS.max_horas)
    return AUTOMATICA if _AUTOMATICA.fullmatch(codigo) else RIOS.max_horas


def _anota(ctx: Contexto, codigo: str, hora: datetime) -> list[str]:
    memoria = ctx.estado.setdefault("lecturas", {})
    memoria[codigo] = sorted({*memoria.get(codigo, []), iso(hora)})[-RECUERDA:]
    return memoria[codigo]


SIN_LECTURA = "el SENAMHI la lista sin ninguna lectura"


def _rio(ctx: Contexto, p: dict) -> dict:
    if campo(p, "fecha_hora") is None:
        raise FuenteCaida(SIN_LECTURA)
    codigo, hora = _codigo(p), no_futura(desde_iso(campo(p, "fecha_hora")), ctx.ahora)
    limite = max_atraso(codigo, _anota(ctx, codigo, hora))
    return {"codigo": codigo, "p": p, "hora": hora, "nivel": nivel("estacion", campo(p, "nivel")),
            "dep": codigo_dep(campo(p, "nom_departamento")), "cuenca": campo(p, "nom_cuenca"), "al_dia": horas(ctx.ahora, hora) <= limite}


def _estacion_rio(f: dict) -> dict:
    p = f["p"]
    donde = {"nivel": "estacion", "codigo": f["codigo"], "nombre": f"{p['nom_estacion'].strip().title()} ({ambito(f['dep'])['nombre']})"}
    tarde = None if f["al_dia"] else "La estación no envía lecturas al ritmo que acostumbra"
    return indicador(f"rio-estacion:{f['codigo']}", "rios", "Umbral del río en la estación", "nivel", RIOS, donde,
                     p["nivel"], f["hora"], nivel_=f["nivel"], atrasado=tarde)


#: Una estación que calló hace menos de esto cuenta con su último nivel: una crecida es lo que las deja mudas.
HORAS_MUDA = 72


def _mudas(filas: list[dict], ahora: datetime) -> list[dict]:
    """Las que callaron hace poco estando sobre su umbral."""
    return [f for f in filas if not f["al_dia"] and f["nivel"]["rango"] and 0 <= horas(ahora, f["hora"]) <= HORAS_MUDA]


#: Departamento sin estaciones propias → los ríos que llegan a él y sus cuencas en la capa. Solo aguas abajo: Pasco, donde
#: nacen los ríos, no entra, porque una estación de Huánuco o de Junín no dice cómo está el río más arriba.
AGUAS_ARRIBA = {"07": ("del Rímac y del Chillón, que llegan al Callao,", {"Cuenca Rímac", "Cuenca Chillón"})}


def _rios_de(codigo: str, filas: list[dict], por_dep: dict[str, list[dict]], ahora: datetime) -> dict:
    """La fila de un departamento con sus estaciones o, si no tiene, con las de los ríos que bajan a él."""
    de, cuencas = AGUAS_ARRIBA.get(codigo, ("", set()))
    vecinas = [f for f in filas if f["cuenca"] in cuencas]
    if por_dep[codigo] or not vecinas:
        return _rios_en(codigo, por_dep[codigo], ahora)
    return _rios_en(codigo, vecinas, ahora, f"Estaciones de río {de} sobre su umbral")


def _nivel_contado(peor: dict, niveles: Iterable[dict]) -> dict:
    """El nivel de una fila que cuenta lugares: el color es el del peor y el texto dice cuántos hay en cada nivel. Con solo el del
    peor, «Nivel 4 (rojo). 738 distritos» se leía como 738 en rojo, y eran 152 (29-12-2026)."""
    hay = Counter((n["rango"], n["texto"]) for n in niveles if n["rango"])
    dice = [f"{cuantos} en {texto[0].lower()}{texto[1:]}" for (_, texto), cuantos in sorted(hay.items(), reverse=True)]
    return {**peor, "texto": ", ".join(dice)} if dice else peor


def _rios_en(codigo: str, filas: list[dict], ahora: datetime, nombre: str = "Estaciones de río sobre su umbral") -> dict:
    base = (f"rio-umbral:{codigo}", "rios", nombre, "estaciones", RIOS, ambito(codigo))
    miden = [f for f in filas if f["al_dia"] and f["nivel"]["rango"] is not None]
    mudas = _mudas(filas, ahora)
    if not filas:
        return hueco(*base, "El SENAMHI no tiene estaciones de río aquí")
    if not miden and not mudas:
        return hueco(*base, f"Sus {len(filas)} estaciones están atrasadas o inactivas")
    peor = max(miden + mudas, key=lambda f: f["nivel"]["rango"])
    # Si el nivel más alto es el de una que calló, se mantiene y se dice: sin ella, el departamento bajaría de color.
    dicho = f"Estaciones que dejaron de transmitir estando sobre su umbral: {len(mudas)}" if peor in mudas else None
    return indicador(*base, sum(f["nivel"]["rango"] > 0 for f in miden + mudas), max(f["hora"] for f in miden + mudas),
                     denominador=len(miden + mudas), nivel_=_nivel_contado(peor["nivel"], map(itemgetter("nivel"), miden + mudas)), atrasado=dicho)


def _rio_ilegible(p: dict, motivo: str) -> dict:
    codigo = _codigo(p)
    donde = {"nivel": "estacion", "codigo": codigo, "nombre": str(p.get("nom_estacion") or codigo).strip().title()}
    return hueco(f"rio-estacion:{codigo}", "rios", "Umbral del río en la estación", "nivel", RIOS, donde, f"La estación {motivo}"
                 if motivo.startswith("llegó") else f"{motivo[0].upper()}{motivo[1:]}" if motivo == SIN_LECTURA else f"No se pudo leer: {motivo}")


def rios(ctx: Contexto) -> Lectura:
    filas, malas = fila_a_fila(ctx.elementos("estaciones", RIOS_URL), lambda p: _rio(ctx, p), "estaciones de río")
    if not filas:
        raise FuenteCaida("la capa de estaciones de río llegó vacía")
    por_dep = _agrupa(filas)
    al_dia, mudas = sum(f["al_dia"] for f in filas), len(_mudas(filas, ctx.ahora))
    salida = [_rios_en("PE", filas, ctx.ahora), *(_rios_de(c, filas, por_dep, ctx.ahora) for c in departamentos()),
              *map(_estacion_rio, filas), *(_rio_ilegible(*m) for m in malas if m[0]["_id"])]
    total = len(filas) + len(malas)
    detalle = f"{al_dia} de {total} estaciones al día" + (f"; {mudas} callaron sobre su umbral" if mudas else "")
    return Lectura(salida, max(f["hora"] for f in filas), (total, al_dia), detalle, dicho_de(malas, "estaciones de río"))


# --- 4. Embalses ------------------------------------------------------------------------------------------------------------

EMBALSES_URL = _capa("g_dbphisis:reservorios", "nom_reservorio,nom_departamento,fecha,porcentaje")
#: 7 días: en la capa del 24 de diciembre, 21 de 24 embalses tenían dato de los últimos 7 días y otros, de 9 a 42.
EMBALSES = _fuente("senamhi-embalses", "Llenado de embalses", EMBALSES_URL, "observado", 7 * 24,
                   "agua")


def _donde_embalse(p: dict) -> dict:
    codigo = re.sub(r"[^A-Za-z0-9_-]+", "-", _codigo(p))
    return {"nivel": "punto", "codigo": codigo,
            "nombre": f"{campo(p, 'nom_reservorio').title()} ({ambito(codigo_dep(campo(p, 'nom_departamento')))['nombre']})"}


def _base_embalse(p: dict) -> tuple:
    donde = _donde_embalse(p)
    return f"embalse:{donde['codigo']}", "agua", "Llenado del embalse", "%", EMBALSES, donde


#: Embalses sin otra fuente pública que un programa pueda leer desde fuera del Perú, buscada el 28-12-2026
#: (``docs/tablero/externo.md``, «Embalses»). Uno nuevo que se atrase no lleva esta frase: no se ha buscado.
SIN_OTRA_FUENTE = {"C_SIS001", "S_JAR001", "S_LAG001"}


def _tarde_embalse(codigo: str, dia: datetime) -> str:
    dicho = f"El SENAMHI no actualiza este embalse desde el {dia.astimezone(LIMA):%d/%m}"
    return dicho + ("; no encontramos otra fuente pública con un dato más nuevo" if codigo in SIN_OTRA_FUENTE else "")


def _embalse(p: dict, ahora: datetime) -> dict:
    lleno, dia = numero(campo(p, "porcentaje"), "porcentaje"), dia_lima(campo(p, "fecha"))
    if not 0 <= lleno <= 130:
        raise FuenteCaida(f"dice {lleno} % de llenado")
    tarde = _tarde_embalse(_donde_embalse(p)["codigo"], dia) if horas(ahora, dia) > EMBALSES.max_horas else None
    return indicador(*_base_embalse(p), lleno, dia, atrasado=tarde)


def _dias_embalses(ctx: Contexto) -> dict[str, datetime]:
    """Código → día del dato en la capa. Vacío si no se pudo leer: rige entonces el dato de quien opera el embalse."""
    try:
        filas = fila_a_fila(ctx.elementos("embalses", EMBALSES_URL), lambda p: _embalse(p, ctx.ahora), "embalses")[0]
    except FuenteCaida:
        return {}
    return {f["ambito"]["codigo"]: desde_iso(f["datosHasta"]) for f in filas}


def _mas_nuevo(del_operador: dict[str, datetime], f: dict) -> bool:
    """¿Quien opera el embalse ya dio un dato igual de nuevo o más? Su fila reemplaza a esta."""
    dia = del_operador.get(f["ambito"]["codigo"])
    return dia is not None and dia >= desde_iso(f["datosHasta"])


def _sin_los_del_operador(suyos: dict[str, datetime], filas: list[dict], malas: list[tuple]) -> tuple[list[dict], list[tuple]]:
    return ([f for f in filas if not _mas_nuevo(suyos, f)],
            [m for m in malas if not m[0]["_id"] or _donde_embalse(m[0])["codigo"] not in suyos])


def embalses(ctx: Contexto) -> Lectura:
    filas, malas = fila_a_fila(ctx.elementos("embalses", EMBALSES_URL), lambda p: _embalse(p, ctx.ahora), "embalses")
    if not filas:
        raise FuenteCaida("la capa de embalses llegó vacía")
    hasta = max(desde_iso(f["datosHasta"]) for f in filas)
    filas, malas = _sin_los_del_operador(ext_autodema.dias(ctx), filas, malas)
    al_dia = sum(f["estado"] == "vigente" for f in filas)
    huecos = [hueco(*_base_embalse(p), f"No se pudo leer: {motivo}") for p, motivo in malas if p["_id"]]
    return Lectura(filas + huecos, hasta, (len(filas) + len(malas), al_dia), avisos=dicho_de(malas, "embalses"))


# --- 5. Aviso de activación de quebradas y lo que está expuesto a él --------------------------------------------------------

#: El aviso rige de las 13:00 de su ``fecha`` a las 13:00 del día siguiente: 37 h desde las 00:00, más una de margen.
RIGE_QUEBRADAS = timedelta(hours=37)
HORAS_QUEBRADAS = 38
QUEBRADAS_URL = _capa("g_acti_quebrada:view_av_activ_qdra", "nivel,fecha,nombdep,nombprov,nombdist")
QUEBRADAS = _fuente("senamhi-quebradas", "Aviso de activación de quebradas", QUEBRADAS_URL, "aviso", HORAS_QUEBRADAS,
                    "quebradas")
CAMPOS_VIAS = "nivel,fecha,nombdep,longitud,tot_dep"
TARDE_QUEBRADAS = "El último aviso de quebradas publicado ya venció"


def _vigencia(filas: list[dict], ahora: datetime) -> tuple[datetime, Optional[str]]:
    """(comienzo del día del aviso, por qué está atrasado). Una capa sin elementos es «ningún aviso», leído ahora."""
    dias = {campo(p, "fecha") for p in filas}
    if len(dias) > 1:
        raise FuenteCaida(f"la capa mezcla avisos de {len(dias)} días: {sorted(map(str, dias))[:3]}")
    if not dias:
        return ahora, None
    dia = dia_lima(dias.pop())
    return dia, (TARDE_QUEBRADAS if horas(ahora, dia) > HORAS_QUEBRADAS else None)


def _por_departamento(filas: list[dict], clave: str) -> dict[str, list[dict]]:
    out = defaultdict(list)
    for p in filas:
        out[codigo_dep(campo(p, clave))].append(p)
    return out


def _nivel_quebradas(rango: int) -> dict:
    n = nivel("aviso", f"Nivel {rango + 1}")
    return n if rango else {**n, "texto": "Sin aviso de quebradas"}


def _nivel_de_distritos(rangos: list[int], dia: datetime, ahora: datetime, tarde: Optional[str]) -> dict:
    """Cuántos hay en cada nivel y hasta cuándo rige. La capa solo trae el día en que empieza: con «ayer» al lado, parecía vencido. La hora es
    la que el SENAMHI escribe en sus avisos («VIGENCIA: 25-10-2026 (13:00 h) al 26-10-2026 (13:00 h)»)."""
    n = _nivel_contado(_nivel_quebradas(max(rangos, default=0)), map(_nivel_quebradas, rangos))
    if tarde or not rangos:
        return n
    fin = dia + RIGE_QUEBRADAS
    return {**n, "texto": f"{n['texto']}. {'Vale' if ahora < fin else 'Valió'} hasta el {fin.astimezone(LIMA):%d/%m a las %H:%M}"}


def _distrito_de(p: dict) -> tuple[str, str, str]:
    return codigo_dep(campo(p, "nombdep")), campo(p, "nombprov"), campo(p, "nombdist")


#: El SENAMHI corta los nombres largos («SANTA CRUZ DE TOLED»). Uno más corto que esto se da por completo.
LARGO_CORTADO = 12


def _codigo_quebradas(dep: str, prov: str, dist: str) -> Optional[str]:
    """El UBIGEO del distrito, también con los otros nombres que ya conoce el sitio («KIMBIRI») y con el nombre cortado, si en
    su provincia solo uno empieza así."""
    dist = dist.replace("_", " ")  # «ANCO_HUALLO», 29-12-2026: contaba en el total y el mapa no lo pintaba
    exacto = codigo_distrito(dep, prov, dist)
    en = gazetteer().find(prov, "provincia", dep)
    if exacto or len(en) != 1:
        return exacto
    hallados = gazetteer().find(dist, "distrito", en[0])
    if not hallados and len(dist) >= LARGO_CORTADO:
        hallados = [c for c in distritos() if c.startswith(en[0]) and key(ambito(c)["nombre"]).startswith(key(dist))]
    return hallados[0] if len(hallados) == 1 else None


def _peor_por_distrito(filas: list[dict]) -> dict[tuple, int]:
    """Distrito → su nivel más alto. Una fila es una quebrada: un distrito trae varias."""
    out: dict[tuple, int] = {}
    for p in filas:
        rango = nivel("aviso", campo(p, "nivel"))["rango"]
        out[_distrito_de(p)] = max(out.get(_distrito_de(p), 0), rango)
    return {d: r for d, r in out.items() if r}


#: Distritos nuevos y de cuál o cuáles salieron. La capa de quebradas usa la división anterior: el 28-12-2026 las 16 quebradas en aviso
#: dentro de La Morada iban a nombre de Cholón, y el mapa pintaba La Morada «sin aviso». Medido cruzando cada quebrada con los
#: límites del INEI que publica el propio SENAMHI, y la división nueva con la anterior.
ORIGEN = {
    "030612": ["030604"], "050413": ["050406"], "050511": ["050505"], "050512": ["050502"], "050513": ["050509"], "050514": ["050501"],
    "050515": ["050501"], "080914": ["080902"], "080915": ["080902"], "080916": ["080907"], "080917": ["080907"], "080918": ["080910"],
    "090724": ["090707", "090717"], "090725": ["090718"], "100113": ["100103"], "100607": ["100604"], "100608": ["100601"],
    "100609": ["100604"], "100610": ["100604"], "100704": ["100702"], "100705": ["100702"], "130112": ["130102"], "180107": ["180101"],
    "221006": ["221001", "221005"], "250306": ["250301"], "250307": ["250301"],
}


def _de_su_origen(niveles: dict[str, int], dia: datetime, tarde: Optional[str]) -> list[dict]:
    """Una fila por distrito nuevo que la capa no nombra y cuyo distrito de origen está en aviso. Lleva otro nombre: el total de
    distritos sigue siendo el que da el SENAMHI."""
    peor = {nuevo: max((niveles.get(o, 0) for o in de), default=0) for nuevo, de in ORIGEN.items() if nuevo not in niveles}
    return [indicador(f"aviso-quebradas-origen:{c}", "quebradas", "Aviso de quebradas, a nombre del distrito del que se separó", "nivel",
                      QUEBRADAS, ambito(c), r + 1, dia, nivel_=_nivel_quebradas(r), atrasado=tarde) for c, r in sorted(peor.items()) if r]


def _testigos() -> dict[str, str]:
    """Las capas que hablan del mismo aviso de quebradas: el aviso y lo que está expuesto a él."""
    return {"quebradas": QUEBRADAS_URL, **{e[0]: _capa(f"g_acti_quebrada:{e[3]}", e[4]) for e in EXPUESTOS}}


def _dice_vigente(ctx: Contexto, clave: str, url: str) -> Optional[bool]:
    """¿Esa capa tiene un aviso vigente? ``None`` si no se pudo leer."""
    try:
        filas = ctx.elementos(clave, url)
        return bool(filas) and _vigencia(filas, ctx.ahora)[1] is None
    except FuenteCaida:
        return None


def _vacia_de_verdad(ctx: Contexto, clave: str) -> None:
    """Una capa sin elementos es «ningún aviso», salvo que otra capa del mismo aviso diga lo contrario."""
    dichos = {k: _dice_vigente(ctx, k, url) for k, url in _testigos().items() if k != clave}
    vigentes = [k for k, v in dichos.items() if v]
    if vigentes:
        raise FuenteCaida(f"la capa llegó vacía, pero hay un aviso vigente según {vigentes[0]}")
    if all(v is None for v in dichos.values()):
        raise FuenteCaida("la capa llegó vacía y no se pudo comprobar que no haya aviso")


def _sin_otro_mas_nuevo(ctx: Contexto, dia: datetime) -> None:
    """El 24-12-2026 la capa por distrito seguía en el aviso del 18, y lo expuesto ya era del 24, con zonas en rojo: decir
    que el aviso venció escondía el nuevo. Tampoco se dice si no se pudo mirar: su nivel no se sabe."""
    dichos = {k: _dice_vigente(ctx, k, url) for k, url in _testigos().items() if k != "quebradas"}
    nuevos = [k for k, v in dichos.items() if v]
    viejo = f"{dia.astimezone(LIMA):%d/%m}"
    if nuevos:
        raise FuenteCaida(f"hay un aviso de quebradas más nuevo que el del {viejo}, y su nivel por distrito no llegó", f"lo dice {nuevos[0]}")
    if all(v is None for v in dichos.values()):
        raise FuenteCaida(f"el aviso de quebradas del {viejo} ya terminó y no se pudo comprobar si hay uno más nuevo")


def quebradas(ctx: Contexto) -> Lectura:
    filas = ctx.elementos("quebradas", QUEBRADAS_URL)
    if not filas:
        _vacia_de_verdad(ctx, "quebradas")
    dia, tarde = _vigencia(filas, ctx.ahora)
    if tarde:
        _sin_otro_mas_nuevo(ctx, dia)
    distritos = _peor_por_distrito(filas)
    salida, sin_codigo, niveles = [], [], {}
    for c in ["PE", *departamentos()]:
        rangos = [r for d, r in distritos.items() if c in ("PE", d[0])]
        salida.append(indicador(f"quebradas-distritos:{c}", "quebradas", "Distritos en aviso de activación de quebradas",
                                "distritos", QUEBRADAS, ambito(c), len(rangos), dia,
                                nivel_=_nivel_de_distritos(rangos, dia, ctx.ahora, tarde), atrasado=tarde))
    for d, r in sorted(distritos.items()):
        codigo = _codigo_quebradas(*d)
        if codigo is None:
            sin_codigo.append("/".join(d))
            continue
        niveles[codigo] = r
        salida.append(indicador(f"aviso-quebradas:{codigo}", "quebradas", "Aviso de quebradas", "nivel", QUEBRADAS,
                                ambito(codigo), r + 1, dia, nivel_=_nivel_quebradas(r), atrasado=tarde))
    salida += _de_su_origen(niveles, dia, tarde)
    dicho = [("tablero-distrito-desconocido", f"sin código INEI: {sin_codigo[:5]}")] if sin_codigo else []
    return Lectura(salida, dia, avisos=dicho)


#: (id, nombre, unidad, clave del archivo, capa, campos propios, campo del departamento, cómo se mide una fila)
_TOTALES = "tot_dep"
#: Escuelas y centros poblados van solo en el total nacional: el documento tiene un tope de 300 kB.
POR_DEPARTAMENTO = {"expuestos-vias", "expuestos-salud"}
EXPUESTOS = [
    ("expuestos-vias", "Vía nacional en aviso naranja o rojo de quebradas, del total en aviso", "km", "vial_nacional_filter",
     CAMPOS_VIAS, "nombdep", lambda p: numero(campo(p, "longitud"), "longitud") / 1000, 1000),
    ("expuestos-salud", "Establecimientos de salud en aviso naranja o rojo de quebradas, del total en aviso",
     "establecimientos", "eess_filter", "nivel,fecha,departamen,tot_dep", "departamen", lambda p: 1, 1),
    ("expuestos-escuelas", "Servicios educativos en aviso naranja o rojo de quebradas, del total en aviso", "servicios",
     "iiee_filter", "nivel,fecha,nombdep,tot_dep", "nombdep", lambda p: 1, 1),
    ("expuestos-ccpp", "Centros poblados en aviso naranja o rojo de quebradas, del total en aviso", "centros poblados",
     "ccpp_filter", "nivel,fecha,nomb_dep,tot_dep", "nomb_dep", lambda p: 1, 1),
]


def _total_declarado(filas: list[dict], recibido: float, escala: float, que: str) -> float:
    """El total que declara la capa para el departamento. Si no es lo que suman las filas, la respuesta llegó cortada o
    el campo cambió de sentido: no se publica una parte como si fuera el todo."""
    dichos = {round(numero(campo(p, _TOTALES), _TOTALES) / escala, 3) for p in filas}
    if len(dichos) != 1 or abs(dichos.copy().pop() - recibido) > max(0.01, recibido * 1e-6):
        raise FuenteCaida(f"{que}: la capa declara un total de {sorted(dichos)[:3]} y sus filas suman {recibido:g}")
    return dichos.pop()


def _cifra(x: float) -> float:
    return round(x, 1) if isinstance(x, float) and round(x, 1) % 1 else round(x)


def _producto(nombre: str) -> str:
    que = nombre.split(" en aviso")[0]
    return f"{que} {'expuesta' if que.startswith('Vía') else 'expuestos'} al aviso de quebradas"


def _expuestos(spec: tuple) -> tuple[Fuente, Callable[[Contexto], Lectura]]:
    id_, nombre, unidad, capa, campos, dep, medida, escala = spec
    url = _capa(f"g_acti_quebrada:{capa}", campos)
    fuente = _fuente(f"senamhi-{id_}", _producto(nombre), url,
                     "aviso", HORAS_QUEBRADAS, "quebradas")

    def _uno(filas: list[dict]) -> tuple[float, float]:
        altas = sum(medida(p) for p in filas if nivel("aviso", campo(p, "nivel"))["rango"] >= 2)
        total = sum(medida(p) for p in filas)
        return altas, _total_declarado(filas, total, escala, id_)

    def leer(ctx: Contexto) -> Lectura:
        filas = ctx.elementos(id_, url)
        if not filas:
            _vacia_de_verdad(ctx, id_)
        dia, tarde = _vigencia(filas, ctx.ahora)
        por_dep = _por_departamento(filas, dep)
        # Un departamento que no figura en la capa no tiene nada en aviso: no se listan sus ceros.
        cuentas = {c: _uno(suyas) for c, suyas in por_dep.items()}
        cuentas["PE"] = tuple(sum(v[i] for v in cuentas.values()) for i in (0, 1))
        salida = [indicador(f"{id_}:{c}", "quebradas", nombre, unidad, fuente, ambito(c), _cifra(altas), dia,
                            denominador=_cifra(total), atrasado=tarde) for c, (altas, total) in sorted(cuentas.items())
                  if c == "PE" or id_ in POR_DEPARTAMENTO]
        return Lectura(salida, dia)
    return fuente, leer


# --- 6. Vías nacionales en ríos con crecida prevista (modelo SONICS) ---------------------------------------------------------

VIAS_CAPA = "dhi-seh-sonics:SONICS-VIAL-NACIONAL-PRONOSTICO-0{}"
#: La capa de vías no trae fecha: la dice su hermana del mismo número. El número no es el día: el 24 de diciembre la 1
#: seguía siendo la del 23, y la de hoy era la 2.
VIAS_DIA = "dhi-seh-sonics:SONICS-PRONOSTICO-0{}"
VIAS = _fuente("senamhi-sonics-vias", "SONICS, vía nacional en ríos con crecida prevista hoy (modelo)",
               _capa(VIAS_CAPA.format(1), ""), "modelo", 24, "transporte")
#: El modelo trae siete días, uno por capa. Si hoy ya no está en ninguna, no hay dato.
VIAS_CAPAS = 7
#: Días que puede llevar sin renovarse. Desde ahí se da igual, y se dice de cuándo es: la misma regla de «Lo que viene» (``pro_senamhi.sonics``).
VIAS_ATRASO = 1


def _capa_de_hoy(ctx: Contexto) -> tuple[int, Optional[str]]:
    """(la capa que trae el día de hoy, por qué el modelo está atrasado)."""
    hoy, vistos = ctx.ahora.astimezone(LIMA).date().isoformat(), []
    for k in range(1, VIAS_CAPAS + 1):
        dias = {str(campo(p, "fecha"))[:10] for p in ctx.elementos(f"sonics-dia-{k}", _capa(VIAS_DIA.format(k), "fecha"))}
        if dias == {hoy}:
            empieza = ctx.ahora.astimezone(LIMA).date() - timedelta(days=k - 1)
            return k, f"Modelo atrasado, del {empieza:%d/%m}" if k - 1 > VIAS_ATRASO else None
        vistos += sorted(dias)
    raise FuenteCaida(f"el modelo SONICS no trae el día de hoy: sus capas son del {', '.join(vistos) or 'ningún día'}")


def vias(ctx: Contexto) -> Lectura:
    k, tarde = _capa_de_hoy(ctx)
    filas = ctx.elementos(f"sonics-vial-{k}", _capa(VIAS_CAPA.format(k), "longitud,coddep,departamen,nivel"))
    if not filas:
        raise FuenteCaida("la capa SONICS de vías llegó vacía: lista todos los tramos, también los de nivel 1")
    km: dict[str, float] = defaultdict(float)
    for p in filas:
        largo = numero(campo(p, "longitud"), "SONICS, longitud") / 1000
        for c in ("PE", str(campo(p, "coddep"))):
            km[c] += largo if nivel("sonics", campo(p, "nivel"))["rango"] == 3 else 0
    hoy = dia_lima(ctx.ahora.astimezone(LIMA).date())
    salida = [indicador(f"vias-crecida:{c}", "transporte", "Vía nacional en ríos con crecida prevista de nivel rojo (modelo)",
                        "km", VIAS, ambito(c), round(km.get(c, 0), 1), hoy, atrasado=tarde) for c in ["PE", *departamentos()]]
    return Lectura(salida, hoy, detalle="Modelo SONICS del SENAMHI para hoy, no una observación")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [
    (AVISOS, avisos), (UMBRALES, umbrales), (RIOS, rios), (EMBALSES, embalses),
    (ext_autodema.AUTODEMA, ext_autodema.lector(_dias_embalses)), (QUEBRADAS, quebradas),
    *(_expuestos(s) for s in EXPUESTOS), (VIAS, vias)]
