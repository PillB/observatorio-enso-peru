"""Las dos frases firmadas sobre la comida de la ciudad que queda detrás de un cierre por protesta: el de pocos días y el de semanas. Deja ``partes/bloqueos.json``.

Van siempre juntas. «Con pocos días no se ve» sola haría creer que los cierres no importan; «en tres de diez ciudades subió más de 30 %» sola, que todos encarecen. La página rechaza una sin la
otra (K19). Por qué y con qué pruebas: ``docs/tablero/cadenas/efectos-resultados.md``, «E5, en las ciudades».

Uso, desde ``python/``: ``python -m enso.cadenas.efectos_bloqueos DATOS CORTE-Y-CIUDAD.json SALIDA.json``. El segundo lo deja ``efectos_ciudad``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Mapping, Sequence

from .efectos import Rango
from .efectos_ciudad import BLOQUEO, CIUDADES, EnElCaso, caso_del_sur, junta
from .efectos_enlaces import PRIMERA, ULTIMA
from .origenes import nombres

#: Las firmó Validación palabra por palabra. Si al volver a medir cambia cuántas pasan de 30 % o entre qué cifras quedan las demás, la frase ya no vale: la página la rechaza hasta que se firme otra.
FIRMA = "Validación, 1 de enero de 2027"
DIAS = "Cuando una protesta cierra la vía por pocos días, no se ve que suba la comida fresca en la ciudad que queda detrás."
SEMANAS = ("De octubre de 2022 a enero de 2023, con el sur bloqueado por semanas, la comida fresca subió más de 30 % por encima de lo que subió en el norte y el centro en tres de diez ciudades: "
           "Puerto Maldonado, Puno y Abancay. En las otras siete, entre ellas Cusco y Arequipa, la diferencia fue de −6 a +8 %. Juliaca dejó de informar.")
FUENTES = [{"institucion": "MIDAGRI, tablero de abastecimiento y precios (SIEA)", "url": "https://siea.midagri.gob.pe/"},
           {"institucion": "MTC, Provías Nacional, registro de emergencias viales", "url": "https://www.gob.pe/pvn"}]


def _mes(dia) -> str:
    return dia.isoformat()[:7]


def arma(hallado: Mapping, caso: Mapping[str, EnElCaso], callaron: Sequence[str]) -> dict:
    """``hallado``: lo que midió ``efectos_ciudad`` de los cierres cortos. ``caso`` y ``callaron``: las ciudades del bloqueo del sur que informaron y las que no."""
    cifra = Rango(*(round(v, 1) + 0.0 for v in hallado["cifra"]))
    ciudad = {c: x["capital"] for c, x in nombres().items() if c in CIUDADES}
    salen = sorted(({"nombre": ciudad[c], "valor": round(x.sube)} for c, x in caso.items()), key=lambda x: (-x["valor"], x["nombre"]))
    return {"bloqueos": [{
        "id": "protesta", "firma": FIRMA, "fuentes": FUENTES,
        "dias": {"frase": DIAS, "evidencia": "no-se-ve", "valor": cifra.valor, "rango": [cifra.li95, cifra.ls95], "episodios": hallado["episodios"], "ciudades": len(CIUDADES),
                 "desde": _mes(PRIMERA), "hasta": _mes(ULTIMA)},
        "semanas": {"frase": SEMANAS, "evidencia": "cuenta", "bloqueadas": len(caso) + len(callaron), "ciudades": salen, "sinInformar": sorted(ciudad[c] for c in callaron),
                    "desde": "2022-10", "hasta": _mes(BLOQUEO[1])}}]}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    t = junta(Path(argv[0]))
    doc = arma(json.loads(Path(argv[1]).read_text(encoding="utf-8")), *caso_del_sur(t.ciudades, t.suyas()[0].corte, t.primera))
    Path(argv[2]).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
