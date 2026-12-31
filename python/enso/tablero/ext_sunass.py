"""Cortes de agua y de desagüe en curso, en todo el país: el registro de interrupciones de la SUNASS.

Cada empresa de agua anota ahí sus cortes, programados e imprevistos, con la hora en que prevé reponer el servicio. Un
corte cuenta como «en curso» entre su inicio y esa hora **prevista**: el registro no confirma que el agua haya vuelto.

De cada corte en curso se dice su tipo de interrupción y el servicio afectado, que es lo que decide qué hacer: uno
programado se avisó antes y uno imprevisto no. El registro no trae la provincia: da la oficina, la empresa y su zonal. El
distrito, las conexiones y las horas seguidas los agrega ``ext_sunass_detalle``.

La búsqueda es un formulario público, sin sesión ni verificación. El último mes pesa 12 MB y tarda 21 s, así que solo se
pide entero una vez al día; en las demás corridas se piden los tres últimos días (1 MB) y se conservan los cortes más
viejos que siguen abiertos.
"""

from __future__ import annotations

import html
import re
from datetime import datetime, timedelta
from typing import Callable, Optional

from ..textnorm import fold
from . import ext_sunass_detalle as detalle
from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, codigo_dep, departamentos,
                       HORAS_HECHO, de_esta_corrida, desde_iso, enviar, horas, hueco, indicador, iso)

BASE = "https://aplicaciones.sunass.gob.pe/Interrupciones"
PAGINA, BUSCAR = f"{BASE}/consultaInterrupcion.html", f"{BASE}/buscarInterrupcion.html"
#: La hora del dato es la del último corte anotado. En diciembre se anotan unos 45 al día: 24 horas sin ninguno es una falla.
SUNASS = Fuente("sunass-cortes", "SUNASS", "Registro de interrupciones del servicio", PAGINA,
                "Información pública (Ley N° 27806)", "reporte", 24, "agua")
DETALLE = Fuente("sunass-detalle", "SUNASS", "Cortes en curso, uno por uno, con su tipo y servicio", PAGINA, SUNASS.licencia,
                 "reporte", HORAS_HECHO, "agua")
DIAS_CORTOS, DIAS_LARGOS, TOPE_FILAS = 3, 31, 5000
#: Las columnas que se leen y su título, sin tildes. Si se mueven, la tabla entera deja de valer.
_COLUMNAS = {1: "codigo", 3: "region", 6: "estado", 7: "fecha/hora de registro preliminar", 9: "fecha/hora de inicio",
             10: "fecha/hora prevista de restablecimiento", 11: "fecha/hora prevista de reapertura",
             4: "eps", 5: "zonal", 12: "tipo de interrupcion", 13: "servicio afectado", 14: "motivo"}
_TIPOS, _SERVICIOS = ("imprevista", "programada"), ("agua potable", "alcantarillado")
_ESTADOS = ("completo", "incompleto", "anulado")
#: La «región» es la oficina de la SUNASS: Áncash tiene dos.
_OFICINAS = {"HUARAZ": "02", "CHIMBOTE": "02"}
CALLAO, LIMA_DEP = "07", "15"
#: Una empresa que anotaba 8 cortes o más en un mes y lleva 14 días sin anotar ninguno se calló: su cero no dice que haya agua. De
#: diciembre de 2025 a diciembre de 2026 eso pasó con una de las 47 empresas en una semana cualquiera. La EPS Grau, de Piura, no
#: anota desde el 11 de diciembre de 2026, con miles de familias sin agua según la prensa, y el tablero decía 0 cortes.
CALLADA_DIAS, CALLADA_CORTES, CALLADA_OLVIDO = 14, 8, 365


def _pregunta(desde: str, hasta: str) -> dict:
    """Los campos del formulario: agua potable y alcantarillado, por fecha de inicio."""
    todos = {k: "-1" for k in ("odBusqueda", "epsBusqueda", "sedeBusqueda", "estadoBusqueda", "tipoInterrupcionBusqueda")}
    return {"pagina": "1", "limite": str(TOPE_FILAS), "txtFilter": "", **todos, "tipoServicioBusqueda": "-1",
            "fechaRegistroDesde": "", "fechaRegistroHasta": "", "fechaInicioDesde": desde, "fechaInicioHasta": hasta}


def busca(dias: int) -> Callable:
    """El diálogo con el buscador: primero su página, con las reglas del observatorio (robots.txt, verificaciones)."""
    def dialogo(fetcher, _url: str) -> bytes:
        fetcher.get([PAGINA], archive=False)
        hoy = datetime.now(LIMA)
        r = enviar(fetcher, BUSCAR, data=_pregunta(f"{hoy - timedelta(days=dias):%d/%m/%Y}", f"{hoy:%d/%m/%Y}"))
        if r.status_code != 200:
            raise FuenteCaida(f"su buscador respondió HTTP {r.status_code}")
        return r.content
    return dialogo


DIALOGOS = {"sunass-cortos.html": busca(DIAS_CORTOS), "sunass-largos.html": busca(DIAS_LARGOS)}


# --- La tabla de resultados ----------------------------------------------------------------------------------------------

def _textos(fila: str, etiqueta: str) -> list[str]:
    celdas = re.findall(rf"<{etiqueta}\b[^>]*>(.*?)</{etiqueta}>", fila, re.S)
    return [" ".join(html.unescape(re.sub(r"<[^>]+>", " ", c)).split()) for c in celdas]


def _hora(texto: str, formato: str = "%d/%m/%y %H:%M") -> datetime:
    try:
        return datetime.strptime(texto, formato).replace(tzinfo=LIMA).astimezone(UTC)
    except ValueError as exc:
        raise FuenteCaida(f"una hora del registro no se lee: {texto[:30]!r}") from exc


def _departamento(oficina: str) -> str:
    return _OFICINAS.get(oficina) or codigo_dep(oficina)


def _empresa(eps: str, zonal: str) -> str:
    """«SEDAPAL, Comas»; sin repetir la zonal cuando es el nombre de la empresa."""
    return eps if not zonal or zonal == eps else f"{eps}, {zonal if len(zonal) < 4 else zonal.title()}"


#: Las dos horas previstas difieren en una o dos horas. Más que esto es un mes o un día mal escrito: el corte 079643 decía
#: 28/12/26 en una y 28/01/27 en la otra.
DISTAN = timedelta(days=3)


def _fin(inicio: datetime, *previstas: datetime) -> datetime:
    """La más tardía de las dos horas previstas o, si una está mal escrita, la más temprana que siga al inicio."""
    posibles = [p for p in previstas if p > inicio] or list(previstas)
    return min(posibles) if max(posibles) - min(posibles) > DISTAN else max(posibles)


def _corte(celdas: list[str]) -> Optional[dict]:
    """Un corte, o ``None`` si está anulado."""
    if len(celdas) != 18:
        raise FuenteCaida(f"el registro trae una fila de {len(celdas)} columnas")
    estado, tipo, servicio = (fold(celdas[i]).lower() for i in (6, 12, 13))
    if estado not in _ESTADOS or tipo not in _TIPOS or servicio not in _SERVICIOS:
        raise FuenteCaida(f"un corte trae un estado o servicio desconocido, o un tipo de interrupción desconocido: {[celdas[i][:20] for i in (6, 12, 13)]}")
    if estado == "anulado":
        return None
    inicio = _hora(celdas[9])
    return {"estado": estado, "dep": _departamento(celdas[3]), "inicio": iso(inicio),
            "fin": iso(_fin(inicio, _hora(celdas[10]), _hora(celdas[11]))), "anotado": iso(_hora(celdas[7], "%d/%m/%y %H:%M:%S")),
            "tipo": tipo, "servicio": servicio, "motivo": celdas[14].lower(), "empresa": _empresa(celdas[4], celdas[5])}


def _filas(pagina: str) -> list[list[str]]:
    """Las filas del registro. La página trae otras tablas (los adjuntos): una del registro lleva su código de seis cifras."""
    todas = (_textos(f, "td") for f in re.findall(r"<tr\b.*?</tr>", pagina, re.S))
    return [c for c in todas if len(c) > 1 and re.fullmatch(r"\d{6}", c[1])]


def _completa(pagina: str, filas: list) -> None:
    """Las columnas en su sitio y todas las filas que la página dice tener."""
    titulos = [fold(t) for t in _textos(pagina, "th")]
    if len(titulos) != 18 or any(titulos[i] != t for i, t in _COLUMNAS.items()):
        raise FuenteCaida("la tabla del registro cambió de columnas")
    total = re.search(r"Mostrando \d+ - \d+ de (\d+) registros", pagina)
    dice = int(total[1]) if total else None
    if not filas or dice != len(filas):
        raise FuenteCaida(f"el registro dice tener {'un total ilegible de' if dice is None else dice} cortes y llegaron {len(filas)}")


def tabla(cuerpo: bytes) -> dict[str, dict]:
    """Código → corte, sin los anulados."""
    pagina = cuerpo.decode("utf-8", errors="replace")
    filas = _filas(pagina)
    _completa(pagina, filas)
    leidos = {c[1]: _corte(c) for c in filas}
    return {k: c for k, c in leidos.items() if c}


# --- La memoria y el indicador -------------------------------------------------------------------------------------------

def _conocidos(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """La lista del último mes. Una vez al día se rehace: una empresa puede haber cambiado la hora de un corte viejo."""
    guardado = ctx.estado.get("sunass")
    if guardado and ("empresas" not in guardado or any("estado" not in c for c in guardado["cortes"].values())):
        guardado = None  # una memoria de antes de leer el estado del registro o las empresas: se rehace
    if guardado and horas(ctx.ahora, desde_iso(guardado["completa"])) < 24:
        return guardado, []
    try:
        cortes = tabla(ctx.pedir("sunass-largos.html", BUSCAR))
        return {"completa": iso(ctx.ahora), "cortes": cortes, "empresas": _empresas((guardado or {}).get("empresas", {}), cortes)}, []
    except FuenteCaida as exc:
        if not guardado:  # sin memoria faltarían los cortes viejos que siguen abiertos
            raise
        return guardado, [("tablero-fuente-caida", f"no llegó el registro del último mes: {exc}")]


def _empresas(antes: dict[str, dict], cortes: dict[str, dict]) -> dict[str, dict]:
    """Empresa → (departamento, su última anotación, cuántas tuvo en un mes). De una que calla queda lo que anotaba: al mes ya no
    sale en la búsqueda."""
    out = dict(antes)
    por_empresa: dict[str, list[dict]] = {}
    for c in cortes.values():
        por_empresa.setdefault(c["empresa"].split(", ")[0], []).append(c)
    for nombre, suyos in por_empresa.items():
        ultimo, antigua = max(suyos, key=lambda c: c["anotado"]), antes.get(nombre)
        calla = antigua and antigua["ultimo"] == ultimo["anotado"]
        out[nombre] = {"dep": ultimo["dep"], "ultimo": ultimo["anotado"], "cortes": max(len(suyos), antigua["cortes"] if calla else 0)}
    return out


def _calladas(empresas: dict[str, dict], recientes: dict[str, dict], ahora: datetime) -> dict[str, tuple[str, datetime]]:
    """Departamento → (empresa, desde cuándo no anota), de las que anotaban seguido y se callaron."""
    hablan = {c["empresa"].split(", ")[0] for c in recientes.values()}
    out = {}
    for nombre, e in sorted(empresas.items()):
        ultimo = desde_iso(e["ultimo"])
        if nombre not in hablan and e["cortes"] >= CALLADA_CORTES and CALLADA_DIAS <= (ahora - ultimo).days <= CALLADA_OLVIDO:
            out[e["dep"]] = (nombre, ultimo)
    return out


def _cortes(ctx: Contexto) -> tuple[dict[str, dict], list[tuple[str, str]]]:
    guardado, dichos = _conocidos(ctx)
    recientes = tabla(ctx.pedir("sunass-cortos.html", BUSCAR))
    desde = iso(ctx.ahora - timedelta(days=DIAS_CORTOS))
    # Uno reciente que ya no figura fue anulado; uno viejo se conserva hasta la hora en que prevé terminar.
    todos = {k: c for k, c in guardado["cortes"].items() if c["inicio"] < desde} | recientes
    # Los que terminaron hace poco también se guardan: la hora en que volvió el agua dice si otro corte de la zona lo continúa. Y los
    # repetidos: si la empresa corrige o anula el que vale, el otro vuelve a contar.
    ctx.estado["sunass"] = {**guardado, "cortes": {k: c for k, c in todos.items() if c["fin"] > desde}}
    fuera = detalle.repetidos(todos, "estado", lambda c: tuple(c[k] for k in ("empresa", "fin", "tipo", "servicio", "motivo")))
    ctx.capas["sunass-repetidos"] = sum(_en_curso(todos[k], ctx.ahora) for k in fuera)
    ctx.capas["sunass-calladas"] = _calladas(guardado["empresas"], recientes, ctx.ahora)
    return {k: c for k, c in todos.items() if k not in fuera}, dichos


def _en_curso(corte: dict, ahora: datetime) -> bool:
    return desde_iso(corte["inicio"]) <= ahora < desde_iso(corte["fin"])


def _es_agua(c: dict) -> bool:
    return c["servicio"] == "agua potable"


def _uno(codigo: str, c: dict) -> dict:
    """Un corte en curso. Su hora es la de inicio: ordena de lo más nuevo a lo más antiguo. Uno solo de desagüe va aparte: hay agua."""
    fin = desde_iso(c["fin"]).astimezone(LIMA)
    familia = "corte-desague" if not _es_agua(c) else "corte-imprevisto" if c["tipo"] == "imprevista" else "corte-programado"
    nombre = (f"Tipo: {c['tipo']}. Servicio: {c['servicio']}. Motivo: {c['motivo'] or 'no lo dice'}. {c['empresa']}. "
              f"Reposición prevista: {fin:%d/%m %H:%M}")
    return indicador(f"{familia}:{codigo}", "agua", nombre, "corte", DETALLE, ambito(c["dep"]), None, desde_iso(c["inicio"]))


def _imprevisto(codigo: str, donde: dict, cortes: list[dict], hasta: datetime, tarde: Optional[str]) -> dict:
    """Cuántos de estos cortes de agua potable en curso son imprevistos."""
    agua = [c for c in cortes if _es_agua(c)]
    return indicador(f"agua-imprevistos:{codigo}", "agua", "Cortes imprevistos de agua potable",
                     "cortes en curso", SUNASS, donde, sum(c["tipo"] == "imprevista" for c in agua), hasta,
                     denominador=len(agua), atrasado=tarde)


#: Zonales de SEDAPAL sin distritos del Callao. En los 538 cortes de Lima del 28-11 al 28-12-2026 que ya tenían distrito, los 37
#: del Callao fueron de la zonal Callao, que tuvo otros 3 en Lima. De un corte de otra zonal o equipo sin distrito, no se sabe.
_ZONALES_DE_LIMA = {"SEDAPAL, Comas", "SEDAPAL, ATE", "SEDAPAL, VES", "SEDAPAL, Surquillo", "SEDAPAL, SJL", "SEDAPAL, Brena"}


def _quizas_callao(c: dict) -> bool:
    return c["empresa"].startswith("SEDAPAL") and c["empresa"] not in _ZONALES_DE_LIMA


def _del_callao(ctx: Contexto, en_curso: dict[str, dict]) -> tuple[dict[str, dict], int]:
    """(los cortes, con los del Callao en su departamento, y cuántos de Lima podrían ser de ahí). El registro junta a los dos en
    una oficina; el distrito está en la ficha de cada corte y, si aún no la tiene, la zonal descarta a casi todos."""
    fichas = _fichas(ctx)[0]
    ubigeo = {k: fichas.get(k, {}).get("ubigeo", "") for k, c in en_curso.items() if c["dep"] == LIMA_DEP}
    dudosos = sum(not u and _es_agua(en_curso[k]) and _quizas_callao(en_curso[k]) for k, u in ubigeo.items())
    return {k: {**c, "dep": CALLAO} if ubigeo.get(k, "").startswith(CALLAO) else c for k, c in en_curso.items()}, dudosos


def _callao(cortes: list[dict], dudosos: int, hasta: datetime, tarde: Optional[str]) -> dict:
    """Los cortes del Callao. Un cero solo se dice si ninguno de los de Lima puede ser de ahí."""
    base = (f"agua-cortes:{CALLAO}", "agua", "Cortes de agua en curso, de los que ya tienen distrito", "cortes", SUNASS, ambito(CALLAO))
    aqui = _potable([c for c in cortes if c["dep"] == CALLAO])
    if dudosos and not aqui:
        return hueco(*base, f"El registro junta al Callao con Lima, y de {dudosos} de esos cortes todavía no se sabe el distrito")
    return indicador(*base, aqui, hasta, atrasado=tarde)


def _de_departamento(d: str, cortes: list[dict], hasta: datetime, tarde: Optional[str], callada: Optional[tuple]) -> list[dict]:
    aqui = [c for c in cortes if c["dep"] == d]
    base = (f"agua-cortes:{d}", "agua", "Cortes de agua en curso", "cortes", SUNASS, ambito(d))
    if callada and not _potable(aqui):  # un cero de quien no anota no es un cero
        out = [hueco(*base, f"{callada[0]} no anota cortes desde el {_dia(callada[1])}: no se sabe si hay")]
    else:
        out = [indicador(*base, _potable(aqui), hasta, atrasado=tarde)]
    return [*out, _imprevisto(d, ambito(d), aqui, hasta, tarde)] if aqui else out


def _potable(cortes: list[dict]) -> int:
    return sum(map(_es_agua, cortes))


def _dia(t: datetime) -> str:
    return f"{t.astimezone(LIMA):%d/%m}"


def _aclara(calladas: dict[str, tuple[str, datetime]], repetidos: int) -> str:
    quienes = ", ".join(f"{e} (desde el {_dia(t)})" for e, t in calladas.values())
    return ("Según la hora de reposición que prevé cada empresa, sin confirmar" + (f". No anotan: {quienes}" if quienes else "")
            + (f". Sin contar registros que su empresa volvió a anotar: {repetidos}" if repetidos else ""))


def cortes_de_agua(ctx: Contexto) -> Lectura:
    todos, dichos = _cortes(ctx)
    hasta = min(max(desde_iso(c["anotado"]) for c in todos.values()), ctx.ahora)
    tarde = "Nadie anota un corte desde hace más de un día: el registro puede estar detenido"
    tarde = tarde if horas(ctx.ahora, hasta) > SUNASS.max_horas else None
    en_curso = {k: c for k, c in todos.items() if _en_curso(c, ctx.ahora)}
    ctx.capas["sunass"] = ListaAtrasada(hasta, tarde) if tarde else (en_curso, hasta, todos)
    ubicados, dudosos = _del_callao(ctx, en_curso)
    cortes = list(ubicados.values())
    out = [indicador("agua-cortes:PE", "agua", "Cortes de agua en curso", "cortes", SUNASS, dict(PERU), _potable(cortes), hasta,
                     atrasado=tarde), _imprevisto("PE", dict(PERU), cortes, hasta, tarde)]
    calladas = ctx.capas["sunass-calladas"]
    for d in departamentos():
        out += [_callao(cortes, dudosos, hasta, tarde)] if d == CALLAO else _de_departamento(d, cortes, hasta, tarde, calladas.get(d))
    return Lectura(out, hasta, None, tarde or _aclara(calladas, ctx.capas["sunass-repetidos"]), dichos)


def _fichas(ctx: Contexto) -> tuple[dict[str, dict], list[tuple[str, str]]]:
    """La tabla con el distrito de cada corte. Si no llega, los cortes se listan igual, solo con su departamento."""
    if "sunass-fichas" not in ctx.capas:
        try:
            ctx.capas["sunass-fichas"] = detalle.tabla(ctx.pedir(detalle.CLAVE, detalle.CSV)), []
        except FuenteCaida as exc:
            ctx.capas["sunass-fichas"] = {}, [("tablero-fuente-caida", f"no llegó el detalle por distrito de los cortes: {exc}")]
    return ctx.capas["sunass-fichas"]


def _anunciados(ctx: Contexto, fichas: dict[str, dict], todos: dict[str, dict], hasta: datetime, duran: dict[str, detalle.Seguidas]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Los cortes que vienen. Si la tabla es vieja o una de sus horas no se lee faltan ellos, no los que ya están en curso."""
    if not fichas:
        return [], []
    try:
        detalle.al_dia(fichas, todos, ctx.ahora)
        return detalle.anunciados(fichas, DETALLE, ctx.ahora, hasta, duran), []
    except FuenteCaida as exc:
        return [], [("tablero-fila-ilegible", f"no se listan los cortes anunciados: {exc}")]


def _con_detalle(codigo: str, c: dict, ficha: Optional[dict], duran: dict[str, detalle.Seguidas]) -> dict:
    """Un corte en curso con su distrito. El color mide las horas sin agua: uno solo de desagüe no lo lleva."""
    uno = detalle.agrega(_uno(codigo, c), c, ficha, duran)
    return uno if _es_agua(c) else {**uno, "nivel": None}


def uno_por_uno(ctx: Contexto) -> Lectura:
    en_curso, hasta, todos = de_esta_corrida(ctx, "sunass", "el registro de cortes")
    fichas, dichos = _fichas(ctx)
    de_agua = {k: f for k, f in fichas.items() if k not in todos or _es_agua(todos[k])}
    duran = detalle.seguidas(de_agua, todos, ctx.ahora)
    cortes = [_con_detalle(k, c, fichas.get(k), duran) for k, c in sorted(en_curso.items())]
    futuros, fallas = _anunciados(ctx, de_agua, todos, hasta, duran)
    return Lectura([*cortes, *futuros], hasta, detalle="La hora es la de inicio del corte", avisos=[*dichos, *fallas])


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(SUNASS, cortes_de_agua), (DETALLE, uno_por_uno)]
