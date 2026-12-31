"""docs/infraestructura.md, el mapa de dónde corre cada cosa, no se queda atrás del código.

Cada dato que la página afirma y que el código fija se cuenta aquí desde el código, no desde la página: los flujos
de GitHub Actions con su horario (el ``cron`` del YAML, y la hora de Lima calculada con UTC−5), las rutas de
``functions/api/``, las tablas que crean las Functions en D1, los vínculos y secretos que leen (``env.X``) y los
secretos y variables que leen los flujos (``secrets.X``, ``vars.X``). Una página así se desactualiza en silencio
cuando se agrega un flujo o una tabla; esta prueba lo vuelve ruidoso.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "infraestructura.md"
WORKFLOWS = ROOT / ".github" / "workflows"
FUNCTIONS = ROOT / "functions"


def _doc() -> str:
    return DOC.read_text(encoding="utf-8")


def _row(doc: str, cell: str) -> str:
    """La fila de una tabla de la página que empieza con ``cell``."""
    rows = [line for line in doc.splitlines() if line.startswith(f"| {cell} |")]
    assert len(rows) == 1, f"docs/infraestructura.md: se esperaba una fila para {cell}, hay {len(rows)}"
    return rows[0]


def _crons(text: str) -> list[str]:
    return re.findall(r"""^\s*-\s*cron:\s*['"]([^'"]+)['"]""", text, flags=re.M)


def _lima_hours(cron: str) -> set[str]:
    """Horas de Lima (UTC−5, sin horario de verano) de un cron con minuto y hora fijos o ``*/N``. Uno de todas las horas
    es igual en las dos zonas: se pide la frase con sus minutos."""
    minute, hour = cron.split()[:2]
    if hour == "*":
        return {"Minutos " + " y ".join(minute.replace(",", ", ").rsplit(", ", 1)) + " de cada hora"}
    hours = range(0, 24, int(hour[2:])) if hour.startswith("*/") else [int(hour)]
    return {f"{(h - 5) % 24:02d}:{int(minute):02d}" for h in hours}


def test_lima_hours_are_utc_minus_five():
    # A mano: 04:37 UTC son las 23:37 del día anterior en Lima; */6 a los 17 son 00:17, 06:17, 12:17 y 18:17 UTC.
    assert _lima_hours("37 4 * * *") == {"23:37"}
    assert _lima_hours("4,19,34 * * * *") == {"Minutos 4, 19 y 34 de cada hora"}
    assert _lima_hours("17 */6 * * *") == {"19:17", "01:17", "07:17", "13:17"}


def test_every_workflow_is_listed_with_its_schedule_in_utc_and_lima():
    doc = _doc()
    files = sorted(WORKFLOWS.glob("*.yml"))
    assert len(files) >= 10, files
    for wf in files:
        row = _row(doc, f"`{wf.name}`")
        for cron in _crons(wf.read_text(encoding="utf-8")):
            assert f"`{cron}`" in row, f"{wf.name}: el horario `{cron}` no está en su fila"
            missing = sorted(h for h in _lima_hours(cron) if h not in row)
            assert not missing, f"{wf.name}: faltan las horas de Lima {missing} de `{cron}`"


def _functions_code() -> list[str]:
    return [p.read_text(encoding="utf-8") for p in FUNCTIONS.rglob("*.js")]


def _unnamed(names: set[str], doc: str) -> list[str]:
    return sorted(n for n in names if f"`{n}`" not in doc)


def test_every_api_route_is_named():
    doc = _doc()
    routes = sorted(p.name for p in (FUNCTIONS / "api").iterdir() if p.is_dir())
    assert routes and [r for r in routes if f"| `/api/{r}/*` |" not in doc] == [], routes


def test_every_d1_table_is_named():
    tables = {t for text in _functions_code() for t in re.findall(r"CREATE TABLE IF NOT EXISTS\s+(\w+)", text)}
    assert {"boletin_subs", "uso_daily", "corrections"} <= tables, tables
    assert _unnamed(tables, _doc()) == [], "tablas D1 sin nombrar"


def test_every_function_binding_and_secret_is_named():
    env = {n for text in _functions_code() for n in re.findall(r"\benv\.([A-Z][A-Z0-9_]*)", text)}
    assert {"GEO_DB", "GEO_USERS"} <= env, env
    assert _unnamed(env, _doc()) == [], "vínculos o secretos de las Functions sin nombrar"


def test_every_actions_secret_and_variable_is_named_but_no_value():
    doc = _doc()
    used = {m for wf in WORKFLOWS.glob("*.yml")
            for m in re.findall(r"\b(?:secrets|vars)\.([A-Z][A-Z0-9_]*)", wf.read_text(encoding="utf-8"))}
    used.discard("GITHUB_TOKEN")  # lo pone GitHub en cada corrida; no se configura
    assert {"CLOUDFLARE_API_TOKEN", "SITE_URL"} <= used, used
    row = _row(doc, "GitHub → *Settings → Secrets and variables → Actions*")
    assert _unnamed(used, row) == [], "secretos o variables de Actions sin nombrar"
    # Solo nombres: nada con forma de token.
    assert not re.search(r"\b(ghp_|github_pat_|sk-)[A-Za-z0-9_]{10,}", doc)


#: Dónde nombra el código una rama de datos: como referencia de git, en una dirección de este repositorio o en la configuración de un flujo
#: de n8n. No basta con «data-algo»: en una página web eso es un atributo.
RAMA = re.compile(r"""(?:origin[ /]|heads/|observatorio-enso-peru/|\brama['"]?\s*[:,]\s*['"]|\b(?:BRANCH|RAMA)\s*=\s*['"])(data-[a-z0-9]+(?:-[a-z0-9]+)*)""")
CODIGO = (".github/workflows/*.yml", ".github/scripts/*.*", "python/enso/**/*.py", "python/tools/*.py", "functions/**/*.js", "n8n/*.mjs", "n8n/lib/*.*", "collector/*.*")


def _ramas(texto: str) -> set[str]:
    return set(RAMA.findall(texto))


def test_se_reconoce_una_rama_y_no_un_atributo_de_la_pagina():
    assert _ramas("git push origin data-ecmwf && x\nCSV = 'https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/v.csv'") == {"data-ecmwf", "data-vias-mtc"}
    assert _ramas("const C = { rama: 'data-cortes-luz' }; ['rama', 'data-cortes-agua']; const BRANCH = 'data-manual';") == {"data-cortes-luz", "data-cortes-agua", "data-manual"}
    assert _ramas('<button data-zona="20" data-ver-mas>') == set()


def test_every_data_branch_named_in_the_code_is_listed():
    doc = _doc()
    branches = _ramas("\n".join(p.read_text(encoding="utf-8", errors="replace") for g in CODIGO for p in ROOT.glob(g) if p.is_file()))
    # Las que existían el 29 de diciembre de 2026, contadas con `git ls-remote`, más la de los PDF a mano y la del GLP vehicular, que nace en su primera corrida.
    assert {"data-archive", "data-cortes-agua", "data-cortes-luz", "data-dengue", "data-ecmwf", "data-estaciones", "data-glp", "data-manual", "data-n8n", "data-peru",
            "data-vias-mtc"} <= branches, sorted(branches)
    assert sorted(b for b in branches if f"| `{b}` |" not in doc) == [], "ramas de datos sin fila en docs/infraestructura.md"
