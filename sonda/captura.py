"""Captura de respuestas públicas para pruebas: el sitio y las capas de avisos en el mismo momento."""
import base64, lzma, json, urllib.request, sys
UA = {"User-Agent": "observatorio-enso-peru/1.0 (+https://enso-peru.pages.dev/)", "Cache-Control": "no-cache"}
O = "https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json"
A = ("https://idesep.senamhi.gob.pe/geoserver/g_aviso/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=g_aviso:view_aviso"
     "&outputFormat=application/json&viewparams=qry:{}_1_{}&propertyName=nro_aviso,nro_mapa,nivel,fecha_emi,fech_ini,fech_fin,cod_fen,pub&cql_filter=cod_even%3C%3E13")
U = {"feed": "https://enso-peru.pages.dev/data/feed.json", "publico": "https://enso-peru.pages.dev/api/tablero/publico",
     "hidro": O + "&typeName=g_dbphisis:aviso_hidro_pub",
     "hidro-corto": O + "&typeName=g_dbphisis:aviso_hidro_pub&propertyName=num_aviso,nivel,fecha_hora",
     **{f"aviso-{n}": A.format(n, 2026) for n in range(545, 552)}, **{f"aviso-2027-{n}": A.format(n, 2027) for n in (1, 2)}}
for k, u in U.items():
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            c, b = r.status, r.read()
    except Exception as e:
        c, b = getattr(e, "code", 0), str(e).encode()
    t = base64.b64encode(lzma.compress(b, preset=9)).decode()
    print(f"CAP|{k}|{c}|{len(b)}|{len(t)}")
    for i in range(0, len(t), 6000):
        print(f"B64|{k}|{t[i:i+6000]}")
