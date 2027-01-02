"""La parte del documento externo que se ve sin cuenta: agua, vías, combustible, medicinas, precios y protestas.

Se arma aquí y no en cada visita, porque leer el documento entero pasaba del tiempo que da Cloudflare. Una fuente nueva no
aparece hasta que alguien la agregue a esta lista y a la de ``functions/_lib/tablero-publico.js``: el tablero rechaza el
documento si trae otra, algo anotado a mano o un campo fuera del contrato.
"""

from __future__ import annotations

FUENTES = frozenset((
    "sunass-cortes", "sunass-detalle",
    "mtc-vias", "mtc-tramos", "mtc-notas",
    "minem-emergencias", "minem-emergencia",
    "contraloria-medicinas", "contraloria-faltantes",
    "midagri-mercado", "inei-precios",
    "minsa-camas-dengue", "essalud-camas", "clinicas-camas",
    "defensoria-conflictos", "defensoria-notas", "defensoria-protestas",
))
_FICHA = ("id", "institucion", "producto", "url", "licencia", "clase", "estado", "leidoEn", "datosHasta", "maxAtrasoHoras", "censo", "detalle")
_INDICADOR = ("id", "dimension", "nombre", "valor", "unidad", "denominador", "nivel", "ambito", "fuente", "datosHasta", "estado", "motivo",
              "anterior", "enlace")


#: Lo que ``tablero-externo/2`` no escribe cuando está vacío. La parte pública sigue llevándolo.
VACIOS = ("denominador", "nivel", "motivo", "anterior", "enlace")


def sin_escala(fila: dict) -> dict:
    """La fila sin el nombre de la escala de su nivel: se repetía en cada lugar (43 kB de 580) y ninguna pantalla lo lee. Su fuente ya lo dice."""
    nivel = fila.get("nivel")
    return {**fila, "nivel": {k: v for k, v in nivel.items() if k != "escala"}} if nivel else fila


def _solo(fila: dict, claves: tuple[str, ...]) -> dict:
    return {k: fila[k] for k in claves if k in fila}


def parte(doc: dict) -> dict:
    """Las fuentes de la lista que no llena una persona, sus indicadores, y solo los campos del contrato."""
    fuentes = [f for f in doc["fuentes"] if f["id"] in FUENTES and f["clase"] != "manual"]
    van = {f["id"] for f in fuentes}
    return {"schema": "tablero-publico/1", **{k: doc[k] for k in ("demo", "generadoEn", "corte")},
            "fuentes": [_solo(f, _FICHA) for f in fuentes],
            "indicadores": [_solo({**dict.fromkeys(VACIOS), **sin_escala(i)}, _INDICADOR) for i in doc["indicadores"] if i["fuente"] in van]}
