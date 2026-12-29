"""Los cortes de luz pedidos directamente a OSINERGMIN, en la forma de ``cortes_luz.csv`` (``ext_luz``).

El flujo de n8n guarda la historia. Para saber cómo está hoy basta la página de OSINERGMIN, que da los últimos 30 días en un
solo pedido: así el dato no depende de que el flujo haya corrido. Si no responde, se usa el último archivo del flujo.

Las reglas son las de ``n8n/lib/luz.js``. El 29 de diciembre de 2026 las dos salidas coincidieron en los 30 días. El texto libre de la empresa no se copia.
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime

import httpx

from ..fetch import FetchError
from ..textnorm import fold
from .ext_base import FuenteCaida, departamentos, enviar, provincias

DIRECCION = "https://gisem.osinergmin.gob.pe/InterrupcionesxSE/ServicioVisorInterrupciones.asmx/ConsultaAlerta"
PEDIDO = {"numRegistros": 30, "pIDEmpresa": "000"}
#: Responde en pocos segundos. Si no conecta, no puede quitarles el tiempo de la corrida a las fuentes de salud, que van después.
PLAZO_S = 20
#: La primera línea de una tabla que no vino directamente de la fuente.
MARCA, POR_COPIA = "# por copia: ", "tablero-luz-por-copia"
COLUMNAS = ["registro", "inicio", "fin", "lugares", "ubigeos", "empresa", "motivo", "causa", "usuarios", "registrado", "repetido_de", "retirado"]
_CAMPOS = {"Reg_cod", "Reg_fecha", "Fec_ini", "Fec_fin", "Mot_motivo", "Mot_causa", "Afec_usuarios", "Sis_lugar", "Sis_ubigeo", "empresa"}
NOMBRES = {fold(n): n for n in ("Falla", "Operación", "Programado", "Rechazo de carga", "Internas", "Fenómenos naturales", "Terceros",
                                "Otros suministradores")}


def _texto(v) -> str:
    return " ".join(str(v or "").split())


def _nombre(v, campo: str) -> str:
    """De una lista cerrada: con una palabra nueva los conteos saldrían mal sin avisar."""
    try:
        return NOMBRES[fold(_texto(v))]
    except KeyError as exc:
        raise FuenteCaida(f"usa un valor nuevo en {campo}", repr(_texto(v)[:40])) from exc


def _fecha(v, campo: str) -> str:
    try:
        return datetime.strptime(_texto(v), "%d/%m/%Y %H:%M:%S").strftime("%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise FuenteCaida(f"cambió el formato de {campo}", repr(_texto(v)[:40])) from exc


def ubigeo_conocido(ubigeo: str) -> bool:
    """Uno que termina en 0000 solo dice el departamento. En los demás, la provincia tiene que existir."""
    return ubigeo[:2] in departamentos() if ubigeo.endswith("0000") else ubigeo[:4] in provincias()


def _comprueba(f: dict) -> None:
    if _CAMPOS - set(f):
        raise FuenteCaida(f"la lista de cortes ya no trae {sorted(_CAMPOS - set(f))[0]}")
    ubigeo, usuarios, codigo = (_texto(f[c]) for c in ("Sis_ubigeo", "Afec_usuarios", "Reg_cod"))
    if not (len(ubigeo) == 6 and ubigeo.isdigit() and ubigeo_conocido(ubigeo)):
        raise FuenteCaida("trae un ubigeo desconocido", repr(ubigeo[:20]))
    if not codigo.isdigit() or usuarios and not usuarios.isdigit():
        raise FuenteCaida("trae un código o un número de usuarios que no se lee", repr((codigo[:20], usuarios[:20])))


def _juntos(valores) -> str:
    return "; ".join(sorted({v for v in valores if v}))


def _corte(filas: list[dict]) -> dict:
    """Las filas de un registro son el mismo corte en otro lugar: los usuarios son del corte entero."""
    f = filas[0]
    return {"registro": _texto(f["Reg_cod"]), "inicio": _fecha(f["Fec_ini"], "Fec_ini"),
            "fin": _fecha(f["Fec_fin"], "Fec_fin") if _texto(f["Fec_fin"]) else "",
            "lugares": _juntos(_texto(x["Sis_lugar"]) for x in filas), "ubigeos": _juntos(_texto(x["Sis_ubigeo"]) for x in filas),
            "empresa": _texto(f["empresa"]), "motivo": _nombre(f["Mot_motivo"], "Mot_motivo"), "causa": _nombre(f["Mot_causa"], "Mot_causa"),
            "usuarios": _texto(f["Afec_usuarios"]), "registrado": _fecha(f["Reg_fecha"], "Reg_fecha"), "repetido_de": "", "retirado": "no"}


def _marca_repetidos(cortes: list[dict]) -> list[dict]:
    """El mismo corte anotado dos veces: vale el que trae la hora de fin y, si no decide, el de código menor."""
    vistos: dict[tuple, str] = {}
    for c in sorted(cortes, key=lambda c: (not c["fin"], int(c["registro"]))):
        primero = vistos.setdefault(tuple(c[k] for k in ("empresa", "inicio", "usuarios", "lugares", "ubigeos")), c["registro"])
        c["repetido_de"] = "" if primero == c["registro"] else primero
    return cortes


def a_csv(cuerpo: bytes) -> bytes:
    try:
        filas = json.loads(cuerpo)["d"]
    except (ValueError, KeyError, TypeError) as exc:
        raise FuenteCaida("respondió algo que no son cortes de luz", repr(cuerpo[:60])) from exc
    if not isinstance(filas, list) or not filas:
        raise FuenteCaida("no devolvió ningún corte de luz")
    grupos: dict[str, list[dict]] = {}
    for f in filas:
        _comprueba(f)
        grupos.setdefault(_texto(f["Reg_cod"]), []).append(f)
    salida = io.StringIO()
    escribe = csv.DictWriter(salida, COLUMNAS, lineterminator="\n")
    escribe.writeheader()
    escribe.writerows(_marca_repetidos([_corte(g) for g in grupos.values()]))
    return salida.getvalue().encode()


def dialogo(fetcher, url: str) -> bytes:
    """Primero la fuente. ``url`` es el archivo del flujo: sirve de respaldo, con la fecha de su último registro. El archivo sale
    entonces con el motivo en la primera línea (``separa``): un cambio de forma de OSINERGMIN no puede pasar callado."""
    try:
        return a_csv(_pide(fetcher))
    except (FuenteCaida, httpx.HTTPError) as exc:
        motivo = " ".join(f"{exc} {getattr(exc, 'tecnico', '')}".split())[:200]
        try:
            return f"{MARCA}{motivo}\n".encode() + fetcher.get([url], archive=False).body
        except FetchError as otro:
            raise FuenteCaida("no respondió, y su copia tampoco", motivo) from otro


def separa(cuerpo: bytes) -> tuple[bytes, list[tuple[str, str]]]:
    """(la tabla, por qué se usó la copia, si se usó)."""
    marca = MARCA.encode()
    if not cuerpo.startswith(marca):
        return cuerpo, []
    motivo, _, tabla = cuerpo[len(marca):].partition(b"\n")
    return tabla, [(POR_COPIA, f"Se usó la copia del flujo de n8n: OSINERGMIN {motivo.decode()}")]


def _pide(fetcher) -> bytes:
    r = enviar(fetcher, DIRECCION, segundos=PLAZO_S, json=PEDIDO)
    if r.status_code != 200:
        raise FuenteCaida(f"no respondió (HTTP {r.status_code})")
    return r.content
