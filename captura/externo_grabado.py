"""Arma el documento externo como tablero.yml y guarda lo que respondió cada fuente, para volver a calcular cada cifra desde su origen."""
import hashlib, json, pathlib, sys

from enso.tablero import externo

SALIDA = pathlib.Path(sys.argv.pop(1))
SALIDA.mkdir(parents=True, exist_ok=True)
_original, indice = externo._pedidor, []


def _pedidor(fixtures):
    pedir = _original(fixtures)

    def graba(clave, url):
        try:
            cuerpo = pedir(clave, url)
        except Exception as exc:
            indice.append({"clave": clave, "url": str(url)[:600], "falla": str(exc)[:200]})
            raise
        nombre = hashlib.sha256(f"{clave}|{url}".encode()).hexdigest()[:16]
        (SALIDA / nombre).write_bytes(cuerpo)
        indice.append({"clave": clave, "url": str(url)[:600], "archivo": nombre, "bytes": len(cuerpo)})
        return cuerpo
    return graba


externo._pedidor = _pedidor
codigo = externo.main()
(SALIDA / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1))
sys.exit(codigo)
