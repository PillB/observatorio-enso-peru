"""Ningún texto escrito en el código del Tablero habla de límites, comprobaciones o pendientes: eso va en ``docs/tablero/limites-y-pendientes.md``.

``test_tablero_texto_visible.py`` abre cada ventana con un día de ejemplo; aquí se miran también los textos que ese día no saca (vacíos, fallas, mapas).
"""

import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
CODIGO = RAIZ / "public/assets/js/tablero"

PENDIENTE = re.compile(
    r"sin comprobar|comprobad[oa]s? todavía|todavía no (?:est[áa]|damos|da pron|se revis|se acuerd|sirve)|aún no se sabe|todavía no se sabe|"
    r"no (?:prueba|demuestra|garantiza|confirma|significa) (?:que|nada|un desborde|escasez)|no quiere decir (?:que|normal)|no est[áa]n? probad|no reemplaza|"
    r"no dice si hay|experimental|, por verificar|hay que verificar si|conviene (?:verificar|confirmar)|con qué cuidado|para darlo por firme|semanas de prueba|no es lo mismo que ninguno|no hallamos|juicio nuestro|"
    r"pued[ae]n? (?:faltar algun[oa]\b|ser otr)|pueden faltar|sin aprobar|por aprobar|pendiente de (?:revis|aprob)|falta (?:que el equipo|revisar|aprobar|implementar)|"
    r"próximamente|en construcción|lo pidió|a pedido de|según lo solicitado", re.I)

#: La lista «Por verificar» es trabajo de quien usa el Tablero, no del proyecto: por eso el patrón pide la coma. Los «porque» de los cortes no se pintan:
#: se escriben en docs/tablero/umbrales/semaforo.md.
NO_SE_PINTA = re.compile(r"(?:porque: |const DE_PRECIO = )'[^'\n]*'")
COMENTARIO = re.compile(r"/\*.*?\*/|(?:(?<=\s)|^)//[^\n]*", re.S | re.M)


def textos(codigo: str) -> str:
    """El código sin comentarios, con las mismas líneas."""
    return COMENTARIO.sub(lambda m: "\n" * m[0].count("\n"), codigo)


def reparos(codigo: str) -> list[str]:
    limpio = NO_SE_PINTA.sub("", textos(codigo))
    return [f"{limpio.count(chr(10), 0, m.start()) + 1}: …{limpio[max(0, m.start() - 60):m.end() + 60]}…" for m in PENDIENTE.finditer(limpio)]


def _archivos():
    return sorted(p for p in CODIGO.rglob("*.js"))


def test_ningun_texto_del_codigo_habla_de_limites_ni_de_pendientes():
    archivos = _archivos()
    assert len(archivos) > 100, "sin archivos no probaría nada"
    mal = [f"{p.relative_to(CODIGO)}:{x}" for p in archivos for x in reparos(p.read_text(encoding="utf-8"))]
    assert not mal, "va en docs/tablero/limites-y-pendientes.md, no en la pantalla:\n" + "\n".join(mal)


def _cadenas(x):
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, list):
        return [s for y in x for s in _cadenas(y)]
    return [x] if isinstance(x, str) else []


@pytest.mark.parametrize("carpeta", ["alimentos", "combustibles", "visores"])
def test_tampoco_los_datos_que_la_pagina_escribe_tal_cual(carpeta):
    archivos = sorted((RAIZ / "public/assets/tablero" / carpeta).glob("*.json"))
    assert archivos
    mal = [f"{p.name}: {s[:160]}" for p in archivos for s in _cadenas(json.loads(p.read_text(encoding="utf-8"))) if PENDIENTE.search(s)]
    assert not mal, "\n".join(mal)


def test_el_porque_de_un_corte_no_llega_a_la_pantalla():
    """Si algún día se pinta, deja de ser una excepción."""
    usan = {p.name for p in _archivos() if re.search(r"semaforo\??\.porque|\bs\.porque", textos(p.read_text(encoding="utf-8")))}
    assert usan == set()


@pytest.mark.parametrize("texto", [
    "Aún sin comprobar: no hay casos.", "No demuestra escasez: el producto pudo venderse en otra ciudad.", "salto atípico, por verificar", "Es una proyección experimental de este tablero",
    "Faltan 12 días con lluvia fuerte para darlo por firme.", "Eso no quiere decir que no haya peligro.", "falta que el equipo lo apruebe", "Van 3 de las 4 semanas de prueba que hacen falta", "Pueden faltar los cortes de después.",
])
def test_reconoce_los_textos_que_ya_salieron(texto):
    assert reparos(f"const x = '{texto}';")


@pytest.mark.parametrize("texto", [
    "Sin datos desde las 15:00", "Aún faltan datos", "no es un aviso oficial", "Cifra preliminar", "Cortes aún sin retorno", "Umbral provisional", "Sin desvío publicado. Pregunte antes de viajar.",
])
def test_deja_pasar_lo_que_ayuda_a_leer_la_cifra(texto):
    assert not reparos(f"const x = '{texto}';")


def test_un_comentario_del_codigo_no_cuenta_y_una_direccion_no_es_un_comentario():
    assert not reparos("/** Aún sin comprobar.\n * Experimental. */\nconst a = 1; // no prueba que siga\n")
    assert reparos("const u = 'https://x.pe'; const t = 'no prueba que siga';")
