"""La rama data-tormentas (.github/scripts/tormentas-rama.sh) contra un repositorio de verdad, en el disco."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

GUION = Path(__file__).resolve().parents[2] / ".github/scripts/tormentas-rama.sh"
RAMA, CUENTA = "data-tormentas", "comprobacion.jsonl"
pytestmark = pytest.mark.skipif(not (shutil.which("bash") and shutil.which("git")), reason="necesita bash y git")


def dia(atras: int) -> str:
    return f"{datetime.now(timezone.utc) - timedelta(days=atras):%Y/%m/%d}"


AYER, RECHAZO = dia(1), 2


def git(donde: Path, *orden: str) -> str:
    return subprocess.run(["git", "-C", str(donde), *orden], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def remoto(tmp_path: Path) -> Path:
    r = tmp_path / "remoto.git"
    subprocess.run(["git", "init", "-q", "--bare", str(r)], check=True)
    git(r, "config", "uploadpack.allowFilter", "true")
    return r


def corre(remoto: Path, *orden: object, **entorno: str) -> subprocess.CompletedProcess:
    entorno = {**os.environ, "REMOTO": remoto.as_uri(), "PAUSA": "0", **entorno}
    return subprocess.run([str(GUION), *map(str, orden)], env=entorno, capture_output=True, text=True, timeout=60)


def carpeta(raiz: Path, archivos: dict[str, str]) -> Path:
    for nombre, texto in archivos.items():
        (raiz / nombre).parent.mkdir(parents=True, exist_ok=True)
        (raiz / nombre).write_text(texto)
    raiz.mkdir(exist_ok=True)
    return raiz


def contado(d: str, **mas: object) -> str:
    return json.dumps({"v": 1, "dia": d, **mas}, separators=(",", ":")) + "\n"


UNO, DOS, TRES = (contado(f"2026-12-0{n}") for n in (1, 2, 3))


def pron(d: str, hhmm: str) -> str:
    return f"pronosticos/{d}/{hhmm}.npz"


def hace(minutos: float) -> str:
    """El pronóstico de una imagen de hace tantos minutos."""
    return f"pronosticos/{datetime.now(timezone.utc) - timedelta(minutes=minutos):%Y/%m/%d/%H%M}.npz"


def ya_hay(remoto: Path, donde: Path, archivos: dict[str, str]) -> None:
    """Una rama con historia, puesta sin pasar por el guion: el guion solo acepta un archivo reciente por vez."""
    carpeta(donde, archivos)
    git(donde, "init", "-q", "-b", RAMA)
    git(donde, "add", ".")
    git(donde, "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-q", "-m", "x")
    git(donde, "push", "-q", str(remoto), RAMA)


def guarda(remoto: Path, donde: Path, archivos: dict[str, str]) -> None:
    r = corre(remoto, "guardar", "cuenta" if CUENTA in archivos else "pronostico", carpeta(donde, archivos))
    assert r.returncode == 0, r.stderr


def rechaza(remoto: Path, que: str, nuevo: Path, porque: str) -> None:
    """Se rechaza antes de guardar, con el código que distingue «no era lo esperado» de una falla de la red."""
    antes = git(remoto, "for-each-ref")
    r = corre(remoto, "guardar", que, nuevo)
    assert r.returncode == RECHAZO and porque in r.stderr, r.stderr
    assert git(remoto, "for-each-ref") == antes


def en_la_rama(remoto: Path) -> dict[str, str]:
    nombres = git(remoto, "ls-tree", "-r", "--name-only", RAMA).split()
    return {n: git(remoto, "show", f"{RAMA}:{n}") for n in nombres}


def test_empieza_sin_rama_y_agrega_en_un_solo_commit(remoto: Path, tmp_path: Path) -> None:
    uno, dos = hace(20), hace(10)
    guarda(remoto, tmp_path / "a", {uno: "uno"})
    guarda(remoto, tmp_path / "b", {dos: "dos"})
    guarda(remoto, tmp_path / "c", {CUENTA: UNO})
    assert en_la_rama(remoto) == {uno: "uno", dos: "dos", CUENTA: UNO}
    assert git(remoto, "rev-list", "--count", RAMA).strip() == "1"


def test_un_pronostico_guardado_no_se_reemplaza(remoto: Path, tmp_path: Path) -> None:
    uno = hace(60)
    guarda(remoto, tmp_path / "a", {uno: "antes de saber"})
    r = corre(remoto, "guardar", "pronostico", carpeta(tmp_path / "b", {uno: "sabiendo"}))
    assert r.returncode == 0 and "Nada nuevo" in r.stdout
    assert en_la_rama(remoto) == {uno: "antes de saber"}


@pytest.mark.parametrize("minutos,vale", [(-3, False), (1, True), (177, True), (183, False), (60 * 24 * 40, False)])
def test_un_pronostico_solo_puede_ser_de_las_ultimas_3_horas(remoto: Path, tmp_path: Path, minutos: float, vale: bool) -> None:
    """Uno con fecha vieja se habría hecho sabiendo qué pasó, y mejoraría los aciertos que muestra la página."""
    nuevo = carpeta(tmp_path / "a", {hace(minutos): "x"})
    if vale:
        assert corre(remoto, "guardar", "pronostico", nuevo).returncode == 0
    else:
        rechaza(remoto, "pronostico", nuevo, "no es de las últimas 3 horas")


@pytest.fixture
def reloj(tmp_path: Path):
    """Un `date` que cree que es otra hora."""
    def pone(ahora: str) -> dict[str, str]:
        falso = tmp_path / "reloj/date"
        falso.parent.mkdir(exist_ok=True)
        falso.write_text(f"""#!/bin/bash
real={shutil.which("date")}; [[ " $* " == *" -d "* ]] || exec "$real" -d "{ahora}" "$@"
orden=(); for x in "$@"; do [[ $x != -*" "* ]] || x="{ahora} $x"; orden+=("$x"); done; exec "$real" "${{orden[@]}}"
""")
        falso.chmod(0o755)
        return {"PATH": f"{falso.parent}:{os.environ['PATH']}"}
    return pone


@pytest.mark.parametrize("ahora,nombre,vale", [
    ("2026-12-25 01:20Z", "2026/12/24/2230", True), ("2026-12-25 01:20Z", "2026/12/24/2219", False), ("2026-12-25 01:20Z", "2026/12/24/2220", True),
    ("2026-12-25 01:20Z", "2026/12/24/2430", False), ("2026-12-25 01:20Z", "2026/12/24/2370", False),
    ("2027-03-01 01:20Z", "2027/02/28/2350", True), ("2027-03-01 01:20Z", "2027/02/30/0000", False), ("2027-01-01 00:10Z", "2026/12/31/2340", True)])
def test_cerca_de_medianoche_solo_entran_horas_que_existen(remoto: Path, tmp_path: Path, reloj, ahora: str, nombre: str, vale: bool) -> None:
    """Comparadas como texto, las 24:30 de ayer y un 30 de febrero caen entre dos horas buenas."""
    r = corre(remoto, "guardar", "pronostico", carpeta(tmp_path / "a", {f"pronosticos/{nombre}.npz": "x"}), **reloj(ahora))
    assert r.returncode == (0 if vale else RECHAZO), r.stderr


def test_la_cuenta_crece_de_a_un_dia(remoto: Path, tmp_path: Path) -> None:
    guarda(remoto, tmp_path / "a", {CUENTA: UNO})
    guarda(remoto, tmp_path / "b", {CUENTA: UNO + DOS})
    for n, (trampa, porque) in enumerate((
            (contado("2026-12-01", mejor=1) + DOS + TRES, "ya contado"), (UNO, "ya contado"), ("", "ya contado"), (UNO + DOS + TRES + contado("2026-12-04"), "un día más"),
            (UNO + DOS + TRES[:-1], "un día más"), (UNO + DOS + TRES + '{"v":1,"dia', "un día más"),
            (UNO + DOS + TRES[:-9] + "\n", "no es la cuenta"), (UNO + DOS + '{"dia":"2026-12-03"}\n', "no es la cuenta"), (UNO + DOS + "[]\n", "no es la cuenta"),
            (UNO + DOS + contado("2026-02-30"), "no es la cuenta"), (UNO + DOS + contado(f"{datetime.now(timezone.utc):%Y-%m-%d}"), "no es la cuenta"),
            (UNO + DOS + contado("2026-12-01", mejor=1), "ya tenía el 2026-12-01"))):
        rechaza(remoto, "cuenta", carpeta(tmp_path / f"t{n}", {CUENTA: trampa}), porque)
    assert en_la_rama(remoto) == {CUENTA: UNO + DOS}


def test_un_dia_que_espero_sus_imagenes_se_anota_despues(remoto: Path, tmp_path: Path) -> None:
    guarda(remoto, tmp_path / "a", {CUENTA: TRES})
    guarda(remoto, tmp_path / "b", {CUENTA: TRES + DOS})
    assert en_la_rama(remoto) == {CUENTA: TRES + DOS}


def test_la_cuenta_de_varios_anos_se_sigue_guardando(remoto: Path, tmp_path: Path) -> None:
    """13 KB por día: con un tope para el archivo entero dejaba de contar a los cinco meses. El tope es por día."""
    def de(d: datetime, bytes_: int) -> str:
        return contado(f"{d:%Y-%m-%d}", x="x" * (bytes_ - len(contado("2026-12-01", x=""))))

    hoy = datetime.now(timezone.utc)
    anos = "".join(de(hoy - timedelta(days=402 - n), 13_000) for n in range(400))
    justo, pasado = de(hoy - timedelta(days=2), 100_000), de(hoy - timedelta(days=1), 100_001)
    ya_hay(remoto, tmp_path / "a", {CUENTA: anos})
    guarda(remoto, tmp_path / "b", {CUENTA: anos + justo})
    assert len(en_la_rama(remoto)[CUENTA]) == 400 * 13_000 + 100_000
    rechaza(remoto, "cuenta", carpeta(tmp_path / "c", {CUENTA: anos + justo + pasado}), "demasiado grande")


def test_borra_lo_de_mas_de_21_dias_y_deja_el_21(remoto: Path, tmp_path: Path) -> None:
    ya_hay(remoto, tmp_path / "a", {pron(dia(n), "0000"): "x" for n in (40, 22, 21, 2)})
    nuevo = hace(5)
    guarda(remoto, tmp_path / "b", {nuevo: "x"})
    assert set(en_la_rama(remoto)) == {pron(dia(21), "0000"), pron(dia(2), "0000"), nuevo}


@pytest.mark.parametrize("nombre", ["../fuera.npz", ".git/hooks/pre-push", "pronosticos/2026/12/25/0000.sh", "otro.json",
                                    f"ambiente/{AYER}/0000.npz", f"x/{hace(5)}"])
@pytest.mark.parametrize("que", ["pronostico", "cuenta"])
def test_no_acepta_un_archivo_que_no_conoce(remoto: Path, tmp_path: Path, nombre: str, que: str) -> None:
    nuevo = tmp_path / "a"
    nuevo.mkdir()
    carpeta(nuevo, {nombre.replace("../", "..%2f"): "malo"})
    rechaza(remoto, que, nuevo, "inesperado")


def test_cada_trabajo_entrega_solo_lo_suyo_y_uno(remoto: Path, tmp_path: Path) -> None:
    """El que calcula no puede tocar la cuenta de aciertos, ni el que cuenta agregar un pronóstico."""
    bueno, cuenta = {hace(5): "x"}, {CUENTA: UNO}
    rechaza(remoto, "pronostico", carpeta(tmp_path / "a", cuenta), "inesperado")
    rechaza(remoto, "cuenta", carpeta(tmp_path / "b", bueno), "inesperado")
    for n, que in enumerate(("pronostico", "cuenta")):
        rechaza(remoto, que, carpeta(tmp_path / f"c{n}", {**bueno, **cuenta}), "Se esperaba un archivo")
    rechaza(remoto, "pronostico", carpeta(tmp_path / "d", {**bueno, hace(15): "x"}), "Se esperaba un archivo")
    r = corre(remoto, "guardar", "todo", carpeta(tmp_path / "e", bueno))
    assert r.returncode == 1 and "QUÉ es" in r.stderr


def test_no_sigue_un_enlace_ni_guarda_algo_enorme(remoto: Path, tmp_path: Path) -> None:
    uno = hace(5)
    enlace = tmp_path / "a"
    (enlace / uno).parent.mkdir(parents=True)
    (enlace / uno).symlink_to("/etc/hostname")
    rechaza(remoto, "pronostico", enlace, "No es un archivo común")
    rechaza(remoto, "pronostico", carpeta(tmp_path / "b", {uno: "x" * 2_000_001}), "demasiado grande")
    guarda(remoto, tmp_path / "c", {uno: "x" * 2_000_000})


def test_revisar_dice_lo_mismo_sin_tocar_la_rama(remoto: Path, tmp_path: Path) -> None:
    """Es lo que decide si se envía al tablero, antes de guardar nada."""
    uno = hace(5)
    bien = corre(remoto, "revisar", "pronostico", carpeta(tmp_path / "a", {uno: "x"}))
    mal = corre(remoto, "revisar", "pronostico", carpeta(tmp_path / "b", {hace(300): "x"}))
    assert (bien.returncode, bien.stdout, mal.returncode) == (0, uno + "\n", RECHAZO)
    assert git(remoto, "for-each-ref") == ""


def test_abrir_con_dias_baja_solo_esos_y_la_cuenta(remoto: Path, tmp_path: Path) -> None:
    ya_hay(remoto, tmp_path / "a", {pron(dia(5), "0000"): "viejo", pron(AYER, "0000"): "ayer", CUENTA: UNO})
    copia = tmp_path / "copia"
    assert corre(remoto, "abrir", copia, AYER, dia(0)).returncode == 0
    assert {str(f.relative_to(copia)) for f in copia.rglob("*") if f.is_file() and ".git" not in f.parts} == {pron(AYER, "0000"), CUENTA}
    assert git(copia, "rev-list", "--objects", "--missing=print", "HEAD").count("\n?") == 1, "el día viejo no se bajó"

    entera = tmp_path / "entera"
    assert corre(remoto, "abrir", entera).returncode == 0
    assert (entera / pron(dia(5), "0000")).read_text() == "viejo"


def test_guardar_sobre_una_copia_parcial_no_pierde_los_otros_dias(remoto: Path, tmp_path: Path) -> None:
    viejos = {pron(dia(n), "0000"): str(n) for n in (3, 4, 5)}
    ya_hay(remoto, tmp_path / "a", viejos)
    nuevo = hace(30)
    guarda(remoto, tmp_path / "b", {nuevo: "nuevo"})
    assert en_la_rama(remoto) == {**viejos, nuevo: "nuevo"}


def test_lo_que_agrego_el_calculo_va_aparte(remoto: Path, tmp_path: Path) -> None:
    ya_hay(remoto, tmp_path / "a", {pron(AYER, "0000"): "ayer", CUENTA: UNO})
    copia, nuevo = tmp_path / "copia", tmp_path / "nuevo"
    corre(remoto, "abrir", copia, AYER, dia(0))
    carpeta(copia, {pron(dia(0), "0010"): "nuevo", "ambiente/gfs/2026122500.npz": "no va", CUENTA: UNO + DOS})
    assert corre(remoto, "nuevo", copia, nuevo).returncode == 0
    assert {str(f.relative_to(nuevo)): f.read_text() for f in nuevo.rglob("*") if f.is_file()} == {
        pron(dia(0), "0010"): "nuevo", CUENTA: UNO + DOS}


def test_dos_trabajos_a_la_vez_no_se_pisan(remoto: Path, tmp_path: Path) -> None:
    """Un `git` que, justo antes de la primera subida, deja subir al otro trabajo."""
    ya_hay(remoto, tmp_path / "a", {pron(AYER, "0000"): "ayer"})
    otro, hoy = carpeta(tmp_path / "otro", {CUENTA: UNO}), hace(5)
    real = shutil.which("git")
    intruso = tmp_path / "bin/git"
    intruso.parent.mkdir()
    intruso.write_text(f"""#!/bin/bash
if [[ " $* " == *" push "* && ! -e "{tmp_path}/ya" ]]; then touch "{tmp_path}/ya"; PATH="$LIMPIO" "{GUION}" guardar cuenta "{otro}"; fi
exec "{real}" "$@"
""")
    intruso.chmod(0o755)
    r = corre(remoto, "guardar", "pronostico", carpeta(tmp_path / "b", {hoy: "hoy"}),
              PATH=f"{intruso.parent}:{os.environ['PATH']}", LIMPIO=os.environ["PATH"])
    assert r.returncode == 0 and "Intento 1" in r.stderr
    assert en_la_rama(remoto) == {pron(AYER, "0000"): "ayer", hoy: "hoy", CUENTA: UNO}


def test_sin_red_no_empieza_de_cero(remoto: Path, tmp_path: Path) -> None:
    nuevo = carpeta(tmp_path / "a", {hace(5): "x"})
    r = corre(tmp_path / "no-existe.git", "guardar", "pronostico", nuevo)
    assert r.returncode == 1 and "tras 4 intentos" in r.stderr
    assert corre(tmp_path / "no-existe.git", "abrir", tmp_path / "copia", dia(0)).returncode != 0


def test_nada_nuevo_no_sube(remoto: Path, tmp_path: Path) -> None:
    guarda(remoto, tmp_path / "a", {hace(5): "x"})
    antes = git(remoto, "rev-parse", RAMA)
    for n in ("a", "vacia"):
        r = corre(remoto, "guardar", "pronostico", carpeta(tmp_path / n, {}))
        assert r.returncode == 0 and "Nada nuevo" in r.stdout
    assert git(remoto, "rev-parse", RAMA) == antes


def test_una_carpeta_que_no_existe_no_es_una_vacia(remoto: Path, tmp_path: Path) -> None:
    for orden in ("revisar", "guardar"):
        r = corre(remoto, orden, "pronostico", tmp_path / "no-hay")
        assert r.returncode == 1 and "No se pudo leer la carpeta" in r.stderr


@pytest.mark.parametrize("que", ["pronostico", "cuenta"])
def test_si_la_subida_llego_y_se_perdio_la_respuesta_termina_bien(remoto: Path, tmp_path: Path, que: str) -> None:
    """Un `git` cuya primera subida llega y dice que no. Lo mismo pasa al volver a correr un trabajo que ya guardó."""
    ya_hay(remoto, tmp_path / "a", {pron(AYER, "0000"): "ayer", CUENTA: UNO})
    falso, real = tmp_path / "bin/git", shutil.which("git")
    falso.parent.mkdir()
    falso.write_text(f"""#!/bin/bash
"{real}" "$@"; r=$?
if [[ " $* " == *" push "* && ! -e "{tmp_path}/ya" ]]; then touch "{tmp_path}/ya"; exit 1; fi
exit $r
""")
    falso.chmod(0o755)
    nuevo = {hace(5): "x"} if que == "pronostico" else {CUENTA: UNO + DOS}
    r = corre(remoto, "guardar", que, carpeta(tmp_path / "b", nuevo), PATH=f"{falso.parent}:{os.environ['PATH']}")
    assert r.returncode == 0 and "Intento 1" in r.stderr and "Nada nuevo" in r.stdout
    assert en_la_rama(remoto) == {pron(AYER, "0000"): "ayer", CUENTA: UNO, **nuevo}


@pytest.mark.parametrize("salidas, termina, esperas, nuevo", [
    ("0", 0, [], True),
    ("2 0", 0, ["60"], True),
    ("2 2 0", 0, ["60", "180"], True),
    ("2 2 2 0", 2, ["60", "180"], False),  # a la tercera falla se rinde, y la corrida queda en rojo
    ("2 3", 0, ["60"], False),
    ("3 0", 0, [], False),  # no hay imagen nueva: no es una falla y no se insiste
    ("1 0", 1, [], False),  # un error del programa no se arregla esperando
])
def test_si_una_fuente_falla_el_calculo_se_prueba_tres_veces(tmp_path, salidas, termina, esperas, nuevo):
    """El paso «Calcular» del flujo, tal cual, con un cálculo que falla las veces que se le diga."""
    flujo = yaml.safe_load((GUION.parents[1] / "workflows/tablero-tormentas.yml").read_text(encoding="utf-8"))
    paso = next(p for p in flujo["jobs"]["calcular"]["steps"] if p.get("id") == "calcula")
    (tmp_path / "salidas").write_text("\n".join(salidas.split()) + "\n")
    falsos = {
        "bin/python": 'case "$*" in *tormentas.ciclo*) n=$(head -1 "$RUNNER_TEMP/salidas"); sed -i.bak 1d "$RUNNER_TEMP/salidas"; exit "$n";; esac',
        "bin/sleep": 'echo "$1" >> "$RUNNER_TEMP/esperas"',
        ".github/scripts/tormentas-rama.sh": "",
    }
    carpeta(tmp_path, {n: f"#!/bin/bash\n{c}\n" for n, c in falsos.items()})
    for nombre in falsos:
        (tmp_path / nombre).chmod(0o755)
    (tmp_path / "python").mkdir()
    entorno = {**os.environ, "PATH": f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path), "GITHUB_OUTPUT": str(tmp_path / "sale")}
    r = subprocess.run(["bash", "-e", "-c", paso["run"]], cwd=tmp_path / "python", env=entorno, capture_output=True, text=True, timeout=30)
    leido = {n: (tmp_path / n).read_text().split() if (tmp_path / n).exists() else [] for n in ("esperas", "sale")}
    assert (r.returncode, leido["esperas"], "nuevo=si" in leido["sale"]) == (termina, esperas, nuevo), r.stderr
