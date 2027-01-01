"""Los enlaces de la página de umbrales: qué pasa cuando la fuente cambia. Las respuestas son sintéticas, con la forma de las reales del 30-12-2026."""

import io
import json
import re
import zipfile

import conftest
import httpx
import pytest
import yaml

from tools import check_links, umbrales_enlaces as u

PDF, XLSX = "https://cdn.www.gob.pe/f/precios-30-12-2026.pdf", "https://cdn.www.gob.pe/f/coe-mtc.xlsx"
PAGINA = b"<html><title>Papa Blanca</title><body>" + b"Papa Blanca 1458 4.28 4.33 4.05 " * 30 + b"</body></html>"


def pdf(linea: str) -> bytes:
    """Un PDF de una línea, armado a mano para no depender de otra biblioteca."""
    flujo = f"BT /F1 12 Tf 20 100 Td ({linea}) Tj ET".encode()
    partes = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
              b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 200]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
              b"<</Length %d>>stream\n%s\nendstream" % (len(flujo), flujo), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, donde = b"%PDF-1.4\n", []
    for n, p in enumerate(partes, 1):
        donde.append(len(out))
        out += b"%d 0 obj" % n + p + b"endobj\n"
    tabla = b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % d for d in donde)
    return out + tabla + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % len(out)


def xlsx(*celdas: str) -> bytes:
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>" + "".join(f"<si><t>{c}</t></si>" for c in celdas) + "</sst>")
        fila = "".join(f'<c t="s"><v>{i}</v></c>' for i in range(len(celdas)))
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData><row>{fila}</row></sheetData></worksheet>")
    return b.getvalue()


BUENO = pdf("Papa Blanca 1458 1646 Kilogramo 1.00 4.28 4.33 4.05")


@pytest.mark.parametrize("nombre, url, estado, cuerpo, espera, dice", [
    ("como hoy", PDF, 200, BUENO, "ok", "dice lo que debe"),
    ("otro PDF con la misma dirección", PDF, 200, pdf("Papa Blanca 1458 1646 Kilogramo 1.00 4.50 4.61 4.20"), "cambio", "ya no dice"),
    ("la descarga se cortó", PDF, 200, BUENO[:120], "cambio", "no se puede leer"),
    ("una página de aviso en lugar del PDF, aunque nombre la cifra", PDF, 200, PAGINA, "otro-tipo", ".pdf"),
    ("lo borraron", PDF, 404, b"<h1>404</h1>", "roto", "404"),
    ("no encontrada, con HTTP 200", PDF, 200, b"<title>P\xc3\xa1gina no encontrada</title>" + b" x" * 600, "soft-404", "no encontrada"),
    ("rechaza a la red de GitHub", PDF, 418, b"", "bloqueo", "418"),
    ("se cayó", PDF, 503, b"", "5xx", "503"),
    ("el Excel de hoy", XLSX, 200, xlsx("Vías terrestres", "14", "134"), "ok", "dice lo que debe"),
    ("el Excel cambió de orden", XLSX, 200, xlsx("Vías terrestres", "134", "14"), "cambio", "ya no dice"),
])
def test_cada_forma_de_cambiar_de_una_fuente_se_nota(nombre, url, estado, cuerpo, espera, dice):
    busca = (r"Papa Blanca .* 4\.33",) if url == PDF else (r"V[ií]as terrestres 14 134",)
    cliente = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(estado, content=cuerpo)))
    veredicto, detalle = u.pide(cliente, url, busca)
    assert veredicto == espera, detalle
    assert dice in detalle


def test_el_aviso_semanal_junta_los_dos_reportes_y_no_se_cierra_con_uno_sin_comprobar(capsys):
    """El paso que cierra el issue toma la dirección de «NO SE SABE»: con otra forma la perdería y cerraría sin prueba."""
    pasos = yaml.safe_load((conftest.ROOT.parent / ".github/workflows/probe-sources.yml").read_text(encoding="utf-8"))["jobs"]["links"]["steps"]
    corre = next(p["run"] for p in pasos if p.get("id") == "links")
    assert re.search(r"tools\.umbrales_enlaces \| tee -a .*links\.txt", corre)
    u.informa({"a": {"url": PDF, "veredicto": "5xx", "detalle": "HTTP 503", "fichas": []}})
    linea = capsys.readouterr().out.splitlines()[0]
    assert re.split(r"\s+", linea)[3].removesuffix(":") == PDF


def test_sin_respuesta_no_es_roto_y_si_nadie_responde_no_es_todo_bien(capsys):
    def cae(_):
        raise httpx.ConnectError("Connection reset by peer")
    enlaces = {"coen": {"url": PDF, "busca": [], "fichas": ["fallecidos-lluvias"]}}
    res = u.corre(enlaces, httpx.Client(transport=httpx.MockTransport(cae)))
    assert res["coen"]["veredicto"] == "sin-respuesta"
    assert u.informa(res) == 2
    assert "Connection reset by peer" in capsys.readouterr().out


def test_una_falla_dice_que_enlace_que_paso_y_que_fichas_lo_usan(capsys):
    cliente = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=pdf("Otra cosa"))))
    res = u.corre({"precios": {"url": PDF, "busca": [r"4\.33"], "fichas": ["precio-papa"]}}, cliente)
    assert u.informa(res) == 1
    linea = capsys.readouterr().out.splitlines()[0]
    assert linea.startswith(f"ROTO  {PDF}: cambio,"), "así lo lee el paso que cierra el issue"
    assert all(x in linea for x in ("precios", "cambio", r"4\.33", PDF, "precio-papa"))


def test_que_dice_solo_habla_de_enlaces_que_la_ficha_tiene(tmp_path):
    assert sum(bool(e["busca"]) for e in u.lista().values()) >= 10
    (tmp_path / "fuentes.json").write_text(json.dumps({"enlaces": {"a": {"url": PDF}, "b": {"url": XLSX}}, "fichas": {"papa": ["a"]}}))
    (tmp_path / "que-dice.json").write_text(json.dumps({"fichas": {"papa": {"enlace": "b", "dice": "x", "busca": ["y"]}}}))
    with pytest.raises(ValueError, match="papa"):
        u.lista(tmp_path)


def test_un_rechazo_a_esta_red_no_cuenta_como_enlace_roto():
    assert [check_links.judge("https://x.gob.pe/a", s, b"")[0] for s in (401, 418, 429, 451)] == ["bloqueo"] * 4
    assert check_links.judge("https://x.gob.pe/a", 404, b"")[0] == "roto"
