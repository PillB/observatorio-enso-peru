"""La ruta de cada fuente que no responde en todas partes: por dónde se lee, cuándo respondió, qué la frena y a quién le toca.

Sale de lo medido (``registry/reachability.json``) y de lo decidido (``registry/candidatas.json``), y se escribe en
``registry/RUTAS.md`` junto con el registro (``tools.build_registry``). Lo que responde fuera del Perú solo se cuenta.
"""

from __future__ import annotations

from datetime import datetime
from typing import NamedTuple, Optional

from . import causas, registry

LUGARES = {"actions": "GitHub", "n8n": "n8n", "peru": "el Perú"}
CANALES = {"peru-server": "recolector del Perú", "actions": "corrida de GitHub", "n8n": "n8n"}


class Fila(NamedTuple):
    fuente: str
    url: str
    causa: str
    ruta: str
    respondio: str
    hacer: str


def _ultima_buena(medida: dict) -> str:
    """El día más reciente en que respondió bien, y desde dónde."""
    buenas = [(dia[:10], donde) for k, donde in LUGARES.items() if (r := medida.get(k)) and (dia := r.get("at" if r.get("class") == "ok" else "ok_at"))]
    return "{} desde {}".format(*max(buenas)) if buenas else "nunca, desde que se mide"


def _diagnostico(url: str, medida: dict) -> tuple[str, str]:
    """(causa, qué hacer) de una URL medida; ("", "") si responde fuera del Perú."""
    fuera, peru = medida.get("us"), medida.get("peru")
    causa = causas.diagnostica(url, fuera, peru)
    if not causa:
        return "", ""
    falta = causas.falta(fuera, peru) if causa == causas.SIN else ""
    c = causas.CAUSAS[causa]
    nueva = _lleva_a(medida) if causa == causas.DIRECCION else ""
    hacer = f"medirla {falta}" if falta else f"probar {nueva}, a donde lleva ahora" if nueva else c.hacer
    return causa, f"{c.quien}: {hacer}"


def _lleva_a(medida: dict) -> str:
    """A dónde lleva ahora una dirección que se mudó, visto desde el Perú o, si no se pidió ahí, desde fuera."""
    return next((r["lleva_a"] for r in (medida.get("peru"), medida.get("us")) if r and r.get("lleva_a")), "")


def _mudadas(reg: dict, reach: dict, ref: Optional[datetime]) -> list[str]:
    """Las que todavía sirven su contenido desde otro servidor: hay que cambiarlas antes de que apaguen la vieja."""
    filas = []
    for s in reg["sources"]:
        for url in s["by_url"]:
            medida = registry.geoblock(url, reach, ref)
            if (nueva := _lleva_a(medida)) and not _diagnostico(url, medida)[0]:
                filas.append(f"- [{s['name']}]({url}) lleva a {nueva}")
    return filas or ["Ninguna."]


def _del_registro(s: dict, reach: dict, ref: Optional[datetime]) -> list[Fila]:
    filas = []
    for url, r in s["by_url"].items():
        causa, hacer = _diagnostico(url, medida := registry.geoblock(url, reach, ref))
        if causa and not r.get("reader"):  # un feed que se lee como lector de feeds sí tiene ruta
            ruta = ", ".join(CANALES[c] for c in r["channels"]) or "ninguna"
            filas.append(Fila(s["name"], url, causa, ruta, _ultima_buena(medida), hacer))
    return filas


def _de_candidata(c: dict, reach: dict, ref: Optional[datetime]) -> Fila:
    medida = registry.geoblock(c["url"], reach, ref) if c.get("sonda") else {}
    a_mano = c.get("medido") or {}
    # Lo que midió la sonda manda sobre lo anotado a mano.
    medida = {**medida, "us": medida.get("us") or a_mano.get("fuera"), "peru": medida.get("peru") or a_mano.get("peru")}
    if c.get("causa"):
        causa, hacer = c["causa"], f"{causas.CAUSAS[c['causa']].quien}: {causas.CAUSAS[c['causa']].hacer}"
    else:
        causa, hacer = _diagnostico(c["url"], medida)
    visto = _ultima_buena({"actions": medida["us"], **medida} if not medida.get("actions") else medida)
    return Fila(f"{c['fuente']} ({c['medida']})", c.get("url") or "", causa, f"{c['ruta']}. Respaldo: {c['respaldo']}", visto, hacer or "nadie; vea su nota")


def _tabla(filas: list[Fila], responde: str) -> list[str]:
    def celda(x: str) -> str:
        return x.replace("|", "\\|")

    return ["| Fuente | Causa | Ruta que se usa | Respondió bien | A quién le toca |", "|---|---|---|---|---|"] + [
        f"| {f'[{celda(f.fuente)}]({celda(f.url)})' if f.url else celda(f.fuente)} | "
        f"{causas.CAUSAS[f.causa].dice if f.causa else responde} | {celda(f.ruta)} | {f.respondio} | {celda(f.hacer)} |" for f in filas]


def _notas(candidatas: list[dict]) -> list[str]:
    return [f"- **{c['fuente']}.** {' '.join(x for x in (c.get('prueba'), c['nota']) if x)}" for c in candidatas]


def escribe(reg: dict, reach: dict, candidatas: list[dict]) -> str:
    """El texto de ``registry/RUTAS.md``. Las fechas salen de lo medido, no del reloj: sin mediciones nuevas no cambia."""
    ref = registry.newest_at(reach)
    filas = [f for s in reg["sources"] for f in _del_registro(s, reach, ref)]
    total = sum(len(s["by_url"]) for s in reg["sources"])
    solo_peru = [f for f in filas if f.causa == causas.FUERA]
    otras = [f for f in filas if f.causa != causas.FUERA]
    dia = ref.date().isoformat() if ref else "sin mediciones"
    return "\n".join([
        "# Rutas de las fuentes que no responden en todas partes", "",
        "Archivo generado por `python -m tools.build_registry`: no se edita a mano. Las causas son las de `python/enso/causas.py`.", "",
        f"Medición más reciente: {dia}. De {total} direcciones del registro, {total - len(filas)} responden fuera del Perú o se leen como "
        f"lector de feeds, {len(solo_peru)} solo responden en el Perú y {len(otras)} fallan por otra causa.", "",
        "## Solo responden en el Perú", "", *_tabla(solo_peru, ""), "",
        "## Fallan por otra causa", "", *_tabla(otras, ""), "",
        "## Se mudaron y todavía responden", "",
        "Contestan desde otro servidor. Conviene poner la dirección nueva en el registro antes de que apaguen la vieja.", "",
        *_mudadas(reg, reach, ref), "",
        "## Fuera del registro", "",
        "Rechazaron un pedido alguna vez y hoy se usa otra ruta. Vienen de `registry/candidatas.json`.", "",
        *_tabla([_de_candidata(c, reach, ref) for c in candidatas], "su página responde a nuestro programa"), "",
        *_notas(candidatas), ""])
