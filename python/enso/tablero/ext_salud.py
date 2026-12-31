"""Dengue por departamento para el tablero: acumulado, muertes, incidencia y cambio de la última semana cerrada.

Tres reglas que la fuente obliga a cuidar:

* La última semana que publica la sala siempre está incompleta: el 23 de diciembre de 2026 la 50 iba en 15 540 casos y la
  49 en 20 849, porque los casos se notifican tarde. El cambio semanal compara las dos anteriores, ya cerradas.
* Hay dos salas: la diaria (``ext_diaria``) va varios días por delante y la semanal queda de respaldo y pone la población. Se usa
  entera la del corte más nuevo: no se mezclan dos cortes en una misma cuenta.
* Un departamento sin fila, o una semana sin valor, es un hueco: nunca cero casos.
* De 1 a 4 personas no se da el número (regla del tablero para todo dato de personas, aunque la sala sí lo publique).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from itertools import accumulate
from typing import Callable, Optional

from . import ext_diaria
from .ext_base import (LIMA, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, campo, codigo_dep, departamentos,
                       horas, hueco, indicador, iso, numero, reciente)
from .ext_cdc import MIRA_H, PAGINA, PAGINA_DIARIA, nombre_limpio

#: Su página es la sala diaria, de donde salen casi siempre sus cifras. Lo que sale de la otra lleva su enlace (``_enlaza``).
#: La semanal cierra los sábados y se publica el miércoles o jueves siguiente: el dato más viejo que es normal ver tiene 12
#: días. Con 13 ya faltó una publicación.
DENGUE = Fuente("cdc-dengue", "MINSA, CDC Perú", "Sala situacional de dengue", PAGINA_DIARIA,
                "Información pública (Ley N° 27806)", "reporte", 13 * 24, "salud")
MIN_CASOS = 20
#: Corridas en que se vuelve a pedir la serie de un departamento que no llegó: cada una le cuesta una sesión al CDC.
MAX_INTENTOS = 5
UN_DIA = timedelta(days=1)
_CORTE = re.compile(r"(\d{2})-(\d{2})-(\d{4})\s*\(SE\s*(\d{1,2})\)")


# --- Semana epidemiológica -----------------------------------------------------------------------------------------------

def _domingo_1(anio: int) -> date:
    """El domingo en que empieza la semana 1: la primera con al menos cuatro días de enero (la que tiene el 4)."""
    d = date(anio, 1, 4)
    return d - timedelta(days=(d.weekday() + 1) % 7)


def fechas_se(anio: int, semana: int) -> tuple[date, date]:
    """(domingo, sábado) de una semana epidemiológica."""
    inicio = _domingo_1(anio) + timedelta(weeks=semana - 1)
    if semana < 1 or inicio >= _domingo_1(anio + 1):
        raise ValueError(f"{anio} no tiene semana epidemiológica {semana}")
    return inicio, inicio + 6 * UN_DIA


def se_de(d: date) -> tuple[int, int]:
    """(año, semana) de un día. Los primeros días de enero pueden ser de la última semana del año anterior."""
    anio = next(a for a in (d.year + 1, d.year, d.year - 1) if _domingo_1(a) <= d)
    return anio, (d - _domingo_1(anio)).days // 7 + 1


# --- Lectura -------------------------------------------------------------------------------------------------------------

def _corte(pagina: str) -> tuple[date, int, int]:
    """(día, año, semana) hasta donde llega la sala. La fecha y la semana tienen que ser la misma."""
    m = _CORTE.search(pagina)
    if not m:
        raise FuenteCaida("la sala ya no dice su fecha de corte")
    try:
        dia = date(int(m[3]), int(m[2]), int(m[1]))
    except ValueError as exc:
        raise FuenteCaida(f"fecha de corte ilegible: {m[0]}") from exc
    anio, semana = se_de(dia)
    if semana != int(m[4]):
        raise FuenteCaida(f"la sala dice {m[0]}, pero ese día es de la semana {semana}")
    return dia, anio, semana


def _tasa(casos: float, poblacion: float) -> float:
    return round(casos / poblacion * 100_000, 2)


def _filas(tabla: dict) -> dict[str, dict]:
    """Departamento → casos, población, muertes. La tasa publicada tiene que salir de los casos y la población de su misma
    fila: si no, las columnas se desalinearon y cada cifra sería de otro departamento."""
    columnas = {c: campo(tabla, c) for c in ("geo", "q_cne", "pob", "q_cne_t", "q_def")}
    if len({len(v) for v in columnas.values()}) != 1:
        raise FuenteCaida("la tabla por departamento trae columnas de distinto largo")
    out = {}
    for geo, casos, pob, tasa, muertes in zip(*columnas.values()):
        casos, pob = numero(casos, "casos"), numero(pob, "población")
        if pob <= 0 or abs(_tasa(casos, pob) - numero(tasa, "incidencia")) > 0.02:
            raise FuenteCaida(f"la incidencia de {nombre_limpio(geo)} no sale de sus casos y su población")
        out[codigo_dep(nombre_limpio(geo))] = {"casos": casos, "poblacion": pob, "muertes": numero(muertes, "muertes")}
    if not out:
        raise FuenteCaida("la tabla por departamento llegó vacía")
    return out


def _acumulados(anios: dict, anio: int) -> dict[int, Optional[float]]:
    return {int(s): v for s, v in anios.get(str(anio), [])}


def casos_semana(anios: dict, anio: int, semana: int) -> Optional[float]:
    """Los casos de una semana, de la serie acumulada. ``None`` si falta esa semana o la anterior."""
    acumulado = _acumulados(anios, anio)
    este, antes = acumulado.get(semana), 0 if semana == 1 else acumulado.get(semana - 1)
    if este is None or antes is None:
        return None
    return numero(este, "acumulado") - numero(antes, "acumulado")


def previa(anio: int, semana: int) -> tuple[int, int]:
    return se_de(fechas_se(anio, semana)[0] - UN_DIA)


def siguiente(anio: int, semana: int) -> tuple[int, int]:
    return se_de(fechas_se(anio, semana)[1] + UN_DIA)


def cambio(antes: Optional[float], ahora: Optional[float]) -> tuple[Optional[int], Optional[str]]:
    """(cambio en %, por qué no hay). Con pocos casos, un porcentaje dice más de la suerte que del brote."""
    if antes is None or ahora is None:
        return None, "La sala no trae una de las dos semanas que se comparan"
    if min(antes, ahora) < 0:
        return None, "La sala corrigió sus acumulados hacia abajo: el cambio semanal no se puede calcular"
    if min(antes, ahora) < MIN_CASOS:
        return None, f"Menos de {MIN_CASOS} casos en una de las dos semanas: el porcentaje no es confiable"
    return round((ahora - antes) / antes * 100), None


# --- Indicadores ---------------------------------------------------------------------------------------------------------

def _dia(d: date) -> str:
    return f"{d.day:02d}/{d.month:02d}"


def cerrada(corte: date) -> tuple[int, int]:
    """La última semana que ya tuvo siete días para completarse. Antes, faltan muchos casos por llegar (``den_lista.COMPLETA``)."""
    dia = corte - 7 * UN_DIA
    anio, semana = se_de(dia)
    return (anio, semana) if fechas_se(anio, semana)[1] == dia else previa(anio, semana)


class _Boletin:
    """Los indicadores de una edición: todos llevan su fecha de corte y dicen su semana."""

    def __init__(self, fuente: Fuente, que: str, corte: date, hasta: datetime, periodo: str, atrasado: Optional[str]):
        self.fuente, self.que, self.hasta, self.periodo, self.atrasado = fuente, que, hasta, periodo, atrasado
        self.cerrada = cerrada(corte)
        self.anterior = previa(*self.cerrada)

    def dato(self, id_: str, nombre: str, unidad: str, codigo: str, valor, motivo: Optional[str] = None, **mas) -> dict:
        if valor is None:
            return hueco(id_, "salud", nombre, unidad, self.fuente, ambito(codigo), motivo)
        return indicador(id_, "salud", nombre, unidad, self.fuente, ambito(codigo), valor, self.hasta, atrasado=self.atrasado, **mas)

    def personas(self, id_: str, nombre: str, codigo: str, n: float, **mas) -> dict:
        if 0 < n < 5:
            return self.dato(id_, nombre, "personas", codigo, None, "Menos de 5 personas: no se da el número")
        return self.dato(id_, nombre, "personas", codigo, n, **mas)

    def totales(self, codigo: str, fila: dict) -> list[dict]:
        """Casos sobre la población (de ahí sale la incidencia de cada departamento) y muertes."""
        return [self.personas(f"{self.que}-casos:{codigo}", f"Casos de {self.que} de {self.periodo}", codigo, fila["casos"],
                              denominador=fila["poblacion"]),
                self.personas(f"{self.que}-muertes:{codigo}", f"Muertes por {self.que} de {self.periodo}, con las que se investigan",
                              codigo, fila["muertes"])]

    def incidencia(self, total: dict) -> list[dict]:
        if not total["poblacion"]:
            return []
        return [self.dato(f"{self.que}-incidencia:PE", f"Incidencia de {self.que} de {self.periodo}", "casos por 100 mil habitantes",
                          "PE", _tasa(total["casos"], total["poblacion"]))]

    def _de_la_semana(self) -> str:
        inicio, fin = fechas_se(*self.cerrada)
        return f"de la SE {self.cerrada[1]}, del {_dia(inicio)} al {_dia(fin)}"

    def semana(self, codigo: str, anios: dict, *, familia: str = "", nombre: str = "Casos de", que: str = "") -> dict:
        """Lo de la última semana cerrada. ``familia`` y ``nombre``, para lo que no son casos."""
        n = casos_semana(anios, *self.cerrada)
        nombre = f"{nombre} {que or self.que} {self._de_la_semana()}"
        id_ = f"{self.que}{familia}-se:{codigo}"
        if n is None or n < 0:
            return self.dato(id_, nombre, "personas", codigo, None, cambio(casos_semana(anios, *self.anterior), n)[1])
        return self.personas(id_, nombre, codigo, n)

    def avance(self, anios: dict) -> list[dict]:
        """Lo que va de la semana que sigue a la cerrada: ya terminó, pero le faltan muchos casos por llegar. Solo del país, y no se compara."""
        anio, semana = siguiente(*self.cerrada)
        n = casos_semana(anios, anio, semana)
        if n is None or n < 0:
            return []
        inicio, fin = fechas_se(anio, semana)
        return [self.personas(f"{self.que}-avance:PE", f"Casos de {self.que} hasta ahora de la SE {semana}, del {_dia(inicio)} al {_dia(fin)}: puede subir",
                              "PE", n)]

    def cambio(self, codigo: str, anios: dict, *, id_: str = "", nombre: str = "") -> dict:
        pct, motivo = cambio(casos_semana(anios, *self.anterior), casos_semana(anios, *self.cerrada))
        return self.dato(f"{id_ or f'{self.que}-cambio'}:{codigo}",
                         f"{nombre or self.que.capitalize()}: SE {self.cerrada[1]} frente a la SE {self.anterior[1]}", "%", codigo, pct, motivo)


#: Con cuántos años terminados se busca la semana con más casos. En 2026: de 2023, el peor año de la serie, a 2025.
ANIOS_PICO = 3


def _semanas_de(anios: dict, anio: int) -> list[tuple[float, int, int]]:
    """(casos, año, semana) de un año terminado. Una semana que falta o que salió negativa por una corrección no entra."""
    casos = {s: casos_semana(anios, anio, s) for s in _acumulados(anios, anio)}
    return [(n, anio, s) for s, n in casos.items() if n is not None and n >= 0]


def pico(b: _Boletin, codigo: str, anios: dict, anio: int) -> dict:
    """La semana con más casos de los años anteriores: con qué comparar la de ahora."""
    primero, ultimo, id_ = anio - ANIOS_PICO, anio - 1, f"dengue-pico:{codigo}"
    nombre = f"Casos de dengue de la semana con más casos entre {primero} y {ultimo}"
    por_anio = [_semanas_de(anios, a) for a in range(primero, anio)]
    if not all(por_anio):
        return b.dato(id_, nombre, "personas", codigo, None, f"La sala no trajo la serie de {primero} a {ultimo}")
    casos, de, semana = max(s for a in por_anio for s in a)
    return b.personas(id_, f"{nombre}: la SE {semana} de {de}", codigo, casos)


def _nacional(filas: dict[str, dict]) -> dict:
    """Los totales del país. Sin la población de todos no hay incidencia: saldría más alta de lo que es."""
    poblacion = [f["poblacion"] for f in filas.values()]
    return {"casos": sum(f["casos"] for f in filas.values()), "muertes": sum(f["muertes"] for f in filas.values()),
            "poblacion": sum(poblacion) if all(poblacion) else None}


def _series(crudas: dict) -> dict[str, dict]:
    return {("PE" if n == "NACIONAL" else codigo_dep(n)): campo(s, "anios") for n, s in crudas.items()}


def _faltan(sala: dict) -> list[str]:
    """Los departamentos de la tabla cuya serie semanal todavía no llegó."""
    return [n for n in map(nombre_limpio, campo(campo(sala, "tabla"), "geo")) if n not in campo(sala, "series")]


def _pide_sala(ctx: Contexto, semana: int, faltan: list[str]) -> dict:
    sala = json.loads(ctx.pedir("dengue", f"{PAGINA}#{','.join(faltan)}" if faltan else PAGINA))
    if f"(SE {semana})" not in campo(sala, "hasta"):
        raise FuenteCaida(f"la página anuncia la semana {semana} y su tabla dice «{sala['hasta']}»")
    return sala


def _pendiente(guardada: dict) -> list[str]:
    """Lo que faltó de la edición y todavía se vuelve a pedir."""
    return _faltan(guardada["sala"]) if guardada["intentos"] < MAX_INTENTOS else []


def _de_memoria(guardada: dict) -> tuple[tuple[date, int, int], dict, list]:
    dia = date.fromisoformat(guardada["corte"])
    return (dia, *se_de(dia)), guardada["sala"], []


def _completa(ctx: Contexto, guardada: dict, semana: int) -> list[tuple[str, str]]:
    """Pide lo que faltó de una edición que ya se tiene. Si vuelve a fallar, lo que hay sigue valiendo."""
    sala, faltan = guardada["sala"], _pendiente(guardada)
    if not faltan:
        return []
    guardada["intentos"] += 1
    try:
        sala["series"] |= _pide_sala(ctx, semana, faltan)["series"]
    except FuenteCaida as exc:
        return [("tablero-fuente-caida", f"no llegó la serie semanal de {len(faltan)} departamentos: {exc}")]
    return []


def _sala(ctx: Contexto) -> tuple[tuple[date, int, int], dict, list[tuple[str, str]]]:
    """(corte, sala, avisos). La edición ya leída sale de la memoria; una nueva se consulta (de uno a tres minutos). Si la
    nueva no llega, sigue la anterior con su fecha: vence sola."""
    guardada = ctx.estado.get("dengue")
    if reciente(guardada, "visto", ctx.ahora, MIRA_H) and not _pendiente(guardada):
        return _de_memoria(guardada)
    try:
        corte = _corte(ctx.pedir("dengue-pagina.html", PAGINA).decode("utf-8", errors="replace"))
        if not guardada or guardada["corte"] != corte[0].isoformat():
            guardada = {"corte": corte[0].isoformat(), "sala": _pide_sala(ctx, corte[2], []), "intentos": 0, "visto": iso(ctx.ahora)}
            ctx.estado["dengue"] = guardada
            return corte, guardada["sala"], []
        guardada["visto"] = iso(ctx.ahora)
        return corte, guardada["sala"], _completa(ctx, guardada, corte[2])
    except FuenteCaida as exc:
        if not guardada:
            raise
        return *_de_memoria(guardada)[:2], [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]


#: Días hasta los que vale un corte de la sala diaria, que se actualiza de lunes a viernes: con feriados, pasan cinco.
DIAS_DIARIA = 7


def de_diaria(ctx: Contexto, fuente: Fuente, que: str, leida: ext_diaria.Diaria) -> _Boletin:
    tarde = horas(ctx.ahora, leida.hasta) > DIAS_DIARIA * 24
    return _Boletin(fuente, que, leida.corte, leida.hasta, f"{leida.anio}, hasta el {_dia(leida.corte)}",
                    f"La sala diaria llega hasta el {_dia(leida.corte)}" if tarde else None)


def sirve(leida: ext_diaria.Diaria) -> bool:
    """La sala diaria solo trae un año: en las primeras semanas de enero no está la última cerrada. La 1 ya se dice, sin compararla."""
    anio, semana = cerrada(leida.corte)
    return anio == leida.anio and semana <= len(leida.pais("casos"))


def series_de(leida: ext_diaria.Diaria, tabla: str) -> dict[str, dict]:
    """Código → la serie acumulada del año, como la da la sala semanal."""
    def acumula(valores):
        return {str(leida.anio): [[n, a] for n, a in enumerate(accumulate(valores), 1)]}
    return {"PE": acumula(leida.pais(tabla)), **{c: acumula(v) for c, v in leida.tablas[tabla].items()}}


def suma(leida: ext_diaria.Diaria, tabla: str, codigo: str) -> int:
    return sum(leida.pais(tabla) if codigo == "PE" else leida.tablas[tabla][codigo])


def diaria_de(ctx: Contexto, enfermedad: str) -> tuple[Optional[ext_diaria.Diaria], list[tuple[str, str]]]:
    try:
        leida, dichos = ext_diaria.lee(ctx, enfermedad)
    except FuenteCaida as exc:
        return None, [("tablero-fuente-caida", f"sala diaria de {enfermedad}: {exc}")]
    if sirve(leida):
        return leida, dichos
    # En enero, la última del año que terminó, con su corte: a los siete días sale como atrasada.
    antes = ext_diaria.del_anio_anterior(ctx, enfermedad)
    return (antes if antes and sirve(antes) else None), dichos


@dataclass
class _Edicion:
    """Lo que hace falta para los indicadores de dengue, venga de la sala diaria o de la semanal."""
    corte: date
    boletin: _Boletin
    filas: dict[str, dict]
    series: dict[str, dict]
    dichos: list
    #: La sala de donde salió: es la que enlaza la ficha.
    pagina: str
    picos: list = field(default_factory=list)


def _semanal(ctx: Contexto) -> _Edicion:
    (dia, anio, semana), sala, dichos = _sala(ctx)
    hasta = datetime.combine(dia, time(23, 59, 59), LIMA).astimezone(UTC)
    tarde = f"La sala llega hasta el {_dia(dia)}: falta la edición de la última semana" if horas(ctx.ahora, hasta) > DENGUE.max_horas else None
    boletin = _Boletin(DENGUE, "dengue", dia, hasta, f"{anio}, hasta la SE {semana}", tarde)
    series = _series(campo(sala, "series"))
    picos = [pico(boletin, c, series.get(c, {}), anio) for c in ("PE", *departamentos())]
    return _Edicion(dia, boletin, _filas(campo(sala, "tabla")), series, dichos, PAGINA, picos)


def _de_hoy(ctx: Contexto, leida: ext_diaria.Diaria, semanal: Optional[_Edicion]) -> _Edicion:
    """La sala diaria no trae la población: es la de la semanal."""
    poblacion = {c: f["poblacion"] for c, f in semanal.filas.items()} if semanal else {}
    filas = {c: {"casos": sum(v), "muertes": sum(leida.tablas["muertes"][c]), "poblacion": poblacion.get(c)}
             for c, v in leida.tablas["casos"].items()}
    return _Edicion(leida.corte, de_diaria(ctx, DENGUE, "dengue", leida), filas, series_de(leida, "casos"), [], PAGINA_DIARIA)


def confirmadas(boletin: _Boletin, leida: ext_diaria.Diaria) -> dict:
    return boletin.personas(f"{boletin.que}-muertes-confirmadas:PE", f"Muertes confirmadas por {boletin.que} de {boletin.periodo}", "PE",
                            leida.confirmadas, denominador=sum(leida.pais("muertes")))


def casos_confirmados(boletin: _Boletin, leida: ext_diaria.Diaria) -> list[dict]:
    """Los confirmados del año: del resto de los casos, los probables. Es lo que la sala muestra arriba de todo."""
    total, firmes = sum(leida.pais("casos")), sum(leida.confirmados or [])
    if not leida.confirmados or 0 < total - firmes < 5:  # restando se sabrían los probables
        return []
    return [boletin.personas(f"{boletin.que}-casos-confirmados:PE", f"Casos confirmados de {boletin.que} de {boletin.periodo}", "PE", firmes, denominador=total)]


def semana_confirmados(boletin: _Boletin, leida: ext_diaria.Diaria) -> list[dict]:
    """Los confirmados de la última semana cerrada: del resto de sus casos, los probables."""
    if not leida.confirmados:
        return []
    anios = {str(leida.anio): [[n, a] for n, a in enumerate(accumulate(leida.confirmados), 1)]}
    fila, casos = boletin.semana("PE", anios, familia="-confirmados", nombre="Casos confirmados de"), boletin.semana("PE", series_de(leida, "casos")["PE"])
    return [] if None in (fila["valor"], casos["valor"]) or 0 < casos["valor"] - fila["valor"] < 5 else [fila]  # restando se sabrían los probables


def hospital(boletin: _Boletin, leida: ext_diaria.Diaria, codigos: list[str]) -> list[dict]:
    series = series_de(leida, "hospital")
    return [*(boletin.semana(c, series[c], familia="-hospital", nombre="Hospitalizados por") for c in codigos),
            boletin.cambio("PE", series["PE"], id_=f"{boletin.que}-hospital-cambio", nombre=f"Hospitalizados por {boletin.que}")]


def _elige(ctx: Contexto, leida: Optional[ext_diaria.Diaria], dichos: list) -> _Edicion:
    """La edición de corte más nuevo. Si una de las dos no responde, basta la otra."""
    try:
        semanal = _semanal(ctx)
    except FuenteCaida as exc:
        if not leida:
            raise
        semanal, dichos = None, [*dichos, ("tablero-fuente-caida", f"sala semanal de dengue: {exc}")]
    if leida and (not semanal or leida.corte > semanal.corte):
        elegida = _de_hoy(ctx, leida, semanal)
    else:
        elegida = semanal
    elegida.picos = semanal.picos if semanal else []
    elegida.dichos = [*(semanal.dichos if semanal else []), *dichos]
    return elegida


def _enlaza(filas: list[dict], suya: str, de_la_ficha: str) -> list[dict]:
    """Lo que no sale de la sala de la ficha enlaza la suya."""
    return filas if suya == de_la_ficha else [{**f, "enlace": suya} for f in filas]


def dengue(ctx: Contexto) -> Lectura:
    leida, dichos = diaria_de(ctx, "dengue")
    e = _elige(ctx, leida, dichos)
    b, total = e.boletin, _nacional(e.filas)
    out = [*b.incidencia(total), *b.totales("PE", total), *b.avance(e.series.get("PE", {}))]
    for c in ("PE", *departamentos()):
        out += b.totales(c, e.filas[c]) if c in e.filas else []
        out += [b.semana(c, e.series.get(c, {})), b.cambio(c, e.series.get(c, {}))]
    out += _enlaza(e.picos, PAGINA, e.pagina)
    if leida:
        diaria = de_diaria(ctx, DENGUE, "dengue", leida)
        out += _enlaza([confirmadas(diaria, leida), *casos_confirmados(diaria, leida), *semana_confirmados(diaria, leida), *hospital(diaria, leida, ["PE", *departamentos()])], PAGINA_DIARIA, e.pagina)
    return Lectura(out, b.hasta, (len(departamentos()), len(e.filas)), b.atrasado, e.dichos, pagina=e.pagina)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(DENGUE, dengue)]
