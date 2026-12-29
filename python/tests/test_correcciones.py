"""Corregir un aviso que el boletín ya mandó mal (enso/correcciones.py, tools/corregir_aviso.py)."""

from __future__ import annotations

import copy
import io
import json
from datetime import datetime, timedelta, timezone

import pytest

from enso import boletin as B
from enso import correcciones as C
from enso import observatory as O
from tools import corregir_aviso as T

NOW = datetime(2026, 11, 10, 15, 0, tzinfo=timezone.utc)
KEY, OTHER_KEY = "senamhi-aviso-2026-462", "senamhi-aviso-2026-470"


def zoned(ranks: dict[str, int], num=462, tomorrow=None, **extra):
    """Un aviso con un nivel en cada departamento, como los del SENAMHI con mapas. ``tomorrow``: los del día siguiente."""
    day = lambda a, b, by: {"from": a, "until": b, "levels": {str(r): [f"{d}0101" for d in by if by[d] == r] for r in set(by.values())}}  # noqa: E731
    zones = [day("2026-11-10T05:00:00Z", "2026-11-11T04:59:00Z" if tomorrow else "2026-11-14T04:59:00Z", ranks)]
    if tomorrow:
        zones.append(day("2026-11-11T05:00:00Z", "2026-11-14T04:59:00Z", tomorrow))
    return {**aviso(rank=max({**ranks, **(tomorrow or {})}.values()), deps=tuple(ranks), num=num, **extra), "detail": {"zones": zones}}


def aviso(rank=3, deps=("20", "24"), num=462, **extra):
    return {"id": f"a{num}", "institution": "SENAMHI", "kind": "pronostico", "title": f"SENAMHI: aviso N° {num}",
            "hazards": ["lluvias"], "date": "2026-11-10T10:00:00Z", "severity": {"rank": rank, "label": {3: "Rojo", 2: "Naranja", 1: "Amarillo"}[rank]},
            "valid": {"from": "2026-11-10T05:00:00Z", "until": "2026-11-14T04:59:00Z"},
            "aviso": {"num": num, "year": 2026, "cancelled": False},
            "geo": {"places": [{"code": d, "level": "departamento"} for d in deps]}, **extra}


def build(items, previous=None, corrections=(), hours=0, failed=()):
    group = {"id": "alertas", "items": items, "sources": [{"name": name, "ok": False} for name in failed]}
    return B.build({"groups": [group]}, {}, None, NOW + timedelta(hours=hours), previous, corrections=corrections)


def place(**k):
    return {"decia": "rojo", "dice": "amarillo", "edicion": 2, "fecha": "2026-11-10T16:00:00+00:00", "enviado": "2026-11-10T16:00:00+00:00", "importante": True, **k}


def row(**k):
    """La corrección del aviso de ``sent``: era amarillo en Piura y Tumbes."""
    return {"id": "2026-11-10-aviso-462", "clave": KEY, "aviso": "aviso N° 462 de lluvias intensas", "institucion": "SENAMHI", "motivo": "lectura",
            "enlace": "https://www.senamhi.gob.pe/", "revisado": "2026-11-10T18:00:00+00:00", "hasta": "2026-11-10T16:00:00+00:00", "parcial": False,
            "lugares": {"20": place(), "24": place()}, **k}


def table(**says):
    """``table(d20="amarillo", d24="sin-confirmar")``: los lugares de una corrección."""
    return {d[1:]: place(dice=word) for d, word in says.items()}


DOUBT = {"id": "2026-11-10-aviso-462-duda", "motivo": "", "lugares": table(d20=C.UNKNOWN, d24=C.UNKNOWN)}


@pytest.fixture()
def sent():
    """Dos ediciones publicadas: la 1 sin avisos y la 2 con el aviso rojo que estaba mal."""
    return build([aviso()], build([]), hours=1)


def texts(doc, edition=None):
    return [c["text"] for r in doc["recent"] if edition in (None, r["edition"]) for c in r["changes"]]


def found(text, *words):
    return [w for w in words if w in text]


def ids(doc):
    return [x["id"] for x in doc["corrections"]]


def deps(doc, n=0):
    return [r["dep"] for r in doc["corrections"][n]["rows"]]


def mail(doc, n=0):
    """(asunto, filas y párrafos, lo que rige ahí ahora)."""
    x = doc["corrections"][n]
    return x["subject"], " ".join([*(r["text"] for r in x["rows"]), *x["paragraphs"]]), [f["text"] for f in x["inForce"]]


# --- La edición que corrige ------------------------------------------------------------------------------------
def test_a_fixed_level_reads_as_our_error_and_not_as_a_drop(sent):
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    assert fixed["edition"] == 3
    (first, *rest) = fixed["changes"]
    assert first["tier"] == C.TIER and first["text"] == ("Corrección del aviso N° 462 de lluvias intensas del SENAMHI: en Piura y Tumbes dijimos nivel "
                                                         "rojo y el aviso decía amarillo. Fue un error nuestro.")
    assert not [c for c in rest if c["rule"] == "departamento-baja"], "«Piura baja de rojo a amarillo» suena a que el peligro pasó"
    without = build([aviso(rank=1)], sent, hours=3)
    assert "Piura baja de rojo a amarillo." in texts(without, 3), "sin la corrección eso es lo que se leía"


def test_only_the_drops_the_correction_explains_are_left_out(sent):
    before = build([aviso(), aviso(rank=2, deps=("15",), num=470)], sent, hours=2)
    after = build([aviso(rank=1)], before, [row()], hours=3)
    assert [c["dep"] for c in after["changes"] if c["rule"] == "departamento-baja"] == ["15"]


def test_the_saved_editions_stop_announcing_the_wrong_warning(sent):
    gone = build([], sent, [row(lugares=table(d20=C.NOTHING, d24=C.NOTHING))], hours=3)
    (c,) = [c for r in gone["recent"] if r["edition"] == 2 for c in r["changes"]]
    assert c["tier"] == C.TIER and c["corrected"] == row()["id"] and c["text"].startswith("Corregido después: decía «Nuevo aviso rojo")
    feed = B.atom_feed(gone, B.SITE)
    assert "Corregido después" in feed and "Corrección del aviso N° 462" in feed


def test_who_did_not_get_the_warning_yet_gets_the_right_one(sent):
    """Un resumen semanal que sale mañana anunciaba el rojo equivocado; ahora anuncia el aviso como es."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    (c,) = [c for r in fixed["recent"] if r["edition"] == 2 for c in r["changes"]]
    assert c["rank"] == 1 and c["tier"] == "resumen" and "aviso amarillo" in c["text"]


def test_the_changes_of_the_last_edition_are_the_corrected_ones(sent):
    """``changes`` (lo que muestra el sitio) y la primera de ``recent`` (lo que manda n8n) son la misma lista."""
    doc = build([aviso()], build([]), [row(**DOUBT)], hours=1)
    assert doc["changes"] == doc["recent"][0]["changes"] and any("Sin confirmar" in c["text"] for c in doc["changes"])


def marked(doc, edition=2):
    """Los cambios corregidos de una edición guardada."""
    return [c for r in doc["recent"] if r["edition"] == edition for c in r["changes"] if c.get("corrected")]


def test_a_department_that_went_up_only_because_of_it_is_corrected_too():
    up = build([aviso(rank=3)], build([aviso(rank=1)]), hours=1)
    rise = {"rule": "departamento-sube", "dep": "20", "deps": ["20"], "from": 1, "rank": 3, "tier": "inmediata", "text": "Piura sube de amarillo a rojo.", "events": [KEY]}
    up["recent"][0]["changes"] = [rise, {**rise, "events": ["otro-aviso"]}]
    fixed = build([aviso(rank=1)], up, [row()], hours=3)
    (c,) = marked(fixed)
    assert c["tier"] == C.TIER and c["text"].startswith("Corregido después") and c["said"]["events"] == [KEY]
    # Si Piura sigue en rojo por otro aviso, «sube a rojo» es cierto y se queda.
    kept = build([aviso(rank=1), aviso(deps=("20",), num=470)], up, [row()], hours=3)
    assert marked(kept) == []


def test_a_rise_by_a_danger_that_was_not_there_says_the_one_that_is():
    """«Piura sube a naranja: lluvias intensas» era falso, aunque ahora esté en naranja por huaicos."""
    other = aviso(rank=2, deps=("20",), num=470, hazards=["huaico"])
    up = build([zoned({"20": 2, "24": 3})], build([]), hours=1)
    assert [c["hazards"] for c in up["changes"] if c.get("dep") == "20"] == [["lluvias intensas"]]
    fixed = build([zoned({"24": 3}), other], up, [row(lugares={"20": place(decia="naranja", dice="ninguno")})], hours=3)
    assert [(c["text"], c["corrected"]) for c in marked(fixed) if c["rule"] == "departamento-sube"] == [
        ("Piura sube de sin avisos a naranja: huaicos y activación de quebradas.", row()["id"])]


def test_a_true_rise_under_a_level_read_too_high_is_told():
    """Piura estaba en amarillo; leímos rojo y el aviso decía naranja. La subida a rojo se borraba y la baja no salía, así que quien aún
    no había recibido nada tampoco se enteraba del naranja."""
    yellow = build([zoned({"20": 1, "24": 3})], build([]), hours=1)
    red = build([zoned({"20": 3, "24": 3})], yellow, hours=2)
    fix = row(hasta=red["editionAt"], lugares={"20": place(dice="naranja", edicion=3, fecha=red["editionAt"], enviado=red["editionAt"])})
    fixed = build([zoned({"20": 2, "24": 3})], red, [fix], hours=4)
    (rise,) = marked(fixed, 3)
    assert (rise["text"], rise["tier"], rise["from"], rise["rank"]) == ("Piura sube de amarillo a naranja: lluvias intensas.", "inmediata", 1, 2)
    assert drops(fixed, fixed["edition"]) == []
    # Si el aviso decía el mismo amarillo de antes, no subió.
    same = build([zoned({"20": 1, "24": 3})], red, [{**fix, "lugares": {"20": {**fix["lugares"]["20"], "dice": "amarillo"}}}], hours=4)
    assert [c["text"] for c in marked(same, 3)] == ["Corregido después: decía «Piura sube de amarillo a rojo: lluvias intensas»."]


def test_a_rise_of_another_warning_hidden_by_the_error_is_told_too():
    """Con Piura en un rojo mal leído, otro aviso la sube de amarillo a naranja: ninguna edición lo contó, porque seguía en rojo."""
    other = lambda r: zoned({"20": r, "15": 3}, num=470, hazards=["huaico"])  # noqa: E731
    yellow = build([other(1)], build([]), hours=1)
    red = build([zoned({"24": 3}), other(1)], yellow, hours=2)
    wrong = build([zoned({"20": 3, "24": 3}), other(1)], red, hours=3)
    hidden = build([zoned({"20": 3, "24": 3}), other(2)], wrong, hours=4)
    assert hidden["edition"] == wrong["edition"], "nada que contar: Piura seguía en rojo"
    fix = row(hasta=wrong["editionAt"], lugares={"20": place(dice=C.NOTHING, edicion=wrong["edition"], fecha=wrong["editionAt"], enviado=wrong["editionAt"])})
    fixed = build([zoned({"24": 3}), other(2)], hidden, [fix], hours=5)
    assert "Piura sube de amarillo a naranja: huaicos y activación de quebradas." in texts(fixed, wrong["edition"])


def test_a_drop_to_a_level_that_was_wrong_says_the_level_there_is_now():
    """Termina el rojo del aviso 470 y Piura queda en un naranja mal leído. El resumen pendiente decía «baja de rojo a naranja» con
    Piura ya sin avisos."""
    red = build([aviso(deps=("20",), num=470)], build([]), hours=1)
    wrong = build([aviso(rank=2, deps=("20",))], red, hours=2)
    assert "Piura baja de rojo a naranja." in texts(wrong, 3)
    fix = row(lugares={"20": place(decia="naranja", dice=C.NOTHING, edicion=3, fecha=wrong["editionAt"], enviado=wrong["editionAt"])}, hasta=wrong["editionAt"])
    (drop,) = [c for c in marked(build([], wrong, [fix], hours=4), 3) if c["rule"] == "departamento-baja"]
    assert (drop["text"], drop["tier"], drop["rank"]) == ("Piura baja de rojo a sin avisos.", "resumen", -1)
    # Si otro aviso la vuelve a poner en rojo, no hay baja que contar.
    again = build([aviso(deps=("20",), num=471, hazards=["huaico"])], wrong, [fix], hours=4)
    assert "Corregido después: decía «Piura baja de rojo a naranja»." in texts(again, 3)
    # Y si ese otro da el mismo naranja por el mismo peligro, la baja es cierta y nadie la corrige.
    kept = build([aviso(rank=2, deps=("20",), num=471)], wrong, [fix], hours=4)
    assert "Piura baja de rojo a naranja." in texts(kept, 3) and "departamento-baja" not in {c["rule"] for c in marked(kept, 3)}


def test_editions_after_the_correction_keep_their_changes(sent):
    """La misma clave puede volver a subir de verdad: esa edición es posterior y no se toca."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    again = build([aviso(rank=3)], fixed, [row()], hours=20)
    # Con el nivel otra vez en rojo, la corrección ya publicada no se repite ni borra la subida.
    assert "aviso-sube" in {c["rule"] for c in again["changes"]}
    later = build([aviso(rank=1)], again, [row()], hours=30)
    assert "aviso-sube" in {c["rule"] for r in later["recent"] if r["edition"] == again["edition"] for c in r["changes"]}


def test_what_the_warning_says_after_the_correction_is_not_marked():
    """Corregido solo Áncash, el mismo aviso sube de verdad a rojo en Piura y a naranja en Áncash: esa edición es posterior al error."""
    first = build([zoned({"20": 2, "02": 2})], build([]), hours=1)
    ancash = [row(lugares={"02": place(decia="naranja")}, parcial=True)]
    fixed = build([zoned({"20": 2, "02": 1})], first, ancash, hours=3)
    up = build([zoned({"20": 3, "02": 1})], fixed, ancash, hours=6)
    over = build([], up, ancash, hours=9)
    assert ids(over) == [row()["id"]]
    (c,) = [c for r in over["recent"] if r["edition"] == up["edition"] for c in r["changes"]]
    assert c["rule"] == "aviso-sube" and "corrected" not in c


def test_a_true_rise_after_the_correction_stays_as_it_was_when_the_warning_ends(sent):
    """Corregido el rojo, el aviso sube de verdad a naranja y después termina: «sube a naranja» no fue un error."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    up = build([aviso(rank=2)], fixed, [row()], hours=6)
    over = build([], up, [row()], hours=9)
    assert ids(over) == [row()["id"]] and texts(up, up["edition"]) == texts(over, up["edition"]) and marked(over, up["edition"]) == []


def test_a_change_that_did_not_name_the_wrong_place_is_not_corrected():
    """El aviso salió solo en Piura, y bien. La edición siguiente le agregó Tumbes por error."""
    first = build([aviso(rank=2, deps=("20",))], build([]), hours=1)
    wrong = build([zoned({"20": 2, "24": 3})], first, hours=2)
    fix = row(lugares={"24": place(dice=C.NOTHING, edicion=3, fecha=wrong["editionAt"], enviado=wrong["editionAt"])}, hasta=wrong["editionAt"])
    fixed = build([aviso(rank=2, deps=("20",))], wrong, [fix], hours=3)
    assert marked(fixed, 2) == [] and marked(fixed, 3) != []


def test_a_corrected_sentence_that_was_wrong_too_is_corrected_again(sent):
    """La frase nueva de la edición 2 salió con la 3, y también exageraba en Áncash, que la primera no nombraba."""
    fixed = build([zoned({"20": 1, "24": 1, "02": 3})], sent, [row()], hours=3)
    assert "Áncash" in texts(fixed, 2)[0]
    at = fixed["editionAt"]
    both = row(id="2026-11-10-aviso-462-2", hasta=at, lugares={**row()["lugares"], "02": place(dice=C.NOTHING, edicion=3, fecha=at, enviado=at)})
    over = build([], fixed, [row(), both], hours=5)
    assert texts(over, 2)[0].startswith("Corregido después") and marked(over)[0]["corrected"] == both["id"]


def test_a_correction_does_not_wait_for_a_warning_that_was_cancelled(sent):
    """El aviso cancelado sigue en la lista del sitio, con el nivel que tenía, y ya no anuncia nada."""
    gone = aviso()
    gone["aviso"]["cancelled"] = True
    doc = build([gone], sent, [row()], hours=3)
    assert [e["phase"] for e in doc["events"]] == ["cancelado"] and doc["correctionsHeld"] == [] and ids(doc) == [row()["id"]]


def test_the_correction_opens_one_edition_only(sent):
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    same = build([aviso(rank=1)], fixed, [row()], hours=9)
    assert same["edition"] == fixed["edition"] and same["corrections"] == fixed["corrections"]


def test_the_last_wrong_edition_is_remembered(sent):
    """Quien se suscribió entre la edición 2 y la 3 también recibió el error; quien llegó con la 4, no."""
    more = build([aviso(), aviso(rank=1, deps=("15",), num=470)], sent, hours=2)
    fixed = build([aviso(rank=1)], more, [row()], hours=3)
    window = [sent["editionAt"], more["editionAt"]]
    assert [r["sent"] for r in fixed["corrections"][0]["rows"]] == [window, window]
    later = build([aviso(rank=1), aviso(rank=2, deps=("08",), num=480)], fixed, [row()], hours=9)
    assert later["edition"] == 5 and later["corrections"][0]["rows"][0]["sent"] == window


def test_it_waits_until_the_site_stops_saying_more_than_the_warning(sent):
    held = build([aviso()], sent, [row()], hours=3)
    assert held["corrections"] == [] and held["correctionsHeld"] == [row()["id"]] and held["edition"] == 2
    # Arreglado a medias también espera: el correo diría amarillo y el sitio, naranja.
    assert build([aviso(rank=2)], sent, [row()], hours=3)["correctionsHeld"]
    # Basta un departamento de los corregidos.
    assert build([aviso(deps=("24",))], sent, [row()], hours=3)["correctionsHeld"]
    # Que siga rojo en otro departamento no la detiene.
    assert not build([aviso(deps=("02",))], sent, [row()], hours=3)["correctionsHeld"]


def test_two_warnings_in_the_same_places_have_two_corrections(sent):
    """Una más nueva reemplaza a la del mismo aviso, no a la de otro."""
    both = build([aviso(), aviso(num=470)], sent, hours=2)
    rows = [row(), row(id="otra-corr", clave="senamhi-aviso-2026-470", aviso="aviso N° 470 de lluvias intensas")]
    assert ids(build([], both, rows, hours=3)) == [row()["id"], "otra-corr"]


def test_a_correction_of_a_withdrawn_edition_reaches_the_last_one(sent):
    """El sitio volvió a la edición 1; las equivocadas eran la 2 y la 3, y ``hasta`` recuerda la 3."""
    site = build([])
    fixed = build([aviso(rank=1)], site, [row(hasta="2026-11-10T17:00:00+00:00")], hours=5)
    assert fixed["corrections"][0]["rows"][0]["sent"] == ["2026-11-10T16:00:00+00:00", "2026-11-10T17:00:00+00:00"]
    assert not [c for r in fixed["recent"] for c in r["changes"] if c.get("corrected")], "ninguna edición publicada tenía el error"


def test_a_correction_is_published_for_two_weeks(sent):
    assert build([aviso(rank=1)], sent, [row()], hours=14 * 24)["corrections"]
    assert not build([aviso(rank=1)], sent, [row()], hours=15 * 24)["corrections"]


@pytest.mark.parametrize("previous", [
    {"corrections": "x"}, {"corrections": [None, 3, {"id": 4}, {"id": "a", "key": "b", "rows": 3}]},
    {"corrections": [{"id": row()["id"], "key": KEY, "rows": [None, {"dep": "20"}, {"dep": "20", "ref": "x", "sent": ["2", None]}, {"dep": "20", "ref": "x", "sent": []}]}]},
    {"corrections": [], "editionAt": None}, {"state": {"deps": {"20": 3}, "corrections": 5}}])
def test_a_broken_previous_bulletin_does_not_stop_the_new_one(sent, previous):
    doc = build([aviso(rank=1)], {**sent, **previous}, [row()], hours=3)
    assert deps(doc) == ["20", "24"] and doc["corrections"][0]["rows"][0]["sent"][0] == place()["enviado"]


# --- Lo que lee la persona -------------------------------------------------------------------------------------
def test_the_mail_starts_from_what_is_in_force_and_never_says_it_is_safe(sent):
    doc = build([aviso(rank=1), aviso(rank=2, deps=("24",), num=470)], sent, [row()], hours=3)
    subject, said, now = mail(doc)
    assert subject == "[Corrección] Aviso N° 462 de lluvias intensas del SENAMHI: nos equivocamos en el nivel de Piura y Tumbes"
    assert [n.split(":")[0] for n in now] == ["Tumbes, naranja", "Piura, amarillo"], "lo más alto primero"
    assert "Piura: en el Boletín N° 2, del mar 10 nov, dijimos nivel rojo y el aviso decía amarillo." in said
    assert "Leímos mal el aviso. Fue un error nuestro, no del SENAMHI. Disculpe." in said
    assert "no quiere decir que no haya peligro" in said and "siga esa indicación" in said and "el mar 10 nov, 13:00; desde entonces puede haber cambiado" in said


def test_a_red_that_holds_by_another_warning_is_not_called_our_error():
    """Dos avisos rojos en Piura, uno mal leído: el correo decía «Piura: el nivel rojo fue un error nuestro» con Piura en rojo."""
    other = aviso(deps=("20",), num=470)
    fixed = build([aviso(rank=1), other], build([aviso(), other], build([]), hours=1), [row()], hours=3)
    subject, _, now = mail(fixed)
    assert "Aviso N° 462" in subject and "Corrección del aviso N° 462" in fixed["changes"][0]["text"]
    assert now[0].startswith("Piura, rojo") and now[0].endswith("El nivel rojo sigue por otro aviso, no por el que corregimos.")
    assert "otro aviso" not in now[1], "en Tumbes no queda otro rojo"


def test_a_correction_of_some_places_does_not_call_the_whole_warning_wrong():
    """El aviso N° 533 era rojo en cinco departamentos y naranja en Áncash. Corregir solo Áncash decía «Nuevo aviso rojo… Eso
    estaba equivocado», también a quien seguía Piura, que seguía en rojo."""
    first = build([zoned({"06": 3, "20": 3, "02": 2})], build([]), hours=1)
    fixed = build([zoned({"06": 3, "20": 3, "02": 1})], first, [row(lugares={"02": place(decia="naranja")}, parcial=True)], hours=3)
    subject, said, now = mail(fixed)
    assert subject.endswith("nos equivocamos en el nivel de Áncash") and "Piura" not in said
    assert "En los demás departamentos de ese aviso no encontramos error." in said
    assert now == ["Áncash, amarillo: lluvias intensas (SENAMHI). Ahora, hasta vie 13 nov, 23:59."]
    assert "En los demás departamentos" not in mail(build([aviso(rank=1)], build([aviso()], build([]), hours=1), [row()], hours=3))[1]


def test_every_corrected_department_is_named():
    five = {"06": place(), "13": place(), "14": place(), "20": place(), "24": place(dice=C.NOTHING)}
    fixed = build([], build([aviso(deps=tuple(five))], build([]), hours=1), [row(lugares=five)], hours=3)
    subject, said, _ = mail(fixed)
    assert "Cajamarca y 4 departamentos más" in subject and [d in said for d in ("Cajamarca", "La Libertad", "Lambayeque", "Piura", "Tumbes")] == [True] * 5
    assert ("en Cajamarca, La Libertad, Lambayeque y Piura dijimos nivel rojo y el aviso decía amarillo; en Tumbes dijimos nivel rojo y el aviso no daba "
            "ningún nivel ahí.") in fixed["changes"][0]["text"]


def test_a_higher_level_that_starts_tomorrow_is_in_the_mail():
    first = build([aviso()], build([]), hours=1)
    fixed = build([zoned({"20": 1, "24": 1}, tomorrow={"20": 2, "24": 1})], first, [row(lugares=table(d20="naranja", d24="amarillo"))], hours=3)
    assert mail(fixed)[2][0] == ("Piura, amarillo, luego naranja: lluvias intensas (SENAMHI). Ahora, hasta mar 10 nov, 23:59; llega a naranja desde mié 11 "
                                 "nov, 00:00.")


def lost(item, read="2026-11-10T17:00:00Z"):
    """El mismo aviso, el día que nadie pudo volver a leer su lista (``rios``), que se leyó por última vez a las ``read``."""
    return {**item, "unread": True, "readAt": read, "valid": {"from": "2026-11-09T05:00:00Z", "until": "2026-11-10T06:00:00Z"}}


def test_a_drop_nobody_could_confirm_still_says_so_after_a_correction():
    """Piura en naranja por el río (470) y en rojo por un error (462). El día que se corrige el error, el río no se pudo leer: «baja de
    naranja a sin avisos» diría que terminó."""
    river = aviso(rank=2, deps=("20",), num=470)
    first = build([aviso(deps=("20",)), river], build([]), hours=1)
    plain = build([lost(river)], first, hours=3)
    assert texts(plain, 3) == ["Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja."]
    fixed = build([lost(river)], first, [row(lugares=table(d20="ninguno"))], hours=3)
    assert texts(fixed, 3)[1:] == ["Piura: estaba en naranja y no se pudo confirmar si el aviso sigue."]
    # También si la corrección sale una edición después.
    assert texts(build([lost(river)], plain, [row(lugares=table(d20="ninguno"))], hours=5), 3) == ["Piura: estaba en naranja y no se pudo confirmar si el aviso sigue."]


def test_a_river_nobody_could_read_under_another_red_is_told_when_that_one_ends():
    """El río rojo se dejó de leer con otro aviso rojo en Piura: ninguna edición cambió. Al cancelarse el otro, el correo decía «Piura baja a
    sin avisos»."""
    river, other = aviso(deps=("20",), num=470), aviso(deps=("20",))
    both = build([other, river], build([]), hours=1)
    quiet = build([other, lost(river)], both, hours=2)
    assert quiet["edition"] == both["edition"]
    done = build([closed(other, "cancelled"), lost(river)], quiet, hours=3)
    assert texts(done, 3) == ["Cancelado: SENAMHI: aviso N° 462 (SENAMHI).", "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue."]
    # Uno que ya se había dicho no se repite, y uno que se deja de leer ese día se dice aunque allí diera menos que en otra parte.
    low = build([lost(river)], build([aviso(rank=1, deps=("20",)), lost(river)], build([lost(river)], build([]), hours=1), hours=2), hours=3)
    assert texts(low, 3) == ["Piura baja de amarillo a sin avisos."]
    part = zoned({"20": 1, "24": 3}, num=470)
    gone = texts(build([lost(part)], build([part], build([]), hours=1), hours=3), 3)
    assert gone == [f"{name}: estaba en {level} y no se pudo confirmar si el aviso sigue." for name, level in (("Piura", "amarillo"), ("Tumbes", "rojo"))]


def test_a_level_read_too_high_beside_a_river_nobody_could_read_is_corrected():
    """El río rojo no se pudo leer, y lo que sí se leyó dio naranja por error."""
    river = aviso(deps=("20",), num=470)
    wrong = build([lost(river), aviso(rank=2, deps=("20",))], build([river]), hours=1)
    fix = row(lugares={"20": place(decia="naranja")})
    said = "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, "
    assert f"{said}naranja." in texts(wrong)
    after = lambda doc: texts(build([lost(river), aviso(rank=1, deps=("20",))], doc, [fix], hours=3), 2)  # noqa: E731
    assert f"{said}amarillo." in after(wrong)
    fixed = build([lost(river), aviso(rank=1, deps=("20",))], wrong, [fix], hours=3)
    assert [c.get("unreadKeys") for c in fixed["recent"][1]["changes"] if c.get("dep") == "20"] == [{OTHER_KEY: 3}], "sigue sin saberse si bajó"
    # Las ediciones de antes del 28 de diciembre de 2026 guardaban solo que hubo uno sin leer.
    old = copy.deepcopy(wrong)
    (drop,) = [c for c in old["recent"][0]["changes"] if "unread" in c]
    drop["unread"] = True
    assert f"{said}amarillo." in after(old)


def test_the_correction_says_that_another_warning_there_could_not_be_confirmed(sent, tmp_path, listed, capsys):
    """El rojo del 462 fue un error, y el del río nadie lo pudo volver a leer: «El boletín no tiene ahora otro aviso oficial para esos
    lugares» tranquilizaba de más."""
    river = aviso(deps=("20",), num=470)
    first = build([aviso(), river], build([]), hours=1)
    fixes = [row(lugares=table(d20="ninguno", d24="amarillo"))]
    now = mail(build([aviso(rank=1, deps=("24",)), lost(river)], first, fixes, hours=3))[2]
    assert now == ["Tumbes, amarillo: lluvias intensas (SENAMHI). Ahora, hasta vie 13 nov, 23:59.", "Piura: había otro aviso rojo, distinto del aviso de esta corrección, y no se pudo confirmar si sigue."]
    now = mail(build([aviso(rank=1), lost(river)], first, [row()], hours=3))[2]
    assert [n.endswith(" Además había otro aviso rojo, distinto del aviso de esta corrección, y no se pudo confirmar si sigue.") for n in now] == [True, False]
    # El propio aviso que se corrige no cuenta, ni uno que no es más alto que lo que rige.
    assert "no se pudo confirmar" not in " ".join(mail(build([lost(aviso())], first, fixes, hours=3))[2])
    assert "Además" not in " ".join(mail(build([zoned({"20": 1, "24": 3}), aviso(num=480), lost(river)], first, [row(**HALF)], hours=3))[2])
    # La orden muestra lo mismo.
    assert run(build([aviso(rank=1), lost(river)], first, hours=3), tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 0
    assert "Además había otro aviso rojo, distinto del aviso de esta corrección, y no se pudo confirmar si sigue." in capsys.readouterr().out


def test_a_red_that_starts_tomorrow_does_not_hide_the_one_nobody_could_confirm_today():
    """Un rojo que recién empieza mañana no dice nada del de hoy."""
    river = aviso(deps=("20",), num=470)
    first, fixes = build([aviso(), river], build([]), hours=1), [row(lugares=table(d20="ninguno", d24="amarillo"))]
    ahead = zoned({"24": 1}, num=480, tomorrow={"20": 3, "24": 1})
    ahead["geo"]["places"].append({"code": "20", "level": "departamento"})
    doc = build([aviso(rank=1, deps=("24",)), ahead, lost(river)], first, fixes, hours=3)
    assert [n for n in mail(doc)[2] if n.startswith("Piura, rojo")][0].endswith(" Además había otro aviso rojo, distinto del aviso de esta corrección, y no se pudo confirmar si sigue.")
    assert doc["counts"]["sinConfirmar"] == 1


def test_a_corrected_warning_that_nobody_can_read_keeps_the_level_we_checked():
    """El río 470 salió en rojo por error y su lista dejó de leerse: la copia guardada sigue en rojo. Al cancelarse otro aviso, el correo decía
    «Piura: estaba en rojo y no se pudo confirmar si el aviso sigue», después de haber dicho que ese rojo fue un error."""
    river, other = aviso(deps=("20",), num=470), aviso(deps=("20",))
    first = build([other, river], build([]), hours=1)

    def ended(says):
        rows = [row(clave=OTHER_KEY, lugares={"20": place(dice=says)})]
        return build([closed(other, "cancelled"), lost(river)], build([other, lost(river)], first, rows, hours=3), rows, hours=5)

    doc = ended("amarillo")
    assert doc["unconfirmed"] == [{"key": OTHER_KEY, "rank": 1, "deps": ["20"], "readAt": "2026-11-10T17:00:00Z"}]
    assert texts(doc, 4) == ["Cancelado: SENAMHI: aviso N° 462 (SENAMHI).", "Piura estaba en rojo, y no se pudo confirmar si sigue su aviso amarillo."]
    none = ended(C.NOTHING)
    assert none["unconfirmed"] == [] and texts(none, 4) == ["Cancelado: SENAMHI: aviso N° 462 (SENAMHI) (Piura baja a sin avisos)."]
    (drop,) = [d for c in none["changes"] for d in c.get("falls", [])]
    assert drop["unreadKeys"] == {OTHER_KEY: 3}, "ese día tampoco se pudo leer"


def test_only_a_copy_with_the_error_takes_the_level_we_checked():
    """Un nivel que se confirmó o que sigue en duda no cambia, ni una copia con otro nivel que el error: si da menos ya trae el bueno, y si da
    más es un nivel que fue cierto (``--decia``)."""
    river, other = aviso(deps=("20",), num=470), aviso(deps=("20",))
    first = build([other, river], build([]), hours=1)

    def shown(says, copy, **k):
        return build([other, lost(copy)], first, [row(clave=OTHER_KEY, lugares={"20": place(dice=says, **k)})], hours=3)["unconfirmed"]

    assert shown("amarillo", river, decia="naranja")[0]["rank"] == 3
    assert [shown(says, river)[0]["rank"] for says in ("amarillo", "rojo", C.UNKNOWN)] == [1, 3, 3]
    assert shown("amarillo", aviso(rank=2, deps=("20",), num=470))[0]["rank"] == 2
    assert shown("amarillo", {**river, "severity": {"rank": 0, "label": "Sin nivel"}})[0]["rank"] == 0


def test_a_true_red_above_the_error_is_still_told_as_red():
    """El río se leyó mal en naranja, después subió a rojo de verdad y su lista dejó de leerse. Al corregir solo el naranja (``--decia``), el correo
    decía «Piura: estaba en amarillo y no se pudo confirmar»."""
    river = aviso(deps=("20",), num=470)
    orange = build([aviso(rank=2, deps=("20",), num=470)], build([]), hours=1)
    red = build([river], orange, hours=2)
    unread = build([lost(river, "2026-11-10T17:00:00Z")], red, hours=3)
    said = "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue."
    assert said in texts(unread, unread["edition"])
    fix = row(clave=OTHER_KEY, hasta=unread["editionAt"], lugares={"20": place(decia="naranja", dice="amarillo", edicion=orange["edition"],
                                                    fecha=orange["editionAt"], enviado=orange["editionAt"])})
    fixed = build([lost(river, "2026-11-10T17:00:00Z")], unread, [fix], hours=5)
    assert fixed["corrections"] and said in texts(fixed, unread["edition"])


def test_a_true_red_after_the_error_still_goes_down():
    """El aviso se leyó mal en naranja y después subió a rojo de verdad. Al corregir solo el naranja (``--decia``), «Piura baja de rojo a amarillo»
    desaparecía, y quien recibió el rojo no se enteraba."""
    orange = build([aviso(rank=2, deps=("20",))], build([]), hours=1)
    red = build([aviso(deps=("20",))], orange, hours=2)
    at = orange["editionAt"]
    fix = row(hasta=red["editionAt"], lugares={"20": place(decia="naranja", edicion=orange["edition"], fecha=at, enviado=at)})
    down = build([aviso(rank=1, deps=("20",))], red, [fix], hours=4)
    assert ids(down) == [fix["id"]] and drops(down, down["edition"]) == ["Piura baja de rojo a amarillo."]


def test_a_drop_corrected_by_another_warning_remembers_what_was_told():
    """La baja del 462 (naranja mal leído, después rojo cierto) llegó a naranja por un 470 mal leído. Al corregir primero el 470 y después el 462, sigue
    siendo una baja desde el rojo."""
    one, other = (lambda rank: aviso(rank=rank, deps=("20",))), aviso(rank=2, deps=("20",), **HUAICO)
    orange = build([one(2)], build([]), hours=1)
    red = build([one(3)], orange, hours=2)
    down = build([one(1), other], red, hours=3)
    assert drops(down, down["edition"]) == ["Piura baja de rojo a naranja."]
    at = down["editionAt"]
    first = row(id="2026-11-10-aviso-470", clave=OTHER_KEY, hasta=at, lugares={"20": place(decia="naranja", dice="ninguno", edicion=down["edition"], fecha=at, enviado=at)})
    fixed = build([one(1)], down, [first], hours=5)
    assert drops(fixed, down["edition"]) == ["Piura baja de rojo a amarillo."]
    at = orange["editionAt"]
    second = row(hasta=red["editionAt"], lugares={"20": place(decia="naranja", edicion=orange["edition"], fecha=at, enviado=at)})
    both = build([one(1)], fixed, [first, second], hours=6)
    assert drops(both, down["edition"]) == ["Piura baja de rojo a amarillo."]


def test_a_drop_from_before_we_kept_what_was_told_stays_as_it_was():
    """Las bajas de las ediciones ya publicadas no traen ``toldRanks``: no se sabe si alguna frase dijo ese rojo, y no se da por cierto."""
    old = {"from": 3, "was": {KEY: [3, 3]}}
    assert C._level_before(old, {KEY: (2, 1)}) == 1
    assert C._level_before({**old, "toldRanks": {KEY: 3}}, {KEY: (2, 1)}) == 3


def test_a_red_no_sentence_gave_does_not_make_the_drop_true():
    """El 462 se leyó mal en naranja y después en rojo, pero ninguna frase dio ese rojo en Piura: ya lo tenía por otro aviso. La corrección nombra el
    naranja, que es lo que dijimos, y ese rojo era del mismo error: Piura no bajó desde ahí por él."""
    other = aviso(deps=("20",), **HUAICO)
    orange = build([aviso(rank=2, deps=("20",)), other], build([other], build([])), hours=1)
    red = build([zoned({"20": 3, "24": 3}), other], orange, hours=2)
    red["recent"][0]["changes"] = [c for c in red["recent"][0]["changes"] if "20" not in (c.get("deps") or [])]
    at = orange["editionAt"]
    fix = row(hasta=red["editionAt"], lugares={"20": place(decia="naranja", dice="ninguno", edicion=orange["edition"], fecha=at, enviado=at)})
    alone = {**red, "events": [e for e in red["events"] if e["key"] == KEY]}
    down = build([], alone, [fix], hours=4)
    assert ids(down) == [fix["id"]] and drops(down, down["edition"]) == ["Tumbes baja de rojo a sin avisos."]


def test_only_the_reading_of_that_same_warning_makes_its_level_true():
    """Que otro río se haya leído después de la comprobación no hace cierto el error de este; ni una lectura nueva de este, lo que dijo una baja
    de antes, cuando todavía se leía."""
    river, other = aviso(deps=("20",), num=470), aviso(rank=1, deps=("20",), num=480)
    both = build([river, other], build([]), hours=1)
    unread = [lost(river, "2026-11-10T17:00:00Z"), lost(other, "2026-11-10T19:00:00Z")]
    doc = build(unread, build(unread, both, hours=5), [row(clave=OTHER_KEY, lugares=table(d20="ninguno"))], hours=6)
    assert texts(doc, 3) == ["Piura: estaba en amarillo y no se pudo confirmar si el aviso sigue."]

    down = build([aviso(rank=1, deps=("20",), num=470)], build([river], build([]), hours=1), hours=2)
    assert texts(down, 3) == ["Piura baja de rojo a amarillo."]
    again = build([river], down, hours=6)
    doc = build([lost(river, "2026-11-10T21:00:00Z")], again, [row(clave=OTHER_KEY, lugares=table(d20="amarillo"))], hours=30)
    assert doc["corrections"] and [a["rank"] for a in doc["unconfirmed"]] == [3]
    assert "Piura baja de rojo a amarillo." not in texts(doc, 3)


def _unread_red_in_piura(doc) -> bool:
    """La edición lo cuenta en rojo sin confirmar, y dice dónde."""
    return [a["rank"] for a in doc["unconfirmed"]] == [3] and "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue." in texts(doc, doc["edition"])


def test_a_level_we_had_only_announced_does_not_stand_as_true():
    """Piura en amarillo por error, con un naranja anunciado para mañana, que también era del error. La corrección habla del amarillo, que es lo que
    dijimos: el naranja de esa copia no es un nivel que hubiera, y «Piura baja de amarillo a sin avisos» no fue cierto."""
    wrong = zoned({"20": 1}, tomorrow={"20": 2})
    first = build([zoned({"20": 1})], build([]), hours=1)
    gone = build([], build([wrong], first, hours=2), hours=3)
    fix = row(hasta=gone["editionAt"], lugares={"20": place(decia="amarillo", dice="ninguno", fecha=first["editionAt"], enviado=first["editionAt"], importante=False)})
    doc = build([], gone, [fix], hours=5)
    assert gone["changes"] and doc["corrections"]
    assert not [t for t in texts(doc, gone["edition"]) if t.startswith("Piura baja")]


def test_a_red_read_after_we_checked_is_not_taken_for_our_error():
    """La corrección del río (470) esperaba porque el sitio lo seguía leyendo en rojo, y después su lista dejó de leerse. Ese rojo es de después de
    la comprobación y puede ser cierto: el Boletín decía «sin avisos rojos» y no contaba ninguno sin confirmar."""
    river, fixes = aviso(deps=("20",), num=470), [row(clave=OTHER_KEY, lugares=table(d20="ninguno"))]
    held = build([river], build([river], build([]), hours=1), fixes, hours=6)
    assert held["correctionsHeld"] and not held["corrections"]
    after = lambda read: build([lost(river, read)], held, fixes, hours=30)  # noqa: E731
    for read in ("2026-11-10T21:00:00Z", None):
        doc = after(read)
        assert doc["corrections"] and "1 sin confirmar" in doc["email"]["subject"], read
        assert _unread_red_in_piura(doc), read
    # Leído a la misma hora de la comprobación, o antes, es la copia con el error.
    assert [after(read)["unconfirmed"] for read in ("2026-11-10T18:00:00Z", "2026-11-10T17:59:00Z")] == [[], []]


def test_a_river_hidden_by_our_error_is_still_told_when_that_is_corrected():
    """El río rojo se dejó de leer con otro aviso mal leído en rojo ahí, y ese terminó. Al corregirlo, la baja desaparecía de las ediciones: quien
    recibe el resumen semanal no leía en ninguna parte que falta confirmar el rojo de Piura."""
    river, wrong = aviso(deps=("20",), num=470), aviso(deps=("20",))
    hidden = build([wrong, lost(river)], build([wrong, river], build([]), hours=1), hours=2)
    ended = build([lost(river)], hidden, hours=3)
    said = "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue."
    assert texts(ended, 3) == [said]
    fixed = build([lost(river)], ended, [row(lugares=table(d20="amarillo"))], hours=5)
    assert texts(fixed, 3) == [said]
    # Con el río ya dicho, el amarillo mal leído de otro aviso no fue una baja, ni vuelve a decir lo del río.
    low = aviso(rank=1, deps=("20",))
    later = build([lost(river)], build([low, lost(river)], build([lost(river)], build([river], build([]), hours=1), hours=2), hours=3), hours=4)
    assert texts(later, later["edition"]) == ["Piura baja de amarillo a sin avisos."]
    fixed = build([lost(river)], later, [row(lugares={"20": place(decia="amarillo", dice="ninguno", edicion=3, fecha="2026-11-10T18:00:00+00:00", enviado="2026-11-10T18:00:00+00:00")})], hours=6)
    assert [t[:17] for t in texts(fixed, later["edition"])] == ["Corregido después"]
    # Si el error era el del propio río, no queda nada que decir: Piura no estuvo en rojo.
    ours = build([lost(river)], ended, [row(lugares=table(d20="amarillo")), row(clave=OTHER_KEY, id="b", lugares=table(d20="ninguno"))], hours=5)
    assert texts(ours, 3) == ["Piura baja de amarillo a sin avisos."]


@pytest.mark.parametrize("says, told", [
    ("ninguno", "Piura: amarillo; llega a rojo desde mié 11 nov, 00:00."),
    ("naranja", "Piura: estaba en naranja y no se pudo confirmar si el aviso sigue. Con lo que sí se leyó, amarillo. En los próximos días, rojo.")])
def test_a_drop_with_a_red_ahead_says_only_what_is_still_unconfirmed(says, told):
    """El río rojo se dejó de leer el día que terminó un naranja, con amarillo hoy y rojo mañana por otro aviso. Ese rojo del río fue un error
    nuestro."""
    river, ends, ahead = aviso(deps=("20",), num=470), aviso(rank=2, deps=("20",)), zoned({"20": 1}, num=480, tomorrow={"20": 3})
    items = [closed(ends, "cancelled"), ahead, lost(river)]
    dropped = build(items, build([ends, ahead, river], build([]), hours=1), hours=3)
    assert texts(dropped, 3)[1].startswith("Piura: estaba en rojo y no se pudo confirmar si el aviso sigue.")
    fixes = [row(clave=OTHER_KEY, lugares={"20": place(dice=says)})]
    assert texts(build(items, dropped, fixes, hours=5), 3)[1:] == [told]
    # Las ediciones de antes de este cambio no guardaban lo que viene después: la frase queda como estaba.
    old = copy.deepcopy(dropped)
    (drop,) = [c for c in old["recent"][0]["changes"] if "unread" in c]
    del drop["later"], drop["unread"], drop["unreadKeys"]
    drop["text"] = "Piura: amarillo; llega a rojo desde mié 11 nov, 00:00."
    assert texts(build(items, old, fixes, hours=5), 3)[1:] == [drop["text"]]


def test_a_drop_from_another_red_says_the_level_the_unread_river_really_had():
    """Piura estaba en rojo por otro aviso, que terminó, y por el río, que era naranja y se leyó rojo."""
    river, ends = aviso(deps=("20",), num=470), aviso(deps=("20",))
    dropped = build([closed(ends, "cancelled"), lost(river)], build([ends, river], build([]), hours=1), hours=3)
    fixed = build([closed(ends, "cancelled"), lost(river)], dropped, [row(clave=OTHER_KEY, lugares={"20": place(dice="naranja")})], hours=5)
    assert texts(fixed, 3)[1:] == ["Piura estaba en rojo, y no se pudo confirmar si sigue su aviso naranja."]


def test_an_old_drop_nobody_could_confirm_keeps_its_level_after_a_correction():
    """Como la de arriba, con el error en el nivel de antes: el rojo del 462, y el naranja del río que no se pudo leer."""
    river = aviso(rank=2, deps=("20",), num=470)
    plain = build([lost(river)], build([aviso(deps=("20",)), river], build([]), hours=1), hours=3)
    (drop,) = [c for c in plain["recent"][0]["changes"] if "unread" in c]
    drop["unread"] = True
    del drop["unreadKeys"]
    fixed = build([lost(river)], plain, [row(lugares=table(d20="ninguno"))], hours=5)
    assert texts(fixed, 3) == ["Piura: estaba en naranja y no se pudo confirmar si el aviso sigue."]


def test_a_level_of_another_warning_that_has_not_started_does_not_go_on():
    """«El nivel rojo sigue por otro aviso», con el rojo del 470 recién para mañana."""
    other = zoned({"20": 1, "24": 1}, num=470, tomorrow={"20": 3, "24": 1})
    fixed = build([aviso(rank=1), other], build([aviso(), other], build([]), hours=1), [row()], hours=3)
    assert mail(fixed)[2][0].endswith("llega a rojo desde mié 11 nov, 00:00. El nivel rojo viene de otro aviso, no del que corregimos.")
    # Dijimos naranja y el otro aviso da rojo: el nivel que viene de él es el rojo.
    ours = build([zoned({"20": 1, "24": 1}), other], build([zoned({"20": 2, "24": 1}), other], build([]), hours=1), [row(lugares={"20": place(decia="naranja")})], hours=3)
    assert mail(ours)[2][0].endswith("llega a rojo desde mié 11 nov, 00:00. El nivel rojo viene de otro aviso, no del que corregimos.")
    red = aviso(deps=("20",), num=470)
    ours = build([aviso(rank=1), red], build([aviso(rank=2), red], build([]), hours=1), [row(lugares={"20": place(decia="naranja")})], hours=3)
    assert mail(ours)[2][0].endswith("El nivel rojo sigue por otro aviso, no por el que corregimos.")
    # El otro ya da naranja hoy, y rojo mañana: el que sigue es el naranja.
    both = zoned({"20": 2, "24": 1}, num=470, tomorrow={"20": 3, "24": 1})
    ours = build([aviso(rank=1), both], build([aviso(rank=2), both], build([]), hours=1), [row(lugares={"20": place(decia="naranja")})], hours=3)
    assert mail(ours)[2][0].endswith("llega a rojo desde mié 11 nov, 00:00. El nivel naranja sigue por otro aviso, no por el que corregimos.")
    only = zoned({"24": 1}, num=470, tomorrow={"20": 3, "24": 1})
    only["geo"]["places"].append({"code": "20", "level": "departamento"})
    fixed = build([aviso(rank=1, deps=("24",)), only], build([aviso(), only], build([]), hours=1), [row(lugares=table(d20=C.NOTHING, d24="amarillo"))], hours=3)
    assert mail(fixed)[2][0].endswith("Desde mié 11 nov, 00:00. El nivel rojo viene de otro aviso, no del que corregimos.")


@pytest.mark.parametrize("motivo, said", [("lectura", "Leímos mal el aviso."), ("cancelacion", "era una cancelación."), ("simulacro", "era un simulacro o una prueba.")])
def test_the_mail_says_why_we_were_wrong(sent, motivo, said):
    """Pasó en octubre de 2026: dos cancelaciones de alerta de tsunami salieron como alertas."""
    assert f"{said} Fue un error nuestro" in mail(build([], sent, [row(motivo=motivo, lugares=table(d20=C.NOTHING, d24=C.NOTHING))], hours=3))[1]


def test_the_mail_sends_the_reader_to_the_institution_that_issued_the_warning(sent):
    dhn = mail(build([], sent, [row(institucion="DHN", enlace="https://www.dhn.mil.pe/")], hours=3))[1]
    assert "Siga las indicaciones de la DHN, el INDECI y su municipalidad." in dhn and "no de la DHN" in dhn and "en la página de la DHN" in dhn
    assert "Siga las indicaciones del INDECI y su municipalidad." in mail(build([], sent, [row(institucion="INDECI")], hours=3))[1]


# --- Un nivel sin confirmar ------------------------------------------------------------------------------------
def test_an_unconfirmed_level_says_to_treat_it_as_in_force_and_hides_nothing(sent):
    doc = build([aviso()], sent, [row(**DOUBT)], hours=3)
    line = doc["changes"][0]["text"]
    assert (doc["correctionsHeld"], doc["edition"]) == ([], 3)
    assert "Trátelo como vigente" in line and "error nuestro" not in line
    subject, said, now = mail(doc)
    assert subject == "[Sin confirmar] Aviso N° 462 de lluvias intensas del SENAMHI: falta confirmar el nivel de Piura y Tumbes"
    assert "trate el aviso como vigente" in said and found(said, "Disculpe", "error nuestro", "Lo comprobamos") == []
    assert [f.endswith("El nivel rojo es el que está sin confirmar.") for f in now] == [True, True], "no se da por oficial"


def test_an_unconfirmed_level_marks_nothing_as_corrected(sent):
    for events in ([aviso()], []):
        doc = build(events, sent, [row(**DOUBT)], hours=3)
        assert texts(doc, 2)[0].startswith("Nuevo aviso rojo del SENAMHI: lluvias intensas en Piura y Tumbes") and not doc["recent"][1]["changes"][0].get("corrected")
    assert {c["dep"] for c in doc["changes"] if c["rule"] == "departamento-baja"} == {"20", "24"}, "la baja de verdad se dice"


def test_who_gets_the_warning_after_the_doubt_gets_it_with_the_doubt(sent):
    """Quien pidió el resumen semanal todavía no recibió el rojo: le llega dicho que está sin confirmar, y sin la duda cuando se aclara."""
    note = " Sin confirmar: el nivel rojo de Piura y Tumbes; trátelo como vigente."
    doubt = build([aviso()], sent, [row(**DOUBT)], hours=3)
    again = build([aviso()], doubt, [row(**DOUBT)], hours=5)
    for doc in (doubt, again):
        assert texts(doc, 2)[0].endswith(note) and texts(doc, 2)[0].count("Sin confirmar") == 1
        assert doc["summary"].endswith("Sin confirmar: el nivel rojo de Piura y Tumbes, del aviso N° 462 de lluvias intensas del SENAMHI; trátelo como vigente.")
    sure = build([aviso()], again, [row(**DOUBT), row(motivo="", lugares=table(d20="rojo", d24="rojo"))], hours=7)
    assert texts(sure, 2) == texts(sent, 2) and "Sin confirmar" not in sure["summary"]


def test_the_doubt_about_the_red_is_not_in_the_edition_that_said_yellow():
    yellow = build([aviso(rank=1)], build([]), hours=1)
    red = build([aviso()], yellow, hours=2)
    doc = build([aviso()], red, [row(**DOUBT)], hours=3)
    assert ["Sin confirmar" in t for n in (2, 3) for t in texts(doc, n)[:1]] == [False, True]


def test_the_doubt_is_only_about_the_level_that_comes_from_that_warning(sent):
    doc = build([aviso(), aviso(rank=3, deps=("20",), num=470)], sent, [row(**DOUBT)], hours=3)
    now = mail(doc)[2]
    assert "sin confirmar" in now[1] and "sin confirmar" not in now[0], "en Piura otro aviso también dice rojo"


def test_a_doubt_can_end_in_a_confirmation(sent):
    doubt = build([aviso()], sent, [row(**DOUBT)], hours=3)
    sure = build([aviso()], doubt, [row(**DOUBT), row(motivo="", lugares=table(d20="rojo", d24="rojo"))], hours=5)
    subject, said, _ = mail(sure)
    assert ids(sure) == [row()["id"]] and sure["correctionsHeld"] == [], "el aviso sigue en rojo, y así debe ser"
    assert subject == "[Confirmado] Aviso N° 462 de lluvias intensas del SENAMHI: es correcto el nivel de Piura y Tumbes"
    assert "dijimos nivel rojo, y es correcto." in said and found(said, "Disculpe", "error nuestro", "Esta corrección") == []
    assert sure["changes"][0]["text"] == "Confirmado, del aviso N° 462 de lluvias intensas del SENAMHI: en Piura y Tumbes dijimos nivel rojo, y es correcto."


def test_a_doubt_goes_out_once_and_leaves_when_the_warning_ends(sent):
    first = build([], sent, [row(**DOUBT)], hours=3)
    assert ids(first) == [DOUBT["id"]], "quien recibió el rojo tiene que enterarse aunque el aviso ya no esté"
    assert ids(build([], first, [row(**DOUBT)], hours=5)) == []


# --- Una corrección por aviso ------------------------------------------------------------------------------------
HALF = {"id": "2026-11-10-aviso-462-mitad", "parcial": True, "lugares": table(d20="amarillo")}


def test_the_summary_after_midnight_keeps_the_doubt(sent):
    """La pestaña cambia sola a los niveles de mañana, con otra frase: también dice qué está sin confirmar."""
    items = [zoned({"20": 3, "24": 3}, tomorrow={"20": 2, "24": 2})]
    doc = build(items, sent, [row(**DOUBT)], hours=3)
    note = " Sin confirmar: el nivel rojo de Piura y Tumbes, del aviso N° 462 de lluvias intensas del SENAMHI; trátelo como vigente."
    assert doc["summary"].endswith(note) and doc["moments"] and all(m["summary"].endswith(note) for m in doc["moments"])


def test_a_newer_correction_of_the_warning_takes_the_place_of_the_older(sent):
    """Con la duda y el error juntos, la pestaña decía «trate el aviso como vigente» y, debajo, «fue un error nuestro»."""
    doubt = build([aviso()], sent, [row(**DOUBT)], hours=3)
    half = row(lugares=table(d20="amarillo", d24=C.UNKNOWN))
    # Mientras el error espera a que se arregle el dato, la duda sigue.
    assert ids(build([aviso()], doubt, [row(**DOUBT), half], hours=5)) == [DOUBT["id"]]
    fixed = build([zoned({"20": 1, "24": 3})], doubt, [row(**DOUBT), half], hours=5)
    assert ids(fixed) == [half["id"]] and [r["kind"] for r in fixed["corrections"][0]["rows"]] == ["error", "duda"]
    subject, said, _ = mail(fixed)
    assert subject.endswith("nos equivocamos en el nivel de Piura") and "Tumbes: en el Boletín N° 2, del mar 10 nov, dijimos nivel rojo y no lo pudimos confirmar." in said
    # La línea de esta edición solo cuenta lo nuevo: de Tumbes ya se había dicho.
    assert [c["deps"] for c in fixed["changes"] if c["tier"] == C.TIER] == [["20"]]


@pytest.fixture()
def one_by_one(sent):
    """Piura se arregla primero y Tumbes después: (con Piura corregida, con Tumbes en espera, con las dos)."""
    both = [row(**HALF), row()]
    piura = build([zoned({"20": 1, "24": 3})], sent, both[:1], hours=3)
    waiting = build([zoned({"20": 1, "24": 3})], piura, both, hours=5)
    return piura, waiting, build([aviso(rank=1)], waiting, both, hours=7)


def test_the_second_place_waits_for_its_own_fix(one_by_one):
    piura, waiting, done = one_by_one
    assert deps(piura) == ["20"] and texts(piura, 2)[0].startswith("Nuevo aviso rojo del SENAMHI: lluvias intensas en Tumbes, hasta ")
    assert ids(waiting) == [HALF["id"]] and waiting["correctionsHeld"] == [row()["id"]]
    assert ids(done) == [row()["id"]] and deps(done) == ["20", "24"]


def test_two_errors_fixed_in_two_publications_never_announce_the_first_again(one_by_one):
    """El resumen pendiente volvía a decir rojo en uno de los dos."""
    (c,) = one_by_one[2]["recent"][-2]["changes"]
    assert c["rank"] == 1 and c["corrected"] == row()["id"] and "rojo" not in c["text"] and c["said"]["rank"] == 3


def test_each_place_remembers_its_last_wrong_edition(sent, one_by_one):
    """Piura no se cuenta otra vez, y quien llegó después de su arreglo no recibió nada malo de Piura."""
    _, waiting, done = one_by_one
    assert [c["deps"] for c in done["changes"] if c["tier"] == C.TIER] == [["24"]]
    assert {r["dep"]: r["sent"][1] for r in done["corrections"][0]["rows"]} == {"20": sent["editionAt"], "24": waiting["editionAt"]}


def test_a_warning_that_ended_between_two_corrections_is_not_announced(sent):
    piura = build([zoned({"20": 1, "24": 3})], sent, [row(**HALF)], hours=3)
    done = build([], piura, [row(**HALF), row()], hours=5)
    (c,) = [c for r in done["recent"] if r["edition"] == 2 for c in r["changes"]]
    assert c["tier"] == C.TIER and c["text"].startswith("Corregido después: decía «Nuevo aviso rojo del SENAMHI: lluvias intensas en Piura y Tumbes")


def test_the_place_leaves_when_that_level_comes_back(sent):
    """Con Piura otra vez en rojo de verdad, la pestaña decía encima «el aviso rojo fue un error nuestro»."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    one = build([zoned({"20": 3, "24": 1})], fixed, [row()], hours=20)
    assert deps(one) == ["24"], "Tumbes sigue corregido"
    again = build([aviso()], one, [row()], hours=27)
    assert ids(again) == [] and again["correctionsHeld"] == []
    # Y no sale otra vez cuando el aviso vuelve a bajar.
    down = build([aviso(rank=1)], again, [row()], hours=40)
    assert ids(down) == [] and C.TIER not in {c["tier"] for c in down["changes"]}


# --- Lo que se escribe en config/ --------------------------------------------------------------------------------
def test_the_published_list_is_valid():
    good, bad = C.load()
    assert bad == [] and isinstance(good, list)


def one(**k):
    return {"lugares": {"20": place(**k)}}


@pytest.mark.parametrize("change, word", [
    ({"parcial": "no"}, "parcial"), ({"hasta": "2026-11-10T15:59:00+00:00"}, "enviado"), ({"hasta": "ayer"}, "hasta"), ({"revisado": "2026-11-10T16:00:00"}, "revisado"),
    ({"enlace": "http://x.pe"}, "enlace"), ({"enlace": "https://www.senamhi.gob.pe/\"><script>"}, "enlace"),
    ({"enlace": "https://evil.example/"}, "enlace"), ({"enlace": "https://senamhi.gob.pe.evil.example/"}, "enlace"), ({"enlace": "https://falsogob.pe/"}, "enlace"),
    ({"enlace": "https://evil.example\\.gob.pe/"}, "enlace"), ({"enlace": "https://www.senamhi.gob.pe@evil.example/"}, "enlace"),
    ({"id": "Con Espacios"}, "id"), ({"extra": 1}, "campos"), ({"clave": ""}, "clave"), ({"institucion": "a\nb"}, "institucion"), ({"aviso": "Ya no hay peligro"}, "aviso"),
    ({"motivo": "ya pasó el peligro"}, "motivo"), ({"motivo": ""}, "motivo"), ({"motivo": ["lectura"]}, "motivo"), (one(dice="rojo"), "motivo"),
    ({"lugares": {}}, "lugares"), ({"lugares": ["20"]}, "lugares"), ({"lugares": {"99": place()}}, "lugares"), ({"lugares": {"20": 3}}, "20: los campos"),
    (one(extra=1), "20: los campos"), (one(decia="verde"), "20: decia"), (one(decia=["rojo"]), "20: decia"), (one(dice="verde"), "20: dice"), (one(decia="amarillo", dice="rojo"), "sale solo, como subida"),
    (one(edicion="2"), "20: edicion"), (one(edicion=True), "20: edicion"), (one(importante=1), "20: importante"), (one(enviado="2026-11-10T16:00:00"), "20: enviado"),
    (one(enviado="2026-11-10T16:00:01+00:00"), "20: enviado")])
def test_a_bad_correction_is_refused_and_the_others_still_go(tmp_path, change, word):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": [row(**change), row(id="otra-buena")]}), encoding="utf-8")
    good, bad = C.load(path)
    assert [r["id"] for r in good] == ["otra-buena"] and len(bad) == 1 and word in bad[0]


@pytest.mark.parametrize("change", [
    {"enlace": "https://www.dhn.mil.pe/avisos"}, {"enlace": "https://www.tsunami.gov"}, {"motivo": "cancelacion", **one(dice=C.NOTHING)},
    {"motivo": "", **one(dice="rojo")}, {"motivo": "", **one(dice=C.UNKNOWN)}])
def test_a_good_correction_is_accepted(change):
    assert C.problems(row(**change)) == []


def test_a_correction_that_forgets_a_place_or_repeats_an_id_is_reported(tmp_path):
    path = tmp_path / "c.json"
    save = lambda *rows: path.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": rows}), encoding="utf-8")  # noqa: E731
    save(row(), row())
    assert C.load(path)[1] == ["corrección 2: id repetido"]
    save(row(), row(**HALF))
    assert C.load(path)[1] == ["corrección 2: lugares: faltan los de la corrección anterior de ese aviso (24)"]
    save(row(), row(**HALF, clave="otro-aviso"))
    assert C.load(path)[1] == []


@pytest.mark.parametrize("text", ["{", json.dumps({"schema": "otro", "correcciones": []}), json.dumps({"schema": C.SCHEMA, "correcciones": {}}), "[]"])
def test_an_unreadable_list_is_reported(tmp_path, text):
    path = tmp_path / "c.json"
    path.write_text(text, encoding="utf-8")
    good, bad = C.load(path)
    assert good == [] and bad


# --- La orden que la escribe ---------------------------------------------------------------------------------------
LINK = ("--enlace", "https://www.senamhi.gob.pe/")


def run(doc, tmp_path, *args):
    path = tmp_path / "boletin.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return T.main([*args, "--boletin", str(path)])


@pytest.fixture()
def listed(tmp_path, monkeypatch):
    path = tmp_path / "correcciones.json"
    path.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": []}), encoding="utf-8")
    monkeypatch.setattr(C, "PATH", path)
    return path


def written(path):
    good, bad = C.load(path)
    assert bad == []
    return good[-1]


def write(doc, tmp_path, listed, *says, more=()):
    assert run(doc, tmp_path, KEY, "--dice", *says, *LINK, *more, "--escribir") == 0
    return written(listed)


@pytest.fixture()
def mixed():
    """Un aviso rojo en Cajamarca y Piura, naranja en Áncash; en la edición 3, Lima sube a rojo por el mismo aviso."""
    first = build([zoned({"06": 3, "20": 3, "02": 2})], build([]), hours=1)
    return build([zoned({"06": 3, "20": 3, "02": 2, "15": 3})], first, hours=2)


def test_the_command_lists_what_was_announced(sent, mixed, tmp_path, capsys):
    assert run(sent, tmp_path, "--listar") == 0
    assert f"N° 2 (mar 10 nov, 11:00) · {KEY} · rojo: 20 24\n  Nuevo aviso rojo" in capsys.readouterr().out
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    assert run(fixed, tmp_path, "--listar") == 0
    assert f"{KEY} · rojo: 20 24 · ya corregido\n  Nuevo aviso rojo" in capsys.readouterr().out, "lo que dijimos, no lo que dice ahora"
    assert run(mixed, tmp_path, "--listar") == 0
    out = capsys.readouterr().out
    assert f"{KEY} · rojo: 06 20; naranja: 02" in out and f"N° 3 (mar 10 nov, 12:00) · {KEY} · rojo: 15\n  Lima sube de sin avisos a rojo" in out


def test_the_command_writes_a_correction_that_the_next_edition_accepts(sent, tmp_path, listed, capsys):
    assert run(sent, tmp_path, KEY, "--dice", "20=amarillo", "24=amarillo", *LINK) == 0
    out = capsys.readouterr().out
    assert "todavía muestra de más" in out and json.loads(listed.read_text())["correcciones"] == [], "sin --escribir no se guarda"
    r = write(sent, tmp_path, listed, "20=amarillo", "24=amarillo")
    assert {**r, "id": "", "revisado": ""} == {**row(), "id": "", "revisado": ""}, "la misma que se escribiría a mano"


def test_each_place_says_what_we_said_there_and_since_when(mixed, tmp_path, listed):
    """Con el aviso N° 533 escribía «Áncash y 18 departamentos más: el aviso rojo», y rojos había cinco."""
    r = write(mixed, tmp_path, listed, "02=amarillo", "15=naranja", "20=ninguno")
    assert {d: (p["decia"], p["dice"], p["edicion"]) for d, p in r["lugares"].items()} == {
        "02": ("naranja", "amarillo", 2), "15": ("rojo", "naranja", 3), "20": ("rojo", "ninguno", 2)}
    assert r["parcial"] is True, "Cajamarca estaba bien"


def test_a_level_raised_twice_counts_from_the_first_time_we_said_too_much(tmp_path, listed):
    """Naranja en la 2 y rojo en la 3, y era amarillo: a quien solo recibió la 2 también le toca."""
    first = build([aviso(rank=2)], build([]), hours=1)
    second = build([aviso(rank=3)], first, hours=2)
    p = write(second, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["edicion"], p["fecha"], p["enviado"]) == ("rojo", 3, second["editionAt"], first["editionAt"])
    p = write(second, tmp_path, listed, "20=naranja")["lugares"]["20"]
    assert p["dice"] == "naranja" and p["enviado"] == first["editionAt"], "una ya escrita conserva lo que dijimos"


def test_a_level_that_only_a_drop_said_can_be_corrected(tmp_path, listed):
    """El naranja mal leído de Piura quedó tapado por el rojo de otro aviso; se dijo recién cuando ese terminó."""
    red = aviso(deps=("20",), num=470)
    first = build([zoned({"24": 3, "20": 1}), red], build([]), hours=1)
    hidden = build([zoned({"24": 3, "20": 2}), red], first, hours=2)
    said = build([zoned({"24": 3, "20": 2})], hidden, hours=3)
    assert "Piura baja de rojo a naranja." in texts(said, said["edition"])
    p = write(said, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["edicion"], p["enviado"]) == ("naranja", said["edition"], said["editionAt"])


def test_a_right_level_is_not_reported_as_too_much(tmp_path, listed):
    first = build([aviso(rank=2)], build([]), hours=1)
    second = build([aviso(rank=3)], first, hours=2)
    p = write(second, tmp_path, listed, "20=naranja")["lugares"]["20"]
    assert p["enviado"] == second["editionAt"], "el naranja de la 2 era correcto"
    p = write(second, tmp_path, listed, "24=sin-confirmar")["lugares"]["24"]
    assert p["enviado"] == second["editionAt"], "lo que está en duda es el rojo"


@pytest.mark.parametrize("args, why", [
    (("otra-clave", "--dice", "20=amarillo"), "despliegue retirado"), ((KEY, "--dice", "01=amarillo"), r"no salió con un nivel en 01 \(Amazonas\). Lo que dijo: rojo: 06 15 20; naranja: 02"),
    ((KEY, "--dice", "02=rojo"), "sale solo, como subida"), ((KEY, "--dice", "20=verde"), "CÓDIGO=NIVEL"), ((KEY, "--dice", "99=rojo"), "CÓDIGO=NIVEL"), ((KEY, "--dice", "20"), "CÓDIGO=NIVEL")])
def test_the_command_refuses_what_we_did_not_say(mixed, tmp_path, listed, args, why):
    with pytest.raises(SystemExit, match=why):
        run(mixed, tmp_path, *args, *LINK)


def test_the_next_correction_brings_the_places_of_the_one_before(sent, tmp_path, listed):
    """Con una corrección ya escrita, la orden no encontraba lo que dijimos de otro departamento del mismo aviso."""
    first = write(sent, tmp_path, listed, "20=amarillo", "24=sin-confirmar")
    fixed = build([zoned({"20": 1, "24": 3})], sent, [first], hours=3)
    second = write(fixed, tmp_path, listed, "24=ninguno", more=("--motivo", "simulacro"))
    assert second["id"].endswith("-2") and {d: p["dice"] for d, p in second["lugares"].items()} == {"20": "amarillo", "24": "ninguno"}
    assert second["lugares"]["20"] == first["lugares"]["20"] and second["motivo"] == "simulacro"
    # Si el aviso ya terminó y todas sus líneas están corregidas, se sabe igual qué dijimos, quién lo emitió y cómo se llama.
    ended = build([], fixed, [first, second], hours=5)
    third = write(ended, tmp_path, listed, "20=ninguno")
    assert (third["aviso"], third["institucion"], third["parcial"]) == (first["aviso"], "SENAMHI", False)


def test_a_place_that_lapsed_does_not_come_back_with_the_next_correction(sent, tmp_path, listed):
    """Piura se corrigió y después subió a rojo de verdad. La corrección de Tumbes la traía otra vez, y esperaba para siempre a que
    el sitio dejara de mostrarla en rojo."""
    first = write(sent, tmp_path, listed, "20=amarillo")
    fixed = build([zoned({"20": 1, "24": 3})], sent, [first], hours=3)
    up = build([aviso()], fixed, [first], hours=5)
    second = write(up, tmp_path, listed, "24=amarillo")
    assert set(second["lugares"]) == {"20", "24"} and ids(up) == []
    done = build([zoned({"20": 3, "24": 1})], up, [first, second], hours=7)
    assert done["correctionsHeld"] == [] and deps(done) == ["24"]
    assert [c["deps"] for c in done["changes"] if c["tier"] == C.TIER] == [["24"]]


def test_the_same_error_twice_is_told_twice(sent, tmp_path, listed):
    """La corrección decía lo mismo que la primera, y n8n la daba por contada."""
    first = write(sent, tmp_path, listed, "20=amarillo")
    fixed = build([zoned({"20": 1, "24": 3})], sent, [first], hours=3)
    wrong = build([aviso()], fixed, [first], hours=5)
    second = write(wrong, tmp_path, listed, "20=amarillo")
    assert second["lugares"]["20"]["enviado"] == wrong["editionAt"]
    done = build([zoned({"20": 1, "24": 3})], wrong, [first, second], hours=7)
    assert done["corrections"][0]["rows"][0]["ref"] != fixed["corrections"][0]["rows"][0]["ref"]


def test_the_answer_to_a_doubt_goes_out_even_if_it_is_the_first_one_again(sent, tmp_path, listed):
    """Corregida a amarillo, puesta en duda y corregida otra vez a amarillo: la última respuesta se daba por contada, y quien recibió
    «Sin confirmar… trátelo como vigente» se quedaba con eso."""
    right = zoned({"20": 1, "24": 3})
    first = write(sent, tmp_path, listed, "20=amarillo")
    fixed = build([right], sent, [first], hours=3)
    doubt = write(fixed, tmp_path, listed, "20=sin-confirmar")
    open_ = build([right], fixed, [first, doubt], hours=5)
    assert [r["kind"] for r in open_["corrections"][0]["rows"]] == ["duda"] and "Sin confirmar" in open_["summary"]
    again = write(open_, tmp_path, listed, "20=amarillo")
    done = build([right], open_, [first, doubt, again], hours=7)
    assert [(r["dep"], r["kind"]) for r in done["corrections"][0]["rows"]] == [("20", "error")] and "Sin confirmar" not in done["summary"]
    # Con otro departamento en la tabla, el de la duda desaparecía sin decir nada.
    both = write(open_, tmp_path, listed, "20=amarillo", "24=naranja")
    assert deps(build([zoned({"20": 1, "24": 2})], open_, [first, doubt, both], hours=7)) == ["20", "24"]


def test_the_same_error_again_after_a_doubt_is_something_new_to_tell(sent, tmp_path, listed):
    """Dijimos naranja y rojo, y era amarillo. Después, otra vez naranja, que se puso en duda, y otra vez rojo. La segunda corrección cuenta
    desde el primer naranja, como la primera: tenía la misma anotación, y a quien recibió el segundo rojo no le llegaba nada."""
    at = lambda level: zoned({"20": level, "24": 3})  # noqa: E731
    red = build([at(3)], build([at(2)], build([]), hours=1), hours=2)
    first = write(red, tmp_path, listed, "20=amarillo")
    orange = build([at(2)], build([at(1)], red, [first], hours=3), [first], hours=4)
    doubt = write(orange, tmp_path, listed, "20=sin-confirmar")
    again = build([at(3)], build([at(2)], orange, [first, doubt], hours=5), [first, doubt], hours=6)
    second = write(again, tmp_path, listed, "20=amarillo")
    a, b = (C.places(r)[0] for r in (first, second))
    assert (a.said, a.says, a.first) == (b.said, b.says, b.first) and a.ref != b.ref


def test_the_second_time_of_an_error_put_in_doubt_first_is_told_too(sent, tmp_path, listed):
    """El mismo error dos veces, y la segunda se puso primero en duda: la edición decía «Piura baja de rojo a amarillo»."""
    right = zoned({"20": 1, "24": 3})
    first = write(sent, tmp_path, listed, "20=amarillo")
    wrong = build([aviso()], build([right], sent, [first], hours=3), [first], hours=5)
    doubt = write(wrong, tmp_path, listed, "20=sin-confirmar")
    open_ = build([aviso()], wrong, [first, doubt], hours=7)
    second = write(open_, tmp_path, listed, "20=amarillo")
    done = build([right], open_, [first, doubt, second], hours=9)
    assert [(r["dep"], r["kind"]) for r in done["corrections"][0]["rows"]] == [("20", "error")]
    assert drops(done, done["edition"]) == []


def test_what_a_withdrawn_correction_said_can_be_wrong_too(sent, tmp_path, listed):
    """Corregida a amarillo, Piura volvió a rojo y la corrección se retiró. Si el aviso no le daba ningún nivel, también estaba mal el
    amarillo que leyó quien recibió solo la edición corregida."""
    first = write(sent, tmp_path, listed, "20=amarillo")
    fixed = build([zoned({"20": 1, "24": 3})], sent, [first], hours=3)
    back = build([aviso()], fixed, [first], hours=5)
    assert back["corrections"] == []
    p = write(back, tmp_path, listed, "20=ninguno")["lugares"]["20"]
    assert (p["decia"], p["edicion"], p["enviado"]) == ("rojo", back["edition"], fixed["editionAt"])


@pytest.mark.parametrize("mark", ["", "cancelled", "replaced"], ids=["desaparece", "cancelado", "reemplazado"])
def test_a_doubt_that_ended_with_the_warning_is_another_when_it_comes_back(sent, tmp_path, listed, capsys, mark):
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    doubt = build([aviso()], sent, [first], hours=3)
    # Mientras la duda sigue publicada es la misma: confirmarla les toca a todos los que recibieron el nivel.
    assert write(doubt, tmp_path, listed, "20=rojo")["lugares"]["20"]["enviado"] == sent["editionAt"]
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": [first]}), encoding="utf-8")
    ended = build([closed(aviso(), mark)] if mark else [], doubt, [first], hours=5)
    capsys.readouterr()
    assert run(ended, tmp_path, KEY, "--dice", "20=sin-confirmar", *LINK) == 0 and "no saldría ningún correo" in capsys.readouterr().out
    back = build([aviso()], ended, [first], hours=7)
    second = write(back, tmp_path, listed, "20=amarillo")
    assert second["lugares"]["20"]["enviado"] == back["editionAt"]
    # Y la frase de la edición 2 tampoco sale en un resumen pendiente con el rojo que nunca se confirmó.
    done = build([zoned({"20": 1, "24": 3})], back, [first, second], hours=9)
    assert texts(done, 2)[0].startswith("Nuevo aviso rojo del SENAMHI: lluvias intensas en Tumbes, hasta ")


def test_the_level_of_a_warning_that_is_back_answers_the_doubt_it_left(sent, tmp_path, listed):
    """El rojo se puso en duda, el aviso salió del sitio y volvió en amarillo. Confirmar ese amarillo no le decía nada a quien leyó «rojo,
    sin confirmar»."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    back = build([aviso(rank=1)], build([], build([aviso()], sent, [first], hours=3), [first], hours=5), [first], hours=7)
    p = write(back, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["dice"], p["enviado"]) == ("rojo", "amarillo", sent["editionAt"])


def test_a_level_given_in_decia_wins_over_the_doubt(sent, tmp_path, listed, capsys):
    """El rojo era cierto; el aviso salió, volvió en amarillo y solo ese se confirma. Sin mirar ``--decia``, el correo decía que el rojo fue un
    error nuestro."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    back = build([aviso(rank=1)], build([], build([aviso()], sent, [first], hours=3), [first], hours=5), [first], hours=7)
    capsys.readouterr()
    assert run(back, tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 0
    assert ("OJO: después de la duda, el aviso dio menos nivel en 20 (Piura), y el correo dirá que el nivel rojo fue un error. Si era cierto y bajó "
            "después, dé --dice 20=rojo.") in capsys.readouterr().out
    p = write(back, tmp_path, listed, "20=amarillo", more=("--decia", "20=amarillo"))["lugares"]["20"]
    assert (p["decia"], p["dice"]) == ("amarillo", "amarillo") and "OJO: después de la duda" not in capsys.readouterr().out
    # Sin ninguna baja después de la duda, la respuesta no necesita ese aviso.
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": [first]}), encoding="utf-8")
    assert run(build([aviso()], sent, [first], hours=3), tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 0
    assert "OJO: después de la duda" not in capsys.readouterr().out


def test_a_level_given_in_decia_wins_though_another_warning_kept_the_place_red(sent, tmp_path, listed, capsys):
    """Lo mismo con el aviso N° 470 en rojo en Piura todo el tiempo: el departamento nunca bajó."""
    other = aviso(deps=("20",), num=470)
    before = build([aviso(), other], build([]), hours=1)
    first = write(before, tmp_path, listed, "20=sin-confirmar")
    back = build([aviso(rank=1), other], build([other], build([aviso(), other], before, [first], hours=3), [first], hours=5), [first], hours=7)
    assert drops(back, back["edition"]) == []
    capsys.readouterr()
    assert run(back, tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 0
    assert "OJO: después de la duda, el aviso dio menos nivel en 20 (Piura)" in capsys.readouterr().out
    p = write(back, tmp_path, listed, "20=amarillo", more=("--decia", "20=amarillo"))["lugares"]["20"]
    assert (p["decia"], p["dice"]) == ("amarillo", "amarillo") and "OJO: después de la duda" not in capsys.readouterr().out


def _after_the_doubt(sent, rows, *lists):
    """Las ediciones que siguen a la que puso Piura en duda."""
    doc = build([aviso(), *(it for it in lists[-1] if "470" in it["title"])], sent, rows, hours=3)
    for k, items in enumerate(lists):
        doc = build(items, doc, rows, hours=5 + 2 * k)
    return doc


OTHER = aviso(deps=("20",), num=470)


@pytest.mark.parametrize("lists, told", [([[aviso(deps=("20", "24", "02"))]], False), ([[OTHER], [aviso(), OTHER]], False), ([[]], True)],
                         ids=["llegó a otro departamento", "volvió en rojo", "terminó"])
def test_the_note_about_a_lower_level_is_only_for_the_places_that_had_one(sent, tmp_path, listed, capsys, lists, told):
    """«OJO: después de la duda, el aviso dio menos nivel en…» solo si lo dio ahí."""
    doc = _after_the_doubt(sent, [write(sent, tmp_path, listed, "20=sin-confirmar")], *lists)
    capsys.readouterr()
    assert run(doc, tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 0
    assert ("OJO: después de la duda, el aviso dio menos nivel en 20 (Piura)" in capsys.readouterr().out) is told


def test_a_warning_nobody_could_read_for_a_while_did_not_go_down(sent, tmp_path, listed, capsys):
    """El rojo quedó en duda, un día no se pudo leer y volvió en naranja; decía amarillo. Contaba desde el naranja, y quien había leído «rojo,
    sin confirmar» no recibía la respuesta."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    unread = build([lost(aviso())], build([aviso()], sent, [first], hours=3), [first], hours=5)
    assert "Piura: estaba en rojo y no se pudo confirmar si el aviso sigue." in texts(unread)
    p = write(build([aviso(rank=2)], unread, [first], hours=7), tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["dice"], p["enviado"]) == ("rojo", "amarillo", sent["editionAt"])


def test_a_warning_that_ended_while_another_could_not_be_read_did_go_down(sent, tmp_path, listed):
    """Como la de arriba, pero el que no se pudo leer ese día es el río: el 462, en duda, sí terminó, y después volvió mal leído. El rojo de
    antes fue cierto o no se sabe: el error cuenta desde que volvió."""
    river = aviso(rank=2, deps=("20",), num=470)
    before = build([aviso(), river], build([]), hours=1)
    first = write(before, tmp_path, listed, "20=sin-confirmar")
    ended = build([lost(river)], build([aviso(), river], before, [first], hours=3), [first], hours=5)
    assert any("unread" in c for c in ended["changes"])
    back = build([aviso(), river], ended, [first], hours=7)
    p = write(back, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["edicion"], p["enviado"]) == (back["edition"], back["editionAt"])
    # Uno de otro departamento que ese día no se pudo leer no dice nada de este.
    far = lost(aviso(rank=2, deps=("24",), num=480))
    assert [c.get("unreadKeys") for c in build([far], sent, hours=3)["changes"] if c.get("dep") == "20"] == [None]


def test_a_level_given_in_decia_counts_from_the_confirmation(tmp_path, listed, capsys):
    """El rojo quedó en duda y se confirmó; después bajó, y el naranja se leyó mal. La corrección decía «dijimos nivel rojo y el aviso decía
    amarillo» a quien acababa de leer que el rojo era correcto."""
    rows, doc = [], build([aviso()], build([aviso(rank=2)], build([]), hours=1), hours=2)
    for word in ("sin-confirmar", "rojo"):
        rows.append(write(doc, tmp_path, listed, f"20={word}"))
        doc = build([aviso()], doc, rows, hours=2 + len(rows))
    low = build([aviso(rank=2)], doc, rows, hours=8)
    # Sin ``--decia``, lo que estuvo mal es la confirmación. Y si después no se dijo nada más de ese lugar, no hay desde dónde contar.
    more = build([aviso(deps=("20", "24", "02"))], doc, rows, hours=8)
    for later, decia in ((low, ()), (more, ("--decia", "20=rojo"))):
        capsys.readouterr()
        assert run(later, tmp_path, KEY, "--dice", "20=amarillo", *LINK, *decia) == 0
        assert "dijimos nivel rojo y el aviso decía amarillo" in capsys.readouterr().out
    p = write(low, tmp_path, listed, "20=amarillo", more=("--decia", "20=naranja"))["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("naranja", "amarillo", low["edition"], low["editionAt"])


def test_a_lower_level_in_the_edition_that_confirms_the_red_counts_too(sent, tmp_path, listed):
    """Como la de arriba, con el naranja mal leído en la misma edición que confirma el rojo."""
    rows = [write(sent, tmp_path, listed, "20=sin-confirmar")]
    doubted = build([aviso()], sent, rows, hours=3)
    rows.append(write(doubted, tmp_path, listed, "20=rojo"))
    low = build([aviso(rank=2)], doubted, rows, hours=5)
    p = write(low, tmp_path, listed, "20=amarillo", more=("--decia", "20=naranja"))["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("naranja", "amarillo", low["edition"], low["editionAt"])


def test_a_red_that_came_back_with_its_confirmation_counts_from_there(sent, tmp_path, listed):
    """El rojo en duda bajó de verdad, y volvió mal leído en la misma edición que publicó que el de antes era correcto."""
    rows = [write(sent, tmp_path, listed, "20=sin-confirmar")]
    doubted = build([aviso()], sent, rows, hours=3)
    rows.append(write(doubted, tmp_path, listed, "20=rojo"))
    red = build([aviso()], build([aviso(rank=1)], doubted, rows[:1], hours=5), rows, hours=7)
    p = write(red, tmp_path, listed, "20=amarillo", more=("--decia", "20=rojo"))["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("rojo", "amarillo", red["edition"], red["editionAt"])


def test_an_answer_that_did_not_go_out_is_not_replaced_by_decia(sent, tmp_path, listed):
    """El rojo está en duda, ya se escribió que era correcto y no ha salido: corregir solo el naranja dejaba sin respuesta a quien leyó la duda."""
    more, first = ("--decia", "20=naranja"), write(sent, tmp_path, listed, "20=sin-confirmar")
    doubted = build([aviso()], sent, [first], hours=3)
    yes = write(doubted, tmp_path, listed, "20=rojo")
    low = build([aviso(rank=2)], doubted, [first], hours=5)
    with pytest.raises(SystemExit, match=r"en duda en 20 \(Piura\) era correcto, y todavía no salió.*Publíquela primero"):
        run(low, tmp_path, KEY, "--dice", "20=amarillo", *LINK, *more)
    assert run(low, tmp_path, KEY, "--dice", "24=amarillo", *LINK, "--decia", "24=naranja") == 0, "de otro departamento sí"
    out = build([aviso(rank=2)], low, [first, yes], hours=7)
    p = write(out, tmp_path, listed, "20=amarillo", more=more)["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"]) == ("naranja", "amarillo", low["edition"]), "salió antes que la respuesta"


def test_an_answer_that_went_out_does_not_wait_for_the_row_of_another_place(sent, tmp_path, listed):
    """La respuesta de Piura ya salió; lo que falta publicar es de Tumbes. La orden se detenía diciendo que la de Piura no había salido."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    doubted = build([aviso()], sent, [first], hours=3)
    yes = write(doubted, tmp_path, listed, "20=rojo")
    answered = build([aviso()], doubted, [first, yes], hours=5)
    write(answered, tmp_path, listed, "24=naranja")
    low = build([aviso(rank=2)], answered, [first, yes], hours=7)
    p = write(low, tmp_path, listed, "20=amarillo", more=("--decia", "20=naranja"))["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"]) == ("naranja", "amarillo", low["edition"])


@pytest.mark.parametrize("doubt_out, second", [(False, "20=rojo"), (True, "20=ninguno")], ids=["nadie leyó la duda", "la respuesta era otra"])
def test_decia_can_replace_what_nobody_waits_for(sent, tmp_path, listed, doubt_out, second):
    """Si la duda tampoco salió, nadie espera la respuesta. Y una corrección que dice que el rojo estaba mal no dice que era correcto."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    doc = build([aviso()], sent, [first] if doubt_out else [], hours=3)
    write(doc, tmp_path, listed, second)
    low = build([aviso(rank=2)], doc, [first] if doubt_out else [], hours=5)
    assert run(low, tmp_path, KEY, "--dice", "20=amarillo", *LINK, "--decia", "20=naranja") == 0


def test_a_doubt_still_open_is_answered_whatever_decia_says(sent, tmp_path, listed):
    """El rojo sigue en duda y después se leyó naranja: contar solo desde el naranja dejaba sin respuesta a quien leyó la duda."""
    first = write(sent, tmp_path, listed, "20=sin-confirmar")
    doc = build([aviso(rank=2)], build([aviso()], sent, [first], hours=3), [first], hours=5)
    assert write(doc, tmp_path, listed, "20=amarillo", more=("--decia", "20=naranja"))["lugares"]["20"]["decia"] == "rojo"


@pytest.mark.parametrize("before", ["20=sin-confirmar", "20=amarillo"], ids=["duda sin publicar", "error corregido"])
def test_a_drop_is_only_asked_about_after_a_published_doubt(sent, tmp_path, listed, capsys, before):
    """«Después de la duda, el aviso bajó» sería falso si nadie leyó la duda todavía, o si lo de antes fue una corrección."""
    low = [zoned({"20": 1, "24": 3})]
    if before == "20=sin-confirmar":
        doc = build(low, sent, hours=3)
        write(doc, tmp_path, listed, before, more=("--decia", "20=rojo"))
    else:
        first = write(sent, tmp_path, listed, before)
        doc = build(low, build([aviso()], build(low, sent, [first], hours=3), [first], hours=5), [first], hours=7)
    capsys.readouterr()
    assert write(doc, tmp_path, listed, "20=amarillo", more=("--decia", "20=rojo"))["lugares"]["20"]["decia"] == "rojo"
    assert "después de la duda" not in capsys.readouterr().out


def test_a_doubt_does_not_reach_back_to_an_error_already_corrected(tmp_path, listed):
    """El rojo de mañana de la 2 fue un error y se corrigió en la 3. En la 4 el aviso se leyó mal otra vez y quedó en duda. Repetir la duda la
    llevaba hasta la 2, y el correo de «sin confirmar» salía dos veces."""
    rows, doc = [], build([zoned({"20": 1}, tomorrow={"20": 3})], build([]), hours=1)
    first = doc["editionAt"]
    rows.append(write(doc, tmp_path, listed, "20=amarillo"))
    doc = build([zoned({"20": 3})], build([zoned({"20": 1})], doc, rows, hours=2), rows, hours=3)
    again = doc["editionAt"]
    for hour in (4, 5):
        rows.append(write(doc, tmp_path, listed, "20=sin-confirmar"))
        doc = build([zoned({"20": 3})], doc, rows, hours=hour)
        assert rows[-1]["lugares"]["20"]["enviado"] == again
    assert doc["edition"] == 5, "la segunda duda dice lo mismo: no hay nada nuevo que mandar"
    # La respuesta sí cuenta desde el principio: la duda tomó el lugar de la primera corrección, y con n8n parado pudo no llegarle a alguien.
    p = write(doc, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["edicion"], p["enviado"]) == (4, first)


def test_a_doubt_that_the_site_no_longer_shows_is_answered_since_its_first_level(tmp_path, listed):
    """Naranja en la 2, puesto en duda en la 3 y repetido en la 4, que sube a Tumbes. En la 5 el aviso ya no nombra a Piura, y
    después se ve que era amarillo. Con n8n parado desde la 2 hasta la 5, alguien recibió el naranja y nunca la duda."""
    first = build([zoned({"20": 2})], build([]), hours=1)
    doubt = write(first, tmp_path, listed, "20=sin-confirmar")
    shown = build([zoned({"20": 2})], first, [doubt], hours=2)
    again = build([zoned({"20": 2, "24": 3})], shown, [doubt], hours=3)
    ended = build([zoned({"24": 3})], again, [doubt], hours=5)
    assert again["corrections"][0]["rows"][0]["kind"] == "duda" and not ended["corrections"]
    p = write(ended, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["enviado"]) == ("naranja", first["editionAt"])


def test_a_drop_from_before_the_doubt_does_not_split_it(tmp_path, listed):
    """El aviso dejó a Piura y volvió antes de la duda: es la duda de las dos veces."""
    first = build([zoned({"20": 2, "24": 1})], build([]), hours=1)
    back = build([zoned({"20": 2, "24": 1})], build([zoned({"24": 1})], first, hours=2), hours=3)
    doubt = write(back, tmp_path, listed, "20=sin-confirmar")
    again = build([zoned({"20": 2, "24": 3})], build([zoned({"20": 2, "24": 1})], back, [doubt], hours=4), [doubt], hours=5)
    ended = build([zoned({"24": 3})], again, [doubt], hours=6)
    assert write(ended, tmp_path, listed, "20=amarillo")["lugares"]["20"]["enviado"] == first["editionAt"]


def test_the_drop_of_another_warning_or_place_does_not_split_a_doubt(tmp_path, listed):
    """Con el amarillo de Piura en duda, otro aviso baja ahí de rojo a naranja, y el de la duda baja en Tumbes."""
    both = [zoned({"20": 1, "24": 2}), aviso(deps=("20",), num=470)]
    first = build(both, build([]), hours=1)
    doubt = write(first, tmp_path, listed, "20=sin-confirmar")
    other = build([zoned({"20": 1, "24": 1}), aviso(rank=2, deps=("20",), num=470)], build(both, first, [doubt], hours=2), [doubt], hours=3)
    assert found(" ".join(texts(other)), "Piura baja de rojo a naranja.", "Tumbes baja de naranja a amarillo.") == ["Piura baja de rojo a naranja.", "Tumbes baja de naranja a amarillo."]
    again = build([zoned({"20": 1, "24": 3})], other, [doubt], hours=4)
    ended = build([zoned({"24": 3})], again, [doubt], hours=5)
    assert write(ended, tmp_path, listed, "20=ninguno")["lugares"]["20"]["enviado"] == first["editionAt"]


def test_a_warning_that_left_while_another_kept_the_place_is_another_error_when_it_comes_back(tmp_path, listed):
    """El aviso en duda daba naranja a Piura desde mañana, y otro, rojo. Se va, y el otro queda en naranja: «Piura baja de rojo a naranja»."""
    both = [zoned({"20": 1, "24": 1}, tomorrow={"20": 2, "24": 1}), aviso(deps=("20",), num=470)]
    first = build(both, build([]), hours=1)
    doubt = write(first, tmp_path, listed, "20=sin-confirmar")
    left = build([zoned({"24": 1}), aviso(rank=2, deps=("20",), num=470)], build(both, first, [doubt], hours=2), [doubt], hours=3)
    back = build([zoned({"20": 3, "24": 1}), aviso(rank=2, deps=("20",), num=470)], left, [doubt], hours=5)
    assert "Piura baja de rojo a naranja." in texts(left) and not left["corrections"]
    assert write(back, tmp_path, listed, "20=amarillo")["lugares"]["20"]["enviado"] == back["editionAt"]


def test_if_the_warning_said_even_less_the_lower_levels_were_wrong_too(tmp_path, listed):
    """Amarillo en la 2 y naranja en la 3, puesto en duda. Era un simulacro: a quien solo recibió la 2 también le toca."""
    first = build([aviso(rank=1)], build([]), hours=1)
    second = build([aviso(rank=2)], first, hours=2)
    doubt = write(second, tmp_path, listed, "20=sin-confirmar")["lugares"]["20"]
    assert (doubt["decia"], doubt["enviado"]) == ("naranja", second["editionAt"])
    p = write(second, tmp_path, listed, "20=ninguno")["lugares"]["20"]
    assert (p["decia"], p["enviado"], p["importante"]) == ("naranja", first["editionAt"], True)


def test_a_confirmed_level_that_the_warning_no_longer_gives_is_corrected_too(tmp_path, listed):
    """Naranja confirmado en la 2; la institución lo quita mientras el sitio lee rojo. El resumen semanal seguía diciendo «sube a
    naranja», porque la corrección contaba solo desde el rojo y se llevaba la línea de la baja."""
    first = build([zoned({"20": 2, "24": 3})], build([]), hours=1)
    sure = write(first, tmp_path, listed, "20=naranja")
    told = build([zoned({"20": 2, "24": 3})], first, [sure], hours=2)
    wrong = build([zoned({"20": 3, "24": 3})], told, [sure], hours=5)
    fix = write(wrong, tmp_path, listed, "20=ninguno")
    assert (fix["lugares"]["20"]["decia"], fix["lugares"]["20"]["enviado"]) == ("rojo", first["editionAt"])
    done = build([zoned({"24": 3})], wrong, [sure, fix], hours=7)
    assert not [t for t in texts(done) if "Piura" in t and "naranja" in t and not t.startswith(("Corregido después", "Confirmado"))]
    # Si el aviso sigue dando ese naranja, a quien solo recibió el naranja no hay nada que corregirle.
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": [sure]}), encoding="utf-8")
    assert write(wrong, tmp_path, listed, "20=naranja")["lugares"]["20"]["enviado"] == wrong["editionAt"]


def test_a_second_correction_does_not_stretch_the_dates_of_the_first_error(sent):
    """Se escribió dos ediciones después. Piura ya estaba bien en ellas: a quien solo recibió esas no hay nada que corregirle."""
    first, right = row(lugares=table(d20="amarillo")), zoned({"20": 1, "24": 3})
    fixed = build([right, aviso(num=470, deps=("15",))], build([right], sent, [first], hours=3), [first], hours=4)
    second = row(id="2026-11-10-aviso-462-2", hasta=fixed["editionAt"], lugares=table(d20="amarillo", d24="amarillo"))
    done = build([aviso(rank=1)], fixed, [first, second], hours=5)
    assert {r["dep"]: r["sent"][1] for r in done["corrections"][0]["rows"]} == {"20": sent["editionAt"], "24": fixed["editionAt"]}


def test_an_error_said_while_another_correction_waits_counts_from_its_own_edition(tmp_path, listed):
    """La segunda corrección, escrita y todavía en espera, decía «ninguno»; lo publicado decía amarillo. El error nuevo se fechaba con la
    que no había salido: una edición tarde, y a quien solo recibió la primera no le llegaba."""
    red = build([aviso(deps=("20",))], build([]), hours=1)
    first = write(red, tmp_path, listed, "20=amarillo")
    told = build([aviso(rank=1, deps=("20",))], red, [first], hours=3)
    second = write(told, tmp_path, listed, "20=ninguno")
    orange = build([aviso(rank=2, deps=("20",))], told, [first, second], hours=5)
    assert ids(orange) == [first["id"]] and orange["correctionsHeld"] == [second["id"]]
    p = write(orange, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("naranja", "amarillo", orange["edition"], orange["editionAt"])


def test_a_confirmation_that_never_went_out_does_not_hide_the_new_error(tmp_path, listed):
    """Se confirmó el rojo y, antes de publicarlo, se vio que no. La corrección decía otra vez «rojo, era amarillo», que ya se había
    contado, y del naranja de después nadie se enteraba."""
    red = build([aviso(deps=("20",))], build([]), hours=1)
    first = write(red, tmp_path, listed, "20=amarillo")
    told = build([aviso(rank=1, deps=("20",))], red, [first], hours=3)
    assert write(told, tmp_path, listed, "20=rojo")["lugares"]["20"]["decia"] == "rojo"
    orange = build([aviso(rank=2, deps=("20",))], told, [first], hours=5)
    p = write(orange, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["edicion"], p["enviado"]) == ("naranja", orange["edition"], orange["editionAt"])


def test_an_error_in_the_edition_that_opens_with_a_correction_counts(tmp_path, listed):
    """La edición que pone en duda el amarillo de Piura la sube también a naranja. Después el aviso termina y vuelve. Quien recibió
    el amarillo y la duda también se entera de que era amarillo."""
    first = build([zoned({"20": 1, "24": 3})], build([]), hours=1)
    doubt = write(first, tmp_path, listed, "20=sin-confirmar")
    both = build([zoned({"20": 2, "24": 3})], first, [doubt], hours=2)
    ended = build([zoned({"24": 3})], both, [doubt], hours=5)
    back = build([zoned({"20": 2, "24": 3})], ended, [doubt], hours=7)
    p = write(back, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["fecha"], p["enviado"]) == ("naranja", both["editionAt"], first["editionAt"])


def test_a_level_that_later_goes_out_in_an_urgent_change_reaches_who_asked_only_for_those(tmp_path, listed):
    """«Sube a rojo en Tumbes. En amarillo: Piura»: el amarillo salió primero en el resumen, y después en un cambio importante."""
    first = build([zoned({"20": 1})], build([]), hours=1)
    fix = write(first, tmp_path, listed, "20=sin-confirmar")
    assert fix["lugares"]["20"]["importante"] is False
    urgent = build([zoned({"20": 1, "24": 3})], first, [fix], hours=3)
    assert write(urgent, tmp_path, listed, "20=ninguno")["lugares"]["20"]["importante"] is True


def test_a_department_that_joins_the_warning_later_counts_from_its_own_edition(tmp_path, listed):
    """Al corregir Piura, la frase de la edición 2 pasa a nombrar también a Tumbes, con la fecha de la corrección."""
    first = build([zoned({"20": 3})], build([]), hours=1)
    joined = build([zoned({"20": 3, "24": 3})], first, hours=2)
    fix = write(joined, tmp_path, listed, "20=amarillo")
    fixed = build([zoned({"20": 1, "24": 3, "02": 1})], joined, [fix], hours=3)
    assert "Tumbes" in texts(fixed, 2)[0]
    p = write(fixed, tmp_path, listed, "24=ninguno", "02=ninguno")["lugares"]
    assert (p["24"]["decia"], p["24"]["enviado"]) == ("rojo", joined["editionAt"])
    assert (p["02"]["decia"], p["02"]["enviado"]) == ("amarillo", fixed["editionAt"]), "Áncash nunca salió en rojo"


def test_a_warning_that_is_no_longer_there_keeps_its_name(sent, tmp_path, listed, capsys):
    gone = build([], sent, hours=3)
    assert run(gone, tmp_path, KEY, "--dice", "20=amarillo", *LINK) == 1 and "institucion: quién emitió" in capsys.readouterr().out
    assert write(gone, tmp_path, listed, "20=amarillo", more=("--institucion", "SENAMHI"))["aviso"] == "aviso N° 462 de lluvias intensas"
    wordless = copy.deepcopy(gone)
    wordless["recent"][1]["changes"][0]["text"] = "Ya rige."
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match="dé con --aviso"):
        run(wordless, tmp_path, KEY, "--dice", "20=amarillo", *LINK)


def test_an_unrated_warning_says_the_level_of_each_zone(tmp_path, listed):
    """Un aviso del INDECI con «varios niveles» no tiene uno propio: lo que dijimos es el de cada departamento, y salió en el resumen."""
    doc = copy.deepcopy(build([aviso()], build([]), hours=1))
    doc["recent"][0]["changes"][0].update(rank=0, tier="resumen", depRanks={"20": 2, "24": 0})
    p = write(doc, tmp_path, listed, "20=amarillo")["lugares"]["20"]
    assert (p["decia"], p["importante"]) == ("naranja", False)
    with pytest.raises(SystemExit, match=r"no salió con un nivel en 24 \(Tumbes\)"):
        run(doc, tmp_path, KEY, "--dice", "24=ninguno", *LINK)


def test_without_the_institutions_word_the_command_writes_an_unconfirmed_level(sent, tmp_path, listed, capsys):
    assert run(sent, tmp_path, KEY, "--dice", "20=sin-confirmar", *LINK, "--escribir") == 0
    out = capsys.readouterr().out
    assert "falta confirmar el nivel de Piura" in out and "todavía muestra de más" not in out
    r = write(sent, tmp_path, listed, "20=rojo")
    assert (r["lugares"]["20"]["dice"], r["motivo"]) == ("rojo", "")


def test_the_command_says_when_the_same_warning_went_out_under_another_key(sent, tmp_path, listed, capsys):
    twice = build([aviso(), aviso(num=470), aviso(rank=1, num=480)], sent, hours=2)
    assert run(twice, tmp_path, KEY, "--dice", "20=ninguno", *LINK) == 0
    assert "otras claves dijeron ese nivel ahí: senamhi-aviso-2026-470 (N° 3)." in capsys.readouterr().out


def test_an_edition_that_did_not_save_the_cause_blames_no_warning(mixed, tmp_path, listed, capsys):
    """A un departamento que subió se le atribuía el aviso de hoy: el N° 533 salía como causa de una edición anterior a él."""
    old = copy.deepcopy(mixed)
    for c in (c for r in old["recent"] for c in r["changes"]):
        c.pop("depRanks", None), c.pop("events", None)
    assert run(old, tmp_path, "--listar") == 0
    assert "N° 3 (mar 10 nov, 12:00) · esa edición no guardaba qué aviso lo causó · rojo: 15" in capsys.readouterr().out
    assert write(old, tmp_path, listed, "02=amarillo")["lugares"]["02"]["decia"] == "naranja", "el nivel de cada lugar, del aviso de hoy"
    with pytest.raises(SystemExit, match="no salió con un nivel en 15"):
        run(old, tmp_path, KEY, "--dice", "15=amarillo", *LINK)


def test_the_site_is_read_with_a_name(monkeypatch):
    """Cloudflare contesta 403 al «User-Agent» de Python: la orden no podía leer el sitio."""
    seen = []
    monkeypatch.setattr(T.urllib.request, "urlopen", lambda req, timeout: seen.append(req) or io.BytesIO(b"{}"))
    assert T.read(T.LIVE) == {}
    assert seen[0].full_url == T.LIVE and "observatorio" in seen[0].get_header("User-agent")


# --- Qué guarda cada cambio para poder corregirlo ----------------------------------------------------------------------
def test_a_warning_keeps_the_level_it_gave_to_each_place():
    """La frase nombra solo los lugares del nivel más alto; para corregirla hace falta saber qué se dijo de los demás."""
    new = B.new_change(build([zoned({"02": 1, "20": 3})])["events"][0], NOW)
    assert new["depRanks"] == {"02": 1, "20": 3} and new["text"] == "Nuevo aviso rojo del SENAMHI: lluvias intensas en Piura, hasta vie 13 nov, 23:59."
    assert B.new_change(build([aviso()])["events"][0], NOW)["depRanks"] == {"20": 3, "24": 3}, "sin mapa, el mismo en todos"
    up = build([zoned({"20": 3, "02": 1})], build([zoned({"20": 1, "02": 1})]), hours=1)
    assert [c["depRanks"] for c in up["changes"] if c["rule"] == "aviso-sube"] == [{"20": 3, "02": 1}]


def test_a_warning_that_starts_yellow_and_turns_red_tomorrow_keeps_the_red():
    items = [zoned({"20": 1, "24": 1, "02": 2}, tomorrow={"20": 3, "02": 1})]
    before = build(items)
    before["state"]["events"][KEY]["phase"] = "proxima"
    (c,) = [c for c in build(items, before, hours=1)["changes"] if c["rule"] == "aviso-empieza"]
    assert c["depRanks"] == {"02": 2, "20": 3, "24": 1}, "para corregir, lo más alto que se dijo de cada lugar"


def test_a_department_that_goes_up_says_which_warning_raised_it():
    up = build([zoned({"20": 3, "15": 2}), aviso(rank=1, deps=("15",), num=470)], build([zoned({"20": 3, "15": 1}), aviso(rank=1, deps=("15",), num=470)]), hours=1)
    (c,) = up["changes"]
    assert (c["rule"], c["dep"], c["events"]) == ("departamento-sube", "15", [KEY])


def piura_from(doc, level):
    """El cambio de Piura si antes estaba en ``level``."""
    return B.dep_change(next(s for s in doc["segments"] if s["code"] == "20"), level, doc["events"])


def test_a_sentence_about_what_comes_is_marked_for_the_late_mail():
    """n8n rehace «Piura sube de amarillo a rojo» al juntar ediciones; «llega a rojo desde…» no lo puede rehacer sin la fecha."""
    c = piura_from(build([zoned({"20": 0}, tomorrow={"20": 3})], build([]), hours=1), 1)
    assert c["ahead"] is True and c["text"] == "Piura llega a rojo desde mié 11 nov, 00:00: lluvias intensas."
    assert "ahead" not in piura_from(build([zoned({"20": 3})], build([]), hours=1), 1)


def test_a_red_in_force_with_another_red_tomorrow_has_no_start_date():
    """La tabla del boletín y su CSV decían «desde mañana» de un nivel que ya rige."""
    doc = build([zoned({"20": 3}), zoned({"20": 0}, tomorrow={"20": 3}, num=470)])
    (s,) = [s for s in doc["segments"] if s["code"] == "20"]
    assert (s["rank"], s["now"], s["since"]) == (3, True, None)


def test_a_place_that_goes_up_today_and_tomorrow_says_todays_level():
    """Hoy ya es naranja, y eso es lo que se dice. ``later``: solo los avisos que dan el nivel que viene."""
    up = build([zoned({"20": 2}, tomorrow={"20": 3}), zoned({"20": 1}, tomorrow={"20": 2}, num=470)], build([]), hours=1)
    assert piura_from(up, 1)["text"] == "Piura sube de amarillo a naranja: lluvias intensas."
    assert piura_from(up, 3)["later"] == {"rank": 3, "text": "llega a rojo desde mié 11 nov, 00:00", "events": [KEY]}


def test_a_warning_taken_for_cancelled_goes_out_again():
    """Un rojo que salió como «Cancelado» y volvió, con otro rojo en el mismo lugar, no abría una edición: nadie se enteraba."""
    other = aviso(num=470)
    before = build([aviso(), other])
    gone = build([aviso(aviso={"num": 462, "year": 2026, "cancelled": True}), other], before, hours=1)
    assert [c["rule"] for c in gone["changes"]] == ["aviso-cancelado"]
    still = build([aviso(aviso={"num": 462, "year": 2026, "cancelled": True}), other], gone, hours=1.5)
    assert still["edition"] == gone["edition"], "lo cancelado se dice una sola vez"
    back = build([aviso(), other], gone, hours=2)
    (again,) = back["changes"]
    assert (again["rule"], again["tier"], again["key"]) == ("aviso-nuevo", "resumen", KEY) and again["text"].startswith("Vuelve a regir el aviso")


# --- Las bajas desde un nivel que fue un error ----------------------------------------------------------------------
HUAICO = {"num": 470, "hazards": ["huaico"]}


def drops(doc, edition):
    return [c["text"] for r in doc["recent"] if r["edition"] == edition for c in r["changes"] if c["rule"] == "departamento-baja"]


def test_a_drop_published_before_the_correction_is_corrected_too(sent):
    """El dato se arregló una edición antes: el resumen siguiente decía «Piura baja de rojo a amarillo», como si el rojo hubiera sido
    cierto."""
    fixed = build([aviso(rank=1)], sent, hours=3)
    assert drops(fixed, 3) == ["Piura baja de rojo a amarillo.", "Tumbes baja de rojo a amarillo."]
    told = build([aviso(rank=1)], fixed, [row(hasta=fixed["editionAt"])], hours=5)
    assert drops(told, 3) == ["Corregido después: decía «Piura baja de rojo a amarillo».", "Corregido después: decía «Tumbes baja de rojo a amarillo»."]
    assert {c["tier"] for c in marked(told, 3)} == {C.TIER}, "n8n no la pone en ningún resumen"


def test_a_wrong_red_followed_by_a_wrong_orange_never_drops(sent):
    """Era amarillo todo el tiempo. La frase de la baja se cambiaba por «baja de rojo a amarillo»."""
    orange = build([aviso(rank=2)], sent, hours=2)
    assert drops(orange, 3) == ["Piura baja de rojo a naranja.", "Tumbes baja de rojo a naranja."]
    told = build([aviso(rank=1)], orange, [row(hasta=orange["editionAt"])], hours=5)
    assert all(t.startswith("Corregido después: ") for t in drops(told, 3)) and drops(told, 4) == []


def test_a_drop_says_the_level_it_really_had(sent):
    """Con el rojo equivocado había un naranja de verdad, y termina en la misma edición: no se calla, y no dice rojo."""
    both = build([aviso(), aviso(rank=2, deps=("20",), **HUAICO)], sent, hours=2)
    done = build([aviso(rank=1)], both, [row()], hours=3)
    assert drops(done, done["edition"]) == ["Piura baja de naranja a amarillo."]
    # Lo mismo si la corrección se publica una edición después.
    late = build([aviso(rank=1)], build([aviso(rank=1)], both, hours=3), [row(hasta="2026-11-10T18:00:00+00:00")], hours=5)
    assert drops(late, late["edition"] - 1)[0] == "Piura baja de naranja a amarillo."


def test_what_a_corrected_drop_says_now_was_not_said_then(sent):
    """La orden pregunta qué dijimos y cuándo: el rojo de mañana, que trae la frase corregida, no lo dijo la edición del error."""
    orange = build([aviso(rank=2)], sent, hours=2)
    at = orange["editionAt"]
    fix = row(hasta=at, lugares={"20": place(decia="naranja", edicion=3, fecha=at, enviado=at)})
    told = build([zoned({"20": 1, "24": 2}), zoned({"20": 1}, tomorrow={"20": 3}, **HUAICO)], orange, [fix], hours=4)
    said = [(s.at.isoformat(), s.ranks["20"]) for s in C.announced(told) if s.edition == 3 and "20" in s.ranks]
    assert said == [(at, 2), (told["editionAt"], 1), (told["editionAt"], 3)]


def test_a_drop_from_a_true_red_to_a_wrong_orange_says_the_right_level(sent):
    """El rojo era cierto y el aviso bajó a amarillo, pero leímos naranja. La frase que lo dijo no se calla: dice amarillo."""
    orange = build([aviso(rank=2)], sent, hours=2)
    at = orange["editionAt"]
    fix = row(hasta=at, lugares={d: place(decia="naranja", edicion=3, fecha=at, enviado=at) for d in ("20", "24")})
    told = build([aviso(rank=1)], orange, [fix], hours=4)
    assert drops(told, 3) == ["Piura baja de rojo a amarillo.", "Tumbes baja de rojo a amarillo."]


def test_a_real_drop_after_the_correction_stays(sent):
    """Corregido el rojo, el aviso sube de verdad a naranja y vuelve a amarillo: esa baja no tiene nada que ver con el error."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    orange = build([aviso(rank=2)], fixed, [row()], hours=5)
    assert ids(orange) == [row()["id"]]
    down = build([aviso(rank=1)], orange, [row()], hours=7)
    assert drops(down, down["edition"]) == ["Piura baja de naranja a amarillo.", "Tumbes baja de naranja a amarillo."]


def test_a_corrected_drop_keeps_its_level_when_the_correction_expires(sent):
    """Dos avisos mal leídos. A las dos semanas la primera corrección se retira, y la baja volvía a decir «de rojo» por la segunda."""
    both = build([aviso(deps=("20",)), aviso(rank=2, deps=("20",), **HUAICO)], sent, hours=2)
    first = row(hasta=both["editionAt"], lugares=table(d20="naranja"))
    down = build([aviso(rank=1, deps=("20",))], both, [first], hours=3)
    assert drops(down, down["edition"]) == ["Piura baja de naranja a amarillo."]
    late = NOW + timedelta(days=10)
    other = row(id="2026-11-20-aviso-470", clave="senamhi-aviso-2026-470", revisado=late.isoformat(), hasta=both["editionAt"], lugares={
        "20": place(decia="naranja", dice="naranja", edicion=3, fecha=both["editionAt"], enviado=both["editionAt"])}, motivo="")
    wrong = {**other, "motivo": "lectura", "lugares": {"20": {**other["lugares"]["20"], "dice": "amarillo"}}}
    longer = aviso(rank=1, deps=("20",), valid={"from": "2026-11-10T05:00:00Z", "until": "2026-12-14T04:59:00Z"})
    mid = build([longer], down, [first, wrong], hours=24 * 10 + 1)
    assert ids(mid) == [first["id"], wrong["id"]]
    end = build([longer], mid, [first, wrong], hours=24 * 15)
    assert ids(end) == [wrong["id"]] and drops(end, down["edition"]) == ["Piura baja de naranja a amarillo."]


def test_a_drop_corrected_twice_keeps_what_each_warning_said(sent):
    """La baja a un naranja mal leído quedó en «de rojo a amarillo». Al corregir después el otro aviso, ese rojo sigue siendo cierto."""
    both = build([aviso(deps=("20",)), aviso(rank=2, deps=("20",), **HUAICO)], sent, hours=2)
    orange = build([aviso(rank=2, deps=("20",))], both, hours=3)
    at = orange["editionAt"]
    first = row(hasta=at, lugares={"20": place(decia="naranja", edicion=orange["edition"], fecha=at, enviado=at)})
    one = build([aviso(rank=1, deps=("20",))], orange, [first], hours=5)
    assert drops(one, orange["edition"]) == ["Piura baja de rojo a amarillo."]
    said = both["editionAt"]
    other = row(id="2026-11-10-aviso-470", clave="senamhi-aviso-2026-470", hasta=said, lugares={"20": place(decia="naranja", edicion=both["edition"], fecha=said, enviado=said)})
    assert drops(build([aviso(rank=1, deps=("20",))], one, [first, other], hours=7), orange["edition"]) == ["Piura baja de rojo a amarillo."]


def test_a_drop_that_announces_what_comes_keeps_its_sentence(sent):
    """Corregido el nivel de antes, la frase sigue diciendo el rojo que viene, y no «baja de naranja a amarillo»."""
    later = zoned({"20": 1}, tomorrow={"20": 3}, **HUAICO)
    both = build([aviso(deps=("20",)), later], sent, hours=2)
    done = build([later], both, [row(hasta=both["editionAt"], lugares=table(d20="naranja"))], hours=3)
    assert drops(done, done["edition"]) == ["Piura: amarillo; llega a rojo desde mié 11 nov, 00:00."]


def test_a_red_of_tomorrow_that_was_wrong_leaves_the_saved_drop(sent, tmp_path, listed):
    """«Piura: amarillo; llega a rojo desde mañana», con el rojo de mañana mal leído: seguía así en la edición guardada y en el canal
    Atom, y la orden decía que ninguna edición había anunciado ese aviso en Piura."""
    wrong = zoned({"20": 1, "24": 3}, tomorrow={"20": 3, "24": 3})
    down = build([wrong], build([zoned({"20": 1, "24": 3}), aviso(rank=2, deps=("20",), **HUAICO)], build([]), hours=1), hours=2)
    assert drops(down, down["edition"]) == ["Piura: amarillo; llega a rojo desde mié 11 nov, 00:00."]
    fix = write(down, tmp_path, listed, "20=amarillo")
    assert (fix["lugares"]["20"]["decia"], fix["lugares"]["20"]["enviado"]) == ("rojo", down["editionAt"])
    doubt = build([wrong], down, [{**fix, "motivo": "", "lugares": {"20": {**fix["lugares"]["20"], "dice": C.UNKNOWN}}}], hours=3)
    assert drops(doubt, down["edition"]) == ["Piura: amarillo; llega a rojo desde mié 11 nov, 00:00. Sin confirmar: el nivel rojo de Piura; trátelo como vigente."]
    fixed = build([zoned({"20": 1, "24": 3})], down, [fix], hours=3)
    assert drops(fixed, down["edition"]) == ["Piura baja de naranja a amarillo."]
    # Si otro aviso trae ese mismo rojo mañana, por el mismo peligro, la frase es cierta y se queda.
    other = zoned({"20": 1}, num=471, tomorrow={"20": 3})
    kept = build([zoned({"20": 1, "24": 3}), other], down, [fix], hours=3)
    assert drops(kept, down["edition"]) == ["Piura: amarillo; llega a rojo desde mié 11 nov, 00:00."] and marked(kept, down["edition"]) == []


def test_a_rise_goes_in_the_line_of_the_warning_that_gives_that_level_there():
    """«Sube a rojo: aviso N° 470 (sube a rojo: Tumbes)», con el 470 en amarillo en Tumbes: el rojo de Tumbes era del 462, y al corregirlo
    esa frase quedaba igual."""
    first = build([zoned({"24": 2}), zoned({"02": 2, "24": 1}, **HUAICO)], build([]), hours=1)
    both = build([zoned({"24": 3}), zoned({"02": 3, "24": 1}, **HUAICO)], first, hours=2)
    lines = {c["key"][-3:]: c["text"] for c in both["changes"] if c.get("key")}
    assert "(sube a rojo: Tumbes)" in lines["462"] and "(sube a rojo: Áncash)" in lines["470"]
    only = build([zoned({"24": 3, "20": 3}), zoned({"02": 3, "24": 1}, **HUAICO)], build([zoned({"24": 1, "20": 3}), zoned({"02": 2, "24": 1}, **HUAICO)], build([]), hours=1), hours=2)
    assert "Tumbes sube de amarillo a rojo: lluvias intensas y huaicos y activación de quebradas." in texts(only, 3)


def test_a_corrected_line_keeps_the_level_there_was_before_it(sent):
    """n8n cuenta desde ahí lo que subió de verdad bajo el error (``movesIn`` en n8n/lib/boletin.js)."""
    fixed = build([aviso(rank=1)], sent, [row()], hours=3)
    gone = build([], sent, [row(lugares=table(d20=C.NOTHING, d24=C.NOTHING))], hours=3)
    assert [c["moves"] for d in (fixed, gone) for c in marked(d)] == [{"20": [-1, 3], "24": [-1, 3]}] * 2
    # También una subida suelta, que no iba en la línea de ningún aviso; de una baja no hace falta: quien no la leyó no bajó.
    up = build([zoned({"24": 3, "20": 2})], build([zoned({"24": 3, "20": 1})], build([]), hours=1), hours=2)
    rise = {"20": place(decia="naranja", dice="amarillo", edicion=3, fecha=up["editionAt"], enviado=up["editionAt"])}
    (c,) = marked(build([zoned({"24": 3, "20": 1})], up, [row(hasta=up["editionAt"], lugares=rise)], hours=3), 3)
    assert (c["tier"], c["moves"]) == (C.TIER, {"20": [1, 2]})
    down = build([aviso(rank=1)], build([aviso(rank=1)], sent, hours=3), [row()], hours=5)
    assert marked(down, 3) and not [c for c in marked(down, 3) if "moves" in c]


def test_a_cancelled_warning_gave_no_level_before_the_drop(sent):
    """Un rojo cancelado sigue en la lista de avisos, pero ya no pintaba el departamento."""
    gone = aviso(deps=("20",), aviso={"num": 470, "year": 2026, "cancelled": True}, **{**HUAICO, "num": 470})
    before = build([aviso(rank=2, deps=("20",)), gone], build([aviso(rank=2, deps=("20",)), aviso(deps=("20",), **HUAICO)], sent, hours=2), hours=3)
    (c,) = [c for c in build([aviso(rank=1, deps=("20",)), gone], before, hours=4)["changes"] if c["rule"] == "departamento-baja"]
    assert c["was"] == {KEY: [2, 2]}


def closed(item, mark="cancelled"):
    """El aviso, cancelado o reemplazado por el SENAMHI: sigue en la lista del sitio y ya no pinta nada."""
    return {**item, "aviso": {**item["aviso"], mark: True}}


def closing(doc, edition):
    """Lo que va después del nombre del aviso que terminó: «(Piura baja a amarillo)…»."""
    (c,) = [c for r in doc["recent"] if r["edition"] == edition for c in r["changes"] if c["rule"] in B.ENDS]
    return c["text"].split("(SENAMHI)")[1].strip()


def test_a_wrong_red_leaves_the_line_of_the_warning_that_ended(tmp_path, listed):
    """«Reemplazado por otro aviso: el 462 (Piura baja a amarillo y llega a rojo desde mañana)», con el rojo del 470 mal leído: la corrección
    del 470 no tocaba la línea del 462, y salía en el resumen siguiente."""
    before = build([aviso()], build([]), hours=1)
    old, new = closed(aviso(), "replaced"), zoned({"20": 1, "24": 1}, tomorrow={"20": 3, "24": 1}, **HUAICO)
    wrong = build([old, new], before, hours=2)
    coming = "(Piura baja a amarillo y llega a rojo desde mié 11 nov, 00:00; Tumbes baja a amarillo)."
    assert closing(wrong, 3) == coming
    assert [s.ranks for s in C.announced(wrong) if s.change["rule"] == "departamento-baja" and s.keys == ["senamhi-aviso-2026-470"]] == [{"20": 1}, {"20": 3}, {"24": 1}]
    assert run(wrong, tmp_path, "senamhi-aviso-2026-470", "--dice", "20=amarillo", *LINK, "--escribir") == 0
    (fix,) = json.loads(listed.read_text(encoding="utf-8"))["correcciones"]
    doubt = {**fix, "motivo": "", "lugares": {"20": {**fix["lugares"]["20"], "dice": C.UNKNOWN}}}
    open_ = build([old, new], wrong, [doubt], hours=3)
    assert closing(open_, 3) == coming + " Sin confirmar: el nivel rojo de Piura; trátelo como vigente."
    right = zoned({"20": 1, "24": 1}, **HUAICO)
    done = build([old, right], wrong, [fix], hours=3)
    assert closing(done, 3) == "(Piura baja a amarillo; Tumbes baja a amarillo)."
    # Retirada la duda, la frase vuelve a ser la de antes.
    done = build([old, right], open_, [doubt, {**fix, "id": fix["id"] + "-2"}], hours=4)
    assert closing(done, 3) == "(Piura baja a amarillo; Tumbes baja a amarillo)."


def test_a_place_that_never_had_the_level_does_not_drop_with_the_warning(sent):
    """El 462 no decía nada de Piura, y después el SENAMHI lo canceló: Piura no bajó de ningún nivel."""
    fix = row(lugares={"20": place(dice=C.NOTHING), "24": place(dice="rojo")})
    # Se cancela en la misma edición que lo corrige, o en una anterior.
    same = build([closed(aviso())], sent, [fix], hours=3)
    assert closing(same, 3) == "(Tumbes baja a sin avisos)."
    gone = build([closed(aviso())], sent, hours=3)
    assert closing(gone, 3) == "(Piura baja a sin avisos; Tumbes baja a sin avisos)."
    told = build([closed(aviso())], gone, [{**fix, "hasta": "2026-11-10T16:30:00+00:00"}], hours=5)
    assert closing(told, 3) == "(Tumbes baja a sin avisos)."
    (line,) = [c for r in told["recent"] if r["edition"] == 3 for c in r["changes"]]
    assert (line["folded"], line["moves"]) == (["24"], {"24": [3, -1]})
    both = build([closed(aviso())], gone, [{**row(lugares=table(d20=C.NOTHING, d24=C.NOTHING)), "hasta": "2026-11-10T16:30:00+00:00"}], hours=5)
    assert closing(both, 3) == "."


def test_a_drop_taken_out_of_the_closing_line_was_still_said(sent):
    """El 470 daba amarillo en Piura y el 462, rojo por error. Al corregir el 462, «Piura baja a amarillo» sale de la línea, pero esa edición
    lo dijo: si el amarillo también estaba mal, la corrección del 470 cuenta con ella."""
    yellow = zoned({"20": 1}, **HUAICO)
    wrong = build([closed(aviso()), yellow], build([aviso(), yellow], build([]), hours=1), hours=2)
    assert closing(wrong, 3) == "(Piura baja a amarillo; Tumbes baja a sin avisos)."
    done = build([closed(aviso()), yellow], wrong, [row(hasta=wrong["editionAt"], lugares=table(d20=C.NOTHING))], hours=3)
    assert closing(done, 3) == "(Tumbes baja a sin avisos)."
    assert [s.ranks for s in C.announced(done) if s.edition == 3 and "senamhi-aviso-2026-470" in s.keys] == [{"20": 1}]


def test_a_warning_that_is_back_stays_important_if_a_place_really_went_up(sent):
    """«Vuelve a regir» va en el resumen, salvo que suba algún departamento. Al corregir Piura, la línea perdía el rojo cierto de Tumbes."""
    gone = build([closed(aviso())], sent, hours=2)
    back = build([aviso()], gone, hours=3)
    assert [(c["tier"], c["folded"]) for c in back["changes"]] == [("inmediata", ["20", "24"])]
    at = back["editionAt"]
    fix = lambda **says: row(hasta=at, lugares={d: place(dice=w, edicion=4, fecha=at, enviado=at) for d, w in says.items()})  # noqa: E731
    one = build([zoned({"20": 1, "24": 3})], back, [fix(**{"20": "amarillo"})], hours=4)
    assert [(c["tier"], c["text"].split(":")[0]) for c in marked(one, 4)] == [("inmediata", "Vuelve a regir el aviso rojo del SENAMHI")]
    none = build([aviso(rank=1)], back, [fix(**{"20": "amarillo", "24": "amarillo"})], hours=4)
    assert [(c["tier"], c["text"].split(":")[0]) for c in marked(none, 4)] == [("resumen", "Vuelve a regir el aviso amarillo del SENAMHI")]


def test_a_corrected_rise_does_not_make_the_warning_new():
    """El 462 ya era naranja en Piura, se leyó rojo y se corrigió. Con «aviso-nuevo» en esa línea, n8n creía que el aviso salió y terminó entre
    dos correos, y callaba su cancelación (``passed``)."""
    orange = zoned({"20": 2})
    wrong = build([zoned({"20": 3})], build([orange], build([]), hours=1), hours=2)
    fix = row(hasta=wrong["editionAt"], lugares={"20": place(dice="naranja", edicion=3, fecha=wrong["editionAt"], enviado=wrong["editionAt"])})
    done = build([orange], wrong, [fix], hours=3)
    assert [(c["rule"], c["rank"]) for c in marked(done, 3)] == [("aviso-sube", 2)]


def test_a_warning_that_is_back_at_the_level_of_another_one_is_not_important(sent):
    """Piura seguía en naranja por el 470. El 462 volvió en rojo por error, y era naranja: Piura no subió."""
    orange = aviso(rank=2, deps=("20",), **HUAICO)
    back = build([aviso(), orange], build([closed(aviso()), orange], sent, hours=2), hours=3)
    at = back["editionAt"]
    fix = row(hasta=at, lugares={d: place(dice=w, edicion=4, fecha=at, enviado=at) for d, w in {"20": "naranja", "24": "amarillo"}.items()})
    done = build([zoned({"20": 2, "24": 1}), orange], back, [fix], hours=4)
    assert [(c["tier"], c["text"].split(":")[0]) for c in marked(done, 4)] == [("resumen", "Vuelve a regir el aviso naranja del SENAMHI")]


def test_the_correction_line_names_every_place_its_mail_talks_about(sent):
    """n8n cuenta desde ahí lo que cambie en cada uno, aunque la corrección ya no esté (``pendingChanges``)."""
    first, second = row(lugares=table(d20="amarillo")), row(id="2026-11-10-aviso-462-2", lugares=table(d20="amarillo", d24="amarillo"))
    one = build([zoned({"20": 1, "24": 3})], sent, [first], hours=3)
    two = build([aviso(rank=1)], one, [first, second], hours=5)
    assert [(c["deps"], c["table"]) for d in (one, two) for c in d["changes"] if c["rule"] == "correccion"] == [(["20"], ["20"]), (["24"], ["20", "24"])]


def test_a_true_yellow_that_ends_with_the_error_is_told(sent):
    """El aviso era amarillo, y terminó: antes se callaba, porque la baja empezaba en el rojo equivocado."""
    done = build([], sent, [row()], hours=3)
    assert drops(done, 3) == ["Piura baja de amarillo a sin avisos.", "Tumbes baja de amarillo a sin avisos."]
    never = build([], sent, [row(lugares=table(d20=C.NOTHING, d24=C.NOTHING))], hours=3)
    assert drops(never, 3) == []


def test_a_drop_from_a_true_red_stays_when_another_warning_is_corrected(sent):
    """Dos rojos en Piura, uno mal leído. Terminan los dos: la baja desde el rojo es cierta."""
    both = build([aviso(), aviso(deps=("20",), **HUAICO)], sent, hours=2)
    over = build([], both, hours=3)
    told = build([], over, [row(hasta=over["editionAt"])], hours=5)
    assert drops(told, over["edition"]) == ["Piura baja de rojo a sin avisos.", "Tumbes baja de amarillo a sin avisos."]


def test_the_level_before_is_the_one_of_that_day():
    """Hoy rojo por error y amarillo de verdad; mañana, rojo de verdad por otro aviso. «Baja de rojo» sigue siendo falso."""
    later = zoned({"20": 1}, tomorrow={"20": 3}, **HUAICO)
    wrong = build([aviso(deps=("20",)), later], build([]), hours=1)
    assert C._level_of([[1, 3], [1, 1]]) == 1 and C._level_of([[0, 3], [-1, -1]]) == 3 and C._level_of([]) == -1
    fixed = build([aviso(rank=1, deps=("20",)), later], wrong, [row(lugares=table(d20="amarillo"))], hours=3)
    assert drops(fixed, 3) == []


def test_two_wrong_warnings_corrected_in_two_publications_never_drop(sent):
    """Dos avisos mal leídos en rojo. La baja salió con la corrección del primero, y decía «de rojo» por el segundo; al corregir el
    segundo, el primero ya no contaba."""
    both = build([aviso(), aviso(deps=("20",), **HUAICO)], sent, hours=2)
    one = build([aviso(rank=1), aviso(rank=1, deps=("20",), **HUAICO)], both, [row()], hours=3)
    assert "Piura baja de rojo a amarillo." in drops(one, one["edition"])
    other = row(id="2026-11-10-aviso-470", clave="senamhi-aviso-2026-470", hasta=both["editionAt"], lugares={"20": place(edicion=3, fecha=both["editionAt"], enviado=both["editionAt"])})
    two = build([aviso(rank=1), aviso(rank=1, deps=("20",), **HUAICO)], one, [row(), other], hours=5)
    assert drops(two, one["edition"]) == ["Corregido después: decía «Piura baja de rojo a amarillo»."]


def test_a_drop_from_before_the_error_stays(sent):
    """El rojo de la edición 2 era cierto y bajó. Lo equivocado es el rojo de la 4."""
    down = build([aviso(rank=1)], sent, hours=2)
    wrong = build([aviso()], down, hours=3)
    at = wrong["editionAt"]
    fix = row(hasta=at, lugares={d: place(edicion=4, fecha=at, enviado=at) for d in ("20", "24")})
    assert drops(build([aviso(rank=1)], wrong, [fix], hours=5), 3)[0] == "Piura baja de rojo a amarillo."


def test_an_edition_that_did_not_keep_the_levels_before_a_drop(sent):
    """Las ediciones de antes de que hubiera correcciones no traen ``was``: cuenta el nivel del aviso que se corrige."""
    fixed = build([aviso(rank=1)], sent, hours=3)
    for c in fixed["recent"][0]["changes"]:
        c.pop("was", None)
    assert drops(build([aviso(rank=1)], fixed, [row(hasta=fixed["editionAt"])], hours=5), 3)[0].startswith("Corregido después: ")
    ended = build([], sent, hours=3)
    for c in ended["recent"][0]["changes"]:
        c.pop("was", None)
    assert drops(build([], ended, [row(hasta=ended["editionAt"])], hours=5), 3)[0] == "Piura baja de amarillo a sin avisos."


# --- Una corrección que se quedó vieja antes de salir ------------------------------------------------------------------
ORANGE = {"lugares": {d: place(decia="naranja") for d in ("20", "24")}}


@pytest.fixture()
def raised():
    """La 2 dijo naranja y era amarillo; se escribió la corrección, y antes de publicarla la 3 dijo rojo."""
    orange = build([aviso(rank=2)], build([]), hours=1)
    return orange, build([aviso()], orange, hours=2)


def test_a_correction_written_before_a_worse_level_waits_to_be_written_again(raised, tmp_path, listed):
    """Salía «dijimos nivel naranja» a quien había recibido un rojo."""
    orange, red = raised
    first = write(orange, tmp_path, listed, "20=amarillo", "24=amarillo")
    held = build([aviso(rank=1)], red, [first], hours=4)
    assert (held["corrections"], held["correctionsHeld"], held["correctionsStale"]) == ([], [first["id"]], [first["id"]])
    second = write(held, tmp_path, listed, "20=amarillo", "24=amarillo")
    assert {(p["decia"], p["edicion"], p["fecha"], p["enviado"]) for p in second["lugares"].values()} == {("rojo", 3, red["editionAt"], orange["editionAt"])}
    done = build([aviso(rank=1)], held, [first, second], hours=6)
    assert (ids(done), done["correctionsHeld"], done["correctionsStale"]) == ([second["id"]], [], [])
    # La primera no sale nunca, tampoco cuando la segunda se retira porque el aviso volvió a rojo de verdad.
    back = build([aviso()], done, [first, second], hours=8)
    assert (ids(back), back["correctionsHeld"], back["state"]["corrections"]) == ([], [], [second["id"]])


def test_a_worse_level_after_the_correction_was_published_does_not_hold_it(raised):
    orange, _ = raised
    fix = row(**ORANGE)
    told = build([aviso(rank=1)], orange, [fix], hours=3)
    assert ids(told) == [fix["id"]]
    up = build([zoned({"20": 1, "24": 3})], told, [fix], hours=5)
    assert (ids(up), up["correctionsStale"], deps(up)) == ([fix["id"]], [], ["20"])


@pytest.mark.parametrize("change, held", [({}, False), ({"importante": False}, True), ({"importante": False, "dice": "rojo"}, False), ({"importante": False, "dice": C.UNKNOWN}, True)],
                         ids=["ya-era-importante", "error", "correcto", "duda"])
def test_the_same_level_said_again_as_important_also_counts(sent, change, held):
    """«Piura sube a rojo» sale también a quien pidió solo los importantes; la corrección, escrita antes, no les tocaba."""
    fix = row(hasta=sent["editionAt"], lugares={"20": place(**change)})
    fix["motivo"] = "lectura" if C.places(fix)[0].kind == "error" else ""
    again = build([zoned({"20": 3, "24": 3, "02": 1})], build([zoned({"24": 3})], sent, hours=2), hours=3)
    assert [c["dep"] for c in again["changes"] if c["rule"] == "departamento-sube" and c["tier"] == "inmediata"] == ["20"]
    now = build([zoned({"20": 3 if change.get("dice") else 1, "24": 3})], again, [fix], hours=5)
    assert bool(now["correctionsStale"]) is held and (ids(now) == []) is held


def test_a_drop_that_reached_who_asked_only_for_the_important_ones_counts(tmp_path, listed):
    """«Piura baja de rojo a amarillo» va en el correo de un cambio importante de Piura, y el amarillo también estaba mal."""
    red = build([aviso(deps=("20",), **HUAICO)], build([]), hours=1)
    wrong = build([aviso(rank=1, deps=("20",))], red, hours=2)
    assert drops(wrong, 3) == ["Piura baja de rojo a amarillo."]
    assert write(wrong, tmp_path, listed, "20=ninguno")["lugares"]["20"]["importante"] is True


def test_what_the_writer_had_in_sight_does_not_hold_it(sent):
    """Con la fecha de la última edición a la vista en ``hasta``, lo que ella dijo ya se tuvo en cuenta."""
    low = row(hasta=sent["editionAt"], lugares={d: place(decia="naranja") for d in ("20", "24")})
    assert ids(build([aviso(rank=1)], sent, [low], hours=3)) == [low["id"]]


def test_a_worse_level_of_another_place_does_not_hold_it(raised):
    _, red = raised
    only = build([zoned({"20": 1, "24": 3})], red, [row(lugares={"24": place(decia="rojo", dice="rojo")}, motivo="")], hours=4)
    assert only["correctionsStale"] == [] and deps(only) == ["24"]


def test_a_worse_level_of_another_warning_does_not_hold_it(raised):
    """Otro aviso, rojo de verdad, salió después de escribir la corrección: no es lo que ella cuenta."""
    orange, _ = raised
    red = build([aviso(rank=2), aviso(**HUAICO)], orange, hours=2)
    now = build([aviso(rank=1), aviso(**HUAICO)], red, [row(**ORANGE, hasta=orange["editionAt"])], hours=4)
    assert now["correctionsStale"] == [] and ids(now) == [row()["id"]]


@pytest.mark.parametrize("before, after, worse", [(1, 1, False), (1, 2, True), (3, 1, False)], ids=["otra-vez-en-un-resumen", "ahora-importante", "el-nivel-bueno-como-importante"])
def test_what_makes_a_correction_old(before, after, worse):
    """``before``: el nivel que dijimos en un resumen; el aviso no decía ninguno, o decía amarillo."""
    says = C.NOTHING if before == 1 else "amarillo"
    p = C.places(row(lugares={"20": place(decia=T.COLORS[before], dice=says, importante=False)}))[0]
    s = C.Said(3, NOW, [KEY], {"20": after}, {"tier": "inmediata" if (before, after) != (1, 1) else "resumen", "rule": "aviso-sube"})
    assert C._worse(p, s) is worse


def test_the_command_asks_for_the_places_that_got_worse(raised, tmp_path, listed):
    """Copiar Tumbes como estaba lo dejaba en «dijimos naranja», con la fecha nueva, y ya nadie lo veía."""
    orange, red = raised
    first = write(orange, tmp_path, listed, "20=amarillo", "24=amarillo")
    with pytest.raises(SystemExit, match=r"dijimos más en 24 \(Tumbes\).*24=…"):
        run(red, tmp_path, KEY, "--dice", "20=amarillo", *LINK)
    # Si la primera ya se publicó, lo que subió después puede ser cierto: se copia.
    told = build([aviso(rank=1)], orange, [first], hours=3)
    second = write(build([aviso()], told, [first], hours=5), tmp_path, listed, "20=amarillo")
    assert second["lugares"]["24"] == first["lugares"]["24"]


def test_a_confirmed_level_with_a_worse_one_after_is_an_error_and_the_command_says_so(raised, tmp_path, listed, capsys):
    """Naranja en duda, después rojo. Si el aviso decía naranja, lo que estuvo mal es el rojo: «es correcto» lo dejaba sin corregir."""
    orange, _ = raised
    first = write(orange, tmp_path, listed, "20=sin-confirmar")
    doubt = build([aviso(rank=2)], orange, [first], hours=2)
    red = build([aviso()], doubt, [first], hours=3)
    capsys.readouterr()
    p = write(red, tmp_path, listed, "20=naranja")["lugares"]["20"]
    # A quien solo recibió el naranja con la duda también le toca saber en qué quedó.
    assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("rojo", "naranja", red["edition"], orange["editionAt"])
    assert "OJO: después de la corrección anterior dijimos rojo en 20 (Piura)" in capsys.readouterr().out
    # Si el rojo fue cierto y el aviso bajó, solo se confirma el naranja.
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": [first]}), encoding="utf-8")
    p = write(red, tmp_path, listed, "20=naranja", more=("--decia", "20=naranja"))["lugares"]["20"]
    assert (p["decia"], p["dice"], p["edicion"], p["fecha"]) == ("naranja", "naranja", 2, orange["editionAt"])
    assert "OJO: después" not in capsys.readouterr().out


def test_the_level_that_was_wrong_can_be_the_lower_one(raised, tmp_path, listed):
    """El rojo de la 3 fue cierto, el aviso bajó a amarillo y la 4 dijo naranja: «dijimos rojo y decía amarillo» llama error al rojo."""
    wrong = build([aviso(rank=2)], build([aviso()], build([]), hours=1), hours=3)
    assert write(wrong, tmp_path, listed, "20=amarillo")["lugares"]["20"]["decia"] == "rojo"
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": []}), encoding="utf-8")
    p = write(wrong, tmp_path, listed, "20=amarillo", more=("--decia", "20=naranja"))["lugares"]["20"]
    assert (p["decia"], p["edicion"], p["enviado"]) == ("naranja", 3, wrong["editionAt"])
    # Al repetir la orden, por otro departamento o porque decía todavía menos, el rojo de la 2 sigue siendo cierto.
    for says in ("amarillo", C.NOTHING):
        p = write(wrong, tmp_path, listed, f"20={says}", "24=amarillo")["lugares"]["20"]
        assert (p["decia"], p["dice"], p["edicion"], p["enviado"]) == ("naranja", says, 3, wrong["editionAt"])
    with pytest.raises(SystemExit, match="--decia 20=ninguno: es CÓDIGO=NIVEL"):
        run(wrong, tmp_path, KEY, "--dice", "20=amarillo", "--decia", "20=ninguno", *LINK)


def test_the_log_says_why_a_correction_waits(raised, sent):
    log = O.EventLog()
    stale = build([aviso(rank=1)], raised[1], [row(**ORANGE)], hours=4)
    unfixed = build([aviso()], sent, [row()], hours=4)
    for doc in (stale, unfixed):
        O.warn_held_corrections(log, doc)
    assert [(e.code, e.severity) for e in log.events] == [("correccion-vieja", "error"), ("correccion-sin-arreglo", "error")]


# --- Lo que el correo dice del aviso que corrige --------------------------------------------------------------------
def test_the_other_departments_are_not_declared_right_while_another_correction_waits(sent):
    """«En los demás departamentos de ese aviso no encontramos error», con la corrección de Tumbes esperando a que se arregle el dato."""
    both = [row(**HALF), row()]
    alone = build([zoned({"20": 1, "24": 3})], sent, both[:1], hours=3)
    assert "En los demás departamentos de ese aviso no encontramos error." in alone["corrections"][0]["paragraphs"]
    waiting = build([zoned({"20": 1, "24": 3})], sent, both, hours=3)
    assert waiting["correctionsHeld"] and "no encontramos error" not in mail(waiting)[1]
    # La que espera es de otro aviso: de este sí se revisaron todos.
    other = row(id="2026-11-10-aviso-470", clave="senamhi-aviso-2026-470")
    apart = build([zoned({"20": 1, "24": 3}), aviso(**HUAICO)], build([aviso(), aviso(**HUAICO)], sent, hours=2), [both[0], other], hours=3)
    assert apart["correctionsHeld"] == [other["id"]] and "no encontramos error" in mail(apart)[1]


def test_a_level_that_was_right_and_fell_later_is_confirmed_as_past(sent, tmp_path, listed):
    """«Al revisarlo, el aviso que corregimos decía rojo ahí»: no se corrigió nada, y al revisarlo ya decía menos."""
    doubt = write(sent, tmp_path, listed, "20=sin-confirmar")
    low = build([zoned({"20": 1, "24": 3})], build([aviso()], sent, [doubt], hours=3), [doubt], hours=5)
    right = write(low, tmp_path, listed, "20=rojo")
    (now,) = build([zoned({"20": 1, "24": 3})], low, [doubt, right], hours=7)["corrections"][0]["inForce"]
    assert now["text"].endswith(" El aviso sí llegó a rojo ahí. Si su página todavía lo dice, siga ese nivel.")


def test_the_mail_says_the_level_we_checked_if_the_site_shows_less(sent, tmp_path, listed, capsys):
    """El arreglo dejó Piura en amarillo y el aviso decía naranja: «Piura, amarillo» era lo último que leía."""
    fix = row(lugares=table(d20="naranja", d24="amarillo"))
    notes = {f["dep"]: f["text"] for f in build([aviso(rank=1)], sent, [fix], hours=3)["corrections"][0]["inForce"]}
    assert notes["20"].endswith(" Al revisarlo, el aviso que corregimos decía naranja ahí. Si su página todavía lo dice, siga ese nivel.")
    assert "Al revisarlo" not in notes["24"]
    write(build([zoned({"20": 1, "24": 1})], sent, hours=3), tmp_path, listed, "20=naranja", "24=amarillo")
    assert "con menos nivel que el que usted da en 20 (Piura). " in capsys.readouterr().out
    # Si el aviso ya no está en el sitio, puede haber terminado, o faltar.
    gone = "OJO: el sitio ya no muestra ese aviso, y usted da un nivel en 20 (Piura). Si todavía rige, arregle también eso."
    assert run(build([], sent, hours=3), tmp_path, KEY, "--dice", "20=naranja", "24=ninguno", *LINK) == 0
    out = capsys.readouterr().out
    assert gone in out and "con menos nivel" not in out
    assert run(sent, tmp_path, KEY, "--dice", "20=naranja", *LINK) == 0 and "ya no muestra" not in capsys.readouterr().out


def test_a_confirmed_red_that_the_site_no_longer_shows_is_noticed(sent, tmp_path, listed, capsys):
    """Primero «no decía nada»: el sitio quitó el aviso. Después resultó cierto, y el correo confirmaba un rojo que el sitio no tiene."""
    first = write(sent, tmp_path, listed, "20=ninguno", "24=ninguno")
    fixed = build([], sent, [first], hours=3)
    capsys.readouterr()
    assert run(fixed, tmp_path, KEY, "--dice", "20=rojo", "24=naranja", *LINK) == 0
    assert "y usted da un nivel en 20 (Piura) y 24 (Tumbes). Si todavía rige" in capsys.readouterr().out


def test_a_confirmation_after_a_wrong_correction_says_so(sent):
    """«Es correcto», sin más, a quien dos horas antes leyó que ese rojo fue un error."""
    wrong = row()
    fixed = build([aviso(rank=1)], sent, [wrong], hours=3)
    right = row(id="2026-11-10-aviso-462-2", motivo="lectura", lugares={"20": place(dice="rojo"), "24": place()})
    done = build([zoned({"20": 3, "24": 1})], fixed, [wrong, right], hours=5)
    assert "Piura: en el Boletín N° 2, del mar 10 nov, dijimos nivel rojo, y es correcto: nuestra corrección anterior estaba mal." in mail(done)[1]
    later = build([zoned({"20": 3, "24": 1})], build([zoned({"20": 3, "24": 1})], done, [wrong, right], hours=7), [wrong, right], hours=9)
    assert "estaba mal" in mail(later)[1] and later["state"]["corrections"] == [wrong["id"], right["id"]]
    # Una que nunca salió no le dijo nada a nadie.
    unseen = build([zoned({"20": 3, "24": 1})], sent, [wrong, right], hours=5)
    assert ids(unseen) == [right["id"]] and "estaba mal" not in mail(unseen)[1]
    # Una duda que se confirma no tuvo ninguna corrección equivocada.
    sure = build([aviso()], build([aviso()], sent, [row(**DOUBT)], hours=3), [row(**DOUBT), row(motivo="", lugares=table(d20="rojo", d24="rojo"))], hours=5)
    assert "y es correcto." in mail(sure)[1] and "estaba mal" not in mail(sure)[1]


def test_a_warning_that_got_its_maps_later_keeps_what_the_mail_said(sent, tmp_path, listed):
    """La edición 2 dijo rojo en los dos, sin mapas. Con los mapas, Piura queda en amarillo: la orden leía «dijimos amarillo»."""
    # En una edición de antes de guardar los niveles, con el aviso igual, el de cada lugar es el de los mapas.
    old = build([zoned({"20": 1, "24": 3})], build([]), hours=1)
    del old["recent"][0]["changes"][0]["depRanks"]
    with pytest.raises(SystemExit, match="dijimos amarillo, menos que naranja"):
        run(old, tmp_path, KEY, "--dice", "20=naranja", *LINK)
    changed = build([zoned({"20": 1, "24": 2})], copy.deepcopy(sent), hours=3)
    del changed["recent"][1]["changes"][0]["depRanks"]
    assert write(changed, tmp_path, listed, "20=amarillo")["lugares"]["20"]["decia"] == "rojo"
    # Ahora se guardan. Con Tumbes todavía en rojo, la orden escribía «en Piura dijimos nivel amarillo, y es correcto» a quien leyó rojo.
    listed.write_text(json.dumps({"schema": C.SCHEMA, "correcciones": []}), encoding="utf-8")
    same = build([zoned({"20": 1, "24": 3})], sent, hours=3)
    assert write(same, tmp_path, listed, "20=amarillo")["lugares"]["20"]["decia"] == "rojo"


def _linked(num, rank=3, **k):
    return aviso(rank, ("20",), num, url=f"https://www.senamhi.gob.pe/?aviso={num}", **k)


def _links(doc, rule):
    return [(c["text"], c.get("url")) for e in doc["recent"] for c in e["changes"] if c["rule"] == rule]


def test_a_rise_that_was_true_does_not_link_the_warning_that_was_wrong():
    """El 462 era amarillo; el 470, rojo de verdad: «Piura sube a rojo» sigue y lleva al 470."""
    soon = {"valid": {"from": "2026-11-10T17:00:00Z", "until": "2026-11-14T04:59:00Z"}}
    low, right = _linked(400, 1), _linked(470, **soon)
    before = build([low, _linked(462, **soon, date="2026-11-10T11:00:00Z"), right], hours=0)
    sent = build([low, _linked(462, **soon, date="2026-11-10T11:00:00Z"), right], before, hours=3)
    assert _links(sent, "departamento-sube")[0][1].endswith("462")
    fix = row(lugares={"20": place(fecha=sent["editionAt"], enviado=sent["editionAt"])}, hasta=sent["editionAt"],
              revisado=(NOW + timedelta(hours=4)).isoformat())
    fixed = build([low, _linked(462, 1, **soon, date="2026-11-10T11:00:00Z"), right], sent, [fix], hours=5)
    assert _links(fixed, "departamento-sube") == [("Piura sube de amarillo a rojo: lluvias intensas.", "https://www.senamhi.gob.pe/?aviso=470")]


def test_a_line_that_is_written_again_keeps_its_link():
    sent = build([_linked(462)], build([]), hours=1)
    fix = row(lugares={"20": place(fecha=sent["editionAt"], enviado=sent["editionAt"])}, hasta=sent["editionAt"],
              revisado=(NOW + timedelta(hours=2)).isoformat())
    fixed = build([_linked(462, 1)], sent, [fix], hours=3)
    (text, url), = _links(fixed, "aviso-nuevo")
    assert text.startswith("Nuevo aviso amarillo") and url.endswith("462")
