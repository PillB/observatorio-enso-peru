"""Avisa por correo, a las direcciones configuradas, de las incidencias que se abrieron o cerraron en esta corrida.

Los issues de incidencias (etiqueta ``incidente-datos``) ya le llegan por correo a quien sigue el repositorio en
GitHub. Este aviso es para otras personas: las direcciones del secreto del repositorio ``ALERT_EMAILS``
(separadas por comas, punto y coma o espacios), sin cuenta de GitHub.

Se manda un solo correo por corrida, y solo si algo cambió desde ``--since`` (el inicio del job):

* incidencias nuevas (issue abierto en la corrida), con su detalle y enlace;
* incidencias resueltas (issue cerrado en la corrida);
* «La actualización diaria falló», «El sitio publicado está desactualizado» o un recolector que no da señales
  (el recordatorio diario del vigilante) que vuelven a ocurrir (comentario nuevo en su issue abierto);
* un ``format-drift`` que volvió a detectarse con su issue abierto (``sync_issues`` lo comenta y deja la marca
  ``enso-again`` en el cuerpo solo en esa corrida).

Una incidencia que sigue igual que ayer no manda correo (no se repite cada día).

El correo sale por SMTP con los secretos ``SMTP_HOST``, ``SMTP_PORT`` (465: TLS directo; otro: STARTTLS),
``SMTP_USERNAME`` y ``SMTP_PASSWORD``; el remitente es la variable ``ALERT_FROM`` (o ``SMTP_USERNAME``). Sin
direcciones o sin ``SMTP_HOST`` no hace nada. Un fallo al enviar se anota en la corrida y no la detiene.

Uso (en GitHub Actions):
    GITHUB_TOKEN=... GITHUB_REPOSITORY=owner/repo ALERT_EMAILS=a@x.pe,b@y.pe SMTP_HOST=... \\
    python -m tools.alert_email --since 2026-10-22T00:00:00Z --run-url URL
"""

from __future__ import annotations

import argparse
import os
import re
import smtplib
import ssl
import sys
from email.message import EmailMessage
from typing import Optional

import httpx

LABEL = "incidente-datos"
#: Issues fijos que se reabren con comentarios en vez de cerrarse (la corrida falló, el sitio está atrasado, un
#: recolector no da señales: ``.github/scripts/watchdog.cjs``).
RECURRING = re.compile(r"<!-- enso-fp:(run-failed|site-stale|collector-silent-[a-z0-9-]+) -->")
#: Un ``format-drift`` que volvió con el issue abierto (``tools.sync_issues``): la marca solo queda esa corrida.
AGAIN = re.compile(r"<!-- enso-again:[^ ]* -->")
#: El de las pruebas que fallan sobre el sitio ya publicado (``tools.aviso_pruebas``) es para quien corrige el código: lo
#: escribe otro trabajo, que puede coincidir en el tiempo con este correo.
NOT_MAILED = "<!-- enso-fp:pruebas-tras-publicar -->"
_EMAIL = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")


def recipients(raw: Optional[str]) -> list[str]:
    """Direcciones válidas de ``ALERT_EMAILS``, sin repetir; las que no parecen correo se ignoran."""
    out = []
    for a in re.split(r"[,;\s]+", raw or ""):
        a = a.strip()
        if a and _EMAIL.match(a) and a.lower() not in {x.lower() for x in out}:
            out.append(a)
    return out


def _since(issue: dict, campo: str, since: str) -> bool:
    return (issue.get(campo) or "") >= since


def _repeats(body: str) -> bool:
    return bool(RECURRING.search(body) or AGAIN.search(body))


def _change(i: dict, since: str) -> Optional[str]:
    """Qué le pasó a un issue desde ``since``: «new», «resolved», «again» o ``None`` (nada que mandar)."""
    body = i.get("body") or ""
    if "pull_request" in i or NOT_MAILED in body:
        return None
    if _since(i, "created_at", since):
        return "new"
    if i.get("state") == "closed":
        return "resolved" if _since(i, "closed_at", since) else None
    return "again" if _repeats(body) and _since(i, "updated_at", since) else None


def changes(issues: list[dict], since: str) -> dict:
    """Clasifica los issues de incidencias que cambiaron desde ``since`` (ISO 8601, UTC)."""
    return {que: [i for i in issues if _change(i, since) == que] for que in ("new", "resolved", "again")}


def _detail(body: str) -> str:
    """Primera línea del detalle del issue (lo que dice la incidencia), sin los comentarios ocultos."""
    quoted = [l[2:].strip() for l in (body or "").splitlines() if l.startswith("> ")]
    text = quoted[0] if quoted else re.sub(r"<!--.*?-->", "", body or "", flags=re.S).strip().split("\n")[0]
    return text[:600]


def compose(ch: dict, repo: str, run_url: str) -> Optional[tuple[str, str]]:
    """(asunto, cuerpo) del correo, o ``None`` si no hay nada que avisar."""
    n, r, a = len(ch["new"]), len(ch["resolved"]), len(ch["again"])
    if not (n or r or a):
        return None
    parts = []
    if n:
        parts.append(f"{n} incidencia{'s' if n > 1 else ''} nueva{'s' if n > 1 else ''}")
    if a:
        parts.append(f"{a} que se repite{'n' if a > 1 else ''}")
    if r:
        parts.append(f"{r} resuelta{'s' if r > 1 else ''}")
    subject = f"[Observatorio ENSO] {', '.join(parts)}"
    lines = [f"Cambios en las incidencias de datos de {repo}.", ""]
    for title, items in (("Nuevas", ch["new"]), ("Se repiten", ch["again"]), ("Resueltas", ch["resolved"])):
        if not items:
            continue
        lines += [f"{title}:", ""]
        for i in items:
            lines.append(f"- {i.get('title')}")
            if title != "Resueltas":
                d = _detail(i.get("body") or "")
                if d:
                    lines.append(f"  {d}")
            lines += [f"  {i.get('html_url')}", ""]
    if run_url:
        lines += [f"Corrida: {run_url}", ""]
    lines.append("Este correo lo envía la actualización automática del observatorio. Las direcciones se configuran en "
                 "el secreto ALERT_EMAILS del repositorio (Settings → Secrets and variables → Actions).")
    return subject, "\n".join(lines)


def send(subject: str, body: str, to: list[str], env: dict, smtp_cls=None) -> None:
    host = env["SMTP_HOST"]
    port = int(env.get("SMTP_PORT") or 587)
    user, password = env.get("SMTP_USERNAME") or "", env.get("SMTP_PASSWORD") or ""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = env.get("ALERT_FROM") or user
    msg["To"] = msg["From"]
    msg["Bcc"] = ", ".join(to)  # cada destinatario no ve las direcciones de los demás
    msg.set_content(body)
    ctx = ssl.create_default_context()
    if smtp_cls is None:
        smtp_cls = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
    kw = {"context": ctx} if port == 465 and smtp_cls is smtplib.SMTP_SSL else {}
    with smtp_cls(host, port, timeout=30, **kw) as s:
        if port != 465:
            s.starttls(context=ctx)
        if user:
            s.login(user, password)
        s.send_message(msg)


def fetch_issues(repo: str, token: str, since: str) -> list[dict]:
    out, page = [], 1
    with httpx.Client(base_url="https://api.github.com", timeout=30, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "observatorio-enso-peru-alerts",
    }) as c:
        while True:
            r = c.get(f"/repos/{repo}/issues", params={"labels": LABEL, "state": "all", "since": since,
                                                       "per_page": 100, "page": page})
            r.raise_for_status()
            batch = r.json()
            out += batch
            if len(batch) < 100:
                return out
            page += 1


def _hide(addresses: list[str], env: dict) -> None:
    """GitHub tapa un secreto cuando sale entero: cada dirección de la lista se tapa aparte."""
    if env.get("GITHUB_ACTIONS"):
        for address in addresses:
            print(f"::add-mask::{address}", flush=True)


def _cause(e: Exception) -> str:
    code = getattr(e, "smtp_code", None) or getattr(e, "errno", None)
    return type(e).__name__ + (f" ({code})" if code else "")


def main(argv=None, env=None) -> int:
    env = dict(os.environ) if env is None else env
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", required=True, help="inicio del job, ISO 8601 UTC (2026-10-22T00:00:00Z)")
    ap.add_argument("--run-url", default="")
    ap.add_argument("--dry-run", action="store_true", help="muestra el correo sin enviarlo")
    a = ap.parse_args(argv)
    to = recipients(env.get("ALERT_EMAILS"))
    _hide(to, env)
    if not to:
        print("ALERT_EMAILS vacía: no se envía correo.")
        return 0
    if not env.get("SMTP_HOST") and not a.dry_run:
        print("::warning::ALERT_EMAILS está configurada pero falta el secreto SMTP_HOST: no se envía el correo de alertas.")
        return 0
    repo, token = env.get("GITHUB_REPOSITORY"), env.get("GITHUB_TOKEN")
    if not repo or not token:
        print("GITHUB_TOKEN y GITHUB_REPOSITORY son necesarios", file=sys.stderr)
        return 2
    try:
        mail = compose(changes(fetch_issues(repo, token, a.since), a.since), repo, a.run_url)
    except httpx.HTTPError as e:
        print(f"::warning::No se pudieron leer los issues de incidencias para el correo: {e}")
        return 0
    if mail is None:
        print("Sin incidencias nuevas, repetidas ni resueltas: no se envía correo.")
        return 0
    if a.dry_run:
        print(f"Para: {', '.join(to)}\nAsunto: {mail[0]}\n\n{mail[1]}")
        return 0
    try:
        send(*mail, to, env)
    except (OSError, smtplib.SMTPException) as e:
        # Solo el tipo y el código: el texto del error puede traer una dirección.
        print(f"::warning::No se pudo enviar el correo de alertas a {len(to)} direcciones: {_cause(e)}")
        return 0
    print(f"Correo enviado a {len(to)} direcciones: {mail[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
