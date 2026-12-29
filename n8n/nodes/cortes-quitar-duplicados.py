# Reglas que impiden duplicados en el CSV de cortes de agua. Corre en el nodo Code (Python) de n8n, sin importar nada:
# el ejecutor de Python de n8n no permite importaciones si el administrador no las habilita.
#
# Regla 1. Un código, una fila. Si el código ya estaba publicado, vale la lectura nueva.
# Regla 2. Un corte anulado en la Sunass sale de la tabla.
# Regla 3. Dos códigos distintos son el mismo corte si coinciden empresa, horario, tipo, distrito y conexiones, y además
#          el lugar que describe la ficha. Queda el registro completo y, entre iguales, el de código mayor.
#          Si el lugar no coincide o no se conoce, son dos cortes y se quedan los dos.

UMBRAL_LUGAR = 0.6
MISMOS = ["empresa", "inicio", "retorno_previsto", "tipo", "distrito", "conexiones"]


def palabras(texto):
    limpio = "".join(c if c.isalnum() else " " for c in texto)
    return set(p for p in limpio.split() if len(p) > 1)


def parecido(a, b):
    """Qué parte de las palabras del lugar más corto está también en el otro."""
    pa, pb = palabras(a), palabras(b)
    menor = min(len(pa), len(pb))
    return len(pa & pb) / menor if menor else 0.0


def unir_por_codigo(previas, leidas):
    por_codigo = {}
    repetidos = 0
    for fila in previas + leidas:
        repetidos += fila["codigo"] in por_codigo
        por_codigo[fila["codigo"]] = fila
    return por_codigo, repetidos


def agrupar(filas):
    grupos = {}
    for fila in filas:
        if fila["conexiones"] and fila.get("_lugar"):
            grupos.setdefault("|".join(fila[c] for c in MISMOS), []).append(fila)
    return [g for g in grupos.values() if len(g) > 1]


def preferencia(fila):
    return (fila["estado_registro"] == "completo", fila["codigo"])


def repetidos_de(grupo):
    """Parejas (código que sale, código que queda) de un grupo con los mismos datos."""
    quedan, salen = [], []
    for fila in sorted(grupo, key=preferencia, reverse=True):
        igual = [q for q in quedan if parecido(q["_lugar"], fila["_lugar"]) >= UMBRAL_LUGAR]
        if igual:
            salen.append({"sale": fila["codigo"], "queda": igual[0]["codigo"]})
        else:
            quedan.append(fila)
    return salen


def quitar_duplicados(previas, leidas, anulados):
    por_codigo, repetidos = unir_por_codigo(previas, leidas)
    retirados = sorted(c for c in anulados if por_codigo.pop(c, None))
    mismos = [par for g in agrupar(por_codigo.values()) for par in repetidos_de(g)]
    for par in mismos:
        por_codigo.pop(par["sale"])
    filas = sorted(por_codigo.values(), key=lambda f: (f["inicio"], f["codigo"]), reverse=True)
    publicas = [{k: v for k, v in f.items() if not k.startswith("_")} for f in filas]
    return {"filas": publicas, "actualizados": repetidos, "anulados": retirados, "mismo_corte": mismos, "reglas": "python"}


# ---- nodo ----
entrada = _items[0]["json"]
return [{"json": quitar_duplicados(entrada["previas"], entrada["leidas"], entrada["anulados"])}]
