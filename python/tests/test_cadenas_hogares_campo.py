"""Quién gana y quién pierde en el campo, contra cuentas a mano."""
import zipfile

import pytest

np = pytest.importorskip("numpy")
pd = pytest.importorskip("pandas")

from enso.cadenas import hogares_campo as c  # noqa: E402
from tools import cadenas_hogares as lector  # noqa: E402


def _hogares():
    # Uno vende el doble de lo que compra y pesa 1; el otro no vende y pesa 3.
    return pd.DataFrame({"CONGLOME": ["a", "b"], "factor": [1.0, 3.0], "venta": [2000.0, 0.0], "comida": [1000.0, 1000.0], "pagado": [5000.0, 5000.0], "zona": "campo"})


def test_gana_el_que_vende_mas_y_se_pesa_cada_hogar():
    s = c.resumen(_hogares(), "zona").loc["campo"]
    assert s["venden_mas"] == 25 and s["venden_algo"] == 25
    assert s["de_cada_100"] == pytest.approx(100 * (100 - 3 * 100) / 20000)
    assert s["chacra_que_empata"] == 2


def test_perder_cosecha_puede_mas_que_el_precio():
    """Vende 2000: con 20 % menos a 10 % más, entran 1760; pierde 240, más los 100 de la compra."""
    assert c.cambio(_hogares(), cosecha=0.8).tolist() == pytest.approx([-340, -100])


def test_la_chacra_que_empata_deja_el_promedio_en_cero():
    t = _hogares()
    veces = c.resumen(t, "zona").loc["campo", "chacra_que_empata"]
    assert (t["factor"] * c.cambio(t, chacra=veces)).sum() == pytest.approx(0)
    assert c.ganan_si(t, (0.4, 1)).to_dict() == {0.4: 0, 1: 25}


def test_el_rango_cuenta_barrios_y_no_hogares():
    azar = np.random.default_rng(1)
    vende = np.repeat(azar.integers(0, 2, 50), 20) * 2000.0
    t = pd.DataFrame({"CONGLOME": np.repeat(np.arange(50), 20), "factor": 1.0, "venta": vende, "comida": 1000.0, "pagado": 5000.0, "z": 1})
    p = (vende > 0).mean()
    assert c.resumen(t, "z")["mas_menos"].item() == pytest.approx(196 * np.sqrt(p * (1 - p) / 50))


@pytest.mark.parametrize("codigo,es", [("1610", True), ("1302", True), ("1213", False), ("1706", False), ("1802", False), ("2012", False),
                                       ("3100", True), ("3600", False), ("4125", True), ("4107", False), ("4115", False)])
def test_que_cuenta_como_comida(codigo, es):
    assert c.es_comida(pd.Series([codigo])).item() is es


def test_con_ruido_en_los_dos_precios_la_verdad_queda_en_medio():
    azar = np.random.default_rng(2)
    cierto, a = azar.normal(0, 0.2, 4000), pd.Series(np.repeat(["x", "y"], 2000))
    tienda = pd.Series(cierto + azar.normal(0, 0.1, 4000)) + (a == "x") * 5
    chacra = pd.Series(1.3 * cierto + azar.normal(0, 0.1, 4000))
    abajo, arriba = c.dos_pendientes(chacra, tienda, a)
    assert abajo == pytest.approx(1.3 * 0.8, abs=0.04) and arriba == pytest.approx((1.69 * 0.04 + 0.01) / (1.3 * 0.04), abs=0.05)


def test_suma_las_ventas_de_cada_modulo_y_solo_las_de_comida(tmp_path):
    for (modulo, termina, codigo, soles), filas in zip(lector.VENTAS, ([("1610", 100.0), ("1213", 900.0), ("1302", np.nan)], [("4203", 20.0)], [("3600", 500.0), ("3100", 30.0)], [("4113", 4.0)])):
        t = pd.DataFrame(filas, columns=[codigo.lower(), soles.lower()]).assign(conglome="1", vivienda="1", hogar="11")
        t.to_stata(tmp_path / termina, write_index=False)
        with zipfile.ZipFile(tmp_path / f"966-Modulo{modulo}.zip", "w") as z:
            z.write(tmp_path / termina, f"enaho02-2024-{termina}")
    f = pd.DataFrame({"CONGLOME": ["1", "2"], "VIVIENDA": "1", "HOGAR": "11"})
    assert lector.con_ventas(tmp_path, f, 2024)["venta"].tolist() == [154.0, 0.0]


def test_los_cambios_son_de_doce_meses_y_no_pasan_de_2024(tmp_path):
    meses = pd.period_range("2022-01", "2025-12", freq="M").astype(str)
    sube = np.exp(0.02 * np.arange(len(meses)))
    pd.DataFrame({"serie": "precio-chacra-cierre.papa", "lugar": "PE", "fecha": meses + "-01", "valor": sube ** 2}).to_csv(tmp_path / "c.csv", index=False)
    pd.DataFrame({"serie": "precio-consumidor.papa", "lugar": "15", "fecha": meses + "-05", "valor": sube}).to_csv(tmp_path / "p.csv", index=False)
    t = lector._cambios(lector.argparse.Namespace(chacra=tmp_path / "c.csv", precios=tmp_path / "p.csv"))
    assert len(t) == 24 and str(t["mes"].max()) == "2024-12"
    assert t["tienda"].tolist() == pytest.approx([0.24] * 24) and t["chacra"].tolist() == pytest.approx([0.48] * 24)
