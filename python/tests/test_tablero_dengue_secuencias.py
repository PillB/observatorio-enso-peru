"""Días sorteados, uno tras otro: el aviso de un lugar que falta no se pierde, no se pega y no cambia, y nada tumba la corrida.

Cada revisión halló otra secuencia que nadie había escrito: dos corridas el mismo día, la sala que retrocede tres días con un departamento en falta, el
año que se cierra entre dos cortes de enero, el que alguien ya comprobó y se pierde otra vez, dos departamentos que faltan a la vez y uno vuelve antes.
Aquí se sortean, siempre las mismas, y se exigen reglas y no casos. Es un brote inventado, parejo, que sube o que baja: prueba que no se pierde la cuenta, no
cuánto se detecta.
"""

from __future__ import annotations

import json
import random
from datetime import date, datetime, time, timedelta, timezone
from typing import NamedTuple, Optional

import pytest

from enso.tablero import den_archivo, den_lista, den_sala, dengue
from enso.tablero.ext_base import FuenteCaida
from enso.tablero.ext_salud import fechas_se

#: Casos por semana de cada distrito en la semana 30. Con Lima, que falte uno de los demás casi nunca es la quinta parte del país. Si falta ella, la
#: lectura espera a que otros dos cortes la repitan.
PARTEN = {"150132": 900, "150110": 700, "150143": 500, "070101": 90, "070106": 150, "021801": 240, "021809": 160, "130101": 300, "130102": 200,
          "110101": 60, "110201": 80, "200101": 420, "200601": 180, "200602": 90, "240101": 110, "240102": 40, "250101": 100}
#: Lo que puede faltar: los departamentos, menos Ucayali, y Sullana, que es de Piura.
NOMBRES = {"02": "Áncash", "07": "Callao", "11": "Ica", "13": "La Libertad", "15": "Lima", "20": "Piura", "24": "Tumbes", "2006": "Provincia de Sullana, Piura"}
PARTES = {"entero": 1.0, "nada": 0.0, "un quinto": 0.2, "un tercio": 0.33}


class Mundo(NamedTuple):
    """Lo que ve la corrida un día, y qué trae la fuente de cada lugar."""
    hoy: date
    anio: int
    trae: dict[str, str]
    crece: float
    ritmo: dict[str, float] = {}  # cuánto cambian los casos de cada departamento de diciembre a enero; si no se dice, todos igual

    def parte(self, lugar: str) -> float:
        """Qué parte de sus casos trae. Si le falta algo al departamento y a una de sus provincias, lo que quede de lo que queda; y sin una provincia, un
        departamento tampoco está entero."""
        suyos = {c: n for c, n in PARTEN.items() if c.startswith(lugar)}
        return sum(n * PARTES[self.trae.get(c[:2], "entero")] * PARTES[self.trae.get(c[:4], "entero")] for c, n in suyos.items()) / sum(suyos.values())


def _hubo(w: Mundo, codigo: str, anio: int, semana: int) -> int:
    return round(PARTEN[codigo] * w.crece ** (semana - 30 + 52 * (anio - 2026)) * (w.ritmo.get(codigo[:2], 1) if anio == 2027 else 1))


def _llego(anio: int, semana: int, corte: date) -> float:
    """Qué parte de sus casos ya se conoce. Antes del cuarto día el modelo no lo dice: aquí llegan parejo desde que la semana empieza."""
    dias, minimo = den_lista.dias((anio, semana), corte), den_lista.DIAS_MINIMOS
    return den_lista.completa(dias) if dias >= minimo else den_lista.completa(minimo) * max(0, dias + 7) / (minimo + 7)


def _sala(w: Mundo, corte: date) -> den_sala.Lectura:
    semanas = [s for s in range(1, 53) if fechas_se(w.anio, s)[0] < corte]
    casos = {c: [int(_hubo(w, c, w.anio, s) * _llego(w.anio, s, corte) * w.parte(c)) for s in semanas] for c in PARTEN}
    casos = {c: v for c, v in casos.items() if any(v)}
    casos["250101"][0] += corte.toordinal() % 10  # cada corte trae algún caso nuevo de la primera semana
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


def _cierra_2026(w: Mundo, carpeta) -> bool:
    libros = {c: [_hubo(w, c, 2026, s) for s in range(1, den_archivo.semanas_del(2026) + 1)] for c in PARTEN}
    try:
        return den_archivo.cierra(carpeta, 2026, w.hoy, libros)
    except FuenteCaida:
        return False


def _desde(texto: str) -> date:
    """El corte desde el que falta, como lo da el propio aviso."""
    return datetime.strptime(texto.partition("desde el corte del ")[2][:10], "%d/%m/%Y").date()


def _dura(texto: str, corte: date) -> bool:
    """Se dice doce semanas a lo más."""
    return (corte - _desde(texto)).days < den_archivo.FALTA_DIAS


def _de_mas(w: Mundo, avisos: dict[str, str]) -> list[str]:
    """Las provincias que se dicen sin que a su departamento se le haya quitado nada, y Ucayali. Los de ``NOMBRES`` los mira ``Memoria``."""
    quitados = {NOMBRES[d[:2]] for d, x in w.trae.items() if x != "entero"}
    return [f"nadie quitó {nombre}, y se dice que falta" for nombre in avisos if nombre not in NOMBRES.values() and nombre.rpartition(", ")[2] not in quitados]


class Memoria:
    """Lo que tendría que decir la lista, sin mirar cómo lo decide el programa: de cada lugar, qué parte de sus casos traía cuando estaba bien. Falta si baja
    de la cuarta parte de eso, o de la mitad de lo de diciembre en las tres primeras semanas del año, y vuelve con la mitad."""

    def __init__(self) -> None:
        self.dicho: dict[str, tuple[tuple[int, bool], str]] = {}  # lugar → de qué año era la lectura, si tenía una semana cerrada, y lo que se dice de él
        self.tenia: dict[str, tuple[float, float]] = {}  # lo que traía cada uno de los que faltan, mientras no vuelva: este año y al terminar el otro
        self.traia: dict[tuple[int, str], float] = {}  # de cada año, lo que traían los demás en la última lectura aceptada con una semana cerrada
        self.diciembre: dict[str, float] = {}  # lo que trae cada lugar en la tabla de 2026 que quedó guardada, con la que se compara enero
        self.comprobados: dict[str, str] = {}  # lugar → la fecha con que alguien lo anotó, hasta que vuelve

    def exige(self, w: Mundo, corte: date, avisos: dict[str, str]) -> list[str]:
        cerradas, fallas = den_archivo.usables(w.anio, 52, corte), _de_mas(w, avisos)
        for lugar, nombre in NOMBRES.items():
            if len(lugar) == 2 or NOMBRES[lugar[:2]] not in avisos:  # si se dice el departamento, no se dice su provincia
                mira = self._faltaba if lugar in self.tenia else self._se_dice if nombre in avisos else self._no_se_dice
                fallas.append(mira(lugar, w, corte, avisos.get(nombre), cerradas))
        if w.anio == 2026:
            self.se_guarda(w)
        return [f"{corte}: {f}" for f in fallas if f]

    def _faltaba(self, d: str, w: Mundo, corte: date, texto: Optional[str], cerradas: int) -> Optional[str]:
        if texto:
            return self._se_sigue_diciendo(d, w, corte, texto, cerradas)
        parte, antes = w.parte(d), self.dicho[d][1]
        falta = parte < den_archivo.VUELVE * min(self.tenia[d])
        if d in self.comprobados and (falta or not cerradas):
            return None  # con el año recién empezado no se sabe si volvió, y lo que se anotó sigue valiendo
        self._deja(d, w)
        return f"{d} trae {parte:.0%} y no se dice" if falta and _dura(antes, corte) else None

    def _se_sigue_diciendo(self, d: str, w: Mundo, corte: date, texto: str, cerradas: int) -> Optional[str]:
        if d in self.comprobados:
            return f"{d} está comprobado y se dice"
        if cerradas and w.parte(d) >= den_archivo.VUELVE * max(self.tenia[d]):
            return f"{d} volvió, con {w.parte(d):.0%}, y se sigue diciendo"
        return self._otro_texto(d, (w.anio, bool(cerradas)), texto, corte)

    def _otro_texto(self, d: str, cuando: tuple[int, bool], texto: str, corte: date) -> Optional[str]:
        """La incidencia sumaría un comentario. Cambia al empezar el año y al cerrar su primera semana, porque se compara con otra cosa."""
        (de, antes), self.dicho[d] = self.dicho[d], (cuando, texto)
        return f"{d} cambió de texto: {antes} / {texto}" if antes != texto and cuando == de and _dura(antes, corte) else None

    def se_guarda(self, w: Mundo) -> None:
        """Una tabla de 2026: la de un día, la de un corte viejo que la sala volvió a mostrar, o el año cerrado. Lo que falta sin que nadie lo note pasa a ser lo
        que traía."""
        self.diciembre = {d: w.parte(d) for d in NOMBRES}
        self.traia.update({(2026, d): p for d, p in self.diciembre.items() if p >= den_archivo.FALTA * self.traia.get((2026, d), 1.0) and d not in self.tenia})
        self.tenia = {d: (este, max(antes, self.diciembre[d])) for d, (este, antes) in self.tenia.items()}

    def rotos(self, trae: dict[str, str]) -> list[str]:
        """Los lugares a los que hoy les falta algo, y los que no estaban enteros en la tabla de 2026 que quedó guardada."""
        return sorted({d for d, x in trae.items() if x != "entero"} | {d for d, p in self.diciembre.items() if p < 1 and len(d) == 2})

    def _se_dice(self, d: str, w: Mundo, corte: date, texto: str, cerradas: int) -> Optional[str]:
        """Uno que no faltaba. Con el año recién empezado puede ser uno de 2026 del que todavía no se sabe si volvió; y si en enero llegó a medias sin que se
        notara, el programa puede compararlo con eso o con diciembre."""
        parte, antes = w.parte(d), self.traia.get((w.anio - 1, d), 1.0)
        ya, limite = _desde(texto) < corte, self._limite(w, cerradas)  # uno que ya se había dicho falta hasta que vuelva la mitad
        de_antes = ya and _desde(texto).year < w.anio or limite > den_archivo.FALTA and parte < limite * antes
        este = antes if de_antes else self.traia.get((w.anio, d)) or antes
        self.dicho[d], self.tenia[d] = ((w.anio, bool(cerradas)), texto), (este, antes)
        traia = max(self.tenia[d])
        return f"{d} trae {parte:.0%}, traía {traia:.0%}, y se dice que falta" if cerradas and parte >= (den_archivo.VUELVE if ya else limite) * traia else None

    def _no_se_dice(self, d: str, w: Mundo, _: date, __: None, cerradas: int) -> Optional[str]:
        """De un lugar que ya traía menos de la mitad, y nadie lo notó, pueden quedar muy pocos casos para ver que perdió el resto."""
        if not cerradas:
            return None
        parte, antes = w.parte(d), self.diciembre[d] if self._limite(w, cerradas) > den_archivo.FALTA else 0.0
        traia, self.traia[w.anio, d] = self.traia.get((w.anio, d)) or 0.0, parte
        falta = parte < den_archivo.FALTA * traia if traia > 0.5 else parte < den_archivo.VUELVE * antes if antes > 0.5 else False
        return f"{d} trae {parte:.0%}, traía {traia:.0%}, en 2026 {antes:.0%}, y no se dice" if falta else None

    @staticmethod
    def _limite(w: Mundo, cerradas: int) -> float:
        """En las tres primeras semanas del año se compara también con diciembre, y basta con que falte más de la mitad."""
        return den_archivo.VUELVE if w.anio == 2027 and cerradas <= 3 else den_archivo.FALTA

    def _deja(self, d: str, w: Mundo) -> None:
        """Volvió, o pasaron las doce semanas: desde ahí se compara con lo que trae."""
        del self.dicho[d], self.tenia[d]
        self.comprobados.pop(d, None)
        self.traia[w.anio, d] = w.parte(d)


def _retrocede(azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> None:
    """La sala muestra un corte viejo. Se rechaza, o es de 2026 y se acepta: no cambia nada de lo que se sabe del año en curso."""
    otro = w.hoy - timedelta(days=azar.randint(2, 20))
    if _corre(w._replace(anio=_del_anio(otro)), otro, carpeta) is not None and _del_anio(otro) < w.anio:
        memoria.se_guarda(w)


def _antes_de_leer(que: str, azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> list[str]:
    """Lo que pasa ese día antes de la lectura buena: el año se cierra, la sala muestra un corte viejo, o vuelve a la tabla entera de 2026."""
    if que == "cierra" and w.hoy >= date(2027, 1, 18) and _cierra_2026(w, carpeta):
        memoria.se_guarda(w._replace(trae={}))
    if que == "retrocede":
        _retrocede(azar, w, carpeta, memoria)
    if que == "anio viejo" and w.anio == 2027 and not memoria.comprobados:  # si volvió un día en la tabla vieja, la marca puede valer o no
        viejo = w._replace(anio=2026, trae={})
        return memoria.exige(viejo, w.hoy, avisos) if (avisos := _corre(viejo, w.hoy, carpeta)) is not None else []
    return []


def _comprueba(azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> None:
    """Alguien anota uno de los que se dicen, con la fecha que da el aviso. Las marcas viejas se quedan en el archivo. A Piura no: callaría también a
    Sullana, y ``Memoria`` no lo sigue."""
    if dichos := sorted(d for d in memoria.dicho if d != "20" and d not in memoria.comprobados):
        ruta, lugar = carpeta / "comprobados.json", azar.choice(dichos)
        marcas = json.loads(ruta.read_text()) if ruta.exists() else {}
        fecha = _desde(memoria.dicho[lugar][1]).isoformat()
        ruta.write_text(json.dumps({**marcas, lugar: fecha}))
        memoria.comprobados[lugar] = fecha


def _cambia(azar: random.Random, rotos: list[str]) -> dict[str, str]:
    """Otra parte de los casos de un lugar. Son tres a la vez, a lo más, contando a los que no estaban enteros en diciembre: en enero se compara con el
    departamento del medio, y si a la mitad de los demás les falta, o les faltaba, algo que nadie notó, no hay con quién."""
    return {azar.choice(rotos): "entero"} if len(rotos) > 2 else {azar.choice(sorted(NOMBRES)): azar.choice(sorted(PARTES))}


def _corte(azar: random.Random, hoy: date, mostraba: int) -> date:
    """El de ese día, o el de hasta tres antes. Cuando la sala ya mostraba 2027, uno de ese año."""
    corte = hoy - timedelta(days=azar.choice([0, 0, 0, 1, 2, 3]))
    return max(corte, date(2027, 1, 5)) if mostraba == 2027 else corte


def _un_dia(azar: random.Random, w: Mundo, carpeta, memoria: Memoria) -> tuple[Mundo, str, list[str]]:
    """Pasa de uno a cuatro días, cambia a veces lo que trae un lugar, y corre una o dos veces. El corte es de ese día o de hasta tres antes."""
    hoy, trae = w.hoy + timedelta(days=azar.randint(1, 4)), dict(w.trae)
    que = azar.choices(["igual", "cambia", "retrocede", "anio viejo", "cierra", "comprueba"], [5, 5, 2, 1, 1, 1])[0]
    if que == "cambia":
        trae.update(_cambia(azar, memoria.rotos(trae)))
    if que == "comprueba":
        _comprueba(azar, w, carpeta, memoria)
    corte = _corte(azar, hoy, w.anio)
    w = w._replace(hoy=hoy, anio=_del_anio(corte), trae=trae)
    fallas = _antes_de_leer(que, azar, w, carpeta, memoria)
    corridas = [_corre(w, corte, carpeta) for _ in range(azar.randint(1, 2))]
    for avisos in corridas:
        fallas += [] if avisos is None else memoria.exige(w, corte, avisos)
    if corridas[0] != corridas[-1]:
        fallas.append(f"{corte}: con la misma lectura, la segunda corrida dice otra cosa")
    return w, f"{hoy} corte {corte} {que} {({d: x for d, x in trae.items() if x != 'entero'})} {memoria.comprobados}", fallas


#: Con diecisiete ya fallan las versiones de antes. Para buscar más a fondo, suba el número: quinientas tardan unos diez minutos.
SEMILLAS = 17


@pytest.mark.parametrize("semilla", range(SEMILLAS))
def test_ninguna_secuencia_de_dias_pierde_pega_o_cambia_el_aviso(semilla, tmp_path):
    """Falla si un lugar que falta deja de decirse, si uno entero se sigue diciendo, si el texto cambia mientras tanto (la incidencia sumaría un comentario),
    si lo que alguien comprobó se dice igual o calla una falta nueva, o si algo que no es un rechazo detiene la corrida."""
    azar, memoria = random.Random(semilla), Memoria()
    w = Mundo(date(2026, 11, 20 + semilla % 9), 2026, {}, crece=(1.03, 0.97)[semilla % 2])
    dias, _ = [str(w.hoy)], memoria.exige(w, w.hoy, _corre(w, w.hoy, tmp_path))
    while w.hoy < date(2027, 2, 20):
        w, dia, fallas = _un_dia(azar, w, tmp_path, memoria)
        dias.append(dia)
        assert not fallas, "\n".join([*dias, *fallas])


@pytest.mark.parametrize("semilla", range(SEMILLAS))
def test_con_la_misma_lectura_la_segunda_corrida_dice_lo_mismo(semilla, tmp_path):
    """El robot corre dos veces al día. Aquí los casos de cada departamento cambian a su paso de diciembre a enero, entre 0,4 y 1,6 veces, así que quitar a uno
    de la cuenta mueve al del medio. Falla si lo que se dijo en la primera corrida cambia de quién se avisa en la segunda. Con pasos tan distintos sale alguno al
    que no le falta nada, y eso aquí no se mira."""
    azar = random.Random(semilla)
    w = Mundo(date(2026, 12, 20), 2026, {}, 1.0, {c[:2]: azar.uniform(0.4, 1.6) for c in PARTEN})
    while w.hoy < date(2027, 2, 10):
        corte = w.hoy + timedelta(days=azar.randint(1, 4))
        trae = {**w.trae, **_cambia(azar, sorted(d for d, x in w.trae.items() if x != "entero"))}
        w = w._replace(hoy=corte, anio=_del_anio(corte), trae=trae)
        una, otra = (_corre(w, corte, tmp_path) for _ in range(2))
        assert una == otra, f"{corte}, con {trae}: {sorted(una or [])} y luego {sorted(otra or [])}"
