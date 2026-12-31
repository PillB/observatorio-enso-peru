"""Cuenta aparte del nivel de cada departamento, para la revisión que decide si se publica (``test_nucleo.py``).

Sale solo de ``feed.json`` y de la hora: no usa ``enso.boletin``, ``enso.zonas`` ni las funciones del navegador, para que
un mismo error no esté en lo que se revisa y en quien lo revisa. Por eso repite aquí, en corto, la regla publicada en
docs/boletin.md: el nivel es el del lugar y el del momento.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

#: De qué avisa el Boletín: lo que El Niño trae o agrava. Un aviso solo de calor o de incendios no entra en su tabla.
DEL_BOLETIN = {"lluvias", "huaico", "inundacion", "oleaje", "sequia", "emergencia"}
#: Un aviso puede llegar sin su peligro: el de «precipitaciones para 24 horas» del SENAMHI, rojo, vino así en 8 de 9
#: ediciones reales. Entonces vale lo que dice su titular, y el Boletín no puede callarlo.
DEL_TITULAR = re.compile(r"lluvia|precipitaci|hidrol[óo]gic|\br[íi]o\b|quebrada|huaico|inundaci|oleaje", re.I)
#: Cuántas quebradas anuncia el título: «nivel 3: 5480 quebradas en 641 distritos de…».
QUEBRADAS = re.compile(r":\s*(\d[\d\s.]*) quebradas? en\b")
#: Quien pone el nivel de un aviso que llega por dos vías.
DEL_SENAMHI = "news-senamhi-avisos"


def hora(texto) -> datetime | None:
    """Una fecha que falta o no se entiende es ``None``, como en el sitio: no detiene la cuenta."""
    try:
        t = datetime.fromisoformat((texto or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _con_mapas(aviso: dict) -> bool:
    """¿Dicen sus mapas algún distrito? Si no, vale el nivel que la institución dio al aviso, en todos sus lugares."""
    zonas = (aviso.get("detail") or {}).get("zones")
    return isinstance(zonas, list) and any(z.get("levels") for z in zonas)


def _numero(aviso: dict) -> str | None:
    """«533-2026»: el del SENAMHI, que el INDECI repite como suyo. Son un solo aviso."""
    a = aviso.get("aviso") or {}
    if aviso.get("kind") == "pronostico" and a.get("num"):
        return f"{a['num']}-{a.get('year')}"
    m = re.search(r"\baviso N° (\d+-\d{4})\b", (aviso.get("severity") or {}).get("basis") or "")
    return m[1] if m else None


def _publicados(feed: dict) -> list[dict]:
    return next((g.get("items") or [] for g in feed["groups"] if g["id"] == "alertas"), [])


def avisos(feed: dict, el_mas_alto: bool = False) -> list[dict]:
    """Los avisos del archivo. Uno que llega por varias vías es uno solo: quién manda lo dice ``_autoridad``; sus mapas dicen
    dónde y qué día; si ninguna copia los trae, vale en los lugares que nombra cualquiera. ``el_mas_alto``: si además no dicen el
    mismo nivel, el más alto, que es el que da el Boletín (y dice de quién es); el mapa da el de quien manda."""
    juntos: dict = {}
    for n, a in enumerate(_publicados(feed)):
        juntos.setdefault(_numero(a) or n, []).append(a)
    return [_uno(copias, el_mas_alto) if len(copias) > 1 else copias[0] for copias in juntos.values()]


def _autoridad(aviso: dict) -> int:
    """La lista del SENAMHI, que es donde lo cambia o lo anula; si falta, su mensaje; al final, quien lo difunde."""
    return 2 if aviso.get("source") == DEL_SENAMHI else int(aviso.get("institution") == "SENAMHI")


def _nivel(aviso: dict) -> int:
    return (aviso.get("severity") or {}).get("rank") or 0


def _uno(copias: list[dict], el_mas_alto: bool = False) -> dict:
    manda = max(copias, key=_autoridad)
    con_mapas = [a for a in copias if _con_mapas(a)]
    con_nivel = [a for a in copias if a.get("severity")] or [manda]
    aviso = {**manda, "valid": _plazo(manda, copias), "severity": max(con_nivel, key=_autoridad).get("severity")}
    if con_mapas:
        return {**aviso, "detail": max(con_mapas, key=_autoridad)["detail"]}
    if el_mas_alto:
        aviso["severity"] = max(con_nivel, key=_nivel).get("severity")
    return {**aviso, "geo": {"places": [p for a in copias for p in _lugares(a)]}}


def _plazo(manda: dict, copias: list[dict]) -> dict | None:
    """El de la lista o, si nadie la tiene, el que termina más tarde: un mensaje viejo no da por terminado un aviso alargado."""
    con_fin = [a["valid"] for a in copias if hora((a.get("valid") or {}).get("until"))]
    if not con_fin or _autoridad(manda) == 2:
        return manda.get("valid")
    return {**(manda.get("valid") or con_fin[0]), "until": max((v["until"] for v in con_fin), key=hora)}


def _lugares(aviso: dict) -> list[dict]:
    return (aviso.get("geo") or {}).get("places") or []


def es_del_boletin(aviso: dict) -> bool:
    peligros = set(aviso.get("hazards") or [])
    return bool(peligros & DEL_BOLETIN) or not peligros and bool(DEL_TITULAR.search(aviso.get("title") or ""))


def _hasta_horas(aviso: dict, ahora: datetime, horas: float) -> bool:
    salio = hora(aviso.get("date"))
    return salio is not None and ahora - salio <= timedelta(hours=horas)


def _ya_no(aviso: dict) -> bool:
    """Lo anuló, lo reemplazó o lo terminó su fuente, o cuenta un daño que ya pasó."""
    ficha = aviso.get("aviso") or {}
    return bool(ficha.get("cancelled") or ficha.get("replaced") or aviso.get("ended") or aviso.get("kind") == "reporte")


def rige(aviso: dict, ahora: datetime) -> bool:
    """¿Está vigente? Entre su inicio y su fin o, si no los dice, hasta 24 horas después de publicado."""
    if _ya_no(aviso):
        return False
    v = aviso.get("valid") or {}
    desde, hasta = hora(v.get("from")), hora(v.get("until"))
    if aviso.get("kind") == "pronostico" and desde and hasta:
        return desde <= ahora <= hasta
    propias = aviso.get("currentHours") if aviso.get("kind") in ("pronostico", "en-curso", "deteccion") else None
    return _hasta_horas(aviso, ahora, propias or 24)


def _de_hoy(zona: dict, ahora: datetime) -> bool:
    desde, hasta = hora(zona.get("from")), hora(zona.get("until"))
    return (desde is None or desde <= ahora) and (hasta is None or ahora <= hasta)


def _de_las_zonas(zonas: list[dict], ahora: datetime) -> list[tuple[str, int]]:
    return [(c, int(n)) for z in zonas if _de_hoy(z, ahora) for n, codigos in (z.get("levels") or {}).items()
            for c in codigos]


def _de_su_lista(aviso: dict) -> list[str]:
    """Los distritos de un aviso de quebradas, que los da uno por uno. Vale solo entera: cada fila con su código y, entre todas,
    las quebradas que anuncia el título. Si algo falta, ninguno: un distrito que no está puede ser justo el que falta."""
    filas = (aviso.get("detail") or {}).get("areas") or []
    dice = QUEBRADAS.search(aviso.get("title") or "")
    suman = sum(f.get("n") or 0 for f in filas)
    entera = dice and int(re.sub(r"\D", "", dice[1])) == suman
    return [f["code"] for f in filas] if entera and _con_codigo(filas) else []


def _con_codigo(filas: list[dict]) -> bool:
    return all(f.get("code") for f in filas)


def _de_los_lugares(aviso: dict) -> list[tuple[str, int]]:
    """Los distritos de su lista y, enteros, los departamentos que nombra y de los que la lista no trae ninguno."""
    lista = _de_su_lista(aviso)
    enteros = [p["code"] for p in _lugares(aviso) if p.get("code") and not any(d.startswith(p["code"]) for d in lista)]
    return [(c, _nivel(aviso)) for c in [*lista, *enteros]]


def niveles_de(aviso: dict, ahora: datetime) -> dict[str, int]:
    """El nivel de un aviso en cada lugar que nombra o dibuja, en este momento: por zonas, el de las zonas de hoy; si no
    trae zonas, el suyo en los distritos de su lista o en todos sus lugares."""
    alto: dict[str, int] = {}
    for codigo, n in _de_las_zonas(aviso["detail"]["zones"], ahora) if _con_mapas(aviso) else _de_los_lugares(aviso):
        alto[codigo] = max(n, alto.get(codigo, 0))
    return alto


def por_departamento(feed: dict, ahora: datetime, cuales=lambda aviso: True, el_mas_alto: bool = False) -> dict[str, int]:
    """El nivel más alto que rige ahora en cada uno de los 25 departamentos (0: ninguno con nivel)."""
    alto = {f"{d:02d}": 0 for d in range(1, 26)}
    for a in avisos(feed, el_mas_alto):
        if not rige(a, ahora) or not cuales(a):
            continue
        for codigo, n in niveles_de(a, ahora).items():
            if codigo[:2] in alto:
                alto[codigo[:2]] = max(n, alto[codigo[:2]])
    return alto


def con_aviso_sin_nivel(feed: dict, ahora: datetime) -> set[str]:
    """Los departamentos donde rige un aviso y ninguno trae nivel: no es lo mismo que no tener avisos."""
    altos = por_departamento(feed, ahora)
    return {c[:2] for a in avisos(feed) if rige(a, ahora) for c in niveles_de(a, ahora) if altos.get(c[:2]) == 0}


def en_distrito(feed: dict, ahora: datetime, distrito: str) -> int:
    """El nivel más alto que rige ahora en un distrito: el de su zona o, en un aviso sin zonas, el del aviso si nombra el
    distrito, su provincia o su departamento."""
    alto = 0
    for a in avisos(feed):
        if rige(a, ahora):
            alto = max([alto, *(n for codigo, n in niveles_de(a, ahora).items() if distrito.startswith(codigo))])
    return alto


def un_distrito_por_nivel(feed: dict, ahora: datetime) -> dict[int, str]:
    """Para cada nivel que rige en algún distrito, el primero que lo tiene como el más alto: {3: '020102', 1: …}."""
    nombrados = sorted({c for a in avisos(feed) if rige(a, ahora) for c in niveles_de(a, ahora) if len(c) == 6})
    salida: dict[int, str] = {}
    for codigo in nombrados:
        salida.setdefault(en_distrito(feed, ahora, codigo), codigo)
    return salida


def _inicios(aviso: dict) -> list[datetime]:
    """Cuándo empieza un aviso y cuándo empieza cada una de sus zonas."""
    plazos = [aviso.get("valid") or {}, *((aviso.get("detail") or {}).get("zones") or [])]
    return [t for t in (hora(p.get("from")) for p in plazos) if t]


def rojos_que_vienen(feed: dict, ahora: datetime) -> set[str]:
    """Los departamentos donde un aviso ya publicado llega a rojo más adelante. Un rojo solo empieza cuando empieza un aviso o
    una de sus zonas: se mira en cada uno de esos momentos, por lejos que estén."""
    futuros = {t for a in avisos(feed) for t in _inicios(a) if t > ahora}
    return {d for t in futuros for d, n in por_departamento(feed, t).items() if n == 3}


def rojo_sin_lugar(feed: dict, ahora: datetime) -> bool:
    """¿Rige un rojo cuya fuente no dice dónde? Una amenaza de tsunami del PTWC, por ejemplo, para todo el litoral."""
    return any(rige(a, ahora) and not _con_mapas(a) and not _de_los_lugares(a) and _nivel(a) == 3
               for a in avisos(feed))
