"""Sincroniza las incidencias de una corrida con issues de GitHub.

Cada incidencia relevante de ``run-report.json`` (avisos, errores y
críticos, salvo los esperados) se agrupa por su huella (fuente + etapa +
código). Por cada huella:

* si no hay un issue abierto, se crea uno con la etiqueta
  ``incidente-datos`` y la huella en un comentario HTML oculto;
* si ya existe, se actualiza su cuerpo (última vez vista, número de
  corridas) sin añadir comentarios, para no generar ruido;
* los issues abiertos cuya huella ya no aparece se cierran con un
  comentario que indica la corrida en que dejó de ocurrir;
* salvo los de ``STICKY`` (un cambio de formato o una historia reescrita): que ya no aparezca no
  dice que los valores estén bien, así que se comentan una sola vez (marca
  oculta ``enso-gone`` en el cuerpo) y los cierra una persona. Si vuelve a
  aparecer con el issue aún abierto, se comenta (editar el cuerpo no le
  avisa a nadie) y esa corrida el cuerpo lleva la marca ``enso-again``.

Una incidencia revisada se reconoce cerrando su issue como «no planeado» (*Close as not planned*): mientras
el detalle sea el mismo (marca oculta ``enso-msg``, el sha256 de los mensajes), la corrida no abre otro y solo
anota en el cuerpo del cerrado cuántas veces la vio. Si el detalle cambia (otros valores, otra cantidad de
avisos), el mismo issue se reabre con un comentario que muestra el detalle nuevo. Un issue cerrado como
«completado» no reconoce nada: si la incidencia vuelve, se abre uno nuevo, como siempre. Así un aviso
conocido y explicado (la errata del ICEN del informe del ENFEN, #116) deja de pedir atención cada día sin
que una incidencia distinta con el mismo código quede callada.

Un informe de hace más de ``OLD_REPORT`` no se sincroniza: es el de una publicación anterior que alguien volvió a desplegar
(docs/operaciones.md, «Volver a una publicación anterior»), y cerraría como resueltas las incidencias que se abrieron después.

Con ``--dry-run`` solo lee los issues abiertos e imprime lo que haría.

Uso (en GitHub Actions):
    GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/repo \\
    python -m tools.sync_issues --report public/data/run-report.json --run-url URL
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

LABEL = "incidente-datos"
#: Una corrida normal sincroniza su informe unos minutos después de escribirlo; con cola de máquinas, hasta un par de horas.
OLD_REPORT = timedelta(hours=4)
#: Incidencias esperadas que no requieren seguimiento.
IGNORE = {"archive-channel", "carried-forward", "probe-found"}
#: Incidencias que no se cierran solas: alguien tiene que revisar los valores publicados.
STICKY = {"format-drift", "history-rewritten", "series-shrunk", "series-regressed", "series-missing"}
#: Cómo se nombra cada una en el issue. Las de ``enso.drift`` comparan con la publicación anterior: aparecen solo el
#: día del cambio y al día siguiente la base ya es el dato nuevo, así que «ya no se detectó» no dice nada.
NOUN = {"format-drift": "El cambio de formato", "history-rewritten": "La reescritura del histórico",
        "series-shrunk": "El recorte de la serie", "series-regressed": "El retroceso del último dato",
        "series-missing": "La serie que faltaba"}
ONE_SHOT = {"history-rewritten", "series-shrunk", "series-regressed", "series-missing"}
FP_RE = re.compile(r"<!-- enso-fp:([0-9a-f]+) -->")
COUNT_RE = re.compile(r"<!-- enso-count:(\d+) -->")
CODE_RE = re.compile(r"\*\*Código:\*\* `([^`]+)`")
GONE = "<!-- enso-gone -->"
MSG_RE = re.compile(r"<!-- enso-msg:([0-9a-f]+) -->")
AGAIN_RE = re.compile(r"\n?<!-- enso-again:[^ ]* -->")


def relevant(events: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for e in events:
        if e["severity"] == "info" or e["code"] in IGNORE:
            continue
        out.setdefault(e["fingerprint"], []).append(e)
    return out


def msg_hash(evs: list[dict]) -> str:
    """Huella del detalle (los mensajes que muestra el issue): cambia si cambian los valores o lo afectado."""
    return hashlib.sha256("\n".join(sorted(x["message"] for x in evs[:5])).encode("utf-8")).hexdigest()[:16]


def body_for(fp: str, evs: list[dict], pub: str, run_url: str, count: int, first_seen: str, again: bool = False) -> str:
    e = evs[0]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"**Fuente:** `{e['source']}` · **Etapa:** `{e['stage']}` · **Código:** `{e['code']}` · **Severidad:** {e['severity']}",
        "",
        "**Detalle de la última corrida:**",
        "",
        *[f"> {x['message']}" for x in evs[:5]],
        "",
        f"- Primera vez: {first_seen}",
        f"- Última vez: {now} (publicación `{pub}`)",
        f"- Corridas con esta incidencia: {count}",
        f"- Corrida: {run_url}" if run_url else "",
        "",
        (f"Este issue lo abre automáticamente el flujo diario. {NOUN.get(e['code'], 'Esta incidencia')} no se cierra "
         "solo: ciérrelo después de revisar que los valores publicados sean coherentes." if e["code"] in STICKY else
         "Este issue lo abre y cierra automáticamente el flujo diario. Se cierra solo cuando la incidencia deja de aparecer."),
        f"<!-- enso-fp:{fp} -->",
        f"<!-- enso-count:{count} -->",
        f"<!-- enso-first:{first_seen} -->",
        f"<!-- enso-msg:{msg_hash(evs)} -->",
        f"<!-- enso-again:{pub} -->" if again else None,
    ]
    return "\n".join(l for l in lines if l is not None)


class GitHub:
    def __init__(self, repo: str, token: str):
        self.repo = repo
        self.c = httpx.Client(base_url="https://api.github.com", timeout=30, headers={
            "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "observatorio-enso-peru-incidents",
        })

    def req(self, method: str, path: str, **kw):
        r = self.c.request(method, f"/repos/{self.repo}{path}", **kw)
        r.raise_for_status()
        return r.json() if r.content else None

    def ensure_label(self) -> None:
        try:
            self.req("GET", f"/labels/{LABEL}")
        except httpx.HTTPStatusError:
            self.req("POST", "/labels", json={"name": LABEL, "color": "b60205",
                                              "description": "Incidencia detectada por la actualización diaria de datos"})

    def open_issues(self) -> list[dict]:
        return self._issues("open")

    def acknowledged(self) -> list[dict]:
        """Issues de la etiqueta cerrados como «no planeado»: incidencias que una persona revisó y reconoció
        (los 500 cerrados más recientes; uno más viejo se reabre como nuevo, que es el lado ruidoso)."""
        return [i for i in self._issues("closed", pages=5) if i.get("state_reason") == "not_planned"]

    def _issues(self, state: str, pages: int = 100) -> list[dict]:
        out = []
        for page in range(1, pages + 1):
            batch = self.req("GET", "/issues", params={"labels": LABEL, "state": state, "per_page": 100, "page": page,
                                                       "sort": "updated", "direction": "desc"})
            out += [i for i in batch if "pull_request" not in i]
            if len(batch) < 100:
                break
        return out


def code_of(issue: dict) -> str:
    """Código de la incidencia de un issue abierto por este flujo (del cuerpo o, si no, del título)."""
    m = CODE_RE.search(issue.get("body") or "")
    return m.group(1) if m else (issue.get("title") or "").rpartition(": ")[2]


def sync(gh: GitHub, report: dict, run_url: str, dry: bool = False) -> dict:
    groups = relevant(report.get("events", []))
    pub = report.get("publicationId", "")
    existing = {}
    for i in gh.open_issues():
        m = FP_RE.search(i.get("body") or "")
        if m:
            existing[m.group(1)] = i
    created = updated = closed = noted = again = 0
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    plan = print if dry else (lambda *a: None)
    ack = _handle_acknowledged(gh, groups, existing, pub, run_url, plan, dry)
    for fp, evs in _without(groups, ack["handled"]).items():
        e = evs[0]
        title = f"[datos] {e['source']}: {e['code']}"
        if fp in existing:
            n, body0 = existing[fp]["number"], existing[fp].get("body") or ""
            cm = COUNT_RE.search(body0)
            first = re.search(r"<!-- enso-first:([^ ]+) -->", body0)
            back = code_of(existing[fp]) in STICKY and GONE in body0
            body = body_for(fp, evs, pub, run_url, (int(cm.group(1)) if cm else 1) + 1, first.group(1) if first else today,
                            again=back)
            if back:
                # Ya no se veía y vuelve, con el issue abierto: un comentario avisa a quien lo sigue; el cuerpo no.
                plan(f"comentar #{n} {title} (volvió a aparecer)")
                if not dry:
                    gh.req("POST", f"/issues/{n}/comments", json={"body": "\n".join([
                        f"{NOUN.get(code_of(existing[fp]), 'La incidencia')} volvió a detectarse en la publicación "
                        f"`{pub}`:", "",
                        *[f"> {x['message']}" for x in evs[:5]], "", run_url]).strip()})
                again += 1
            plan(f"actualizar #{n} {title}")
            if not dry:
                gh.req("PATCH", f"/issues/{n}", json={"body": body})
            updated += 1
        else:
            plan(f"abrir {title} ({e['severity']}): {e['message'][:200]}")
            if not dry:
                gh.req("POST", "/issues", json={"title": title, "body": body_for(fp, evs, pub, run_url, 1, today), "labels": [LABEL]})
            created += 1
    for fp, issue in existing.items():
        if fp in groups:
            continue
        n, body0 = issue["number"], issue.get("body") or ""
        if code_of(issue) in STICKY:
            # Que hoy no aparezca no dice que los valores estén bien: se avisa una vez y lo cierra una persona.
            # Si vuelve a aparecer, body_for rehace el cuerpo sin la marca y el aviso vale para la próxima vez.
            if GONE in body0:
                continue
            plan(f"comentar #{n} {issue.get('title')} (ya no aparece; queda abierto)")
            if not dry:
                code = code_of(issue)
                gh.req("POST", f"/issues/{n}/comments", json={"body": (
                    (f"Este aviso compara con la publicación anterior y solo aparece el día del cambio (la publicación "
                     f"`{pub}` ya compara contra el dato nuevo). " if code in ONE_SHOT else
                     f"{NOUN.get(code, 'La incidencia')} ya no se detectó en la publicación `{pub}`. ") +
                    "Este issue no se cierra solo: revise que los valores publicados de la fuente sean coherentes y "
                    f"ciérrelo a mano.\n\n{run_url}")})
                gh.req("PATCH", f"/issues/{n}", json={"body": f"{AGAIN_RE.sub('', body0)}\n{GONE}"})
            noted += 1
            continue
        plan(f"cerrar #{n} {issue.get('title')}")
        if not dry:
            gh.req("POST", f"/issues/{n}/comments",
                   json={"body": f"La incidencia ya no apareció en la publicación `{pub}`. Se cierra automáticamente.\n\n{run_url}"})
            gh.req("PATCH", f"/issues/{n}", json={"state": "closed", "state_reason": "completed"})
        closed += 1
    return {"created": created, "updated": updated, "closed": closed, "noted": noted, "again": again,
            "acknowledged": ack["acknowledged"], "reopened": ack["reopened"]}


def _without(groups: dict, handled: set) -> dict:
    return {fp: evs for fp, evs in groups.items() if fp not in handled}


def _handle_acknowledged(gh, groups: dict, existing: dict, pub: str, run_url: str, plan, dry: bool) -> dict:
    """Las incidencias sin issue abierto cuyo issue se cerró como reconocido: se anotan o se reabren
    (``_still_acknowledged``) y el resto de ``sync`` no las toca (``handled``)."""
    out = {"handled": set(), "acknowledged": 0, "reopened": 0}
    new = [fp for fp in groups if fp not in existing]
    acked = _acknowledged(gh) if new else {}
    for fp in (fp for fp in new if fp in acked):
        same = _still_acknowledged(gh, acked[fp], groups[fp], pub, run_url, plan, dry)
        out["handled"].add(fp)
        out["acknowledged" if same else "reopened"] += 1
    return out


def _acknowledged(gh) -> dict[str, dict]:
    """Huella → issue cerrado como «no planeado» más reciente (el primero de la lista, ordenada por actualización)."""
    out: dict[str, dict] = {}
    for i in gh.acknowledged():
        m = FP_RE.search(i.get("body") or "")
        if m and m.group(1) not in out:
            out[m.group(1)] = i
    return out


def _still_acknowledged(gh, issue: dict, evs: list[dict], pub: str, run_url: str, plan, dry: bool) -> bool:
    """Una incidencia reconocida que sigue igual: solo se anota en el cuerpo del issue cerrado (no avisa a nadie).
    Si el detalle cambió, se reabre el mismo issue con el detalle nuevo en un comentario (que sí avisa)."""
    n, body0 = issue["number"], issue.get("body") or ""
    m = MSG_RE.search(body0)
    cm = COUNT_RE.search(body0)
    first = re.search(r"<!-- enso-first:([^ ]+) -->", body0)
    count = (int(cm.group(1)) if cm else 1) + 1
    body = body_for(FP_RE.search(body0).group(1), evs, pub, run_url, count,
                    first.group(1) if first else datetime.now(timezone.utc).strftime("%Y-%m-%d"))
    if m and m.group(1) == msg_hash(evs):
        plan(f"anotar #{n} {issue.get('title')} (reconocida, sin cambios)")
        if not dry:
            gh.req("PATCH", f"/issues/{n}", json={"body": body})
        return True
    plan(f"reabrir #{n} {issue.get('title')} (reconocida, pero el detalle cambió)")
    if not dry:
        gh.req("POST", f"/issues/{n}/comments", json={"body": "\n".join([
            "Esta incidencia se había cerrado como reconocida, pero el detalle cambió en la publicación "
            f"`{pub}`:", "", *[f"> {x['message']}" for x in evs[:5]], "",
            "Se reabre: revise si lo nuevo sigue explicado por lo que se reconoció. Si sí, vuelva a cerrarla como "
            "«no planeado».", run_url]).strip()})
        gh.req("PATCH", f"/issues/{n}", json={"state": "open", "body": body})
    return False


def too_old(report: dict, now: datetime) -> bool:
    try:
        return now - datetime.fromisoformat(report["generatedAt"]) > OLD_REPORT
    except (KeyError, TypeError, ValueError):
        return False


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--run-url", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    if too_old(report, datetime.now(timezone.utc)):
        print(f"::warning::El informe es de la publicación {report.get('publicationId')} ({report['generatedAt']}), vuelta a desplegar: "
              "las incidencias no se tocan.")
        return 0
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("GITHUB_TOKEN y GITHUB_REPOSITORY son necesarios", file=sys.stderr)
        return 2
    gh = GitHub(repo, token)
    if not args.dry_run:
        gh.ensure_label()
    res = sync(gh, report, args.run_url, args.dry_run)
    print(json.dumps(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
