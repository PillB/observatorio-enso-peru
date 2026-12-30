"""Carga en el tablero estratégico un juego de datos INVENTADOS, por la API y con ``demo: true``.

Sirve para mostrar las pantallas llenas antes de tener datos reales. Son diez agencias ``DEMO-…`` con dos cortes, el de
ayer y el de hoy, relativos a la hora de carga. Ningún dato describe una agencia, una persona ni una emergencia real:
la fuente de cada hecho dice «Dato inventado». Un solo reporte nace vencido, para que se vea cómo se rotula.

Uso (la contraseña va en el entorno, no en la orden, para que no quede en el historial):
    TABLERO_DEMO_CLAVE=… python -m tools.tablero_demo --url https://… --usuario demo1

La cuenta necesita los roles que escriben los nueve tipos: ``canales, mantenimiento, personas, seguridad,
gestion_riesgo, seguimiento``. Se puede repetir: agrega revisiones nuevas con la hora de esa carga. Sale con 0 si cargó
todo, 2 si falta algo para empezar (contraseña, permisos o modo) y 3 si la API rechazó los datos.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

INVENTADO = "Dato inventado"
LLAVE = {"salud_personal": ("departamento",), "equipo_seguridad": ("departamento", "funcion", "turno")}  # los demás, por sede
AYER = 25  # horas: ya valía hace 24, que es lo que compara GET /api/tablero/ayer

# código, distrito, lat, lon, clientes por día, respaldo
SEDES = [
    ("DEMO-01", "200101", -5.194, -80.633, 900, "DEMO-02"), ("DEMO-02", "200601", -4.904, -80.687, 600, "DEMO-01"),
    ("DEMO-03", "200401", -5.096, -80.162, 350, "DEMO-01"), ("DEMO-04", "200501", -5.089, -81.114, 420, "DEMO-02"),
    ("DEMO-05", "140101", -6.771, -79.841, 750, None), ("DEMO-06", "240101", -3.567, -80.452, 380, None),
    ("DEMO-07", "130101", -8.112, -79.029, 820, None), ("DEMO-08", "150101", -12.046, -77.043, 1100, "DEMO-09"),
    ("DEMO-09", "150132", -11.985, -77.005, 980, "DEMO-08"), ("DEMO-10", "040101", -16.399, -71.537, 640, None),
]

# código: estado, causas, clientes sin atender, cajeros caídos, horas hasta reabrir, quién la atiende
CONTINUIDAD_AYER = {"DEMO-03": ("cerrada", ["agua", "acceso"], 350, 1, 30, "DEMO-01")}
CONTINUIDAD_HOY = {
    "DEMO-02": ("cerrada", ["agua", "sanitario"], 600, 2, 48, "DEMO-01"),
    "DEMO-03": ("cerrada", ["agua", "acceso"], 350, 1, 24, "DEMO-02"),  # la que la atiende también cerró: no cuadra
    "DEMO-04": ("restringida", ["energia"], 120, 1, 8, None),
}
# código: daño, sistemas, reparación, días hasta terminar
INFRAESTRUCTURA = {
    "DEMO-01": ("sin_dano", [], "no_aplica", None),  # la inspección la halló crítica: no cuadra
    "DEMO-02": ("severo", ["electrico", "agua_desague", "boveda"], "en_curso", 3),
    "DEMO-03": ("moderado", ["agua_desague", "techo"], "sin_iniciar", 6), "DEMO-04": ("leve", ["electrico"], "en_curso", 1),
}
# departamento: dotación, enfermos, internados, críticos, ausentes, con la vivienda afectada («menos de 5» es None)
SALUD = {
    "20": (180, 14, None, 0, 26, 19), "14": (95, 6, 0, 0, 8, 5), "24": (40, 0, 0, 0, 5, 7),
    "13": (110, 5, 0, 0, 7, None), "15": (900, 21, None, 0, 34, 0), "04": (120, 0, 0, 0, 0, 0),
}
# departamento, función, turno: requeridos, disponibles, afectados, reserva, sistemas caídos
EQUIPO = {
    ("20", "brigada", "dia"): (8, 5, 2, 1, []), ("20", "vigilancia", "noche"): (12, 11, 1, 2, ["alarmas"]),
    ("14", "vigilancia", "dia"): (6, 6, 0, 1, []), ("24", "vigilancia", "dia"): (4, 3, 1, 0, ["radio"]),
    ("13", "supervision", "unico"): (3, 3, 0, 1, []), ("15", "monitoreo", "noche"): (6, 6, 0, 2, []),
    ("15", "gestion_riesgo", "unico"): (5, 5, 0, 1, []), ("04", "vigilancia", "dia"): (4, 4, 0, 1, []),
}
# código: acceso, causas, quién lo vio
ENTORNO = {
    "DEMO-01": ("isla", ["inundacion", "desague"], "vigilante"),  # abierta, pero nadie puede llegar: no cuadra
    "DEMO-02": ("isla", ["inundacion"], "brigada"), "DEMO-03": ("parcial", ["via_cortada"], "regional"), "DEMO-06": ("parcial", ["inundacion"], "vigilante"),
}
VENCIDO = ("entorno", "DEMO-10", 9)  # su plazo es de 6 horas
# código: hace cuántos días, resultado, necesidades abiertas (las demás, conformes hace 20 días)
INSPECCION = {"DEMO-01": (1, "critica", 4), "DEMO-02": (1, "critica", 6), "DEMO-04": (3, "observada", 2), "DEMO-05": (8, "conforme", 0), "DEMO-08": (12, "conforme", 0)}
# clave: medida, plazo, área, estado, días hasta que vence, sedes
MEDIDAS = {
    "demo-1": ("Llevar motobombas a DEMO-02", "corto", "mantenimiento", "en_curso", 1, ["DEMO-02"]),
    "demo-2": ("Buscar otro respaldo para DEMO-03", "corto", "canales", "propuesta", 0, ["DEMO-03"]),
    "demo-3": ("Repelente y fumigación en las agencias de Piura", "corto", "personas", "aprobada", 2, ["DEMO-01", "DEMO-02"]),
    "demo-4": ("Turnos de relevo para la brigada del norte", "mediano", "seguridad", "en_curso", 14, []),
    "demo-5": ("Elevar los tableros eléctricos de las agencias inundables", "largo", "mantenimiento", "propuesta", 90, []),
}
# clave: tema, lugar, hecho, cifra, unidad, nivel, horas desde el corte (None: el cierre de ayer)
HECHOS = {
    "demo-fallecidos": ("impacto", ("nacional", "PE", "Perú"), "Fallecidos por las lluvias al cierre de ayer (ejemplo)", 3, "personas", None, None),
    "demo-agua": ("agua", ("distrito", "200101", "Piura"), "Corte de agua potable en todo el distrito (ejemplo)", None, None, None, 3),
    "demo-via": ("transporte", ("provincia", "2004", "Morropón"), "Vía cerrada por un huaico (ejemplo)", 1, "tramo cerrado", None, 5),
    "demo-camas": ("salud", ("departamento", "20", "Piura"), "Camas de hospitalización libres (ejemplo)", 42, "camas", None, 4),
    "demo-alimentos": ("alimentos", ("departamento", "24", "Tumbes"), "Faltan alimentos frescos en los mercados (ejemplo)", None, None, None, 6),
}


class Rechazo(Exception):
    """La API no aceptó un pedido. El texto es el de la API: no repite lo enviado."""


def _z(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _dia(t: datetime) -> str:
    return (t - timedelta(hours=5)).strftime("%Y-%m-%d")  # el Perú no tiene horario de verano


def _de_sede(ahora: datetime, corte: datetime, continuidad: dict) -> dict[str, list[dict]]:
    def cont(s):
        estado, causas, clientes, cajeros, horas, atiende = continuidad.get(s, ("abierta", [], 0, 0, None, None))
        return {"sede": s, "estado": estado, "causas": causas, "clientesImpactados": clientes, "cajerosSinServicio": cajeros,
                "reaperturaEstimada": horas and _z(ahora + timedelta(hours=horas)), "atiendeEn": atiende}

    def infra(s):
        dano, sistemas, avance, dias = INFRAESTRUCTURA.get(s, ("sin_dano", [], "no_aplica", None))
        return {"sede": s, "dano": dano, "sistemas": sistemas, "avance": avance, "terminoEstimado": dias and _dia(corte + timedelta(days=dias))}

    def entorno(s):
        acceso, causas, quien = ENTORNO.get(s, ("libre", [], "vigilante"))
        return {"sede": s, "acceso": acceso, "causas": causas, "verificadoPor": quien}

    return {t: [f(s[0]) for s in SEDES] for t, f in (("continuidad", cont), ("infraestructura", infra), ("entorno", entorno))}


def _de_departamento() -> dict[str, list[dict]]:
    conteos = ("dotacion", "enfermos", "internados", "criticos", "ausentes", "viviendasAfectadas")
    puestos = ("requerido", "disponible", "afectado", "reserva", "sistemasCaidos")
    return {
        "salud_personal": [{"departamento": d, **dict(zip(conteos, v, strict=True)), "suprimido": None in v,
                            "suprimidos": [c for c, n in zip(conteos, v, strict=True) if n is None]} for d, v in SALUD.items()],
        "equipo_seguridad": [{"departamento": d, "funcion": f, "turno": t, **dict(zip(puestos, v, strict=True))} for (d, f, t), v in EQUIPO.items()],
    }


def _inspecciones(ayer: datetime) -> list[dict]:
    visitas = {s[0]: INSPECCION.get(s[0], (20, "conforme", 0)) for s in SEDES}
    return [{"sede": s, "fecha": _dia(ayer - timedelta(days=d - 1)), "resultado": r, "pendientes": n, "vence": _dia(ayer + timedelta(days=31 - d))}
            for s, (d, r, n) in visitas.items()]


def _sueltos(ahora: datetime) -> dict[str, list[dict]]:
    cierre_de_ayer = datetime.fromisoformat(f"{_dia(ahora)}T04:59:00+00:00")  # 23:59 de Lima
    medidas = [{"clave": k, "titulo": t, "plazo": p, "area": a, "estado": e, "vence": _dia(ahora + timedelta(days=d)), "sedes": s}
               for k, (t, p, a, e, d, s) in MEDIDAS.items()]
    hechos = []
    for k, (tema, (nivel, codigo, nombre), hecho, valor, unidad, rango, horas) in HECHOS.items():
        corte = cierre_de_ayer if horas is None else ahora - timedelta(hours=horas)
        hechos.append({"clave": k, "corte": _z(corte), "dimension": tema, "ambito": {"nivel": nivel, "codigo": codigo, "nombre": nombre}, "hecho": hecho,
                       "valor": valor, "unidad": unidad, "rango": rango, "fuente": INVENTADO, "fuenteClase": "otra", "confirmacion": "por_confirmar",
                       "detalle": None, "inicio": None, "situacion": "en_curso", "danos": None, "referencia": None, "enlace": None, "vigenteHasta": _z(ahora + timedelta(hours=36))})
    return {"medida": medidas, "registro_externo": hechos}


def _catalogo() -> list[dict]:
    umbral = {"estacion": "EST-DEMO-1", "caudalAlerta": 1300, "caudalDesborde": 3800, "unidad": "m3/s", "confirmadoPor": None}
    return [{"sede": s, "nombre": f"Agencia de ejemplo {i}", "clase": "agencia", "ubigeo": u, "lat": lat, "lon": lon, "clientesDia": n,
             "respaldo": r, "activa": True, "umbralRio": umbral if s == "DEMO-02" else None} for i, (s, u, lat, lon, n, r) in enumerate(SEDES, 1)]


def envios(ahora: datetime) -> list[tuple[str, list[dict]]]:
    """[(tipo, filas)] en el orden de carga: el catálogo, el corte de ayer y el de hoy. ``clave`` solo va en los tipos libres."""
    ayer, hoy = ahora - timedelta(hours=AYER), ahora - timedelta(hours=1)
    salida = [("sede", _catalogo(), hoy), ("inspeccion", _inspecciones(ayer), ayer)]
    for corte, continuidad in ((ayer, CONTINUIDAD_AYER), (hoy, CONTINUIDAD_HOY)):
        salida += [(t, filas, corte) for t, filas in {**_de_sede(ahora, corte, continuidad), **_de_departamento()}.items()]
    salida += [(t, filas, hoy) for t, filas in _sueltos(ahora).items()]
    cargas = [(t, [{"nota": "", "corte": _z(c), **f} for f in filas]) for t, filas, c in salida]
    tipo, sede, horas = VENCIDO
    ultima = [f for t, filas in cargas if t == tipo for f in filas if f["sede"] == sede][-1]
    ultima["corte"] = _z(ahora - timedelta(hours=horas))
    return cargas


class _SinDesvios(urllib.request.HTTPRedirectHandler):
    """urllib seguiría la redirección con la cookie puesta, también hacia otro sitio. Aquí es un error."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Rechazo(f"el sitio redirige a {urlsplit(newurl).netloc}. Si tiene Cloudflare Access delante, cargue los datos antes de activarlo")


_ABRE = urllib.request.build_opener(_SinDesvios)


class Api:
    """La API del tablero con la sesión en la mano. La cookie es ``__Host-``: urllib no la guardaría en http local."""

    def __init__(self, url: str):
        partes = urlsplit(url)
        if partes.scheme != "https" and partes.hostname not in ("localhost", "127.0.0.1"):
            raise ValueError("la dirección debe empezar con https://: la contraseña viaja en el pedido")
        self.base, self.cookie = f"{partes.scheme}://{partes.netloc}", None

    def pide(self, ruta: str, cuerpo: dict | None = None) -> dict:
        cab = {"Origin": self.base, "User-Agent": "tablero-demo", **({"Cookie": self.cookie} if self.cookie else {})}
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        if datos:
            cab["Content-Type"] = "application/json"
        try:
            with _ABRE.open(urllib.request.Request(f"{self.base}/api/tablero/{ruta}", datos, cab), timeout=30) as r:
                if r.headers.get("Set-Cookie"):
                    self.cookie = r.headers["Set-Cookie"].split(";")[0]
                return _json(r.read(), ruta)
        except urllib.error.HTTPError as e:
            raise Rechazo(f"{ruta}: HTTP {e.code}. {_motivo(e.read())}") from None


def _json(crudo: bytes, ruta: str) -> dict:
    try:
        return json.loads(crudo)
    except ValueError:
        raise Rechazo(f"{ruta}: la respuesta no es de la API del tablero. Revise la dirección") from None


def _motivo(crudo: bytes) -> str:
    try:
        d = json.loads(crudo)
    except ValueError:
        return "La respuesta no es de la API del tablero."
    return " ".join([str(d.get("error", "")), *(f"[fila {f.get('fila')}, {f.get('campo')}: {f.get('mensaje')}]" for f in d.get("fallas", []))])


def cargar(api: Api, cargas: list[tuple[str, list[dict]]]) -> int:
    """Envía cada carga como un lote sobre la revisión vigente. Devuelve cuántas filas entraron."""
    total = 0
    for tipo, filas in cargas:
        vigentes = {r["id"]: r["rev"] for r in api.pide(f"registros?tipo={tipo}&demo=1")["registros"]}
        lote = []
        for f in filas:
            registro = {k: v for k, v in f.items() if k != "clave"}
            llave = f.get("clave") or ":".join(f[k] for k in LLAVE.get(tipo, ("sede",)))
            lote.append({"expectedRev": vigentes.get(f"{tipo}:{llave}", 0), "registro": registro, "revisado": True, **({"clave": f["clave"]} if "clave" in f else {})})
        total += api.pide("registros/lote", {"tipo": tipo, "demo": True, "filas": lote})["guardadas"]
    return total


def _impedimento(yo: dict) -> str | None:
    if yo["modo"] != "demo":
        return "el tablero trabaja con datos reales: aquí no se cargan datos inventados"
    faltan = sorted({t for t, _ in envios(datetime.now(timezone.utc))} - set(yo["escribir"]))
    return f"la cuenta no puede escribir {', '.join(faltan)}" if faltan else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True, help="dirección del sitio, sin la ruta")
    ap.add_argument("--usuario", required=True)
    a = ap.parse_args(argv)
    clave = os.environ.get("TABLERO_DEMO_CLAVE")
    try:
        if not clave:
            raise ValueError("falta la contraseña en TABLERO_DEMO_CLAVE")
        api = Api(a.url)
        api.pide("login", {"username": a.usuario, "password": clave})
        if no := _impedimento(api.pide("me")):
            raise ValueError(no)
    except (ValueError, Rechazo, OSError) as e:
        print(f"ERROR: {e}.", file=sys.stderr)
        return 2
    try:
        n = cargar(api, envios(datetime.now(timezone.utc)))
    except (Rechazo, OSError) as e:
        print(f"ERROR: {e}. Lo ya cargado queda; se puede repetir la orden.", file=sys.stderr)
        return 3
    print(f"Se cargaron {n} registros inventados. Abra {api.base}/tablero/ para verlos.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
