"""Las dos frases firmadas sobre la comida de la ciudad que queda detrás de un cierre por protesta: el de pocos días y el de semanas. Deja ``partes/bloqueos.json``.

Van siempre juntas. «Con pocos días no se ve» sola haría creer que los cierres no importan; «en tres de diez ciudades subió más de 30 %» sola, que todos encarecen. La página rechaza una sin la
otra (K19). Por qué y con qué pruebas: ``docs/tablero/cadenas/efectos-resultados.md``, «E5, en las ciudades».

Uso, desde ``python/``: ``python -m enso.cadenas.efectos_bloqueos DATOS CORTE-Y-CIUDAD.json LO-PAGADO.json SALIDA.json``. El segundo lo deja ``efectos_ciudad``; el tercero, ``efectos_lo_pagado``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Mapping, Sequence

from .efectos import Rango
from .efectos_ciudad import BLOQUEO, CIUDADES, Bloqueadas, caso_del_sur, junta
from .efectos_enlaces import PRIMERA, ULTIMA
from .origenes import nombres
from .pronostico_panel import DatosNoSirven

#: Las firmó Validación palabra por palabra. Si al volver a medir cambia cuántas pasan de 30 % o entre qué cifras quedan las demás, la frase ya no vale: la página la rechaza hasta que se firme otra.
FIRMA = "Validación, 1 de enero de 2027"
DIAS = "Cuando una protesta cierra la vía por pocos días, no se ve que suba la comida fresca en la ciudad que queda detrás."
SEMANAS = ("De octubre de 2022 a enero de 2023, con el sur bloqueado por semanas, el precio oficial de la comida fresca subió más de 30 % por encima de lo que subió en el norte y el centro en tres de diez "
           "ciudades: Puerto Maldonado, Puno y Abancay. En Cusco ese precio casi no se actualizó, pero lo que pagaron las familias sí subió más que en el norte y el centro. En las otras seis, el precio oficial "
           "quedó de −5 a +9 %. Juliaca dejó de informar.")
FUENTES = [{"institucion": "MIDAGRI, tablero de abastecimiento y precios (SIEA)", "url": "https://siea.midagri.gob.pe/"},
           {"institucion": "MTC, Provías Nacional, registro de emergencias viales", "url": "https://www.gob.pe/pvn"},
           {"institucion": "INEI, Encuesta Nacional de Hogares (Enaho), 2022 y 2023", "url": "https://proyectos.inei.gob.pe/microdatos/"}]


def _mes(dia) -> str:
    return dia.isoformat()[:7]


def _lo_pagado_subio(ciudad: str, pagado: Mapping[str, Mapping]) -> None:
    """La frase dice que ahí las familias sí pagaron más. Cuánto más no se dice: la cuenta de aquí y la de Validación coinciden en que subió, no en cuánto."""
    if not pagado.get(ciudad, {}).get("li95", 0) > 0:
        raise DatosNoSirven(f"{ciudad}: su precio oficial se repite, y lo que pagaron las familias no muestra que subiera: la frase firmada ya no vale")


def arma(hallado: Mapping, caso: Bloqueadas, pagado: Mapping[str, Mapping]) -> dict:
    """``hallado``: lo que midió ``efectos_ciudad`` de los cierres cortos. ``caso``: las ciudades del bloqueo del sur. ``pagado``: lo que dicen las familias donde el precio oficial no sirve."""
    for c in caso.quietas:
        _lo_pagado_subio(c, pagado)
    cifra = Rango(*(round(v, 1) + 0.0 for v in hallado["cifra"]))
    ciudad = {c: x["capital"] for c, x in nombres().items() if c in CIUDADES}
    salen = sorted(({"nombre": ciudad[c], "valor": round(x.sube)} for c, x in caso.informan.items()), key=lambda x: (-x["valor"], x["nombre"]))
    quietas, callaron = (sorted(ciudad[c] for c in de) for de in (caso.quietas, caso.callaron))
    return {"bloqueos": [{
        "id": "protesta", "firma": FIRMA, "fuentes": FUENTES,
        "dias": {"frase": DIAS, "evidencia": "no-se-ve", "valor": cifra.valor, "rango": [cifra.li95, cifra.ls95], "episodios": hallado["episodios"], "ciudades": hallado["ciudades"],
                 "desde": _mes(PRIMERA), "hasta": _mes(ULTIMA)},
        "semanas": {"frase": SEMANAS, "evidencia": "cuenta", "bloqueadas": len(salen) + len(quietas) + len(callaron), "ciudades": salen, "precioQuieto": quietas, "sinInformar": callaron,
                    "desde": "2022-10", "hasta": _mes(BLOQUEO[1])}}]}


def main(argv: Sequence[str]) -> int:
    if len(argv) != 4:
        print(__doc__)
        return 2
    t = junta(Path(argv[0]))
    hallado, pagado = (json.loads(Path(a).read_text(encoding="utf-8")) for a in argv[1:3])
    doc = arma(hallado, caso_del_sur(t.ciudades, t.suyas()[0].corte, t.primera), pagado)
    Path(argv[3]).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
