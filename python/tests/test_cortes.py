"""Ningún corte callado en las páginas públicas ni en el Boletín.

Más de treinta listas del sitio mostraban las primeras N sin decir que había más, y una persona leía que su distrito, su
lugar o su peligro no estaba. Cada una era un ``.slice(0, N)`` o un ``[:N]`` escrito a mano. Aquí se anota cada corte que queda, con el
texto del mismo archivo que dice cuántos faltan o con la razón por la que no es una lista. Uno nuevo hace fallar la prueba:
use ``corta`` o ``joinEs`` (``public/assets/js/lib/lista.js``), ``join_es`` (``enso/boletin.py``), o anótelo aquí.

No mira ``public/assets/js/tablero/*.js`` (el tablero con cuenta), ni si el texto sale en el momento justo: eso lo prueban
las pruebas de cada página."""
import re
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
JS = REPO / "public/assets/js"
#: Largos que cortan una fecha ISO, un UBIGEO o una inicial, no una lista.
DE_TEXTO = {"1", "2", "4", "7", "10", "13", "16", "19"}
CORTE_JS = re.compile(r"[\w\])]+\.slice\(0, ?([A-Za-z_][\w.]*|\d+)\)")
CORTE_PY = re.compile(r"[\w\])]+\[:([A-Za-z_]\w*|\d+)\]")

#: archivo -> {corte: lo que dice cuántos faltan, tal como está escrito en ese archivo}
SE_CUENTAN = {
    "alertmap.js": {"rows.slice(0, 6)": "y ${rows.length - 6} provincias más", "items.slice(0, 3)": "y ${items.length - 3} más",
                    "rows.slice(0, 14)": "y ${rows.length - shown.length} avisos más", "rows.slice(0, 12)": "y ${rows.length - 12} ${unit} más."},
    "app.js": {"outlets.slice(0, 3)": " y ${c.outlets.length - 3} más"},
    "avisos-hoy.js": {"de.slice(0, 3)": "'otros peligros'"},
    "boletin.js": {"0).slice(0, TOP)": "Y ${rated.length - TOP} departamentos más con avisos",
                   "rated.slice(0, TOP)": "Hay ${same} departamentos", "ch.slice(0, 6)": "Y ${ch.length - 6} cambios más."},
    "historico-tabla.js": {"rows.slice(0, T.shown)": "Mostrar ${n0(Math.min(PAGE, left))} más"},
    "historico.js": {"sorted.slice(0, shown)": "(quedan ${n0(sorted.length - shown)})", "ana.slice(0, 15)": "Y ${n0(ana.length - 15)} más",
                     "zc.slice(0, 15)": "Y ${n0(zc.length - 15)} más", "reports.slice(0, 12)": "Y ${n0(reports.length - 12)} más"},
    "tablero/publico/dengue-vistas.js": {"todas.slice(0, PRIMERAS)": "quedan = todas.length - salen.length"},
    "tablero/publico/tormentas.js": {"filas.slice(0, 3)": "Y ${filas.length - 3} más en la lista.",
                                     "todos.slice(0, EN_LISTA)": "Llegan a 10 % o más ${todos.length} de ${total}."},
    "tablero/tormentas/lugares.js": {")).slice(0, tope)": "return { total: hay.length, lugares:"},
    "boletin.py": {"parts[:3]": "; y en otros {n}", "xs[:limit]": "y {len(xs) - limit} más", "changes[:limit]": "more_changes(left)",
                   "rated[:TOP]": "más con avisos", "ch[:3]": "more_changes(", "rated[:5]": "len(rated) - 5",
                   "0][:TOP]": 'Los {len(top) or ""} departamentos más críticos'},
}
#: archivo -> {corte: por qué no esconde nada}
NO_SON_LISTA = {
    "historico-detalle.js": {"1]).slice(0, n)": "topEntries: quien la llama elige n y titula «los más»",
                             "d)).slice(0, 6)": "bajo «Los que más daños reportan»; todos están en la tabla de registros",
                             "v).slice(0, 12)": "bajo «Cuencas con más…», con el total arriba"},
    "historico-lectura.js": {"area.slice(0, n)": "código UBIGEO"},
    "historico-model.js": {"u.slice(0, n)": "código UBIGEO"},
    "historico-tabla.js": {"t.slice(0, n)": "texto con «…», entero al abrirlo"},
    "historico.js": {"1]).slice(0, 3)": "los tipos más frecuentes de una frase", "desc.slice(0, 420)": "texto con «…», entero en la tabla",
                     ").slice(0, TBL.shown)": "las filas que ya se ven en la tabla"},
    "lib/lista.js": {"lista.slice(0, tope)": "es ``corta``: devuelve cuántos faltan"},
    "lib/zones.js": {"c.slice(0, digits)": "código UBIGEO"},
    "tablero/tormentas/lugares.js": {").slice(0, 80)": "el largo de un nombre escrito por la persona"},
    "tablero/tormentas/mapa.js": {"tormentas.slice(0, CON_RECORRIDO)": "las flechas de las tormentas más grandes; el mapa pinta todas"},
    "zona.js": {"out.slice(0, n)": "los distritos más cercanos que se piden", "0])).slice(0, 5)": "bajo «con más personas en riesgo»",
                "m.slice(0, 3)": "abreviatura de un mes"},
    "boletin.py": {"1][:3]": "abreviatura de un mes", "][:3]": "los tres primeros tras «sobre todo en»", "rep[:3]": "titulares de muestra; la cuenta va en ``reports``",
                   "0][:300]": "la primera frase de un resumen", "])[:5]": "los distritos «sobre todo en» del CENEPRED",
                   "recent[:KEEP_RECENT]": "las ediciones que guarda el canal Atom"},
    "boletin_img.py": {"t[:n]": "texto con «...» en la imagen"},
}


def _cortes(ruta: Path, patron: re.Pattern) -> Counter:
    return Counter(m.group(0) for m in patron.finditer(ruta.read_text(encoding="utf-8")) if m.group(1) not in DE_TEXTO)


def _archivos() -> dict[str, tuple[Path, re.Pattern]]:
    carpetas = (JS, JS / "lib", JS / "tablero/publico", JS / "tablero/tormentas")
    paginas = {f.relative_to(JS).as_posix(): (f, CORTE_JS) for c in carpetas for f in sorted(c.glob("*.js"))}
    return paginas | {n: (REPO / "python/enso" / n, CORTE_PY) for n in ("boletin.py", "boletin_img.py")}


@pytest.mark.parametrize("nombre", _archivos())
def test_cada_corte_dice_cuantos_faltan_o_por_que_no_es_una_lista(nombre):
    hay = _cortes(*_archivos()[nombre])
    anotados = Counter([*SE_CUENTAN.get(nombre, {}), *NO_SON_LISTA.get(nombre, {})])
    assert not hay - anotados, f"{nombre}: corte sin anotar {dict(hay - anotados)}: diga cuántos faltan (corta, joinEs, join_es) y anótelo aquí"
    assert not anotados - hay, f"{nombre}: ya no existe {dict(anotados - hay)}: quítelo de la lista"


@pytest.mark.parametrize("nombre, corte, dice", [(n, c, d) for n, cs in SE_CUENTAN.items() for c, d in cs.items()])
def test_el_texto_que_cuenta_los_que_faltan_sigue_en_el_archivo(nombre, corte, dice):
    assert dice in _archivos()[nombre][0].read_text(encoding="utf-8"), f"{nombre}: {corte} se quedó sin «{dice}»"


@pytest.mark.parametrize("texto, patron, halla", [
    ("rows.slice(0, 14)", CORTE_JS, ["14"]), ("[...m].sort().slice(0, TOP).map(f)", CORTE_JS, ["TOP"]), ("x.slice(0, T.shown)", CORTE_JS, ["T.shown"]),
    ("fecha.slice(0, 10)", CORTE_JS, ["10"]), ("x.slice(1, 3)", CORTE_JS, []), ('s["places"][:6]', CORTE_PY, ["6"]), ("x[1:6]", CORTE_PY, [])])
def test_el_buscador_ve_los_cortes_y_no_otra_cosa(texto, patron, halla):
    assert [m.group(1) for m in patron.finditer(texto)] == halla
