"""Los cortes de luz: qué cuenta como de hoy, cuál lleva color y qué se dice cuando la tabla falta o es vieja.

La tabla de ejemplo es inventada, con las columnas que escribe ``n8n/lib/luz.js``. La corrida es del 24 de diciembre, 10:19 de Lima.
"""

from datetime import timedelta

import pytest
from enso.tablero import ext_luz, ext_ritmo, externo
from enso.tablero.ext_base import FuenteCaida, desde_iso
from tests.test_tablero_externo import FIXTURES, contexto

AHORA = "2026-12-24T15:19:00Z"
CUERPO = (FIXTURES / "cortes-luz.csv").read_text(encoding="utf-8")


def _lee(cuerpo: str = CUERPO, ahora: str = AHORA):
    ctx = contexto(ahora, estado={})
    ctx.pedir = lambda clave, url: cuerpo.encode()
    conteos = {i["id"]: i for i in ext_luz.cortes_de_luz(ctx).indicadores}
    ficha, filas, _ = externo.lee_fuente(ext_luz.UNO, ext_luz.uno_por_uno, ctx)
    return conteos, {i["id"]: i for i in filas}, ficha


def test_cuenta_los_del_ultimo_dia_sin_repetidos_ni_retirados():
    """Empezaron en 24 horas el 06, 07, 08 y 09; el 05 repite al 06 y el 04 lo retiró la fuente."""
    conteos, _, _ = _lee()
    assert conteos["luz-cortes:PE"]["valor"] == 4
    assert (conteos["luz-abiertos:PE"]["valor"], conteos["luz-abiertos:PE"]["denominador"]) == (2, None)
    assert {k[-2:]: i["valor"] for k, i in conteos.items() if k.startswith("luz-cortes") and i["valor"]} == {"PE": 4, "02": 1, "12": 1, "14": 1, "19": 1, "20": 1}


def test_solo_lleva_color_el_imprevisto_aun_sin_retorno():
    _, cortes, _ = _lee()
    assert {k: i["nivel"]["original"] for k, i in cortes.items() if i["nivel"]} == {
        "luz-sin-retorno:90000008-12": "naranja", "luz-sin-retorno:90000008-19": "naranja", "luz-sin-retorno:90000006-14": "naranja"}
    assert "Retorno anotado: 24/12 07:35" in cortes["luz-otro:90000007-02"]["nombre"]
    assert "Corte programado" in cortes["luz-otro:90000009-20"]["nombre"]
    assert "más de un día" in cortes["luz-otro:90000003-06"]["nombre"]
    assert not any("90000002" in k for k in cortes), "pasados tres días ya no se lista"


@pytest.mark.parametrize("edad, usuarios, previsto, tono", [
    (8, 49_999, True, "naranja"), (8.1, None, True, "rojo"), (23, 49_999, False, "naranja"), (0.1, 50_000, False, "rojo"), (0.1, None, True, "naranja")])
def test_las_horas_dan_rojo_solo_con_un_retorno_previsto_que_no_llega(edad, usuarios, previsto, tono):
    assert ext_luz.color(edad, usuarios, previsto) == tono


def test_una_hora_de_retorno_que_no_ha_llegado_no_es_luz_de_vuelta():
    _, cortes, _ = _lee(CUERPO.replace("2026-12-24 07:35:00,0.58", "2026-12-24 18:00:00,11"))
    assert cortes["luz-sin-retorno:90000007-02"]["nombre"].endswith("Retorno previsto: 24/12 18:00")


@pytest.mark.parametrize("motivo, familia", [("Falla", "luz-sin-retorno"), ("Programado", "luz-otro")])
def test_uno_de_hace_mas_de_un_dia_sigue_mientras_su_retorno_previsto_no_llegue(motivo, familia):
    """El 02 empezó hace cuatro días: sin hora de retorno ya no se lista, y con una que no ha llegado, sí."""
    fila = next(l for l in CUERPO.splitlines() if l.startswith("90000002"))
    conteos, cortes, _ = _lee(CUERPO.replace(fila, fila.replace("10:00:00,,", "10:00:00,2026-12-24 20:00:00,", 1).replace("Falla", motivo)))
    suyo = cortes[f"{familia}:90000002-11"]
    assert suyo["nombre"].endswith("Retorno previsto: 24/12 20:00")
    assert (suyo["nivel"] or {}).get("original") == ("rojo" if motivo == "Falla" else None)
    assert (conteos["luz-abiertos:PE"]["valor"], conteos["luz-cortes:PE"]["valor"]) == (3 if motivo == "Falla" else 2, 4)


def test_una_copia_se_dice_en_las_cuentas_y_en_las_dos_fichas_y_sigue_listando():
    conteos, cortes, ficha = _lee("# por copia: no respondió (HTTP 503)\n" + CUERPO)
    dice = "Copia con datos hasta el 24/12 a las 09:40: OSINERGMIN no se pudo leer"
    assert {(i["estado"], i["motivo"]) for i in conteos.values()} == {("atrasado", "Copia de las 24 horas hasta el 24/12 a las 09:40: OSINERGMIN no se pudo leer")}
    assert ficha["detalle"] == dice and "luz-sin-retorno:90000006-14" in cortes


def test_de_una_copia_de_casi_un_dia_se_cuentan_las_24_horas_que_terminan_con_ella():
    """Con datos hasta las 09:40 del 24 y leída 23 horas después: medidas desde ahora, las 24 horas solo miraban una y daban 0."""
    conteos, cortes, _ = _lee("# por copia: no respondió\n" + CUERPO, ahora="2026-12-25T13:40:00Z")
    assert (conteos["luz-cortes:PE"]["valor"], conteos["luz-cortes:PE"]["estado"]) == (4, "atrasado")
    assert len({k.split(":")[1][:8] for k in cortes} & {f"9000000{n}" for n in (6, 7, 8, 9)}) == 4, "los que cuenta también se listan"


def test_una_copia_de_mas_de_un_dia_no_lista_cortes_ni_dice_cuantos_hubo():
    """Un 0 diría que no hubo ninguno en las últimas 24 horas, y no se sabe."""
    conteos, cortes, ficha = _lee("# por copia: no respondió\n" + CUERPO, ahora="2026-12-25T15:19:00Z")
    assert {k: (i["valor"], i["estado"]) for k, i in conteos.items()} == {"luz-cortes:PE": (None, "sin_dato"), "luz-abiertos:PE": (None, "sin_dato")}
    assert conteos["luz-cortes:PE"]["motivo"].startswith("Copia con datos hasta el 24/12") and (cortes, ficha["estado"]) == ({}, "atrasado")


@pytest.mark.parametrize("ahora, fichas", [(AHORA, {"osinergmin-luz"}), ("2026-12-25T15:19:00Z", {"osinergmin-luz", "osinergmin-cortes"})])
def test_si_se_uso_la_copia_la_incidencia_no_culpa_a_la_institucion(ahora, fichas):
    ctx = contexto(ahora, estado={})
    ctx.pedir = lambda clave, url: ("# por copia: no respondió\n" + CUERPO).encode()
    leidas = [externo.lee_fuente(f, lee, ctx)[0] for f, lee in ext_luz.LECTORES]
    ext_ritmo.por_avisar(ctx, leidas, ctx.atrasos)
    ctx.ahora = desde_iso(ahora) + timedelta(days=2)  # sigue igual dos días después
    assert {a["fuente"]: a["causa"] for a in ext_ritmo.por_avisar(ctx, leidas, ctx.atrasos)} == dict.fromkeys(fichas, ext_ritmo.LECTURA)


def test_el_texto_libre_de_la_empresa_no_se_publica():
    _, cortes, _ = _lee()
    assert cortes and not any("inventado" in i["nombre"] for i in cortes.values())


def test_una_tabla_vieja_no_lista_cortes_como_de_hoy():
    conteos, cortes, ficha = _lee(ahora="2026-12-25T15:19:00Z")
    assert conteos["luz-cortes:PE"]["valor"] is None and "24/12 a las 09:40" in conteos["luz-cortes:PE"]["motivo"]
    assert (cortes, ficha["estado"]) == ({}, "atrasado")


@pytest.mark.parametrize("cuerpo", [
    "", CUERPO.splitlines()[0], CUERPO.replace("registrado,", "anotado,"), CUERPO.replace("2026-12-24 08:00:00", "24/12/2026 08:00"),
    CUERPO.replace("140308", "990308"), CUERPO.replace("140308", "149901"), CUERPO[:CUERPO.index(",Falla,Fen")]])
def test_una_tabla_que_cambio_o_llego_cortada_no_se_lee_a_medias(cuerpo):
    with pytest.raises(FuenteCaida):
        _lee(cuerpo)
