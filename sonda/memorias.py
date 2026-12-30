"""Junta las memorias del robot del tablero (datos públicos) y las imprime comprimidas."""
import base64, gzip, json, pathlib, sys
d = pathlib.Path(sys.argv[1]); out = {}
for f in sorted(d.glob('*.json')):
    e = json.loads(f.read_text())
    out[f.stem] = {'catalogo': e.get('catalogo'), 'cortes': e.get('cortes'), 'claves': {k: len(json.dumps(v)) for k, v in e.items()}}
# solo lo que cambia: filas repetidas van una vez
tabla, idx = [], {}
def n(x):
    k = json.dumps(x, ensure_ascii=False)
    if k not in idx: idx[k] = len(tabla); tabla.append(x)
    return idx[k]
res = {}
for t, e in out.items():
    res[t] = {'claves': e['claves'], 'cat': {f: [n(r[:4]) for r in rs] for f, rs in (e['catalogo'] or {}).items()},
              'cortes': {day: n(v) for day, v in (e['cortes'] or {}).items()}}
b = base64.b64encode(gzip.compress(json.dumps({'tabla': tabla, 'turnos': res}, ensure_ascii=False, separators=(',', ':')).encode(), 9)).decode()
print(len(out), 'memorias', len(b), 'letras')
for i in range(0, len(b), 4000): print('@@' + b[i:i+4000])
