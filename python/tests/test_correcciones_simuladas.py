"""Secuencias al azar de avisos, errores de lectura y correcciones (enso/correcciones.py y n8n/lib/boletin.js juntos).

Los casos escritos a mano en ``test_correcciones.py`` son los que se nos ocurrieron. Aquí cada escenario publica ediciones con
``boletin.build``, escribe las correcciones con la orden de verdad y pasa cada publicación por el flujo de n8n, con suscripciones
de cada frecuencia que se anotan en cualquier momento, revisiones salteadas, envíos detenidos y correos que fallan. En cuatro de cada diez
hay además un aviso de río, cuya lista a veces nadie puede leer (``rios``): el sitio deja de contarlo sin decir que terminó, y la fuente
figura entre las que no respondieron. Para probar más escenarios que los de siempre: ``ENSO_SIMULA=1000:3000 python -m pytest
tests/test_correcciones_simuladas.py``.

Con vueltas atrás, el correo sigue andando y la corrección se escribe después, que es lo que el procedimiento pide no hacer
(docs/operaciones.md, pasos 1 y 3). Aun así casi siempre sale bien; en un rango grande aparecen unos 13 de cada 1 000 escenarios con
una corrección perdida o repetida (T26). Las tasas, con sus semillas, están en docs/rondas/2026-12-25-cuatro-procedimientos.md."""

from __future__ import annotations

import argparse
import copy
import json
import os
import random
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from enso import correcciones as C
from test_alert_map import _need_node
from test_correcciones import NOW, aviso, build, lost, zoned
from tools import corregir_aviso as T

JS = Path(__file__).parent / "js" / "correcciones-simuladas.mjs"
DEPS = ("02", "20", "24")
WORD = {0: C.NOTHING, **{rank: word for word, rank in C.RANKS.items()}}
START, DAYS = datetime(2026, 11, 10, 5, tzinfo=timezone.utc), 14
RIVER = 480


class World:
    """Lo que dicen los avisos de verdad (``truth``), lo que el sitio lee de más (``wrong``) y las correcciones escritas."""

    def __init__(self, seed: int, back: bool):
        self.r, self.back = random.Random(seed), back
        self.nums = [462] if self.r.random() < 0.5 else [462, 470]
        self.truth = {n: {d: self.r.choice([0, 1, 1, 2, 3]) for d in DEPS} for n in self.nums}
        self.wrong: dict[int, dict[str, int]] = {n: {} for n in self.nums}
        self.alive: set[int] = set()
        # Uno que se retira puede desaparecer de la lista o quedar en ella, cancelado o reemplazado.
        self.ends, self.closed = random.Random(seed + 13), {}
        self._calendar(random.Random(seed + 7))
        # Lo que se leyó del aviso de río en la última publicación que leyó su lista, con su error si lo tenía, y eso mismo mientras nadie la
        # puede leer: la copia guardada no se corrige, y la corrección del aviso sale igual.
        self.listed: dict[str, int] = {}
        self.listed_at = ""
        self.unread: dict[str, int] | None = None
        self.rivers = random.Random(seed + 19)
        self.places = {n: DEPS for n in self.nums}
        if self.rivers.random() < 0.4:
            self._river(self.rivers.choice(DEPS))
        self.rows: list[dict] = []
        self.orders: list[dict] = []
        self.docs = [build([])]

    def _calendar(self, days: random.Random) -> None:
        """En la mitad de los escenarios un nivel no empieza el primer día (``starts``: el día en que llega a lo más alto): hasta entonces,
        amarillo o nada. Con dos avisos, uno empieza mientras el otro sigue."""
        late = days.random() < 0.5
        self.starts = {n: {d: days.choice([0, 0, 1, 2, 4]) if late else 0 for d in DEPS} for n in self.nums}
        self.eve = {n: {d: days.choice([0, 1, 1]) for d in DEPS} for n in self.nums}

    def _river(self, dep: str) -> None:
        """Un aviso de río es de una estación: un departamento y un solo nivel, que rige desde el primer día."""
        self.nums.append(RIVER)
        self.places[RIVER] = (dep,)
        self.truth[RIVER], self.wrong[RIVER] = {dep: self.rivers.choice([1, 2, 3])}, {}
        self.starts[RIVER], self.eve[RIVER] = {dep: 0}, {dep: 0}

    def look(self) -> None:
        """¿Se pudo leer hoy la lista de los avisos de ríos? Mientras no, el sitio se queda con lo último que leyó."""
        if RIVER not in self.nums or self.rivers.random() > (0.5 if self.unread is not None else 0.25):
            return
        self.unread = dict(self.listed) if self.unread is None else None

    def chance(self, p: float) -> bool:
        return self.r.random() < p

    def change(self, n: int) -> None:
        """La institución publica, retira o cambia el aviso ``n``, y a veces lo leemos de más."""
        if self.chance(0.7 if n not in self.alive else 0.12):
            self.alive ^= {n}
            self.closed[n] = self.ends.choice(["", "cancelled", "replaced"])
        if self.chance(0.2):
            self.truth[n][self.r.choice(self.places[n])] = self.r.choice([0, 1, 2, 3])
        dep = self.r.choice(self.places[n])
        if self.chance(0.35) and self.truth[n][dep] < 3 and not self.hidden(n):
            self.wrong[n][dep] = self.r.randint(self.truth[n][dep] + 1, 3)

    def hidden(self, n: int) -> bool:
        return n == RIVER and self.unread is not None

    def read(self, n: int) -> dict[str, int]:
        """El nivel que lee el sitio en cada departamento, sin los que no tienen; de un río que hoy no se pudo leer, el último."""
        ranks = self.unread if self.hidden(n) else {d: max(self.wrong[n].get(d, 0), rank) for d, rank in self.truth[n].items()}
        return {d: rank for d, rank in ranks.items() if rank}

    def items(self) -> list[dict]:
        rest = [n for n in self.nums if n != RIVER and (n in self.alive or self.closed.get(n)) and self.read(n)]
        return [_by_day(self.item(n), self.by_day(n)) for n in rest] + self.river()

    def river(self) -> list[dict]:
        if RIVER not in self.nums or not self.read(RIVER) or not (self.hidden(RIVER) or RIVER in self.alive):
            return []
        ((dep, rank),) = self.read(RIVER).items()
        it = aviso(rank=rank, deps=(dep,), num=RIVER, hazards=["inundacion"], valid={"from": "2026-11-10T05:00:00Z", "until": _day(DAYS)})
        return [lost(it, self.listed_at) if self.hidden(RIVER) else it]

    def item(self, n: int) -> dict:
        it = zoned(self.read(n), num=n, hazards={462: ["lluvias"], 470: ["huaico"]}[n])
        return it if n in self.alive else {**it, "aviso": {**it["aviso"], self.closed[n]: True}}

    def by_day(self, n: int) -> list[dict[str, int]]:
        """Los niveles que lee el sitio cada día del aviso, desde el 10 de noviembre."""
        peak = self.read(n)
        return [{d: r for d, top in peak.items() for r in [top if day >= self.starts[n][d] else min(top, self.eve[n][d])] if r} for day in range(DAYS)]

    def answer(self, n: int, dep: str) -> str:
        """Lo que averigua la persona: el nivel de verdad, o que todavía no se puede leer."""
        return C.UNKNOWN if self.chance(0.3) else WORD[self.truth[n][dep]]

    def findings(self, n: int, said: dict[str, int]) -> dict[str, str]:
        """Lo que se da en ``--dice``: de algunos de los departamentos que nombramos, lo que se averiguó."""
        says = {d: self.answer(n, d) for d in self.places[n] if said.get(d) and self.chance(0.6)}
        return {d: w for d, w in says.items() if C.RANKS.get(w, 0) <= said[d]}

    def said(self, n: int) -> dict[str, int]:
        return T._highest(T._about(self.docs[-1], f"senamhi-aviso-2026-{n}"))

    def correct(self, now) -> None:
        """Alguien corrige un aviso con la orden y, casi siempre, arregla el dato en el mismo cambio."""
        n = self.r.choice(self.nums)
        self.write(n, self.findings(n, self.said(n)), now)

    def rewrite(self, now) -> None:
        """La orden se repite para una corrección que se quedó vieja, como pide el procedimiento."""
        for n in [n for n in self.nums if any(f"aviso-2026-{n}" in x for x in self.docs[-1]["correctionsStale"])]:
            said = self.said(n)
            says = {d: self.answer(n, d) for d in said}
            self.write(n, {d: w for d, w in says.items() if C.RANKS.get(w, 0) <= said[d]}, now)

    def write(self, n: int, says: dict[str, str], now) -> None:
        key = f"senamhi-aviso-2026-{n}"
        earlier = [r for r in self.rows if r["clave"] == key]
        row = says and _command(self.docs[-1], key, says, now, earlier)
        if row and not (C.problems(row) or C.clashes(row, earlier)):
            self.rows.append(row)
            self.orders += [{"id": row["id"], "key": key, "dep": p.dep, "says": p.says, "ref": p.ref} for p in C.places(row)]
            self.fix(n, says)

    def fix(self, n: int, says: dict[str, str]) -> None:
        """Casi siempre."""
        for d in (d for d, w in says.items() if w != C.UNKNOWN and self.chance(0.9)):
            self.wrong[n].pop(d, None)

    def publish(self, hours: int) -> dict:
        if self.back and len(self.docs) > 3 and self.chance(0.2):
            self.docs = self.docs[: -self.r.randint(1, 2)]
        failed = ["Avisos de ríos del SENAMHI"] if self.unread is not None else []
        self.docs.append(build(self.items(), self.docs[-1], copy.deepcopy(self.rows), hours, failed))
        if self.unread is None:
            self.listed, self.listed_at = self.read(RIVER) if RIVER in self.alive else {}, self.docs[-1]["cutoff"]
        return self.docs[-1]


def _day(day: int) -> str:
    return f"{START + timedelta(days=day):%Y-%m-%dT%H:%M:%SZ}"


def _by_day(item: dict, days: list[dict[str, int]]) -> dict:
    """El aviso rige durante todo el escenario, con sus niveles de cada día: aquí se prueban las correcciones, no los vencimientos."""
    zones = [{"from": _day(i), "until": _day(i + 1), "levels": {str(r): [f"{d}0101" for d in by if by[d] == r] for r in set(by.values())}}
             for i, by in enumerate(days)]
    return {**item, "valid": {**item["valid"], "until": _day(DAYS)}, "detail": {"zones": zones}}


def _command(doc: dict, key: str, says: dict[str, str], now, earlier: list[dict]):
    args = argparse.Namespace(clave=key, dice=[f"{d}={w}" for d, w in says.items()], decia=[], aviso="", institucion="SENAMHI", motivo=None, enlace="https://www.senamhi.gob.pe/")
    try:
        return T.draft(doc, args, now, earlier)
    except SystemExit:  # la orden no quiso: ese aviso no dijo eso
        return None


def scenario(seed: int, back: bool) -> dict:
    w = World(seed, back)
    steps, hours = [{"t": NOW.isoformat(), "doc": w.docs[0], "truth": {}, "days": []}], 0
    for _ in range(w.r.randint(5, 11)):
        hours += w.r.choice([1, 2, 5, 13, 30])
        now = NOW + timedelta(hours=hours)
        w.look()
        for n in w.nums:
            w.change(n)
        w.rewrite(now)
        if w.chance(0.5):
            w.correct(now)
        steps.append({"t": now.isoformat(), "doc": w.publish(hours), "truth": {f"senamhi-aviso-2026-{n}": dict(w.truth[n]) for n in w.nums},
                      "days": [w.by_day(n) for n in w.nums if n in w.alive and not w.hidden(n)]})
    return {"seed": seed, "steps": steps, "start": START.isoformat(), "orders": w.orders}


def _seeds() -> range:
    first, _, last = os.environ.get("ENSO_SIMULA", "0:60").partition(":")
    return range(int(first), int(last))


@pytest.mark.parametrize("back", [False, True], ids=["siempre-adelante", "con-vueltas-atras"])
def test_who_got_a_wrong_level_gets_its_correction_and_nothing_corrected_goes_out_again(back, tmp_path):
    path = tmp_path / "escenarios.jsonl"
    with path.open("w", encoding="utf-8") as f:
        f.writelines(json.dumps(scenario(s, back)) + "\n" for s in _seeds())
    r = subprocess.run([_need_node(), str(JS), str(path)], capture_output=True, text=True, timeout=1800)
    assert r.returncode == 0, r.stderr[-2000:]
    got = json.loads(r.stdout)
    assert got["corrections"] > 3 * len(_seeds()), "la simulación tiene que mandar correcciones; si no, no prueba nada"
    assert got["wrong"] == []
