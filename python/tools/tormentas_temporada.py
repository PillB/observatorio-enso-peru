"""Los árboles de hoy contra la mezcla con las redes, en los días de la temporada que siguen a los dos ajustes. Se calcula después: nada en vivo cambia.

    pip install -r requirements-tormentas-ajuste.txt
    python -m tools.tormentas_temporada contar  --cache C --hasta 2027-01-31   # baja y cuenta los días que falten: unos 300 MB y 5 minutos cada uno
    python -m tools.tormentas_temporada decidir --cache C                      # aplica la regla, una sola vez, cuando ya se puede

La regla está en ``docs/tormentas.md`` («Los dos modelos en la temporada») y se escribió el 29 de diciembre de 2026, antes de mirar ningún día.
``decidir`` no dice cómo va cada modelo mientras falten días: mirar antes y seguir hasta que salga bien no es una prueba.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np

from enso.nombre import UA
from enso.tablero.pro_red import FuenteError
from enso.tormentas import modelo, rasgos, recalibra
from tools import tormentas_ajuste as ajuste, tormentas_red

#: Seis días después del último que vio un ajuste. Se cuentan todos los días, sin elegir.
DESDE, TOPE = date(2026, 12, 30), date(2027, 4, 30)
DIAS_COSTA = 55  # con lluvia fuerte que empieza en la costa
MARCA, PIERDE, GANA, PEOR_COSTA, CORTA = 0.2, -5.0, 2.0, -0.5, 5.0
MEDIO = (0.4, 0.6)
#: Lo que se le suma a la mezcla, en logitos: con eso marca desde 20 % tanto como los árboles en los días por bloques. Se fijó antes de contar.
SUBE = 0.1
#: Un día cuyos archivos no aparecen queda fuera para los dos tras 15 días de intentos, en 3 fechas o más. Con más de 1 de cada 10 fuera no se adopta.
ESPERA, INTENTOS, FUERA_MAXIMO = timedelta(days=15), 3, 0.1
ZONAS = ("peru", "costa")
#: Los dos modelos que se comparan. Con otros pesos sería otra comparación.
CONGELADOS = {"modelo.npz": "110f374dfbb48b0e661cb2cbc3fe4be4446bd5425da4ca9bf4e39f7f7d5df1e4",
              "redes.npz": "f243fb57b15683c4db3efc75e0d4b36e76669daab17b938b1b2246a915b51e40"}


def comprueba_pesos(carpeta: Path = rasgos.DATOS) -> None:
    for nombre, espera in CONGELADOS.items():
        if (es := hashlib.sha256((carpeta / nombre).read_bytes()).hexdigest()) != espera:
            raise SystemExit(f"{nombre} no es el que se congeló el 29 de diciembre de 2026 ({es[:12]}, se esperaba {espera[:12]}): se usa el de la PR 406")


def sube(p: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(np.log(p / (1 - p)) + SUBE)))


# --- Un día ---------------------------------------------------------------------------------------------------------

def cuenta(c: ajuste.Casos, arboles: np.ndarray, mezcla: np.ndarray) -> dict:
    """Las sumas de un día en la ventana de 3 a 6 horas, en los mismos casos para los dos: donde uno no dijo nada, no cuenta ninguno."""
    los_dos = np.isfinite(arboles) & np.isfinite(mezcla)
    sale = {}
    for zona in ZONAS:
        regiones, donde = ajuste.GRUPOS[zona][0], ajuste.del_grupo(c, zona, ajuste.CON_TIEMPO) & los_dos
        x = {"casos": int(donde.sum())}
        for nombre, p in (("arboles", arboles), ("mezcla", mezcla)):
            empieza, visto = ajuste.comienzos(c, np.where(los_dos, p, np.nan), regiones, MARCA)
            marca, medio = donde & (p >= MARCA), donde & (p >= MEDIO[0]) & (p < MEDIO[1])
            x["empiezan"] = int(empieza.sum())
            x[nombre] = {"error": float(((p - c.y)[donde] ** 2).sum()), "vistas": int(visto.sum()), "marcas": int(marca.sum()),
                         "falsas": int((c.y[marca] == 0).sum()), "medio": int(medio.sum()), "dijo": float(p[medio].sum()), "ocurrio": int(c.y[medio].sum())}
        sale[zona] = x
    return sale


def cuenta_dia(dia: date, carpeta: Path, cliente: httpx.Client) -> dict:
    carpeta.mkdir(parents=True, exist_ok=True)
    ajuste.bajar_dia(dia, carpeta, cliente)
    ruta, tabla, m = carpeta / f"{dia}.npz", carpeta / f"{dia}.tabla.npy", modelo.cargar()
    np.save(tabla, ajuste.tabla(ruta, 1.0))
    c = ajuste.Casos(1.0, carpeta)
    dicho = tormentas_red.logitos_del_dia(ruta, m.redes)
    arboles = ajuste.predice_modelo(c, m, np.ones(c.y.size, bool))
    tabla.unlink()  # 300 MB que se vuelven a sacar de lo bajado
    return cuenta(c, arboles, sube(modelo.mezcla(arboles, tormentas_red.por_caso(c, lambda _: dicho))))


def no_aparece(intentos: Path, hoy: date) -> bool:
    """Anota el intento de hoy y dice si ya se esperó bastante. Los intentos van por fecha: una tarde sin internet no deja fuera a nadie."""
    fechas = sorted({*(json.loads(intentos.read_text(encoding="utf-8")) if intentos.exists() else ()), str(hoy)})
    intentos.parent.mkdir(parents=True, exist_ok=True)
    intentos.write_text(json.dumps(fechas) + "\n", encoding="utf-8")
    return len(fechas) >= INTENTOS and date.fromisoformat(fechas[-1]) - date.fromisoformat(fechas[0]) >= ESPERA


def _orden_contar(a: argparse.Namespace) -> int:
    comprueba_pesos()
    hoy, mal = datetime.now(timezone.utc).date(), 0
    with httpx.Client(timeout=60, headers={"User-Agent": UA}) as cliente:
        for n in range((min(a.hasta, hoy - timedelta(days=2), TOPE) - DESDE).days + 1):
            dia = DESDE + timedelta(days=n)
            destino = a.cache / "temporada" / f"{dia}.json"
            if destino.exists():
                continue
            try:
                x = cuenta_dia(dia, destino.with_suffix(""), cliente)
            except (FuenteError, ValueError) as e:  # se dice, y se vuelve a pedir la próxima vez
                mal += 1
                print(f"{dia}: {e}", flush=True)
                if not no_aparece(a.cache / "temporada" / "intentos" / f"{dia}.json", hoy):
                    continue
                x = {"fuera": str(e)}
            destino.write_text(json.dumps(x) + "\n", encoding="utf-8")
            print(f"{dia}: contado", flush=True)
    return int(mal > 0)


# --- La regla -------------------------------------------------------------------------------------------------------

def _diferencia(dias: list[date], arriba: np.ndarray, abajo: np.ndarray) -> tuple[float, float, float]:
    """``arriba / abajo`` en %, con su intervalo del 90 % sorteando grupos de días. El mismo sorteo para los dos modelos."""
    veces = recalibra.sorteo(dias, ajuste.SORTEOS)
    sorteada = veces @ arriba, veces @ abajo
    hay = sorteada[1] > 0
    return tuple(round(100 * float(q), 1) for q in (arriba.sum() / abajo.sum(), *np.quantile(sorteada[0][hay] / sorteada[1][hay], (0.05, 0.95))))


def decide(dias: dict[date, dict]) -> dict:
    """Las cuatro condiciones. Se adopta si se cumplen todas."""
    fechas = sorted(dias)

    def suma(zona: str, modelo_: str, que: str) -> np.ndarray:
        return np.array([dias[d][zona][modelo_][que] for d in fechas], float)
    menos_error, anuncia = {}, {}
    for z in ZONAS:
        a, m = (suma(z, n, "error") for n in ("arboles", "mezcla"))
        menos_error[z] = _diferencia(fechas, a - m, a)
        anuncia[z] = _diferencia(fechas, suma(z, "mezcla", "vistas") - suma(z, "arboles", "vistas"), np.array([dias[d][z]["empiezan"] for d in fechas], float))
    corta = 100 * float((suma("peru", "mezcla", "ocurrio") - suma("peru", "mezcla", "dijo")).sum() / max(suma("peru", "mezcla", "medio").sum(), 1))
    cumple = {"menos error en todo el Perú": menos_error["peru"][0] >= GANA and menos_error["peru"][1] > 0,
              "no más error en la costa": menos_error["costa"][0] >= PEOR_COSTA,
              "no anuncia bastante menos": all(x[1] > PIERDE for x in anuncia.values()),
              "no se queda corta": corta <= CORTA}
    return {"dias": len(fechas), "menosErrorPct": menos_error, "anunciaPuntos": anuncia, "cortaPuntos": round(corta, 1), "cumple": cumple,
            "seAdopta": all(cumple.values())}


def corte(dias: dict[date, dict]) -> date | None:
    """El último día que entra: aquel en que se llega a los 55 de la costa, o el tope. Lo contado después no cambia nada. None si no se llegó."""
    con_costa = [d for d in sorted(dias) if "fuera" not in dias[d] and dias[d]["costa"]["empiezan"]]
    if len(con_costa) >= DIAS_COSTA:
        return con_costa[DIAS_COSTA - 1]
    return TOPE if TOPE in dias else None


def falta(dias: dict[date, dict]) -> str:
    """Por qué no se puede decidir todavía; vacío si ya se puede. No dice nada de cómo va cada modelo."""
    ultimo = corte(dias)
    saltados = [str(d) for d in (DESDE + timedelta(days=n) for n in range(((ultimo or max(dias, default=DESDE)) - DESDE).days)) if d not in dias]
    if saltados:
        return f"faltan días en medio, y no se eligen: {', '.join(saltados)}"
    if ultimo:
        return ""
    con_costa = sum("fuera" not in x and x["costa"]["empiezan"] > 0 for x in dias.values())
    return f"van {con_costa} días con lluvia fuerte en la costa de {DIAS_COSTA}; si no se llega, se decide con lo que haya hasta el {TOPE}"


def resuelve(dias: dict[date, dict]) -> dict:
    """La regla en los días que entran, con los que quedaron fuera por su nombre."""
    ultimo = corte(dias)
    entran = {d: x for d, x in dias.items() if d <= ultimo}
    fuera = {str(d): x["fuera"] for d, x in sorted(entran.items()) if "fuera" in x}
    if len(fuera) > FUERA_MAXIMO * len(entran):
        return {"hasta": str(ultimo), "fuera": fuera, "seAdopta": False, "porQue": "faltan los archivos de más de 1 de cada 10 días"}
    return {"hasta": str(ultimo), "fuera": fuera, **decide({d: x for d, x in entran.items() if "fuera" not in x})}


def _orden_decidir(a: argparse.Namespace) -> int:
    dias = {date.fromisoformat(r.stem): json.loads(r.read_text(encoding="utf-8")) for r in sorted((a.cache / "temporada").glob("20*.json"))}
    if por_que := falta(dias):
        raise SystemExit(por_que)
    x = resuelve(dias)
    print(json.dumps(x, ensure_ascii=False, indent=1))
    print("Se adopta la mezcla." if x["seAdopta"] else "No se adopta: no quedó demostrado que convenga. No quiere decir que sea peor.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orden", choices=("contar", "decidir"))
    ap.add_argument("--cache", type=Path, required=True)
    ap.add_argument("--hasta", type=date.fromisoformat, default=TOPE)
    a = ap.parse_args(argv)
    return {"contar": _orden_contar, "decidir": _orden_decidir}[a.orden](a)


if __name__ == "__main__":
    raise SystemExit(main())
