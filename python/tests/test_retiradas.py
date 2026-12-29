"""Notas de prensa retiradas a pedido de una persona (``enso/retiradas.py``).

La nota de prueba es inventada: lleva palabras que no están en ninguna otra parte (``CANARIO``) en el titular, el resumen y
el enlace, y se busca en todo lo que escribe una corrida. Cada copia de la que podría volver tiene su prueba."""

from __future__ import annotations

import gzip
import inspect
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from enso import news as N
from enso import observatory as obs
from enso import partes
from enso import retiradas as R
from enso.fetch import Fetcher
from tools import build_historico
from tools import merge_history as M
from tools import retirar_nota as T

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
SECRET = "0123456789abcdef" * 4  # de prueba
CANARY = re.compile(r"zutanez|quimbaya", re.I)
TITLE = "Lluvias en Piura: Fulano Zutanez perdió su casa por el huaico"
LINK = "https://diario.example/zutanez-huaico"


def note(ident, link=LINK, title=TITLE, feed="andina", **more):
    return {"id": ident, "first_seen": "2026-12-20T12:00:00+00:00", "published": "2026-12-20T11:00:00+00:00", "region": "peru",
            "feed": feed, "kind": "diario", "outlet": "Diario", "relevance": "impacto", "hazards": [],
            "title": title, "summary": "El vecino Quimbaya cuenta lo que pasó.", "link": link, **more}


def other(n):
    return note(f"o{n}", f"https://diario.example/otra-{n}", f"Huaico número {n} en Piura", summary="Sin nombres.")


#: La misma nota por el medio (con otro esquema y servidor) y por Google Noticias (otro enlace, mismo titular).
COPIES = [note("c1"), note("c2", "http://www.diario.example/zutanez-huaico/?utm_source=x"),
          note("c3", "https://news.google.com/rss/articles/CANARIO", TITLE.upper(), feed="gnews-peru")]


def withdrawn(*texts):
    return R.Withdrawn({R.digest(SECRET, t) for t in (texts or (R.link_text(LINK), R.title_text(TITLE)))}, SECRET)


def lines(items):
    return "".join(json.dumps(i, ensure_ascii=False, separators=(",", ":")) + "\n" for i in items)


def everything(*folders: Path) -> dict[str, str]:
    """Todo lo escrito, con los .gz abiertos."""
    out = {}
    for d in folders:
        for p in [d] if d.is_file() else sorted(x for x in d.rglob("*") if x.is_file()):
            raw = p.read_bytes()
            out[str(p)] = (gzip.decompress(raw) if p.suffix == ".gz" else raw).decode("utf-8", "replace")
    return out


def rss(*entries, source=""):
    items = "".join(f"<item><title>{t}</title><link>{u}</link><description>{d}</description>"
                    f"<pubDate>Sun, 20 Dec 2026 11:00:00 GMT</pubDate>{source}</item>" for t, u, d in entries)
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{items}</channel></rss>'.encode()


# ------------------------------------------------------------------------------------------------ qué cuenta como la nota

def test_the_same_story_by_link_or_by_title_and_nothing_else():
    items = [other(1), *COPIES, other(2)]
    assert [i["id"] for i in withdrawn().keep(items)] == ["o1", "o2"]
    assert [i["id"] for i in withdrawn(R.link_text(LINK)).keep(items)] == ["o1", "c3", "o2"]  # solo el enlace
    assert R.Withdrawn({R.digest("otra" * 16, R.link_text(LINK))}, SECRET).keep(items) == items


def test_an_empty_link_or_title_never_matches():
    gone = R.Withdrawn({R.digest(SECRET, "l:"), R.digest(SECRET, "t:")}, SECRET)
    assert gone.keep([{"id": "a"}, {"id": "b", "link": "", "title": " "}]) == [{"id": "a"}, {"id": "b", "link": "", "title": " "}]


def test_an_official_alert_is_never_withdrawn_even_with_the_same_title_and_link():
    """Quien consiga que se retire un titular repetido no puede esconder una alerta del mapa ni del boletín."""
    alert = note("aviso", feed="senamhi-lluvias")
    for gone in (withdrawn(), R.Withdrawn(blind=True)):
        assert gone.keep([alert, note("c1")]) == [alert]
        found = [alert]
        assert gone.sweep("senamhi-lluvias", [{"link": LINK, "title": TITLE}], found) is False and found == [alert]


def test_an_empty_list_changes_no_byte():
    text = lines([other(1), *COPIES]) + "roto\n\n[1]\n"
    csv_text = N.to_csv([other(1), *COPIES])
    items, doc = [other(1)], {"clusters": [{"id": "x"}]}
    assert R.NONE.jsonl(text) is text and R.NONE.csv(csv_text) is csv_text
    assert R.NONE.keep(items) is items and R.NONE.carried("news/clusters.json", doc) is doc


# ------------------------------------------------------------------------------------------------ cada formato

def test_the_other_lines_stay_byte_for_byte_and_in_order():
    odd = json.dumps(other(3), indent=None) + "  \n"  # otro espaciado, y un separador de línea dentro del texto
    text = lines([other(1)]) + odd + lines([note("u", title="A\u2028B", link="https://a.example/u")]) + "roto\n"
    dirty = lines([COPIES[0]]) + text + lines(COPIES[1:])
    assert withdrawn().jsonl(dirty) == text


def test_a_withdrawn_note_with_a_line_separator_is_found():
    odd = note("c9", title="Titular\u2028partido", link="https://diario.example/c9")
    assert N.read_jsonl(lines([odd])) == [odd]  # antes la línea se partía en dos y la nota contaba como dañada
    assert withdrawn(R.link_text(odd["link"])).jsonl(lines([odd, other(1)])) == lines([other(1)])


def test_csv_rows_by_link_title_or_an_id_already_found():
    good = [other(1), note("m", "https://a.example/m", "Con\nsalto, y «comas»", summary="Sin nombres.")]
    gone = withdrawn()
    assert gone.csv(N.to_csv([*good, *COPIES])) == N.to_csv(good)
    # El CSV del equipo no trae el titular aparte: la copia de Google sale por su id, visto en el histórico.
    team = "Date,Fuente,NoticiaId,Description\n2026-12-20,https://news.google.com/rss/articles/CANARIO,c3,Zutanez\n"
    assert "Zutanez" in withdrawn().csv(team)
    gone.jsonl(lines(COPIES))
    assert gone.csv(team) == team.split("\n")[0] + "\n"


def test_clusters_lose_the_note_and_its_title():
    link = [{"id": i["id"], "title": i["title"], "url": i["link"], "outlet": "Diario"} for i in [*COPIES, other(1)]]
    lead = {"id": "c1", "title": TITLE, "summary": "El vecino Quimbaya…", "count": 4, "links": link}
    only = {"id": "c1", "title": TITLE, "summary": "x", "count": 1, "links": link[:1]}
    clean = {"id": "o9", "title": "Otra", "summary": "s", "count": 1, "links": [link[3]]}
    got = withdrawn().carried("news/clusters.json", {"days": 14, "clusters": [lead, only, clean]})
    assert not CANARY.search(json.dumps(got)) and got["days"] == 14
    assert got["clusters"] == [{"id": "o1", "title": other(1)["title"], "summary": "", "count": 1, "links": [link[3]]}, clean]


def test_what_an_authority_said_goes_with_the_withdrawn_note_it_came_from():
    """``declaraciones`` copia el titular de una nota: en una corrida que no leyó noticias volvía a salir."""
    said = [{"id": i["id"], "quien": "MTC", "titular": i["title"], "url": i["link"]} for i in [*COPIES, other(1)]]
    doc = {"clusters": [], "declaraciones": said}
    assert withdrawn().carried("news/clusters.json", doc)["declaraciones"] == said[3:]
    assert "declaraciones" not in withdrawn().carried("news/clusters.json", {"clusters": []})


@pytest.mark.parametrize("gone", [withdrawn, lambda: R.Withdrawn(blind=True)], ids=["con-clave", "sin-clave"])
def test_an_official_alert_stays_in_the_groups_even_with_the_title_of_the_note(gone):
    """Una corrida que no leyó noticias vuelve a publicar los grupos de la anterior, y no se miraba de qué feed venía cada una."""
    alert = {**COPIES[0], "id": "coen1", "feed": "indeci-coen", "link": "https://www.gob.pe/coen/1"}
    links = [N._cluster_link(i) for i in (alert, COPIES[0])]
    assert [x.get("official", False) for x in links] == [True, False]
    doc = {"clusters": [{"id": i["id"], "title": TITLE, "summary": "x", "count": 2, "links": links} for i in (alert, COPIES[0])]}
    got = gone().carried("news/clusters.json", doc)["clusters"]
    assert [(c["id"], c["count"], c["links"]) for c in got] == [("coen1", 1, links[:1])] * 2
    assert [c["summary"] for c in got] == ["x", ""], "solo pierde el resumen el grupo que encabezaba la nota"


# ------------------------------------------------------------------------------------------------ una corrida entera

@pytest.fixture
def world(tmp_path, monkeypatch):
    """El sitio, la copia de data-archive y el estado de los feeds diarios tienen la nota, y dos feeds la siguen trayendo:
    el del medio, junto a otra; y el de Google, que se lee una vez al día."""
    feeds = [N.FEED_BY_ID["andina"], N.FEED_BY_ID["gnews-peru"]]
    monkeypatch.setattr(N, "FEEDS", feeds)
    new = ("Huaico corta la carretera en Piura y deja damnificados", "https://diario.example/nueva", "Sin nombres.")
    bodies = {feeds[0].url: rss((TITLE, COPIES[1]["link"], "Quimbaya"), new),
              feeds[1].url: rss((f"{TITLE} - Diario", COPIES[2]["link"], "Quimbaya"),
                                  source='<source url="https://diario.example">Diario</source>')}
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kw: real(**{**kw, "transport": httpx.MockTransport(
        lambda req: httpx.Response(200, content=bodies[str(req.url)], headers={"content-type": "application/rss+xml"}))}))
    site, history, state = tmp_path / "site", tmp_path / "history", tmp_path / "state.json"
    old = [other(1), COPIES[0], other(2), COPIES[2]]
    index = partes.write(site, {"news/items.jsonl": lines(old), "news/items.csv": N.to_csv(old)})
    (site / partes.INDEX).write_text(json.dumps(index), encoding="utf-8")
    (site / "news" / "feeds.json").write_text(json.dumps({"history": {"items": 4}, "feeds": []}), encoding="utf-8")
    (site / "news" / "clusters.json").write_text(json.dumps({"clusters": [
        {"id": "c1", "title": TITLE, "links": [{"id": "c1", "title": TITLE, "url": LINK}]}]}), encoding="utf-8")
    history.mkdir()
    (history / "items.jsonl.gz").write_bytes(gzip.compress(lines([*old, COPIES[1], other(3)]).encode()))
    state.write_text(json.dumps({"schema": "enso-reader-state/1", "feeds": {feeds[1].url: {
        "status": {"id": "gnews-peru", "ok": True, "httpStatus": 200, "checkedAt": "2026-12-20T12:00:00+00:00"},
        "items": [COPIES[2]]}}}), encoding="utf-8")

    def go(gone, raw="raw"):
        fetcher, log = Fetcher(polite_delay=0), obs.EventLog()
        got = obs.acquire_news(fetcher, None, obs.PreviousPublication(str(site), fetcher, gone), log, NOW, tmp_path / raw,
                               history, reader={feeds[1].url}, reader_state=state)
        return got, log
    go.site, go.state, go.tmp = site, state, tmp_path
    return go


def test_the_note_would_come_back_from_every_copy_without_the_list(world):
    """El control: si esta prueba fallara, las de abajo no probarían nada."""
    got, _ = world(R.NONE)
    assert {"c1", "c2", "c3"} <= {i["id"] for i in got["items"]}
    assert "andina" in got["raw"] and "gnews-peru" in got["raw"]


def _traces(*folders):
    return [f for f, text in everything(*folders).items() if CANARY.search(text)]


def test_a_run_with_the_site_the_copy_the_state_and_the_feed_dirty_publishes_no_trace(world):
    got, _ = world(withdrawn())
    assert not CANARY.search(json.dumps(dict(got), ensure_ascii=False, default=str))
    assert _traces(world.tmp / "raw", world.state) == []
    world(withdrawn(), "raw2")  # la corrida siguiente, con las copias todavía sucias
    assert _traces(world.tmp / "raw2", world.state) == []


def test_a_run_that_leaves_a_note_out_keeps_every_other_one(world):
    got, _ = world(withdrawn())
    assert [i["id"] for i in got["items"]][:3] == ["o1", "o2", "o3"]  # las demás, en su orden
    assert any(i["link"].endswith("/nueva") for i in got["items"])     # la otra nota del mismo feed sí entra
    assert got["raw"] == {}                                            # la respuesta tal cual la traía


def test_the_raw_answer_is_dropped_even_if_the_note_was_of_no_interest():
    """La respuesta del feed se publica tal cual (``archive/feeds``): también lleva las notas que el sitio descartó."""
    entry = {"title": "Farándula", "link": LINK, "summary": "", "published": None}
    assert withdrawn().sweep("andina", [entry], []) is True
    assert withdrawn().sweep("andina", [{**entry, "link": "https://diario.example/x"}], []) is False


def test_a_run_without_the_key_keeps_the_official_alerts_and_no_press(world):
    alert = note("aviso", "https://senamhi.example/1", "Aviso", feed="senamhi-lluvias")
    text = lines([alert, other(1)])
    assert R.Withdrawn(blind=True).jsonl(text) == lines([alert])
    got, _ = world(R.Withdrawn(blind=True))
    assert got["items"] == [] and got["raw"] == {}


def test_a_run_that_could_not_read_the_news_republishes_them_clean(world, tmp_path):
    prev = obs.PreviousPublication(str(world.site), None, withdrawn())
    out = tmp_path / "out"
    grown = obs._carry_grown(prev, obs.archive.Writer(out), NOW.date())
    assert set(grown) == {"news/items.jsonl", "news/items.csv"} and grown["news/items.jsonl"] == lines([other(1), other(2)])
    pages = everything(out)
    assert pages and not any(CANARY.search(t) for t in [*grown.values(), *pages.values()])


def test_the_whole_run_reads_the_list_and_carries_the_previous_files_clean(world, tmp_path, monkeypatch):
    """``run`` sin noticias, de principio a fin: también la consola de lugares y la lista de correcciones, que solo trae
    ids (y el id sale del enlace y el titular)."""
    geo = world.site / "geo"
    geo.mkdir()
    (geo / "items.json").write_text(json.dumps({"items": [COPIES[0], other(1)]}), encoding="utf-8")
    fixes = [{"id": i, "action": "reject", "places": [], "rev": 1} for i in ("c3", "o1")]
    (geo / "overrides.json").write_text(json.dumps({"overrides": fixes}), encoding="utf-8")
    monkeypatch.setattr(obs.retiradas, "load", withdrawn)
    out = tmp_path / "out"
    obs.run(out, str(world.site), offline=True, only=["cpc-sstoi"], today=NOW.date())
    files = everything(out)
    assert [f for f, t in files.items() if CANARY.search(t)] == []
    assert json.loads(files[str(out / "geo" / "overrides.json")])["overrides"] == fixes[1:]
    assert "o1" in files[str(out / "news" / "partes" / "items-001.jsonl")]


def test_a_site_from_before_the_parts_is_cleaned_too(tmp_path):
    (tmp_path / "news").mkdir()
    (tmp_path / "news" / "items.jsonl").write_text(lines([COPIES[0], other(1)]), encoding="utf-8")
    prev = obs.PreviousPublication(str(tmp_path), None, withdrawn())
    assert prev.get_text("news/items.jsonl") == lines([other(1)])


def test_a_place_correction_of_a_withdrawn_note_is_not_published(world, monkeypatch):
    from enso import geo_overrides as GO

    fixes = [{"id": i, "action": "reject", "places": None, "rev": 1, "at": None} for i in ("c1", "o1")]
    monkeypatch.setattr(GO, "fetch_overrides", lambda *a, **k: (fixes, "consola"))
    got, _ = world(withdrawn())
    assert [o["id"] for o in got["geo"]["overrides"]["overrides"]] == ["o1"]


def test_without_the_key_the_place_corrections_of_official_alerts_still_apply(world, monkeypatch):
    """A ciegas se perdían todas, y una alerta corregida a Piura volvía al departamento equivocado."""
    from enso import geo_overrides as GO

    alert = note("aviso", "https://senamhi.example/1", "Aviso", feed="senamhi-lluvias")
    fixes = [{"id": i, "action": "reject", "places": None, "rev": 1, "at": None} for i in ("c1", "aviso", "o1")]
    blind = R.Withdrawn(blind=True)
    assert [f["id"] for f in blind.fixes(fixes, [alert, other(1)])] == ["aviso"]
    # Y en un archivo que se vuelve a publicar tal cual: los ids de los avisos salen del que va antes.
    blind = R.Withdrawn(blind=True)
    assert blind.carried("geo/items.json", {"items": [alert, COPIES[0]]}) == {"items": [alert]}
    assert blind.carried("geo/overrides.json", {"overrides": fixes})["overrides"] == [fixes[1]]
    # En la corrida: el aviso está en el histórico del sitio.
    index = partes.write(world.site, {"news/items.jsonl": lines([alert, other(1)]), "news/items.csv": N.to_csv([alert, other(1)])})
    (world.site / partes.INDEX).write_text(json.dumps(index), encoding="utf-8")
    monkeypatch.setattr(GO, "fetch_overrides", lambda *a, **k: (fixes, "consola"))
    got, _ = world(R.Withdrawn(blind=True))
    assert [o["id"] for o in got["geo"]["overrides"]["overrides"]] == ["aviso"]


# ------------------------------------------------------------------------------------------------ la lista y su clave

def _list(path, keys, secret=SECRET, **more):
    path.write_text(json.dumps({"schema": R.SCHEMA, "comprobacion": R.digest(secret, R.CHECK_TEXT), "claves": sorted(keys), **more}),
                    encoding="utf-8")
    return path


@pytest.mark.parametrize("secret", ["", "otra clave" * 5])
def test_a_missing_or_wrong_key_is_blind_never_an_empty_list(tmp_path, secret, monkeypatch):
    p = _list(tmp_path / "l.json", withdrawn().keys)
    assert not R.load(p, SECRET).blind and R.load(p, SECRET).keys == withdrawn().keys
    assert R.load(p, secret).blind
    monkeypatch.setattr(R, "PATH", p)
    monkeypatch.setattr(obs.retiradas, "load", lambda: R.Withdrawn(blind=True))
    log = obs.EventLog()
    assert obs.withdrawn_notes(log, offline=False).blind
    assert [(e.severity, e.code) for e in log.events] == [("error", "withdrawn-notes-unreadable")]


def test_a_damaged_list_is_blind_too(tmp_path):
    p = tmp_path / "l.json"
    for text in ("", "{", "[]", '{"schema": "enso-retiradas/1"}'):
        p.write_text(text, encoding="utf-8")
        assert R.load(p, SECRET).blind, text
    assert R.load(tmp_path / "no-existe.json", SECRET).blind


def test_the_public_list_says_nothing_about_the_note():
    doc = json.loads(R.PATH.read_text(encoding="utf-8"))
    assert R.problems(doc) == []
    good = {"schema": R.SCHEMA, "comprobacion": "0" * 32, "claves": ["a" * 32]}
    assert R.problems(good) == []
    for bad in ({**good, "motivo": "menor"}, {**good, "claves": [LINK]}, {**good, "claves": [N.item_id(LINK, TITLE)]},
                {**good, "claves": ["b" * 32, "a" * 32]}, {**good, "comprobacion": ""}):
        assert R.problems(bad), bad


# ------------------------------------------------------------------------------------------------ data-archive y Memoria

def test_the_archive_copy_and_its_daily_files_are_cleaned_and_none_is_deleted(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "news"
    folder.mkdir()
    old, new, day = folder / "items.jsonl.gz", tmp_path / "new.jsonl.gz", folder / "2026-12-20.jsonl"
    old.write_bytes(gzip.compress(lines([other(1), COPIES[0]]).encode()))
    new.write_bytes(gzip.compress(lines([other(1), COPIES[2], other(2)]).encode()))
    day.write_text(lines([COPIES[1]]), encoding="utf-8")
    (folder / "2026-12-21.jsonl").write_text(lines([other(1)]), encoding="utf-8")
    before = everything(folder)
    monkeypatch.setattr(M.retiradas, "load", lambda: R.Withdrawn(blind=True))
    assert M.main([str(new), str(old)]) == 0 and everything(folder) == before  # sin la clave no se toca nada
    assert "::warning::La lista de notas retiradas" in capsys.readouterr().out
    monkeypatch.setattr(M.retiradas, "load", withdrawn)
    assert M.main([str(new), str(old)]) == 0
    after = everything(folder)
    # Los días quedan todos vacíos: si solo cambiara el de la nota, el commit público la mostraría como la única línea borrada.
    assert after == {str(old): lines([other(1), other(2)]), str(day): "", str(folder / "2026-12-21.jsonl"): ""}


@pytest.mark.parametrize("broken", ["cortado", "no-cabe"])
def test_the_daily_files_are_kept_when_the_copy_could_not_be_written(broken, tmp_path, monkeypatch, capsys):
    """La copia quedaba como estaba y el archivo del día, vacío: las notas de esta corrida no estaban en ninguna parte."""
    old, new, day = tmp_path / "items.jsonl.gz", tmp_path / "nuevo.jsonl.gz", tmp_path / "2026-12-20.jsonl"
    old.write_bytes(gzip.compress(lines([other(1)]).encode()))
    full = gzip.compress(lines([other(2)]).encode())
    new.write_bytes(full[:-12] if broken == "cortado" else full)
    day.write_text(lines([other(2)]), encoding="utf-8")
    monkeypatch.setattr(M.retiradas, "load", withdrawn)
    monkeypatch.setattr(M.merge, "__defaults__", (10 if broken == "no-cabe" else M.LIMIT, R.NONE))
    assert M.main([str(new), str(old)]) == 0 and "::warning::" in capsys.readouterr().out
    assert (day.read_text(encoding="utf-8"), gzip.decompress(old.read_bytes()).decode()) == (lines([other(2)]), lines([other(1)]))


def test_memoria_drops_the_record_or_only_its_link():
    press = {"Origen": "prensa", "Fuente": LINK, "Description": f"«{TITLE}» (nota de Diario publicada el 2017-03-01)"}
    google = {**press, "Fuente": COPIES[2]["link"]}
    kept = {"Origen": "sinpad", "Fuente": "https://sinpad.example/1", "Corroboracion": 2,
            "FuentesAdicionales": f"https://a.example/x | {LINK}", "Description": "Huaico"}
    same = {**kept, "FuentesAdicionales": "https://a.example/x", "Corroboracion": 1}
    assert withdrawn().catalog([press, google, dict(kept), dict(same)]) == [same, same]
    assert R.NONE.catalog([press]) == [press]
    with pytest.raises(SystemExit, match=R.SECRET_ENV):
        R.Withdrawn(blind=True).catalog([press])
    # La construcción la llama en sus dos caminos (completa y --desde-catalogo), antes de conciliar.
    main = inspect.getsource(build_historico.main)
    assert main.index("retiradas.load().catalog(records)") < main.index("CO.apply(records, territory)")
    assert main.index("harvest(manifest") < main.index("retiradas.load().catalog(records)")


# ------------------------------------------------------------------------------------------------ la herramienta

def test_the_tool_follows_links_and_titles_to_every_copy():
    """Del enlace del medio al titular, del titular a Google, y del enlace de Google a su otro titular."""
    renamed = note("c4", COPIES[2]["link"], "Zutanez: otro titular", feed="gnews-peru")
    found, texts = T.copies([other(1), *COPIES, renamed, note("aviso", feed="senamhi-lluvias")], LINK)
    assert [i["id"] for i in found] == ["c1", "c2", "c3", "c4"]
    gone = R.Withdrawn({R.digest(SECRET, t) for t in texts}, SECRET)
    later = note("c5", "https://otro.example/copia", "Zutanez: otro titular", feed="gnews-peru")
    assert gone.keep([later, other(1)]) == [other(1)]  # llega cuando las demás ya no están
    assert [i["id"] for i in T.copies([*COPIES], LINK, only_link=True)[0]] == ["c1", "c2"]


def test_the_tool_does_not_take_other_notes_with_a_repeated_headline():
    weather = [note(f"w{d}", f"https://diario.example/clima-{d}", "Clima en Piura: lluvias de mañana",
                    published=f"2026-12-{d:02d}T10:00:00+00:00") for d in range(1, 10)]
    found, texts = T.copies([*weather, other(1)], weather[0]["link"])
    assert [i["id"] for i in found] == ["w1"] and texts == [R.link_text(weather[0]["link"])]
    map_link = "https://firms.example/mapa"
    assert T.copies([note("f", map_link, "Focos", feed="firms-focos")], map_link) == ([], [])


def test_the_tool_writes_keys_only_and_refuses_another_key(tmp_path):
    p = tmp_path / "l.json"
    p.write_text(json.dumps({"schema": R.SCHEMA, "comprobacion": "", "claves": []}), encoding="utf-8")
    texts = T.copies(COPIES, LINK)[1]
    assert T.write(texts, SECRET, p) == len(texts) == 3 and T.write(texts, SECRET, p) == 0
    assert not CANARY.search(p.read_text(encoding="utf-8")) and R.problems(json.loads(p.read_text(encoding="utf-8"))) == []
    assert R.load(p, SECRET).keep([*COPIES, other(1)]) == [other(1)]
    with pytest.raises(SystemExit):
        T.write(texts, "f" * 64, p)


def test_the_tool_finds_a_name_with_or_without_accents_and_asks_for_it(tmp_path, monkeypatch, capsys):
    """Quien pide el retiro no siempre da el enlace. El nombre se pregunta: un argumento queda en el historial de la consola."""
    items = [note("a", title="Habla ZUTÁNEZ, vecino", summary=""), note("b", title="Otro", summary="Dice Fulano Zutanez."),
             note("c", title="Zutanezco no es", summary=None), note("d", feed="senamhi-lluvias"), other(1)]
    assert [i["id"] for i in T.mentions(items, "zutanez")] == ["a", "b"]
    assert [i["id"] for i in T.mentions(items, " Fulano  Zutánez ")] == ["b"] and T.mentions(items, " ") == []
    p = tmp_path / "h.jsonl"
    p.write_text(lines(items), encoding="utf-8")
    monkeypatch.setattr("builtins.input", lambda _: "Zutánez")
    assert T.main(["--buscar", "--historico", str(p)]) == 0 and "2 notas de prensa" in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda _: "nadie")
    assert T.main(["--buscar", "--historico", str(p)]) == 1


def test_the_check_counts_what_is_left_without_naming_it(world, tmp_path, monkeypatch, capsys):
    p = _list(tmp_path / "l.json", withdrawn().keys)
    monkeypatch.setattr(T.R, "load", lambda secret: R.Withdrawn(json.loads(p.read_text())["claves"], secret))
    monkeypatch.setenv(R.SECRET_ENV, SECRET)
    (world.site / "geo").mkdir()
    (world.site / "geo" / "items.json").write_text(json.dumps({"items": [COPIES[0]]}), encoding="utf-8")
    assert T.main(["--revisar", str(world.site)]) == 1
    out = capsys.readouterr().out
    assert all(name in out for name in ("items-001.jsonl", "clusters.json", "geo/items.json")) and not CANARY.search(out)


@pytest.mark.parametrize("absent", ["news/items.jsonl", "news/items.csv", "news/clusters.json", "geo/items.json"])
def test_the_check_does_not_pass_without_having_checked(absent, tmp_path, monkeypatch, capsys):
    """Con una bajada que falló, o con la lista de una copia vieja, decía «0 reapariciones»."""
    names = ["news/items.jsonl", "news/items.csv", "news/clusters.json", "geo/items.json"]
    for name, text in zip(names, ["", "", '{"clusters": []}', '{"items": []}']):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    keys = withdrawn().keys
    monkeypatch.setattr(T.R, "load", lambda secret: R.Withdrawn(keys, secret))
    monkeypatch.setenv(R.SECRET_ENV, SECRET)
    assert T.main(["--revisar", str(tmp_path)]) == 0 and "4 archivos revisados. 0 reapariciones." in capsys.readouterr().out
    (tmp_path / absent).unlink()
    with pytest.raises(SystemExit, match=f"No se revisó nada: en .* falta {re.escape(absent)}"):
        T.main(["--revisar", str(tmp_path)])
    keys = []
    with pytest.raises(SystemExit, match="no tiene claves en esta copia: no se revisó nada"):
        T.main(["--revisar", str(tmp_path)])
