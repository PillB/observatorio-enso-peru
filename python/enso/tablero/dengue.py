"""Arma ``tablero-dengue/1``: en qué distritos se esperan más casos de dengue y dónde puede empezar un brote.

    python -m enso.tablero.dengue --archivo CARPETA --salida CARPETA [--sala sala.json]

``--archivo`` es la rama ``data-dengue``: la última lectura de cada año (con las casillas de 1 a 4 casos tapadas), el total
del país en cada corte y las listas selladas de cada semana. ``--sala`` usa una lectura ya guardada en vez de pedirla.

Escribe en ``--salida``: ``lista.json`` (la página) y ``resumen.json`` (la línea de «Lo que viene»).

Salidas: 0 documentos escritos; 2 no se pudo, y quedan los anteriores. El motivo va con su código (``docs/operaciones.md``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx

from . import den_aciertos, den_lista, den_sala
from . import den_modelo as dm
from .den_lista import Anio, tapa
from .den_sala import Lectura, aviso
from .ext_base import LIMA, FuenteCaida, iso
from .ext_salud import fechas_se

FUENTES = [
    {"id": "sala", "nombre": "MINSA, CDC Perú: Sala situacional diaria de dengue", "url": den_sala.PAGINA,
     "que": "Casos confirmados y probables por distrito probable de infección y semana."},
    {"id": "observatorio", "nombre": "MINSA, CDC Perú: Observatorio de Clima y Salud", "url": "https://app7.dge.gob.pe/maps2/shiny_observatorio_web/",
     "que": "Casos por distrito y semana desde 2018, y temperatura habitual: con ellos se ajustó y se probó el modelo."},
    {"id": "censo", "nombre": "INEI: Censos Nacionales 2025", "url": "https://redatamcpv2025.inei.gob.pe/",
     "que": "Población y servicio de agua de las viviendas."}]
#: La sala no se actualiza los fines de semana ni los feriados: con más días sin un corte nuevo, se avisa.
CORTE_VIEJO_DIAS = 5
#: El modelo se reajusta una vez al año.
MODELO_VIEJO = timedelta(days=400)


class Rechazada(FuenteCaida):
    """La lectura llegó entera, pero no es creíble frente a la anterior."""


def _lee(ruta: Path, vacio):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.is_file() else vacio


def _escribe(ruta: Path, doc) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    os.replace(temporal, ruta)


# --- Archivo --------------------------------------------------------------------------------------------------------------

def cerradas(m: Lectura) -> list[int]:
    """Los casos del país en las semanas que ya terminaron. La que corre no se guarda: con tan pocos distritos, el total del
    país descubriría las casillas tapadas."""
    return [n for s, n in enumerate(m.pais, 1) if fechas_se(m.anio, s)[1] < m.corte]


def compara(m: Lectura, cortes: dict) -> list[dict]:
    """La lectura contra el corte anterior del mismo año, en las semanas que aquel ya tenía cerradas. Los descartes bajan un
    poco los totales; más que eso es una falla."""
    antes = {c: d for c, d in cortes.items() if d["anio"] == m.anio}
    if not antes:
        return []
    corte, d = max(antes.items())
    if m.corte.isoformat() < corte:
        raise Rechazada(f"trae el corte del {m.corte}, más viejo que el del {corte} ya leído")
    total = sum(m.pais[:max(map(int, d["semanas"]), default=0)])
    razon = total / d["total"] if d["total"] else 1
    if razon < 0.8:
        raise Rechazada(f"las semanas cerradas el {corte} bajaron de {d['total']} a {total} casos")
    if razon < 0.97:
        return [aviso("den-total-baja", f"Las semanas ya cerradas el {corte} bajaron {round(100 * (1 - razon))} % en esta lectura.")]
    return []


def archiva(carpeta: Path, m: Lectura, cortes: dict) -> None:
    """La lectura con sus casillas de 1 a 4 tapadas, y las diez últimas semanas del país: con ellas se mide el atraso."""
    pais = cerradas(m)
    n = len(pais)
    _escribe(carpeta / "casos" / f"{m.anio}.json", {"corte": m.corte.isoformat(), "semanas": n,
                                                    "casos": {c: [tapa(x) for x in v[:n]] for c, v in sorted(m.casos.items()) if sum(v[:n])}})
    cortes[m.corte.isoformat()] = {"anio": m.anio, "total": sum(pais), "semanas": {str(s): pais[s - 1] for s in range(max(1, n - 9), n + 1)}}
    _escribe(carpeta / "cortes.json", dict(sorted(cortes.items())))


def lecturas(carpeta: Path, m: Lectura) -> dict[int, Anio]:
    """El año en curso con sus números completos, y el anterior como quedó en el archivo."""
    out = {m.anio: Anio(m.corte, len(m.pais), m.casos)}
    antes = _lee(carpeta / "casos" / f"{m.anio - 1}.json", None)
    if antes:
        out[m.anio - 1] = Anio(date.fromisoformat(antes["corte"]), antes["semanas"], antes["casos"])
    return out


# --- Documento ------------------------------------------------------------------------------------------------------------

def _avisos_de_fecha(corte: date, hoy: date) -> list[dict]:
    out = []
    if (hoy - corte).days > CORTE_VIEJO_DIAS:
        out.append(aviso("den-corte-viejo", f"La sala no trae un corte nuevo desde el {corte:%d/%m/%Y}."))
    if hoy - fechas_se(*dm.base()["hasta"])[1] > MODELO_VIEJO:
        out.append(aviso("den-modelo-viejo", "El modelo se ajustó hace más de un año: toca reajustarlo."))
    return out


def _semana(s: tuple[int, int]) -> dict:
    desde, hasta = fechas_se(*s)
    return {"anio": s[0], "semana": s[1], "desde": desde.isoformat(), "hasta": hasta.isoformat()}


def _pais(filas: list[den_lista.Fila]) -> dict:
    """Sin un total esperado: el rango de una suma no se ha medido, y con el brote creciendo se quedó corto."""
    return {"ultimas4": den_lista.redondo(sum(f.rasgos.ult4 for f in filas)), "anteriores4": den_lista.redondo(sum(f.rasgos.antes4 for f in filas))}


def documento(m: Lectura, anios: dict[int, Anio], v: den_lista.Ventana, filas: list, vivo: dict, avisos: list[dict], ahora: datetime) -> dict:
    desde, hasta = den_lista.periodo(v.semana)
    ficha = dm.ficha()
    return {
        "schema": "tablero-dengue/1", "generadoEn": iso(ahora), "corte": m.corte.isoformat(), "semana": _semana(v.semana),
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
        "notificado": round(100 * den_lista.completa(den_lista.dias(v.semana, anios[v.semana[0]].corte))),
        "pais": _pais(filas), **den_lista.listas(v, filas),
        "acierto": {"pasado": ficha["retroprueba"], "vivo": vivo}, "modelo": {k: ficha[k] for k in ("id", "ajustadoCon", "ajustadoEl")},
        "fuentes": FUENTES, "avisos": avisos}


def resumen(doc: dict) -> dict:
    """Lo mínimo para una línea: cuántos, cuáles primero y los códigos, para contar sedes en el navegador."""
    def corta(filas: list[dict]) -> dict:
        return {"total": len(filas), "primeros": [f["nombre"] for f in filas[:3]], "codigos": [f["codigo"] for f in filas]}
    return {**{k: doc[k] for k in ("generadoEn", "corte", "periodo", "pais")}, "schema": "tablero-dengue-resumen/1",
            "alto": corta(doc["alto"]), "entra": {**corta(doc["entra"]), "total": doc["entraTotal"]}, "comprobadas": doc["acierto"]["vivo"]["comprobadas"],
            "avisos": doc["avisos"]}


def arma(m: Lectura, archivo: Path, ahora: datetime) -> dict:
    """Comprueba, archiva, pronostica, sella y verifica. Si la lectura no es creíble, no toca el archivo."""
    cortes = _lee(archivo / "cortes.json", {})
    avisos = compara(m, cortes) + m.avisos
    anios = lecturas(archivo, m)
    v = den_lista.ventana(anios, [d.codigo for d in dm.distritos()])
    filas = den_lista.pronostico(v)
    archiva(archivo, m, cortes)
    den_aciertos.sella(archivo / "emitidos", den_aciertos.emitido(v, filas, m.corte, iso(ahora)))
    vivo = den_aciertos.resumen(den_aciertos.sellados(archivo / "emitidos"), anios)
    avisos += v.avisos + den_lista.silencios(v) + _avisos_de_fecha(m.corte, ahora.astimezone(LIMA).date()) + den_aciertos.juzga(vivo)
    return documento(m, anios, v, filas, vivo, avisos, ahora)


def _pide(guardada: Optional[Path]) -> bytes:
    from ..fetch import Fetcher, FetchError

    if guardada:
        return guardada.read_bytes()
    fetcher = Fetcher(timeout=60, retries=2, polite_delay=0.25, allow_archive=False, max_seconds=120, robots=True)
    try:
        return den_sala.lee(fetcher)
    except (FetchError, httpx.HTTPError) as exc:
        raise FuenteCaida(f"{type(exc).__name__}: {exc}"[:300]) from exc


def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archivo", type=Path, required=True, help="la rama data-dengue")
    ap.add_argument("--salida", type=Path, required=True, help="dónde van lista.json y resumen.json")
    ap.add_argument("--sala", type=Path, help="una lectura guardada con den_sala, en vez de pedirla")
    o = ap.parse_args(argv)
    try:
        doc = arma(den_sala.matriz(_pide(o.sala)), o.archivo, datetime.now(timezone.utc))
    except FuenteCaida as exc:
        codigo = "den-lectura-rechazada" if isinstance(exc, Rechazada) else "den-sala-caida"
        print(f"::error::{codigo}: {exc} {exc.tecnico}".rstrip(), file=sys.stderr)
        return 2
    _escribe(o.salida / "lista.json", doc)
    _escribe(o.salida / "resumen.json", resumen(doc))
    for a in doc["avisos"]:
        print(f"::warning::{a['codigo']}: {a['texto']}")
    print(f"Corte {doc['corte']}, SE {doc['semana']['semana']}: {len(doc['alto'])} con más casos, {doc['entraTotal']} donde puede empezar; "
          f"{doc['acierto']['vivo']['comprobadas']} de {doc['acierto']['vivo']['emitidas']} semanas comprobadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
