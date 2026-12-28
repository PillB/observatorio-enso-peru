"""Días sorteados, uno tras otro: el aviso de un lugar que falta no se pierde, no se pega y no cambia, y nada tumba la corrida.

Tres revisiones hallaron, cada una, otra secuencia que nadie había escrito: dos corridas el mismo día, la sala que retrocede tres días con un
departamento en falta, el año que se cierra entre dos cortes de enero. Aquí se sortean, siempre las mismas, y se exigen reglas y no casos.
"""

from __future__ import annotations

import random
from datetime import date, datetime, time, timedelta, timezone
from typing import NamedTuple, Optional

import pytest

from enso.tablero import den_archivo, den_lista, den_sala, dengue
from enso.tablero.ext_base import FuenteCaida
from enso.tablero.ext_salud import fechas_se

#: Casos por semana de cada distrito al empezar; crecen 3 % por semana. Con Lima, que falte uno de los demás casi nunca es la quinta parte del país.
PARTEN = {"150132": 900, "150110": 700, "150143": 500, "070101": 90, "070106": 150, "021801": 240, "021809": 160, "130101": 300, "130102": 200,
          "110101": 60, "110201": 80, "200101": 220, "200601": 180, "200602": 90, "240101": 110, "240102": 40}
NOMBRES = {"02": "Áncash", "07": "Callao", "11": "Ica", "13": "La Libertad", "20": "Piura", "24": "Tumbes"}
PARTES = {"entero": 1.0, "nada": 0.0, "un quinto": 0.2}


class Mundo(NamedTuple):
    """Lo que ve la corrida un día, y qué trae la fuente de cada departamento."""
    hoy: date
    anio: int
    trae: dict[str, str]


def _hubo(codigo: str, anio: int, semana: int) -> int:
    return round(PARTEN[codigo] * 1.03 ** (semana - 30 + 52 * (anio - 2026)))


def _llego(anio: int, semana: int, corte: date) -> float:
    """Qué parte de sus casos ya se conoce. Antes del cuarto día el modelo no lo dice: aquí llegan parejo desde que la semana empieza."""
    dias, minimo = den_lista.dias((anio, semana), corte), den_lista.DIAS_MINIMOS
    return den_lista.completa(dias) if dias >= minimo else den_lista.completa(minimo) * max(0, dias + 7) / (minimo + 7)


def _sala(w: Mundo, corte: date) -> den_sala.Lectura:
    semanas = [s for s in range(1, 53) if fechas_se(w.anio, s)[0] < corte]
    casos = {c: [int(_hubo(c, w.anio, s) * _llego(w.anio, s, corte) * PARTES[w.trae.get(c[:2], "entero")]) for s in semanas] for c in PARTEN}
    casos = {c: v for c, v in casos.items() if any(v)}
    casos["150132"][0] += corte.toordinal() % 50  # cada corte trae algún caso nuevo de la primera semana
    return den_sala.Lectura(corte, w.anio, casos, [sum(v) for v in zip(*casos.values())], [])


def _del_anio(corte: date) -> int:
    """Desde el 5 de enero la sala solo muestra 2027."""
    return 2026 if corte < date(2027, 1, 5) else 2027


def _corre(w: Mundo, corte: date, carpeta) -> Optional[dict[str, str]]:
    """Los avisos de lugares que faltan, con su texto; ``None`` si la lectura no se aceptó, que es la única forma en que puede no salir la lista."""
    try:
        doc = dengue.arma(_sala(w, corte), carpeta, datetime.combine(w.hoy, time(23), timezone.utc))
    except FuenteCaida:
        return None
    return {a["texto"].partition(":")[0]: a["texto"] for a in doc["avisos"] if "desde el corte del" in a["texto"]}


def _cierra_2026(w: Mundo, carpeta) -> None:
    libros = {c: [_hubo(c, 2026, s) for s in range(1, den_archivo.semanas_del(2026) + 1)] for c in PARTEN}
    try:
        den_archivo.cierra(carpeta, 2026, w.hoy, libros)
    except FuenteCaida:
        pass


def _dura(texto: str, corte: date) -> bool:
    """Se dice doce semanas a lo más, desde la fecha que da el propio aviso."""
    desde = datetime.strptime(texto.partition("desde el corte del ")[2][:10], "%d/%m/%Y").date()
    return (corte - desde).days < den_archivo.FALTA_DIAS


class Memoria:
    """Lo que tendría que decir la lista, sin mirar cómo lo decide el programa."""

    def __init__(self) -> None:
        self.dicho: dict[str, str] = {}  # departamento → lo que se dice de él
        self.vistos: set[tuple[int, str]] = set()  # de cada año, los que alguna lectura aceptada trajo enteros, con una semana cerrada

    def exige(self, w: Mundo, corte: date, avisos: dict[str, str]) -> list[str]:
        cerradas = den_archivo.usables(w.anio, 52, corte)
        return [falla for d, nombre in NOMBRES.items() if (falla := self._de_uno(d, w, corte, avisos.get(nombre), cerradas))]

    def _de_uno(self, d: str, w: Mundo, corte: date, texto: Optional[str], cerradas: int) -> Optional[str]:
        trae, antes = w.trae.get(d, "entero"), self.dicho.get(d)
        if trae == "entero":
            return self._entero(d, w.anio, texto, cerradas)
        if texto is None:
            debia = self._tenia_que(d, w.anio, trae, corte, cerradas, antes)
            self._olvida(d, w.anio)
            return f"{d} trae {trae} y no se dice" if debia else None
        self.dicho[d] = texto
        return f"{d} cambió de texto: {antes} / {texto}" if antes and antes != texto and _dura(antes, corte) else None

    def _entero(self, d: str, anio: int, texto: Optional[str], cerradas: int) -> Optional[str]:
        if texto and not cerradas:
            return None  # el año recién empieza y no hay con qué saberlo
        self.dicho.pop(d, None)
        self.vistos |= {(anio, d)} if cerradas else set()
        return f"{d} volvió entero y se sigue diciendo" if texto else None

    def _olvida(self, d: str, anio: int) -> None:
        """Si dejó de decirse, lo guardado ya tampoco lo trae: solo volvería a salir si antes vuelve entero."""
        self.dicho.pop(d, None)
        self.vistos.discard((anio, d))

    def _tenia_que(self, d: str, anio: int, trae: str, corte: date, cerradas: int, antes: Optional[str]) -> bool:
        if antes:  # y con un quinto, solo si este año se le vio entero: si no, la única vara es el ritmo de diciembre
            return _dura(antes, corte) and (trae == "nada" or (anio, d) in self.vistos)
        return (anio, d) in self.vistos or (trae == "nada" and anio == 2027 and 1 <= cerradas <= 3)


def _antes_de_leer(que: str, azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> list[str]:
    """Lo que pasa ese día antes de la lectura buena: el año se cierra, la sala muestra un corte viejo, o vuelve a la tabla entera de 2026."""
    if que == "cierra" and w.hoy >= date(2027, 1, 18):
        _cierra_2026(w, carpeta)
    if que == "retrocede":  # se rechaza, o es de 2026 y se acepta: no cambia nada de lo que se sabe del año en curso
        otro = w.hoy - timedelta(days=azar.randint(2, 20))
        _corre(w._replace(anio=_del_anio(otro)), otro, carpeta)
    if que == "anio viejo" and w.anio == 2027 and (avisos := _corre(viejo := Mundo(w.hoy, 2026, {}), w.hoy, carpeta)) is not None:
        return memoria.exige(viejo, w.hoy, avisos)
    return []


def _un_dia(azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> tuple[Mundo, str, list[str]]:
    """Pasa de uno a cuatro días, cambia a veces lo que trae un departamento, y corre una o dos veces."""
    hoy, trae = w.hoy + timedelta(days=azar.randint(1, 4)), dict(w.trae)
    que = azar.choices(["igual", "cambia", "retrocede", "anio viejo", "cierra"], [5, 4, 2, 1, 1])[0]
    if que == "cambia":
        trae[azar.choice(sorted(NOMBRES))] = azar.choice(sorted(PARTES))
    w = Mundo(hoy, _del_anio(hoy), trae)
    fallas = _antes_de_leer(que, azar, w, carpeta, memoria)
    for avisos in [_corre(w, hoy, carpeta) for _ in range(azar.randint(1, 2))]:
        fallas += [] if avisos is None else memoria.exige(w, hoy, avisos)
    return w, f"{hoy} {que} {({d: x for d, x in trae.items() if x != 'entero'})}", fallas


#: Con doce ya fallan las versiones de antes. Para buscar más a fondo, suba el número: seiscientas tardan unos diez minutos.
SEMILLAS = 12


@pytest.mark.parametrize("semilla", range(SEMILLAS))
def test_ninguna_secuencia_de_dias_pierde_pega_o_cambia_el_aviso(semilla, tmp_path):
    """Falla si un departamento que falta deja de decirse, si uno entero se sigue diciendo, si el texto cambia mientras tanto (la incidencia sumaría un
    comentario), o si algo que no es un rechazo detiene la corrida."""
    azar, w, memoria = random.Random(semilla), Mundo(date(2026, 11, 20 + semilla % 9), 2026, {}), Memoria()
    dias, _ = [str(w.hoy)], memoria.exige(w, w.hoy, _corre(w, w.hoy, tmp_path))
    while w.hoy < date(2027, 2, 20):
        w, dia, fallas = _un_dia(azar, w, tmp_path, memoria)
        dias.append(dia)
        assert not fallas, "\n".join([*dias, *fallas])
