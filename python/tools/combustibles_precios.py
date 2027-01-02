"""Lee el Excel de últimos precios de OSINERGMIN y escribe ``precios.json``.

No baja el archivo: eso es ``scripts/combustibles-precios.sh``. Si OSINERGMIN responde 403, ese script se detiene.
De la hoja solo salen departamento, provincia, fecha, producto, precio, código del grifo y si es el último precio.
RUC, razón social y dirección no se leen.

    cd python && python -m tools.combustibles_precios Ultimos-Precios-Registrados-EVPC.xlsx -o precios.json
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET

from enso.tablero import combustibles_precios as arma

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PEDIDAS = ("DEPARTAMENTO", "PROVINCIA", "FCHA_REGISTRO", "PRODUCTO", "PRECIO_VENTA", "CODIGO_OSINERG", "ULT_PRECIO_DIF_CERO")
RAIZ = Path(__file__).resolve().parents[2]
UBIGEO = RAIZ / "python" / "enso" / "data" / "ubigeo.json"


def _valor(celda: ET.Element, textos: list[str]) -> str | None:
    if celda.get("t") == "inlineStr":
        return "".join(t.text or "" for t in celda.iter(f"{NS}t")) or None
    v = celda.find(f"{NS}v")
    if v is None or v.text is None:
        return None
    if celda.get("t") == "s":
        return textos[int(v.text)]
    return v.text


def _textos(paquete: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in paquete.namelist():
        return []
    raiz = ET.fromstring(paquete.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(f"{NS}t")) for si in raiz.findall(f"{NS}si")]


def _filas(xml: bytes, textos: list[str]) -> list[dict[str, str]]:
    salen = []
    for fila in ET.fromstring(xml).iter(f"{NS}row"):
        celdas = {}
        for celda in fila.findall(f"{NS}c"):
            letra = "".join(ch for ch in celda.get("r", "") if ch.isalpha())
            valor = _valor(celda, textos)
            if letra and valor is not None:
                celdas[letra] = valor
        if celdas:
            salen.append(celdas)
    return salen


def _tabla(celdas: list[dict[str, str]]) -> list[dict[str, str]]:
    if not celdas:
        raise arma.LecturaCaida("el Excel no trae filas")
    cabeza = {valor: letra for letra, valor in celdas[0].items()}
    faltan = [c for c in PEDIDAS if c not in cabeza]
    if faltan:
        raise arma.LecturaCaida("al Excel le falta una columna", ", ".join(faltan))
    salen = []
    for n, fila in enumerate(celdas[1:], start=2):
        toma = {campo: fila.get(cabeza[campo]) for campo in PEDIDAS}
        if any(v is None for v in toma.values()):
            raise arma.LecturaCaida("una fila del Excel está incompleta", f"fila {n}")
        salen.append(toma)
    return salen


def _fila(cruda: dict[str, str]) -> arma.Fila:
    try:
        return arma.Fila(cruda["DEPARTAMENTO"], cruda["PROVINCIA"], arma.instante(cruda["FCHA_REGISTRO"]), cruda["PRODUCTO"],
                         Decimal(cruda["PRECIO_VENTA"]), str(cruda["CODIGO_OSINERG"]), cruda["ULT_PRECIO_DIF_CERO"].strip().upper())
    except (ArithmeticError, ValueError) as exc:
        raise arma.LecturaCaida("un precio o una fecha no se puede leer") from exc


def celdas(ruta: Path) -> list[dict[str, str]]:
    """Las filas de la primera hoja, con la letra de cada columna. También las lee ``tools/combustibles_noche.py``."""
    with zipfile.ZipFile(ruta) as paquete:
        return _filas(paquete.read("xl/worksheets/sheet1.xml"), _textos(paquete))


def lee_hoja(ruta: Path) -> list[arma.Fila]:
    return [_fila(c) for c in _tabla(celdas(ruta))]


def _escribe(doc: dict, info: arma.Informe, sale: Path | None) -> None:
    texto = json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"
    if sale is None:
        sys.stdout.write(texto)
    else:
        sale.write_text(texto, encoding="utf-8")
    diesel = doc["pais"]["diesel"]
    print(f"registros hasta {doc['registrosHasta']}, {len(doc['provincias'])} provincias, diésel {diesel[0]} en {diesel[1]} grifos; "
          f"NO {info.no_ultimo}, fuera de la ventana {info.fuera}, no creíbles {info.incredibles}, fuera de la lista {info.otros}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    pieza = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    pieza.add_argument("excel", type=Path)
    pieza.add_argument("-o", "--sale", type=Path)
    args = pieza.parse_args(argv)
    try:
        filas = lee_hoja(args.excel)
        doc, info = arma.documento(filas, datetime.now(timezone.utc), arma.indice_ubigeo(UBIGEO.read_text(encoding="utf-8")))
    except arma.LecturaCaida as exc:
        print(exc, file=sys.stderr)
        return 1
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError) as exc:
        print(f"no se pudo leer el Excel: {type(exc).__name__}", file=sys.stderr)
        return 1
    _escribe(doc, info, args.sale)
    return 0


if __name__ == "__main__":
    sys.exit(main())
