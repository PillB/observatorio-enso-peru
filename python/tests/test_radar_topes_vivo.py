"""Los topes de descarga cuando además hay un pronóstico que espera las imágenes: ni lo viejo deja sin lugar a lo de ahora, ni se queda sin él."""
from __future__ import annotations

from datetime import timedelta

import pytest

from tests.radar_mentira import AHORA, Senamhi, guardadas
from tests.test_radar_senamhi import cada_5, chico, entre, fuerte, registro  # noqa: F401
from tools import equipo, radar_plan as plan, radar_senamhi as rs

SIN_VER = timedelta(hours=48)


class Decima(bytes):
    def __len__(self) -> int:
        return super().__len__() // 10


class DiezVecesMenos(Senamhi):
    """Las listas también pesan la décima parte: sin achicarlas, las 864 de un día gastarían 78 MB en vez de 8."""

    def _sirve(self, url):
        r = super()._sirve(url)
        return r._replace(cuerpo=Decima(r.cuerpo)) if "station=" in url else r


@pytest.fixture
def senamhi(tmp_path, monkeypatch):
    """Los topes y el peso de cada imagen (0,7 MB), los de verdad pero diez veces más chicos."""
    for nombre in ("TOPE_RECUPERA", "TOPE_RECUPERA_VIVO", "TOPE_LLUVIA", "TOPE_LLUVIA_VIVO", "TOPE_VIEJAS_VIVO", "TOPE_VIVAS", "TOPE_DIA", "MAXIMO_IMAGEN"):
        monkeypatch.setattr(rs, nombre, getattr(rs, nombre) // 10)
    monkeypatch.setattr(rs, "RECUPERA", 3)
    equipo.cambia_estado(tmp_path, vivo=True)
    s = DiezVecesMenos()
    s.pesa = 70_000
    return s


def recuperadas(raiz) -> int:
    return sum(v["recuperadas"] for v in registro(raiz))


def espera_mas_larga(raiz, desde, hasta) -> timedelta:
    """Lo más que estuvo Piura sin una imagen nueva."""
    horas = [desde, *(h for h in guardadas(raiz, "PIU") if h >= desde), hasta]
    return max(b - a for a, b in zip(horas, horas[1:]))


def test_siempre_prendida_y_con_lluvia_sin_parar_la_ultima_nunca_tiene_mas_de_25_minutos(tmp_path, senamhi):
    """Mirado en cada momento y no al final: lo que se deja de bajar por el tope se recupera horas después, y para el pronóstico ya no sirve."""
    s = senamhi
    s.llueve = fuerte
    edades = []
    for _ in range(80):
        s.pasan(tmp_path, 0.5)
        edades += [s.ahora - max(guardadas(tmp_path, clave)) for clave in ("PIU", "LIM")]
    assert max(edades) <= timedelta(minutes=25) and s.en_un_dia() <= rs.TOPE_DIA


def test_se_recupera_la_tormenta_que_cayo_mientras_dormia(tmp_path, senamhi):
    """Después de un día seco ya van 235 MB: si lo viejo contara junto con eso, no volvería a pedirse nunca."""
    s = senamhi
    s.pasan(tmp_path, 26)
    durmio = s.ahora
    s.llueve = entre(durmio + timedelta(hours=1), 3)
    s.ahora += timedelta(hours=8)
    s.pasan(tmp_path, 5)
    assert cada_5(plan.media_hora(durmio + timedelta(hours=1, minutes=30)), 2) <= set(guardadas(tmp_path, "PIU"))
    assert s.en_un_dia() <= rs.TOPE_DIA


@pytest.mark.parametrize("sigue, horas, cada", [(False, 20, 15), (True, 26, 35)])
def test_al_volver_de_dos_dias_de_lluvia_lo_viejo_no_deja_al_pronostico_sin_imagenes(tmp_path, senamhi, sigue, horas, cada):
    """Si después está seco, cada 10 minutos. Si sigue lloviendo un día entero en los tres radares, cuando no alcanza pasa a cada media hora, y nunca se
    detiene."""
    s = senamhi
    s.llueve = lambda radar, hora: fuerte(radar, hora) if sigue or hora < AHORA + SIN_VER else ()
    s.pasan(tmp_path, 1)
    antes, s.ahora = recuperadas(tmp_path), AHORA + SIN_VER
    s.pasan(tmp_path, horas)
    assert espera_mas_larga(tmp_path, AHORA + SIN_VER, s.ahora - timedelta(minutes=10)) <= timedelta(minutes=cada)
    viejas = recuperadas(tmp_path) - antes
    assert 0.8 * rs.TOPE_RECUPERA_VIVO < viejas * s.pesa <= rs.TOPE_RECUPERA_VIVO * (1 + horas // 24) and s.en_un_dia() <= rs.TOPE_DIA
    assert not any("es el tope" in a for v in registro(tmp_path) for a in v.get("avisos", []))
