"""Diarreas (EDA), infecciones respiratorias (IRA) y leptospirosis: las salas interactivas del CDC Perú y, de respaldo, sus PDF.

Las salas van por delante: el 28 de diciembre de 2026, las de diarreas y respiratorias (``ext_salas``) llegaban a la SE 50 y los PDF,
a la 48; la diaria de leptospirosis (``ext_diaria``), a esa misma mañana. El PDF se pide solo si su sala no responde y no hay nada
guardado de ella. Lo que sigue es de los PDF.

La página de vigilancia enlaza la última edición de cada sala (``…/sala/2026/SE48/edas.pdf``). De la de diarreas se lee la
tabla por departamento, que tiene que sumar el total que dice el texto; la de respiratorias solo trae el total del país.

* Son **episodios**, no personas: una persona puede tener varios en el año. Por eso no llevan la regla de 1 a 4; las
  muertes sí, y solo se dan las del país.
* Las respiratorias son solo de **menores de 5 años**, aunque el texto del total diga «en el país»: con su razón de 7494,53
  por 10 mil habitantes, 1 674 222 episodios salen de 2,2 millones de personas. Se comprueba en cada edición.
* El de leptospirosis pesa 5,4 MB y tardó 7 min 34 s (24 de diciembre de 2026): no cabe en la corrida de cada hora. Lo baja
  ``ext_lento`` una vez por edición y aquí se lee de la memoria. Son casos, dos de cada tres probables, no confirmados.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Callable, Optional

from ..documentos import pdf_text
from . import ext_diaria, ext_salas
from .ext_base import (LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ambito, codigo_dep, departamentos, horas,
                       indicador)
from .ext_salud import _corte, cambio, confirmadas, de_diaria, diaria_de, fechas_se, hospital, previa, semana_confirmados, series_de, suma

PAGINA = "https://www.dge.gob.pe/portalnuevo/vigilancia-epidemiologica/"
#: Las salas cierran los sábados y se publican el miércoles o jueves siguiente, como la de dengue: con 13 días ya faltó una. Un PDF
#: de respaldo, que sale 10 a 12 días después del cierre, se ve casi siempre atrasado: lo está, porque hay algo más nuevo.
MAX_HORAS = 13 * 24
#: Del PDF de leptospirosis se usa el cambio anual, que la sala diaria no da. Lo normal es verlo con hasta 19 días.
MAX_HORAS_PDF = 21 * 24
#: La sala diaria se actualiza de lunes a viernes: con feriados pasan cinco días.
MAX_HORAS_DIARIA = 7 * 24


def _fuente(id_: str, producto: str, url: str, max_horas: int = MAX_HORAS) -> Fuente:
    return Fuente(id_, "MINSA, CDC Perú", producto, url, "Información pública (Ley N° 27806)", "reporte", max_horas, "salud")


EDA = _fuente("cdc-diarreas", "Sala situacional de diarreas", ext_salas.EDA.pagina)
IRA = _fuente("cdc-respiratorias", "Sala situacional de infecciones respiratorias y neumonía", ext_salas.IRA.pagina)
LEPTO = _fuente("cdc-leptospirosis", "Sala situacional diaria de leptospirosis", ext_diaria.pagina("leptospirosis"), MAX_HORAS_DIARIA)

#: Otro producto, con otra fecha: con la de la sala diaria, un dato de hace 18 días pasaría por uno de hoy.
LEPTO_PDF = _fuente("cdc-leptospirosis-boletin", "Boletín semanal de leptospirosis", PAGINA, MAX_HORAS_PDF)

#: Marcas de agua que el PDF mezcla con el texto.
_MARCA = re.compile(r"(?<!\S)(?:MINSA(?:SA)?|\.*CDC)\.?(?!\S)")
_FILA = re.compile(r"(?P<dep>[A-ZÑÁÉÍÓÚ]+(?: [A-ZÑÁÉÍÓÚ]+)*|Perú) (?P<total>\d+) [\d,]+ (?P<tasa>\d+,\d) (?P<acuosa>\d+) [\d,]+ "
                   r"(?P<disenterica>\d+) [\d,]+ (?P<muertes>\d+)(?!\S)")


def _entero(t: str, patron: str, que: str) -> int:
    m = re.search(patron, t)
    if not m:
        raise FuenteCaida(f"el boletín ya no dice {que}")
    return int(m[1])


def texto(cuerpo: bytes) -> str:
    if not cuerpo.startswith(b"%PDF"):
        raise FuenteCaida("en lugar del boletín en PDF respondió otra cosa")
    return " ".join(_MARCA.sub(" ", pdf_text(cuerpo)).split())


def pais(t: str, anio: int, semana: int, mal: str) -> dict[str, int]:
    """Los episodios del año hasta esa semana y los del mismo periodo del año anterior."""
    casos = _entero(t, rf"Hasta la SE {semana} ?- ?{anio}, se han(?: notificado)? (\d+) episodios", f"el total hasta la SE {semana} de {anio}")
    antes = _entero(t, rf"En el {anio - 1}, en el mismo periodo, se notificó (\d+) episodios", f"el total del {anio - 1}")
    if not re.search(rf"episodios.{{0,80}}\b{antes} {casos}\b", t):
        raise FuenteCaida(f"los totales de {mal} del texto no son los de su tabla de años")
    return {"casos": casos, "antes": antes}


#: Niños menores de 5 años en el Perú, con margen: si la razón se calculó con otra población, el nombre del indicador miente.
_MENORES_DE_5 = (1_500_000, 3_500_000)


def lee_ira(t: str, anio: int, semana: int) -> dict:
    d = pais(t, anio, semana, "respiratorias")
    razon = re.search(r"la razón es de (\d+,\d+) (?:casos|episodios) por 10 mil", t)
    poblacion = d["casos"] / float(razon[1].replace(",", ".")) * 10_000 if razon else 0
    if not _MENORES_DE_5[0] < poblacion < _MENORES_DE_5[1]:
        raise FuenteCaida("la razón del boletín ya no es la de los menores de 5 años")
    return d


def _por_departamento(t: str) -> tuple[dict[str, int], dict[str, int]]:
    """(departamento → episodios, la fila del Perú)."""
    filas, total = {}, {}
    for m in _FILA.finditer(t):
        n = {k: int(m[k]) for k in ("total", "acuosa", "disenterica", "muertes")}
        if n["acuosa"] + n["disenterica"] != n["total"]:
            raise FuenteCaida(f"las formas clínicas de {m['dep']} no suman su total")
        if m["dep"] == "Perú":
            total = n
        else:
            filas[codigo_dep(m["dep"])] = n["total"]
    return filas, total


def lee_eda(t: str, anio: int, semana: int) -> dict:
    d = pais(t, anio, semana, "diarreas")
    muertes = _entero(t, r"Se han reportado (\d+) muertes por EDA", "las muertes")
    filas, total = _por_departamento(t)
    if len(filas) != len(departamentos()):
        raise FuenteCaida(f"la tabla por departamento trae {len(filas)} de {len(departamentos())}")
    if (sum(filas.values()), total.get("total"), total.get("muertes")) != (d["casos"], d["casos"], muertes):
        raise FuenteCaida("la tabla por departamento no suma el total que dice el texto")
    return {**d, "muertes": muertes, "departamentos": filas}


def lee_lepto(t: str, anio: int, semana: int) -> dict:
    """Los totales del país, cada uno comprobado con otra frase del boletín: los casos se dicen dos veces y las muertes
    llevan su detalle por departamento."""
    hasta = f"Hasta la SE {semana} - {anio},?"
    casos = _entero(t, rf"{hasta} se notificaron (\d+) casos de leptospirosis", f"los casos hasta la SE {semana} de {anio}")
    if casos != _entero(t, rf"{hasta} se han notificado (\d+) casos de leptospirosis", "los casos junto a su tasa"):
        raise FuenteCaida("el boletín da dos totales de casos distintos")
    muertes = _entero(t, r"Se notificaron (\d+) defunciones", "las muertes")
    detalle = re.search(r"defunciones, procedentes de los departamentos de ([^.]*)\.", t)
    if muertes != sum(int(n) for n in re.findall(r"\((\d+)\)", detalle[1] if detalle else "")):
        raise FuenteCaida("las muertes por departamento no suman el total que dice el texto")
    m = re.search(rf"{hasta} se observa una? (reducción|incremento|aumento) del (\d+(?:,\d+)?) ?% con respecto al mismo periodo", t)
    if not m:
        raise FuenteCaida("el boletín ya no compara con el año anterior")
    cambio = float(m[2].replace(",", "."))
    return {"casos": casos, "muertes": muertes, "cambio": -cambio if m[1] == "reducción" else cambio}


def _enlace(ctx: Contexto, sala: str) -> tuple[str, int, int]:
    """(dirección, año, semana) de la edición más nueva que enlaza la página. La página se pide una vez por corrida."""
    if "cdc-vigilancia" not in ctx.capas:
        ctx.capas["cdc-vigilancia"] = ctx.pedir("cdc-vigilancia.html", PAGINA).decode("utf-8", errors="replace")
    patron = rf"https?://www\.dge\.gob\.pe/portal/docs/vigilancia/sala/(\d{{4}})/SE(\d\d)/{sala}\.pdf"
    ediciones = [(int(m[1]), int(m[2]), m[0]) for m in re.finditer(patron, ctx.capas["cdc-vigilancia"])]
    if not ediciones:
        raise FuenteCaida("su página ya no enlaza el boletín")
    anio, semana, url = max(ediciones)
    return url, anio, semana


def _edicion(ctx: Contexto, sala: str, lee: Callable[[str, int, int], dict]) -> tuple[dict, list[tuple[str, str]]]:
    """(edición, avisos). El PDF se baja solo si hay uno nuevo; si no llega o no se entiende, sigue el anterior con su fecha."""
    guardada = ctx.estado.get(f"cdc-{sala}")
    try:
        url, anio, semana = _enlace(ctx, sala)
        if not guardada or guardada["url"] != url:
            datos = lee(texto(ctx.pedir(f"cdc-{sala}.pdf", url)), anio, semana)
            guardada = ctx.estado[f"cdc-{sala}"] = {"url": url, "anio": anio, "semana": semana, **datos}
    except FuenteCaida as exc:
        if not guardada:
            raise
        return guardada, [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]
    return guardada, []


class _Boletin:
    """Los indicadores de una edición: todos con su semana, su fecha de cierre y el enlace al PDF en el del país."""

    def __init__(self, ctx: Contexto, fuente: Fuente, edicion: dict):
        fin: date = fechas_se(edicion["anio"], edicion["semana"])[1]
        self.fuente, self.e = fuente, edicion
        self.hasta = datetime.combine(fin, time(23, 59, 59), LIMA).astimezone(UTC)
        self.periodo = f"{edicion['anio']}, hasta la SE {edicion['semana']}"
        tarde = horas(ctx.ahora, self.hasta) > fuente.max_horas
        self.atrasado: Optional[str] = f"El último boletín llega hasta el {fin.day:02d}/{fin.month:02d}" if tarde else None

    def dato(self, id_: str, nombre: str, unidad: str, valor, codigo: str = "PE") -> dict:
        nacional = codigo == "PE"
        return indicador(f"{id_}:{codigo}", "salud", nombre, unidad, self.fuente, dict(PERU) if nacional else ambito(codigo),
                         valor, self.hasta, enlace=self.e["url"] if nacional else None, atrasado=self.atrasado)

    def pais(self, prefijo: str, que: str) -> list[dict]:
        casos, antes = self.e["casos"], self.e["antes"]
        return [self.dato(f"{prefijo}-casos", f"Episodios de {que} de {self.periodo}", "episodios", casos),
                self.dato(f"{prefijo}-cambio", f"Episodios de {que} frente al mismo periodo de {self.e['anio'] - 1}", "%",
                          round((casos - antes) / antes * 100, 1))]


def _personas(dato: dict) -> dict:
    """Un total de 1 a 4 personas no se publica."""
    if 0 < dato["valor"] < 5:
        dato |= {"valor": None, "estado": "sin_dato", "datosHasta": None, "motivo": "Menos de 5 personas: no se da el número"}
    return dato


def _pdf_diarreas(ctx: Contexto) -> Lectura:
    edicion, dichos = _edicion(ctx, "edas", lee_eda)
    b = _Boletin(ctx, EDA, edicion)
    muertes = _personas(b.dato("diarreas-muertes", f"Muertes por diarrea de {b.periodo}, con las que se investigan", "personas",
                               edicion["muertes"]))
    por_dep = [b.dato("diarreas-casos", f"Episodios de diarrea de {b.periodo}", "episodios", n, d)
               for d, n in sorted(edicion["departamentos"].items())]
    return Lectura([*b.pais("diarreas", "diarrea"), muertes, *por_dep], b.hasta, None, b.atrasado, dichos)


def _pdf_respiratorias(ctx: Contexto) -> Lectura:
    edicion, dichos = _edicion(ctx, "iras", lee_ira)
    b = _Boletin(ctx, IRA, edicion)
    return Lectura(b.pais("respiratorias", "infección respiratoria en menores de 5 años"), b.hasta, None, b.atrasado, dichos)


def baja_lepto(ctx: Contexto) -> tuple[dict, list[tuple[str, str]]]:
    """La edición más nueva, bajada si hace falta. Solo para ``ext_lento``, que tiene tiempo."""
    return _edicion(ctx, "leptospirosis", lee_lepto)


def _otra_lepto(ctx: Contexto, edicion: dict) -> list[tuple[str, str]]:
    """Si la página ya enlaza una edición más nueva que la bajada: sin mirar, ese atraso nuestro parecería del CDC."""
    try:
        _, anio, semana = _enlace(ctx, "leptospirosis")
    except FuenteCaida as exc:
        return [("tablero-fuente-caida", f"se sigue con la edición anterior: {exc}")]
    if (anio, semana) <= (edicion["anio"], edicion["semana"]):
        return []
    return [("tablero-edicion-pendiente", f"la edición de la SE {semana} de {anio} ya salió y se baja una vez al día")]


# --- Las salas interactivas ----------------------------------------------------------------------------------------------

MENORES = "infección respiratoria en menores de 5 años"
#: Los dos grupos que más mueren. Los cinco que publica la sala cubren todas las edades sin repetir a nadie: su suma es la
#: neumonía de toda la población. No hay una cifra así de las demás infecciones respiratorias: el CDC solo las cuenta en menores de 5.
_NEUMONIAS = {"neumonias-5": "neumonía en menores de 5 años", "neumonias-60": "neumonía en personas de 60 años o más"}
TODAS, _DE_TODAS = "neumonias", "neumonía en toda la población"


class _Sala:
    """Los indicadores de una edición de una sala: el año hasta la semana del corte, y la última semana cerrada."""

    def __init__(self, ctx: Contexto, fuente: Fuente, sala: ext_salas.Sala, corte: tuple[date, int, int], datos: dict):
        self.sala = sala
        dia, self.anio, self.semana = corte
        self.b = _Boletin(ctx, fuente, {"anio": self.anio, "semana": self.semana, "url": None})
        self.datos, self.hasta, self.atrasado = datos, self.b.hasta, self.b.atrasado and f"La sala llega hasta el {dia:%d/%m}"
        self.b.atrasado = self.atrasado
        self.cerrada = previa(self.anio, self.semana)

    def _serie(self, codigo: str) -> dict[str, int]:
        return self.datos["series"].get(_lugar(codigo)) or {}

    def razones(self, id_: str, que: str) -> list[dict]:
        razones = self.datos["razones"]
        return [self.b.dato(f"{id_}-razon", f"{que} por cada 10 mil, {self.b.periodo}", "por 10 mil", razones[_lugar(c)], c)
                for c in ("PE", *departamentos()) if razones]

    def anual(self, id_: str, que: str, unidad: str, par: tuple[float, float]) -> list[dict]:
        este, antes = par
        total = self.b.dato(id_ if id_.endswith(("-muertes", "-hospital")) else f"{id_}-casos", f"{que} de {self.b.periodo}", unidad, este)
        return [_personas(total) if unidad == "personas" else total, *self._cambio_anual(id_, que, este, antes)]

    def _cambio_anual(self, id_: str, que: str, este: float, antes: float) -> list[dict]:
        """Con menos de 20 en alguno de los dos años no se compara; en enero el anterior puede ser cero."""
        if min(este, antes) < 20:
            return []
        return [self.b.dato(f"{id_}-cambio", f"{que} frente al mismo periodo de {self.anio - 1}", "%", round((este - antes) / antes * 100, 1))]

    def por_departamento(self, id_: str, que: str) -> list[dict]:
        return [self.b.dato(f"{id_}-casos", f"{que} de {self.b.periodo}", "episodios", ext_salas.acumulado(self._serie(d), self.anio, self.semana), d)
                for d in departamentos() if self._serie(d)]

    def de_la_semana(self, id_: str, que: str) -> list[dict]:
        """Un departamento sin serie, o una semana que no vino, no se listan: su falta la dice el censo."""
        anio, semana = self.cerrada
        inicio, fin = fechas_se(anio, semana)
        nombre = f"{que} de la SE {semana}, del {inicio:%d/%m} al {fin:%d/%m}"
        clave = f"{anio}-{semana:02d}"
        return [self.b.dato(f"{id_}-se", nombre, "episodios", self._serie(c)[clave], c) for c in ("PE", *departamentos()) if clave in self._serie(c)]

    def avance(self, id_: str, que: str) -> list[dict]:
        """Lo que va de la semana del corte, que todavía recibe casos. Solo del país, y no se compara."""
        inicio, fin = fechas_se(self.anio, self.semana)
        n = self._serie("PE").get(f"{self.anio}-{self.semana:02d}")
        nombre = f"{que} hasta ahora de la SE {self.semana}, del {inicio:%d/%m} al {fin:%d/%m}: puede subir"
        return [] if n is None else [self.b.dato(f"{id_}-avance", nombre, "episodios", n)]

    def cambio_semanal(self, id_: str, que: str) -> list[dict]:
        antes = previa(*self.cerrada)
        serie = self._serie("PE")
        pct, _ = cambio(*(serie.get(f"{a}-{s:02d}") for a, s in (antes, self.cerrada)))
        return [] if pct is None else [self.b.dato(f"{id_}-se-cambio", f"{que}: SE {self.cerrada[1]} frente a la SE {antes[1]}", "%", pct)]

    def lectura(self, filas: list[dict], dichos: list) -> Lectura:
        censo = (len(departamentos()), len(self.datos["series"]) - 1) if self.sala.departamentos else None
        return Lectura(filas, self.hasta, censo, self.atrasado, dichos)


def _lugar(codigo: str) -> str:
    """Cómo llama la sala a un departamento, o al país."""
    return ext_salas.PAIS if codigo == "PE" else dict(zip(departamentos(), ext_salas.nombres()))[codigo]


def _sala_diarreas(ctx: Contexto) -> Lectura:
    corte, datos, dichos = ext_salas.edicion(ctx, ext_salas.EDA, _corte)
    s = _Sala(ctx, EDA, ext_salas.EDA, corte, datos)
    def de(nombre):
        return ext_salas.fila(datos["indicadores"], nombre, s.anio)
    return s.lectura([*s.anual("diarreas", "Episodios de diarrea", "episodios", de("Episodios")),
                      s.anual("diarreas-muertes", "Muertes por diarrea", "personas", de("Defunciones"))[0],
                      *s.anual("diarreas-hospital", "Hospitalizados por diarrea", "personas", de("Hospitalizaciones")),
                      *s.por_departamento("diarreas", "Episodios de diarrea"), *s.de_la_semana("diarreas", "Episodios de diarrea"),
                      *s.avance("diarreas", "Episodios de diarrea"),
                      *s.cambio_semanal("diarreas", "Diarreas")], dichos)


def _pares(otro: dict, anio: int) -> dict[str, tuple[float, float]]:
    return {n: ext_salas.fila(otro["indicadores"], n, anio) for n in ("Episodios", "Hospitalizaciones", "Defunciones")}


def _neumonias(s: _Sala, clave: str, que: str, pares: dict[str, tuple[float, float]]) -> list[dict]:
    return [*s.anual(clave, f"Episodios de {que}", "episodios", pares["Episodios"]),
            *s.anual(f"{clave}-hospital", f"Hospitalizados por {que}", "personas", pares["Hospitalizaciones"]),
            s.anual(f"{clave}-muertes", f"Muertes por {que}", "personas", pares["Defunciones"])[0]]


def _de_todos(ctx: Contexto, s: _Sala, corte: tuple, otros: dict) -> list[dict]:
    """La neumonía de toda la población. Si falta un grupo de edad no hay suma: contaría de menos sin decirlo."""
    if set(otros) != set(ext_salas.IRA.otros):
        return []
    grupos = [_pares(o, s.anio) for o in otros.values()]
    pares = {n: tuple(sum(g[n][k] for g in grupos) for k in (0, 1)) for n in grupos[0]}
    serie = {semana: sum(o["serie"][semana] for o in otros.values())
             for semana in set.intersection(*(set(o["serie"]) for o in otros.values()))}
    todas = _Sala(ctx, IRA, ext_salas.IRA, corte, {"series": {ext_salas.PAIS: serie}})
    return [*_neumonias(s, TODAS, _DE_TODAS, pares), *todas.de_la_semana(TODAS, f"Episodios de {_DE_TODAS}"),
            *todas.avance(TODAS, f"Episodios de {_DE_TODAS}"),
            *todas.cambio_semanal(TODAS, "Neumonía en toda la población")]


def _sala_respiratorias(ctx: Contexto) -> Lectura:
    corte, datos, dichos = ext_salas.edicion(ctx, ext_salas.IRA, _corte)
    s = _Sala(ctx, IRA, ext_salas.IRA, corte, datos)
    casos = ext_salas.fila(datos["indicadores"], "Episodios", s.anio)
    razon = ext_salas.fila(datos["indicadores"], "Razón (x 10 mil Hab.)", s.anio)[0]
    if not _MENORES_DE_5[0] < casos[0] / razon * 10_000 < _MENORES_DE_5[1]:
        raise FuenteCaida("la razón de la sala ya no es la de los menores de 5 años")
    return s.lectura([*s.anual("respiratorias", f"Episodios de {MENORES}", "episodios", casos),
                      *s.de_la_semana("respiratorias", f"Episodios de {MENORES}"), *s.avance("respiratorias", f"Episodios de {MENORES}"),
                      *s.cambio_semanal("respiratorias", "Infecciones respiratorias"),
                      *s.razones("respiratorias", f"Episodios de {MENORES}"), *_de_todos(ctx, s, corte, datos["otros"]),
                      *(f for clave, que in _NEUMONIAS.items() if clave in datos["otros"]
                        for f in _neumonias(s, clave, que, _pares(datos["otros"][clave], s.anio)))], dichos)


def _con_respaldo(sala: Callable[[Contexto], Lectura], pdf: Callable[[Contexto], Lectura]) -> Callable[[Contexto], Lectura]:
    def lee(ctx: Contexto) -> Lectura:
        try:
            return sala(ctx)
        except FuenteCaida as exc:
            lectura = pdf(ctx)
            lectura.avisos = [("tablero-fuente-caida", f"se usa el boletín en PDF: {exc}"), *lectura.avisos]
            return lectura
    return lee


diarreas, respiratorias = _con_respaldo(_sala_diarreas, _pdf_diarreas), _con_respaldo(_sala_respiratorias, _pdf_respiratorias)


def _del_pdf(ctx: Contexto) -> dict:
    edicion = ctx.estado.get("cdc-leptospirosis")
    if not edicion:
        raise FuenteCaida("su boletín pesa mucho y se baja aparte, una vez al día: todavía no llegó")
    return edicion


def boletin_lepto(ctx: Contexto) -> Lectura:
    """El cambio frente al año anterior: la sala diaria solo trae el año en curso."""
    edicion = _del_pdf(ctx)
    b = _Boletin(ctx, LEPTO_PDF, edicion)
    que = f"Casos de leptospirosis hasta la SE {edicion['semana']} frente al mismo periodo de {edicion['anio'] - 1}"
    return Lectura([b.dato("leptospirosis-cambio", que, "%", edicion["cambio"])], b.hasta, None, b.atrasado, _otra_lepto(ctx, edicion))


def _pdf_lepto(ctx: Contexto) -> Lectura:
    """Los totales del boletín, cuando la sala diaria no responde. Con el plazo de la sala: casi siempre saldrán atrasados."""
    edicion = _del_pdf(ctx)
    b = _Boletin(ctx, LEPTO, edicion)
    return Lectura([_personas(b.dato("leptospirosis-casos", f"Casos de leptospirosis de {b.periodo}, con los probables", "personas", edicion["casos"])),
                    _personas(b.dato("leptospirosis-muertes", f"Muertes por leptospirosis de {b.periodo}", "personas", edicion["muertes"]))],
                   b.hasta, None, b.atrasado)


def leptospirosis(ctx: Contexto) -> Lectura:
    leida, dichos = diaria_de(ctx, "leptospirosis")
    if not leida:
        lectura = _pdf_lepto(ctx)
        lectura.avisos = dichos
        return lectura
    b, casos, lugares = de_diaria(ctx, LEPTO, "leptospirosis", leida), series_de(leida, "casos"), ["PE", *departamentos()]
    del_anio = [f for c in lugares for f in (
        b.personas(f"leptospirosis-casos:{c}", f"Casos de leptospirosis de {b.periodo}, con los probables", c, suma(leida, "casos", c)),
        b.personas(f"leptospirosis-muertes:{c}", f"Muertes por leptospirosis de {b.periodo}, con las probables", c, suma(leida, "muertes", c)))]
    filas = [*del_anio, confirmadas(b, leida), *semana_confirmados(b, leida), *(b.semana(c, casos[c]) for c in lugares), *b.avance(casos["PE"]),
             b.cambio("PE", casos["PE"], id_="leptospirosis-se-cambio"), *hospital(b, leida, ["PE"])]
    return Lectura(filas, b.hasta, (len(departamentos()), len(leida.tablas["casos"])), b.atrasado, dichos)


LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [(EDA, diarreas), (IRA, respiratorias), (LEPTO, leptospirosis),
                                                                (LEPTO_PDF, boletin_lepto)]
