"""Carreteras nacionales interrumpidas o restringidas: el reporte de cada mañana del centro de emergencias del MTC.

El MTC sube un libro de Excel al día. La hoja ``Transportes`` trae una fila por tramo afectado y la hoja ``Resumen``, los
totales: solo se publica si las dos coinciden. Si la tabla del equipo (``ext_mtc_tabla``) trae un reporte igual o más nuevo, por
ejemplo el de la noche, vale ella; el libro es el respaldo. Cubre la red vial nacional: una vía regional o vecinal cortada no figura.
Reemplazó al registro a mano: la SUTRAN responde 403 a la lectura automática (``docs/tablero/externo.md``).

De cada tramo afectado se dicen además la fecha del hecho, el distrito, la vía, el kilómetro, qué pasó y si se puede pasar. El libro trae nombres y
teléfonos del personal de cada obra: esas columnas no se leen.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta
from typing import Callable, Optional

from ..cenepred_escenario import sheets
from ..feeds import FormatChanged
from ..textnorm import fold
from . import ext_mtc_tabla as tabla
from .ext_base import (HORAS_HECHO, LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos,
                       codigo_distrito, de_esta_corrida, horas, indicador)

PAGINA = "https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos"
#: Sale cada mañana, también los domingos y feriados. Con 36 horas ya faltó uno.
MTC = Fuente("mtc-vias", "MTC, centro de emergencias", "Reporte diario de vías nacionales", PAGINA,
             "Información pública (Ley N° 27806)", "reporte", 36, "transporte")
TRAMOS = Fuente("mtc-tramos", MTC.institucion, "Vías nacionales cerradas o con paso restringido, una por una", PAGINA, MTC.licencia, "reporte",
                HORAS_HECHO, "transporte")
_ENLACE = re.compile(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w-]*?-(\d\d)-(\d\d)-(\d\d)-[\w-]*\.xlsx")
#: Columnas de ``Transportes`` que se leen: (posición, cómo empieza su título).
_COLUMNAS = ((0, "n°"), (3, "departamento"), (5, "estado"))
#: El 22 de diciembre el resumen decía 5 interrumpidas y la lista, 6: una fila de diferencia es un descuido del día.
TOLERA = 1
#: La tabla junta en una las filas repetidas de un tramo: entre el 24 y el 26 de diciembre se apartó del resumen en uno, a lo más.
TOLERA_TABLA = 2
INTERRUMPIDO, RESTRINGIDO, NORMAL = "transito interrumpido", "transito restringido", "transito normal"
#: Familias de los hechos sueltos. La pantalla las pinta de rojo, naranja y amarillo por acuerdo del equipo (T125).
CERRADA, LIMITADA, DEMORA = "tramo", "via-limitada", "via-demora"
DIAS_DEMORA = 7
#: Con el reporte atrasado, sus tramos se siguen listando hasta tres días, con esa advertencia: una vía cerrada no se abre
#: porque falte un reporte. Después ya no dicen nada de hoy.
HORAS_LISTA = 72
#: Siete cifras o más, juntas o separadas por espacios, puntos, guiones o paréntesis. Los kilometrajes se quitan antes.
_TELEFONO = re.compile(r"\d(?:[ ().-]{0,3}\d){6}")
_KM = re.compile(r"(\d+)\+ ?(\d{3})\b")
#: Lo que el reporte escribe cuando una vía restringida deja pasar solo a una parte del tránsito.
_LIMITES = (
    (re.compile(r"(?:pase a|habilit\w+|solo|circulacion por) (?:un solo |un |solo |1 |un \(0?1\) )carril|solo carril"), "un solo carril"),
    (re.compile(r"horario (?:de|restringido)|(?:entre las|de) \d{1,2}:\d\d (?:y|a|hasta) "), "paso por horas"),
    (re.compile(r"paso alternad|manera limitada"), "no pasa todo el tránsito"),
    (re.compile(r"(?:solo|unicamente|restringid\w+) (?:para |a |el paso de )?(?:los )?vehiculos (?:livianos|menores|ligeros|pesados)"), "no pasan todos los vehículos"),
)


def ultimo_enlace(pagina: str) -> tuple[date, str]:
    """El reporte más nuevo que ofrece la página, por la fecha de su nombre (no por el orden en que aparece)."""
    hallados = [(date(2000 + int(x[3]), int(x[2]), int(x[1])), x[0]) for x in _ENLACE.finditer(pagina)]
    if not hallados:
        raise FuenteCaida("su página ya no enlaza el reporte diario en Excel")
    return max(hallados)


def _celda(fila: list, i: int) -> str:
    return fold(str(fila[i] if i < len(fila) and fila[i] is not None else "")).strip()


def _empieza(filas: list[list]) -> int:
    """La fila que sigue a los títulos de la tabla de tramos."""
    for n, fila in enumerate(filas):
        if all(_celda(fila, i).startswith(titulo) for i, titulo in _COLUMNAS):
            return n + 1
    raise FuenteCaida("la hoja «Transportes» cambió de columnas")


def _tramos(filas: list[list]) -> dict[str, list[int]]:
    """Departamento → [interrumpidos, restringidos]. Los que ya volvieron a la normalidad no cuentan."""
    out: dict[str, list[int]] = {}
    for fila in filas[_empieza(filas):]:
        lugar, estado = str(fila[3] if len(fila) > 3 and fila[3] else "").split("\n")[0].strip(), _celda(fila, 5)
        if not lugar and not estado:
            continue
        if estado not in (INTERRUMPIDO, RESTRINGIDO, NORMAL):
            raise FuenteCaida(f"un tramo trae un estado desconocido: {estado[:40]!r}")
        cuenta = out.setdefault(codigo_dep(lugar), [0, 0])
        if estado != NORMAL:
            cuenta[estado == RESTRINGIDO] += 1
    return out


def _texto(fila: list, i: int) -> str:
    return str(fila[i] if i < len(fila) and fila[i] is not None else "").strip()


def _dia(serial: str) -> Optional[date]:
    """La fecha del hecho: el libro la guarda como número de días de Excel. ``None`` si no se lee."""
    if not re.fullmatch(r"4\d{4}(\.\d+)?", serial):
        return None
    return date(1899, 12, 30) + timedelta(days=int(float(serial)))


def _kilometros(afectacion: str) -> str:
    """«km 762+000 a 771+000»: del primero al último de los que nombra. Entre paréntesis el libro repite el mismo punto con
    otro kilometraje: ese no se mezcla."""
    kms = sorted({(int(k), m) for k, m in _KM.findall(re.sub(r"\([^)]*\)", " ", afectacion))})
    dichos = [f"{k}+{m}" for k, m in kms]
    return f"km {dichos[0]}" + (f" a {dichos[-1]}" if len(dichos) > 1 else "") if dichos else "sin kilómetro en el reporte"


def _limpia(texto: str) -> str:
    """Un tramo o una ruta alterna, en una línea. Si trae un correo o un teléfono, no se copia."""
    dicho = " ".join(texto.replace("–", "-").split()).split(", Sector")[0].rstrip(" ,.;")
    return "" if "@" in dicho or _TELEFONO.search(_KM.sub(" km ", dicho)) else dicho[:120].rstrip(" ,.;-")


def _tras(titulo: str, texto: str) -> str:
    """Lo que el libro escribe en la línea de «Tramo:» o de «Ruta alterna:»."""
    hallado = re.search(rf"{titulo}\s*:\s*([^\n]+)", texto, re.IGNORECASE)
    return _limpia(hallado[1]) if hallado else ""


def _limite(ocurrencia: str) -> str:
    """Por qué una vía restringida se pasa con límites serios, o vacío si el reporte no nombra ninguno."""
    texto = " ".join(fold(ocurrencia).split())
    if "puente" in fold(ocurrencia.split("\n")[0]):
        return "puente dañado"
    return next((dicho for regla, dicho in _LIMITES if regla.search(texto)), "")


def _clasifica(cerrada: bool, ocurrencia: str) -> tuple[str, str]:
    """(familia, límite). El estado oficial manda; el texto solo separa las restringidas."""
    limite = "" if cerrada else _limite(ocurrencia)
    return CERRADA if cerrada else LIMITADA if limite else DEMORA, limite


def _lugar(celda: str) -> tuple[str, str]:
    """(código, «Ocoña (Arequipa)»). Un distrito mal escrito conserva su nombre y se ubica solo por su departamento."""
    dep, _, resto = celda.partition("\n")
    codigo = codigo_dep(dep.strip())
    provincia, _, distrito = (x.strip() for x in resto.partition("/"))
    return codigo_distrito(codigo, provincia, distrito) or codigo, f"{distrito or provincia or 'lugar sin precisar'} ({ambito(codigo)['nombre']})"


def _hecho(fila: list) -> dict:
    """Un tramo afectado: qué vía, en qué kilómetro, dónde, desde cuándo y por qué. Lo que falte se dice; no tumba el conteo."""
    via = re.search(r"PE-\w+(?:,? ?\(([^)]+)\))?", _texto(fila, 4))
    que = _texto(fila, 7).split("\n")[0].split(" - ")[-1].strip()
    dia = _dia(_texto(fila, 2))
    familia, limite = _clasifica(_celda(fila, 5) == INTERRUMPIDO, _texto(fila, 7))
    codigo, lugar = _lugar(_texto(fila, 3))
    return {"id": _texto(fila, 1) or _texto(fila, 0), "codigo": codigo, "lugar": lugar, "dia": dia and dia.isoformat(),
            "libro": dia and dia.isoformat(), "familia": familia, "limite": limite,
            "via": (via[1] or via[0]) if via else "Vía nacional", "km": _kilometros(_texto(fila, 4)), "que": _limpia(que)[:80] or "causa no dicha",
            "tramo": _tras("tramo", _texto(fila, 4)), "alterna": _tras("ruta alterna", _texto(fila, 7))}


def _hechos(filas: list[list]) -> list[dict]:
    return [_hecho(f) for f in filas[_empieza(filas):] if _celda(f, 5) in (INTERRUMPIDO, RESTRINGIDO)]


def _resumen(filas: list[list]) -> list[int]:
    """[interrumpidas, restringidas] según la hoja de resumen."""
    for fila in filas:
        i = next((n for n in range(len(fila)) if _celda(fila, n) == "vias terrestres"), None)
        if i is not None:
            return [n for n in fila[i + 1:i + 3] if isinstance(n, int)]
    raise FuenteCaida("la hoja «Resumen» ya no trae el total de vías terrestres")


def _resumen_de(cuerpo: bytes) -> list[int]:
    try:
        return _resumen(sheets(cuerpo)["Resumen"])
    except (FormatChanged, KeyError) as exc:
        raise FuenteCaida(f"el libro del reporte cambió de forma ({str(exc)[:80]})") from exc


def lee_libro(cuerpo: bytes) -> tuple[dict[str, list[int]], list[dict]]:
    """(tramos por departamento, hechos uno por uno)."""
    try:
        libro = sheets(cuerpo)
        tramos, resumen = _tramos(libro["Transportes"]), _resumen(libro["Resumen"])
        hechos = _hechos(libro["Transportes"])
    except (FormatChanged, KeyError) as exc:
        raise FuenteCaida(f"el libro del reporte cambió de forma ({str(exc)[:80]})") from exc
    pais = [sum(t[n] for t in tramos.values()) for n in (0, 1)]
    if len(resumen) != 2 or abs(pais[0] - resumen[0]) + abs(pais[1] - resumen[1]) > TOLERA:
        raise FuenteCaida(f"los tramos ({pais[0]} interrumpidos, {pais[1]} restringidos) no coinciden con su resumen {resumen}")
    return tramos | {"PE": pais}, hechos


def _desde_que_cambio(hechos: list[dict], antes: list[dict], dia: date) -> None:
    """El libro guarda la fecha del primer daño: un tramo de hace semanas que se cerró anoche parecería viejo. Si en el reporte
    anterior estaba en otro estado, rige el día en que cambió, mientras el libro no corrija su propia fecha (``libro``)."""
    fechas = {(h["id"], h["familia"] == CERRADA, h["libro"]): h["dia"] for h in antes}
    conocidos, cerradas = {h["id"] for h in antes}, {h["id"] for h in antes if h["familia"] == CERRADA}
    ahora = {h["id"] for h in hechos if h["familia"] == CERRADA}
    for h in hechos:
        if h["id"] not in conocidos:
            continue
        cambio = (h["id"] in cerradas) != (h["id"] in ahora)
        h["dia"] = dia.isoformat() if cambio else fechas.get((h["id"], h["familia"] == CERRADA, h["libro"]), h["libro"])


def _cuando(r: dict) -> str:
    """«2026-12-27 dia» va antes que «2026-12-27 noche», también como texto."""
    return f"{r['dia']} {r.get('turno', 'dia')}"


def _de_hoy(ctx: Contexto, dia: str) -> None:
    if dia > ctx.ahora.astimezone(LIMA).date().isoformat():
        raise FuenteCaida(f"el último reporte tiene una fecha futura: {dia}")


def _de_tabla(ctx: Contexto) -> dict:
    """El reporte según la tabla del equipo, todavía sin comprobar sus totales."""
    r = tabla.lee(ctx.pedir(tabla.CLAVE, tabla.CSV), _clasifica, _limpia, _kilometros)
    _de_hoy(ctx, r["dia"])
    return r


def _guardado(ctx: Contexto) -> Optional[dict]:
    """El reporte de la corrida anterior, si trae todo lo que hoy se muestra."""
    r = ctx.estado.get("mtc")
    return r if r and "hechos" in r and all("alterna" in h for h in r["hechos"]) else None


def _comprobada(ctx: Contexto, suyo: dict, guardado: Optional[dict]) -> dict:
    """La tabla, si sus totales son los que el MTC puso en el resumen del libro que ella misma enlaza. Ese libro se baja una vez."""
    conocido = guardado["resumen"] if guardado and guardado["url"] == suyo["url"] and "resumen" in guardado else None
    resumen = conocido or _resumen_de(ctx.pedir("mtc-resumen.xlsx", suyo["url"]))
    pais = suyo["tramos"]["PE"]
    if len(resumen) != 2 or abs(pais[0] - resumen[0]) + abs(pais[1] - resumen[1]) > TOLERA_TABLA:
        raise FuenteCaida(f"trae {pais[0]} interrumpidos y {pais[1]} restringidos, y el resumen del MTC dice {resumen}")
    return suyo | {"resumen": resumen}


def _del_libro(ctx: Contexto, dia: date, url: str, antes: list[Optional[dict]]) -> dict:
    """El libro de la mañana. Solo un reporte que no sea posterior dice qué tramos cambiaron de estado."""
    _de_hoy(ctx, dia.isoformat())
    tramos, hechos = lee_libro(ctx.pedir("mtc-reporte.xlsx", url))
    previos = [r for r in antes if r and _cuando(r) <= f"{dia.isoformat()} dia"]
    _desde_que_cambio(hechos, max(previos, key=_cuando, default={"hechos": []})["hechos"], dia)
    return {"dia": dia.isoformat(), "url": url, "tramos": tramos, "hechos": hechos}


def _intenta(lee: Callable[[], object], porque: str, avisos: list[tuple[str, str]]):
    """Lo que devuelva ``lee``, o ``None`` y el aviso de por qué no se pudo."""
    try:
        return lee()
    except FuenteCaida as exc:
        avisos.append(("tablero-fuente-caida", f"{porque}: {exc}"))
        return None


def _candidatos(ctx: Contexto, suyo: Optional[dict], enlace: Optional[tuple[date, str]]) -> list[tuple]:
    """Los reportes a mano, del más nuevo al más viejo: (cuándo, preferencia si empatan, cómo leerlo, qué decir si falla)."""
    guardado, out = _guardado(ctx), []
    if suyo:
        out.append((_cuando(suyo), 3, lambda: _comprobada(ctx, suyo, guardado), "no se usa la tabla de vías"))
    if guardado:
        out.append((_cuando(guardado), 2 if enlace and guardado["url"] == enlace[1] else 0, lambda: guardado, ""))
    if enlace:
        out.append((f"{enlace[0].isoformat()} dia", 1, lambda: _del_libro(ctx, *enlace, [guardado, suyo]), "no se usa el libro de la mañana"))
    return sorted(out, key=lambda c: c[:2], reverse=True)


def _reporte(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """(el reporte más nuevo que se pudo leer, avisos). Nunca se vuelve a uno más viejo que el de la corrida anterior."""
    avisos: list[tuple[str, str]] = []
    suyo = _intenta(lambda: _de_tabla(ctx), "no se usa la tabla de vías", avisos)
    enlace = _intenta(lambda: ultimo_enlace(ctx.pedir("mtc-pagina.html", PAGINA).decode("utf-8", errors="replace")), "no llegó la página del MTC", avisos)
    if not suyo and not enlace:
        raise FuenteCaida(avisos[-1][1])
    for _, _, lee, porque in _candidatos(ctx, suyo, enlace):
        r = _intenta(lee, porque, avisos)
        if r:
            ctx.estado["mtc"] = r
            return r, avisos
    raise FuenteCaida(avisos[-1][1])


def _hasta(r: dict) -> datetime:
    """El reporte da su día y su turno, no su hora: el de la mañana cuenta desde las 00:00 y el de la noche, desde el mediodía."""
    return datetime.combine(date.fromisoformat(r["dia"]), time(12 if r.get("turno") == "noche" else 0), LIMA).astimezone(UTC)


def _atraso(ctx: Contexto, hasta: datetime, dia: date) -> Optional[str]:
    return f"El último reporte es el del {dia.day:02d}/{dia.month:02d}" if horas(ctx.ahora, hasta) > MTC.max_horas else None


def vias(ctx: Contexto) -> Lectura:
    """``vias:<dep>``: tramos interrumpidos, de todos los afectados. Un departamento que el reporte no nombra tiene cero:
    el reporte es de todo el país y sus totales cuadran."""
    r, avisos = _reporte(ctx)
    dia, hasta = date.fromisoformat(r["dia"]), _hasta(r)
    tarde, out = _atraso(ctx, hasta, dia), []
    for codigo in ["PE", *departamentos()]:
        cerradas, a_medias = r["tramos"].get(codigo, [0, 0])
        out.append(indicador(f"vias:{codigo}", "transporte", "Vías nacionales interrumpidas", "tramos afectados", MTC,
                             dict(PERU) if codigo == "PE" else ambito(codigo), cerradas, hasta,
                             denominador=cerradas + a_medias, enlace=r["url"] if codigo == "PE" else None, atrasado=tarde))
    if horas(ctx.ahora, hasta) <= HORAS_LISTA:
        ctx.capas["mtc"] = r, hasta
    detalle = f"Reporte de la {'noche' if r.get('turno') == 'noche' else 'mañana'} del {dia.day:02d}/{dia.month:02d}. Solo la red vial nacional"
    return Lectura(out, hasta, None, tarde or detalle, avisos)


def _tramo(id_: str, h: dict, url: str, hasta: datetime, tarde: Optional[str]) -> dict:
    """Un tramo sin fecha legible va con la del reporte, y lo dice: cortarlo de la lista sería peor."""
    desde = datetime.combine(date.fromisoformat(h["dia"]), time(0), LIMA).astimezone(UTC) if h["dia"] else hasta
    estado = "cerrada" if h["familia"] == CERRADA else "paso restringido"
    notas = ("" if not h["limite"] or "puente" in h["que"].lower() else f"; {h['limite']}") + ("" if h["dia"] else " (sin fecha del hecho)")
    nombre = f"{h['via']}, {h['km']}, {estado} por {h['que'].lower().rstrip('.')}{notas}"
    if h["familia"] != DEMORA:  # las que solo demoran son muchas y no caben con todo su texto
        nombre += "".join(f". {titulo}: {h[k]}" for titulo, k in (("Tramo", "tramo"), ("Ruta alterna", "alterna")) if h[k])
    return indicador(id_, "transporte", nombre, "tramo", TRAMOS, ambito(h["codigo"]) | {"nombre": h["lugar"]}, None, min(desde, hasta),
                     enlace=url if h["familia"] == CERRADA else None, atrasado=tarde)


def _se_lista(h: dict, reporte: date) -> bool:
    """Una vía que solo demora hace más de una semana, o no se sabe desde cuándo, queda en el conteo: el 26 de diciembre eran 85
    de 118 restringidas y no cambian una decisión de hoy."""
    return h["familia"] != DEMORA or bool(h["dia"]) and (reporte - date.fromisoformat(h["dia"])).days <= DIAS_DEMORA


def uno_por_uno(ctx: Contexto) -> Lectura:
    """Un mismo número puede traer dos filas (una cerrada y otra no, o dos sectores): la segunda lleva «-2»."""
    r, hasta = de_esta_corrida(ctx, "mtc", "el reporte de vías")
    veces: dict[str, int] = {}
    out, tarde = [], _atraso(ctx, hasta, date.fromisoformat(r["dia"]))
    for h in (h for h in r["hechos"] if _se_lista(h, date.fromisoformat(r["dia"]))):
        id_ = f"{h['familia']}:{h['id']}"
        veces[id_] = n = veces.get(id_, 0) + 1
        out.append(_tramo(id_ if n == 1 else f"{id_}-{n}", h, r["url"], hasta, tarde))
    return Lectura(out, hasta, None, tarde or "La fecha es la del hecho o la del último cambio de estado")


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(MTC, vias), (TRAMOS, uno_por_uno)]
