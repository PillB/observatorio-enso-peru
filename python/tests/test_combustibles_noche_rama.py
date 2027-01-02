"""Las cuentas de GLP de cada noche, de la máquina a la rama: git de verdad, con un «origin» en una carpeta. Nada sale a la red."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from noche_muestra import DIRECCION, GRIFO, RAZON, RUC, TOTAL, excel, fila, filas

from enso.tablero import combustibles_noche as noche
from tools import combustibles_noche as herramienta

RAIZ = Path(__file__).resolve().parents[2]
HASTA, AHORA = datetime(2027, 3, 5, 23, 58), datetime(2027, 3, 6, 0, 20)
QUIEN = {"GIT_AUTHOR_NAME": "p", "GIT_AUTHOR_EMAIL": "p@example.org", "GIT_COMMITTER_NAME": "p", "GIT_COMMITTER_EMAIL": "p@example.org"}
DIA = timedelta(days=1)
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="el script corre en macOS y Linux")


def git(donde: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=donde, check=True, capture_output=True, text=True, env={**os.environ, **QUIEN}).stdout


class Maquina:
    """Una computadora con el repositorio y su carpeta de espera. ``rama`` es lo que se vería en GitHub."""

    def __init__(self, tmp: Path, origen: Path, nombre: str, monkeypatch):
        self.tmp, self.origen, self.repo, self.espera, self.mp = tmp, origen, tmp / nombre, tmp / f"{nombre}-espera", monkeypatch
        git(tmp, "clone", "-q", "--branch=main", f"file://{origen}", str(self.repo))

    def corre(self, hasta=HASTA, ahora=None, todas=None, *args) -> int:
        self.mp.setattr(herramienta, "RAIZ", self.repo)
        self.mp.setenv("ENSO_GLP_NOCHE", str(self.espera))
        ruta = excel(self.tmp / "e.xlsx", filas(hasta) if todas is None else todas)
        return herramienta.main([str(ruta), *args], ahora or hasta + timedelta(minutes=22))

    def sin_excel(self, *args, ahora=AHORA) -> int:
        self.mp.setattr(herramienta, "RAIZ", self.repo)
        self.mp.setenv("ENSO_GLP_NOCHE", str(self.espera))
        return herramienta.main(list(args), ahora)

    def rama(self) -> dict:
        return noche.abre(git(self.origen, "show", "data-combustibles:glp-noche.json"))

    def commits(self) -> int:
        return int(git(self.origen, "rev-list", "--count", "data-combustibles"))

    def esperan(self) -> list[str]:
        return sorted(p.name for p in self.espera.glob("*")) if self.espera.exists() else []


@pytest.fixture
def origen(tmp_path, monkeypatch):
    for k, v in QUIEN.items():
        monkeypatch.setenv(k, v)
    donde = tmp_path / "origen"
    (donde / "config").mkdir(parents=True)
    (donde / "config/glp-noche.json").write_bytes((RAIZ / "config/glp-noche.json").read_bytes())
    git(donde, "init", "-q", "-b", "main")
    git(donde, "add", "-A")
    git(donde, "commit", "-qm", "main")
    git(donde, "checkout", "-q", "--orphan", "data-combustibles")
    git(donde, "rm", "-rqf", ".")
    (donde / "precios.json").write_text('{"de":"prueba"}\n')
    git(donde, "add", "-A")
    git(donde, "commit", "-qm", "precios")
    git(donde, "checkout", "-q", "main")
    return donde


@pytest.fixture
def mac(tmp_path, origen, monkeypatch):
    return Maquina(tmp_path, origen, "mac", monkeypatch)


def test_una_noche_sube_con_su_padre_y_sin_tocar_los_precios_ni_la_copia_de_trabajo(mac):
    antes = git(mac.repo, "status", "--porcelain"), git(mac.repo, "rev-parse", "HEAD")
    assert mac.corre() == 0
    assert list(mac.rama()) == ["2027-03-05"] and sum(mac.rama()["2027-03-05"]["lugares"]["PE"]) == TOTAL
    assert mac.commits() == 2 and git(mac.origen, "show", "data-combustibles:precios.json") == '{"de":"prueba"}\n'
    assert mac.esperan() == [] and (git(mac.repo, "status", "--porcelain"), git(mac.repo, "rev-parse", "HEAD")) == antes
    assert git(mac.repo, "for-each-ref", "refs/enso") == ""


def test_5_22_el_mismo_archivo_dos_veces_o_servido_dias_no_hace_otro_commit(mac, capsys):
    assert [mac.corre(), mac.corre(), mac.corre(ahora=AHORA + 3 * DIA)] == [0, 0, 0]
    assert mac.commits() == 2 and list(mac.rama()) == ["2027-03-05"]
    assert "no hay una noche nueva" in capsys.readouterr().out


@pytest.mark.parametrize("contenido", [b"", b"<html>Mantenimiento</html>", "cortado"], ids=["1 vacío", "3 página web", "2 cortado"])
def test_un_archivo_que_no_es_el_excel_no_guarda_nada_y_la_rama_sigue(mac, contenido, capsys):
    assert mac.corre() == 0
    buena = excel(mac.tmp / "x.xlsx", filas(HASTA + DIA)).read_bytes()
    (mac.tmp / "x.xlsx").write_bytes(buena[:len(buena) // 2] if contenido == "cortado" else contenido)
    assert mac.sin_excel(str(mac.tmp / "x.xlsx")) == 1
    assert list(mac.rama()) == ["2027-03-05"] and mac.commits() == 2 and mac.esperan() == []
    assert "no se pudo leer" in capsys.readouterr().err


def test_24_sin_red_la_noche_espera_y_va_con_la_siguiente(mac, capsys):
    git(mac.repo, "remote", "set-url", "origin", "file:///no/existe")
    assert mac.corre() == 1 and mac.corre(HASTA + DIA) == 1 and len(mac.esperan()) == 2
    dicho = capsys.readouterr().err
    assert "git fetch falló" in dicho and "/no/existe" not in dicho, "lo que contesta git puede traer una dirección con clave"
    git(mac.repo, "remote", "set-url", "origin", f"file://{mac.origen}")
    assert mac.sin_excel() == 0
    assert list(mac.rama()) == ["2027-03-05", "2027-03-06"] and mac.esperan() == [] and mac.commits() == 2


def test_24_sin_la_rama_no_la_crea_y_la_noche_espera(mac):
    git(mac.origen, "branch", "-D", "data-combustibles")
    assert mac.corre() == 1 and len(mac.esperan()) == 1 and "data-" not in git(mac.origen, "branch")


def test_23_dos_maquinas_a_la_vez_dejan_las_dos_noches(mac, tmp_path, origen, monkeypatch):
    """Dos procesos de verdad, cinco rondas: ninguna noche pisa a la otra."""
    otra = Maquina(tmp_path, origen, "otra", monkeypatch)
    codigo = ("import sys; from datetime import datetime; from pathlib import Path; from tools import combustibles_noche as h; h.RAIZ = Path(sys.argv[1]); "
              "sys.exit(h.main([sys.argv[2]], datetime.fromisoformat(sys.argv[3])))")
    for ronda in range(5):
        procesos = []
        for i, m in enumerate((mac, otra)):
            hasta = HASTA + DIA * (2 * ronda + i)
            ruta = excel(tmp_path / f"{i}.xlsx", filas(hasta))
            procesos.append(subprocess.Popen([sys.executable, "-c", codigo, str(m.repo), str(ruta), (hasta + timedelta(minutes=22)).isoformat()], cwd=RAIZ / "python",
                                             env={**os.environ, "ENSO_GLP_NOCHE": str(m.espera), "PYTHONPATH": os.pathsep.join([str(RAIZ / "python"), os.environ.get("PYTHONPATH", "")])}))
        assert [p.wait(120) for p in procesos] == [0, 0]
    assert len(mac.rama()) == 10 and mac.commits() == 11


def test_23_si_otra_escribe_justo_antes_de_subir_se_vuelve_a_juntar(mac, tmp_path, origen, monkeypatch):
    otra, sube, veces = Maquina(tmp_path, origen, "otra", monkeypatch), herramienta._sube, []

    def se_cuela(*args):
        veces.append(1)
        if len(veces) == 1:
            monkeypatch.setattr(herramienta, "_sube", sube)
            assert otra.corre(HASTA + DIA) == 0
            monkeypatch.setattr(herramienta, "RAIZ", mac.repo)
            monkeypatch.setattr(herramienta, "_sube", se_cuela)
        sube(*args)

    monkeypatch.setattr(herramienta, "_sube", se_cuela)
    assert mac.corre() == 0
    assert list(mac.rama()) == ["2027-03-05", "2027-03-06"] and len(veces) == 2


def test_25_si_se_corta_en_cualquier_paso_la_rama_queda_entera_y_la_siguiente_corrida_termina(mac, monkeypatch):
    """Falla cada paso de git, uno por uno, hasta que una corrida no se corta."""
    assert mac.corre() == 0
    de_verdad, cortes = herramienta._git, 0
    for corte in range(1, 20):
        cuenta = []

        def se_corta(*args, **kw):
            cuenta.append(1)
            if len(cuenta) >= corte:
                raise OSError("sin disco")
            return de_verdad(*args, **kw)

        antes = git(mac.origen, "rev-parse", "data-combustibles")
        monkeypatch.setattr(herramienta, "_git", se_corta)
        salio = mac.corre(HASTA + DIA * corte)
        monkeypatch.setattr(herramienta, "_git", de_verdad)
        if salio == 0:
            break
        cortes += 1
        assert git(mac.origen, "rev-parse", "data-combustibles") == antes and len(mac.esperan()) == 1
        assert mac.sin_excel() == 0 and len(mac.rama()) == corte + 1 and mac.esperan() == []
    assert cortes == 11, "referencia, commit, ¿está?, texto, limpieza, objeto, índice (2), árbol, commit nuevo y subida"


def test_25_si_subio_pero_la_respuesta_se_perdio_no_se_repite(mac, monkeypatch):
    sube, veces = herramienta._sube, []

    def sin_respuesta(*args):
        sube(*args)
        veces.append(1)
        raise herramienta.NoSube("git push no terminó")

    monkeypatch.setattr(herramienta, "_sube", sin_respuesta)
    assert mac.corre() == 0 and mac.commits() == 2 and len(veces) == 1 and mac.esperan() == []


def test_25_la_espera_se_escribe_entera_o_nada(mac, monkeypatch):
    def sin_luz(*_):
        raise OSError("sin luz")

    monkeypatch.setattr(herramienta.os, "replace", sin_luz)
    assert mac.corre() == 1
    monkeypatch.undo()
    assert [n for n in mac.esperan() if n.endswith(".json")] == []


def _escribe_en_la_rama(mac, texto: str | None) -> None:
    git(mac.origen, "checkout", "-q", "data-combustibles")
    if texto is None:
        git(mac.origen, "rm", "-q", "glp-noche.json")
    else:
        (mac.origen / "glp-noche.json").write_text(texto, encoding="utf-8")
        git(mac.origen, "add", "-A")
    git(mac.origen, "commit", "-qm", "a mano")
    git(mac.origen, "checkout", "-q", "main")


@pytest.mark.parametrize("estropea, dice", [(lambda t: t[:200], "cortadas o dañadas"), (lambda t: None, "ya no está")], ids=["26 dañado", "33 borrado"])
def test_lo_danado_no_se_pisa_y_la_vuelta_atras_de_la_guia_lo_recupera(mac, estropea, dice, capsys):
    """La vuelta atrás escrita en docs/tablero/combustibles.md: traer el archivo del último commit bueno y correr sin Excel."""
    assert mac.corre() == 0
    bueno = git(mac.origen, "show", "data-combustibles:glp-noche.json")
    _escribe_en_la_rama(mac, estropea(bueno))
    malo = git(mac.origen, "rev-parse", "data-combustibles")
    assert mac.corre(HASTA + DIA) == 1 and dice in capsys.readouterr().err
    assert git(mac.origen, "rev-parse", "data-combustibles") == malo and len(mac.esperan()) == 1

    git(mac.repo, "fetch", "-q", "origin", "data-combustibles")
    git(mac.repo, "checkout", "-q", "--detach", "FETCH_HEAD")
    git(mac.repo, "checkout", "-q", "FETCH_HEAD~1", "--", "glp-noche.json")
    git(mac.repo, "commit", "-qm", "vuelve la última copia buena")
    git(mac.repo, "push", "-q", "origin", "HEAD:data-combustibles")
    git(mac.repo, "checkout", "-q", "main")
    assert mac.sin_excel() == 0 and list(mac.rama()) == ["2027-03-05", "2027-03-06"]


def test_27_una_espera_danada_se_aparta_y_las_otras_suben(mac, capsys):
    mac.espera.mkdir()
    (mac.espera / "2027-03-01T235800.json").write_text('{"schema"')
    assert mac.corre() == 1, "lo dice con el código de salida"
    assert list(mac.rama()) == ["2027-03-05"] and mac.esperan() == ["2027-03-01T235800.rota"] and "dañado" in capsys.readouterr().err
    assert mac.corre(HASTA + DIA) == 0


def test_19_un_salto_espera_y_entra_solo_cuando_el_numero_nuevo_se_confirma(mac, capsys):
    """De 1 395 grifos a 1 095, 22 % menos, y sigue así: a la octava noche se acepta, y las siete que esperaban suben con la novena."""
    de_mas = [fila(5000 + i, "1501", HASTA) for i in range(300)]
    assert mac.corre(todas=filas(HASTA) + de_mas) == 0
    sale = [(mac.corre(HASTA + d * DIA), len(mac.rama()), len(mac.esperan())) for d in range(1, 10)]
    assert sale == [*((1, 1, d) for d in range(1, 8)), (1, 2, 7), (0, 10, 0)], "código de salida, noches en la rama y noches que esperan"
    assert "más de 20%" in capsys.readouterr().err


def test_19_una_noche_mala_que_nadie_confirma_se_aparta_al_mes(mac):
    de_mas = [fila(5000 + i, "1501", HASTA) for i in range(300)]
    assert mac.corre() == 0 and mac.corre(HASTA + DIA, todas=filas(HASTA + DIA) + de_mas) == 1
    assert mac.corre(HASTA + 30 * DIA) == 1 and mac.corre(HASTA + 31 * DIA) == 1
    assert mac.corre(HASTA + 32 * DIA) == 0 and mac.esperan() == ["2027-03-06T235800.dudosa"] and "2027-03-06" not in mac.rama()


def test_30_hasta_que_enero_se_juzgue_nada_sube_y_la_pantalla_no_dice_provincias(mac, capsys):
    """Dos noches de enero esperan en la máquina. El 15 de febrero suben con la primera corrida."""
    enero = (datetime(2027, 1, 5, 23, 58), datetime(2027, 1, 6, 23, 58))
    assert [mac.corre(hasta, todas=filas(hasta, {"0401": 19})) for hasta in enero] == [0, 0]
    dicho = "".join(capsys.readouterr())
    assert (mac.commits(), len(mac.esperan()), "0401" in dicho, " 19 " in dicho) == (1, 2, False, False)
    assert mac.sin_excel("--rehace", "2027-01-05", ahora=datetime(2027, 1, 31, 23)) == 1 and "a ciegas" in capsys.readouterr().err
    assert (mac.corre(datetime(2027, 2, 13, 23, 58), ahora=datetime(2027, 2, 14, 23, 59)), mac.commits()) == (0, 1)
    assert mac.corre(datetime(2027, 2, 14, 23, 59)) == 0
    assert (list(mac.rama()), mac.esperan()) == (["2027-01-05", "2027-01-06", "2027-02-13", "2027-02-14"], [])


def test_20_rehacer_un_dia_usa_la_rama_y_lo_que_espera_y_lo_marca_estimado(mac, capsys):
    assert mac.corre(todas=filas(HASTA, {"0401": 19}, 1)) == 0
    capsys.readouterr()
    assert mac.sin_excel("--rehace", "2027-03-05") == 0
    sale = json.loads(capsys.readouterr().out)
    assert sale["estimado"] is True and sale["lugares"]["0401"] == [19, 19, 60]
    assert mac.sin_excel("--rehace", "2027-02-20") == 1 and "sin dato" in capsys.readouterr().err


def test_20_rehacer_un_dia_cuenta_tambien_lo_que_todavia_no_sube(mac, capsys):
    """Una noche de febrero espera en la máquina: el día se puede estimar antes de que suba nada."""
    hasta = datetime(2027, 2, 5, 23, 58)
    assert mac.corre(hasta, todas=filas(hasta, {"0401": 19}, 1)) == 0 and mac.commits() == 1
    capsys.readouterr()
    assert mac.sin_excel("--rehace", "2027-02-05", ahora=datetime(2027, 2, 6, 9)) == 0
    assert json.loads(capsys.readouterr().out)["lugares"]["0401"] == [19, 19, 60]


def test_34_apagado_no_guarda_ni_sube_y_al_encender_sigue(mac, capsys):
    assert mac.corre() == 0
    interruptor = mac.repo / "config/glp-noche.json"
    interruptor.write_text('{"activo": false}')
    assert mac.corre(HASTA + DIA) == 0 and mac.esperan() == [] and mac.commits() == 2 and "apagadas" in capsys.readouterr().out
    interruptor.write_text('{"activo": true}')
    assert mac.corre(HASTA + 2 * DIA) == 0 and list(mac.rama()) == ["2027-03-05", "2027-03-07"]


@pytest.mark.parametrize("texto", ['{"activo": "no"}', "{}", "{", "[]"])
def test_34_un_interruptor_que_no_se_entiende_no_se_toma_por_encendido(mac, texto):
    (mac.repo / "config/glp-noche.json").write_text(texto)
    assert mac.corre() == 1 and mac.commits() == 1 and mac.esperan() == []


def test_mira_no_guarda_nada(mac, capsys):
    assert mac.corre(HASTA, None, None, "--mira") == 0
    assert mac.esperan() == [] and mac.commits() == 1 and f"{TOTAL} grifos" in capsys.readouterr().out


def test_mira_tampoco_sube_lo_que_esperaba(mac):
    git(mac.repo, "remote", "set-url", "origin", "file:///no/existe")
    assert mac.corre() == 1
    git(mac.repo, "remote", "set-url", "origin", f"file://{mac.origen}")
    assert mac.corre(HASTA + DIA, None, None, "--mira") == 0 and len(mac.esperan()) == 1 and mac.commits() == 1


def test_31_git_nunca_se_queda_esperando_una_clave(mac, monkeypatch):
    visto, de_verdad = [], subprocess.run
    monkeypatch.setattr(herramienta.subprocess, "run", lambda *a, **k: (visto.append(k["env"].get("GIT_TERMINAL_PROMPT")), de_verdad(*a, **k))[1])
    monkeypatch.delenv("GIT_TERMINAL_PROMPT", raising=False)
    monkeypatch.setattr(herramienta, "RAIZ", mac.repo)
    herramienta._git("version")
    assert visto == ["0"]


def test_29_ni_la_rama_ni_la_espera_ni_la_pantalla_nombran_a_nadie(mac, capsys):
    git(mac.repo, "remote", "set-url", "origin", "file:///no/existe")
    mac.corre()
    guardado = "".join(p.read_text() for p in mac.espera.glob("*"))
    git(mac.repo, "remote", "set-url", "origin", f"file://{mac.origen}")
    mac.sin_excel()
    dicho = capsys.readouterr()
    todo = guardado + git(mac.origen, "log", "-p", "data-combustibles") + dicho.out + dicho.err
    assert guardado and not [x for x in (RUC, RAZON, DIRECCION, GRIFO, str(mac.tmp)) if x in todo]


def test_31_git_colgado_se_corta_solo(mac, tmp_path, monkeypatch, capsys):
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/git").write_text("#!/bin/sh\nexec sleep 30\n")
    (tmp_path / "bin/git").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    monkeypatch.setattr(herramienta, "ESPERA_S", 0.2)
    assert mac.corre() == 1 and "no terminó" in capsys.readouterr().err and len(mac.esperan()) == 1


# --- el script que baja el Excel: aquí curl y Python son de mentira ------------------------------------------------------------------

CURL = """#!/bin/bash
echo "$*" >> "$REGISTRO.curl"
while [ $# -gt 0 ]; do if [ "$1" = -o ]; then shift; d="$1"; fi; u="$1"; shift; done
case "$u" in *.xlsx) echo excel > "$d"; printf '%s' "$CODIGO";; *) echo '<a href="/x/Ultimos-Precios-Registrados-EVPC.xlsx">' > "$d"; printf 200;; esac
"""
PYTHON = """#!/bin/bash
case "$*" in
  *combustibles_noche*) echo "noche $*" >> "$REGISTRO"; exit "$NOCHE_SALE";;
  *combustibles_precios*) echo precios >> "$REGISTRO"; echo '{"nuevo":1}' > "${@: -1}";;
  *validar.py*) ;;
  *) exec "$DE_VERDAD" "$@";;
esac
"""


def _script(mac, *args, codigo="200", noche_sale="0"):
    caja = mac.tmp / "falsos"
    caja.mkdir(exist_ok=True)
    for nombre, texto in (("curl", CURL), ("python3.11", PYTHON)):
        (caja / nombre).write_text(texto)
        (caja / nombre).chmod(0o755)
    for carpeta in ("scripts", "python"):
        (mac.repo / carpeta).mkdir(exist_ok=True)
    (mac.repo / "scripts/combustibles-precios.sh").write_bytes((RAIZ / "scripts/combustibles-precios.sh").read_bytes())
    registro = mac.tmp / "registro"
    registro.unlink(missing_ok=True)
    r = subprocess.run(["bash", str(mac.repo / "scripts/combustibles-precios.sh"), *args], capture_output=True, text=True, timeout=60,
                       env={**os.environ, "PATH": f"{caja}:{os.environ['PATH']}", "REGISTRO": str(registro), "CODIGO": codigo, "NOCHE_SALE": noche_sale, "DE_VERDAD": sys.executable})
    return r, registro.read_text().splitlines() if registro.exists() else []


@pytest.mark.parametrize("noche_sale", ["0", "1", "137"])
def test_31_los_precios_suben_igual_falle_o_no_la_cuenta(mac, noche_sale):
    r, hizo = _script(mac, noche_sale=noche_sale)
    assert r.returncode == 0, r.stderr
    assert hizo[0].startswith("noche ") and hizo[0].endswith("evpc.xlsx") and hizo[1:] == ["precios"]
    assert git(mac.origen, "show", "data-combustibles:precios.json") == '{"nuevo":1}\n'
    assert ("AVISO: las cuentas de GLP" in r.stderr) is (noche_sale != "0")
    assert len((mac.tmp / "registro.curl").read_text().splitlines()) == 2, "los mismos dos pedidos de siempre"


def test_4_con_un_403_no_se_cuenta_nada_ni_se_pide_de_nuevo(mac):
    r, hizo = _script(mac, codigo="403")
    assert r.returncode == 2 and hizo == [] and len((mac.tmp / "registro.curl").read_text().splitlines()) == 2


def test_mira_llega_a_la_cuenta(mac):
    r, hizo = _script(mac, "--mira")
    assert r.returncode == 0 and hizo[0].endswith("evpc.xlsx --mira") and mac.commits() == 1
