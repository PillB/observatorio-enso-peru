"""El mapa del Tablero (docs/tablero/mapa/mapa-tablero.html): qué hay en cada pantalla y dónde va cada cosa.

Es un solo archivo que se abre con doble clic. Una persona marca en él dónde quiere trabajar y lo devuelve de una de dos
formas: pega en la conversación el texto que copia el botón, o entrega el archivo guardado. Esta herramienta pasa esas
marcas a la copia de docs/ y vuelve a armar el archivo cuando cambian sus partes o el Tablero.

Uso (desde python/):
    python -m tools.tablero_mapa --marcas ARCHIVO     # las marcas que vengan en ARCHIVO (o en «-», la entrada) pasan a docs/
    python -m tools.tablero_mapa --hecha m1,m3 --pr 260   # esas marcas ya están en el PR 260
    python -m tools.tablero_mapa --resumen [ARCHIVO]  # el texto para la descripción del PR; sin ARCHIVO, el de docs/
    python -m tools.tablero_mapa --capturas           # vuelve a copiar cada pantalla del Tablero (Playwright, un minuto)
    python -m tools.tablero_mapa --propuesta CARPETA  # copia la vista del PR abierto desde otro «git worktree»
    python -m tools.tablero_mapa --sin-propuesta      # la quita, cuando ya tiene su lugar
    python -m tools.tablero_mapa                      # arma el archivo con lo que hay en docs/tablero/mapa/fuente/
    python -m tools.tablero_mapa --check              # 0 si está al día, 1 si no; no escribe nada

Las marcas de docs/ se conservan siempre, salvo con ``--marcas``. Las reglas sobre ellas viven en ``fuente/logica.mjs``,
que también usa la página, así que hace falta Node. Sale con 2 si falta algo para trabajar.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CARPETA = RAIZ / "docs/tablero/mapa"
FUENTE = CARPETA / "fuente"
MAPA = CARPETA / "mapa-tablero.html"
SIN_MARCAS = '{\n "schema": "mapa-tablero/1",\n "guardado": null,\n "marcas": [],\n "respuestas": {}\n}'


class Falta(Exception):
    """Algo que quien corre la herramienta puede arreglar; el mensaje dice qué."""


def _lee(nombre: str) -> str:
    return (FUENTE / nombre).read_text(encoding="utf-8")


def en_html(valor: object) -> str:
    """JSON que se puede poner dentro de un <script>, con una pantalla por línea para que el diff se lea."""
    def texto(v: object) -> str:
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))

    if isinstance(valor, dict) and isinstance(valor.get("pantallas"), dict):
        pantallas = ",\n".join(f"{texto(k)}:{texto(v)}" for k, v in valor["pantallas"].items())
        resto = ",\n".join(f"{texto(k)}:{texto(v)}" for k, v in valor.items() if k != "pantallas")
        crudo = f'{{{resto},\n"pantallas":{{\n{pantallas}\n}}}}'
    else:
        crudo = texto(valor)
    return crudo.replace("</", "<\\/").replace("<!--", "\\u003c!--")


def _bloque(pagina: str, id_: str) -> str:
    m = re.search(rf'<script type="application/json" id="{id_}">(.*?)</script>', pagina, re.DOTALL)
    if not m:
        raise Falta(f"El mapa no tiene el bloque «{id_}».")
    return m.group(1).strip()


def actual() -> tuple[dict, str]:
    """Las copias de pantalla y las marcas que hay en docs/."""
    if not MAPA.exists():
        raise Falta("Todavía no hay mapa. Primero: python -m tools.tablero_mapa --capturas")
    pagina = MAPA.read_text(encoding="utf-8")
    return json.loads(_bloque(pagina, "capturas")), _bloque(pagina, "marcas")


def fuente() -> dict:
    datos = json.loads(_lee("lugares.json"))
    datos.pop("_doc")
    return {**datos, "copia": _lee("copia.css")}


def guion() -> str:
    """logica.mjs y mapa.js en un solo guion: así el archivo no pide nada, y la huella de la CSP lo cubre entero."""
    pagina = re.sub(r"^import .*?;\n", "", _lee("mapa.js"), flags=re.MULTILINE)
    return f"\n{_lee('logica.mjs')}\n{pagina}".replace("</script", "<\\/script")


def arma(capturas: dict, marcas: str) -> str:
    codigo = guion()
    partes = {
        "HUELLA": base64.b64encode(hashlib.sha256(codigo.encode("utf-8")).digest()).decode("ascii"), "CSS": _lee("mapa.css").strip(),
        "MARCAS": marcas, "FUENTE": en_html(fuente()), "CAPTURAS": en_html(capturas), "GUION": codigo,
    }
    return re.sub(r"\{\{([A-Z]+)\}\}", lambda m: partes[m.group(1)], _lee("plantilla.html"))


def reglas(texto: str, capturas: dict, antes: str = SIN_MARCAS, hechas: list[str] | None = None, pr: int | None = None) -> dict:
    """Lee, revisa y resume unas marcas con las mismas reglas que la página. ``antes`` son las que hay en docs/."""
    node = shutil.which("node")
    if not node:
        raise Falta("Hace falta Node para leer las marcas (https://nodejs.org).")
    pedido = json.dumps({"fuente": fuente(), "capturas": capturas, "texto": texto, "antes": antes, "hechas": hechas or [], "pr": pr})
    r = subprocess.run([node, str(FUENTE / "cli.mjs")], input=pedido, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise Falta(f"Node no pudo leer las marcas: {r.stderr.strip()[-400:]}")
    respuesta = json.loads(r.stdout)
    if "error" in respuesta:
        raise Falta(respuesta["error"])
    return respuesta


def _texto_de(origen: str) -> str:
    if origen == "-":
        return sys.stdin.read()
    try:
        return Path(origen).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Falta(f"No pude leer {origen}: {e}") from e


def _escribe(capturas: dict, marcas: str) -> None:
    MAPA.write_text(arma(capturas, marcas), encoding="utf-8", newline="\n")
    print(f"Escrito: {MAPA.relative_to(RAIZ)} ({MAPA.stat().st_size // 1024} KB)")


def pasa_marcas(texto: str, hechas: list[str] | None = None, pr: int | None = None) -> None:
    capturas, antes = actual()
    r = reglas(texto, capturas, antes, hechas, pr)
    _escribe(capturas, r["json"])
    for id_ in r["ajenos"]:
        print(f"Aviso: «{id_}» no está en este mapa. La marca se conserva; pregunta a qué lugar corresponde hoy.")
    for dicha in r["perdidas"]:
        print(f"Aviso: ya no viene «{dicha}». Pregunta si la quitó o si entregó una copia anterior.")
    print(f"Marcas: {r['marcas']}\n\n{r['resumen']}")


def _con_capturas(propuesta: str | None, todas: bool) -> dict:
    from tools import tablero_mapa_capturas as camara

    datos, antes = fuente(), actual()[0] if MAPA.exists() else {}
    base = camara.toma(RAIZ, datos) if todas or not antes else {k: v for k, v in antes.items() if k != "propuesta"}
    vista = camara.toma_propuesta(RAIZ, datos, Path(propuesta).resolve()) if propuesta else antes.get("propuesta")
    return {**base, **({"propuesta": vista} if vista else {})}


def _opciones() -> argparse.ArgumentParser:
    a = argparse.ArgumentParser(description="El mapa del Tablero: armarlo, pasarle marcas y resumirlas.")
    a.add_argument("--marcas", metavar="ARCHIVO")
    a.add_argument("--hecha", metavar="IDS")
    a.add_argument("--pr", type=int)
    a.add_argument("--resumen", metavar="ARCHIVO", nargs="?", const="")
    a.add_argument("--capturas", action="store_true")
    a.add_argument("--propuesta", metavar="CARPETA")
    a.add_argument("--sin-propuesta", action="store_true")
    a.add_argument("--check", action="store_true")
    return a


def _revisa() -> int:
    al_dia = arma(*actual()) == MAPA.read_text(encoding="utf-8")
    print("El mapa está al día." if al_dia else "El mapa no coincide con docs/tablero/mapa/fuente/. Corre: python -m tools.tablero_mapa")
    return 0 if al_dia else 1


def _resume(origen: str) -> int:
    capturas, marcas = actual()
    print(reglas(_texto_de(origen) if origen else marcas, capturas)["resumen"])
    return 0


def _rearma(o: argparse.Namespace) -> int:
    marcas = actual()[1] if MAPA.exists() else SIN_MARCAS
    capturas = _con_capturas(o.propuesta, o.capturas) if o.capturas or o.propuesta else actual()[0]
    if o.sin_propuesta:
        capturas.pop("propuesta", None)
    _escribe(capturas, marcas)
    return 0


def _pasa(o: argparse.Namespace) -> int:
    pasa_marcas(_texto_de(o.marcas) if o.marcas else actual()[1], o.hecha.split(",") if o.hecha else None, o.pr)
    return 0


def main(argv: list[str] | None = None) -> int:
    o = _opciones().parse_args(argv)
    try:
        if o.check:
            return _revisa()
        if o.resumen is not None:
            return _resume(o.resumen)
        return _pasa(o) if o.marcas or o.hecha else _rearma(o)
    except Falta as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
