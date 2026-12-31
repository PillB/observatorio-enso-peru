"""BORRADOR sin pruebas ni conexión con nada. Recorte del Perú de los archivos zarr públicos de NASA POWER en AWS (CC BY 4.0).

Uso: ``python cultivos_nasa.py merra2|geosit|imerg CARPETA``. Necesita ``numcodecs`` y ``requests``, y numcodecs no está en los requisitos.
Trampas de cada archivo: ``docs/tablero/cadenas/cultivos.md``.
"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, requests
from numcodecs import get_codec
S="https://nasa-power.s3.us-west-2.amazonaws.com/"
CAJA=(-18.6,0.3,-81.6,-68.4)  # lat0, lat1, lon0, lon1
ses=requests.Session(); ses.mount("https://",requests.adapters.HTTPAdapter(pool_maxsize=16,max_retries=4))
def trae(u):
    r=ses.get(S+u,timeout=60)
    if r.status_code in (403,404): return None
    r.raise_for_status(); return r.content
def arreglo(z,meta,v,sel):
    a=meta[v+"/.zarray"]; cod=get_codec(a["compressor"]); ch,sh=a["chunks"],a["shape"]; dt=np.dtype(a["dtype"])
    assert a["order"]=="C"; fil=[get_codec(f) for f in a.get("filters") or []][::-1]
    out=np.full([s.stop-s.start for s in sel],np.nan if dt.kind=="f" else 0,dt)
    import itertools
    idx=list(itertools.product(*[range(s.start//c,(s.stop-1)//c+1) for s,c in zip(sel,ch)])); falta=[]
    def uno(i):
        b=trae(f"{z}/{v}/"+".".join(map(str,i)))
        if b is None: falta.append(i); return
        d=cod.decode(b)
        for f in fil: d=f.decode(d)
        d=np.frombuffer(d,dt).reshape(ch); o,n=[],[]
        for k,c,s in zip(i,ch,sel):
            x0,x1=max(k*c,s.start),min((k+1)*c,s.stop); n.append(slice(x0-k*c,x1-k*c)); o.append(slice(x0-s.start,x1-s.start))
        out[tuple(o)]=d[tuple(n)]
    with ThreadPoolExecutor(12) as ex: list(ex.map(uno,idx))
    return out,len(idx),falta
def baja(z,vs,sale):
    t=time.time(); meta=json.loads(trae(z+"/.zmetadata"))["metadata"]
    lat,lon,tim=(arreglo(z,meta,k,[slice(0,meta[k+"/.zarray"]["shape"][0])])[0] for k in("lat","lon","time"))
    i=np.where((lat>=CAJA[0])&(lat<=CAJA[1]))[0]; j=np.where((lon>=CAJA[2])&(lon<=CAJA[3]))[0]
    base=np.datetime64(meta["time/.zattrs"]["units"].split("since ")[1][:10]); dias=base+tim.astype("timedelta64[D]")
    d=dict(lat=lat[i],lon=lon[j],dia=dias)
    for v in vs:
        a,n,f=arreglo(z,meta,v,[slice(0,len(tim)),slice(i[0],i[-1]+1),slice(j[0],j[-1]+1)]); d[v]=a
        ok=np.isfinite(a).any(axis=(1,2)); print(sale,v,a.shape,"trozos",n,"faltan",len(f),"días con dato",dias[ok][0],dias[ok][-1],round(time.time()-t),"s",flush=True)
    np.savez(f"{sys.argv[2]}/{sale}.npz",**d)
if __name__=="__main__":
    D="T2M_MAX T2M_MIN T2M PRECTOTCORR GWETROOT GWETTOP GWETPROF EVPTRNS".split()
    {"merra2":lambda:baja("merra2/temporal/power_merra2_daily_temporal_lst.zarr",D,"merra2"),
     "geosit":lambda:baja("geosit/temporal/power_geosit_daily_temporal_lst.zarr",D,"geosit"),
     "imerg":lambda:baja("imerg/temporal/power_imerg_daily_temporal_utc.zarr",["IMERG_PRECTOT"],"imerg")}[sys.argv[1]]()
