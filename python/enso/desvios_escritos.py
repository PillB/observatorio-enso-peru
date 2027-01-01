"""El desvío que Provías Nacional escribe para cada vía cortada.

Su mapa muestra cada emergencia en una ficha con un campo para la ruta alterna (``RutasAlt``). El recolector del Perú la lee una vez por
noche, solo para las vías nacionales con el paso interrumpido, y publica un resumen: qué cierre es, qué dice ese campo y con qué fecha.
La ficha entera no se guarda: trae al contratista y textos largos donde puede haber nombres y teléfonos, y la rama ``data-peru`` es pública.

El texto es de Provías, en su fecha. **No confirma que esa ruta esté abierta**, y ninguna clase de aquí lo dice: ``escrito`` es «nombra
una ruta», nada más. Lo que no se entiende queda ``dudoso``, y lo que no se pudo leer no se convierte en «no hay desvío».

Un cierre es un punto que está en las dos listas del mapa (la de sus puntos y la de su panel) y que alguna da por interrumpido: la
primera trae «por confirmar» donde la otra ya dice interrumpido, y el panel conserva emergencias de años atrás que el mapa no dibuja.
"""

from __future__ import annotations

import html
import json
import re
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Callable, Iterable, NamedTuple, Optional

from .error_con_200 import lee_json
from .sinadef import motivo
from .vias_puntos import _DE_PROVIAS, INTERRUMPIDO, MAX_ILEGIBLES, MINIMO, PAGINAS, PROVIAS, NoSeSabe, Punto, lee_provias

ESQUEMA = "enso-desvios/1"
GRUPO = "desvios-escritos"
_BASE = "https://wsgcv.proviasnac.gob.pe/emergenciavial/EmergenciaVial/"
#: Con los filtros que manda su propio mapa.
PANEL = _BASE + "PanelGetEmergenciaList?fecha=&idDepartamento=&idZonal=&searchValue=&histo=false&idTipoAdministracion=1_2_4_5_6"
FICHA = _BASE + "GetEmergenciaContent?idEmergenciaVial="
#: La dirección con que el resumen entra al índice del recolector: no es la de ningún pedido.
RESUMEN = _BASE + "GetEmergenciaContent#desvios-escritos"
NOTA = "«texto» son palabras de Provías Nacional en la fecha de «actualizado». No confirma que esa ruta esté abierta."

#: Fichas por noche. El 1 de enero de 2027 había 24 cierres; si hay más, las que faltan se leen en las noches siguientes.
MAX_FICHAS = 80
PAUSA_S = 2.0
#: Para todo esto en una noche. 80 fichas con su pausa tardan unos 4 minutos.
PLAZO_S = 360
#: Fallas seguidas con que se deja de pedir, y fichas sueltas que pueden fallar sin dar la lectura por incompleta.
MAX_SEGUIDAS, MAX_SUELTAS = 3, 2
#: Con esto, o con una verificación antirobots, el servidor se negó: las demás fichas darían lo mismo y no se insiste.
CORTE_HTTP = frozenset({401, 403, 407, 429, 451})
VERIFICACION = "challenge"
#: Una ficha que no se vuelve a leer en estos días deja de valer.
GUARDA_DIAS = 7
#: Más días que estos entre la última actualización de Provías y la lectura: el texto se marca ``antiguo``.
ANTIGUO_DIAS = 7
MAX_TEXTO, MAX_CAMPO = 600, 160
#: Qué parte de los puntos del mapa tiene que estar en el panel para creer que son la misma lista.
MIN_COMUNES = 0.5

NO_HAY, SIN_DATO, ESCRITO, DUDOSO = "no-hay", "sin-dato", "escrito", "dudoso"
CLASES = (NO_HAY, SIN_DATO, ESCRITO, DUDOSO)
RETIRADO = "[dato retirado]"
_R = re.escape(RETIRADO)


# ---------- el texto ----------

#: Fecha o progresiva (285+100), código de vía (PE-1SD, LM-101) y coordenada del Perú: cifras que no son un teléfono.
_NO_ES_TELEFONO = r"(?:\d{1,4}\s?\+\s?\d{3}(?!\d)|\d{1,2}/\d{1,2}/\d{2,4}|-\d{1,2}[.,]\d{3,}|\b[A-Za-z]{2}-\d{1,4}[A-Za-z]{0,2}\b)"
_CIFRAS = re.compile(rf"({_NO_ES_TELEFONO})|(?<![\d+])(?:\+|00)?\d(?:[\s().\-/]{{0,3}}\d){{6,}}")
_CONTACTO = re.compile(
    r"[\w.+\-]{1,64}\s?(?:@|\(at\)|\[at\]|\barroba\b)\s?[\w\-]+(?:\.[\w\-]+)*|(?:https?://|www\.)\S+"
    r"|\b[\w\-]{1,64}\.(?:com|pe|net|org|gob|info|me|ly|gl)(?:\.pe)?(?:/\S*)?\b", re.I)
#: Desde estas palabras hasta el fin de la frase puede venir el nombre de una persona o la forma de ubicarla. El punto de una
#: abreviatura («Ing. Juan…») no acaba la frase.
_TITULO = r"(?:ing|arq|lic|t[eé]c|cap|cmdte|cmte|sgto|sub\s?oficial|dra?|srta|sra|sr|telf?|tlf|cel)"
_PERSONA = re.compile(
    r"(?:\b(?:contact\w*|comunicarse|llamar|coordinar con|whats?app|wsp|tel[eé]fonos?|telfs?|tlfs?|celular(?:es)?|cel|rpc|rpm|anexo|correo|e-?mail"
    r"|dni|ruc|responsable|encargad[oa]|residente|supervisor[a]?|a cargo del?)\b"
    rf"|\b{_TITULO}(?:\.|\b)(?!\s+de\b)(?=\s*[^\W\d_]))(?:\b(?:{_TITULO}|nro)\.|[^;\n.)])*", re.I)


def _llano(texto: str) -> str:
    """En minúsculas, sin tildes y solo con letras, cifras y espacios: para comparar, nunca para mostrar."""
    letras = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", letras).split())


def _sin_marcas(texto: str) -> str:
    """Sin etiquetas ni entidades de HTML, sin caracteres de control ni invisibles, y con los espacios juntos."""
    for _ in range(2):  # «&amp;lt;br&amp;gt;»: hay sistemas que codifican dos veces
        texto = html.unescape(texto)
    texto = re.sub(r"<[^<>]{0,200}>", " ", texto)
    texto = "".join(" " if c.isspace() else c for c in unicodedata.normalize("NFC", texto)
                    if c.isspace() or unicodedata.category(c)[0] != "C")
    return " ".join(texto.split())


def _sin_contactos(texto: str) -> str:
    limpio = _CIFRAS.sub(lambda m: m.group(1) or RETIRADO, _CONTACTO.sub(RETIRADO, texto))
    # Junto a un teléfono o un correo suele ir el nombre de quien contesta: se va todo lo que hay entre comas.
    trozos = (" " + RETIRADO if RETIRADO in t else t for t in re.split(r"([;.,()])", limpio))
    limpio = _PERSONA.sub(RETIRADO, "".join(trozos))
    return " ".join(re.sub(rf"{_R}(?:[\s,:/\-]*{_R})+", RETIRADO, limpio).split()).replace("( ", "(")


def _corta(texto: str, tope: int) -> str:
    return texto if len(texto) <= tope else texto[:tope - 1].rsplit(" ", 1)[0].rstrip(" ,;:-") + "…"


def limpia(texto: object, tope: int = MAX_CAMPO) -> str:
    """Un campo de Provías listo para publicarse: sin marcas, sin datos de contacto y hasta ``tope`` letras."""
    if not isinstance(texto, str):
        return ""
    # Antes de las expresiones regulares: un campo de varios MB no puede costar la corrida. Después, el corte que se ve.
    return _corta(_sin_contactos(_sin_marcas(texto[:tope * 8])), tope)


#: Maneras de decir que no hay ruta. Solo valen si son todo el texto.
_NO_HAY = re.compile(
    r"(?:por el momento |actualmente |a la fecha )?(?:"
    r"no(?: se)?(?: (?:cuenta|tiene|existen?|hay|dispone|presenta|registra|identifica))?(?: (?:con|de))?(?: (?:una?|ningun[oa]?|otras?))?"
    r"|(?:sin|ningun[oa]?)(?: otras?)?)"
    r"(?: (?:rutas?|vias?|desvios?|caminos?|pases?|accesos?)(?: (?:alternas?|alternativ[oa]s?|altern[oa]s?|de desvios?))?| alternativas?)?"
    r"(?: (?:por el momento|actualmente|a la fecha|disponibles?))?")
_FORMAS = ("nosecuenta", "nosecuentaconrutaalterna", "nosecuentaconrutasalternas", "nocuentaconrutaalterna", "noexisterutaalterna",
           "nohayrutaalterna", "sinrutaalterna", "ninguna")
_VACIO = frozenset({"", "na", "n a", "no aplica", "s d", "sd", "sin dato", "sin datos", "sin informacion", "null", "none", "nan", "undefined", "x", "xx",
                    "xxx", "test", "prueba", "0"})
#: Palabras que quitan o condicionan el paso: con una de estas, un texto que nombra una ruta no dice sin más que la haya.
_PERO = re.compile(r"\b(?:no|ni|sin|nunca|ningun[oa]?|tampoco|cerrad[oa]s?|cierre|interrumpid[oa]s?|intransitables?|bloquead[oa]s?|colapsad[oa]s?|suspendid[oa]s?"
                   r"|evalua\w*|definir|pendientes?|confirmar|posibles?|proyect\w*|ejecu\w*|construccion|habilitar\w*|habilitara|rehabilit\w*|verific\w*|coordin\w*"
                   r"|restring\w*|afectad[oa]s?|esper\w*|limpieza|lluvias?|huaicos?|derrumbes?|inund\w*)\b")
#: Algo que nombra por dónde: un código de vía, un kilómetro, una palabra de camino con su nombre o dos lugares unidos por una raya. Un «por»
#: no basta: «restringido por lluvias».
_POR_DONDE = re.compile(r"\b[A-Z]{2}\s?-\s?\d{1,4}[A-Z]{0,2}\b|\bkm\b|\d\+\d{3}|\b(?:ruta|v[ií]a|carretera|desv[ií]o|variante|trocha|camino|puente|avenida|av|dv|emp)\b"
                        r"[\s.:]*[^\W_]|[^\W\d_]{3,}\s*[-–—/]\s*[^\W\d_]{3,}", re.I)
_SOLO_SI = re.compile(r"(?:si\b ?)?(?:se )?(?:(?:cuenta|existen?|hay|tiene)\b ?)?(?:con ?)?(?:una? ?)?(?:(?:rutas?|vias?|desvios?)(?: altern\w+)?)?")


def _dice_que_no(llano: str) -> bool:
    if _NO_HAY.fullmatch(llano):
        return True
    junto = llano.replace(" ", "").replace("n0", "no")
    # Errores de tecleo («NO SE CUNETA», «NOSE CUENTA»). Tiene que empezar negando: «se cuenta con…» se parece mucho y dice lo contrario.
    return junto.startswith(("no", "sin", "ning")) and any(SequenceMatcher(None, junto, f).ratio() >= 0.88 for f in _FORMAS)


def clase(texto: str) -> str:
    """Qué es un texto ya limpio. Ante la duda, ``dudoso``: nunca se inventa una ruta ni se niega una que pueda estar escrita."""
    llano = _llano(texto.replace(RETIRADO, " "))
    if llano in _VACIO:
        return DUDOSO if RETIRADO in texto else SIN_DATO
    if _dice_que_no(llano):
        return NO_HAY
    if _PERO.search(llano) or _SOLO_SI.fullmatch(llano) or not _POR_DONDE.search(texto.replace(RETIRADO, " ")):
        return DUDOSO
    return ESCRITO


#: En el relato de la ficha, que alguien pasa por otra parte.
_MENCION = re.compile(r"\b(?:(?:ruta|via|camino|pase|paso|acceso|carril)s? (?:\w+ )?(?:altern\w*|provisional\w*|de desvio)|desvios?|by ?pass|variantes?)\b")


def _dia(texto: object, hoy: date) -> Optional[date]:
    """«31/12/2026» (o con guiones, o con la hora detrás). Una fecha que no existe, futura o de otra época no vale."""
    m = re.match(r"\s*(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", texto) if isinstance(texto, str) else None
    try:
        dia = date(int(m[3]), int(m[2]), int(m[1])) if m else None
    except ValueError:
        return None
    return dia if dia and date(2000, 1, 1) <= dia <= hoy + timedelta(days=1) else None


def lee_ficha(cuerpo: bytes, id_: int, hoy: date) -> dict:
    """Lo que se publica de la ficha de un cierre. Lanza ``NoSeSabe`` si no es la suya o si ya no trae el campo: que falte no es «no hay»."""
    try:
        sobre = lee_json(cuerpo)
    except ValueError:
        raise NoSeSabe("la ficha no es un JSON que se pueda leer") from None
    datos = sobre.get("data") if isinstance(sobre, dict) else None
    if not isinstance(datos, dict) or not datos:
        raise NoSeSabe("la ficha llegó vacía")
    if str(datos.get("IdEmergenciaVial")) != str(id_):
        raise NoSeSabe("la ficha es de otra emergencia")
    crudo = datos.get("RutasAlt", 0)
    if crudo is not None and not isinstance(crudo, str):
        raise NoSeSabe("la ficha ya no trae el campo de la ruta alterna como texto")
    return _desvio(crudo or "", datos, hoy)


def _desvio(crudo: str, datos: dict, hoy: date) -> dict:
    texto = limpia(crudo, MAX_TEXTO)
    dia = _dia(datos.get("FechaActualizacion"), hoy)
    d = {"clase": clase(texto), "texto": texto if clase(texto) != SIN_DATO else None, "actualizado": dia.isoformat() if dia else None,
         "antiguo": (hoy - dia).days > ANTIGUO_DIAS if dia else None}
    resto = " ".join(x[:20_000] for x in (datos.get("UltimaActualizacion"), datos.get("Descripcion")) if isinstance(x, str))
    marcas = {"cortado": texto.endswith("…") and len(_sin_marcas(crudo[:MAX_TEXTO * 8])) > MAX_TEXTO, "retirado": RETIRADO in texto,
              # El campo dice «no se cuenta» y el relato de la misma ficha habla de un desvío: quien lo muestre no puede afirmar que no hay.
              "otra_mencion": d["clase"] != ESCRITO and bool(_MENCION.search(_llano(resto)))}
    return {**d, **{k: True for k, v in marcas.items() if v}}


# ---------- los cierres ----------

class Cierres(NamedTuple):
    filas: list[dict]
    #: Interrumpidos en el panel que el mapa no dibuja, y puntos que no se pudieron leer en alguna de las dos listas.
    solo_en_panel: int
    ilegibles: int


def _del_panel(x: dict, hoy: date) -> dict:
    dia = _dia(x.get("Fecha"), hoy)
    return {"id": int(x["IdEmergenciaVial"]), "estado": _DE_PROVIAS[x["CodigoCondicionTransito"]], "ruta": limpia(x["Ruta"], 20),
            "km": [limpia(x.get("ProgresivaIni"), 20), limpia(x.get("ProgresivaFin"), 20)], "tramo": limpia(x.get("Tramo")),
            "sector": limpia(x.get("Sector")), "tipo": limpia(x.get("TipoEmergencia")), "desde": dia.isoformat() if dia else None}


def lee_panel(cuerpo: bytes, hoy: date) -> tuple[dict[int, dict], int]:
    """Las filas del panel por su número, y cuántas no se pudieron leer."""
    try:
        datos = lee_json(cuerpo)
    except ValueError:
        raise NoSeSabe("la lista del panel no es un JSON que se pueda leer") from None
    filas = datos.get("data") if isinstance(datos, dict) else None
    if not isinstance(filas, list):
        raise NoSeSabe("la lista del panel ya no trae «data»")
    if len(filas) < MINIMO:
        raise NoSeSabe(f"la lista del panel trae {len(filas)} filas y se esperaban al menos {MINIMO}: no se sabe si faltan")
    buenas: dict[int, dict] = {}
    ilegibles = 0
    for x in filas:
        try:
            f = _del_panel(x, hoy)
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            ilegibles += 1
        else:  # repetida: vale la que dice que no se pasa
            if f["estado"] == INTERRUMPIDO or f["id"] not in buenas:
                buenas[f["id"]] = f
    if ilegibles > len(filas) * MAX_ILEGIBLES:
        raise NoSeSabe(f"no se pudieron leer {ilegibles} de {len(filas)} filas del panel: la lista cambió de forma")
    return buenas, ilegibles


def _marca_repetidos(filas: list[dict]) -> None:
    """El mismo lugar con dos números: se leen las dos fichas, que pueden decir cosas distintas, y la segunda apunta a la primera."""
    primero: dict[tuple, int] = {}
    for f in filas:
        igual = primero.setdefault((f["ruta"], *f["km"]), f["id"])
        if igual != f["id"] and all(f["km"]):
            f["mismo_lugar_que"] = igual


def cierres(mapa: bytes, panel: bytes, hoy: date) -> Cierres:
    """Los puntos que están en las dos listas y que alguna da por interrumpidos: con el paso cortado, vale el peor de los dos estados."""
    lista = lee_provias(mapa)
    del_panel, malas = lee_panel(panel, hoy)
    puntos: dict[int, Punto] = {p.id: p for p in lista.puntos}
    comunes = puntos.keys() & del_panel.keys()
    if len(comunes) < len(puntos) * MIN_COMUNES:
        raise NoSeSabe(f"solo {len(comunes)} de los {len(puntos)} puntos del mapa están en el panel: no son la misma lista")
    filas = [{**{k: v for k, v in del_panel[i].items() if k != "estado"}, "lat": puntos[i].lat, "lon": puntos[i].lon}
             for i in sorted(comunes) if INTERRUMPIDO in (puntos[i].estado, del_panel[i]["estado"])]
    _marca_repetidos(filas)
    solos = sum(f["estado"] == INTERRUMPIDO and i not in puntos for i, f in del_panel.items())
    return Cierres(filas, solos, lista.ilegibles + malas)


# ---------- la noche ----------

def lee_resumen(cuerpo: bytes) -> dict:
    """El resumen que publica el recolector. Lanza ``NoSeSabe`` si no es uno de estos."""
    try:
        r = lee_json(cuerpo)
    except ValueError:
        raise NoSeSabe("el resumen no es un JSON que se pueda leer") from None
    if not isinstance(r, dict) or r.get("esquema") != ESQUEMA or not isinstance(r.get("cierres"), list) \
            or not all(isinstance(c, dict) and isinstance(c.get("id"), int) for c in r["cierres"]):
        raise NoSeSabe("el resumen tiene otra forma")
    return r


def _hora(iso: object) -> Optional[datetime]:
    try:
        d = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else None


def _vale(v: dict, ahora: datetime) -> bool:
    leido = _hora(v.get("leido"))
    return leido is not None and timedelta(0) <= ahora - leido <= timedelta(days=GUARDA_DIAS) and isinstance(v.get("desvio"), dict)


def _de_antes(filas: list[dict], antes: dict, ahora: datetime) -> None:
    """Pone en cada cierre que sigue lo que ya se sabía de él. Un número que pasó a otra vía es otro cierre, y una lectura vieja no vale."""
    viejos = {(c["id"], c.get("ruta")): c for c in antes.get("cierres") or []}
    for f in filas:
        v = viejos.get((f["id"], f["ruta"])) or {}
        f.update({"desvio": v["desvio"], "leido": v["leido"]} if _vale(v, ahora) else {"desvio": None, "leido": None}, intentado=v.get("intentado"))
        if v.get("falla"):
            f["falla"] = v["falla"]


def _turno(f: dict) -> tuple:
    """Primero las que no fallaron la última vez y, de ellas, las nunca pedidas y las de hace más tiempo. Así unas pocas fichas que fallan
    siempre no detienen cada noche la lectura de las demás, y con más cierres que ``MAX_FICHAS`` todas tienen su noche."""
    return bool(f.get("falla")), str(f.get("intentado") or ""), -f["id"]


def _se_nego(r: dict) -> bool:
    return r.get("status") in CORTE_HTTP or r.get("class") == VERIFICACION or bool(r.get("skipped"))


Pide = Callable[[str], dict]


def _cuerpo(r: dict) -> bytes:
    """El cuerpo de una respuesta que sirvió. Si no, lanza el porqué con palabras de aquí: el motivo se publica en una incidencia, y el
    mensaje de error del servidor puede traer cualquier cosa."""
    estado = r.get("status")
    if r.get("class") == "ok" and r.get("body"):
        return r["body"]
    if r.get("class") == VERIFICACION:
        raise NoSeSabe("una verificación antirobots")
    if estado == 200:
        raise NoSeSabe(f"respondió con {r.get('detected') or 'nada'} que no es lo pedido")
    raise NoSeSabe(f"HTTP {estado}" if estado else motivo(r))


def _una(pide: Pide, f: dict, ahora: datetime, hoy: date) -> dict:
    """Pide la ficha de ``f`` y anota en ella lo leído o por qué no se pudo. Devuelve la respuesta."""
    r = pide(f"{FICHA}{f['id']}")
    f["intentado"] = ahora.isoformat(timespec="seconds")
    f.pop("falla", None)
    try:
        f.update(desvio=lee_ficha(_cuerpo(r), f["id"], hoy), leido=f["intentado"])
    except NoSeSabe as exc:
        f["falla"] = str(exc)[:160]
    return r


def _no_sigue(n: int, total: int, queda: Callable[[], float]) -> str:
    if n >= MAX_FICHAS:
        return f"hay {total} cierres y se leen {MAX_FICHAS} por noche"
    return f"se acabó el plazo con {n} de {total} fichas" if queda() <= 0 else ""


def _ya_no_insiste(r: dict, falla: str, seguidas: int, n: int, total: int) -> str:
    if _se_nego(r):
        return f"el servidor no dio la ficha y no se pidió más ({falla}), con {n} de {total} leídas"
    return f"{seguidas} fichas seguidas fallaron ({falla})" if seguidas >= MAX_SEGUIDAS else ""


def lee_fichas(pide: Pide, filas: Iterable[dict], ahora: datetime, hoy: date, queda: Callable[[], float], espera: Callable[[float], None]) -> str:
    """Lee las fichas por turno, hasta ``MAX_FICHAS``. Devuelve por qué no terminó, o nada si las leyó todas."""
    turno = sorted(filas, key=_turno)
    seguidas = 0
    for n, f in enumerate(turno):
        if para := _no_sigue(n, len(turno), queda):
            return para
        if n:
            espera(PAUSA_S)
        r = _una(pide, f, ahora, hoy)
        seguidas = seguidas + 1 if f.get("falla") else 0
        if seguidas and (para := _ya_no_insiste(r, f["falla"], seguidas, n, len(turno))):
            return para
    fallas = [f["falla"] for f in turno if f.get("falla")]
    return f"fallaron {len(fallas)} de {len(turno)} fichas ({fallas[0]})" if len(fallas) > MAX_SUELTAS else ""


def resumen(c: Cierres, falta: str, antes: dict, ahora: datetime) -> bytes:
    en = ahora.isoformat(timespec="seconds")
    desde = antes.get("incompleto_desde")
    return json.dumps({
        "esquema": ESQUEMA, "pagina": PAGINAS[PROVIAS], "nota": NOTA, "listas": en, "completo": not falta, "falta": falta or None,
        "incompleto_desde": (desde if _hora(desde) else en) if falta else None, "leidas_hoy": sum(f["leido"] == en for f in c.filas),
        "solo_en_panel": c.solo_en_panel, "ilegibles": c.ilegibles, "cierres": c.filas}, ensure_ascii=False).encode()


def _lista(pide: Pide, url: str, nombre: str, ya: Optional[dict] = None) -> bytes:
    try:
        return _cuerpo(ya or pide(url))
    except NoSeSabe as exc:
        raise NoSeSabe(f"no se pudo leer la lista del {nombre}: {exc}") from None


def noche(pide: Pide, antes: bytes = b"", mapa: Optional[dict] = None, *, queda: Callable[[], float] = lambda: float("inf"),
          espera: Callable[[float], None] = time.sleep, ahora: Optional[datetime] = None) -> bytes:
    """El resumen de esta noche. ``antes``: el publicado, para no perder lo ya leído de los cierres que siguen. ``mapa``: la respuesta con la
    lista del mapa, si la corrida ya la pidió: no se pide dos veces, tampoco si falló. Sin las dos listas lanza ``NoSeSabe`` y sigue valiendo el resumen anterior."""
    ahora = ahora or datetime.now(timezone.utc)
    hoy = (ahora - timedelta(hours=5)).date()  # Lima no cambia de hora
    try:
        previo = lee_resumen(antes)
    except NoSeSabe:
        previo = {}
    c = cierres(_lista(pide, PROVIAS, "mapa", mapa), _lista(pide, PANEL, "panel"), hoy)
    _de_antes(c.filas, previo, ahora)
    return resumen(c, lee_fichas(pide, c.filas, ahora, hoy, queda, espera), previo, ahora)


def problema(cuerpo: bytes, ahora: datetime, horas: float) -> str:
    """Por qué el resumen publicado no basta, si hace más de ``horas`` que las fichas se leen a medias. Nada si está bien."""
    try:
        r = lee_resumen(cuerpo)
    except NoSeSabe as exc:
        return str(exc)
    desde = _hora(r.get("incompleto_desde"))
    return str(r.get("falta") or "sin explicar") if desde and ahora - desde > timedelta(hours=horas) else ""
