"""Arma ``tablero-dengue/1``: en qué distritos se esperan más casos de dengue y dónde puede empezar un brote.

    python -m enso.tablero.dengue --archivo CARPETA --salida CARPETA [--sala sala.json]

``--archivo`` es la rama ``data-dengue`` (``den_archivo`` y ``den_aciertos``). ``--sala`` usa una lectura ya guardada en vez de
pedirla.

Escribe en ``--salida``: ``lista.json`` (la página) y ``resumen.json`` (la línea de «Lo que viene»).

Salidas: 0 documentos escritos; 2 no se pudo, y quedan los anteriores. El motivo va con su código (``docs/operaciones.md``).
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx

from . import den_aciertos, den_archivo, den_lista, den_pais, den_sala
from . import den_modelo as dm
from .den_sala import Lectura, aviso
from .ext_base import LIMA, FuenteCaida, iso
from .ext_salud import fechas_se

NOTA = "Pronóstico propio de este observatorio, hecho con datos públicos. No es un aviso ni una lista oficial del MINSA."
FUENTES = [
    {"id": "sala", "nombre": "MINSA, CDC Perú: Sala situacional diaria de dengue", "url": den_sala.PAGINA,
     "que": "Casos confirmados y probables por distrito probable de infección y semana."},
    {"id": "observatorio", "nombre": "MINSA, CDC Perú: Observatorio de Clima y Salud", "url": "https://app7.dge.gob.pe/maps2/shiny_observatorio_web/",
     "que": "Casos por distrito y semana desde 2018: con ellos se ajustó y se probó el modelo, y se cierra cada año."},
    {"id": "era5-land", "nombre": "Copernicus Climate Change Service, ECMWF: ERA5-Land", "url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
     "que": "Temperatura habitual de cada distrito, tomada del Observatorio del CDC y resumida en una curva anual. Licencia CC BY 4.0."},
    {"id": "opendengue", "nombre": "OpenDengue V1.4 (Clarke y otros, 2024)", "url": "https://doi.org/10.1038/s41597-024-03120-7",
     "que": "Casos del país por semana de 2000 a 2025: con ellos se eligió y se probó la proyección del país. Licencia CC BY-SA 4.0."},
    {"id": "censo", "nombre": "INEI: Censos Nacionales 2025", "url": "https://redatamcpv2025.inei.gob.pe/",
     "que": "Población y servicio de agua de las viviendas."}]
#: La sala no se actualiza los fines de semana ni los feriados: con más días sin un corte nuevo, se avisa.
CORTE_VIEJO_DIAS = 5
#: El modelo se reajusta una vez al año.
MODELO_VIEJO = timedelta(days=400)
#: Días después de que termina un año en que ya debería estar cerrado con el Observatorio.
SIN_CERRAR_DIAS = 35


# --- Documento ------------------------------------------------------------------------------------------------------------

def _avisos_de_fecha(corte: date, hoy: date, repetida: bool) -> list[dict]:
    """``repetida``: ya se dijo que la sala trae otra fecha con los mismos casos."""
    out = []
    if (hoy - corte).days > CORTE_VIEJO_DIAS and not repetida:
        out.append(aviso("den-corte-viejo", f"La sala no trae un corte nuevo desde el {corte:%d/%m/%Y}."))
    if hoy - fechas_se(*dm.base()["hasta"])[1] > MODELO_VIEJO:
        out.append(aviso("den-modelo-viejo", "El modelo se ajustó hace más de un año: toca reajustarlo."))
    return out


def _aviso_de_semana(semana: tuple[int, int], corte: date) -> list[dict]:
    """La última semana que entra al cálculo terminó entre 4 y 10 días antes del corte. En los primeros días de enero, hasta 17: la
    sala ya solo muestra el año nuevo, y con la fecha del corte la lista parecería al día."""
    if den_lista.dias(semana, corte) < den_lista.DIAS_MINIMOS + 7:
        return []
    return [aviso("den-semana-vieja", f"El corte es del {corte:%d/%m/%Y}, pero los casos que usa esta lista son de semanas que terminaron hasta el "
                  f"{fechas_se(*semana)[1]:%d/%m/%Y}: a la fuente le falta alguna semana más nueva.")]


def _aviso_de_cierre(archivo: Path, anio: int, hoy: date) -> list[dict]:
    """El año anterior sigue como quedó cuando la sala lo dejó de mostrar: a sus últimas semanas les faltan casos."""
    fin = fechas_se(anio, den_archivo.semanas_del(anio))[1]
    if not SIN_CERRAR_DIAS < (hoy - fin).days < 180 or not den_archivo.sin_cerrar(archivo, anio):
        return []
    return [aviso("den-anio-sin-cerrar", f"Las últimas semanas de {anio} siguen incompletas: no se pudieron leer del Observatorio del CDC. "
                  "Las listas de diciembre no se pueden comprobar hasta que se completen, y se pierden a los 90 días de su periodo.")]


def _semana(s: tuple[int, int]) -> dict:
    desde, hasta = fechas_se(*s)
    return {"anio": s[0], "semana": s[1], "desde": desde.isoformat(), "hasta": hasta.isoformat()}


def _suma(semanas: list) -> Optional[int]:
    return None if None in semanas else sum(semanas)


def _pais(v: den_lista.Ventana, filas: list[den_lista.Fila]) -> dict:
    """Lo que notificó la fuente y, aparte, lo que se estima cuando lleguen los casos atrasados. El total que se espera no es la suma de los
    distritos, que con el brote creciendo se quedó corta: lo da ``den_pais``, con un rango probado."""
    return {"ultimas4": _suma(v.pais[-4:]), "anteriores4": _suma(v.pais[-8:-4]),
            "estimado4": den_lista.redondo(sum(f.rasgos.ult4 for f in filas)), "estimadoAnteriores4": den_lista.redondo(sum(f.rasgos.antes4 for f in filas))}


def documento(m: Lectura, v: den_lista.Ventana, filas: list, pais: dict, vivo: dict, avisos: list[dict], ahora: datetime) -> dict:
    desde, hasta = den_lista.periodo(v.semana)
    ficha = dm.ficha()
    return {
        "schema": "tablero-dengue/1", "nota": NOTA, "generadoEn": iso(ahora), "corte": m.corte.isoformat(), "semana": _semana(v.semana),
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat()}, "pais": {**_pais(v, filas), **pais}, **den_lista.listas(v, filas),
        "acierto": {"pasado": ficha["retroprueba"], "vivo": vivo}, "modelo": {k: ficha[k] for k in ("id", "ajustadoCon", "ajustadoEl")},
        "fuentes": FUENTES, "avisos": avisos}


def resumen(doc: dict) -> dict:
    """Lo mínimo para una línea: cuántos, cuáles primero y los códigos, para contar sedes en el navegador."""
    def corta(filas: list[dict]) -> dict:
        return {"total": len(filas), "primeros": [f"{f['nombre']} ({f['departamento']})" for f in filas[:3]], "codigos": [f["codigo"] for f in filas]}
    return {**{k: doc[k] for k in ("nota", "generadoEn", "corte", "periodo", "pais")}, "schema": "tablero-dengue-resumen/1",
            "alto": corta(doc["alto"]), "entra": corta(doc["entra"]), "comprobadas": doc["acierto"]["vivo"]["comprobadas"], "avisos": doc["avisos"]}


def arma(m: Lectura, archivo: Path, ahora: datetime) -> dict:
    """Comprueba, archiva, pronostica, sella y verifica. Si la lectura no es creíble, no toca el archivo."""
    hoy, cortes = ahora.astimezone(LIMA).date(), den_archivo.lee(archivo / "cortes.json", {})
    if m.corte > hoy:  # guardado, haría rechazar por viejas todas las lecturas hasta ese día
        raise den_archivo.Rechazada(f"trae el corte del {m.corte}, que todavía no llega")
    m, repetida = den_archivo.sin_novedad(m, cortes)
    faltan = den_archivo.ausentes(m, cortes, archivo)
    nuevos, vistos = den_archivo.compara(m, cortes, archivo, faltan), den_archivo.comprobados(archivo, hoy, faltan)
    avisos = den_archivo.recuerda(cortes, m.corte, nuevos) + den_archivo.avisa_ausentes(m, faltan, vistos) + m.avisos + repetida
    anios = den_archivo.lecturas(archivo, m)
    v = den_lista.ventana(anios, [d.codigo for d in dm.distritos()])
    filas, (pais, de_la_proyeccion) = den_lista.pronostico(v), den_pais.publica(v, hoy, ausentes=den_archivo.sin_comprobar(faltan, vistos))
    den_archivo.archiva(archivo, m, cortes, nuevos, faltan)
    den_aciertos.sella(archivo / "emitidos", den_aciertos.emitido(v, filas, m.corte, iso(ahora), pais["proyeccion"]))
    registro = den_aciertos.revisa(den_aciertos.sellados(archivo / "emitidos"), anios, hoy)
    avisos += (v.avisos + den_lista.salto_del_pais(v) + den_lista.saltos(v) + den_lista.silencios(v, faltan) + _avisos_de_fecha(m.corte, hoy, bool(repetida))
               + _aviso_de_semana(v.semana, m.corte) + _aviso_de_cierre(archivo, v.semana[0] - 1, hoy) + den_aciertos.juzga(registro)
               + de_la_proyeccion)
    return documento(m, v, filas, pais, den_aciertos.resumen(registro, hoy), avisos, ahora)


# --- Correr -----------------------------------------------------------------------------------------------------------------

def _pide(guardada: Optional[Path]) -> bytes:
    from ..fetch import Fetcher, FetchError

    if guardada:
        return guardada.read_bytes()
    fetcher = Fetcher(timeout=60, retries=2, polite_delay=0.25, allow_archive=False, max_seconds=120, robots=True)
    try:
        return den_sala.lee(fetcher)
    except (FetchError, httpx.HTTPError) as exc:
        raise FuenteCaida(f"{type(exc).__name__}: {exc}"[:300]) from exc


def _lectura(guardada: Optional[Path]) -> Lectura:
    """Una tabla con otra forma no siempre tropieza en una comprobación: cualquier tropiezo al leerla es la misma falla."""
    try:
        return den_sala.matriz(_pide(guardada))
    except (ValueError, LookupError, TypeError, AttributeError, OverflowError, RecursionError) as exc:
        raise FuenteCaida(f"la lectura no tiene la forma esperada ({type(exc).__name__}: {exc})"[:300]) from exc


CODIGO = {den_archivo.Rechazada: "den-lectura-rechazada", den_lista.SinAnioAnterior: "den-sin-anio-anterior"}


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True, help="la rama data-dengue")
    ap.add_argument("--salida", type=Path, required=True, help="dónde van lista.json y resumen.json")
    ap.add_argument("--sala", type=Path, help="una lectura guardada con den_sala, en vez de pedirla")
    o = ap.parse_args(argv)
    try:
        doc = arma(_lectura(o.sala), o.archivo, datetime.now(timezone.utc))
    except FuenteCaida as exc:
        # En un solo renglón: un texto de la fuente con saltos de línea no puede dar órdenes a la corrida.
        print(f"::error::{CODIGO.get(type(exc), 'den-sala-caida')}: {' '.join(f'{exc} {exc.tecnico}'.split())}", file=sys.stderr)
        return 2
    den_archivo.escribe(o.salida / "lista.json", doc)
    den_archivo.escribe(o.salida / "resumen.json", resumen(doc))
    for a in doc["avisos"]:
        print(f"::warning::{a['codigo']}: {a['texto']}")
    p = doc["pais"]["proyeccion"]
    print(f"Proyección del país, {doc['periodo']['desde']} a {doc['periodo']['hasta']}: "
          + (f"{p['esperado']}, entre {p['rango'][0]} y {p['rango'][1]}" if p else f"no hay, {doc['pais']['sinProyeccion']}"))
    print(f"Corte {doc['corte']}, SE {doc['semana']['semana']}: {len(doc['alto'])} con más casos, {len(doc['entra'])} donde puede empezar; "
          f"{doc['acierto']['vivo']['comprobadas']} de {doc['acierto']['vivo']['emitidas']} semanas comprobadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
