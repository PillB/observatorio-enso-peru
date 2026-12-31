"""Documento ``tablero-externo/1``: lo que dicen hoy las instituciones, listo para la mitad izquierda del tablero.

Uso:
    python -m enso.tablero.externo --out DOC.json [--estado ESTADO.json] [--reporte REPORTE.json]
                                   [--corte ISO] [--ahora ISO] [--fixtures DIR] [--modo demo|real]

``--estado`` es la memoria entre corridas (cortes de la mañana, último número de aviso, lecturas de cada estación).
``--fixtures`` lee respuestas archivadas y no usa la red; sin ``--ahora``, la hora es la del corte.
``--modo demo`` marca el documento con ``demo: true``: sus datos son inventados. El robot lee fuentes de verdad y envía
siempre ``--modo real``, aunque los datos internos del tablero sigan siendo de ejemplo.

Salidas: 0, publicó; 1, ninguna fuente respondió (el documento se escribe igual y lo dice); 2, no pudo correr.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from . import (ext_a_hoy, ext_abasto, ext_acumulado, ext_agua_notas, ext_alimentos, ext_autodema, ext_boletines, ext_camas, ext_cdc, ext_censo, ext_coen, ext_contraloria, ext_corte, ext_defensoria, ext_defunciones, ext_diaria, ext_inei,
               ext_inundado, ext_lagunas, ext_luz, ext_luz_directo, ext_manual, ext_midagri, ext_minem, ext_mtc, ext_mtc_notas, ext_ocultos, ext_pechp, ext_precios, ext_protestas, ext_publico, ext_ritmo, ext_salas, ext_salud, ext_senamhi, ext_serie, ext_sitio, ext_sunass)
from .ext_base import (HORAS_HECHO, LIMA, PERU, UTC, Contexto, Fuente, FuenteCaida, Lectura, ListaAtrasada, ambito, desde_iso, hueco, iso,
                       no_futura, pedir_de, pedir_en_vivo)

ESQUEMA = "tablero-externo/2"
#: Tiempo para todos los pedidos de una corrida. El 28 de diciembre de 2026 usó 167 s en GitHub y más de 240 en otras dos máquinas:
#: los avisos del SENAMHI gastaron 106 y las fuentes de salud, que van después, se quedaron sin tiempo.
PRESUPUESTO_S = 300
#: Una fuente que tarda más se nombra en el registro de la corrida.
LENTA_S = 15
#: Tiempo de un pedido entero. El boletín de diarreas del CDC (600 kB) tarda unos 50 s fuera del Perú.
PEDIDO_S = 90
#: La ingesta del tablero no acepta más de 1,5 MB (``MAX_DOCUMENTO``). El 28 de diciembre de 2026 pesaba 1,1 MB. Un día con avisos en todo el país pasaría de ahí por los distritos.
TOPE_BYTES = 1_450_000
MAX_MOTIVO = 400
#: En el orden en que se piden: el dengue casi al final, porque su aplicación puede gastar sola el tiempo de las demás. Las
#: muertes van después: cambian una vez al día, y si no alcanza el tiempo sigue la lectura anterior. Las lagunas, al
#: final: son seis pedidos y, si el INAIGEM se cuelga, gastarían la mitad del tiempo de todas.
LECTORES: list[tuple[Fuente, Callable[[Contexto], Lectura]]] = [
    *ext_senamhi.LECTORES, *ext_pechp.LECTORES, *ext_sitio.LECTORES, *ext_mtc.LECTORES, *ext_mtc_notas.LECTORES, *ext_minem.LECTORES, *ext_defensoria.LECTORES, *ext_protestas.LECTORES,
    *ext_midagri.LECTORES, *ext_precios.LECTORES, *ext_inei.LECTORES, *ext_contraloria.LECTORES, *ext_sunass.LECTORES, *ext_luz.LECTORES, *ext_boletines.LECTORES, *ext_camas.LECTORES, *ext_salud.LECTORES,
    *ext_defunciones.LECTORES, *ext_coen.LECTORES, *ext_alimentos.LECTORES, *ext_inundado.LECTORES, *ext_agua_notas.LECTORES, *ext_lagunas.LECTORES, *ext_manual.LECTORES]
#: Hechos sueltos: si su fuente calla no se listan uno por uno como huecos; lo dicen sus conteos.
EVENTOS = ("agua-nota", "corte-imprevisto", "corte-programado", "corte-desague", "corte-anunciado", "cortes-anunciados", "tramo", "via-limitada", "via-demora", "via-nota", "protesta", "emergencia-suministro", "emergencia-anunciada", "medicina-falta", "ayuda-alimento", "declaracion", "luz-sin-retorno", "luz-otro")
#: Lo que no se baja de una URL: su propio diálogo, con el mismo cliente.
DIALOGOS = {"dengue": ext_cdc.lee, **ext_sunass.DIALOGOS, **ext_autodema.DIALOGOS, **ext_pechp.DIALOGOS, **ext_salas.DIALOGOS, **ext_diaria.DIALOGOS,
            **ext_camas.DIALOGOS, ext_luz.CLAVE: ext_luz_directo.dialogo}


def _huecos(fuente: Fuente, estado: dict, motivo: str) -> list[dict]:
    """Los indicadores que la fuente dio la última vez, ahora sin dato. Si nunca respondió, uno que lo diga."""
    conocidos = estado.get("catalogo", {}).get(fuente.id) or [[f"{fuente.id}:PE", fuente.dimension, fuente.producto,
                                                               "sin unidad", dict(PERU), None]]
    # Solo las muertes llevan sus cifras en el nombre. En las demás, el paréntesis dice qué comunicado o qué umbral es.
    corta = ext_censo.sin_cifras if fuente.id == ext_defunciones.DEFUNCIONES.id else str
    return [hueco(id_, dim, corta(nombre), unidad, fuente, donde, motivo, enlace)
            for id_, dim, nombre, unidad, donde, enlace in conocidos]


def _ficha(f: Fuente, estado: str, ahora: datetime, lectura: Optional[Lectura], detalle: Optional[str]) -> dict:
    censo = lectura.censo if lectura else None
    hasta = lectura.datos_hasta if lectura else None
    return {"id": f.id, "institucion": f.institucion, "producto": f.producto, "url": lectura.pagina if lectura and lectura.pagina else f.url, "licencia": f.licencia,
            "clase": f.clase, "estado": estado, "leidoEn": iso(ahora) if lectura and lectura.leida else None,
            "datosHasta": iso(hasta) if hasta else None, "maxAtrasoHoras": f.max_horas,
            "censo": {"esperados": censo[0], "recibidos": censo[1]} if censo else None, "detalle": detalle}


def _estado_de(fuente: Fuente, indicadores: list[dict]) -> str:
    """Una fuente de hechos que se leyó bien y no trae ninguno está al día: no hubo protestas, no es una falla."""
    if not indicadores and (fuente.max_horas == HORAS_HECHO or fuente is ext_sitio.DICHOS):
        return "ok"
    vistos = {i["estado"] for i in indicadores}
    return "ok" if "vigente" in vistos else "atrasado" if "atrasado" in vistos else "sin_dato"


def _corto(texto: str) -> str:
    """Un motivo puede traer algo que mandó la fuente. En una línea y con tope: uno de 40 mil letras, repetido en cada
    indicador, pasaría del peso que acepta la ingesta y dejaría viejo el tablero entero."""
    return " ".join(texto.split())[:MAX_MOTIVO]


def _evento(fuente: Fuente | str, codigo: str, mensaje: str, severidad: str = "warning") -> dict:
    de = fuente if isinstance(fuente, str) else fuente.id
    huella = hashlib.sha256(f"{de}|tablero|{codigo}".encode()).hexdigest()[:16]
    return {"source": de, "stage": "tablero", "code": codigo, "severity": severidad, "message": _corto(mensaje),
            "fingerprint": huella}


def _sin_futuro(lectura: Lectura, ahora: datetime) -> Lectura:
    """Ninguna hora del dato pasa de la de la corrida: el contrato lo prohíbe y un solo reloj adelantado frenaría el envío
    entero, con todas las demás fuentes."""
    for i in lectura.indicadores:
        if i["datosHasta"]:
            i["datosHasta"] = iso(no_futura(desde_iso(i["datosHasta"]), ahora))
    lectura.datos_hasta = lectura.datos_hasta and no_futura(lectura.datos_hasta, ahora)
    return lectura


def _leida(fuente: Fuente, lectura: Lectura, ctx: Contexto) -> tuple[dict, list[dict], list[dict]]:
    """Lo mismo que ``lee_fuente``, de una que respondió. Si está atrasada, su ficha dice de quién es el atraso."""
    ctx.estado.setdefault("catalogo", {})[fuente.id] = [
        [i[k] for k in ("id", "dimension", "nombre", "unidad", "ambito", "enlace")] for i in lectura.indicadores
        if i["id"].split(":")[0] not in EVENTOS]
    estado, atraso = _estado_de(fuente, lectura.indicadores), ext_ritmo.explica(fuente, lectura, ctx.ahora)
    ctx.atrasos[fuente.id] = atraso
    detalle, falta = atraso.dice if atraso and estado == "atrasado" else lectura.detalle, ext_ritmo.sin_el_siguiente(fuente, lectura, ctx.ahora)
    if falta and estado == "ok":
        estado, detalle = "atrasado", f"{detalle}. {falta}"
    ficha = _ficha(fuente, estado, ctx.ahora, lectura, detalle)
    return ficha, lectura.indicadores, [_evento(fuente, c, m) for c, m in lectura.avisos]


def lee_fuente(fuente: Fuente, lector: Callable, ctx: Contexto) -> tuple[dict, list[dict], list[dict]]:
    """(ficha, indicadores, eventos) de una fuente. Una fuente que falla no toca a las demás."""
    try:
        lectura = _sin_futuro(lector(ctx), ctx.ahora)
    except ListaAtrasada as exc:
        return _ficha(fuente, "atrasado", ctx.ahora, Lectura([], exc.hasta), str(exc)), [], [
            _evento(fuente, "tablero-lista-atrasada", f"{fuente.producto}: {str(exc)}; no se listan sus hechos")]
    except FuenteCaida as exc:
        motivo, tecnico, codigo = str(exc), exc.tecnico, "tablero-fuente-caida"
    except Exception as exc:  # noqa: BLE001 — un error del lector también es un hueco: nunca un valor a medias
        motivo, tecnico, codigo = "respondió algo que el tablero no sabe leer", f"{type(exc).__name__}: {str(exc)[:120]}", "tablero-lector-roto"
    else:
        return _leida(fuente, lectura, ctx)
    motivo = _corto(motivo)
    filas = _huecos(fuente, ctx.estado, f"{fuente.institucion}: {motivo}")
    dicho = f"{fuente.producto}: {motivo}" + (f" [{tecnico}]" if tecnico else "")
    return _ficha(fuente, "error", ctx.ahora, None, motivo), filas, [_evento(fuente, codigo, dicho)]


def _con_historia(ctx: Contexto, filas: list[dict]) -> list[dict]:
    """Les pone su serie a las filas. La historia es un agregado: si falla, el documento sale sin ella, con sus valores de hoy."""
    try:
        ext_serie.agrega(ctx.estado, filas, ctx.ahora)
        ext_a_hoy.agrega(ctx, filas)
        return [_evento("serie", "tablero-historia-no-cuadra", dicho) for dicho in ext_serie.rechazos(ctx.estado)]
    except Exception as exc:  # noqa: BLE001 — como un lector: su error se dice y no toca a los demás
        return [_evento("serie", "tablero-lector-roto", f"la historia no se pudo armar [{type(exc).__name__}: {str(exc)[:120]}]")]


def _lee_acumulados(ctx: Contexto) -> list[dict]:
    """Cuántos hechos distintos hubo cada día. También es un agregado: lo que falte no quita la cifra de hoy."""
    try:
        fallas = ext_acumulado.lee(ctx)
    except Exception as exc:  # noqa: BLE001 — como un lector: su error se dice y no toca a los demás
        return [_evento("acumulado", "tablero-lector-roto", f"no se pudo sumar desde noviembre [{type(exc).__name__}: {str(exc)[:120]}]")]
    return [_evento("acumulado", "tablero-fuente-caida", f"no se actualizó lo sumado desde noviembre: {'; '.join(fallas)}")] if fallas else []


def _con_abasto(ctx: Contexto, filas: list[dict]) -> list[dict]:
    """El abastecimiento por producto. Es un agregado: si algo falla, la cuenta de emergencias queda como estaba y el registro dice qué pasó."""
    try:
        return [_evento("abasto", c, m) for c, m in ext_abasto.agrega(ctx, filas)]
    except Exception as exc:  # noqa: BLE001 — como un lector: su error se dice y no toca a los demás
        return [_evento("abasto", "tablero-lector-roto", f"no se pudo armar el abastecimiento por producto [{type(exc).__name__}: {str(exc)[:120]}]")]


def _sin_huecos_repetidos(filas: list[dict]) -> list[dict]:
    """Un mismo indicador puede salir de dos fuentes, según cuál trae el dato más nuevo (los embalses de Arequipa). Si una cae, el
    hueco que deja no repite la fila que dio la otra: dos con el mismo ``id`` harían rechazar el documento entero."""
    vistos = {i["id"] for i in filas if i["estado"] != "sin_dato"}
    out = []
    for i in filas:
        if i["estado"] != "sin_dato" or i["id"] not in vistos:
            out.append(i)
        vistos.add(i["id"])
    return out


def _dichos_del_censo(huecos: list[dict], retiradas: set[str]) -> list[dict]:
    eventos = [_evento(f, "tablero-fila-perdida", f"{n} filas que venían ya no vienen") for f, n in Counter(i["fuente"] for i in huecos).items()]
    if retiradas:
        eventos.append(_evento("censo", "tablero-familia-retirada", f"con otro código ya no salen: {', '.join(sorted(retiradas))}", "info"))
    return eventos


def _con_faltantes(ctx: Contexto, antes: dict, fichas: list[dict], filas: list[dict]) -> tuple[list[dict], list[dict]]:
    """(``filas`` y un hueco por cada fila fija que dejó de venir, los eventos). ``antes``: el catálogo con que empezó la corrida."""
    pedidas = {f["id"] for f in fichas}
    try:
        huecos, retiradas = ext_censo.huecos(ctx, antes, filas, {f.id: f for f, _ in LECTORES if f.id in pedidas}, os.environ.get("GITHUB_SHA", ""))
    except Exception as exc:  # noqa: BLE001 — como un lector: su error se dice y no toca a los demás
        return filas, [_evento("censo", "tablero-lector-roto", f"no se pudo comparar con la lectura anterior [{type(exc).__name__}: {str(exc)[:120]}]")]
    return filas + huecos, _dichos_del_censo(huecos, retiradas)


def _filas_por_avisar(ctx: Contexto, doc: dict, eventos: list[dict]) -> Optional[list[dict]]:
    """``None`` si no se pudo revisar: la incidencia lo dice en vez de cerrarse."""
    try:
        return ext_censo.por_avisar(ctx, doc["fuentes"], doc["indicadores"])
    except Exception as exc:  # noqa: BLE001 — el documento sale igual
        eventos.append(_evento("censo", "tablero-lector-roto", f"no se pudieron revisar las filas [{type(exc).__name__}: {str(exc)[:120]}]"))
        return None


def documento(ctx: Contexto, corte: datetime, lectores=None) -> tuple[dict, list[dict]]:
    """El documento del contrato y los eventos de la corrida. Actualiza ``ctx.estado``."""
    antes = dict(ctx.estado.get("catalogo", {}))
    fichas, filas, eventos = [], [], [] if lectores else _lee_acumulados(ctx)  # con unos cuantos lectores, solo ellos piden
    for fuente, lector in lectores or LECTORES:
        reloj = time.monotonic()
        ficha, suyas, dichos = lee_fuente(fuente, lector, ctx)
        if (tardo := time.monotonic() - reloj) >= LENTA_S:
            print(f"  {fuente.id}: {tardo:.0f} s")
        fichas.append(ficha)
        filas += suyas
        eventos += dichos
    filas, dichos = _con_faltantes(ctx, antes, fichas, _sin_huecos_repetidos(filas))
    eventos += dichos
    filas = ext_ocultos.protege(filas)
    ext_corte.compara(ctx.estado, filas, ctx.ahora)
    ext_corte.congela(ctx.estado, filas, ctx.ahora)
    eventos += _con_historia(ctx, filas)
    ext_acumulado.agrega(ctx.estado, filas, ctx.ahora.astimezone(LIMA).date())
    eventos += [] if lectores else _con_abasto(ctx, filas)
    doc = {"schema": ESQUEMA, "demo": False, "generadoEn": iso(ctx.ahora), "corte": iso(corte), "fuentes": fichas,
           "indicadores": filas}
    return doc, eventos


def _sin_vacios(filas: list[dict]) -> list[dict]:
    """Las filas como van en ``tablero-externo/2``: sin los campos que serían ``null``. ``valor`` y ``datosHasta`` se escriben siempre: que falte un dato se dice."""
    return [{k: v for k, v in i.items() if v is not None or k not in ext_publico.VACIOS} for i in filas]


def _pesa(doc) -> int:
    return len(json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode())


def _altura(i: dict) -> float:
    """El nivel de un aviso. Uno sin dato (su fuente falló) va por debajo de todos: su provincia tampoco lo tiene."""
    return i["valor"] or 0


def _por_provincia(filas: list[dict], familia: str) -> list[list[dict]]:
    """Los distritos de un aviso, por provincia, la de aviso más bajo primero."""
    out: dict[str, list[dict]] = {}
    for i in filas:
        if i["id"].startswith(familia + ":") and i["ambito"]["nivel"] == "distrito":
            out.setdefault(i["ambito"]["codigo"][:4], []).append(i)
    return sorted(out.values(), key=lambda p: (max(map(_altura, p)), p[0]["ambito"]["codigo"]))


def _resume(provincia: list[dict]) -> list[dict]:
    """Lo que queda de una provincia sin sus distritos. La lluvia ya trae la fila de cada provincia; las quebradas no: sin una,
    sus sedes saldrían sin aviso."""
    peor = max(provincia, key=_altura)
    familia, codigo = peor["id"].split(":")
    if familia == "aviso-lluvia":
        return []
    return [{**peor, "id": f"{familia}:{codigo[:4]}", "ambito": ambito(codigo[:4]), "anterior": None}]


def _a_quitar(filas: list[dict], sobra: int) -> tuple[list[list[dict]], list[dict]]:
    """(las provincias que pierden sus distritos, las filas que los resumen) para ahorrar ``sobra`` bytes."""
    quita, pone = [], []
    for familia in ("aviso-lluvia", "aviso-quebradas"):
        for provincia in _por_provincia(filas, familia):
            if sobra <= 0:
                return quita, pone
            queda = _resume(provincia)
            quita.append(provincia)
            pone += queda
            sobra -= _pesa(provincia) - _pesa(queda)
    return quita, pone


def recorta(doc: dict, eventos: list[dict]) -> None:
    """Le quita los campos vacíos y, si aun así no cabe, los avisos pierden distritos, de a una provincia entera y solo las que hagan falta: primero los
    de lluvia y después los de quebradas. Cada distrito queda con el nivel de su provincia, que es el más alto de los suyos:
    exagera, nunca calla. Un documento rechazado dejaría la pantalla vieja."""
    doc["indicadores"] = _sin_vacios(doc["indicadores"])
    sobra = _pesa(doc) - TOPE_BYTES
    if sobra <= 0:
        return
    quita, pone = _a_quitar(doc["indicadores"], sobra + 400)  # 400: lo que ocupa decirlo
    fuera = {i["id"] for provincia in quita for i in provincia}
    doc["indicadores"] = [i for i in doc["indicadores"] if i["id"] not in fuera] + _sin_vacios(pone)
    ficha = next(f for f in doc["fuentes"] if f["id"] == ext_senamhi.AVISOS.id)
    ficha["detalle"] = f"{ficha['detalle']}. Hoy, en {len(quita)} provincias, sin el detalle por distrito: no cabe"
    eventos.append(_evento(ext_senamhi.AVISOS, "tablero-recortado",
                           f"el documento pasaba de {TOPE_BYTES // 1000} kB: se quitaron {len(fuera)} distritos de {len(quita)} provincias"))


def _opciones(argv) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--corte")
    ap.add_argument("--ahora")
    ap.add_argument("--estado", type=Path)
    ap.add_argument("--lento", type=Path, help="lo que dejó ext_lento: los boletines que no caben en esta corrida")
    ap.add_argument("--reporte", type=Path)
    ap.add_argument("--fixtures", type=Path)
    ap.add_argument("--modo", choices=("demo", "real"), default="real")
    return ap.parse_args(argv)


def _horas(a: argparse.Namespace) -> tuple[datetime, datetime]:
    """(ahora, corte). El corte por defecto es la hora en punto; con respuestas archivadas, el reloj es el del corte."""
    corte = desde_iso(a.corte) if a.corte else None
    if a.ahora:
        ahora = desde_iso(a.ahora)
    elif a.fixtures and corte:
        ahora = corte
    else:
        ahora = datetime.now(UTC).replace(microsecond=0)
    corte = corte or ext_corte.en_punto(ahora)
    if corte > ahora:
        raise FuenteCaida(f"el corte {iso(corte)} es posterior a la hora de la corrida {iso(ahora)}")
    return ahora, corte


def _memoria(ruta: Optional[Path]) -> dict:
    """La memoria de la corrida anterior. Una memoria rota no detiene el tablero: se empieza de cero y se pierde el
    «desde ayer» hasta el corte siguiente."""
    if not ruta or not ruta.exists():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except ValueError:
        print(f"aviso: {ruta} no es JSON; se empieza sin memoria", file=sys.stderr)
        return {}
    return datos if isinstance(datos, dict) else {}


def _estado(a: argparse.Namespace) -> dict:
    """La memoria de la corrida anterior o, con respuestas archivadas, la que las acompaña."""
    memoria = _memoria(a.estado) or _memoria(a.fixtures / "estado-inicial.json" if a.fixtures else None)
    return {**memoria, **_memoria(a.lento)}


def escribe(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    provisional = ruta.with_name(ruta.name + ".tmp")
    provisional.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    provisional.replace(ruta)


def _pedidor(fixtures: Optional[Path]):
    if fixtures:
        if not fixtures.is_dir():
            raise FuenteCaida(f"no existe la carpeta de respuestas {fixtures}")
        return pedir_de(fixtures)
    from ..fetch import Fetcher

    fetcher = Fetcher(timeout=30, retries=2, polite_delay=0.25, allow_archive=False, max_seconds=PEDIDO_S,
                      budget_s=PRESUPUESTO_S, robots=True)
    return pedir_en_vivo(fetcher, DIALOGOS)


def corre(a: argparse.Namespace) -> int:
    ahora, corte = _horas(a)
    ctx = Contexto(ahora, _pedidor(a.fixtures), _estado(a))
    reloj = time.monotonic()
    doc, eventos = documento(ctx, corte)
    doc["demo"] = a.modo == "demo"
    recorta(doc, eventos)
    atrasos = ext_ritmo.por_avisar(ctx, doc["fuentes"], ctx.atrasos)  # anota en la memoria: va antes de guardarla
    faltas = _filas_por_avisar(ctx, doc, eventos)
    escribe(a.out, doc)
    if a.estado:
        escribe(a.estado, ctx.estado)
    if a.reporte:
        escribe(a.reporte, {"publication": doc["generadoEn"], "events": eventos, "atrasos": atrasos, "filas": faltas})
    vivas = [f for f in doc["fuentes"] if f["estado"] in ("ok", "atrasado")]
    print(f"{iso(corte)}: {len(vivas)} de {len(doc['fuentes'])} fuentes, {len(doc['indicadores'])} indicadores, "
          f"{a.out.stat().st_size / 1000:.0f} kB, {time.monotonic() - reloj:.1f} s")
    print(f"  {ext_abasto.resumen(ctx, doc['indicadores'])}")
    for e in eventos:
        print(f"  {e['code']} {e['source']}: {e['message']}")
    return 0 if vivas else 1


def main(argv=None) -> int:
    a = _opciones(argv)
    try:
        return corre(a)
    except (FuenteCaida, OSError) as exc:
        print(f"no pudo correr: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
