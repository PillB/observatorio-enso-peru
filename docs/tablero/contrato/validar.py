"""Valida los documentos del tablero (los tres del contrato v1 y los dos de dengue): estructura (JSON Schema) y significado.

Uso:
    python validar.py externo ruta.json        # 0 si cumple; 1 y la lista de fallas si no
    python validar.py --prueba                 # los ejemplos pasan y cada documento dañado falla por su regla

Necesita ``jsonschema`` (solo para pruebas: el sitio no lo usa). Cada falla dice la regla, dónde y qué valor.
"""

from __future__ import annotations

import copy
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

AQUI = Path(__file__).resolve().parent
TIPOS = ("externo", "interno", "prospectiva", "dengue", "dengue-resumen")
LIMA = timezone(timedelta(hours=-5))


def _t(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def _repetidos(ids: list) -> list:
    return sorted({i for i in ids if ids.count(i) > 1})


def _estado(i: dict) -> list[str]:
    """Un dato que no está vigente dice por qué, y un hueco no trae número."""
    fallas = []
    if i["estado"] != "vigente" and not i["motivo"]:
        fallas.append(f"E2 {i['id']}: estado «{i['estado']}» sin motivo")
    if i["estado"] == "sin_dato" and (i["valor"], i["nivel"]) != (None, None):
        fallas.append(f"E3 {i['id']}: «sin_dato» con valor o nivel (un hueco no es un cero)")
    return fallas


def _vigencia(i: dict, max_horas: float, corte: str) -> list[str]:
    if i["estado"] != "vigente":
        return []
    if i["datosHasta"] is None:
        return [f"E4 {i['id']}: «vigente» sin datosHasta"]
    if _t(corte) - _t(i["datosHasta"]) > timedelta(hours=max_horas):
        return [f"E4 {i['id']}: «vigente» con datos hasta {i['datosHasta']}, más viejos que {max_horas} h"]
    return []


def _indicador(i: dict, fuentes: dict, doc: dict) -> list[str]:
    if i["fuente"] not in fuentes:
        return [f"E1 {i['id']}: la fuente «{i['fuente']}» no está en «fuentes»"]
    fallas = _estado(i) + _vigencia(i, fuentes[i["fuente"]]["maxAtrasoHoras"], doc["corte"])
    if None not in (i["denominador"], i["valor"]) and i["valor"] > i["denominador"]:
        fallas.append(f"E5 {i['id']}: valor {i['valor']} mayor que su denominador {i['denominador']}")
    if i["datosHasta"] is not None and _t(i["datosHasta"]) > _t(doc["generadoEn"]):
        fallas.append(f"E6 {i['id']}: datosHasta en el futuro")
    return fallas


def reglas_externo(doc: dict) -> list[str]:
    fuentes = {f["id"]: f for f in doc["fuentes"]}
    fallas = [f"E7 id repetido: {i}" for i in _repetidos([f["id"] for f in doc["fuentes"]] + [i["id"] for i in doc["indicadores"]])]
    for f in doc["fuentes"]:
        if f["censo"] and f["censo"]["recibidos"] > f["censo"]["esperados"]:
            fallas.append(f"E8 {f['id']}: recibidos {f['censo']['recibidos']} de {f['censo']['esperados']} esperados")
    for i in doc["indicadores"]:
        fallas += _indicador(i, fuentes, doc)
    return fallas


CONTEOS_SALUD = ("enfermos", "internados", "criticos", "ausentes", "viviendasAfectadas")


def _salud(r: dict) -> list[str]:
    chicos = [k for k in CONTEOS_SALUD if r[k] is not None and 0 < r[k] < 5]
    fallas = [f"I1 {r['id']}: «{k}» = {r[k]}, un grupo de 1 a 4 personas se suprime" for k in chicos]
    fallas += [f"I1 {r['id']}: «{k}» figura como menos de 5 y lleva una cifra" for k in r["suprimidos"] if r[k] is not None]
    if r["suprimido"] != bool(r["suprimidos"]):
        fallas.append(f"I1 {r['id']}: «suprimido» no coincide con la lista «suprimidos»")
    return fallas


def _continuidad(r: dict) -> list[str]:
    if r["estado"] == "abierta" and r["causas"]:
        return [f"I2 {r['id']}: abierta con causas {r['causas']}"]
    if r["estado"] != "abierta" and not r["causas"]:
        return [f"I2 {r['id']}: «{r['estado']}» sin causa"]
    return []


def _sede(r: dict, sedes: set) -> list[str]:
    if r["respaldo"] is not None and (r["respaldo"] == r["sede"] or r["respaldo"] not in sedes):
        return [f"I3 {r['id']}: respaldo «{r['respaldo']}» es la misma sede o no existe"]
    return []


def reglas_interno(doc: dict) -> list[str]:
    regs = doc["registros"]
    sedes = {r["sede"] for r in regs if r["tipo"] == "sede"}
    fallas = [f"I4 id repetido: {i}" for i in _repetidos([r["id"] for r in regs])]
    for r in regs:
        if r["tipo"] != "sede" and r.get("sede") is not None and r["sede"] not in sedes:
            fallas.append(f"I5 {r['id']}: la sede «{r['sede']}» no está en el catálogo")
        if _t(r["corte"]) > _t(doc["generadoEn"]):
            fallas.append(f"I6 {r['id']}: corte en el futuro")
        fallas += {"salud_personal": _salud, "continuidad": _continuidad, "sede": lambda x: _sede(x, sedes)}.get(r["tipo"], lambda _: [])(r)
    return fallas


def _tramo(horizonte: int) -> str:
    return "1-3" if horizonte <= 3 else "4-7" if horizonte <= 7 else "8-14"


def _no_monotono(probabilidades: list[dict]) -> bool:
    orden = sorted(probabilidades, key=lambda x: int(re.search(r"\d+(?=mm)", x["evento"]).group()))
    return any(b["p"] > a["p"] for a, b in zip(orden, orden[1:]))


def _pronostico(p: dict, hoy, verif: dict) -> list[str]:
    fallas, h, casos = [], p["horizonte"], verif.get(p["tramo"], 0)
    if p["tramo"] != _tramo(h):
        fallas.append(f"P1 {p['id']}: horizonte {h} en el tramo {p['tramo']}")
    if (datetime.strptime(p["dia"], "%Y-%m-%d").date() - hoy).days != h:
        fallas.append(f"P2 {p['id']}: {p['dia']} no es hoy ({hoy}) más {h} días")
    if _no_monotono(p["probabilidades"]):
        fallas.append(f"P3 {p['id']}: un umbral mayor no puede ser más probable que uno menor")
    if p["calibrado"] and casos < 30:
        fallas.append(f"P4 {p['id']}: «calibrado» con {casos} casos verificados (mínimo 30)")
    if not p["probabilidades"] and p["nivel"] is None:
        fallas.append(f"P5 {p['id']}: sin nivel ni probabilidades")
    return fallas


def reglas_prospectiva(doc: dict) -> list[str]:
    hoy = _t(doc["generadoEn"]).astimezone(LIMA).date()
    verif: dict = {}
    for v in doc["verificacion"]:
        verif[v["tramo"]] = max(verif.get(v["tramo"], 0), v["casos"])
    fallas = [f"P6 id repetido: {i}" for i in _repetidos([p["id"] for p in doc["pronosticos"]])]
    corridas = {c["fuente"] for c in doc["corridas"]}
    for p in doc["pronosticos"]:
        if p["fuente"] not in corridas:
            fallas.append(f"P7 {p['id']}: la fuente «{p['fuente']}» no tiene corrida")
        fallas += _pronostico(p, hoy, verif)
    fallas += [f"P8 expuestos {e['que']}: {e['cantidad']} de {e['total']}" for e in doc["expuestos"] if e["cantidad"] > e["total"]]
    return fallas


def _conteo_chico(f: dict) -> list[str]:
    """Una suma de casillas tapadas nunca da 1 a 4: si sale, alguien publicó un grupo que se suprime."""
    return [f"D1 {f['codigo']}: «{k}» = {f[k]['casos']}, un grupo de 1 a 4 personas se suprime" for k in ("ultimas4", "anteriores4") if 0 < f[k]["casos"] < 5]


def reglas_dengue(doc: dict) -> list[str]:
    fallas = [f for x in doc["alto"] for f in _conteo_chico(x)]
    fallas += [f"D2 {x['codigo']}: lo esperado, {x['esperado']}, está fuera de su rango" for x in doc["alto"] + doc["otros"]
               if not x["rango"][0] <= x["esperado"] <= x["rango"][1]]
    fallas += [f"D3 distrito en dos listas: {c}" for c in _repetidos([x["codigo"] for k in ("alto", "entra", "otros") for x in doc[k]])]
    if not doc["semana"]["hasta"] < doc["corte"] <= doc["generadoEn"][:10]:
        fallas.append(f"D4 el corte {doc['corte']} no va después de su última semana y antes de escribirse")
    return fallas


def reglas_dengue_resumen(doc: dict) -> list[str]:
    return [f"D5 {k}: dice {doc[k]['total']} y trae {len(doc[k]['codigos'])} códigos" for k in ("alto", "entra") if doc[k]["total"] != len(doc[k]["codigos"])]


REGLAS = {"externo": reglas_externo, "interno": reglas_interno, "prospectiva": reglas_prospectiva, "dengue": reglas_dengue,
          "dengue-resumen": reglas_dengue_resumen}


def validar(tipo: str, doc: dict) -> list[str]:
    esquema = json.loads((AQUI / f"{tipo}.schema.json").read_text(encoding="utf-8"))
    errores = sorted(Draft202012Validator(esquema).iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))
    if errores:
        return [f"ESQUEMA {'/'.join(map(str, e.absolute_path)) or '(raíz)'}: {e.message[:200]}" for e in errores]
    return REGLAS[tipo](doc)


def _buscar(doc: dict, lista: str, **campos) -> dict:
    return next(x for x in doc[lista] if all(x.get(k) == v for k, v in campos.items()))


#: (documento, daño, regla que debe fallar). Una fila por regla: si se quita la regla, su fila lo delata.
DANOS = [
    ("externo", lambda d: _buscar(d, "indicadores", id="dengue-se:20").update(fuente="otra"), "E1"),
    ("externo", lambda d: _buscar(d, "indicadores", id="vias:20").update(motivo=None), "E2"),
    ("externo", lambda d: _buscar(d, "indicadores", id="vias:20").update(valor=0), "E3"),
    ("externo", lambda d: _buscar(d, "indicadores", id="umbral-lluvia:20").update(datosHasta="2027-01-04T09:00:00Z"), "E4"),
    ("externo", lambda d: _buscar(d, "indicadores", id="umbral-lluvia:20").update(valor=25), "E5"),
    ("externo", lambda d: _buscar(d, "indicadores", id="caudal:EST-DEMO-1").update(datosHasta="2027-01-05T12:00:00Z"), "E6"),
    ("externo", lambda d: d["indicadores"].append(d["indicadores"][0]), "E7"),
    ("externo", lambda d: _buscar(d, "fuentes", id="senamhi-phisis")["censo"].update(recibidos=144), "E8"),
    ("externo", lambda d: d["indicadores"][0]["nivel"].update(rango=4), "ESQUEMA"),
    ("externo", lambda d: d.update(registros=[]), "ESQUEMA"),
    ("interno", lambda d: _buscar(d, "registros", tipo="salud_personal").update(internados=3), "I1"),
    ("interno", lambda d: _buscar(d, "registros", tipo="salud_personal").update(internados=8), "I1"),
    ("interno", lambda d: _buscar(d, "registros", tipo="salud_personal").update(suprimidos=[]), "I1"),
    ("interno", lambda d: _buscar(d, "registros", tipo="salud_personal").update(suprimido=False), "I1"),
    ("interno", lambda d: _buscar(d, "registros", id="continuidad:DEMO-02").update(causas=[]), "I2"),
    ("interno", lambda d: _buscar(d, "registros", id="sede:DEMO-01").update(respaldo="DEMO-01"), "I3"),
    ("interno", lambda d: d["registros"].append(d["registros"][-1]), "I4"),
    ("interno", lambda d: _buscar(d, "registros", tipo="entorno").update(sede="NO-HAY"), "I5"),
    ("interno", lambda d: _buscar(d, "registros", tipo="entorno").update(corte="2027-01-05T12:00:00Z"), "I6"),
    ("interno", lambda d: _buscar(d, "registros", tipo="salud_personal").update(dni="00000000"), "ESQUEMA"),
    ("prospectiva", lambda d: d["pronosticos"][2].update(tramo="1-3"), "P1"),
    ("prospectiva", lambda d: d["pronosticos"][0].update(dia="2027-01-06"), "P2"),
    ("prospectiva", lambda d: d["pronosticos"][0]["probabilidades"][1].update(p=.9), "P3"),
    ("prospectiva", lambda d: d["pronosticos"][0].update(calibrado=True), "P4"),
    ("prospectiva", lambda d: d["pronosticos"][4].update(nivel=None), "P5"),
    ("prospectiva", lambda d: d["pronosticos"].append(d["pronosticos"][0]), "P6"),
    ("prospectiva", lambda d: d["corridas"].pop(1), "P7"),
    ("prospectiva", lambda d: d["expuestos"][0].update(cantidad=500), "P8"),
    ("prospectiva", lambda d: d["pronosticos"][0]["probabilidades"][0].update(p=62), "ESQUEMA"),
    ("dengue", lambda d: d["alto"][0]["anteriores4"].update(casos=4), "D1"),
    ("dengue", lambda d: d["otros"][0].update(esperado=99999), "D2"),
    ("dengue", lambda d: d["otros"][0].update(codigo=d["alto"][0]["codigo"]), "D3"),
    ("dengue", lambda d: d.update(corte="2027-01-05"), "D4"),
    ("dengue", lambda d: d.pop("nota"), "ESQUEMA"),
    ("dengue", lambda d: d["entra"][0].update(casos=3), "ESQUEMA"),
    ("dengue-resumen", lambda d: d["entra"].update(total=1), "D5"),
    ("dengue-resumen", lambda d: d.pop("nota"), "ESQUEMA"),
]


def _di(ok: bool, texto: str) -> int:
    print(f"{'bien' if ok else 'MAL'}  {texto}")
    return int(not ok)


def _danado(doc: dict, t: str, danar, regla: str) -> int:
    doc = copy.deepcopy(doc)
    danar(doc)
    fallas = validar(t, doc)
    return _di(bool(fallas) and all(f.startswith(regla) for f in fallas), f"daño {regla} en {t}: {fallas[:2] or 'no se detectó'}")


def prueba() -> int:
    buenos = {t: json.loads((AQUI / "ejemplos" / f"{t}.json").read_text(encoding="utf-8")) for t in TIPOS}
    mal = sum(_di(not validar(t, doc), f"ejemplo {t}: {validar(t, doc) or 'cumple'}") for t, doc in buenos.items())
    mal += sum(_danado(buenos[t], t, danar, regla) for t, danar, regla in DANOS)
    print(f"{len(DANOS) + len(TIPOS) - mal} de {len(DANOS) + len(TIPOS)} comprobaciones bien")
    return 1 if mal else 0


def main(argv: list[str]) -> int:
    if argv == ["--prueba"]:
        return prueba()
    if len(argv) != 2 or argv[0] not in TIPOS:
        print(__doc__)
        return 2
    fallas = validar(argv[0], json.loads(Path(argv[1]).read_text(encoding="utf-8")))
    print("\n".join(fallas) or "cumple el contrato v1")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
