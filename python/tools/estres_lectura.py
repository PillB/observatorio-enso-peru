"""Prueba de estrés de la lectura de las fuentes: miles de variantes al azar (con semilla) de las copias reales.

``tools.drift_sim`` aplica 80 cambios de formato fijos y conocidos. Esto busca lo que nadie pensó: corrupciones
pequeñas y al azar en sitios distintos de cada archivo, como las que deja una carga a medias, un espejo o una
edición a mano. Cada variante pasa por el mismo camino que la corrida diaria (``observatory.acquire`` con la copia
sin cambios como publicación anterior) y se clasifica:

* **CRASH**: el lector falló con una excepción que no es ``FormatChanged`` (incidencia ``exception``): un error del
  lector, no un aviso claro para quien opera.
* **SLOW**: la lectura tardó más de ``SLOW_S`` segundos (expresiones regulares con retroceso catastrófico, bucles).
* **SILENT-WRONG**: el dato publicado cambió y nada avisó, en una variante que corrompe el contenido.
* **LOUD** / **BENIGN** / **NOISY**: como en ``tools.drift_sim``.

Uso (desde python/):
    python -m tools.estres_lectura                       # 40 variantes por mutación y fuente, semilla 2026
    python -m tools.estres_lectura --n 200 --seed 7 --target igp-icen --show

Sale con 1 si hay CRASH, SLOW o SILENT-WRONG fuera de ``ALLOWLIST``.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator, Optional

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from enso import observatory as O  # noqa: E402
from tools import drift_sim as D  # noqa: E402

SLOW_S = 5.0
CRASH, SLOW = "CRASH", "SLOW"
_NUM = re.compile(r"(?<![\w.])-?\d+\.\d+(?![\w.])")


def _data_lines(text: str) -> list[int]:
    """Renglones con datos: un año en sus primeros 14 caracteres («2026 9», «SON 2026», «02DEC2026») y al menos un
    número con decimales."""
    return [i for i, l in enumerate(text.splitlines(keepends=True))
            if re.search(r"(?<!\d)(?:18|19|20)\d\d(?!\d)", l[:14]) and _NUM.findall(l)]


def _lines(text: str) -> list[str]:
    return text.splitlines(keepends=True)


#: (nombre, conserva el contenido, función(texto, azar) → texto o None)
Mut = tuple[str, bool, Callable[[str, random.Random], Optional[str]]]


def _year(line: str) -> int:
    m = re.search(r"(?<!\d)((?:18|19|20)\d\d)(?!\d)", line[:14])
    return int(m.group(1)) if m else 0


def _pick_middle(text: str, rnd: random.Random) -> Optional[int]:
    """Un renglón con datos del medio, de dos años o más antes del último: en las tablas año × mes de tres bloques
    (valor, anomalía, estandarizado), el medio del archivo cae en el último año de un bloque, cuyos meses recientes
    se revisan de verdad."""
    lines = _lines(text)
    all_idx = _data_lines(text)
    # Sin los renglones de años futuros que CPC rellena con -999.9.
    top = max((_year(lines[i]) for i in all_idx if any(abs(float(n)) < 99 for n in re.findall(r"-?\d+\.\d+", lines[i]))),
              default=0)
    idx = [i for i in all_idx if _year(lines[i]) <= top - 2]
    return idx[rnd.randrange(len(idx) // 4, 3 * len(idx) // 4)] if len(idx) >= 8 else None


def history_edit(text: str, rnd: random.Random) -> Optional[str]:
    """Un valor histórico (del medio de la serie) cambia en 1,2 a 3 unidades (más que ``drift.POINT_DELTA``)."""
    i = _pick_middle(text, rnd)
    if i is None:
        return None
    lines = _lines(text)
    nums = list(_NUM.finditer(lines[i]))
    m = nums[rnd.randrange(1, len(nums))] if len(nums) > 1 else nums[0]
    old = m.group(0)
    dec = len(old.split(".")[1])
    new = f"{float(old) + rnd.choice([-1, 1]) * rnd.uniform(1.2, 3.0):.{dec}f}"
    if abs(float(old)) >= 99 or len(new) > len(old):
        return None
    lines[i] = lines[i][:m.start()] + new.rjust(len(old)) + lines[i][m.end():]
    return "".join(lines)


def gap(text: str, rnd: random.Random) -> Optional[str]:
    """Falta un renglón del medio (un mes o un año entero)."""
    i = _pick_middle(text, rnd)
    if i is None:
        return None
    lines = _lines(text)
    del lines[i]
    return "".join(lines)


def dup_middle(text: str, rnd: random.Random) -> Optional[str]:
    """Un renglón del medio aparece dos veces seguidas."""
    i = _pick_middle(text, rnd)
    if i is None:
        return None
    lines = _lines(text)
    lines.insert(i, lines[i])
    return "".join(lines)


def swap_rows(text: str, rnd: random.Random) -> Optional[str]:
    """Dos renglones vecinos del medio en el orden equivocado."""
    i = _pick_middle(text, rnd)
    idx = _data_lines(text)
    if i is None or idx.index(i) + 1 >= len(idx):
        return None
    j = idx[idx.index(i) + 1]
    lines = _lines(text)
    a, b = lines[i].rstrip("\r\n"), lines[j].rstrip("\r\n")
    eol_i, eol_j = lines[i][len(a):], lines[j][len(b):]
    lines[i], lines[j] = b + eol_i, a + eol_j
    return "".join(lines)


def future_row(text: str, rnd: random.Random) -> Optional[str]:
    """Al final, una copia del último renglón con el año corrido 3 a 9 años al futuro."""
    idx = _data_lines(text)
    if not idx:
        return None
    lines = _lines(text)
    last = lines[idx[-1]]
    m = re.search(r"(?<!\d)(20\d\d)(?!\d)", last)
    if not m:
        return None
    new = last[:m.start()] + str(int(m.group(1)) + rnd.randint(3, 9)) + last[m.end():]
    lines.insert(idx[-1] + 1, new if new.endswith("\n") else new + "\n")
    return "".join(lines)


def unicode_minus(text: str, rnd: random.Random) -> Optional[str]:
    """El signo menos como «−» (U+2212), como lo deja un procesador de texto, en un renglón al azar del final."""
    idx = [i for i in _data_lines(text)[-12:] if re.search(r"(?<![\w.])-\d", _lines(text)[i])]
    if not idx:
        return None
    lines = _lines(text)
    i = rnd.choice(idx)
    lines[i] = re.sub(r"(?<![\w.])-(?=\d)", "−", lines[i])
    return "".join(lines)


def nbsp(text: str, rnd: random.Random) -> Optional[str]:
    """Espacios duros (U+00A0) entre columnas en el último renglón con datos: cosmético, se lee igual."""
    idx = _data_lines(text)
    if not idx:
        return None
    lines = _lines(text)
    lines[idx[-1]] = re.sub(r"(?<=\S) (?=\S)", " ", lines[idx[-1]], count=1)
    return "".join(lines)


def nan_last(text: str, rnd: random.Random) -> Optional[str]:
    """El último valor como «NaN», «nan», «inf» o «*****» (un formato Fortran desbordado)."""
    idx = _data_lines(text)
    if not idx:
        return None
    lines = _lines(text)
    nums = list(_NUM.finditer(lines[idx[-1]]))
    m = nums[-1]
    tok = rnd.choice(["NaN", "nan", "inf", "-inf", "*" * len(m.group(0))])
    lines[idx[-1]] = lines[idx[-1]][:m.start()] + tok.rjust(len(m.group(0))) + lines[idx[-1]][m.end():]
    return "".join(lines)


def cut_mid_line(text: str, rnd: random.Random) -> Optional[str]:
    """Descarga cortada en medio de un renglón de los últimos diez."""
    idx = _data_lines(text)
    if len(idx) < 2:
        return None
    lines = _lines(text)
    i = rnd.choice(idx[-10:])
    line = lines[i]
    cut = rnd.randrange(4, max(5, len(line.rstrip()) - 1))
    return "".join(lines[:i]) + line[:cut]


def junk_line(text: str, rnd: random.Random) -> Optional[str]:
    """Un renglón ajeno en medio de los datos (aviso del servidor, encabezado repetido, comentario)."""
    i = _pick_middle(text, rnd)
    if i is None:
        return None
    lines = _lines(text)
    lines.insert(i, rnd.choice(["<!-- cache miss -->\n", "WARNING: data under review\n", lines[0], "\n\n", "#\n"]))
    return "".join(lines)


def huge_line(text: str, rnd: random.Random) -> Optional[str]:
    """Un renglón de 2 MB sin saltos (un error del servidor que vuelca basura)."""
    return text + ("9" * 50 + " ") * 40000 + "\n"


def digits_shift(text: str, rnd: random.Random) -> Optional[str]:
    """El último valor con el punto decimal corrido (4.50 → 45.0 o 0.450): un error de formato de la fuente."""
    idx = _data_lines(text)
    if not idx:
        return None
    lines = _lines(text)
    nums = list(_NUM.finditer(lines[idx[-1]]))
    m = nums[-1]
    v = float(m.group(0))
    if abs(v) < 0.2:
        return None
    new = f"{v * rnd.choice([10, 0.1]):.2f}"
    lines[idx[-1]] = lines[idx[-1]][:m.start()] + new.rjust(len(m.group(0))) + lines[idx[-1]][m.end():]
    return "".join(lines)


def bad_month(text: str, rnd: random.Random) -> Optional[str]:
    """Calendario imposible: en un renglón «año mes …», el mes pasa a 13 o a 0."""
    lines = _lines(text)
    idx = [i for i in _data_lines(text) if re.match(r"\s*(?:18|19|20)\d\d\s+(?:[1-9]|1[012])\s", lines[i])]
    if not idx:
        return None
    i = rnd.choice(idx)
    lines[i] = re.sub(r"^(\s*\d{4}\s+)\d+", lambda m: m.group(1) + rnd.choice(("13", "0")), lines[i], count=1)
    return "".join(lines)


def year_typo(text: str, rnd: random.Random) -> Optional[str]:
    """Un renglón del medio con el año corrido uno (2015 por 2016): periodos repetidos o fuera de orden."""
    i = _pick_middle(text, rnd)
    if i is None:
        return None
    lines = _lines(text)
    y = _year(lines[i])
    lines[i] = lines[i].replace(str(y), str(y + rnd.choice((-1, 1))), 1)
    return "".join(lines)


def season_typo(text: str, rnd: random.Random) -> Optional[str]:
    """Un trimestre móvil mal escrito («SON» → «SNO»)."""
    lines = _lines(text)
    idx = [i for i in _data_lines(text) if re.match(r"\s*[A-Z]{3}\s+\d{4}", lines[i])]
    if not idx:
        return None
    i = rnd.choice(idx)
    lines[i] = re.sub(r"[A-Z]{3}", lambda m: m.group(0)[0] + m.group(0)[2] + m.group(0)[1], lines[i], count=1)
    return "".join(lines)


MUTS: list[Mut] = [
    ("history-edit", False, history_edit), ("gap", False, gap), ("dup-middle", False, dup_middle),
    ("swap-rows", False, swap_rows), ("future-row", False, future_row), ("unicode-minus", False, unicode_minus),
    ("nbsp", True, nbsp), ("nan-last", False, nan_last), ("cut-mid-line", False, cut_mid_line),
    ("junk-line", False, junk_line), ("huge-line", False, huge_line), ("digits-shift", False, digits_shift),
    ("bad-month", False, bad_month), ("year-typo", False, year_typo), ("season-typo", False, season_typo),
]

#: SILENT-WRONG revisados: (fuente, mutación) → por qué se acepta.
ALLOWLIST: dict[tuple[str, str], str] = {
    ("cpc-wksst", "digits-shift"): "el último valor semanal con el punto corrido (1.1 → 0.1) sigue siendo plausible: "
                                   "ninguna regla lo distingue de un dato real sin otra fuente de la misma semana",
    ("cpc-wksst", "history-edit"): "cuando la edición cae en la columna de TSM absoluta: la guardia compara la anomalía, "
                                   "que es lo que el sitio grafica; la TSM solo va en el CSV",
}


@dataclass
class Hit:
    target: str
    mutation: str
    verdict: str
    seed: int
    detail: str = ""


def _verdict(base: D.Outcome, got: D.Outcome, preserving: bool, elapsed: float) -> tuple[str, str]:
    if elapsed > SLOW_S:
        return SLOW, f"{elapsed:.1f} s"
    crash = [s for s in got.signals if s.endswith(":exception")]
    if crash:
        return CRASH, ", ".join(crash)
    verdict, sig = D.classify(base, got, preserving)
    return verdict, ", ".join(sig) if sig else (D._diff(base.obs, got.obs) if verdict == D.SILENT else "")


def _targets(only: Optional[set], work: Path) -> list:
    """Las fuentes de tabla de texto (las que leen ``_txt``) con su archivo real."""
    return [D.source_target(s, work) for s in O.SOURCES
            if (not only or s.id in only) and not s.fetch and not s.binary
            and s.fixture.endswith((".txt", ".for", ".data", ".indices", ".ascii"))]


def _variants(text: str, tid: str, name: str, fn, n: int, seed: int) -> Iterator[tuple[int, str]]:
    """Las variantes distintas (y distintas del original) que da una mutación, con su semilla."""
    seen: set[str] = set()
    for k in range(n):
        s = seed * 1_000_003 + k
        new = fn(text, random.Random(f"{tid}|{name}|{s}"))
        if new is not None and new != text and new not in seen:
            seen.add(new)
            yield s, new


def run(n: int, seed: int, only: Optional[set] = None) -> list[Hit]:
    hits: list[Hit] = []
    for t in _targets(only, Path(tempfile.mkdtemp(prefix="estres-"))):
        base = t.run(t.body)
        text = t.body.decode("utf-8", "replace")
        for name, preserving, fn in MUTS:
            for s, new in _variants(text, t.id, name, fn, n, seed):
                t0 = time.monotonic()
                got = t.run(new.encode("utf-8"))
                verdict, detail = _verdict(base, got, preserving, time.monotonic() - t0)
                hits.append(Hit(t.id, name, verdict, s, detail))
    return hits


def bad(hits: list[Hit]) -> list[Hit]:
    return [h for h in hits if h.verdict in (CRASH, SLOW, D.SILENT) and (h.target, h.mutation) not in ALLOWLIST]


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--n", type=int, default=40, help="variantes por mutación y fuente")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--target", action="append")
    ap.add_argument("--show", action="store_true", help="muestra cada variante problemática")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    hits = run(a.n, a.seed, set(a.target) if a.target else None)
    worst = bad(hits)
    by = Counter((h.target, h.mutation, h.verdict) for h in worst)
    for (tid, mut, v), c in sorted(by.items()):
        ex = next(h for h in worst if (h.target, h.mutation, h.verdict) == (tid, mut, v))
        print(f"{v:<13}{tid:<22}{mut:<15}{c:>4}× (semilla {ex.seed}) {ex.detail[:110]}")
    tot = Counter(h.verdict for h in hits)
    print(f"\n{len(hits)} variantes en {time.monotonic() - t0:.0f} s: " + ", ".join(f"{k} {v}" for k, v in sorted(tot.items()))
          + f"; problemas sin revisar: {len(worst)}")
    return 1 if worst else 0


if __name__ == "__main__":
    sys.exit(main())
