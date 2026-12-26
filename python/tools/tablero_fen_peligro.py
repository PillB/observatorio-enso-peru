"""Cuántas alertas tiene cada departamento y en qué orden van, para la foto del 24 de diciembre de 2026.

No es un índice: cada alerta es una condición que se cumple o no, con su regla y su indicador a la vista, y todas valen
uno. Un departamento con más alertas va antes; en un empate, el que tiene más de producción. Contar no mide la gravedad:
un huaico con decenas de fallecidos vale lo mismo que una inflación alta, y por eso siempre se dice cuáles son.

Dos reglas distinguen lo que falta de lo que no pasa: ``vacio`` es qué significa un departamento con ``None`` en la fuente
y ``ausente``, uno que no está en ella. Con ``None`` se sabe que no se sabe; con ``False``, que la condición no se cumple.
"""

from __future__ import annotations

from typing import Callable, NamedTuple, Optional

Mapa = dict[str, Optional[float]]


class Alerta(NamedTuple):
    id: str
    tema: str
    nombre: str
    corto: str
    regla: str
    indicador: str
    cumple: Callable[[float], bool]
    vacio: Optional[bool] = None
    ausente: Optional[bool] = False
    parcial: str = ""  # qué se recogió, si la fuente no cubre todo el país: ahí, no aparecer no prueba que no pase


def alertas(pais: dict[str, float]) -> tuple[Alerta, ...]:
    """Las reglas. ``pais`` trae las cifras nacionales contra las que se compara (pobreza, inflación y dengue)."""
    hay = lambda n: n > 0  # noqa: E731
    return (
        Alerta("lluvia", "Lluvia y ríos", "lluvia en riesgo muy alto", "lluvia", "Al menos un distrito en riesgo muy alto por lluvias (CENEPRED e Indeci).", "lluvia-riesgo", hay),
        Alerta("rio", "Lluvia y ríos", "río sobre su umbral", "río", "Al menos una estación pasa su umbral naranja o rojo (ANA).", "rios-umbral", lambda r: r >= 2, vacio=False, ausente=None),
        Alerta("quebrada", "Lluvia y ríos", "huaico o quebrada en una vía", "huaicos", "Al menos una vía nacional dañada por huaico o quebrada (MTC).", "quebradas-vias", hay),
        Alerta("sequia", "Agua", "emergencia por sequía", "sequía", "Al menos un distrito en emergencia por déficit hídrico (DS 158-2026-PCM).", "agua-deficit", hay),
        Alerta("embalse", "Agua", "embalse bajo la mitad", "embalse bajo", "Su embalse más bajo está por debajo del 50 % (ANA).", "embalses-bajos", lambda p: p < 50),
        Alerta("corte", "Agua", "corte de agua reportado", "corte de agua", "Al menos un corte imprevisto en curso en el registro de Sunass, o una localidad con corte reportado. Los programados no cuentan.",
               "agua-cortes-reportados", hay, parcial="los que no están en el registro de Sunass salen de prensa y empresas"),
        Alerta("via", "Vías", "vía interrumpida", "vía cortada", "Al menos un punto de una vía nacional con el paso interrumpido (MTC).", "vias-interrumpidas", hay),
        Alerta("dengue", "Salud", "más dengue que el país", "dengue", f"Más casos por habitante que el país ({pais['dengue']:.0f} por 100 mil, hasta el 12 de diciembre; CDC).", "dengue-departamento",
               lambda t: t > pais["dengue"], vacio=False, ausente=None),
        Alerta("fallecidos", "Personas", "fallecidos por lluvias", "fallecidos por lluvias", "Fallecidos en una de las tres emergencias que se recogieron.", "impacto-fallecidos", hay,
               parcial="solo se recogieron tres emergencias"),
        Alerta("conflicto", "Conflictos", "conflicto o protesta por agua", "conflicto por agua", "Al menos un conflicto o protesta por el agua o El Niño (Defensoría y prensa).", "conflictos-agua", hay,
               parcial="las protestas salen de prensa"),
        Alerta("cultivo", "Producción", "cultivo en riesgo alto", "cultivo en riesgo", "La alerta del MIDAGRI lo nombra para un cultivo en riesgo alto o muy alto.", "cultivos-riesgo", hay),
        Alerta("siembra", "Producción", "siembra bajo lo normal", "siembra baja", "Sembró al menos 10 % menos que su promedio de cinco campañas (MIDAGRI).", "siembras-normal", lambda p: p <= -10, ausente=None),
        Alerta("perdida", "Producción", "cultivos dañados", "cultivos dañados", "Una autoridad o un gremio reportó hectáreas dañadas o perdidas.", "hectareas-perdidas", hay,
               parcial="solo lo que se halló en prensa y comunicados"),
        Alerta("inflacion", "Hogares", "más inflación que el país", "inflación", f"Inflación en 12 meses mayor que la del país ({pais['inflacion']:.2f} %; INEI).".replace(".", ",", 1), "inflacion",
               lambda p: p > pais["inflacion"], ausente=None),
        Alerta("pobreza", "Hogares", "más pobreza que el país", "pobreza", f"Pobreza de 2025 mayor que la del país ({pais['pobreza']:.1f} %; INEI).".replace(".", ",", 1), "pobreza",
               lambda p: p > pais["pobreza"], ausente=None),
    )


def cumple(alerta: Alerta, datos: Mapa, dep: str) -> Optional[bool]:
    """``True`` o ``False`` si se sabe; ``None`` si la fuente no lo dice."""
    if dep not in datos:
        return alerta.ausente
    valor = datos[dep]
    return alerta.vacio if valor is None else alerta.cumple(valor)


def _fila(dep: str, nombre: str, reglas: tuple[Alerta, ...], datos: dict[str, Mapa]) -> dict:
    estado = {a.id: cumple(a, datos[a.id], dep) for a in reglas}
    si = [a for a in reglas if estado[a.id]]
    return {"ubigeo": dep, "nombre": nombre, "total": len(si), "produccion": sum(a.tema == "Producción" for a in si),
            "alertas": [a.id for a in si], "sinDato": [i for i, e in estado.items() if e is None]}


def peligro(nombres: dict[str, str], datos: dict[str, Mapa], pais: dict[str, float]) -> dict:
    """Las reglas y los departamentos, del que tiene más alertas al que tiene menos."""
    reglas = alertas(pais)
    filas = [_fila(dep, nombre, reglas, datos) for dep, nombre in nombres.items()]
    return {"alertas": [{"id": a.id, "tema": a.tema, "nombre": a.nombre, "corto": a.corto, "regla": a.regla, "indicador": a.indicador, "parcial": a.parcial} for a in reglas],
            "departamentos": sorted(filas, key=lambda f: (-f["total"], -f["produccion"], f["nombre"]))}
