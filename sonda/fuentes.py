"""Sonda de una vez: de cada fuente del Tablero y del sitio, qué edición hay y de cuándo es. Solo fechas y conteos, sin cifras."""
import json, re, sys, collections, urllib.request
from email.utils import parsedate_to_datetime

T = sys.argv[1]
SITIO = "https://enso-peru.pages.dev/"
UA = {"User-Agent": "observatorio-enso-peru/1.0 (+https://enso-peru.pages.dev/)", "Cache-Control": "no-cache"}


def p(etiqueta, x):
    print(etiqueta + "|" + (x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)))


def pide(url, metodo="GET", t=40):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA, method=metodo), timeout=t) as r:
            return r.status, dict(r.headers), r.read()
    except Exception as e:  # la sonda anota la falla y sigue
        return getattr(e, "code", 0), {}, str(e).encode()


def tablero():
    d = json.load(open(f"{T}/externo.json"))
    por = collections.defaultdict(list)
    for i in d["indicadores"]:
        por[i["id"].split(":")[0], i.get("fuente") or i.get("fuenteId")].append(i)
    p("DOC", {"generadoEn": d["generadoEn"], "corte": d["corte"], "claves": sorted(d["indicadores"][0])})
    for f in d["fuentes"]:
        p("FUENTE", {k: f[k] for k in ("id", "institucion", "producto", "url", "clase", "estado", "datosHasta", "maxAtrasoHoras", "censo", "detalle")})
    for (fam, fuente), l in sorted(por.items(), key=str):
        h = sorted(x["datosHasta"] for x in l if x.get("datosHasta"))
        p("FAMILIA", {"familia": fam, "fuente": fuente, "nombre": l[0]["nombre"][:90], "n": len(l), "estados": collections.Counter(x["estado"] for x in l),
                      "desde": h[0] if h else None, "hasta": h[-1] if h else None})
    r = json.load(open(f"{T}/reporte.json"))
    p("REPORTE", r)
    e = json.load(open(f"{T}/estado.json"))
    p("ESTADO", {k: (len(v) if hasattr(v, "__len__") else v) for k, v in e.items()})


def sitio():
    for r in ("data/dashboard.json", "data/sources.json", "data/news/feeds.json", "data/feed.json", "data/run-report.json", "data/degraded.json",
              "data/manual-needed.json", "data/boletin.json", "data/catalogo.json"):
        c, h, b = pide(SITIO + r)
        p("SITIO", {"ruta": r, "http": c, "kB": len(b) // 1000, "modificado": h.get("Last-Modified")})
        try:
            d = json.loads(b)
        except ValueError:
            continue
        if r.endswith("dashboard.json"):
            p("FRESCO", d.get("freshness"))
        elif r.endswith("sources.json"):
            for s in d["sources"]:
                p("SALUD", {k: s.get(k) for k in ("id", "status", "channel", "retrievedAt", "observed", "latest", "sloDays", "url") if s.get(k) is not None})
        elif r.endswith("feeds.json"):
            for f in d["feeds"]:
                p("FEED", {k: v for k, v in f.items() if k in ("id", "active", "ok", "items", "latest", "newest", "staleDays", "error", "channel", "status", "lastItem", "days") and v is not None})
        elif r.endswith("feed.json"):
            for g in d["groups"]:
                s = collections.defaultdict(list)
                for i in g["items"]:
                    s[i.get("source")].append(i)
                for k, l in s.items():
                    p("GRUPO", {"grupo": g["id"], "fuente": k, "n": len(l), "claves": sorted(l[0])[:30], "ultimo": max(str(x.get("published") or x.get("date") or "") for x in l),
                                "vigencias": sorted({f"{(x.get('valid') or {}).get('from')}..{(x.get('valid') or {}).get('until') or (x.get('valid') or {}).get('to')}" for x in l})[-6:]})
                if g["id"] == "alertas":
                    for i in g["items"]:
                        p("ALERTA", {"s": i.get("source"), "t": str(i.get("title"))[:110], "l": i.get("level"), "v": i.get("valid"), "pub": i.get("published")})
        elif r.endswith(("run-report.json", "degraded.json", "manual-needed.json")):
            p("CUERPO", d)
        elif r.endswith("boletin.json"):
            p("BOLETIN", {k: v for k, v in d.items() if isinstance(v, (str, int, bool))})


def ritmos():
    """Fechas de subida de ediciones pasadas: el ritmo medido, no el supuesto."""
    c, _, b = pide("https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-vias-mtc/vias_mtc_reportes.csv")
    for l in b.decode().splitlines()[1:]:
        rep, url = l.split(",")[:2]
        c, h, _ = pide(url, "HEAD")
        p("MTC", {"reporte": rep, "subido": h.get("Last-Modified"), "http": c})
    for u in ("https://www.gob.pe/institucion/mtc/informes-publicaciones/2826745-reportes-diarios-diurnos",
              "https://www.gob.pe/institucion/mtc/informes-publicaciones/3449434-reportes-diarios-nocturno"):
        c, h, b = pide(u)
        for x in sorted(set(re.findall(r"https://cdn\.www\.gob\.pe/uploads/document/file/\d+/[\w.-]+", b.decode("utf-8", "replace")))):
            c, h, _ = pide(x, "HEAD")
            p("MTCPAG", {"pagina": u.rsplit("/", 1)[1], "archivo": x.rsplit("/", 1)[1], "subido": h.get("Last-Modified")})
    ows = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json"
    for capa in ("g_acti_quebrada:view_av_activ_qdra", "g_dbphisis:aviso_hidro_pub", "g_prono_pp_24h:view_aviso24h", "g_umbrales:umbrales_precipitacion",
                 "g_09_03:09_03_999_03_001_513_0000_00_00", "g_dbphisis:reservorios"):
        c, h, b = pide(f"{ows}&typeName={capa}&maxFeatures=3000")
        try:
            fs = json.loads(b)["features"]
        except Exception:
            p("CAPA", {"capa": capa, "http": c, "cuerpo": b[:150].decode("utf-8", "replace")}); continue
        fechas = collections.defaultdict(collections.Counter)
        for f in fs:
            for k, v in f["properties"].items():
                if isinstance(v, str) and re.match(r"\d{4}-\d\d-\d\d|\d\d/\d\d/\d{4}", v):
                    fechas[k][v[:16]] += 1
        p("CAPA", {"capa": capa, "n": len(fs), "campos": sorted(fs[0]["properties"]) if fs else [], "fechas": {k: sorted(v.items())[-4:] for k, v in fechas.items()}})


for paso in (tablero, sitio, ritmos):
    try:
        paso()
    except Exception as e:
        p("FALLA", f"{paso.__name__}: {type(e).__name__}: {e}")
