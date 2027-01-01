"""Valida los documentos del tablero (los tres del contrato v1, los de tormentas y radar, los dos de dengue, los precios de
combustible y la señal de GLP): estructura (JSON Schema) y significado.

Uso:
    python validar.py externo ruta.json        # 0 si cumple; 1 y la lista de fallas si no
    python validar.py --prueba                 # los ejemplos pasan y cada documento dañado falla por su regla

Necesita ``jsonschema`` (solo para pruebas: el sitio no lo usa). Cada falla dice la regla, dónde y qué valor.
"""

from __future__ import annotations

import base64
import copy
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

AQUI = Path(__file__).resolve().parent
TIPOS = ("externo", "interno", "prospectiva", "tormentas", "radar", "dengue", "dengue-resumen", "combustibles-precios", "glp-senal")
LIMA = timezone(timedelta(hours=-5))
#: En la malla de probabilidad: fuera del Perú y sin dato. Los dos se leen como «no se sabe», nunca como 0.
FUERA, SIN_DATO = 254, 255
#: De qué minuto a qué minuto, desde la imagen, va cada ventana.
MINUTOS = [(30, 90), (90, 150), (150, 210), (210, 390)]
#: Con una imagen más vieja que esto el motor no publica (``ciclo.EDAD_MAXIMA``), más lo que tarda el cálculo.
EDAD = timedelta(minutes=60)
UBIGEO = AQUI.parents[2] / "python" / "enso" / "data" / "ubigeo.json"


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


def _completo(doc: dict) -> dict:
    """``tablero-externo/2`` con sus campos vacíos otra vez: el que falta es ``None``."""
    vacios = dict.fromkeys(("denominador", "nivel", "motivo", "anterior", "enlace"))
    return {**doc, "indicadores": [{**vacios, **i} for i in doc["indicadores"]]}


def reglas_externo(doc: dict) -> list[str]:
    doc = _completo(doc)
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


def _celdas(m: dict) -> list[int]:
    pares = base64.b64decode(m["datos"], validate=True)
    return [v for v, n in zip(pares[::2], pares[1::2]) for _ in range(n)]


def _mallas(doc: dict) -> list[str]:
    todas = [("lluvia", doc["lluvia"]), *((f"ventana {v['ventana']}", v["malla"]) for v in doc["ventanas"])]
    fallas = [f"T1 {n}: {len(_celdas(m))} celdas, se esperaban {m['filas'] * m['columnas']}"
              for n, m in todas if len(_celdas(m)) != m["filas"] * m["columnas"]]
    cajas = {tuple(v["malla"][k] for k in ("norte", "oeste", "paso", "filas", "columnas")) for v in doc["ventanas"]}
    fallas += [f"T1 las ventanas no cubren el mismo recuadro: {sorted(cajas)}"] if len(cajas) > 1 else []
    return fallas + [f"T1 {n}: hay una probabilidad entre 101 y 253" for n, m in todas[1:] if any(100 < x < FUERA for x in _celdas(m))]


def _ventanas(doc: dict) -> list[str]:
    v = doc["ventanas"]
    imagen = _t(doc["imagen"]["hora"])
    minutos = [tuple((_t(x[k]) - imagen) / timedelta(minutes=1) for k in ("desde", "hasta")) for x in v]
    bien = minutos == MINUTOS and [x["ventana"] for x in v] == [1, 2, 3, 4]
    fallas = [] if bien else [f"T2 las ventanas van en minutos desde la imagen {minutos} y debían ir {MINUTOS}, numeradas de 1 a 4"]
    if doc["venceEn"] != v[0]["hasta"]:
        fallas.append(f"T3 vence a las {doc['venceEn']} y la primera ventana termina a las {v[0]['hasta']}")
    if not timedelta(0) <= _t(doc["generadoEn"]) - imagen <= EDAD:
        fallas.append(f"T4 imagen de las {doc['imagen']['hora']} y cálculo de las {doc['generadoEn']}: tiene que salir hasta {EDAD} después")
    return fallas


def _en_malla(celdas: list[int], m: dict, lat: float, lon: float) -> int:
    return celdas[int((m["norte"] - lat) / m["paso"]) * m["columnas"] + int((lon - m["oeste"]) / m["paso"])]


def _segun_el_mapa(doc: dict) -> dict[str, list]:
    """Lo que el mapa dice de cada capital de distrito, por ubigeo; None donde no hay dato."""
    mallas = [(_celdas(v["malla"]), v["malla"]) for v in doc["ventanas"]]
    salen = {}
    for d in json.loads(UBIGEO.read_text(encoding="utf-8"))["districts"]:
        p = [_en_malla(c, m, round(d["lat"], 3), round(d["lon"], 3)) for c, m in mallas]
        salen[d["ubigeo"]] = [x if x < FUERA else None for x in p]
    return salen


def _llega(p: list) -> bool:
    return any(x is not None and x >= 10 for x in p)


def _lista_y_mapa(doc: dict) -> list[str]:
    """La lista de distritos y el mapa salen de la misma cuenta: si dicen distinto, o a la lista le falta uno, algo está mal."""
    en_mapa = _segun_el_mapa(doc)
    fallas = [f"T5 distrito repetido: {u}" for u in _repetidos([d["ubigeo"] for d in doc["distritos"]])]
    lista = {d["ubigeo"]: d["p"] for d in doc["distritos"]}
    fallas += [f"T6 {u}: la lista dice {p} y el mapa {en_mapa.get(u)}" for u, p in lista.items() if p != en_mapa.get(u)]
    return fallas + _no_estan(lista, en_mapa, doc["capitales"])


def _por_departamento(en_mapa: dict[str, list]) -> dict[str, dict]:
    cuentas = {c: {"total": 0, "sinDato": {}} for c in sorted({u[:2] for u in en_mapa})}
    for u, p in en_mapa.items():
        cuentas[u[:2]]["total"] += 1
        faltan = "".join(str(k) for k, x in enumerate(p, 1) if x is None)
        if faltan:
            cuentas[u[:2]]["sinDato"][faltan] = cuentas[u[:2]]["sinDato"].get(faltan, 0) + 1
    return cuentas


def _no_estan(lista: dict[str, list], en_mapa: dict[str, list], dicen: dict[str, dict]) -> list[str]:
    faltan = [u for u, p in en_mapa.items() if u not in lista and _llega(p)]
    fallas = [f"T9 llegan a 10 % en el mapa y no están en la lista: {faltan[:5]}"] if faltan else []
    otras = [(c, x) for c, x in _por_departamento(en_mapa).items() if x != dicen.get(c)]
    return fallas + [f"T10 departamento {c}: según el mapa {x} y el documento dice {dicen.get(c)}" for c, x in otras[:1]]


def _recorrido(t: dict, imagen: str) -> list[str]:
    horas = [x["hora"] for x in reversed(t["pasado"])] + [imagen] + [x["hora"] for x in t["futuro"]]
    return [] if horas == sorted(set(horas)) else [f"T7 tormenta {t['id']}: horas desordenadas {horas}"]


def reglas_tormentas(doc: dict) -> list[str]:
    fallas = _mallas(doc) + _ventanas(doc)
    if fallas:
        return fallas
    fallas = _lista_y_mapa(doc)
    for t in doc["tormentas"]:
        fallas += _recorrido(t, doc["imagen"]["hora"])
    if len(doc["tormentas"]) > doc["tormentasVistas"]:
        fallas.append(f"T8 {len(doc['tormentas'])} tormentas en la lista y {doc['tormentasVistas']} vistas")
    return fallas


#: Lo que dura un pronóstico de radar desde su imagen.
VALE_RADAR = timedelta(minutes=135)


def _llegada_de_radar(quien: str, imagen: datetime, ll: dict) -> list[str]:
    fallas, hora = [], _t(ll["hora"])
    if not imagen <= hora <= imagen + VALE_RADAR or ll["yaLlueve"] != (hora == imagen):
        fallas.append(f"R4 {quien}: la llegada de las {ll['hora']} no va con la imagen de las {imagen:%H:%M}")
    if ll["yaLlueve"] != (ll["entre"] is None) or ll["entre"] and not (imagen <= _t(ll["entre"][0]) < hora < _t(ll["entre"][1])):
        fallas.append(f"R9 {quien}: las {ll['hora']} no caen dentro de {ll['entre']}")
    return fallas


def _lugar_de_radar(clave: str, imagen: datetime, x: dict, habla: dict) -> list[str]:
    fallas = [f for ll in (x["lluvia"], x["fuerte"]) if ll for f in _llegada_de_radar(f"{clave}, {x['nombre']}", imagen, ll)]
    if x["fuerte"] and not (x["lluvia"] and x["lluvia"]["hora"] <= x["fuerte"]["hora"]):
        fallas.append(f"R3 {clave}, {x['nombre']}: la lluvia fuerte llega antes que la lluvia")
    return fallas + [f"R5 {clave}, {x['nombre']}: {len(p)} porcentajes de «{u}» y el examen dejó {habla[u]}" for u, p in x["p"].items() if len(p) != habla[u]]


def _mas_que_los_vistos(r: dict) -> bool:
    nose = r["distritosSinSaber"]
    return len(r["manchas"]) > r["manchasVistas"] or len(r["distritos"]) + nose[-1] > r["distritosVistos"] or nose != sorted(nose)


def _en_desorden(r: dict) -> bool:
    """La página dice «la más intensa» de la primera, y si hay más de 40 van solo las más intensas."""
    mm = [m["maximoMmH"] for m in r["manchas"]]
    return mm != sorted(mm, reverse=True)


def _un_radar(r: dict, generado: datetime) -> list[str]:
    imagen, fallas = _t(r["imagen"]), []
    if imagen > generado or _t(r["venceEn"]) - imagen != VALE_RADAR:
        fallas.append(f"R1 {r['clave']}: imagen de las {r['imagen']}, vence {r['venceEn']} y se calculó a las {generado:%H:%M}")
    for datos in (r["ahora"], *(p["datos"] for p in r["pasos"])):
        celdas = base64.b64decode(datos)
        if sum(celdas[1::2]) != r["malla"]["filas"] * r["malla"]["columnas"]:
            fallas.append(f"R2 {r['clave']}: una malla trae {sum(celdas[1::2])} celdas")
    if _mas_que_los_vistos(r):
        fallas.append(f"R6 {r['clave']}: hay más en la lista que los que se vieron, o se sabe de más distritos cuanto más vieja es la imagen")
    if _en_desorden(r):
        fallas.append(f"R11 {r['clave']}: las manchas no van de la más intensa a la menos")
    return fallas + [f for x in (r["ciudad"], *r["distritos"]) for f in _lugar_de_radar(r["clave"], imagen, x, r["habla"])]


def _con_lo_demas(r: dict, doc: dict) -> list[str]:
    """Que un radar no diga una cosa y el documento otra."""
    fallas = [f"R12 {r['clave']}: trae un pronóstico y a la vez dice que no se le puede creer"] if r["clave"] in doc["sinComprobar"] else []
    return fallas if doc["ultimas"].get(r["clave"]) == r["imagen"] else [*fallas, f"R10 {r['clave']}: la última imagen es de las {r['imagen']} y dice {doc['ultimas'].get(r['clave'])}"]


def _sin_nada_que_decir(doc: dict) -> list[str]:
    dice = doc["radares"] or any(k in doc["ultimas"] and doc["ultimas"][k] <= doc["generadoEn"] for k in doc["sinComprobar"])
    return [] if dice else ["R13 no trae ningún pronóstico ni la hora de la última imagen de un radar sin comprobar: el tablero no lo recibe"]


def reglas_radar(doc: dict) -> list[str]:
    fallas = [f for r in doc["radares"] for f in (*_un_radar(r, _t(doc["generadoEn"])), *_con_lo_demas(r, doc))]
    fallas += [f"R7 radar repetido: {c}" for c in _repetidos([r["clave"] for r in doc["radares"]])]
    if doc["radares"] and doc["venceEn"] != max(r["venceEn"] for r in doc["radares"]):
        fallas.append(f"R8 vence {doc['venceEn']}, y no con el último de sus radares")
    return fallas + _sin_nada_que_decir(doc)


def _conteo_chico(f: dict) -> list[str]:
    """Una suma de casillas tapadas nunca da 1 a 4: si sale, alguien publicó un grupo que se suprime."""
    return [f"D1 {f['codigo']}: «{k}» = {f[k]['casos']}, un grupo de 1 a 4 personas se suprime" for k in ("ultimas4", "anteriores4") if 0 < f[k]["casos"] < 5]


def _proyeccion(doc: dict) -> list[str]:
    """La proyección y el motivo de que falte se excluyen, y el centro va dentro de su rango."""
    p, falta = doc["pais"]["proyeccion"], doc["pais"]["sinProyeccion"]
    if (p is None) != (falta is not None):
        return ["D6 el país trae proyección y también por qué falta, o ninguna de las dos"]
    dentro = p is None or p["rango"][0] <= p["esperado"] <= p["rango"][1]
    return [] if dentro else [f"D7 lo proyectado, {p['esperado']}, está fuera de su rango"]


def reglas_dengue(doc: dict) -> list[str]:
    fallas = _proyeccion(doc)
    fallas += [f for x in doc["alto"] for f in _conteo_chico(x)]
    fallas += [f"D2 {x['codigo']}: lo esperado, {x['esperado']}, está fuera de su rango" for x in doc["alto"] + doc["otros"]
               if not x["rango"][0] <= x["esperado"] <= x["rango"][1]]
    fallas += [f"D3 distrito en dos listas: {c}" for c in _repetidos([x["codigo"] for k in ("alto", "entra", "otros") for x in doc[k]])]
    if not doc["semana"]["hasta"] < doc["corte"] <= doc["generadoEn"][:10]:
        fallas.append(f"D4 el corte {doc['corte']} no va después de su última semana y antes de escribirse")
    return fallas


def reglas_dengue_resumen(doc: dict) -> list[str]:
    return _proyeccion(doc) + [f"D5 {k}: dice {doc[k]['total']} y trae {len(doc[k]['codigos'])} códigos" for k in ("alto", "entra") if doc[k]["total"] != len(doc[k]["codigos"])]


#: Entre qué precios, en soles, se cree una mediana o un percentil. Fuera de ahí, casi seguro es otra unidad u otro producto.
SOLES = {"regular": (10, 60), "premium": (10, 60), "diesel": (10, 60), "glp": (3, 40), "gnv": (0.8, 10)}
#: Menos provincias con diésel que estas: el archivo llegó cortado. El 30 de diciembre de 2026 eran 187.
PROVINCIAS_MINIMO = 150


def _precio(donde: str, producto: str, cifras: list) -> list[str]:
    desde, hasta = SOLES[producto]
    mediana, _, *rango = cifras
    fallas = [f"C2 {donde}, {producto}: S/ {x} no es un precio creíble" for x in (mediana, *rango) if x is not None and not desde <= x <= hasta]
    if rango and not rango[0] <= mediana <= rango[1]:
        fallas.append(f"C3 {donde}, {producto}: la mediana {mediana} está fuera de {rango}")
    return fallas


def _provincias(codigos: list[str]) -> list[str]:
    conocidas = {p["ubigeo"] for p in json.loads(UBIGEO.read_text(encoding="utf-8"))["provinces"]}
    return [f"C1 provincia repetida: {u}" for u in _repetidos(codigos)] + [f"C1 provincia desconocida: {u}" for u in codigos if u not in conocidas]


def _cuentas(pais: dict, todas: list[tuple]) -> list[str]:
    """Los grifos del país son los de sus provincias, y no falta media lista."""
    sumas = {q: sum(c[1] for _, p, c in todas if p == q) for q in pais}
    fallas = [f"C5 {q}: el país dice {grifos} grifos y las provincias suman {sumas[q]}" for q, (_, grifos) in pais.items() if sumas[q] != grifos]
    cuantas = sum(q == "diesel" for _, q, _ in todas)
    return fallas + ([f"C6 solo {cuantas} provincias con diésel; se esperan {PROVINCIAS_MINIMO} o más"] if cuantas < PROVINCIAS_MINIMO else [])


def reglas_combustibles(doc: dict) -> list[str]:
    todas = [(p["ubigeo"], q, c) for p in doc["provincias"] for q, c in p["precios"].items()]
    fallas = _provincias([p["ubigeo"] for p in doc["provincias"]]) + _cuentas(doc["pais"], todas)
    for donde, producto, cifras in [*todas, *(("PE", q, c) for q, c in doc["pais"].items())]:
        fallas += _precio(donde, producto, cifras)
    if _t(doc["registrosHasta"]) > _t(doc["leidoEn"]):
        fallas.append(f"C4 hay registros de {doc['registrosHasta']}, después de leer el archivo ({doc['leidoEn']})")
    return fallas


#: La regla de docs/tablero/glp-senal.md, escrita otra vez: si el programa la cambia, el documento deja de cumplir.
GLP_LIMITE = .25
#: (con provincias, con motivo, con «desde») de cada estado.
GLP_ESTADOS = {"bien": (True, False, False), "sin_historia": (False, False, True), "oculto": (False, True, False), "apagado": (False, False, False)}


def _glp_provincia(p: dict, pais: dict) -> list[str]:
    u, s, resto = p["habituales"], p["sin2"], pais["habituales"] - p["habituales"]
    puntos = s / u - ((pais["sin2"] - s) / resto if resto else 0)
    if (p["puntos"], p["posible"]) == (round(100 * puntos), puntos >= GLP_LIMITE):
        return []
    return [f"G1 {p['ubigeo']}: {s} de {u} da {100 * puntos:.1f} puntos, y dice {p['puntos']}, posible {p['posible']}"]


def _glp_estado(doc: dict) -> list[str]:
    trae = bool(doc["provincias"] and doc["pais"]), bool(doc["motivo"]), bool(doc["desde"])
    suelto = doc["estado"] != "bien" and (doc["provincias"] or doc["pais"])
    return [f"G2 «{doc['estado']}» con (provincias, motivo, desde) = {trae}"] if suelto or trae != GLP_ESTADOS[doc["estado"]] else []


def _glp_dias(doc: dict) -> list[str]:
    dias = [date.fromisoformat(d["dia"]) for d in doc["dias"]]
    fallas = [] if dias == [dias[0] + timedelta(k) for k in range(len(dias))] else ["G3 la historia no va día por día"]
    return fallas + [f"G3 {d['dia']}: hay posibles y no dice cuántas se juzgaron" for d in doc["dias"] if len(d["posibles"]) > (d["juzgadas"] or 0)]


def _glp_ultimo_dia(doc: dict) -> dict:
    """Cómo tiene que decir la historia su último día, según las provincias."""
    suyas = doc["provincias"]
    return {"dia": doc["datosHasta"], "juzgadas": len(suyas), "posibles": [p["ubigeo"] for p in suyas if p["posible"]]}


def _glp_provincias(doc: dict) -> list[str]:
    """Lo que solo se puede mirar con provincias: sus cuentas, la suma y el último día."""
    suyas, pais = doc["provincias"], doc["pais"]
    fallas = [f for p in suyas for f in _glp_provincia(p, pais)]
    if doc["dias"][-1:] != [_glp_ultimo_dia(doc)]:
        fallas.append("G4 el último día de la historia no dice lo mismo que las provincias")
    fallas += [f"G5 las provincias suman más «{k}» que el país" for k in ("habituales", "sin2") if sum(p[k] for p in suyas) > pais[k]]
    return fallas + [f"G7 provincia repetida: {c}" for c in _repetidos([p["ubigeo"] for p in suyas])]


#: (con motivo, con «reporte», con «desde», con «hasta», con kilómetros) de cada estado de la carretera.
GLP_VIA = {"cerrada": (False, True, True, False, True), "un_reporte": (False, True, True, False, True), "reabriendo": (False, True, False, True, True),
           "abierta": (False, True, False, False, False), "sin_datos": (True, False, False, False, False)}


def _glp_via_estado(via: dict) -> list[str]:
    trae = tuple(bool(via[k]) for k in ("motivo", "reporte", "desde", "hasta", "km"))
    fallas = [] if trae == GLP_VIA[via["estado"]] else [f"G8 carretera «{via['estado']}» con (motivo, reporte, desde, hasta, km) = {trae}"]
    return fallas + (["G8 carretera: nombra tramos y no dice sus kilómetros"] if via["tramos"] and not via["km"] else [])


def _glp_via(doc: dict) -> list[str]:
    """La carretera: cada estado con lo suyo, y ninguna fecha después del último reporte."""
    if "via" not in doc:
        return []
    via, apagada = doc["via"], ["G8 apagada, y trae la carretera"] if doc["estado"] == "apagado" else []
    cuando = [(r["dia"], r["turno"]) for r in (via["desde"], via["hasta"], via["reporte"]) if r]
    al_reves = cuando != sorted(cuando) or (via["km"] or []) != sorted(via["km"] or [])
    return apagada + _glp_via_estado(via) + ([f"G9 carretera: fechas {cuando} o kilómetros {via['km']} al revés"] if al_reves else [])


def reglas_glp(doc: dict) -> list[str]:
    fallas = _glp_estado(doc) + _glp_dias(doc) + _glp_via(doc)
    if doc["pais"] and doc["provincias"]:
        fallas += _glp_provincias(doc)
    if doc["leidoEn"] and (doc["datosHasta"] or "") > f"{_t(doc['leidoEn']).astimezone(LIMA):%Y-%m-%d}":
        fallas.append(f"G6 datos del {doc['datosHasta']} en una lectura del {doc['leidoEn']}")
    return fallas


REGLAS = {"externo": reglas_externo, "interno": reglas_interno, "prospectiva": reglas_prospectiva, "tormentas": reglas_tormentas,
          "radar": reglas_radar,
          "dengue": reglas_dengue, "dengue-resumen": reglas_dengue_resumen,
          "combustibles-precios": reglas_combustibles, "glp-senal": reglas_glp}


def validar(tipo: str, doc: dict) -> list[str]:
    esquema = json.loads((AQUI / f"{tipo}.schema.json").read_text(encoding="utf-8"))
    errores = sorted(Draft202012Validator(esquema).iter_errors(doc), key=lambda e: list(map(str, e.absolute_path)))
    if errores:
        return [f"ESQUEMA {'/'.join(map(str, e.absolute_path)) or '(raíz)'}: {e.message[:200]}" for e in errores]
    return REGLAS[tipo](doc)


def _buscar(doc: dict, lista: str, **campos) -> dict:
    return next(x for x in doc[lista] if all(x.get(k) == v for k, v in campos.items()))


def _de(doc: dict, ubigeo: str, producto: str) -> list:
    return _buscar(doc, "provincias", ubigeo=ubigeo)["precios"][producto]


def _corta(doc: dict) -> None:
    """El archivo de precios, cortado en la provincia 145, con las cuentas del país hechas sobre lo que llegó."""
    doc["provincias"] = doc["provincias"][:145]
    for q, cifras in doc["pais"].items():
        cifras[1] = sum(p["precios"][q][1] for p in doc["provincias"] if q in p["precios"])


def _repite(doc: dict) -> None:
    """Una provincia dos veces, con las cuentas del país hechas sobre las dos: solo la delata su código."""
    doc["provincias"].append(doc["provincias"][0])
    for q, cifras in doc["provincias"][0]["precios"].items():
        doc["pais"][q][1] += cifras[1]


def _pinta(m: dict, valor: int) -> None:
    """Cambia la primera celda de una malla, que cae en el mar: ninguna capital de distrito la mira."""
    pares = base64.b64decode(m["datos"])
    m["datos"] = base64.b64encode(bytes((valor, 1, pares[0], pares[1] - 1)) + pares[2:]).decode()


def _mueve(hora: str, minutos: int) -> str:
    return f"{_t(hora) + timedelta(minutes=minutos):%Y-%m-%dT%H:%M:%SZ}"


#: (documento, daño, regla que debe fallar). Una fila por regla: si se quita la regla, su fila lo delata.
#: La carretera como la dio el MTC el 31 de diciembre de 2026.
VIA = {"estado": "cerrada", "motivo": None, "reporte": {"dia": "2026-12-31", "turno": "dia"}, "desde": {"dia": "2026-12-25", "turno": "dia"}, "hasta": None,
       "tramos": ["Atico - Ocoña"], "km": [709, 782]}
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
    ("radar", lambda d: d["radares"][1].update(venceEn=_mueve(d["radares"][1]["venceEn"], -60)), "R1"),
    ("radar", lambda d: d.update(generadoEn=_mueve(d["generadoEn"], -60)), "R1"),
    ("radar", lambda d: d["radares"][0]["malla"].update(filas=269), "R2"),
    ("radar", lambda d: d["radares"][0]["ciudad"].update(lluvia=None), "R3"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["fuerte"].update(yaLlueve=True, entre=None), "R4"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["fuerte"].update(entre=None), "R9"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["fuerte"].update(entre=[d["generadoEn"]] * 2), "R9"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["fuerte"].update(entre=[_mueve(d["radares"][0]["imagen"], -5), d["radares"][0]["venceEn"]]), "R9"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["p"].update(fuerte=[40]), "R5"),
    ("radar", lambda d: d["radares"][0].update(distritosVistos=1), "R6"),
    ("radar", lambda d: d["radares"][0].update(distritosSinSaber=[0, 0, 0, d["radares"][0]["distritosVistos"]]), "R6"),
    ("radar", lambda d: d["radares"][0]["distritosSinSaber"].reverse(), "R6"),
    ("radar", lambda d: d["radares"][0]["manchas"].reverse(), "R11"),
    ("radar", lambda d: d["radares"].append(d["radares"][0]), "R7"),
    ("radar", lambda d: d["ultimas"].pop("LIM"), "R10"),
    ("radar", lambda d: d["sinComprobar"].append("LIM"), "R12"),
    ("radar", lambda d: d["radares"].clear(), "R13"),
    ("radar", lambda d: d.pop("sinComprobar"), "ESQUEMA"),
    ("radar", lambda d: d.update(venceEn=d["radares"][1]["venceEn"]), "R8"),
    ("radar", lambda d: d["radares"][0]["ciudad"]["p"].update(fuerte=[42]), "ESQUEMA"),
    ("radar", lambda d: d["radares"][0].update(sede="una"), "ESQUEMA"),
    ("tormentas", lambda d: d["lluvia"].update(filas=499), "T1"),
    ("tormentas", lambda d: d["ventanas"][3]["malla"].update(norte=0), "T1"),
    ("tormentas", lambda d: d["ventanas"][2].update(ventana=4), "T2"),
    ("tormentas", lambda d: d["imagen"].update(hora="2027-01-04T11:40:00Z"), "T2"),
    ("tormentas", lambda d: d.update(venceEn=d["ventanas"][1]["hasta"]), "T3"),
    ("tormentas", lambda d: d.update(generadoEn=d["ventanas"][0]["hasta"]), "T4"),
    ("tormentas", lambda d: d["distritos"].append(d["distritos"][0]), "T5"),
    ("tormentas", lambda d: d["distritos"][0]["p"].__setitem__(3, 95), "T6"),
    ("tormentas", lambda d: d["tormentas"][0]["futuro"].reverse(), "T7"),
    ("tormentas", lambda d: d.update(tormentasVistas=0), "T8"),
    ("tormentas", lambda d: d["distritos"].pop(), "T9"),
    ("tormentas", lambda d: d["capitales"]["24"]["sinDato"].update({"34": 3}), "T10"),
    ("tormentas", lambda d: _pinta(d["ventanas"][2]["malla"], 120), "T1"),
    ("tormentas", lambda d: d.update(generadoEn=_mueve(d["imagen"]["hora"], -1)), "T4"),
    ("tormentas", lambda d: d.update(sedes=[]), "ESQUEMA"),
    ("dengue", lambda d: d["alto"][0]["anteriores4"].update(casos=4), "D1"),
    ("dengue", lambda d: d["otros"][0].update(esperado=99999), "D2"),
    ("dengue", lambda d: d["otros"][0].update(codigo=d["alto"][0]["codigo"]), "D3"),
    ("dengue", lambda d: d.update(corte="2027-01-05"), "D4"),
    ("dengue", lambda d: d.pop("nota"), "ESQUEMA"),
    ("dengue", lambda d: d["entra"][0].update(casos=3), "ESQUEMA"),
    ("dengue-resumen", lambda d: d["entra"].update(total=1), "D5"),
    ("dengue-resumen", lambda d: d.pop("nota"), "ESQUEMA"),
    ("combustibles-precios", _repite, "C1"),
    ("combustibles-precios", lambda d: d["provincias"][0].update(ubigeo="2601"), "C1"),
    ("combustibles-precios", lambda d: d["pais"].update(diesel=[2.135, d["pais"]["diesel"][1]]), "C2"),
    ("combustibles-precios", lambda d: _de(d, "0101", "diesel").__setitem__(0, 24.51), "C3"),
    ("combustibles-precios", lambda d: d.update(leidoEn="2026-12-30T03:58:34Z"), "C4"),
    ("combustibles-precios", lambda d: _de(d, "0101", "diesel").__setitem__(1, 13), "C5"),
    ("combustibles-precios", _corta, "C6"),
    ("combustibles-precios", lambda d: _buscar(d, "provincias", ubigeo="0101")["precios"].update(diesel=[22.91, 1]), "ESQUEMA"),  # un solo grifo
    ("combustibles-precios", lambda d: _buscar(d, "provincias", ubigeo="0101")["precios"].update(diesel=[22.91, 10, 22.7, 24.5]), "ESQUEMA"),  # el más barato de diez
    ("combustibles-precios", lambda d: d["provincias"][0].update(ruc="20100000000"), "ESQUEMA"),
    ("glp-senal", lambda d: _buscar(d, "provincias", ubigeo="0218").update(puntos=30), "G1"),
    ("glp-senal", lambda d: (_buscar(d, "provincias", ubigeo="2301").update(posible=False), d["dias"][-1]["posibles"].remove("2301")), "G1"),
    ("glp-senal", lambda d: d.update(estado="oculto", motivo="cortado"), "G2"),
    ("glp-senal", lambda d: d.update(motivo="cortado"), "G2"),
    ("glp-senal", lambda d: d.update(estado="sin_historia", provincias=[], pais=None), "G2"),
    ("glp-senal", lambda d: d["dias"].pop(3), "G3"),
    ("glp-senal", lambda d: d["dias"][0].update(juzgadas=None, posibles=["0401"]), "G3"),
    ("glp-senal", lambda d: d["dias"][-1].update(posibles=[]), "G4"),
    ("glp-senal", lambda d: d.update(datosHasta="2026-12-28"), "G4"),
    ("glp-senal", lambda d: d["provincias"].append(_buscar(d, "provincias", ubigeo="1501") | {"ubigeo": "1502"}) or d["dias"][-1].update(juzgadas=14), "G5"),
    ("glp-senal", lambda d: d.update(leidoEn="2026-12-29T04:59:00Z"), "G6"),
    ("glp-senal", lambda d: d["provincias"].append(d["provincias"][0]) or d["dias"][-1].update(juzgadas=14), "G7"),
    ("glp-senal", lambda d: d["provincias"][0].update(habituales=11), "ESQUEMA"),
    ("glp-senal", lambda d: d["provincias"][0].update(ruc="0"), "ESQUEMA"),
    ("glp-senal", lambda d: d["dias"][0].update(juzgadas=0), "ESQUEMA"),
    ("glp-senal", lambda d: d.pop("nota"), "ESQUEMA"),
    ("glp-senal", lambda d: d.update(via=VIA | {"estado": "abierta"}), "G8"),  # «abierta» con sus cierres adentro
    ("glp-senal", lambda d: d.update(via=VIA | {"motivo": "no_llego"}), "G8"),
    ("glp-senal", lambda d: d.update(via=VIA | {"estado": "sin_datos", "motivo": "no_llego", "reporte": None, "desde": None, "km": None}), "G8"),
    ("glp-senal", lambda d: d.update(via=VIA | {"reporte": {"dia": "2026-12-24", "turno": "noche"}}), "G9"),
    ("glp-senal", lambda d: d.update(via=VIA | {"km": [782, 709]}), "G9"),
    ("glp-senal", lambda d: d.update(via=VIA | {"estado": "sin gas"}), "ESQUEMA"),
    ("glp-senal", lambda d: d.update(via=VIA | {"codigo": "VIALES-007196"}), "ESQUEMA"),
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
