"""Lo básico por departamento, cada lunes y sin que nadie lo toque: aprende con lo publicado, pronostica, sella y deja la parte de la pantalla.

    python -m enso.cadenas.pronostico_canasta_sello CARPETA RAMA 2027-01-04

Deja ``RAMA/sellos-canasta/<lunes>.json``, que no se vuelve a escribir, y ``RAMA/partes/canasta.json``. Termina como el otro sello (``pronostico_sello.py``): 0 si selló,
3 si ese lunes ya estaba, 4 si se negó, y dice por qué. Va aparte de él a propósito: si este falla, los precios y los puestos salen igual.

Solo es publicable lo que firmó la validación en ``pronostico_canasta_firma.json``: con qué regla va cada departamento y hasta cuándo. Sin firma sale con su motivo.
"""

from __future__ import annotations

import json
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple, Optional

import numpy as np

from enso.boletin import DEP_NAMES

from . import pronostico_banco as banco
from . import pronostico_canasta as canasta
from . import pronostico_canasta_quieto as quieto
from . import pronostico_canasta_ya as ya
from .pronostico_notas import CON_NOTA
from .pronostico_panel import SEMANA, DatosNoSirven, Tabla, Uso, Vista
from .pronostico_sello import SE_NIEGA, SELLADO, TARDE, YA_SELLADO, _de_datos, _firme, _guarda, a_tiempo, cifra, codigo, el_que_esta, sin_empezar

FIRMA = Path(__file__).with_name("pronostico_canasta_firma.json")
SELLOS = "sellos-canasta"
SIN_FIRMA, VENCIDA = "todavía no lo revisa quien valida", "la firma de quien valida venció"
#: La regla que iría sin modelo: se sella siempre, para saber cada semana si el modelo le sigue ganando.
SIMPLE = f"ultimo{banco.PROPIO}"
#: Lo que se sella y no sale en la pantalla, para elegir después con semanas que nadie conocía: de qué regla sale y cuántos puntos mide por lo menos su rango de 80 %. En semanas
#: tranquilas el de siempre contuvo 67 de cada 100. La pidió la validación el 1 de enero de 2027, y la mira el 25.
CANDIDATAS = {"arboles+propio+piso4": (f"arboles{banco.PROPIO}", 4.0)}
#: Cuántos días de atraso puede traer el último precio de un departamento, contados hasta el lunes.
FRESCO = 2 * SEMANA


class Firma(NamedTuple):
    """Lo que dijo la validación: la regla que aprobó y hasta cuándo, los departamentos que llevan otra y los que no llevan ninguna, con su motivo. Y cómo le fue en su examen, que va
    con cada cifra a la pantalla: la revisión de la página lo mira otra vez (K17)."""

    regla: str
    otra: dict[str, str]
    sin: dict[str, str]
    quien: Optional[str]
    vence: Optional[date]
    origenes: int
    contuvo: dict[str, float]
    ventaja: dict
    ancho: float

    def motivo(self, departamento: str, lunes: date) -> str:
        """Por qué no se publica, o vacío."""
        if not self.quien or not self.vence:
            return SIN_FIRMA
        return VENCIDA if lunes >= self.vence else self.sin.get(departamento, "")

    def calla(self, cambio: dict[str, float]) -> str:
        """Las cifras que no firmó, aunque la regla esté firmada. Se miran como salen en la página, en enteros."""
        if (mide := cambio["p90"] - cambio["p10"]) > self.ancho:
            return f"su rango mide {mide:.1f} puntos, y de más de {self.ancho:g} casi no hubo casos con que probarlo"
        return "todo su rango es de baja, y las veces que pasó contuvo 54 de cada 100" if entero(cambio["p95"]) <= 0 else ""

    def de(self, departamento: str) -> str:
        return self.otra.get(departamento, self.regla)

    def acierto(self, departamento: str) -> dict:
        """``cobertura80`` es la de ese departamento; lo que gana, de todos juntos, y solo de la regla que se examinó."""
        gana = {"mejora": self.ventaja["valor"], "li95": self.ventaja["desde"], "contra": self.ventaja["contra"]} if self.de(departamento) == self.regla != SIMPLE else {}
        return {"origenes": self.origenes, "cobertura80": self.contuvo.get(departamento), "anchoMayor": self.ancho, **gana}


def entero(v: float) -> int:
    """Como ``Math.round``, que es como sale en la página: la mitad, hacia arriba."""
    return math.floor(v + 0.5)


def firma_de(ruta: Path) -> Firma:
    """La que se renueva sola trae las de todas las preguntas, y esta va en ``canasta``. Si el archivo está y no se puede leer se niega: la del código podría publicar lo ya retirado."""
    try:
        f = json.loads(ruta.read_text(encoding="utf-8"))
        f = f.get("canasta", f)
        return Firma(f["modelo"], f.get("otra", {}), f.get("sinFirma", {}), f.get("firma"), date.fromisoformat(f["vence"]) if f.get("vence") else None,
                     f["origenes"], f["rangos"]["cada"], f["ventaja"], f["anchoMayor"])
    except (ValueError, LookupError, TypeError, AttributeError) as exc:
        raise DatosNoSirven(f"{ruta.name} no se puede leer. {type(exc).__name__}: {exc}") from exc


def la_que_rige(rama: Path) -> Path:
    """``firma.json`` de la rama, si ya trae la de esta pregunta; si no, la primera, que viene con el código y vence sola."""
    viva = rama / "firma.json"
    return viva if viva.exists() and '"canasta"' in viva.read_text(encoding="utf-8") else FIRMA


# --- Lo que responde -------------------------------------------------------------------------------------------------------

def _ultimo_dia(vista: Vista, departamento: str) -> Optional[date]:
    """El del precio más reciente de sus alimentos básicos."""
    suyas = [c for c in vista.claves if c[0].startswith(canasta.PUESTO) and c[1][:2] == departamento and c[0].split(".")[1] in canasta.pesos()[departamento]]
    return max((vista.ultimo_dia(*c) for c in suyas), default=None)


def faltan(vista: Vista) -> dict[str, str]:
    """departamento → por qué hoy no se puede decir nada de él. Si faltan todos, el motivo es de la fuente y no de ellos."""
    mirada, salen = canasta.mira(vista), {}
    for k, d in enumerate(sorted(canasta.pesos())):
        dia = _ultimo_dia(vista, d)
        if dia is None or (vista.origen - dia).days > FRESCO:
            salen[d] = f"su último precio es del {dia}"
        elif not np.isfinite(mirada.x[k, -1, canasta.RASGOS.index("impulso")]):
            salen[d] = "menos de cuatro de cada cinco alimentos básicos tuvieron precio en el último mes"
        elif falta := quieto.motivo(vista, d) or ya.lo_que_falta(vista, d):
            salen[d] = falta
    if len(salen) == len(canasta.pesos()):
        raise DatosNoSirven(f"ningún departamento tiene precios de ahora. De {min(salen)}: {salen[min(salen)]}")
    return salen


def con_piso(q: np.ndarray, niveles: list[float], piso: float) -> np.ndarray:
    """Un rango de 80 % más angosto que ``piso`` se abre hasta ahí, parejo desde el medio. Los demás no cambian."""
    bajo, medio, alto = (q[niveles.index(n)] for n in (0.1, 0.5, 0.9))
    return medio + (q - medio) * max(1.0, piso / max(alto - bajo, 1e-9))


def _respuesta(c: banco.Corrida, regla: str, k: int) -> dict:
    """Cuánto cambiaría, en %, en cada cuantil."""
    de, piso = CANDIDATAS.get(regla, (regla, 0.0))
    q = con_piso(c.cuantiles[c.modelos.index(de), -1, k, 0], list(c.pregunta.niveles), piso)
    return {"regla": regla, "cambio": {f"p{round(100 * n):02d}": cifra(q[list(c.pregunta.niveles).index(n)] - 100) for n in CON_NOTA}}


def _corre(t: Tabla, lunes: date, reglas: list[str], procesos: int) -> tuple[banco.Corrida, list[str]]:
    """Todos los lunes hasta hoy: los de antes dan su ancho al rango. Si hoy calla una de las firmadas, no hay respuesta: la de otra con su nombre no es la suya. Si calla una
    candidata, no se sella esa. (La corrida, las que respondieron.)"""
    todas = [*dict.fromkeys([*reglas, *(de for de, _ in CANDIDATAS.values())])]
    c = canasta.corre(t, banco.origenes(hasta=lunes), procesos, [r.removesuffix(banco.PROPIO) for r in todas])
    mudas = {f.modelo: f.motivo for f in c.fallas if f.origen == lunes}
    if callan := [r for r in reglas if r in mudas]:
        raise DatosNoSirven(f"{callan[0]}: {mudas[callan[0]]}")
    return c, [*reglas, *(n for n, (de, _) in CANDIDATAS.items() if de not in mudas)]


def responde(t: Tabla, lunes: date, firma: Firma, procesos: int = 4) -> tuple[list[dict], dict[str, str]]:
    """Por departamento, lo que dice cada regla: la suya, que es la que va a la pantalla, y las demás que se firmaron y las candidatas, que solo se sellan."""
    calla = faltan(t.vista(lunes))
    reglas = [*dict.fromkeys([firma.regla, *firma.otra.values(), SIMPLE])]
    c, reglas = _corre(t, lunes, reglas, procesos)
    salen = [{"departamento": d, "va": firma.de(d), "respuestas": [_respuesta(c, r, k) for r in reglas]} for k, (_, d) in enumerate(c.pregunta.objetivos) if d not in calla]
    return salen, calla


def a_la_pantalla(departamento: str, cambio: Optional[dict], calla: str, firma: Firma, lunes: date) -> dict:
    """Un renglón de ``basicos`` (``contrato.md``, K17): las cuatro semanas desde el lunes, contra las cuatro anteriores. Vale hasta el martes que sigue: a más tardar ese día hay otro."""
    cambio = cambio and {k: round(v, 1) for k, v in cambio.items()}
    motivo = calla or firma.motivo(departamento, lunes) or firma.calla(cambio)
    return {"departamento": departamento, "nombre": DEP_NAMES[departamento], "modelo": firma.de(departamento), "clase": "simple" if firma.de(departamento).split("+")[0] in canasta.SIMPLES else "modelo",
            "desde": lunes.isoformat(), "hasta": (lunes + timedelta(weeks=canasta.MES, days=-1)).isoformat(), "vale": (lunes + timedelta(days=SEMANA + TARDE)).isoformat(),
            "cambio": cambio, "acierto": firma.acierto(departamento), "publicable": not motivo, **({"motivo": motivo} if motivo else {"firma": firma.quien})}


def _basicos(respuestas: list[dict], calla: dict[str, str], firma: Firma, vista: Vista) -> list[dict]:
    """Los 19, también el que calla: con su motivo y sin cifra."""
    dice = {r["departamento"]: next(x["cambio"] for x in r["respuestas"] if x["regla"] == r["va"]) for r in respuestas}
    return [{**a_la_pantalla(d, dice.get(d), calla.get(d, ""), firma, vista.origen), **({} if d in calla else _lo_que_paso(vista, d))} for d in sorted({*dice, *calla})]


def _lo_que_paso(vista: Vista, departamento: str) -> dict:
    """Las cuatro semanas que terminan el domingo de antes del sello, que son también contra las que se compara el pronóstico."""
    cuanto, lunes = ya.ya_cambio(vista, departamento), vista.origen
    return {"yaCambio": {"desde": (lunes - timedelta(weeks=canasta.MES)).isoformat(), "hasta": (lunes - timedelta(days=1)).isoformat(), **cuanto}} if cuanto else {}


def sella(carpeta: Path, lunes: date, ahora: datetime, commit: str, firma: Firma, procesos: int = 4) -> dict:
    tarde, t = a_tiempo(lunes, ahora), canasta.tabla(carpeta, Uso.PUBLICAR)
    sin_empezar(lunes, t)
    respuestas, calla = responde(t, lunes, firma, procesos)
    pantalla = {"basicos": _basicos(respuestas, calla, firma, t.vista(lunes))}
    sello = {"lunes": lunes.isoformat(), "hecho": ahora.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "tarde": tarde, "commit": commit,
             "datos": {a: _de_datos(carpeta / a) for a in canasta.ARCHIVOS}, "respuestas": respuestas, "calla": calla, "pantalla": pantalla}
    return {**sello, "huella": _firme(sello)}


def deja(carpeta: Path, rama: Path, lunes: date, firma: Path, ahora: Optional[datetime] = None) -> bool:
    """Si ya estaba. Correrlo dos veces vuelve a escribir la pantalla con lo que dice el sello, y nada más. ``ahora`` es solo para ensayar otra fecha."""
    ruta, salida = rama / SELLOS / f"{lunes}.json", rama / "partes" / "canasta.json"
    estaba = ruta.exists()
    sello = el_que_esta(ruta) if estaba else sella(carpeta, lunes, ahora or datetime.now(timezone.utc), codigo(), firma_de(firma))
    if not estaba:
        _guarda(ruta, sello)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(sello["pantalla"], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for d, motivo in sello["calla"].items():
        print(f"::warning::lo básico de {d} no sale: {motivo}")
    print(f"{ruta.name} {'ya estaba sellado' if estaba else 'sellado'}, con {len(sello['respuestas'])} departamentos. Huella {sello['huella']}")
    return estaba


def en_la_rama(datos: Path, rama: Path, lunes: date, ahora: Optional[datetime] = None) -> None:
    """Lo que llama la ronda (``ronda.py``), después de renovar ``firma.json``. Si no se puede, ``DatosNoSirven`` con el motivo: lo de la semana anterior sigue valiendo."""
    deja(datos, rama, lunes, la_que_rige(rama), ahora)


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    try:
        carpeta, rama = Path(argv[0]), Path(argv[1])
        return YA_SELLADO if deja(carpeta, rama, date.fromisoformat(argv[2]), la_que_rige(rama)) else SELLADO
    except (DatosNoSirven, OSError) as exc:
        print(f"::error::No se selló lo básico por departamento. {exc}")
        return SE_NIEGA


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
