"""TEMPORAL: escribe, de cada reporte del COEN con texto, el título, los hechos y el cuadro de daños (sin el detalle por
persona) en un JSON comprimido."""
import gzip
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

cache, out = Path(sys.argv[1]), sys.argv[2]
parts = cache / "coen-reportes-partes"
entries = {}
for p in sorted(parts.glob("lista-*.json")):
    entries.update((e["url"], e) for e in json.loads(p.read_text(encoding="utf-8")))
rows, stats = [], Counter()
for e in sorted(entries.values(), key=lambda e: e["url"]):
    stats["entradas"] += 1
    f = parts / "textos" / (hashlib.sha256(e["pdf"].encode()).hexdigest()[:20] + ".txt.gz") if e["pdf"] else None
    if not f or not f.exists():
        continue
    text = gzip.decompress(f.read_bytes()).decode("utf-8")
    stats["textos" if text.strip() else "texto vacío"] += 1
    if not text.strip():
        continue
    text = re.split(r"\n\s*4\.\s*ACCIONES", text, maxsplit=1)[0]
    # El detalle de fallecidos y heridos trae nombres y edades: no sale de la caché.
    text = re.split(r"\n[^\n]*(?:Detalle de|Personas? (?:fallecida|lesionada|herida|desaparecida|damnificada)s?)", text,
                    maxsplit=1)[0]
    text = re.split(r"\n\s*3\.2", text, maxsplit=1)[0]
    rows.append({"url": e["url"], "titulo": e["titulo"], "pdf": e["pdf"], "texto": text})
with gzip.open(out, "wt", encoding="utf-8") as g:
    json.dump(rows, g, ensure_ascii=False)
print(stats, len(rows), Path(out).stat().st_size)
