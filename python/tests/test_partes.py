"""Archivos que crecen cada día, publicados en partes bajo el límite de Cloudflare Pages (enso.partes).

Verdades independientes: el límite de 25 MiB por archivo de Cloudflare Pages (developers.cloudflare.com/pages/
platform/limits), el histórico publicado el 30 de noviembre de 2026 (news/items.jsonl de enso-peru.pages.dev:
21 640 334 bytes, 17 824 notas, ~0,5 MiB por día), y los invariantes de un registro de solo anexar: unir las partes
devuelve el archivo byte a byte, ninguna pasa del presupuesto, y agregar líneas al final no cambia las partes
cerradas.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from enso import observatory as obs
from enso import partes as P

NOW = datetime(2026, 11, 30, 2, 15, tzinfo=timezone.utc)


def _jsonl(n: int, start: int = 0, pad: int = 200) -> str:
    return "".join(json.dumps({"id": f"n{i}", "title": "x" * pad}, separators=(",", ":")) + "\n"
                   for i in range(start, start + n))


def test_budget_keeps_every_part_under_the_hosting_limit_with_room_for_a_flood():
    # 25 MiB (límite) − 10 MiB (presupuesto) = 15 MiB: más de 25 días normales de notas (~0,5 MiB/día) que la última
    # parte puede crecer en una sola corrida sin pasar el límite.
    assert P.LIMIT == 25 * 2**20 and P.BUDGET + 25 * 0.5 * 2**20 < P.LIMIT and P.WARN < P.LIMIT


def test_parts_join_back_to_the_same_bytes_and_respect_the_budget():
    text = _jsonl(100)
    parts = P.split("news/items.jsonl", text, budget=2000)
    # Cada línea: «{"id":"nI","title":"» (19 + dígitos) + 200 «x» + «"}» + «\n»: 223 bytes (n0–n9) o 224 (n10–n99).
    # 8 líneas caben en 2000 bytes (8 × 224 = 1792) y 9 no (9 × 223 = 2007): 12 partes de 8 y una de 4.
    assert [p.text.count("\n") for p in parts] == [8] * 12 + [4]
    assert "".join(p.text for p in parts) == text
    assert all(len(p.text.encode()) <= 2000 for p in parts)
    assert [p.path for p in parts[:2]] == ["news/partes/items-001.jsonl", "news/partes/items-002.jsonl"]


def test_appending_never_rewrites_a_closed_part():
    """Solo anexar: el corte voraz depende solo de las líneas anteriores, así que las partes cerradas conservan su
    sha256 y una caché o un usuario que ya las bajó no ve un cambio."""
    before = P.split("news/items.jsonl", _jsonl(50), budget=3000)
    after = P.split("news/items.jsonl", _jsonl(50) + _jsonl(30, start=50), budget=3000)
    assert [p.entry() for p in before[:-1]] == [p.entry() for p in after[:len(before) - 1]]
    assert after[len(before) - 1].text.startswith(before[-1].text)


def test_a_title_with_a_unicode_line_separator_stays_on_its_line():
    """``json.dumps(ensure_ascii=False)`` no escapa U+2028 ni U+0085; ``str.splitlines`` sí corta en ellos."""
    text = json.dumps({"id": "a", "title": "Huaico en Chosica\x85"}, ensure_ascii=False) + "\n" + _jsonl(1)
    parts = P.split("news/items.jsonl", text, budget=10)
    assert len(parts) == 2 and all(json.loads(p.text) for p in parts)


def _two_line_records(text: str) -> None:
    """Una parte: su encabezado y registros enteros de dos campos, el segundo con su salto de línea."""
    head, *rows = list(csv.reader(io.StringIO(text, newline="")))
    assert head == ["id", "titulo"] and rows
    for r in rows:
        assert len(r) == 2 and "\n" in r[1], r


def test_csv_parts_repeat_the_header_and_never_cut_a_quoted_newline():
    rows = [["id", "titulo"]] + [[f"n{i}", f"línea uno\nlínea dos {i}"] for i in range(20)]
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    parts = P.split("news/items.csv", buf.getvalue(), budget=120)
    assert len(parts) > 3
    for p in parts:
        _two_line_records(p.text)
    index = {"files": {"news/items.csv": {"parts": [p.entry() for p in parts]}}}
    text, why = P.join(index, "news/items.csv", {p.path: p.text.encode() for p in parts}.get)
    assert why == "" and text == buf.getvalue()


def test_a_csv_in_another_dialect_is_refused_not_cut():
    with pytest.raises(ValueError):
        P.split("news/items.csv", "id;titulo\r\nn1;x\r\n")


def _site(tmp_path: Path, text: str, budget: int = 2000) -> Path:
    site = tmp_path / "site"
    parts = P.split("news/items.jsonl", text, budget=budget)
    for p in parts:
        (site / p.path).parent.mkdir(parents=True, exist_ok=True)
        (site / p.path).write_text(p.text, encoding="utf-8")
    index = {"partsSchema": P.SCHEMA, "files": {"news/items.jsonl": {"parts": [p.entry() for p in parts]}}}
    (site / P.INDEX).write_text(json.dumps(index), encoding="utf-8")
    return site


def test_previous_publication_reads_the_history_from_its_parts(tmp_path):
    text = _jsonl(40)
    prev = obs.PreviousPublication(str(_site(tmp_path, text)))
    assert prev.get_text("news/items.jsonl", tries=3) == text and prev.state["news/items.jsonl"] == "ok"
    assert prev.get_bytes("news/items.jsonl") == text.encode()


def test_a_stale_or_missing_part_is_unreachable_never_a_shorter_history(tmp_path):
    text = _jsonl(40)
    site = _site(tmp_path, text)
    last = sorted((site / "news" / "partes").iterdir())[-1]
    last.write_text(last.read_text() + _jsonl(1, start=99), encoding="utf-8")  # una caché sirvió otra versión
    prev = obs.PreviousPublication(str(site))
    assert prev.get_text("news/items.jsonl") is None and prev.state["news/items.jsonl"] == "unreachable"
    assert "no coincide con el índice" in prev.problems["news/items.jsonl"]
    last.unlink()
    prev = obs.PreviousPublication(str(site))
    assert prev.get_text("news/items.jsonl") is None and prev.state["news/items.jsonl"] == "unreachable"
    # Un índice roto tampoco es «no hay histórico».
    (site / P.INDEX).write_text("{roto", encoding="utf-8")
    prev = obs.PreviousPublication(str(site))
    assert prev.get_text("news/items.jsonl") is None and prev.state["news/items.jsonl"] == "unreachable"


def test_a_publication_from_before_the_parts_is_read_whole(tmp_path):
    site = tmp_path / "old"
    (site / "news").mkdir(parents=True)
    (site / "news" / "items.jsonl").write_text(_jsonl(3), encoding="utf-8")
    prev = obs.PreviousPublication(str(site))
    assert prev.get_text("news/items.jsonl") == _jsonl(3) and prev.state["news/items.jsonl"] == "ok"
    # Sin índice ni archivo: primera publicación («missing»), no un sitio caído.
    prev = obs.PreviousPublication(str(tmp_path / "nada"))
    assert prev.get_text("news/items.jsonl") is None and prev.state["news/items.jsonl"] == "missing"


def test_parts_are_fetched_past_the_cdn_cache(monkeypatch):
    """La última parte cambia cada día con el mismo nombre: se pide con ``?t=`` como el histórico de siempre."""
    import httpx

    text = _jsonl(3)
    part = P.split("news/items.jsonl", text)[0]
    index = {"publicationId": "x", "files": {"news/items.jsonl": {"parts": [part.entry()]}}}
    seen = []

    def net(req):
        seen.append(str(req.url))
        if req.url.path.endswith("partes.json"):
            return httpx.Response(200, json=index)
        return httpx.Response(200, content=part.text.encode())

    fetcher = type("F", (), {"client": httpx.Client(transport=httpx.MockTransport(net))})()
    prev = obs.PreviousPublication("https://sitio.example/data", fetcher)
    assert prev.get_text("news/items.jsonl") == text
    assert all("?t=" in u for u in seen) and seen[1].startswith("https://sitio.example/data/news/partes/items-001.jsonl")


def test_any_published_file_near_the_limit_warns_and_one_over_it_stops_the_publication(tmp_path):
    d = tmp_path / "pub"
    (d / "news").mkdir(parents=True)
    with open(d / "news" / "clusters.json", "wb") as fh:
        fh.truncate(P.WARN)  # 20 MiB exactos: avisa (umbral inclusivo)
    with open(d / "geo.json", "wb") as fh:
        fh.truncate(P.WARN - 1)
    log = obs.EventLog()
    obs.size_events(d, log)
    assert [(e.code, e.severity) for e in log.events] == [("site-file-large", "warning")]
    assert "news/clusters.json" in log.events[0].message and "publicarlo en partes" in log.events[0].message
    with open(d / "news" / "clusters.json", "wb") as fh:
        fh.truncate(P.LIMIT)
    log = obs.EventLog()
    obs.size_events(d, log)
    assert [(e.code, e.severity) for e in log.events] == [("site-file-too-large", "error")]
    with pytest.raises(RuntimeError, match="news/clusters.json"):
        obs.validate_publication(d, "x")


JS = Path(__file__).parent / "js"
REPO = Path(__file__).resolve().parents[2]


def _node() -> str:
    import shutil

    node = shutil.which("node")
    if not node:
        pytest.skip("node no está instalado")
    return node


def test_the_old_urls_with_node():
    import subprocess

    r = subprocess.run([_node(), "--test", str(JS / "partes.test.mjs")], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-2000:]


def test_the_pages_function_serves_back_exactly_what_the_pipeline_split(tmp_path, monkeypatch):
    """Dos implementaciones, una verdad: lo que ``partes.write`` (Python) parte y lo que ``functions/_lib/partes.js``
    une en la URL de siempre es el archivo original, byte a byte, también un CSV con un campo de varias líneas."""
    import subprocess

    rows = [["Date", "Descripción"]] + [[f"2026-11-{d:02d}", f"Huaico\nen la quebrada {d} ñ"] for d in range(1, 29)]
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    contents = {"news/items.jsonl": _jsonl(60, pad=50) + json.dumps({"id": "u", "t": "a b"}, ensure_ascii=False) + "\n",
                "news/eventos-noticias.csv": buf.getvalue()}
    site = tmp_path / "site" / "data"
    monkeypatch.setattr(P, "BUDGET", 400)
    index = P.write(site, contents)
    assert all(len(f["parts"]) > 2 for f in index["files"].values())
    (site / P.INDEX).write_text(json.dumps(index), encoding="utf-8")
    script = f"""
import {{ readFile }} from 'node:fs/promises';
import {{ serve }} from {json.dumps(str(REPO / 'functions' / '_lib' / 'partes.js'))};
const root = {json.dumps(str(site.parent))};
const ASSETS = {{ async fetch(req) {{
  try {{ return new Response(await readFile(root + new URL(req.url).pathname)); }}
  catch {{ return new Response('no', {{ status: 404 }}); }} }} }};
for (const name of ['items.jsonl', 'eventos-noticias.csv']) {{
  const r = await serve(new Request('https://x.example/data/news/' + name), {{ ASSETS }}, name);
  process.stdout.write(JSON.stringify([name, await r.text()]) + '\\n');
}}
"""
    (tmp_path / "join.mjs").write_text(script, encoding="utf-8")
    r = subprocess.run([_node(), str(tmp_path / "join.mjs")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    got = dict(json.loads(line) for line in r.stdout.split("\n") if line)  # no splitlines: U+2028
    assert got == {"items.jsonl": contents["news/items.jsonl"], "eventos-noticias.csv": contents["news/eventos-noticias.csv"]}


def test_without_a_previous_publication_the_history_is_missing_not_unreachable():
    """Primera publicación (``--previous ''``): «unreachable» haría que acquire_news anotara un error
    news-history-missing en una corrida que no tiene nada que leer."""
    for prev in (obs.PreviousPublication(None), obs.PreviousPublication("https://sitio.example/data", None)):
        assert prev.get_text("news/items.jsonl") is None and "news/items.jsonl" not in prev.state
