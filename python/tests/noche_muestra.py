"""Un Excel de últimos precios inventado, con la forma del de OSINERGMIN, y grifos inventados con su historia entera."""
from __future__ import annotations

import random
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

COLUMNAS = ("NRO_REGISTRO", "RUC", "RAZON", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "DIRECCION", "FCHA_REGISTRO", "COD_PRODUCTO", "PRODUCTO",
            "PRECIO_VENTA", "UNIDAD", "CODIGO_OSINERG", "ACTIVIDAD", "ULT_PRECIO_DIF_CERO")
#: Lo que nunca puede salir: ninguno es de verdad.
RUC, RAZON, DIRECCION, GRIFO = "20999999991", "GRIFO INVENTADO SAC", "AV. DE EJEMPLO 123", "77000"
PROVINCIAS = {"1501": ("LIMA", "LIMA", 700), "0701": ("PROV. CONST. DEL CALLAO", "PROV. CONST. DEL CALLAO", 200), "0401": ("AREQUIPA", "AREQUIPA", 60),
              "2301": ("TACNA", "TACNA", 30), "1301": ("LA LIBERTAD", "TRUJILLO", 100), "2402": ("TUMBES", "CONTRALMIRANTE VILLAR", 5)}
TOTAL = sum(n for _, _, n in PROVINCIAS.values())


def serial(cuando: datetime) -> str:
    return repr((cuando - datetime(1899, 12, 30)) / timedelta(days=1))


def fila(n: int, lugar: str, cuando: datetime, producto: str = "GLP - G", **cambia) -> dict:
    depto, prov, _ = PROVINCIAS[lugar]
    return {"NRO_REGISTRO": str(n), "RUC": RUC, "RAZON": RAZON, "DEPARTAMENTO": depto, "PROVINCIA": prov, "DISTRITO": "CENTRO", "DIRECCION": DIRECCION,
            "FCHA_REGISTRO": serial(cuando), "COD_PRODUCTO": "1", "PRODUCTO": producto, "PRECIO_VENTA": "8.79", "UNIDAD": "GALONES",
            "CODIGO_OSINERG": f"{GRIFO}{n}", "ACTIVIDAD": "GRIFO", "ULT_PRECIO_DIF_CERO": "SI"} | cambia


def filas(hasta: datetime, callados: dict[str, int] | None = None, dias: int = 3) -> list[dict]:
    """Todos registraron a la hora ``hasta``, menos los ``callados`` de cada provincia, que lo hicieron ``dias`` antes."""
    out, n = [], 0
    for lugar, (_, _, cuantos) in PROVINCIAS.items():
        for i in range(cuantos):
            n += 1
            out.append(fila(n, lugar, hasta - timedelta(days=dias) if i < (callados or {}).get(lugar, 0) else hasta))
    return out


def excel(ruta: Path, todas: list[dict], columnas: tuple[str, ...] = COLUMNAS) -> Path:
    def una(valores) -> str:
        return "<row>" + "".join(f'<c r="{chr(65 + i)}1" t="inlineStr"><is><t>{escape(str(v))}</t></is></c>' for i, v in enumerate(valores) if v is not None) + "</row>"

    cuerpo = una(columnas) + "".join(una(f.get(c) for c in columnas) for f in todas)
    with zipfile.ZipFile(ruta, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>{cuerpo}</sheetData></worksheet>')
    return ruta


def historia(semilla: int, desde: date, dias: int) -> dict[int, tuple[str, list[datetime]]]:
    """{grifo: (provincia, todos sus registros)}: unos registran a diario, otros a veces y unos pocos cerraron."""
    azar, out, n = random.Random(semilla), {}, 0
    for lugar, (_, _, cuantos) in PROVINCIAS.items():
        for _ in range(cuantos):
            n += 1
            ritmo, cierra = azar.choice((0.95, 0.8, 0.3)), azar.choice((dias, dias, dias, dias, azar.randrange(1, dias)))
            out[n] = (lugar, [datetime.combine(desde, datetime.min.time()) + timedelta(days=d, seconds=azar.randrange(5 * 3600, 86400))
                              for d in range(cierra) if d == 0 or azar.random() < ritmo])
    return out


def foto(registros: dict[int, tuple[str, list[datetime]]], cuando: datetime) -> list[dict]:
    """El Excel tal como se vería a esa hora: de cada grifo, solo el último registro."""
    return [fila(n, lugar, max(r for r in suyos if r <= cuando)) for n, (lugar, suyos) in registros.items() if any(r <= cuando for r in suyos)]
