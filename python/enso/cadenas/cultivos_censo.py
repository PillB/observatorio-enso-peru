"""BORRADOR sin pruebas. Pide al REDATAM del IV CENAGRO 2012 (INEI) la superficie de cada cultivo por distrito, con riego o en secano.

Uso: ``python cultivos_censo.py USOT212 10 DISTRITO junin.sel CCULTIVO.CP026XX salida.html``. Grupos: tubérculos USOT212 10, hortalizas USOT210 8,
frutales USOT203 1, cereales USOT208 6. Falta pasarlo por ``enso.reach`` con nuestro User-Agent.
"""
import re, subprocess, sys, pathlib
BASE="http://censos1.inei.gob.pe/cgibin/"
def curl(*a): return subprocess.run(["curl","-s","-m","170",*a],capture_output=True).stdout
def pide(item, grupo, area, sel, var2, sale):
    uni=f"UNIDADAG.RESULTADO < 3  AND  CULTIVOS.P024G01={grupo} AND  UNIDADAG.WP01901=1"
    a=[BASE+"RpWebEngine.exe/Crosstabs"]
    for k,v in dict(MAIN="WebServerMain.inl",BASE="IVCENAGRO",CODIGO="xxUsuarioxx",ITEM=item,UNIVERSE=uni,TITLE="",VAR1="CCULTIVO.CP02403N",VAR2=var2,VAR3="",TALLY="CCULTIVO.CP025",AREABREAK=area,SELECT=sel,PERCENT="OFF",FORMAT="HTML",SUBMIT="Ejecutar").items():
        a+=["--data-urlencode",f"{k}={v}"]
    r=curl(*a).decode("latin1"); m=re.search(r'LFN=([^&"]+?)\s*&TYPE',r)
    if not m: raise SystemExit("sin tabla: "+re.sub("<[^>]+>"," ",r)[-300:])
    t=curl("-G",BASE+"WebUtilities.exe/Text","--data-urlencode",f"LFN={m[1]} ","--data-urlencode","TYPE=TMP")
    pathlib.Path(sale).write_bytes(t); return len(t)
if __name__=="__main__": print(sys.argv[5:],pide(*sys.argv[1:7]))
