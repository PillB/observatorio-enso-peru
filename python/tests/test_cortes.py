"""Ningún corte callado en las páginas públicas ni en el Boletín.

Más de treinta listas del sitio mostraban las primeras N sin decir que había más, y una persona leía que su distrito, su
lugar o su peligro no estaba. Cada una era un ``.slice(0, N)`` o un ``[:N]`` escrito a mano. Aquí se anota cada corte que queda, con el
texto del mismo archivo que dice cuántos faltan o con la razón por la que no es una lista. Uno nuevo hace fallar la prueba:
use ``corta`` o ``joinEs`` (``public/assets/js/lib/lista.js``), ``join_es`` (``enso/boletin.py``), o anótelo aquí.

Lo que no ve: una lista cortada de otra forma (un ``for`` con ``break``, un ``filter`` por posición, ``const [a, b] =``), el
``public/assets/js/tablero/*.js`` del tablero con cuenta, los otros módulos de Python, y si el texto sale en el momento justo. Eso lo
prueban las pruebas de cada página."""
import re
from collections import Counter
from pathlib import Path

import pytest

pytestmark = pytest.mark.proceso  # mira cómo está escrito el código: no debe frenar un aviso
REPO = Path(__file__).resolve().parents[2]
JS = REPO / "public/assets/js"
#: Un UBIGEO, una fecha ISO o una inicial: se reconocen por el nombre de lo que se corta y no solo por el largo, porque
#: ``places.slice(0, 4)`` también corta en 4.
DE_TEXTO = re.compile(r"""
    (code|codigo|ubigeo|area|[cu]) (\)?\[:|\??\.slice\(0,\ ) [24] [])]
  | (start|end|period|observed|\w+[aA]t|published|latest|since|from|until|date|fecha|corte|iso|toISOString\(|'9999'|[dst]) \)? (\[:|\??\.slice\(0,\ ) (1|4|7|10|13|16|19) [])]""", re.X)
#: Desde el principio y hasta un tope, que puede ser una cuenta («n || 5»). «Hasta el penúltimo» (-1) no es un tope.
CORTE_JS = re.compile(r"(?:toISOString\(\)|[\w\])}'])+\s*\??\.\s*slice\(\s*0\s*,(?!\s*-)\s*((?:[^(),]|\((?:[^()]|\([^()]*\))*\))+?)\s*\)")
CORTE_PY = re.compile(r"[\w\])}\"']+\[\s*0?\s*:(?!\s*-)\s*([^\[\]:]+(?:\[[^\[\]]*\][^\[\]:]*)?)\]")

#: archivo -> {corte: lo que dice cuántos faltan, tal como está escrito en ese archivo}
SE_CUENTAN = {
    "alertmap.js": {"items.slice(0, 3)": "y ${items.length - 3} más", "items.slice(0, 2)": "y ${items.length - 2} más",
                    "rest.slice(0, 4)": "y ${rest.length - 4} avisos más",
                    "a).slice(0, 2)": "+${a.deps.length - 2}",
                    "rows.slice(0, TL_MAX)": "Se muestran <strong>${shown.length} de ${rows.length}</strong> avisos", "rows.slice(0, 12)": "y ${rows.length - 12} ${unit} más."},
    "app.js": {"outlets.slice(0, 3)": " y ${c.outlets.length - 3} más"},
    "avisos-hoy.js": {"de.slice(0, 3)": "'otros peligros'", "de.slice(0, 4)": "[...partes, 'otros peligros']"},
    "boletin.js": {"0).slice(0, TOP)": "Y ${rated.length - TOP} departamentos más con avisos",
                   "rated.slice(0, TOP)": "Hay ${same} departamentos"},
    "historico-tabla.js": {"rows.slice(0, T.shown)": "Mostrar ${n0(Math.min(PAGE, left))} más"},
    "historico.js": {"sorted.slice(0, shown)": "(quedan ${n0(sorted.length - shown)})", "ana.slice(0, 15)": "Y ${n0(ana.length - 15)} más",
                     "zc.slice(0, 15)": "Y ${n0(zc.length - 15)} más", "reports.slice(0, 12)": "Y ${n0(reports.length - 12)} más"},
    "lib/lugares.js": {"orden.slice(0, tope)": "Aquí van ${vistos} de ${n}"},
    "lib/respuestas-avisos.js": {"suyos.slice(0, CABEN)": ": ${suyos.length}. Los de nivel más alto"},
    "tablero/publico/dengue-vistas.js": {"todas.slice(0, PRIMERAS)": "quedan = todas.length - salen.length"},
    "tablero/publico/tormentas.js": {"filas.slice(0, 3)": "Y ${filas.length - 3} más en la lista.",
                                     "todos.slice(0, EN_LISTA)": "Llegan a 10 % o más ${todos.length} de ${total}."},
    "tablero/tormentas/lugares.js": {"'es')).slice(0, tope)": "return { total: hay.length, lugares:", "faltaban.slice(0, caben)": "no se vigilan, desde"},
    "boletin.py": {"parts[:3]": "; y en otros {n}", "xs[:limit]": "y {len(xs) - limit} más", "changes[:limit]": "more_changes(left)",
                   "rated[:TOP]": "más con avisos", "ch[:3]": "more_changes(", "rated[:5]": "len(rated) - 5",
                   "0][:TOP]": 'Los {len(top) or ""} departamentos más críticos'},
}
#: archivo -> {corte: por qué no esconde nada}
NO_SON_LISTA = {
    "app.js": {"gitSha?.slice(0, 8)": "el código de una versión, abreviado como lo hace git"},
    "alertmap.js": {"s.slice(0, max - 1)": "texto con «…»", "district?.slice(0, 2)": "código UBIGEO"},
    "avisos-hoy.js": {"PHONES.slice(0, 2)": "Defensa Civil y Bomberos, en una frase; los cuatro teléfonos están en el Asistente"},
    "historico-detalle.js": {"1]).slice(0, n)": "topEntries: quien la llama elige n y titula «los más»",
                             "d)).slice(0, 6)": "bajo «Los que más daños reportan»; todos están en la tabla de registros",
                             "v).slice(0, 12)": "bajo «Cuencas con más…», con el total arriba"},
    "historico-lectura.js": {"area.slice(0, n)": "código UBIGEO", "text.slice(0, n)": "texto con «…», entero en la tabla"},
    "historico-model.js": {"u.slice(0, n)": "código UBIGEO"},
    "historico-tabla.js": {"t.slice(0, n)": "texto con «…», entero al abrirlo"},
    "historico.js": {"0).slice(0, 2)": "«los meses con más registros» de una frase; todos van en el gráfico", "area.slice(0, M.LEVELS[lvl])": "código UBIGEO",
                     "1]).slice(0, 3)": "los tipos más frecuentes de una frase",
                     ").slice(0, TBL.shown)": "las filas que ya se ven en la tabla"},
    "lib/limites.js": {"out.slice(0, n)": "los distritos más cercanos que se piden"},
    "lib/lugar.js": {").slice(0, 90)": "el comienzo de un título, para volver a encontrarlo; no se muestra"},
    "lib/lugares.js": {"code.slice(0, n)": "código UBIGEO", ").slice(0, 60)": "lo que escribió la persona, repetido en una frase"},
    "lib/respuestas.js": {"o).slice(0, 12)": "las primeras palabras de una oración, para no repetirla",
                          "months.slice(0, 4) ×2": "los meses que siguen cuando no se pidió ninguno; enlaza «La tabla completa»",
                          "peak).slice(0, 3)": "los tres primeros de «Los El Niño costeros más intensos»"},
    "lib/texto.js": {"a.slice(0, i) ×2": "el comienzo de una palabra"},
    "lib/urgencias.js": {"t.slice(0, 2)": "las dos primeras palabras de la pregunta"},
    "lib/lista.js": {"lista.slice(0, tope)": "es ``corta``: devuelve cuántos faltan"},
    "lib/zones.js": {"c.slice(0, digits)": "código UBIGEO"},
    "tablero/publico/alimentos-senales.js": {"son.slice(0, 1)": "sin ninguno en riesgo, el más alto, y lo dice: «el más alto»"},
    "tablero/publico/alimentos-ficha.js": {"dia.slice(0, 4)": "el año de una fecha", "l.slice(0, MUEVEN)": "«3 de 7»: la línea dice cuántos hay y la lista de abajo los trae todos"},
    "tablero/publico/alimentos-vistas.js": {
        "empuja.slice(0, 2)": "los dos tras «Mayor incidencia en el alza»; la nota lista todos los alimentos de la suma", "doc).slice(0, 1)": "la primera tarjeta es del que más sube, y dentro nombra a los demás",
        "alimentos.slice(0, 1)": "una tarjeta para el básico en riesgo; los otros van en «También»",
        "datosHasta.slice(0, 7)": "año y mes de una fecha", "extraido.slice(0, 7)": "año y mes de una fecha"},
    "tablero/publico/alimentos-documento.js": {"datosHasta.slice(0, 7)": "año y mes de una fecha"},
    "tablero/publico/alimentos-periodos.js": {"antes.slice(0, 3)": "el nombre del mes, abreviado: «nov»", "2]).slice(0, EMPUJAN)": "los tres que más encarecen el costo; la tarjeta dice «Mayor incidencia» y la nota lista la suma entera"},
    "tablero/publico/combustibles-linea.js": {"f.slice(0, 4)": "el año de una fecha", "0].slice(0, 4) ×2": "el año de la primera y de la última fecha"},
    "tablero/publico/combustibles-modelo.js": {"doc).slice(0, 7)": "año y mes de una fecha"},
    "tablero/publico/alimentos-tabla.js": {"l.slice(0, TOPE_CORTO)": "la sección plegada, que se abre con la lista entera"},
    "tablero/tormentas/lugares.js": {"'').slice(0, 80)": "el largo de un nombre escrito por la persona"},
    "tablero/tormentas/mapa.js": {"tormentas.slice(0, CON_RECORRIDO)": "las flechas de las tormentas más grandes; el mapa pinta todas"},
    "zona.js": {"out.slice(0, n)": "los distritos más cercanos que se piden",
                "PHONES.slice(0, 2)": "a quién llamar primero, en una frase; los cuatro teléfonos están en el Asistente",
                ").slice(0, 60)": "lo que escribió la persona, repetido en una frase", "0])).slice(0, 5)": "bajo «con más personas en riesgo»",
                "by.slice(0, 2)": "suma los dos niveles más altos, riesgo alto y muy alto"},
    "boletin.py": {"t[: n - 1]": "texto con «…»", '")[:2]': "año y mes de «2026-12»", ")[:16]": "la huella del estado", '"")[:1]': "la inicial de un texto", "True)[:2]": "las dos categorías más probables del ENFEN, con su porcentaje",
                   "1][:3]": "abreviatura de un mes", "'top'][:3]": "los tres primeros tras «sobre todo en»", "recent[:3]": "titulares de muestra; la cuenta va en ``reports``",
                   '"muyAlto"])[:5]': "los distritos «sobre todo en» del CENEPRED",
                   "recent[:KEEP_RECENT]": "las ediciones que guarda el canal Atom"},
    "boletin_img.py": {"h[0:2]": "el rojo de un color «#rrggbb»", "t[:n]": "texto con «...» en la imagen"},
}


def _cortes(ruta: Path, patron: re.Pattern) -> Counter:
    return Counter(m.group(0) for m in patron.finditer(ruta.read_text(encoding="utf-8")) if not DE_TEXTO.match(m.group(0)))


def _archivos() -> dict[str, tuple[Path, re.Pattern]]:
    carpetas = (JS, JS / "lib", JS / "tablero/publico", JS / "tablero/tormentas")
    paginas = {f.relative_to(JS).as_posix(): (f, CORTE_JS) for c in carpetas for f in sorted(c.glob("*.js"))}
    return paginas | {n: (REPO / "python/enso" / n, CORTE_PY) for n in ("boletin.py", "boletin_img.py")}


def _anotados(nombre: str) -> Counter:
    """Los cortes anotados de un archivo. El mismo texto varias veces se anota una, con su cuenta: «corte.slice(0, 5) ×3»."""
    partes = [k.partition(" ×") for k in [*SE_CUENTAN.get(nombre, {}), *NO_SON_LISTA.get(nombre, {})]]
    return Counter({texto: int(veces or 1) for texto, _, veces in partes})


@pytest.mark.parametrize("nombre", _archivos())
def test_cada_corte_dice_cuantos_faltan_o_por_que_no_es_una_lista(nombre):
    hay = _cortes(*_archivos()[nombre])
    anotados = _anotados(nombre)
    assert not hay - anotados, f"{nombre}: corte sin anotar {dict(hay - anotados)}: diga cuántos faltan (corta, joinEs, join_es) y anótelo aquí; si se repite, con « ×3»"
    assert not anotados - hay, f"{nombre}: ya no existe {dict(anotados - hay)}: quítelo de la lista"


@pytest.mark.parametrize("nombre, corte, dice", [(n, c, d) for n, cs in SE_CUENTAN.items() for c, d in cs.items()])
def test_el_texto_que_cuenta_los_que_faltan_sigue_en_el_archivo(nombre, corte, dice):
    assert dice in _archivos()[nombre][0].read_text(encoding="utf-8"), f"{nombre}: {corte} se quedó sin «{dice}»"


@pytest.mark.parametrize("texto, patron, halla", [
    ("rows.slice(0, 14)", CORTE_JS, ["14"]), ("[...m].sort().slice(0, TOP).map(f)", CORTE_JS, ["TOP"]), ("x.slice(0, T.shown)", CORTE_JS, ["T.shown"]),
    ("s.places?.slice(0, 5)", CORTE_JS, ["5"]), ("rows\n    .slice(0, 5)", CORTE_JS, ["5"]), ("x.slice(0, TOPE - 1)", CORTE_JS, ["TOPE - 1"]), ("x.slice(0, 3 * 4)", CORTE_JS, ["3 * 4"]),
    ("x.slice(0, n || 5)", CORTE_JS, ["n || 5"]), ("x.slice(0, chico ? 4 : 8)", CORTE_JS, ["chico ? 4 : 8"]), ("x.slice(0, Math.min(5, n))", CORTE_JS, ["Math.min(5, n)"]),
    ('s["places"][0:4]', CORTE_PY, ["4"]), ("x[:limit or 5]", CORTE_PY, ["limit or 5"]), ("x[:len(y) + 1]", CORTE_PY, ["len(y) + 1"]), ("x[:-1]", CORTE_PY, []), ("x[0]", CORTE_PY, []),
    ("x.slice(1, 3)", CORTE_JS, []), ("x.slice(0, -1)", CORTE_JS, []), ('s["places"][:6]', CORTE_PY, ["6"]), ("x[1:6]", CORTE_PY, [])])
def test_el_buscador_ve_los_cortes_y_no_otra_cosa(texto, patron, halla):
    assert [m.group(1) for m in patron.finditer(texto)] == halla


@pytest.mark.parametrize("texto, patron, se_anota", [
    ("joinEs(s.places.slice(0, 4))", CORTE_JS, True), ("deps.slice(0, 2).map(f)", CORTE_JS, True), ('join_es(s["places"][:4])', CORTE_PY, True), ("sorted(x)[:10]", CORTE_PY, True),
    ("r.code.slice(0, 4)", CORTE_JS, False), ("doc.generatedAt.slice(0, 10)", CORTE_JS, False), ("String(iso).slice(0, 10)", CORTE_JS, False), ("new Date().toISOString().slice(0, 10)", CORTE_JS, False), ("f(x).slice(0, 10)", CORTE_JS, True), ("code[:2]", CORTE_PY, False),
    ("codes.slice(0, 2)", CORTE_JS, True), ("fechas.slice(0, 10)", CORTE_JS, True), ("code.slice(0, 20)", CORTE_JS, True)])
def test_un_largo_de_fecha_o_de_codigo_no_disculpa_a_una_lista(texto, patron, se_anota):
    (m,) = patron.finditer(texto)
    assert bool(DE_TEXTO.match(m.group(0))) != se_anota
