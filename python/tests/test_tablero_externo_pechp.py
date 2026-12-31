"""Informe diario del PECHP (enso/tablero/ext_pechp.py), contra los CSV reales del 27 de marzo de 2017 y del 23, 24, 28 y 29 de
diciembre de 2026. Lo esperado se leyó a mano de cada archivo; el llenado de Poechos se compara con el que publicó el SENAMHI."""

from __future__ import annotations

import csv
import io
import ssl
from datetime import date, datetime, timezone
from pathlib import Path

import pytest

from enso.fetch import INTERMEDIATES, FetchError
from enso.tablero import ext_pechp as p
from enso.tablero import ext_pechp_dias as dias
from enso.tablero import ext_ritmo, externo
from enso.tablero.ext_base import Contexto, FuenteCaida, desde_iso

AQUI = Path(__file__).parent / "fixtures/tablero/externo-pechp"
HOY = (AQUI / "2026-12-29.csv").read_bytes()


def al_dia(ahora: str) -> dict:
    """Una memoria con todos los informes leídos y ninguna cifra: así cada prueba del informe de hoy no habla de los viejos."""
    hoy = desde_iso(ahora).date()
    return {p.PECHP.id: {"version": dias.VERSION, "fallas": {}, "dias": {d: {} for d in dias._dias(date(2026, 11, 1), hoy)}}}


def lee(cuerpo: bytes = HOY, ahora: str = "2026-12-29T15:16:00Z"):
    return p.lee(Contexto(desde_iso(ahora), lambda clave, url: cuerpo, al_dia(ahora)))


def del_dia(dia: str):
    """La lectura de un informe archivado, a las 10:00 de Lima de su día, y sus indicadores por ``id``."""
    r = lee((AQUI / f"{dia}.csv").read_bytes(), f"{dia}T15:00:00Z")
    return r, {i["id"]: i for i in r.indicadores}


def cambia(viejo: str, nuevo: str) -> bytes:
    texto = HOY.decode("utf-8-sig")
    assert texto.count(viejo) == 1, viejo
    return texto.replace(viejo, nuevo).encode()


def test_los_caudales_y_poechos_son_los_del_informe():
    r, i = del_dia("2026-12-29")
    assert {k: i[k]["valor"] for k in ("caudal:PECHP-SULLANA", "caudal-maximo:PECHP-ARDILLA", "caudal:PECHP-SANCHEZ-CERRO", "caudal:PECHP-NACARA",
                                       "caudal:PECHP-POECHOS", "caudal-entrada:PECHP-POECHOS", "embalse-volumen:PECHP-POECHOS")} == {
        "caudal:PECHP-SULLANA": 2350, "caudal-maximo:PECHP-ARDILLA": 3178, "caudal:PECHP-SANCHEZ-CERRO": 1742, "caudal:PECHP-NACARA": 538,
        "caudal:PECHP-POECHOS": 2100, "caudal-entrada:PECHP-POECHOS": 2521.85, "embalse-volumen:PECHP-POECHOS": 121.5}
    assert {x["datosHasta"] for x in r.indicadores} == {"2026-12-29T12:00:00Z"}, "las 07:00 de Lima"
    assert all(x["nivel"] is None for x in r.indicadores), "el informe no trae umbrales: aquí no se inventa un color"
    assert r.censo == (8, 8) and r.avisos == []


def test_la_lluvia_del_operador_no_es_la_del_senamhi():
    """El 22 de diciembre cayeron 130 mm en la estación del SENAMHI en Piura; en Los Ejidos el operador midió 155."""
    _, i = del_dia("2026-12-23")
    assert (i["lluvia-dia:PECHP-EJIDOS"]["valor"], i["lluvia-dia:PECHP-CURUMUY"]["valor"]) == (155, 130)


def test_una_lluvia_en_blanco_no_es_un_cero():
    r, i = del_dia("2026-12-28")
    assert "lluvia-dia:PECHP-EJIDOS" not in i and i["lluvia-dia:PECHP-EL-CIRUELO"]["valor"] == 74.8
    assert "lluvia en 7 de 12" in r.detalle and "no se sabe si no llovió" in r.detalle


def test_poechos_cuadra_con_el_llenado_que_publica_el_senamhi():
    """68,4 hm³ el 28 de diciembre; ese día la capa del SENAMHI decía 16,05 %. Dan una capacidad de 426 hm³. Con otra unidad, no."""
    _, i = del_dia("2026-12-28")
    assert 420 < i["embalse-volumen:PECHP-POECHOS"]["valor"] / 0.1605 < 432


def test_si_las_cuentas_de_poechos_no_cuadran_no_se_publica_lo_que_entro():
    """28 de diciembre: (1208,54 − 1111,18) × 0,0864 da 8,41 hm³ y el informe dice que el volumen subió 1,5. El 29 sí cuadra: 53,1."""
    r, i = del_dia("2026-12-28")
    entra = i["caudal-entrada:PECHP-POECHOS"]
    assert (entra["valor"], entra["estado"]) == (None, "sin_dato") and "se contradice" in entra["motivo"]
    assert [c for c, _ in r.avisos] == ["tablero-fila-ilegible"] and "6.9 hm³" in r.avisos[0][1]
    assert i["caudal:PECHP-POECHOS"]["valor"] == 1600, "lo demás sigue"


@pytest.mark.parametrize("cambio, sale", [("54.09", 2521.85), ("54.20", None), ("52.11", 2521.85), ("52.00", None)])
def test_el_descuadre_se_mide_en_su_borde(cambio, sale):
    """(2521,85 − 1907,27) × 0,0864 = 53,0997: hasta 1 hm³ de diferencia pasa, a cualquier lado."""
    r = lee(cambia("INCREMENTO VOL\",mmc,PRESA,20,2006,200604,200604,,53.10", f"INCREMENTO VOL\",mmc,PRESA,20,2006,200604,200604,,{cambio}"))
    assert next(x["valor"] for x in r.indicadores if x["id"] == "caudal-entrada:PECHP-POECHOS") == sale


def test_un_informe_de_2017_se_lee_igual():
    _, i = del_dia("2017-03-27")
    assert i["caudal:PECHP-SANCHEZ-CERRO"]["valor"] == 3016
    assert i["caudal:PECHP-SULLANA"]["valor"] == 2434


def test_un_caudal_en_blanco_queda_sin_dato():
    r = lee(cambia("1670.00,1418.60,1670.00,45.00", ",1418.60,,45.00"))
    tambo = next(x for x in r.indicadores if x["id"] == "caudal:PECHP-TAMBOGRANDE")
    assert (tambo["valor"], tambo["estado"], r.censo) == (None, "sin_dato", (8, 7))


@pytest.mark.parametrize("viejo, nuevo, dice", [
    ("CAUDAL07H", "CAUDAL_07", "columnas"),
    ("SULLANA)\",m3/s", "SULLANA)\",l/s", "unidad"),
    ("2350.00,2072.00,2350.00", "\"2350,00\",2072.00,2350.00", "no se lee"),
    ("29/12/2026,\"RÍO CHIRA\",ARDILLA", "28/12/2026,\"RÍO CHIRA\",ARDILLA", "mezcla días"),
    ("\"RÍO CHIRA\",\"EL CIRUELO\"", "\"RÍO CHIRA\",ARDILLA", "dos veces"),
])
def test_un_cambio_de_formato_no_publica_nada(viejo, nuevo, dice):
    nuevo, viejo = (x if "\r\n" in HOY.decode("utf-8-sig") else x.replace("\r\n", "\n") for x in (nuevo, viejo))
    with pytest.raises(FuenteCaida, match=dice):
        lee(cambia(viejo, nuevo))


SULLANA = "2350.00,2072.00,2350.00"


def _aparta(lectura, codigo: str):
    """Lo que dicen los ríos de un punto, y todas las demás filas."""
    suyas = [i for i in lectura.indicadores if i["dimension"] == "rios" and i["ambito"]["codigo"] == codigo]
    return [(i["valor"], i["estado"], i["motivo"]) for i in suyas], [i for i in lectura.indicadores if i not in suyas]


@pytest.mark.parametrize("nuevo", ["2350.00,2072.00,235.00", "-2350.00,2072.00,2350.00", "2350000.00,2072.00,2350000.00", "2350.00,2072.00,15000.01", "nan,2072.00,2350.00"])
def test_una_cifra_que_no_puede_ser_deja_sin_dato_solo_a_su_punto(nuevo):
    lectura = lee(cambia(SULLANA, nuevo))
    (malos, demas), (_, antes) = _aparta(lectura, "PECHP-SULLANA"), _aparta(lee(), "PECHP-SULLANA")
    assert malos == [(None, "sin_dato", p.DUDOSO)] * 2 and demas == antes
    assert [c for c, _ in lectura.avisos] == ["tablero-fila-ilegible"] and "SULLANA" in lectura.avisos[0][1] and lectura.censo == (8, 7)


def test_el_tope_justo_todavia_vale():
    i = {x["id"]: x["valor"] for x in lee(cambia(SULLANA, "2350.00,2072.00,15000.00")).indicadores}
    assert i["caudal-maximo:PECHP-SULLANA"] == 15000


def _con(cambios: dict) -> bytes:
    """El informe del 29 con otras casillas: {(clave, columna): texto}."""
    filas = p._filas(HOY)
    for (clave, columna), texto in cambios.items():
        filas[clave][columna] = texto
    salida = io.StringIO()
    escribe = csv.DictWriter(salida, list(filas[p.ENTRADA]))
    escribe.writeheader()
    escribe.writerows(filas.values())
    return salida.getvalue().encode()


RIO = list(p.RIOS)


def test_dos_cifras_malas_son_de_su_punto_y_tres_un_cambio_de_formato():
    mal = {(k, "CAUDAL07H"): "99999" for k in RIO[:3]}
    r = lee(_con(dict(list(mal.items())[:2])))
    assert (r.censo, len(r.avisos)) == ((8, 6), 2)
    with pytest.raises(FuenteCaida, match="3 cifras que no pueden ser"):
        lee(_con(mal))


def test_las_columnas_cambiadas_de_sitio_no_publican_nada():
    """Con el máximo y el caudal de las 07:00 al revés, los puntos donde son iguales pasarían; los demás delatan el cambio."""
    filas = p._filas(HOY)
    with pytest.raises(FuenteCaida, match="no pueden ser"):
        lee(_con({(k, a): filas[k][b] for k in RIO for a, b in (("CAUDAL07H", "MAXIMO24H"), ("MAXIMO24H", "CAUDAL07H"))}))


@pytest.mark.parametrize("texto", ["-88.00", "800.1"])
def test_una_lluvia_que_no_puede_ser_no_toca_el_caudal_del_mismo_punto(texto):
    r = lee(_con({(("RÍO CHIRA", "ARDILLA"), "PRECIP24H"): texto}))
    i = {x["id"]: x for x in r.indicadores}
    assert (i["lluvia-dia:PECHP-ARDILLA"]["estado"], i["lluvia-dia:PECHP-ARDILLA"]["motivo"]) == ("sin_dato", p.DUDOSO)
    assert i["caudal:PECHP-ARDILLA"]["valor"] == 1875 and len(r.avisos) == 1
    llenas = sum(x["valor"] is not None for x in r.indicadores if x["id"].startswith("lluvia-dia"))
    assert f"lluvia en {llenas} de 12" in r.detalle


@pytest.mark.parametrize("clave, columna, sin", [
    (p.SALE, "PROMEDIO24H", "caudal-entrada:PECHP-POECHOS"), (p.CAMBIO, "PROMEDIO24H", "caudal-entrada:PECHP-POECHOS"),
    (p.ENTRADA, "PROMEDIO24H", "caudal-entrada:PECHP-POECHOS"), (p.VOLUMEN, "CAUDAL07H", "embalse-volumen:PECHP-POECHOS")])
def test_una_cifra_mala_de_poechos_quita_lo_que_depende_de_ella(clave, columna, sin):
    r = lee(_con({(clave, columna): "99999"}))
    assert {x["id"] for x in r.indicadores if x["motivo"] == p.DUDOSO} == {sin} and len(r.avisos) == 1


@pytest.mark.parametrize("cuerpo", [b"", b"<html>No hay datos para la fecha solicitada.</html>", HOY[:700], HOY.split(b"\n")[0] + b"\n", "ñ".encode("latin1") + HOY])
def test_una_respuesta_vacia_cortada_o_que_no_es_la_tabla_no_se_lee(cuerpo):
    with pytest.raises(FuenteCaida):
        lee(cuerpo)


def test_un_informe_viejo_queda_atrasado_y_uno_de_manana_no_se_cree():
    assert {x["estado"] for x in lee(ahora="2026-12-31T00:00:00Z").indicadores} == {"vigente"}, "36 horas justas"
    tarde = lee(ahora="2026-12-31T00:01:00Z").indicadores
    assert {x["estado"] for x in tarde} == {"atrasado"} and "29/12" in tarde[0]["motivo"]
    with pytest.raises(FuenteCaida, match="futura"):
        lee(ahora="2026-12-28T15:00:00Z")


def test_pide_hoy_y_despues_ayer_en_hora_de_lima(monkeypatch):
    class Reloj(datetime):
        @classmethod
        def now(cls, tz=None):  # 02:30 UTC del 30: en Lima todavía es 29
            return datetime(2026, 12, 30, 2, 30, tzinfo=timezone.utc).astimezone(tz)

    class Cliente:
        def get(self, urls, archive):
            self.urls = urls
            raise FetchError("HTTP 404", [])
    monkeypatch.setattr(p, "datetime", Reloj)
    c = Cliente()
    with pytest.raises(FetchError):
        externo.DIALOGOS[p.CLAVE](c, p.PAGINA)
    assert c.urls == [f"https://servicios.regionpiura.gob.pe/datosh/csv/2026-12-{d}" for d in (29, 28)]


def test_el_intermedio_que_el_servidor_no_manda_esta_en_el_archivo_y_llega_a_una_raiz_conocida():
    ctx = ssl.create_default_context(cafile=str(INTERMEDIATES))
    suyo = [c for c in ctx.get_ca_certs() if ("commonName", "Thawte TLS RSA CA G1") in [x for r in c["subject"] for x in r]]
    assert len(suyo) == 1 and ("commonName", "DigiCert Global Root G2") in [x for r in suyo[0]["issuer"] for x in r]


def test_su_atraso_es_del_pechp_y_se_dice_desde_la_una_de_la_tarde_del_dia_siguiente():
    r = lee()
    assert ext_ritmo.explica(p.PECHP, r, desde_iso("2026-12-30T17:59:00Z")) is None
    assert "PECHP" in ext_ritmo.explica(p.PECHP, r, desde_iso("2026-12-30T18:01:00Z")).dice


def test_poechos_puede_perder_agua():
    """El 29 el volumen subió 53,1 hm³. Si hubiera bajado lo mismo con las cuentas al revés, el informe seguiría valiendo."""
    filas = p._filas(HOY)
    entra, sale, cambio = (filas[k] for k in (p.ENTRADA, p.SALE, p.CAMBIO))
    entra["PROMEDIO24H"], sale["PROMEDIO24H"] = sale["PROMEDIO24H"], entra["PROMEDIO24H"]
    cambio["PROMEDIO24H"] = f"-{cambio['PROMEDIO24H']}"
    fila = next(i for i in p._poechos(p.Informe(filas, desde_iso("2026-12-29T12:00:00Z")))[0] if i["id"] == "caudal-entrada:PECHP-POECHOS")
    assert (fila["valor"], fila["estado"]) == (float(entra["PROMEDIO24H"]), "vigente")


def _sin(cuerpo: bytes, columnas: tuple[str, ...]) -> bytes:
    texto = cuerpo.decode("utf-8-sig")
    lector = csv.DictReader(io.StringIO(texto))
    filas = [{**f, **dict.fromkeys(columnas, "")} for f in lector]
    salida = io.StringIO()
    escribe = csv.DictWriter(salida, lector.fieldnames)
    escribe.writeheader()
    escribe.writerows(filas)
    return salida.getvalue().encode()


def test_un_informe_sin_ningun_caudal_es_una_fuente_caida():
    with pytest.raises(FuenteCaida, match="ningún río"):
        lee(_sin(HOY, ("CAUDAL07H", "MAXIMO24H")))


def test_lo_que_faltaba_sigue_faltando_cuando_el_informe_envejece():
    """Una fila sin dato no pasa a «atrasada»: atrasada quiere decir que hubo una cifra y que es vieja."""
    r = lee(_sin(HOY, ("CAUDAL07H",)), "2026-12-31T15:00:00Z")
    estados = {i["id"]: i["estado"] for i in r.indicadores}
    assert (estados["caudal:PECHP-SULLANA"], estados["caudal-maximo:PECHP-SULLANA"]) == ("sin_dato", "atrasado")


def test_el_tablero_lo_lee_en_cada_corrida():
    assert (p.PECHP, p.lee) in externo.LECTORES and externo.DIALOGOS[p.CLAVE] is p.dialogo
