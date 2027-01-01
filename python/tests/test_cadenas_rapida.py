"""La historia de la lluvia en la versión que se lee a diario: que el pedido se espere, que un hueco no sea un cero y que otra versión no pase."""

from __future__ import annotations

import io
import json
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
np = pytest.importorskip("numpy")
pytest.importorskip("numcodecs")

from enso.cadenas import cultivos_rapida as rapida  # noqa: E402


# --- el pedido --------------------------------------------------------------------------------------------------------------

class Servir:
    """Contesta como ClimateSERV: un número de pedido, cuánto va y, al final, un zip."""

    def __init__(self, *avances: float):
        self.avances, self.pedidos = list(avances), []

    def __call__(self, que: str, **opciones) -> bytes:
        self.pedidos.append((que, opciones))
        if que == "submitDataRequest/":
            return b'["pedido-7"]'
        assert opciones == {"id": "pedido-7"}
        if que == "getDataRequestProgress/":
            return json.dumps([self.avances.pop(0) if len(self.avances) > 1 else self.avances[0]]).encode()
        sale = io.BytesIO()
        with zipfile.ZipFile(sale, "w") as z:
            z.writestr("leeme.txt", b"no es esto")
            z.writestr("pedido-7.nc", b"la lluvia")
        return sale.getvalue()


def test_se_espera_a_que_este_listo_y_recien_se_recoge():
    servir, esperas = Servir(0.0, 41.9, 100.0), []
    assert rapida.baja(servir, date(2017, 1, 1), date(2017, 6, 30), esperas.append) == b"la lluvia"
    assert [q for q, _ in servir.pedidos] == ["submitDataRequest/", *["getDataRequestProgress/"] * 3, "getFileForJobID/"] and len(esperas) == 2
    pedido = servir.pedidos[0][1]
    assert (pedido["datatype"], pedido["operationtype"], pedido["begintime"], pedido["endtime"]) == (226, 7, "01/01/2017", "06/30/2017")


def test_un_pedido_que_falla_o_no_termina_se_dice():
    with pytest.raises(RuntimeError, match="no pudo armar del 2017-01-01 al 2017-06-30"):
        rapida.baja(Servir(12.0, -1), date(2017, 1, 1), date(2017, 6, 30), lambda s: None)
    with pytest.raises(TimeoutError, match="no terminó"):
        rapida.baja(Servir(99.0), date(2017, 1, 1), date(2017, 6, 30), lambda s: None, veces=3)


def test_los_medios_anios_cubren_todos_los_dias_una_sola_vez():
    partes = list(rapida.medios_anios(date(2027, 1, 2)))
    assert partes[0] == (date(2000, 6, 8), date(2000, 6, 30)) and partes[-1] == (date(2027, 1, 1), date(2027, 1, 2))
    assert all(b[0] - a[1] == timedelta(1) for a, b in zip(partes, partes[1:]))


# --- lo que llega -----------------------------------------------------------------------------------------------------------

def _nc(unidad: bytes = b"mm", corrida: float = 0.0) -> bytes:
    """Dos días sobre una rejilla que sobra una celda por lado, como la de SERVIR."""
    h5py = pytest.importorskip("h5py")
    sale = io.BytesIO()
    with h5py.File(sale, "w") as h:
        h["latitude"], h["longitude"] = np.array([-5.05, -4.95, -4.85]) + corrida, np.array([-80.95, -80.85, -80.75, -80.65])
        h["time"] = np.array([0, 86400], "int32") + int(np.datetime64("2017-03-01", "s").astype("int64"))
        h["precipitation_amount"] = np.arange(24, dtype="float32").reshape(2, 3, 4) - 6
        h["precipitation_amount"].attrs["units"] = unidad
    return sale.getvalue()


def test_cada_celda_va_a_su_sitio_y_un_valor_negativo_es_sin_dato():
    dias, x = rapida.lee(_nc(), np.array([-4.95, -4.85]), np.array([-80.85, -80.75]))
    assert list(map(str, dias)) == ["2017-03-01", "2017-03-02"]
    np.testing.assert_array_equal(x, [[[np.nan, 0], [3, 4]], [[11, 12], [15, 16]]])


def test_otra_unidad_u_otra_rejilla_se_rechazan():
    with pytest.raises(ValueError, match="se esperaba mm"):
        rapida.lee(_nc(b"mm/hr"), np.array([-4.95]), np.array([-80.85]))
    with pytest.raises(ValueError, match="la rejilla cambió"):
        rapida.lee(_nc(corrida=0.05), np.array([-4.95]), np.array([-80.85]))


def test_un_dia_que_no_vino_no_es_un_dia_seco():
    dias = np.array(["2023-12-30", "2024-01-01"], "datetime64[D]")
    todos, x = rapida.seguidos(dias, np.array([[[3.0]], [[0.0]]]))
    assert [str(d) for d in todos] == ["2023-12-30", "2023-12-31", "2024-01-01"] and np.isnan(x[1, 0, 0]) and x[2, 0, 0] == 0
    pedidos = []
    assert rapida.rellena(todos, x, lambda d: pedidos.append(d) or np.array([[7.5]])) == ["2023-12-31"] == pedidos and x.ravel().tolist() == [3.0, 7.5, 0.0]
    with pytest.raises(ValueError, match="dos veces"):
        rapida.seguidos(dias[[0, 0]], x[:2])


def test_si_lo_bajado_no_es_de_la_version_que_se_lee_no_sirve():
    """En abril de 2023 la definitiva y la rápida coinciden en menos de la mitad de las celdas."""
    hoy = np.linspace(0, 40, 100).reshape(10, 10)
    assert rapida.misma_version(hoy + 0.05, hoy) == 1.0
    otra = hoy.copy()
    otra[0, :3] *= 2
    otra[0, 0] = 9
    with pytest.raises(ValueError, match="97 % de las celdas coincide"):
        rapida.misma_version(otra, hoy)


def test_la_rejilla_es_la_de_la_nasa_sobre_el_peru():
    lat, lon = rapida.rejilla()
    assert (len(lat), len(lon)) == (189, 132)
    np.testing.assert_allclose([lat[0], lat[-1], lon[0], lon[-1]], [-18.55, 0.25, -81.55, -68.45])
