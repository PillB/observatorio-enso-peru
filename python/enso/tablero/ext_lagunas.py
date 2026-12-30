"""El semáforo de las lagunas glaciares que vigila el INAIGEM: Palcacocha, Carhuacocha, Gangrajanca, Lazohuntay y Upiscocha.

Es la misma lectura pública, sin usuario, que usa su visor en tiempo real: la lista de estaciones trae el semáforo de cada una y otra
dirección, su nivel del agua, sus umbrales y la hora de la medición.

* **El color es el del INAIGEM.** Aquí no se calcula: si el nivel y el semáforo no coinciden, vale el semáforo.
* **Un verde puede no tener una medición detrás.** El 28 de diciembre de 2026, Palcacocha y Carhuacocha estaban en verde sin publicar
  su nivel: la fila lo dice.
* **Una estación que desaparece de la lista es un hueco**, no un verde: se compara con las cinco conocidas. Una nueva se avisa, y no
  se muestra hasta agregarla a ``LAGUNAS``, porque su departamento no viene en la respuesta.
"""

from __future__ import annotations

from datetime import datetime
from typing import Callable, NamedTuple, Optional

from .ext_base import LIMA, Contexto, EscalaCambiada, Fuente, FuenteCaida, Lectura, _json, ambito, campo, desde_iso, horas, hueco, indicador, iso, no_futura, numero

VISOR = "https://cenmgem.inaigem.gob.pe/monitoreo-tiempo-real"
API = "https://monitoreo-api.inaigem.gob.pe/api/public/stations"
INAIGEM = Fuente("inaigem-lagunas", "INAIGEM", "Semáforo de las lagunas glaciares", VISOR, "Información pública (Ley N° 27806)", "observado", 3, "rios")
#: Una estación mide cada pocos minutos. Pasado este tiempo, su nivel ya no dice cómo está la laguna.
MAX_HORAS_MEDIDA = 3
NOMBRE = "Semáforo de la laguna"
ESCALA = "INAIGEM, semáforo de lagunas glaciares"
SIN_COLOR = "El INAIGEM le pone un color que el Tablero no conoce"
SIN_COMPROBAR = "No se pudo leer su nivel: su verde no está comprobado"
SIN_LEER = "no se pudo leer su nivel"
SIN_NIVEL = "sin nivel publicado"
#: Memoria de las lagunas que no estaban en verde, y por cuántas horas se sigue diciendo si dejan de poder leerse.
ALTAS, HORAS_ALTA = "lagunas-altas", 72
#: El aviso de que nada respondió y solo se muestra esa memoria.
POR_MEMORIA = "tablero-lagunas-por-memoria"
COLORES = {"verde": 0, "amarillo": 1, "naranja": 2, "rojo": 3}


class Laguna(NamedTuple):
    nombre: str
    distrito: str


#: Código de la estación → laguna y distrito en que cae su punto, según los límites del INDECI (``enso.limites``).
LAGUNAS = {"HID-ANC-PALC01-2025": Laguna("Palcacocha", "020105"), "HID-HUA-CARH01-2026": Laguna("Carhuacocha", "101004"),
           "HID-HCO-GANG01-2024": Laguna("Gangrajanca", "101001"), "HID-HUA-LAZUN01-2026": Laguna("Lazohuntay", "120101"),
           "HID-CUS-UPIS01-2026": Laguna("Upiscocha", "081210")}


def _donde(codigo: str) -> dict:
    laguna = LAGUNAS[codigo]
    return {"nivel": "estacion", "codigo": codigo, "nombre": f"{laguna.nombre} ({ambito(laguna.distrito[:2])['nombre']})"}


def _metros(v: float, decimales: int = 2) -> str:
    return f"{v:.{decimales}f}".replace(".", ",")


def _hasta_el_critico(valor: float, umbrales: Optional[dict]) -> str:
    """Cuánto falta para el umbral crítico, o cuánto lo pasa. Sin umbrales publicados no dice nada; si vienen sin el crítico, la fuente cambió."""
    critico = campo(umbrales, "umbral_crit") if umbrales is not None else None
    if critico is None:
        return ""
    cm = round((numero(critico, "umbral crítico") - valor) * 100)
    lejos = f"{abs(cm)} cm" if abs(cm) < 100 else f"{_metros(abs(cm) / 100)} m"
    if cm == 0:
        return ", justo en su umbral crítico"
    return f", a {lejos} de su umbral crítico" if cm > 0 else f", {lejos} sobre su umbral crítico"


def _medida(cuerpo: bytes, clave: str, ahora: datetime) -> Optional[tuple[datetime, str]]:
    """(hora de la medición, lo que dice), o ``None`` si la estación no publica su nivel."""
    m = _json(cuerpo, clave)
    valor = campo(m, "value")
    if valor is None:
        return None
    umbrales = campo(m, "thresholds")
    if not isinstance(umbrales, (dict, type(None))):
        raise FuenteCaida("los umbrales de una laguna cambiaron de forma")
    valor = numero(valor, "nivel de la laguna")
    return no_futura(desde_iso(campo(m, "measured_at")), ahora), f"{_metros(valor)} m s. n. m.{_hasta_el_critico(valor, umbrales)}"


def _nivel(color: str, dice: str) -> dict:
    return {"rango": COLORES[color], "texto": f"{color.capitalize()}: {dice}", "escala": ESCALA, "original": color}


def _lee_medida(ctx: Contexto, e: dict) -> tuple[Optional[datetime], str]:
    """(hora de la medición, si la hay; lo que dice)."""
    clave = f"laguna-{LAGUNAS[e['codigo']].nombre.lower()}.json"
    try:
        return _medida(ctx.pedir(clave, f"{API}/{int(numero(campo(e, 'id'), 'estación'))}/map-state"), clave, ctx.ahora) or (None, SIN_NIVEL)
    except FuenteCaida:
        return None, SIN_LEER


def _alta(ctx: Contexto, hasta: Optional[datetime], dice: str) -> str:
    """Lo que dice un color alto, con la hora de su medición y si la estación calló."""
    if hasta is None:
        return dice
    callada = "; la estación no manda nada más nuevo" if horas(ctx.ahora, hasta) > MAX_HORAS_MEDIDA else ""
    return f"{dice}, medido el {hasta.astimezone(LIMA):%d/%m a las %H:%M}{callada}"


def _fila(ctx: Contexto, e: dict) -> dict:
    """Un color alto vale aunque su medición falte o sea vieja, y lo dice: la estación puede callar justo en el evento, y el INAIGEM lo
    mantiene en su lista. Por eso su hora es la de la lista: con la de la medición, el navegador lo daría por atrasado minutos después.
    Un verde, no: sin medición de estas horas no se sabe."""
    codigo, color = e["codigo"], e["semaforo"]
    hasta, dice = _lee_medida(ctx, e)
    if color != "verde":
        return indicador(f"laguna:{codigo}", "rios", NOMBRE, "nivel", INAIGEM, _donde(codigo), COLORES[color], ctx.ahora, nivel_=_nivel(color, _alta(ctx, hasta, dice)))
    if dice == SIN_LEER:
        return _falta(codigo, SIN_COMPROBAR)
    tarde = "La estación no manda una medición nueva hace más de 3 horas" if hasta and horas(ctx.ahora, hasta) > MAX_HORAS_MEDIDA else None
    return indicador(f"laguna:{codigo}", "rios", NOMBRE, "nivel", INAIGEM, _donde(codigo), COLORES[color], hasta or ctx.ahora, nivel_=_nivel(color, dice), atrasado=tarde)


def _estaciones(ctx: Contexto) -> list[dict]:
    lista = _json(ctx.pedir("lagunas-estaciones.json", API), "las lagunas").get("estaciones")
    if not isinstance(lista, list) or not lista or not all(isinstance(e, dict) and isinstance(e.get("codigo"), str) for e in lista):
        raise FuenteCaida("la lista de lagunas llegó vacía o cambió de forma")
    return lista


def _falta(codigo: str, motivo: str) -> dict:
    return hueco(f"laguna:{codigo}", "rios", NOMBRE, "nivel", INAIGEM, _donde(codigo), motivo)


def _una(ctx: Contexto, codigo: str, e: Optional[dict]) -> dict:
    if e is None:
        return _falta(codigo, "El INAIGEM no la incluye en su lista")
    if e.get("activa") is False:
        return _falta(codigo, "El INAIGEM la da por inactiva")
    return _fila(ctx, e) if e.get("semaforo") in COLORES else _falta(codigo, SIN_COLOR)


def _avisos(filas: list[dict], nuevas: list[str]) -> list[tuple[str, str]]:
    mudas = [f["ambito"]["nombre"] for f in filas if f["motivo"] in (SIN_COLOR, SIN_COMPROBAR) or f["nivel"] and f["nivel"]["texto"].endswith(SIN_LEER)]
    avisos = [("tablero-fila-ilegible", f"color o nivel de las lagunas: {len(mudas)} sin leer; la primera: {mudas[0]}")] if mudas else []
    return avisos + ([("tablero-laguna-nueva", f"el INAIGEM vigila {len(nuevas)} que el Tablero no muestra; la primera: {nuevas[0][:40]}")] if nuevas else [])


def _comprueba(por_codigo: dict[str, dict]) -> None:
    """Un color raro en una sola es un hueco; en todas, la fuente cambió de escala."""
    conocidas = [e for c, e in por_codigo.items() if c in LAGUNAS]
    if not conocidas:
        raise FuenteCaida("la lista de lagunas no trae ninguna de las conocidas")
    if not any(e.get("semaforo") in COLORES for e in conocidas):
        raise EscalaCambiada("el semáforo de las lagunas trae colores que no conocemos", repr(conocidas[0].get("semaforo"))[:40])


def _publica(dice: str, antes: Optional[bool]) -> Optional[bool]:
    """Si una laguna alta publica su nivel. Una lectura que falló no lo dice: queda lo que se sabía, o ``None``."""
    if dice.endswith(SIN_LEER):
        return antes
    return antes is True or not dice.endswith(SIN_NIVEL)


def _sabida(fila: dict, antes: dict) -> bool:
    """Si la lectura de hoy vale por sí sola. Un verde sin nivel no baja a una alta que sí lo publicaba: su estación puede estar dañada."""
    if fila["estado"] != "vigente":
        return False
    return bool(fila["valor"]) or antes.get("publica") is False or not fila["nivel"]["texto"].endswith(SIN_NIVEL)


def _estaba(ctx: Contexto, fila: dict) -> dict:
    """Una que estaba alta y hoy no se puede saber sigue diciendo cómo estaba, con su hora: el aluvión puede dañar la estación o hacer que
    salga de la lista. La baja un verde con su nivel, o uno sin nivel si tampoco lo publicaba estando alta."""
    memoria, codigo = ctx.estado.setdefault(ALTAS, {}), fila["ambito"]["codigo"]
    antes = memoria.get(codigo) or {}
    if _sabida(fila, antes):
        memoria.pop(codigo, None)
        if fila["valor"]:
            memoria[codigo] = {"nivel": fila["nivel"], "hora": fila["datosHasta"], "publica": _publica(fila["nivel"]["texto"], antes.get("publica"))}
        return fila
    if not antes or horas(ctx.ahora, desde_iso(antes["hora"])) > HORAS_ALTA:
        memoria.pop(codigo, None)
        return fila
    hora = desde_iso(antes["hora"])
    motivo = f"Estaba en {antes['nivel']['original']} el {hora.astimezone(LIMA):%d/%m a las %H:%M}. {fila['motivo'] or 'Ahora sale en verde, sin su nivel'}"
    return indicador(fila["id"], "rios", NOMBRE, "nivel", INAIGEM, fila["ambito"], antes["nivel"]["rango"], hora, nivel_=antes["nivel"], atrasado=motivo)


def _de_antes(ctx: Contexto, exc: FuenteCaida) -> Lectura:
    """Si hoy no responde nada, las que estaban altas; si ninguna lo estaba, es una fuente caída como las demás."""
    filas = [_estaba(ctx, _falta(codigo, f"INAIGEM: {exc}")) for codigo in LAGUNAS]
    altas = [desde_iso(f["datosHasta"]) for f in filas if f["datosHasta"]]
    if not altas:
        raise exc
    detalle = " ".join(f"{exc} {f'[{exc.tecnico}]' if exc.tecnico else ''}".split())
    return Lectura(filas, max(altas), (len(filas), 0), f"No se pudo leer: {exc}", [(POR_MEMORIA, f"no llegaron las lagunas: {detalle}")])


def _de_hoy(ctx: Contexto) -> Lectura:
    por_codigo = {e["codigo"]: e for e in _estaciones(ctx)}
    _comprueba(por_codigo)
    filas = [_una(ctx, codigo, por_codigo.get(codigo)) for codigo in LAGUNAS]
    leidas = [f for f in filas if f["estado"] == "vigente"]
    nuevas = sorted(set(por_codigo) - set(LAGUNAS))
    hasta = max((f["datosHasta"] for f in filas if f["datosHasta"]), default=iso(ctx.ahora))
    return Lectura([_estaba(ctx, f) for f in filas], desde_iso(hasta), (len(filas), len(leidas)), f"{len(leidas)} de {len(filas)} lagunas leídas", _avisos(filas, nuevas))


def lagunas(ctx: Contexto) -> Lectura:
    try:
        return _de_hoy(ctx)
    except FuenteCaida as exc:
        return _de_antes(ctx, exc)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(INAIGEM, lagunas)]
