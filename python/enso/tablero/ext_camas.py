"""Camas con pacientes de dengue y camas de hospital libres, del panel público del MINSA (Dirección de Operaciones en Salud).

Es un Power BI abierto, sin usuario ni bloqueo. Cada hospital del MINSA y de los gobiernos regionales declara sus camas una vez
al día, por la mañana; EsSalud y los privados no están. Se mandan las mismas consultas que hacen sus páginas «Resumen
ejecutivo», «Hospitalización», «UCI» y «UVICLIN»: cantidades de camas, por día, hospital o departamento.

* **Solo se piden cantidades de camas.** ``CAMPOS`` es la lista cerrada de lo que sale en una consulta, y una prueba la compara
  con cada pedido: para agregar un campo hay que revisarlo ahí.
* «Camas de dengue» tiene dos sentidos. **Ocupadas por dengue**: en cualquier servicio. **UVICLIN**: las unidades que se abrieron
  solo para vigilar dengue; son las únicas con un total propio, así que las libres «para dengue» son de ahí.
* **El día a medio declarar no vale.** De madrugada el último día trae pocos hospitales: se usa el último con al menos
  ``DECLARADOS`` de lo usual en los días anteriores.
* De 1 a 4 personas no se da el número, como en las demás enfermedades, ni el que dejaría saberlo restando (``ext_ocultos``). Los
  hospitales salen desde cinco.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from statistics import median
from typing import Optional

import httpx

from .ext_base import (LIMA, PERU, Contexto, Fuente, FuenteCaida, Lectura, _json, ambito, codigo_dep, codigo_distrito,
                       departamentos, enviar, hueco, indicador, no_futura, numero)

RECURSO = "88c88c7b-11ec-43ec-a6d0-6038753302a5"
PAGINA = ("https://app.powerbi.com/view?r=eyJrIjoiODhjODhjN2ItMTFlYy00M2VjLWE2ZDAtNjAzODc1MzMwMmE1IiwidCI6Ijc5MDVjMWZjLTkzM2MtNDUy"
          "YS04YjgzLWIyZTU2NDU1ZDE2YSIsImMiOjR9")
API = "https://wabi-south-central-us-api.analysis.windows.net/public/reports/"
CAMAS = Fuente("minsa-camas-dengue", "MINSA", "Camas de los hospitales del MINSA y regionales", PAGINA,
               "Información pública (Ley N° 27806)", "observado", 48, "salud")
CLAVE = "camas-dengue.json"
#: El modelo del informe. Si lo vuelven a publicar cambia de número: entonces se busca el nuevo.
MODELO = 11836017
DIAS = 10
DECLARADOS = 0.7
POCAS = 5
SIN_NUMERO = "Menos de 5 personas: no se da el número"
NADIE = "Ningún hospital de este departamento declaró sus camas ese día"
#: Cuando declararon unas camas y las otras no. Sin la cifra: puede ser una de las que se ocultan.
FALTAN = {"camas-disponibles": "Sus hospitales no declararon ese día las camas libres; sí las ocupadas por dengue",
          "camas-dengue-ocupadas": "Sus hospitales no declararon ese día las camas ocupadas por dengue; sí las libres"}
OCUPADAS, DISPONIBLES = "Camas ocupadas por dengue", "Camas de hospital disponibles"

TABLAS = {"o": "OPENLINE", "r": "RENIPRESS", "m": "MEDIDAS", "c": "Calendario"}
#: Todo lo que se pide, y nada más: (tabla, campo).
CAMPOS = {("c", "Date"), ("o", "FECHA_HORA"), ("o", "COL_COD_CAT_ESTABLECIMIENTO"), ("o", "DEPARTAMENTO"), ("o", "PROVINCIA"),
          ("o", "DISTRITO"), ("o", "ESTABLECIMIENTO"), ("o", "TIENE_REGISTROS_HISTORICOS"), ("r", "Departamento"), ("r", "DISA"),
          ("m", "TOTAL_CAMAS_DENGUE"), ("m", "TOTAL_UCI"), ("m", "UVICLIN_CAMAS_OFERTADASS"), ("m", "UVICLIN_CAMAS_OCUPADAS"),
          ("m", "HOSP_OPE"), ("m", "HOSP_OCUP"), ("m", "HOSP_DISP"), ("m", "UCI_OPE"), ("m", "UCI_DISP")}
CUENTA, MAXIMO = 2, 4
ROMANO = re.compile(r"[ivx]+(-\d)?")
#: El código del establecimiento (RENIPRESS) son los ocho dígitos con que empieza su identificador en el panel.
CODIGO = re.compile(r"\d{8}")


# --- Lo que se pide ------------------------------------------------------------------------------------------------------

def _campo(tabla: str, campo: str) -> dict:
    if (tabla, campo) not in CAMPOS:
        raise ValueError(f"{TABLAS.get(tabla)}.{campo} no está en la lista de lo que se puede pedir")
    clase = "Measure" if tabla == "m" else "Column"
    return {clase: {"Expression": {"SourceRef": {"Source": tabla}}, "Property": campo}}


def _resumen(tabla: str, campo: str, funcion: int) -> dict:
    return {"Aggregation": {"Expression": _campo(tabla, campo), "Function": funcion}}


def _es(tabla: str, campo: str, literal: str) -> dict:
    return {"Condition": {"In": {"Expressions": [_campo(tabla, campo)], "Values": [[{"Literal": {"Value": literal}}]]}}}


def _dia_es(dia: str) -> dict:
    return _es("c", "Date", f"datetime'{dia}T00:00:00'")


def _medidas(*campos: str) -> list[dict]:
    return [_campo("m", c) for c in campos]


def _con_registro() -> dict:
    return _es("o", "TIENE_REGISTROS_HISTORICOS", "'SI'")


def por_dia(desde: str) -> tuple[list, list]:
    """Día → hospitales que declararon, la última hora y las camas del país."""
    donde = {"Condition": {"Comparison": {"ComparisonKind": 2, "Left": _campo("c", "Date"),
                                          "Right": {"Literal": {"Value": f"datetime'{desde}T00:00:00'"}}}}}
    return ([_campo("c", "Date"), _resumen("o", "COL_COD_CAT_ESTABLECIMIENTO", CUENTA), _resumen("o", "FECHA_HORA", MAXIMO),
             *_medidas("TOTAL_CAMAS_DENGUE", "TOTAL_UCI", "UVICLIN_CAMAS_OFERTADASS", "UVICLIN_CAMAS_OCUPADAS")],
            [_con_registro(), donde])


def por_hospital(dia: str) -> tuple[list, list]:
    lugar = [_campo("o", c) for c in ("DEPARTAMENTO", "PROVINCIA", "DISTRITO", "ESTABLECIMIENTO", "COL_COD_CAT_ESTABLECIMIENTO")]
    return lugar + _medidas("TOTAL_CAMAS_DENGUE", "UVICLIN_CAMAS_OFERTADASS", "UVICLIN_CAMAS_OCUPADAS"), [_con_registro(), _dia_es(dia)]


def _regulares() -> list[dict]:
    return _medidas("HOSP_OPE", "HOSP_OCUP", "HOSP_DISP", "UCI_OPE", "UCI_DISP")


def regulares_pais(dia: str) -> tuple[list, list]:
    return _regulares(), [_dia_es(dia)]


def regulares_dep(dia: str) -> tuple[list, list]:
    return [_campo("r", "Departamento"), *_regulares()], [_dia_es(dia)]


def regulares_diris(dia: str) -> tuple[list, list]:
    """Por dirección de salud: Lima tiene cinco, y en el departamento entero no se ve que una esté casi llena."""
    return [_campo("r", "DISA"), *_regulares()], [_dia_es(dia)]


def consulta(pide: list[dict], donde: list[dict], modelo: int = MODELO) -> dict:
    usadas = [t for t in TABLAS if f'"Source": "{t}"' in json.dumps([pide, donde])]
    q = {"Version": 2, "From": [{"Name": t, "Entity": TABLAS[t], "Type": 0} for t in usadas],
         "Select": [{**p, "Name": f"s{n}"} for n, p in enumerate(pide)], "Where": donde}
    forma = {"Primary": {"Groupings": [{"Projections": list(range(len(pide)))}]},
             "DataReduction": {"DataVolume": 4, "Primary": {"Window": {"Count": 1000}}}, "Version": 1}
    orden = {"SemanticQueryDataShapeCommand": {"Query": q, "Binding": forma}}
    return {"version": "1.0.0", "queries": [{"Query": {"Commands": [orden]}}], "cancelQueries": [], "modelId": modelo}


# --- Lo que responde -----------------------------------------------------------------------------------------------------

def _fila(r: dict, columnas: list[dict], antes: list, dichos: dict) -> list:
    """Una fila. ``R`` y ``Ø`` son máscaras de bits: lo que se repite de la fila anterior y lo que está vacío."""
    if "C" not in r:
        return [r.get(c["N"]) for c in columnas]
    valores, fila = iter(r["C"]), []
    for n, c in enumerate(columnas):
        if r.get("R", 0) >> n & 1:
            fila.append(antes[n])
        elif r.get("Ø", 0) >> n & 1:
            fila.append(None)
        else:
            v = next(valores)
            fila.append(dichos[c["DN"]][v] if "DN" in c and isinstance(v, int) else v)
    return fila


def filas(respuesta: dict) -> list[list]:
    """Las filas de una respuesta de Power BI. Una incompleta (``RT``: hay más páginas) no vale."""
    try:
        ds = respuesta["DS"][0]
        crudas, dichos = ds["PH"][0]["DM0"], ds.get("ValueDicts", {})
        columnas, salida = crudas[0]["S"], []
        for r in crudas:
            salida.append(_fila(r, columnas, salida[-1] if salida else [], dichos))
    except (KeyError, IndexError, TypeError, StopIteration) as exc:
        raise FuenteCaida("su panel cambió de forma", repr(exc)[:200]) from exc
    if "RT" in ds:
        raise FuenteCaida("su panel no mandó todas las filas")
    return salida


def _de_ms(v) -> datetime:
    """Los milisegundos del panel son la hora de Lima escrita como si fuera UTC."""
    return datetime.fromtimestamp(numero(v, "fecha") / 1000, LIMA) - LIMA.utcoffset(None)


def elige_dia(dias: list[list]) -> list:
    """El último día que ya declaró lo usual."""
    dias = sorted((d for d in dias if d[1] and d[2]), key=lambda d: d[0])
    for n in range(len(dias) - 1, 0, -1):
        if dias[n][1] >= DECLARADOS * median(d[1] for d in dias[:n]):
            return dias[n]
    raise FuenteCaida("su panel no trae ningún día completo")


# --- El diálogo ----------------------------------------------------------------------------------------------------------

def _pregunta(fetcher, pide: tuple[list, list], modelo: int) -> dict:
    r = enviar(fetcher, API + "querydata?synchronous=true", json=consulta(*pide, modelo), headers={"X-PowerBI-ResourceKey": RECURSO})
    if r.status_code != 200:
        raise FuenteCaida(f"no respondió (HTTP {r.status_code})")
    try:
        return _json(r.content, CLAVE)["results"][0]["result"]["data"]["dsr"]
    except (KeyError, IndexError, TypeError) as exc:
        raise FuenteCaida("su panel cambió de forma", repr(exc)[:200]) from exc


def _modelo_de_hoy(fetcher) -> int:
    """El número del modelo que usa hoy el informe. De esa respuesta no se guarda nada más."""
    url = f"{API}{RECURSO}/modelsAndExploration?preferReadOnlySession=true"
    r = fetcher.client.get(url, headers={"X-PowerBI-ResourceKey": RECURSO}, timeout=60)
    try:
        return int(r.json()["models"][0]["id"])
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise FuenteCaida("su panel ya no está o cambió de dirección", f"HTTP {r.status_code}") from exc


def _primera(fetcher, pide: tuple[list, list]) -> tuple[int, dict]:
    try:
        cruda = _pregunta(fetcher, pide, MODELO)
        filas(cruda)
        return MODELO, cruda
    except FuenteCaida:
        nuevo = _modelo_de_hoy(fetcher)
        if nuevo == MODELO:
            raise
        return nuevo, _pregunta(fetcher, pide, nuevo)


def _si_responde(fetcher, pide: tuple[list, list], modelo: int) -> Optional[dict]:
    """Un dato que solo acompaña: si no llega falta él, y no las camas del país."""
    try:
        return _pregunta(fetcher, pide, modelo)
    except (FuenteCaida, httpx.HTTPError):
        return None


def dialogo(fetcher, _url: str) -> bytes:
    desde = (datetime.now(LIMA) - timedelta(days=DIAS)).date().isoformat()
    modelo, dias = _primera(fetcher, por_dia(desde))
    dia = f"{_de_ms(elige_dia(filas(dias))[0]):%Y-%m-%d}"
    otras = {"hospitales": por_hospital, "pais": regulares_pais, "departamentos": regulares_dep}
    leidas = {k: _pregunta(fetcher, f(dia), modelo) for k, f in otras.items()}
    return json.dumps({"dias": dias, **leidas, "diris": _si_responde(fetcher, regulares_diris(dia), modelo)}, ensure_ascii=False).encode()


DIALOGOS = {CLAVE: dialogo}


# --- Los indicadores -----------------------------------------------------------------------------------------------------

def _n(v) -> int:
    n = numero(v or 0, "camas")
    if n < 0 or n != int(n):
        raise FuenteCaida("una cantidad de camas no es válida")
    return int(n)


def _nombre(crudo: str) -> str:
    """«HOSPITAL DE APOYO CASMA» → «Hospital de Apoyo Casma»."""
    chicas = {"de", "del", "la", "las", "los", "el", "y", "e"}
    palabras = re.sub(r"\s+", " ", str(crudo).replace('"', "")).strip().lower().split(" ")
    return " ".join(p if n and p in chicas else p.upper() if ROMANO.fullmatch(p) else p[:1].upper() + p[1:] for n, p in enumerate(palabras))


def _personas(id_: str, nombre: str, n: int, donde: dict, hasta: datetime) -> dict:
    if 0 < n < POCAS:
        return hueco(id_, "salud", nombre, "camas", CAMAS, donde, SIN_NUMERO)
    return indicador(id_, "salud", nombre, "camas", CAMAS, donde, n, hasta)


def _camas(id_: str, nombre: str, n: int, total: Optional[int], donde: dict, hasta: datetime) -> dict:
    return indicador(id_, "salud", nombre, "camas", CAMAS, donde, n, hasta, denominador=total)


def _hospital(f: list, hasta: datetime) -> Optional[dict]:
    dep = codigo_dep(f[0])
    distrito = codigo_distrito(dep, str(f[1]), str(f[2]))
    if _n(f[5]) < POCAS:
        return None
    codigo = CODIGO.match(str(f[4]))
    if not codigo:
        raise FuenteCaida("trae un hospital sin su código")
    lugar = ambito(distrito)["nombre"] if distrito else _nombre(f[2])
    donde = {"nivel": "punto", "codigo": codigo[0], "nombre": f"{_nombre(f[3])} ({lugar}, {ambito(dep)['nombre']})"}
    return indicador(f"camas-dengue-hospital:{distrito or dep}:{codigo[0]}", "salud", "Camas ocupadas por dengue en el hospital", "camas",
                     CAMAS, donde, _n(f[5]), hasta)


def _por_dep(hospitales: list[list]) -> dict[str, list[int]]:
    """Sin los departamentos donde nadie declaró: sus hospitales vienen en la lista, pero vacíos. No es cero."""
    suma: dict[str, list[int]] = {}
    for f in (h for h in hospitales if h[5] is not None):
        de = suma.setdefault(codigo_dep(f[0]), [0, 0, 0])
        for n, v in enumerate(f[5:8]):
            de[n] += _n(v)
    return suma


def _de_dengue(donde: dict, codigo: str, ocupadas: int, uviclin: int, uviclin_ocupadas: int, hasta: datetime) -> list[dict]:
    salen = [_personas(f"camas-dengue-ocupadas:{codigo}", OCUPADAS, ocupadas, donde, hasta)]
    if uviclin:
        salen += [_camas(f"camas-uviclin:{codigo}", "Camas de las unidades solo para dengue (UVICLIN)", uviclin, None, donde, hasta),
                  _camas(f"camas-uviclin-libres:{codigo}", "Camas libres en las unidades solo para dengue (UVICLIN)",
                         max(0, uviclin - uviclin_ocupadas), uviclin, donde, hasta)]
    return salen


def _ocupacion(id_: str, ocupadas: int, total: int, donde: dict, hasta: datetime) -> dict:
    """Ocupadas entre todas las que declararon. Se dividen las sumas: promediar los porcentajes de cada hospital pesaría igual a uno chico."""
    return indicador(id_, "salud", "Camas de hospital ocupadas", "%", CAMAS, donde, round(100 * ocupadas / total, 1), hasta, denominador=total)


def _regular(donde: dict, codigo: str, f: list, hasta: datetime) -> list[dict]:
    total, ocupadas, libres, uci, uci_libres = (_n(v) for v in f)
    if ocupadas + libres != total or uci_libres > uci:
        raise FuenteCaida("sus camas libres y ocupadas no suman el total")
    salen = [_camas(f"camas-disponibles:{codigo}", DISPONIBLES, libres, total, donde, hasta),
             _ocupacion(f"camas-ocupacion:{codigo}", ocupadas, total, donde, hasta)] if total else []
    return salen + ([_camas(f"camas-uci-disponibles:{codigo}", "Camas de UCI disponibles", uci_libres, uci, donde, hasta)] if uci else [])


def _pais(dia: list, regular: list, hasta: datetime) -> list[dict]:
    ocupadas, uci, uviclin, uviclin_ocupadas = (_n(v) for v in dia[3:])
    return [*_de_dengue(dict(PERU), "PE", ocupadas, uviclin, uviclin_ocupadas, hasta),
            _personas("camas-dengue-uci:PE", "Camas de UCI ocupadas por dengue", uci, dict(PERU), hasta),
            *_regular(dict(PERU), "PE", regular, hasta)]


def _calla(codigo: str, dados: set[str]) -> list[dict]:
    """Las filas que ``dados`` no trae. Si falta una sola, el motivo dice que la otra sí se declaró."""
    faltan = [(id_, nombre) for id_, nombre in (("camas-dengue-ocupadas", OCUPADAS), ("camas-disponibles", DISPONIBLES))
              if f"{id_}:{codigo}" not in dados]
    return [hueco(f"{id_}:{codigo}", "salud", nombre, "camas", CAMAS, ambito(codigo), FALTAN[id_] if len(faltan) == 1 else NADIE)
            for id_, nombre in faltan]


def _departamentos(hospitales: list[list], regulares: list[list], hasta: datetime) -> list[dict]:
    deps, otras = _por_dep(hospitales), {codigo_dep(f[0]): f[1:] for f in regulares if f[0]}
    salen = []
    for c in departamentos():
        suyos = _de_dengue(ambito(c), c, *deps[c], hasta) if c in deps else []
        suyos += _regular(ambito(c), c, otras[c], hasta) if c in otras else []
        salen += suyos + _calla(c, {i["id"] for i in suyos})
    return salen


def _diris(filas_: list[list], hasta: datetime) -> list[dict]:
    """Las cinco de Lima: «LIMA SUR» → «Lima Sur». Las demás direcciones son casi siempre su departamento."""
    salen = []
    ancho = 1 + len(_regulares())
    for fila in filas_:
        if len(fila) != ancho:
            raise FuenteCaida("su panel cambió de forma")
        nombre, total, ocupadas, libres, *_ = fila
        if not str(nombre).startswith("LIMA") or not _n(total):
            continue
        if _n(ocupadas) + _n(libres) != _n(total):
            raise FuenteCaida("sus camas libres y ocupadas no suman el total")
        clave = str(nombre).lower().replace(" ", "-")
        donde = {"nivel": "punto", "codigo": f"diris-{clave}", "nombre": "Lima (región)" if clave == "lima" else str(nombre).title()}
        salen.append(_ocupacion(f"camas-ocupacion-diris:{clave}", _n(ocupadas), _n(total), donde, hasta))
    return salen


def _diris_o_nada(cruda: Optional[dict], hasta: datetime) -> list[dict]:
    """Si una dirección no suma o la respuesta cambió de forma, no sale ninguna; el país y los departamentos siguen."""
    try:
        return _diris(filas(cruda), hasta) if cruda else []
    except FuenteCaida:
        return []


def _comprueba(dia: list, hospitales: list[list]) -> None:
    ocupadas, _, uviclin, uviclin_ocupadas = (_n(v) for v in dia[3:])
    if [sum(_n(f[n]) for f in hospitales) for n in (5, 6, 7)] != [ocupadas, uviclin, uviclin_ocupadas]:
        raise FuenteCaida("sus hospitales no suman el total del país")


def lee(ctx: Contexto) -> Lectura:
    crudo = _json(ctx.pedir(CLAVE, API), CLAVE)
    dias, hospitales, pais, regulares = (filas(crudo.get(k) or {}) for k in ("dias", "hospitales", "pais", "departamentos"))
    dia = elige_dia(dias)
    _comprueba(dia, hospitales)
    hasta = no_futura(_de_ms(dia[2]), ctx.ahora)
    con_dengue = [h for h in (_hospital(f, hasta) for f in hospitales) if h]
    return Lectura([*_pais(dia, pais[0], hasta), *_departamentos(hospitales, regulares, hasta), *_diris_o_nada(crudo.get("diris"), hasta), *con_dengue], hasta,
                   detalle=f"{_n(dia[1])} establecimientos del MINSA y de los gobiernos regionales; sin EsSalud ni privados")


LECTORES = [(CAMAS, lee)]
