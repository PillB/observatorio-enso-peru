"""Ningún orden de respuestas apaga un río que sigue en la lista del SENAMHI ni enciende uno que ya salió de ella.

Las revisiones del 28-12-2026 hallaron, una tras otra, órdenes que no estaban en ninguna prueba: una respuesta incompleta y
después ninguna, una copia vieja del INDECI, una lista vacía seguida de la entera. Aquí los órdenes salen al azar, con avisos
sintéticos de tres estaciones, y lo que debe mostrarse lo dice una cuenta aparte (``_Verdad``) de dos hechos por aviso: la
última vez que una respuesta del SENAMHI lo traía y la última lista entera. Los órdenes pasan por el lector del sitio
(``news.collect``), lo que hereda de la publicación anterior y ``sourcefeed.alerts``.
"""

import json
import random
from datetime import datetime, timedelta, timezone

import pytest
from test_rios_en_curso import CAPA, CUATRO, REAL, SIN_RESPUESTA, _en_curso, _estado

from enso import news as N

COLOR = {1: "AMARILLO", 2: "NARANJA", 3: "ROJO"}
INICIO = datetime(2026, 12, 10, tzinfo=timezone.utc)
FILA, FILA_INDECI = REAL["lecturas"][-1]["capa"]["features"][0], CUATRO["capa"]["features"][0]


def _avisos(azar) -> list[dict]:
    """Cinco días de avisos en tres estaciones: cada uno empieza cuando acaba el anterior, o doce horas después."""
    out = []
    for estacion in ("Alfa", "Beta", "Gama"):
        desde = INICIO + timedelta(hours=azar.randint(0, 20))
        while desde < INICIO + timedelta(days=5):
            hasta = desde + timedelta(hours=azar.randint(5, 50))
            out.append({"estacion": estacion, "desde": desde, "hasta": hasta, "nivel": azar.randint(1, 3)})
            desde = hasta + timedelta(hours=azar.choice([0, 0, 0, 12]))
    return [{**a, "n": 1800 + i} for i, a in enumerate(sorted(out, key=lambda a: a["desde"]))]


def _responde(capa: dict, copia: str = "") -> tuple:
    got = (200, json.dumps(capa).encode(), "application/json", "")
    return (*got, {"channel": "relay-n8n", "copyAt": copia}) if copia else got


def _titulo(a: dict) -> str:
    return f"SITUACIÓN ACTUAL DEL CAUDAL DEL RÍO CHIRA - ESTACIÓN {a['estacion'].upper()}"


def _capa(avisos: list[dict], faltan: int = 0) -> dict:
    def fila(a):
        hora = a["desde"].isoformat().replace("+00:00", "Z")
        p = {k: hora if k.startswith("fecha_hora") else v for k, v in FILA["properties"].items()}
        suyas = {"num_aviso": a["n"], "color_text": COLOR[a["nivel"]], "nom_estacion": a["estacion"], "titulo": _titulo(a)}
        return {**FILA, "properties": {**p, **suyas}}
    return {"type": "FeatureCollection", "features": [fila(a) for a in avisos], "totalFeatures": len(avisos) + faltan}


def _espejo(avisos: list[dict]) -> dict:
    def fila(a):
        suyas = {"NUM_AVISO": a["n"], "COLOR_TEXT": COLOR[a["nivel"]], "NOM_ESTACI": a["estacion"], "TITULO": _titulo(a)}
        return {**FILA_INDECI, "attributes": {**FILA_INDECI["attributes"], **suyas, "FECHA_HORA": f"{a['desde']:%d-DEC-%y}"}}
    return {**CUATRO["capa"], "features": [fila(a) for a in avisos]}


class _Verdad:
    """Lo que se sabe, contado aparte del sitio."""

    def __init__(self, avisos):
        self.avisos, self.visto, self.entera = avisos, {}, None

    def lee(self, avisos, hora, entera=True):
        for a in avisos:
            self.visto[a["n"]] = max(hora, self.visto.get(a["n"], hora))
        if avisos and entera:
            self.entera = max(hora, self.entera or hora)

    def salio(self, a) -> bool:
        """Una lista entera vino sin él, o una respuesta posterior trajo el siguiente de su estación."""
        suya = self.visto[a["n"]]
        luego = [self.visto[b["n"]] for b in self.avisos if b["estacion"] == a["estacion"] and b["n"] > a["n"] and b["n"] in self.visto]
        return (self.entera or suya) > suya or max(luego, default=suya) > suya

    def deben(self, now) -> dict[int, set]:
        """Los que tienen que verse, con su nivel."""
        return {n: {a["nivel"]} for n, a in self.conocidos().items() if not self.salio(a) and now - self.visto[n] <= timedelta(hours=24)}

    def conocidos(self) -> dict[int, dict]:
        return {a["n"]: a for a in self.avisos if a["n"] in self.visto}

    def fallas(self, rigen: dict, now) -> list[tuple]:
        return ([("apagó", n) for n, nivel in self.deben(now).items() if rigen.get(n) != nivel]
                + [("encendió", n) for n, a in self.conocidos().items() if self.salio(a) and n in rigen])


def _respuestas(caso: str, avisos, now, azar, verdad) -> tuple[list, tuple]:
    """Lo que contesta el SENAMHI cada vez que se le pregunta y lo que contesta la copia del INDECI; ``verdad`` anota lo que un
    lector sin errores sabría después."""
    en = lambda t: [a for a in avisos if a["desde"] <= t < a["hasta"]]  # noqa: E731
    copiada = now - timedelta(hours=azar.choice([2, 8, 20, 30, 50]))
    vacia, copia = _responde(_capa([])), copiada.isoformat()
    if caso in ("entera", "vacía y entera", "vacía, copia vacía y entera"):
        verdad.lee(en(now), now)
        antes = {"entera": [], "vacía y entera": [vacia, SIN_RESPUESTA]}.get(caso, [vacia, _responde(_capa([]), copia)])
        return [*antes, _responde(_capa(en(now)))], SIN_RESPUESTA
    if caso == "incompleta":
        parte = [a for a in en(now) if azar.random() < .6]
        verdad.lee(parte, now, entera=False)
        return [_responde(_capa(parte, faltan=1))], SIN_RESPUESTA
    if caso == "copia":
        verdad.lee(en(copiada), copiada)
        return [_responde(_capa(en(copiada)), copia)], SIN_RESPUESTA
    return {"vacía": ([vacia], SIN_RESPUESTA), "nada": ([SIN_RESPUESTA], SIN_RESPUESTA),
            "copia sin hora": ([_responde(_capa(en(copiada)), "basura")], SIN_RESPUESTA),
            "INDECI": ([SIN_RESPUESTA], _responde(_espejo(en(now - timedelta(hours=6))))),
            "copia del INDECI": ([SIN_RESPUESTA], _responde(_espejo(en(copiada - timedelta(hours=3))), copia))}[caso]


CASOS = ["entera", "vacía y entera", "vacía, copia vacía y entera", "incompleta", "copia", "vacía", "nada", "copia sin hora",
         "INDECI", "copia del INDECI"]


@pytest.mark.parametrize("semilla", range(24))
def test_ningun_orden_de_respuestas_apaga_un_rio_en_curso_ni_enciende_uno_que_termino(semilla):
    azar = random.Random(semilla)
    avisos, now = _avisos(azar), INICIO + timedelta(hours=6)
    verdad, historico, antes, orden = _Verdad(avisos), [], [], []
    for _ in range(9):
        now += timedelta(hours=azar.choice([1, 3, 6, 9, 12]))
        orden.append(azar.choice(CASOS))
        directas, espejo = _respuestas(orden[-1], avisos, now, azar, verdad)
        found, estados, _ = N.collect(lambda url: (directas.pop(0) if len(directas) > 1 else directas[0]) if url == CAPA.url else espejo,
                                      now, feeds=[CAPA])
        antes = _estado(estados, antes)
        historico += N.new_lines(historico, found)
        assert verdad.fallas(_en_curso(historico, antes, now), now) == [], orden
