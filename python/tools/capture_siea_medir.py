"""Sonda de una sola vez: baja del SIEA lo que hace falta para rehacer «precios.json». Nunca va a main."""
import gzip, json, pathlib, time
from datetime import date

import httpx

from enso.tablero import alimentos_siea as S

SALE = pathlib.Path("salida-siea"); SALE.mkdir(exist_ok=True)
RANGOS = {S.CIUDADES: [(date(2025, 11, 1), date(2026, 1, 1)), (date(2026, 10, 1), date(2026, 12, 31))],
          S.INGRESO_LIMA: [(date(2025, 12, 1), date(2026, 1, 1)), (date(2026, 11, 1), date(2026, 12, 31))],
          S.PRECIOS_LIMA: [(date(2026, 11, 1), date(2026, 12, 31))]}
with httpx.Client(timeout=90, headers={"X-PowerBI-ResourceKey": S.RECURSO}) as c:
    for tabla, rangos in RANGOS.items():
        junto = []
        for desde, hasta in rangos:
            for a, b in S.tramos(desde, hasta):
                for vez in range(3):
                    r = c.post(S.API + "querydata?synchronous=true", json=S.consulta(tabla, a, b))
                    if r.status_code == 200: break
                    time.sleep(5)
                r.raise_for_status()
                f = S._filas(r.json())
                print(tabla, a, b, len(f), flush=True)
                junto += [[str(x[0]), *x[1:]] for x in f]
                time.sleep(1)
        with gzip.open(SALE / f"{tabla}.json.gz", "wt") as h: json.dump(junto, h, ensure_ascii=False)
