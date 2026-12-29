"""Escribir la corrección de un aviso que el boletín ya mandó mal (docs/operaciones.md, «Corregir un aviso ya mandado»).

Lee las ediciones publicadas, busca qué dijimos en cada departamento y arma la corrección con las reglas de
``enso/correcciones.py``. Muestra el correo que saldría. No manda nada: la corrección sale cuando se fusiona
``config/correcciones-boletin.json`` y el sitio ya no muestra de más.

    python -m tools.corregir_aviso --listar                      # qué dijo cada edición: clave, nivel y departamentos
    python -m tools.corregir_aviso CLAVE --dice 20=amarillo 24=ninguno 02=sin-confirmar \\
        --enlace "$enlace" [--escribir]                        # antes, enlace=$(cat): pegue la dirección, Intro y Ctrl+D

``--dice``: qué nivel da el aviso en cada departamento equivocado o dudoso. ``ninguno``: el aviso no le daba nivel. ``sin-confirmar``:
todavía no se pudo leer; el correo pide tratarlo como vigente. Si después se sabe más, repita la orden con lo nuevo: la corrección
siguiente del mismo aviso trae sola los departamentos de la anterior y toma su lugar. Si el nivel dudoso era el correcto, dé ese
mismo nivel y el correo lo confirma. ``--decia 20=naranja``: si dijimos rojo y era cierto, y lo que estuvo mal es el naranja.

Si el sitio ya volvió a una publicación anterior, las ediciones retiradas no están ahí: dé con ``--boletin`` la dirección del
despliegue retirado (``https://<id>.enso-peru.pages.dev/data/boletin.json``)."""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from enso import boletin as B
from enso import correcciones as C

LIVE = B.SITE + "data/boletin.json"
COLORS = {rank: word for word, rank in C.RANKS.items()}


def read(source: str) -> dict:
    """``boletin.json`` de una carpeta o del sitio. Con «User-Agent»: Cloudflare contesta 403 al de Python."""
    if source.startswith("https://"):
        req = urllib.request.Request(source, headers={"User-Agent": "observatorio-enso-peru corregir-aviso"})
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 (solo https)
            return json.load(r)
    return json.loads(Path(source).read_text(encoding="utf-8"))


def draft(doc: dict, args: argparse.Namespace, now: datetime, earlier: list[dict]) -> dict:
    """La corrección: lo que dijimos de cada departamento sale de las ediciones; lo que decía el aviso, de ``--dice``. ``earlier``:
    las ya escritas de ese aviso, de donde salen los departamentos que esta vez no se nombran."""
    before = earlier[-1] if earlier else {"lugares": {}}
    says, wrong = _pairs(args.dice), _pairs(args.decia, "--decia", C.RANKS)
    _all_named(doc, before, says)
    _answer_first(doc, before, wrong)
    table = {**before["lugares"], **_table(doc, args.clave, says, before["lugares"], wrong)}
    return {
        "id": _free_id(args.clave, now, earlier), "clave": args.clave, **_who(doc, args, before), "motivo": _why(args, before, table),
        "enlace": args.enlace, "revisado": now.isoformat(timespec="minutes"), "hasta": doc["editionAt"],
        "parcial": _partial(doc, args.clave, before, table), "lugares": table,
    }


def _all_named(doc: dict, before: dict, says: dict[str, str]) -> None:
    """Si la corrección anterior nunca salió y después dijimos algo peor en un departamento, hay que volver a mirarlo: copiarlo como
    estaba dejaría ese nivel sin corregir."""
    lost = [d for d in C.got_worse(before, C.announced(doc)) if d not in says] if _unseen(doc, before) else []
    if lost:
        raise SystemExit(f"Después de escribir la corrección anterior, que todavía no salió, dijimos más en {_named(lost)}. Mire el aviso y "
                         f"dé también en --dice qué nivel da ahí ({' '.join(f'{d}=…' for d in lost)}).")


def _unseen(doc: dict, before: dict) -> bool:
    """¿Hay una corrección anterior de ese aviso que ninguna edición publicó?"""
    return bool(before["lugares"]) and before["id"] not in C._seen(doc.get("state"))


def _answer_first(doc: dict, before: dict, wrong: dict[str, str]) -> None:
    """Si el nivel de antes quedó en duda y ya está escrito que era correcto, pero no salió, ``--decia`` tomaría su lugar: quien leyó la duda
    se quedaría sin la respuesta."""
    waits = [d for d in wrong if _unseen(doc, before) and _confirmed_only_here(doc, before, d)]
    if waits:
        raise SystemExit(f"La corrección anterior dice que el nivel que estaba en duda en {_named(waits)} era correcto, y todavía no salió: con "
                         "--decia puede no llegarle a quien leyó la duda. Publíquela primero y repita la orden.")


def _confirmed_only_here(doc: dict, before: dict, dep: str) -> bool:
    """¿Se puso en duda ahí, y la respuesta está en ``before`` y no en el sitio? Lo que no salió puede ser la fila de otro departamento."""
    p, key = before["lugares"].get(dep), before.get("clave")
    return bool(p and p["dice"] == p["decia"] != _published(doc, key, dep) and _corrected_at(doc, key, dep))


def _named(deps: list[str]) -> str:
    return B.join_es([f"{d} ({B.DEP_NAMES[d]})" for d in deps])


def _free_id(clave: str, now: datetime, earlier: list[dict]) -> str:
    stem = f"{now:%Y-%m-%d}-{re.sub(r'[^a-z0-9]+', '-', clave.lower())}"[:70]
    return stem if not earlier else f"{stem}-{len(earlier) + 1}"


def _who(doc: dict, args: argparse.Namespace, before: dict) -> dict:
    """Cómo se llama el aviso y quién lo emitió: lo que se dio en la orden, lo de la corrección anterior o lo del sitio."""
    event = next((e for e in doc["events"] if e["key"] == args.clave), None)
    issuer = B.issuer(event) if event else ""
    return {"aviso": args.aviso or before.get("aviso") or _name(doc, args.clave, event),
            "institucion": args.institucion or before.get("institucion") or issuer or ""}


def _why(args: argparse.Namespace, before: dict, table: dict) -> str:
    wrong = any(p["dice"] not in (p["decia"], C.UNKNOWN) for p in table.values())
    return (args.motivo or before.get("motivo") or "lectura") if wrong else ""


def _partial(doc: dict, clave: str, before: dict, table: dict) -> bool:
    """¿El aviso nombraba más departamentos? Si ya no está en las ediciones, lo que decía la corrección anterior."""
    named = {d for s in _about(doc, clave) for d in s.ranks}
    return bool(named - set(table)) if named else bool(before.get("parcial"))


def _about(doc: dict, clave: str) -> list[C.Said]:
    return [s for s in C.announced(doc) if clave in s.keys]


def _pairs(items: list[str], option: str = "--dice", words: Iterable[str] = C.SAYS) -> dict[str, str]:
    """``20=amarillo`` → {"20": "amarillo"}."""
    out = {}
    for item in items:
        dep, _, says = item.partition("=")
        if dep not in B.DEP_NAMES or says not in words:
            raise SystemExit(f"{option} {item}: es CÓDIGO=NIVEL, con el código del departamento y uno de {', '.join(words)}.")
        out[dep] = says
    return out


def _table(doc: dict, key: str, says: dict[str, str], known: dict[str, dict], wrong: dict[str, str]) -> dict[str, dict]:
    """La fila de cada departamento de ``--dice``. De uno ya corregido o puesto en duda se conserva lo que dijimos: la edición pudo
    salir de las guardadas, o tener ya la frase cambiada. Salvo que después lo hayamos dicho mal otra vez: entonces es otro error,
    y n8n tiene que contarlo también a quien ya recibió la corrección del primero. ``wrong``: el nivel que estuvo mal, donde uno más
    alto fue cierto; esas frases no cuentan."""
    about = _about(doc, key)
    if not about and not set(says) <= set(known):
        raise SystemExit(f"Ninguna de las últimas {len(doc['recent'])} ediciones anunció {key}. Vea --listar. Si el sitio volvió a una "
                         "publicación anterior, dé con --boletin la dirección del despliegue retirado.")
    heard = {d: [s for s in about if s.ranks.get(d, 0) <= C.RANKS[wrong.get(d, "rojo")]] for d in says}
    return {d: _known_place(doc, key, known[d], heard[d], d, word, wrong.get(d, "")) if d in known else _place(heard[d], d, word) for d, word in says.items()}


def _known_place(doc: dict, key: str, known: dict, about: list[C.Said], dep: str, says: str, chosen: str) -> dict:
    """La fila nueva de un departamento que ya tenía una. Un nivel que se confirmó era cierto entonces; si ahora el aviso da menos,
    también lo tiene que saber quien solo recibió ese, así que cuenta desde ahí y no desde el error de después. ``chosen``: el
    nivel que estuvo mal, si la persona lo dio en ``--decia``. Ese manda: si el de antes ya se confirmó, cuenta lo que dijimos después."""
    again = _said_again(doc, key, dep, about)
    if known["dice"] == C.UNKNOWN and not chosen and (_same_doubt(doc, key, dep, again) or _was_right(again, dep, says)):
        again = []
    if again:
        return _place(about if _published(doc, key, dep) == known["decia"] else again, dep, says)
    after = _since_confirmed(doc, key, dep, known, about, chosen) if chosen and known["dice"] == known["decia"] else []
    return _place(after, dep, says) if after else _now_says(known, about, dep, says)


def _since_confirmed(doc: dict, key: str, dep: str, known: dict, about: list[C.Said], wrong: str) -> list[C.Said]:
    """Lo que se dijo de ese departamento desde la edición que confirmó su nivel. Uno más bajo que el confirmado pudo salir antes de la
    respuesta, con el otro todavía en duda: cuenta desde que se dijo el confirmado."""
    since = C._instant(known["fecha"]) if C.RANKS[wrong] < C.RANKS[known["decia"]] else _corrected_at(doc, key, dep)
    return [s for s in about if since and s.at >= since and s.ranks.get(dep)]


def _now_says(known: dict, about: list[C.Said], dep: str, says: str) -> dict:
    """La fila de antes con lo que ahora se sabe. Si el aviso decía todavía menos, también estaba mal lo que dijimos antes: cuenta
    desde ahí. Si después dijimos más, cuenta ese nivel. Y si salió en un cambio importante, le toca también a quien pidió solo esos.
    Un nivel más alto que el error, y de antes, se dio por cierto al escribirla (``--decia``): sigue siéndolo. Una duda repetida no mira lo de
    antes: puede ser de un error que ya se corrigió. Su respuesta sí, porque con n8n parado pudo haber quien recibió aquel error y nunca
    su corrección, que la duda reemplazó."""
    low, top, since = C.floor(says, known["decia"]), C.RANKS[known["decia"]], C._instant(known["enviado"])
    over = [s for s in about if s.ranks.get(dep, 0) > low and (s.at >= since or (says != C.UNKNOWN and s.ranks[dep] <= top))]
    return {**known, "dice": says, **_higher(known, over, dep),
            "enviado": min([known["enviado"], *(s.at.isoformat() for s in over)], key=C._instant),
            "importante": known["importante"] or any(s.urgent for s in over)}


def _higher(known: dict, over: list[C.Said], dep: str) -> dict:
    """El nivel más alto que dijimos desde el error, si pasa del que ya estaba en la corrección, y la primera edición que lo dijo."""
    top = max((s.ranks[dep] for s in over), default=0)
    if top <= C.RANKS[known["decia"]]:
        return {}
    return _first(next(s for s in over if s.ranks[dep] == top), top)


def _first(s: C.Said, rank: int) -> dict:
    return {"decia": COLORS[rank], "edicion": s.edition, "fecha": s.at.isoformat()}


def _said_again(doc: dict, key: str, dep: str, about: list[C.Said]) -> list[C.Said]:
    """Lo que se dijo de ese departamento después de publicar su última corrección, si es otro error: dice más de lo que ella dejó
    dicho, o la corrección ya se retiró porque el aviso terminó o cambió. Una duda que sigue publicada es la misma. Cuenta también la
    edición que abrió con la corrección: se escribió con la anterior a la vista. Lo que vale es la que salió: puede haber otra más
    nueva escrita, que todavía espera."""
    says, since = _published(doc, key, dep), _corrected_at(doc, key, dep)
    if not since or says == C.UNKNOWN:
        return []
    floor = C.RANKS.get(says, 0)
    return [s for s in about if s.at >= since and s.ranks.get(dep, 0) > floor]


def _same_doubt(doc: dict, key: str, dep: str, again: list[C.Said]) -> bool:
    """¿Lo que se dijo después de la duda sigue siendo lo dudado? Sí, si el aviso no bajó ahí en medio, aunque el sitio ya no lleve la
    duda: con n8n parado puede haber quien recibió el nivel y nunca la duda, y la corrección cuenta desde ese nivel."""
    since = _corrected_at(doc, key, dep)
    return not any(since < at < again[0].at for at in _drops(doc, key, dep) if again)


def _drops(doc: dict, key: str, dep: str) -> list[datetime]:
    """Las fechas de las ediciones en que ese aviso bajó ahí."""
    return [C._instant(r["at"]) for r in doc["recent"] if any(_fell(c, key, dep) for c in C.spread(r["changes"]))]


def _was_right(again: list[C.Said], dep: str, says: str) -> bool:
    """¿Lo que se dijo después de la duda era lo que decía el aviso? Entonces la orden contesta la duda: confirmar el amarillo de hoy dejaba
    sin respuesta a quien leyó «rojo, sin confirmar»."""
    return max((s.ranks[dep] for s in again), default=0) <= C.RANKS.get(says, 0)


def _fell(c: dict, key: str, dep: str) -> bool:
    """¿Es una baja de ese departamento, y ese aviso daba ahí lo que quedó o más? (``was``, solo en las bajas: {clave: [hoy, lo más alto]})
    Que ese día nadie pudiera volver a leerlo (``unreadKeys``) no es que bajó."""
    return c.get("dep") == dep and key not in c.get("unreadKeys", ()) and key in (c.get("was") or {}) and c["rank"] <= c["was"][key][1]


def _published(doc: dict, key: str, dep: str) -> str:
    """Qué dice que decía el aviso en ese departamento la corrección que el sitio lleva ahora; «» si no lleva ninguna."""
    return next((r["ref"].split(":")[2] for x in doc.get("corrections") or [] if x["key"] == key for r in x["rows"] if r["dep"] == dep), "")


def _corrected_at(doc: dict, key: str, dep: str) -> Optional[datetime]:
    """La fecha de la última edición que abrió con una corrección de ese aviso ahí, si está entre las guardadas."""
    lines = [(r["at"], c) for r in doc["recent"] for c in r["changes"] if c["rule"] == "correccion"]
    return max((C._instant(at) for at, c in lines if c.get("key") == key and dep in c["deps"]), default=None)


def _place(about: list[C.Said], dep: str, says: str) -> dict:
    top = _highest(about).get(dep, 0)
    if not top:
        raise SystemExit(f"Ese aviso no salió con un nivel en {dep} ({B.DEP_NAMES[dep]}). Lo que dijo: {_places(_highest(about))}.")
    over = [s for s in about if s.ranks.get(dep, 0) > C.floor(says, COLORS[top])]
    if not over:
        raise SystemExit(f"En {dep} ({B.DEP_NAMES[dep]}) dijimos {COLORS[top]}, menos que {says}. No es una corrección: al arreglar el dato, el "
                         "aviso sale solo, como subida.")
    return {**_first(next(s for s in over if s.ranks[dep] == top), top), "dice": says,
            "enviado": over[0].at.isoformat(), "importante": any(s.urgent for s in over)}


def _name(doc: dict, key: str, event: Optional[dict]) -> str:
    """«aviso N° 533 de lluvias intensas»: el número, si la clave lo trae, y el peligro, del aviso o de la frase que lo anunció."""
    number = re.fullmatch(r"senamhi-aviso-\d{4}-(\d+)", key)
    said = next((m[1] for s in C.announced(doc) if key in s.keys and s.change.get("key") for m in [re.search(r": (.+?) en ", s.change["text"])] if m), "")
    what = event["what"] if event else said
    if not what:
        raise SystemExit("Ese aviso ya no está en el sitio y su frase no dice el peligro: dé con --aviso cómo se llama («aviso de lluvias intensas»).")
    return f"aviso{f' N° {number[1]}' if number else ''} de {what}"


def _highest(about: list[C.Said]) -> dict[str, int]:
    """El nivel más alto que se dijo de cada departamento."""
    out: dict[str, int] = {}
    for d, r in (pair for s in about for pair in s.ranks.items()):
        out[d] = max(r, out.get(d, 0))
    return out


def _places(ranks: dict[str, int]) -> str:
    by: dict[int, list[str]] = {}
    for d, r in ranks.items():
        by.setdefault(r, []).append(d)
    return "; ".join(f"{COLORS.get(r, 'sin nivel')}: {' '.join(sorted(ds))}" for r, ds in sorted(by.items(), reverse=True)) or "ningún lugar"


def written(clave: str, path: Path) -> list[dict]:
    """Las correcciones ya escritas de ese aviso."""
    return [r for r in C.load(path)[0] if r["clave"] == clave]


def append(row: dict, path: Path) -> None:
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["correcciones"].append(row)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def other_keys(doc: dict, row: dict) -> list[str]:
    """Otras claves que dijeron ese nivel de esos departamentos: el INDECI y el SENAMHI a veces traen el mismo aviso por separado."""
    wrong = [p for p in C.places(row) if p.kind == "error"]
    return sorted({f"{k} (N° {s.edition})" for s in C.announced(doc) for k in s.keys
                   if k != row["clave"] and any(s.ranks.get(p.dep, 0) >= C.RANKS[p.said] for p in wrong)})


def preview(row: dict, doc: dict, earlier: list[dict], now: datetime) -> str:
    """El correo que saldría de la próxima edición, con las mismas reglas que la arman."""
    fixes = C.Fixes([*earlier, row], doc["events"], doc["segments"], now, doc, doc.get("unconfirmed") or [])
    ps = fixes.news(row)
    if not ps:
        return "Esos departamentos ya se corrigieron así, y esa corrección se retiró porque el aviso terminó o cambió: no saldría ningún correo."
    mail = C.publish(row, ps, {p.dep: (p.first, p.first) for p in ps}, doc["segments"], fixes.evs, fixes.lost)
    notes = [f"Para quienes recibieron el boletín desde el {B.when(min(p.first for p in ps).isoformat())} hasta que la corrección se publique, y siguen "
             "alguno de esos departamentos."]
    notes += [*_shown(row, ps, fixes), *_raised(ps, earlier), *_left_and_back(doc, row["clave"], ps, earlier)]
    others = other_keys(doc, row)
    if others:
        notes.append(f"OJO: otras claves dijeron ese nivel ahí: {', '.join(others)}. Si es el mismo aviso, haga una corrección para cada una.")
    return "\n\n".join([f"Asunto: {mail['subject']}", *[f"- {f['text']}" for f in mail["inForce"]], *[f"* {r['text']}" for r in mail["rows"]],
                        *mail["paragraphs"], mail["url"], *notes])


def _shown(row: dict, ps: list[C.Place], fixes: C.Fixes) -> list[str]:
    """Lo que el sitio todavía muestra de más, o de menos."""
    more = ["OJO: el sitio todavía muestra de más. La corrección no sale hasta que se arregle el dato."] if row in fixes.held else []
    ev = fixes.evs.get(row["clave"])
    less = [p.dep for p in ps if C.shows_less(p, ev)]
    gone = [] if ev else [p.dep for p in ps if p.says in C.RANKS]
    more += [f"OJO: el sitio ya no muestra ese aviso, y usted da un nivel en {_named(gone)}. Si todavía rige, arregle también eso."] if gone else []
    return more + ([f"OJO: el sitio muestra ese aviso con menos nivel que el que usted da en {_named(less)}. Si el aviso lo dice hoy, arregle "
                    "también eso."] if less else [])


def _raised(ps: list[C.Place], earlier: list[dict]) -> list[str]:
    """Un nivel más alto que el de la corrección anterior: ¿estaba mal, o el aviso subió de verdad y volvió a bajar?"""
    before = {p.dep: p.said for p in C.places(earlier[-1])} if earlier else {}
    up = [p for p in ps if p.kind == "error" and C.RANKS[p.said] > C.RANKS[before.get(p.dep, p.said)]]
    return [f"OJO: después de la corrección anterior dijimos {p.said} en {_named([p.dep])}, y el correo dirá que fue un error. Si el aviso "
            f"tuvo ese nivel y después bajó, repita la orden con --decia {p.dep}={before[p.dep]}." for p in up]


def _left_and_back(doc: dict, key: str, ps: list[C.Place], earlier: list[dict]) -> list[str]:
    """Un nivel en duda que ahora se da por error, de un aviso que después de la duda bajó ahí, o salió del sitio y volvió con menos: pudo
    ser cierto hasta entonces."""
    doubted = earlier[-1]["lugares"] if earlier else {}
    ps = [p for p in ps if p.kind == "error" and doubted.get(p.dep, {}).get("dice") == C.UNKNOWN]
    return [f"OJO: después de la duda, el aviso dio menos nivel en {_named([p.dep])}, y el correo dirá que el nivel {p.said} fue un error. Si era "
            f"cierto y bajó después, dé --dice {p.dep}={p.said}." for p in ps if _gave_less(doc, key, p)]


def _gave_less(doc: dict, key: str, p: C.Place) -> bool:
    since = _corrected_at(doc, key, p.dep)
    lower = [s.at for s in _about(doc, key) if 0 < s.ranks.get(p.dep, 0) < C.RANKS[p.said]]
    return bool(since) and any(at > since for at in [*_drops(doc, key, p.dep), *lower])


def _list(doc: dict) -> int:
    for s in C.announced(doc):
        print(f"N° {s.edition} ({B.when(s.at.isoformat())}) · {' y '.join(s.keys) or 'esa edición no guardaba qué aviso lo causó'} · "
              f"{_places(s.ranks)}{' · ya corregido' if s.change.get('corrected') and s.change['text'] == s.change['said']['text'] else ''}\n  {s.change['text']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("clave", nargs="?", help="la clave del aviso, de --listar")
    ap.add_argument("--listar", action="store_true", help="mostrar qué dijo cada edición")
    ap.add_argument("--boletin", default=LIVE, help="boletin.json publicado (dirección o archivo)")
    ap.add_argument("--dice", nargs="+", default=[], metavar="CÓDIGO=NIVEL", help=f"qué dice el aviso en cada departamento: {', '.join(C.SAYS)}")
    ap.add_argument("--decia", nargs="+", default=[], metavar="CÓDIGO=NIVEL", help="qué nivel de los que dijimos estuvo mal, si uno más alto fue cierto")
    ap.add_argument("--enlace", default="", help="la página de la institución donde se comprobó")
    ap.add_argument("--motivo", choices=[w for w in C.WHY if w], help="por qué nos equivocamos (lectura si no se da)")
    ap.add_argument("--institucion", default="", help="quién emitió el aviso, si el sitio ya no lo trae")
    ap.add_argument("--aviso", default="", help="cómo se llama («aviso de lluvias intensas»), si el sitio ya no lo trae")
    ap.add_argument("--escribir", action="store_true", help=f"agregarla a config/{C.PATH.name}")
    args = ap.parse_args(argv)
    if not (args.listar or (args.clave and args.dice)):
        ap.error("falta la clave del aviso con --dice (o --listar)")
    doc = read(args.boletin)
    if args.listar:
        return _list(doc)
    earlier = written(args.clave, C.PATH)
    now = datetime.now(timezone.utc)
    row = draft(doc, args, now, earlier)
    why = C.problems(row) or C.clashes(row, earlier)
    if why:
        print("La corrección no se puede publicar:\n- " + "\n- ".join(why))
        return 1
    print(preview(row, doc, earlier, now))
    if args.escribir:
        append(row, C.PATH)
        print(f"\nEscrita en config/{C.PATH.name}. Súbala en el mismo PR que arregla el dato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
