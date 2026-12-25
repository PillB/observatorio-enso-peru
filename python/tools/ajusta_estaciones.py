"""Ajusta y pone a prueba el control de pluviómetros (enso/estaciones). No corre en el sitio: se usa a mano.

    python -m tools.ajusta_estaciones colombia --desde 2025-10-15 --hasta 2026-12-20 --salida co.npz
    python -m tools.ajusta_estaciones peru --archivo CARPETA --hasta 2026-12-23 --salida pe.npz
    python -m tools.ajusta_estaciones ajusta --colombia co.npz --peru pe.npz
    python -m tools.ajusta_estaciones prueba --colombia co.npz --salida backtest.json

Por qué Colombia: el SENAMHI solo deja en línea 15 días, y el IDEAM publica cada lectura de unos 500 pluviómetros
automáticos desde 2003 (datos.gov.co, CC BY-SA 4.0). Los coeficientes sacados de allá, sin ver un solo dato peruano,
pierden 0,449 en el Perú; los sacados del Perú, 0,446. La relación entre un pluviómetro y sus vecinas viaja bien.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

import numpy as np

from enso.estaciones import archivo, modelo, satelite
from enso.estaciones.veredicto import S_DUDOSO, S_OBSERVACION

IDEAM = "https://www.datos.gov.co/resource/s54a-sgyg.json"
CAJA_COLOMBIA = satelite.Caja(-5.0, 13.5, -80.0, -66.0)
HORA_COLOMBIA = 5        # el día del IDEAM va de 00:00 a 00:00 hora local
TROZO_DIAS = 4
MIN_DIAS = 60
CON = modelo.RASGOS_VECINAS + modelo.RASGOS_SATELITE
TRAMO, CALENTAMIENTO, QUINCENAS = 75, 15, 5


@dataclass
class Red:
    """Una red de pluviómetros con su satélite, lista para ajustar o probar."""

    nombre: np.ndarray
    lat: np.ndarray
    lon: np.ndarray
    fechas: np.ndarray
    mm: np.ndarray
    s1: np.ndarray
    s3: np.ndarray

    def guarda(self, p: Path) -> None:
        np.savez_compressed(p, **self.__dict__)

    @classmethod
    def abre(cls, p: Path) -> Red:
        with np.load(p, allow_pickle=False) as z:
            return cls(**{k: z[k] for k in cls.__dataclass_fields__})

    def rasgos(self) -> dict[str, np.ndarray]:
        r = modelo.rasgos_vecinas(self.mm, modelo.distancias_km(self.lat, self.lon))
        return {**r, "s1": self.s1, "s3": self.s3}


def _consulta(ini: date, fin: date, campos: str, grupo: str) -> str:
    donde = f"fechaobservacion >= '{ini}T00:00:00' and fechaobservacion < '{fin}T00:00:00'"
    return IDEAM + "?" + urlencode({"$select": campos, "$where": donde, "$group": grupo, "$limit": 50000})


def lee_ideam(trozos: list[list[dict]], sitios: list[dict]) -> tuple[list[str], np.ndarray, np.ndarray, list[date], np.ndarray]:
    """Matriz (estación, día). Un día vale si trae el 80 % de las lecturas que esa estación suele mandar."""
    donde = {s["codigoestacion"]: (float(s["latitud"]), float(s["longitud"])) for s in sitios}
    filas = _por_estacion([f for t in trozos for f in t if f["codigoestacion"] in donde])
    dias = sorted(set().union(*filas.values()))
    buenos = {k: _dias_buenos(filas[k]) for k in sorted(filas)}
    claves = [k for k, v in buenos.items() if len(v) >= MIN_DIAS]
    lat, lon = np.array([donde[k] for k in claves]).T
    return claves, lat, lon, dias, _tabla([buenos[k] for k in claves], dias)


def _tabla(filas: list[dict[date, float]], dias: list[date]) -> np.ndarray:
    return np.array([[f.get(d, np.nan) for d in dias] for f in filas])


def _por_estacion(crudas: list[dict]) -> dict[str, dict[date, tuple[float, int]]]:
    """Por estación y día: lluvia sumada y número de lecturas."""
    filas: dict[str, dict[date, tuple[float, int]]] = defaultdict(dict)
    for f in crudas:
        filas[f["codigoestacion"]][date.fromisoformat(f["dia"][:10])] = (float(f["mm"]), int(f["n"]))
    return filas


def _dias_buenos(dias: dict[date, tuple[float, int]]) -> dict[date, float]:
    lecturas = np.quantile([n for _, n in dias.values()], 0.9)
    return {d: v for d, (v, n) in dias.items() if n >= 0.8 * lecturas and 0 <= v < 500}


def colombia(desde: date, hasta: date, trae: Callable[[str], bytes | None]) -> Red:
    """Baja la lluvia diaria del IDEAM y el satélite de esos días. 14 meses son unos 11 GB del satélite."""
    inicios = [desde + timedelta(days=k) for k in range(0, (hasta - desde).days + 1, TROZO_DIAS)]
    suma = "codigoestacion,date_trunc_ymd(fechaobservacion) as dia,sum(valorobservado) as mm,count(*) as n"
    urls = [_consulta(d, min(d + timedelta(days=TROZO_DIAS), hasta + timedelta(days=1)), suma, "codigoestacion,dia")
            for d in inicios]
    urls += [_consulta(d, d + timedelta(days=1), "codigoestacion,latitud,longitud", "codigoestacion,latitud,longitud")
             for d in inicios[::15]]
    with ThreadPoolExecutor(4) as ex:
        cuerpos = [json.loads(b) if b else [] for b in ex.map(trae, urls)]
    n = len(inicios)
    claves, lat, lon, dias, mm = lee_ideam(cuerpos[:n], [s for t in cuerpos[n:] for s in t])
    vistos = [satelite.del_dia(d, trae, CAJA_COLOMBIA, HORA_COLOMBIA)[0] for d in dias]
    s = satelite.rasgos(vistos, lat, lon, CAJA_COLOMBIA)
    return Red(np.array(claves), lat, lon, np.array([str(d) for d in dias]), mm, s["s1"], s["s3"])


def peru(carpeta: Path, hasta: date, dias: int) -> Red:
    ap, fechas, mm = archivo.matriz(carpeta, hasta, dias)
    lat, lon = np.array([a.lat for a in ap]), np.array([a.lon for a in ap])
    s = satelite.rasgos([satelite.abre(carpeta, d) for d in fechas], lat, lon)
    return Red(np.array([a.clave for a in ap]), lat, lon, np.array([str(d) for d in fechas]), mm, s["s1"], s["s3"])


def _prob(m: modelo.Logistica, r: dict[str, np.ndarray]) -> np.ndarray:
    return 1 / (1 + np.exp(-m.logit(r)))


def _filas(red: Red, r: dict[str, np.ndarray], cols: tuple[str, ...], fuera: np.ndarray) -> tuple[dict, np.ndarray]:
    o = ~np.isnan(red.mm) & ~fuera & np.isfinite(sum(r[c] for c in cols))
    return {c: r[c][o] for c in cols}, (red.mm[o] >= modelo.MOJADO_MM).astype(float)


def ajusta(redes: list[Red], cols: tuple[str, ...], fuera: list[np.ndarray] | None = None) -> modelo.Logistica:
    """Cada red pesa lo mismo. En la segunda vuelta no entran las rachas que la primera dio por dudosas."""
    rs = [red.rasgos() for red in redes]
    quita = fuera or [np.zeros(red.mm.shape, bool) for red in redes]
    m = _una_vuelta([_filas(red, r, cols, q) for red, r, q in zip(redes, rs, quita)], cols)
    quita = [q | (modelo.sorpresas(_prob(m, r), red.mm) >= S_OBSERVACION) for red, r, q in zip(redes, rs, quita)]
    return _una_vuelta([_filas(red, r, cols, q) for red, r, q in zip(redes, rs, quita)], cols)


def _una_vuelta(partes: list[tuple[dict, np.ndarray]], cols: tuple[str, ...]) -> modelo.Logistica:
    x = {c: np.concatenate([p[0][c] for p in partes]) for c in cols}
    peso = np.concatenate([np.full(len(y), 1 / len(y)) for _, y in partes])
    return modelo.ajusta_logistica(cols, x, np.concatenate([y for _, y in partes]), peso / peso.mean())


def perdida(m: modelo.Logistica, red: Red) -> float:
    r = red.rasgos()
    x, y = _filas(red, r, m.rasgos, np.zeros(red.mm.shape, bool))
    p = np.clip(_prob(m, x), 1e-6, 1 - 1e-6)
    return float(-np.where(y == 1, np.log(p), np.log(1 - p)).mean())


def sanas(red: Red, p: np.ndarray, a: int) -> np.ndarray:
    """Estaciones que sirven de sanas en el tramo que empieza en `a`, sin mirar la suma de sorpresas.

    En todo el periodo registró al menos 60 % de los días de lluvia esperados, y en el tramo llovió en cada quincena.
    """
    o, moja = ~np.isnan(red.mm), np.nan_to_num(red.mm) >= modelo.MOJADO_MM
    normal = moja.sum(1) >= 0.6 * np.where(o, p, 0).sum(1)
    quincenas = [moja[:, a + 15 * k:a + 15 * (k + 1)].any(1) for k in range(QUINCENAS)]
    return np.flatnonzero(normal & (o[:, a:a + TRAMO].sum(1) >= 60) & np.all(quincenas, 0))


def inyecta(red: Red, a: int, semilla: int, parte: float = 0.08) -> dict[str, np.ndarray]:
    """Traba en cero una de cada doce estaciones sanas y mide. Los coeficientes no ven el tramo ni sus 15 días vecinos."""
    ajeno = np.zeros(red.mm.shape, bool)
    ajeno[:, max(0, a - 15):a + TRAMO + 15] = True
    m = ajusta([red], modelo.RASGOS_VECINAS, [ajeno])
    buenas = sanas(red, _prob(m, red.rasgos()), a)
    azar = np.random.default_rng(semilla)
    malas = azar.choice(buenas, int(parte * len(buenas)), replace=False)
    inicio = CALENTAMIENTO + azar.integers(0, 10, len(malas))
    mm = red.mm[:, a:a + TRAMO].copy()
    for i, t in zip(malas, inicio):
        mm[i, t:] = np.where(np.isnan(mm[i, t:]), np.nan, 0.0)
    r = modelo.rasgos_vecinas(mm, modelo.distancias_km(red.lat, red.lon))
    s = modelo.sorpresas(_prob(m, r), mm)
    tras = {d: np.array([s[i, t:t + d].max() for i, t in zip(malas, inicio)]) for d in (7, 10, 15, 30, 50)}
    return {"sanas": s[np.setdiff1d(buenas, malas)].max(1), **{f"d{d}": v for d, v in tras.items()}}


def adelante(red: Red, corte: float, dias: int = 14) -> dict[str, float]:
    """Fallas reales: tras cruzar el corte, ¿registró la lluvia que sus vecinas tuvieron en los 14 días siguientes?"""
    m = ajusta([red], modelo.RASGOS_VECINAS)
    p, o = _prob(m, red.rasgos()), ~np.isnan(red.mm)
    s, moja = modelo.sorpresas(p, red.mm), np.nan_to_num(red.mm) >= modelo.MOJADO_MM
    cruza = (s >= corte) & (np.c_[np.zeros(len(s)), s[:, :-1]] < corte)
    casos = [(i, t) for i, t in zip(*np.nonzero(cruza)) if t + dias < s.shape[1]]
    esp = np.array([np.where(o, p, 0)[i, t + 1:t + 1 + dias].sum() for i, t in casos])
    obs = np.array([moja[i, t + 1:t + 1 + dias].sum() for i, t in casos])
    vale = esp >= 2
    return {"corte": corte, "episodios": int(vale.sum()), "aparatos": len({i for (i, _), v in zip(casos, vale) if v}),
            "lluviaEsperada": round(float(esp[vale].sum()), 1), "lluviaObservada": int(obs[vale].sum()),
            "volvieronAMedir": round(float((obs[vale] >= 0.6 * esp[vale]).mean()), 3)}


def prueba(red: Red, semillas: int = 2) -> dict:
    tramos = range(20, red.mm.shape[1] - TRAMO, 70)
    x = [inyecta(red, a, s) for a in tramos for s in range(semillas)]
    junto = {k: np.concatenate([e[k] for e in x]) for k in x[0]}
    filas = [{"corte": c, "sanasSenaladasPct": round(100 * float((junto["sanas"] >= c).mean()), 1),
              **{f"halladasEn{d}DiasPct": round(100 * float((junto[f"d{d}"] >= c).mean()), 1) for d in (7, 10, 15, 30, 50)}}
             for c in (5.9, S_OBSERVACION, 10.0, 12.0, S_DUDOSO, 16.0)]
    return {"estaciones": int(red.mm.shape[0]), "dias": int(red.mm.shape[1]), "tramos": len(tramos),
            "fallasInyectadas": int(len(junto["d7"])), "sanas": int(len(junto["sanas"])), "cortes": filas,
            "adelante": [adelante(red, c) for c in (S_OBSERVACION, S_DUDOSO)]}


def escribe_modelo(co: Red, pe: Red, salida: Path) -> dict:
    con, sin, sat = (ajusta([co, pe], c) for c in (CON, modelo.RASGOS_VECINAS, modelo.RASGOS_SATELITE))
    d = {"ajustado_con": {"colombia": [str(co.fechas[0]), str(co.fechas[-1]), int(co.mm.shape[0])],
                          "peru": [str(pe.fechas[0]), str(pe.fechas[-1]), int(pe.mm.shape[0])]},
         "perdida_referencia": round(perdida(con, pe), 3),
         "con_satelite": con.a_json(), "solo_vecinas": sin.a_json(), "solo_satelite": sat.a_json()}
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return d


def _args(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="orden", required=True)
    c = sub.add_parser("colombia")
    c.add_argument("--desde", type=date.fromisoformat, required=True)
    p = sub.add_parser("peru")
    p.add_argument("--archivo", type=Path, required=True)
    p.add_argument("--dias", type=int, default=15)
    for q in (c, p):
        q.add_argument("--hasta", type=date.fromisoformat, required=True)
    j, b = sub.add_parser("ajusta"), sub.add_parser("prueba")
    j.add_argument("--peru", type=Path, required=True)
    for q in (j, b):
        q.add_argument("--colombia", type=Path, required=True)
    for q in (c, p, b):
        q.add_argument("--salida", type=Path, required=True)
    j.add_argument("--salida", type=Path, default=Path("enso/estaciones/datos/modelo_lluvia.json"))
    return ap.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    a = _args(argv)
    if a.orden == "colombia":
        from enso.estaciones.revisa import _red
        from enso.tablero.pro_red import cliente_http
        with cliente_http() as cliente:
            colombia(a.desde, a.hasta, _red(cliente)).guarda(a.salida)
    elif a.orden == "peru":
        peru(a.archivo, a.hasta, a.dias).guarda(a.salida)
    elif a.orden == "ajusta":
        print(json.dumps(escribe_modelo(Red.abre(a.colombia), Red.abre(a.peru), a.salida), ensure_ascii=False))
    else:
        a.salida.write_text(json.dumps(prueba(Red.abre(a.colombia)), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
