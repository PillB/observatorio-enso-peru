"""El calendario adelantado: lo inventado repite lo de hace un año, y la ronda de verdad corre encima. Un programa que se detiene en un mes que no ha vivido tiene que verse aquí."""
from __future__ import annotations

import itertools
import json
import shutil
from datetime import date, timedelta

import pytest

pytest.importorskip("numpy")

from test_cadenas_documento import carpeta  # noqa: E402, F401 — fixture
from test_cadenas_ronda import mundo  # noqa: E402, F401 — fixture

from enso.cadenas import ronda as r  # noqa: E402
from enso.cadenas.pronostico_panel import DatosNoSirven  # noqa: E402
from enso.cadenas.refresco import Clave, Dato  # noqa: E402
from tools import cadenas_futuro as f  # noqa: E402

D = date.fromisoformat


def _vale(dias, serie):
    return {str(x[2]): (x[3], str(x[4])) for suyas in dias.values() for x in suyas if x[0] == serie}


def test_cada_dia_inventado_es_el_mismo_dia_de_la_semana_de_hace_un_ano():
    lunes, cerrado = D("2026-01-05"), D("2026-07-29")
    filas = {Clave("p", "L", str(lunes + timedelta(days=i))): Dato(float(i), str(lunes + timedelta(days=i + 1))) for i in range(364) if lunes + timedelta(days=i) != cerrado}
    salen = _vale(f.por_dia(filas, D("2028-02-07")), "p")
    assert (salen["2026-01-06"], salen["2027-01-04"], salen["2027-01-05"]) == ((1.0, "2026-01-07"), (0.0, "2027-01-05"), (1.0, "2027-01-06"))
    assert salen["2028-01-04"][0] == 1.0 and max(salen) == "2028-02-07", "el segundo año sale del primero"
    assert str(cerrado + f.UN_ANO) not in salen, "el día que el mercado cerró tampoco hay precio un año después"


def test_lo_que_se_leyo_de_una_vez_no_llega_con_anos_de_demora():
    salen = _vale(f.por_dia({Clave("p", "L", "2026-01-05"): Dato(1.0, "2026-12-31"), Clave("p", "L", "2026-12-31"): Dato(2.0, "2026-12-31")}, D("2027-01-04")), "p")
    assert salen["2026-01-05"] == (1.0, "2026-12-31") and salen["2027-01-04"] == (1.0, "2027-01-14")


def test_un_lugar_que_recien_entro_sigue_con_su_ultima_semana_hasta_tener_un_ano():
    semanas = [str(D("2026-01-05") + timedelta(weeks=i)) for i in range(52)]
    filas = {Clave(quien, "L", s): Dato(float(i), s) for quien, desde in (("viejo", 0), ("nuevo", 46)) for i, s in [*enumerate(semanas)][desde:]}
    dias = f.por_dia(filas, D("2027-12-27"))
    viejo, nuevo = _vale(dias, "viejo"), _vale(dias, "nuevo")
    assert (viejo["2027-01-04"][0], nuevo["2027-01-04"][0], len(nuevo)) == (0.0, 51.0, 6 + 52)
    assert nuevo["2027-11-29"][0] == 47.0, "con un año cumplido, vuelve al de hace un año"


def test_lo_mensual_repite_el_ano_anterior_y_no_cambia_lo_que_ya_salio():
    filas = {Clave("i", "PE", "2025-11-01"): Dato(1.0, "2025-12-01"), Clave("i", "PE", "2026-11-01"): Dato(2.0, "2026-12-01")}
    salen = f.por_mes(filas, D("2028-02-01"))
    assert {k.fecha: d.valor for k, d in salen.items()} == {"2025-11-01": 1.0, "2026-11-01": 2.0, "2027-11-01": 1.0, "2028-11-01": 1.0}
    assert salen[Clave("i", "PE", "2027-11-01")].publicado == "2027-12-01"


def test_el_canal_sigue_dia_a_dia_aunque_la_rama_no_lo_traiga(tmp_path):
    """El 1 de enero de 2027 su fuente no contestaba y la rama no lo tenía: el ensayo decía que esa fuente fallaría, y en la ronda de verdad no falla. Pasa por un 29 de febrero."""
    fin = D("2028-03-02")
    filas = f.entera(tmp_path, r.datos_riego.ARCHIVO, fin)
    por_serie = {k.serie: sorted(x.fecha for x in filas if x.serie == k.serie) for k in filas}
    assert por_serie and all(dias[-1] == str(fin) and "2028-02-29" in dias for dias in por_serie.values())


def test_un_reporte_se_corre_entero_y_su_serie_sigue_donde_estaba():
    parte = {"nodos": [{"id": "vias", "hoy": {"valor": 22, "fecha": "2026-12-31"}, "serie": [["2026-12-30", 14], ["2026-12-31", 22]]}], "caminos": [{"fecha": "2026-12-31", "cortes": [{"desde": "2026-12-29", "que": "huaico"}]}]}
    sale = f.movida(parte, D("2027-01-04"))
    assert sale["nodos"][0]["hoy"]["fecha"] == "2027-01-03" and sale["caminos"][0]["cortes"][0] == {"desde": "2027-01-01", "que": "huaico"}
    assert sale["nodos"][0]["serie"] == [["2026-12-30", 14], ["2026-12-31", 22], ["2027-01-01", 22], ["2027-01-02", 22], ["2027-01-03", 22]]


def test_cada_fuente_de_verdad_tiene_como_adelantarse(tmp_path):
    """El 1 de enero, tres que llegaron después (ENFEN y los dos informes del INEI) detenían el ensayo del lunes con «KeyError: nodos»."""
    hoy, partes = D("2027-01-04"), tmp_path / "partes"
    shutil.copytree(f.cadenas_refresca.FIJOS / "partes", partes)
    for ident in ("vias", "diesel"):
        (partes / f"{ident}.json").write_text(json.dumps({"nodos": [{"id": ident, "hoy": {"valor": 1, "fecha": "2026-12-31"}}]}), encoding="utf-8")
    with f.httpx.Client(transport=f.httpx.MockTransport(f._sin_red)) as cliente:
        fuentes = f.cadenas_refresca.otras(cliente, tmp_path, hoy)
    mundo = f.Mundo(tmp_path, [], hoy)
    hasta = {x.id: x.hasta(mundo._otra(x, hoy).lee()) for x in fuentes if x.id not in r.ENTERAS}
    assert hasta.pop("vias") == hasta.pop("diesel") == "2027-01-03"
    assert hasta and hasta == {x: next(y for y in fuentes if y.id == x).hasta(json.loads((partes / f"{x}.json").read_text(encoding="utf-8"))) for x in hasta}


def _adelantadas(mundo, hoy):  # noqa: F811
    reales = mundo.piezas()
    return f.Mundo(mundo.rama, r.SIEA, hoy + timedelta(days=30)).piezas(reales._replace(de_dias=reales.de_dias[:1]), hoy, sella=False)


def test_en_cada_fecha_solo_se_sabe_lo_que_ya_se_habia_publicado(mundo):  # noqa: F811
    mundo.dice["siea-precio-lima"] = [(s, lugar, dia, v, dia + timedelta(days=3)) for s, lugar, dia, v, _ in mundo.dice["siea-precio-lima"]]
    mundo.corre()
    desde, hoy = D("2027-01-01"), D("2027-01-14")
    p = _adelantadas(mundo, hoy)
    filas = sorted(itertools.chain(*p.de_dias[0].lee(desde, hoy).values()), key=lambda x: x[2])
    assert desde <= filas[0][2] <= filas[-1][2] < hoy and max(x[4] for x in filas) <= hoy
    assert max(d.publicado for d in p.otras[0].lee()["filas"].values()) <= str(hoy)


def test_el_ensayo_de_un_lunes_sella_con_la_hora_de_ese_lunes(mundo, tmp_path, monkeypatch):  # noqa: F811
    """Con el reloj de verdad, los dos sellos se negaban: «solo se sella ese lunes o el martes». Aquí no hay datos, así que se detienen después, por eso."""
    mundo.corre()
    lunes = D("2099-01-05")
    for sello in (f.pronostico_sello, f.pronostico_canasta_sello):
        monkeypatch.setattr(sello, "codigo", lambda: "el guardado")
    p = f.Mundo(mundo.rama, [], D("2027-01-31")).piezas(mundo.piezas(), lunes, sella=True)
    for hace, con_el_de_verdad in ((p.sella, f.pronostico_sello.en_la_rama), (p.sella_canasta, f.pronostico_canasta_sello.en_la_rama)):
        with pytest.raises((ValueError, OSError)) as ensayo:
            hace(tmp_path, tmp_path / "rama", lunes)
        with pytest.raises(DatosNoSirven, match="solo se sella ese lunes o el martes"):
            con_el_de_verdad(tmp_path, tmp_path / "rama", lunes)
        assert "solo se sella" not in str(ensayo.value)


@pytest.fixture
def adelanta(mundo, tmp_path):  # noqa: F811
    """La ronda del 31 de diciembre ya corrió; de ahí, a las fechas que se pidan."""
    mundo.corre()
    antes = mundo.archivos()

    def corre(*fechas):
        mal = f.corre(mundo.rama, tmp_path / "sale", [*map(D, fechas)], lambda rama, hoy: mundo.piezas())
        assert mundo.archivos() == antes, "la rama de verdad no se toca"
        return {str(k): v for k, v in mal.items()}, {x: json.loads((tmp_path / "sale" / f"{x}.json").read_text(encoding="utf-8")) for x in fechas}
    return corre


def test_la_ronda_de_verdad_sigue_al_dia_en_cada_fecha(adelanta):
    mal, docs = adelanta("2027-03-04", "2027-01-14")
    assert mal == {"2027-01-14": [], "2027-03-04": []}
    assert [docs[x]["datosHasta"] for x in ("2027-01-14", "2027-03-04")] == ["2027-01-10", "2027-02-28"]


def test_un_programa_que_se_detiene_en_un_mes_nuevo_se_ve_con_su_fecha_y_su_nombre(adelanta, monkeypatch):
    de_verdad = r.sustitutos.arma

    def no_conoce_marzo(datos, corte, *x):
        if corte.month == 3:
            raise KeyError("marzo")
        return de_verdad(datos, corte, *x)
    monkeypatch.setattr(r.sustitutos, "arma", no_conoce_marzo)
    mal, _ = adelanta("2027-02-25", "2027-03-04")
    assert mal["2027-02-25"] == [] and [x.split(":")[0] for x in mal["2027-03-04"]] == ["Lo que se come en lugar de la papa"] and "marzo" in mal["2027-03-04"][0]


def test_un_documento_que_se_quedo_atras_no_pasa_por_bueno():
    estado = {"fuentes": [{"nombre": "SIEA", "falla": None}]}
    assert f._mal(estado, "2027-02-28", D("2027-03-08")) == [], "el lunes todavía vale el domingo de la semana anterior"
    assert f._mal(estado, "2027-02-28", D("2027-03-10")) == ["el documento se quedó en el 2027-02-28"]


def test_termina_con_1_si_una_sola_fecha_salio_mal(monkeypatch, tmp_path):
    for mal, sale in (({D("2027-01-14"): [], D("2027-03-04"): ["algo"]}, 1), ({D("2027-01-14"): []}, 0)):
        monkeypatch.setattr(f, "corre", lambda *x, mal=mal: mal)
        assert f.main(["--rama", str(tmp_path), "--sale", str(tmp_path / "x"), "--fechas", "2027-01-14,2027-03-04"]) == sale
