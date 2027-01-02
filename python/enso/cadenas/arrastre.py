"""La cadena de El Niño a la gente (``arrastre``), al día: cada caja pierde sola lo que se dijo para 2027 el día que vence, y lo demás se queda.

La parte firmada (``partes/arrastre.json``) trae lo que otros publicaron, cada cifra con quién la dijo, qué día y su cita. Aquí no se calcula ninguna: se quita lo que venció, se pone lo
último medido en su caja y, si queda poco, la cadena entera se calla. Qué puede decir lo decide ``reglas-arrastre.js`` (K25).

* **Al vencer un pronóstico se va todo lo que se dijo con él** (la otra opinión, cuándo vuelve, qué pasa si dura más) y la frase pasa a la del pasado, que también está firmada. La
  caja que no tiene pasado se va, y sus flechas con ella.
* **Una flecha de dos cajas necesita las dos.** El estudio del dengue no separa la lluvia del calor.
* **Con menos de seis cajas que digan algo de 2027 no hay cadena:** lo que queda es historia, y la pantalla la presentaría como lo que se espera.
"""

from __future__ import annotations

from typing import Optional

#: El ``MINIMO`` de ``reglas-arrastre.js``: con menos, la página rechaza el documento entero.
MINIMO = 6
#: Lo que se dijo para 2027 y se va con la cifra.
DE_2027 = ("esperado", "otrosEsperado", "vuelve", "porDuracion")
#: La frase que firmó la validación para ir debajo de lo último medido del país. Sus dos cifras son las de la caja.
CONTRASTE = "El país crece, pero menos que sin El Niño: en {ano}, {puntos} puntos menos, según el Banco Central."


def _sin(x: dict, *cuales: str) -> dict:
    return {k: v for k, v in x.items() if k not in cuales}


def _sin_lo_medido_viejo(caja: dict, hoy: str) -> dict:
    return _sin(caja, "ultimo") if "ultimo" in caja and caja["ultimo"]["vence"] < hoy else caja


def _sin_otras_veces_viejas(caja: dict, hoy: str) -> dict:
    """«Las cinco veces» deja de ser cierto cuando hay una sexta. Se va sola, y el resto de la caja no cambia."""
    return _sin(caja, "otrasVeces") if "otrasVeces" in caja and caja["otrasVeces"]["vence"]["fecha"] < hoy else caja


def _sin_lo_esperado(caja: dict) -> dict:
    """La caja solo con lo que ya pasó. Su tubo también: los años que se esperaban se van."""
    partes = {"partes": [p for p in caja["partes"] if not p.get("esperado")]} if "partes" in caja else {}
    return {**_sin(caja, *DE_2027), **partes}


def _vencio(caja: dict, hoy: str) -> bool:
    return "esperado" in caja and caja["esperado"]["vence"]["fecha"] < hoy


def _caja(caja: dict, hoy: str) -> Optional[dict]:
    """La caja como se puede mostrar hoy, o nada. ``diceAntes`` es su frase sin 2027: vale también cuando lo que venció es lo último medido."""
    caja = _sin_otras_veces_viejas(caja, hoy)
    queda = _sin_lo_medido_viejo(caja, hoy)
    queda = _sin_lo_esperado(queda) if _vencio(caja, hoy) else queda
    if queda == caja or "esperado" in queda:
        return queda
    return {**queda, "dice": caja["diceAntes"]} if caja["diceAntes"] else None


def _salen(flecha: dict) -> list[str]:
    return flecha["de"] if isinstance(flecha["de"], list) else [flecha["de"]]


def _unidas(cajas: list[dict], flechas: list[dict]) -> tuple[list[dict], list[dict]]:
    """Sin las flechas que perdieron una de sus cajas, ni las cajas a las que ya no llega ninguna. Quitar una puede dejar sola a otra."""
    hay = {c["id"] for c in cajas}
    quedan = [f for f in flechas if {f["a"], *_salen(f)} <= hay]
    llegan = {f["a"] for f in quedan}
    unidas = [c for c in cajas if c["columna"] == 0 or c.get("afuera") or c["id"] in llegan]
    return (unidas, quedan) if len(unidas) == len(cajas) else _unidas(unidas, quedan)


def _con_su_frase(caja: dict) -> dict:
    """La cosecha escribe sola la frase de lo último medido, y la borraría. ``ultimoFirmado`` trae la que firmó la validación con su mes: va en su lugar mientras lo último sea de ese mes."""
    firmada, queda = caja.get("ultimoFirmado"), _sin(caja, "ultimoFirmado")
    suya = firmada and queda.get("ultimo", {}).get("mes") == firmada["mes"]
    return {**queda, "ultimo": {**queda["ultimo"], "dice": firmada["dice"]}} if suya else queda


def _con_lo_ultimo(cajas: list[dict], ultimos: list[dict]) -> list[dict]:
    suyo = {u["caja"]: _sin(u, "caja") for u in ultimos}
    return [_con_su_frase({**c, "ultimo": suyo[c["id"]]} if c["id"] in suyo else c) for c in cajas]


def _contraste(caja: dict) -> Optional[str]:
    """«Produjo 3,0 % más» al lado de lo que El Niño quita se lee como que no quita nada. Solo mientras el país crece y quien calculó lo que quita es el Banco Central."""
    esperado = [p for p in caja.get("partes", []) if p.get("esperado")]
    if not esperado or caja["ultimo"]["valor"] <= 0 or not caja["esperado"]["quien"].startswith("Banco Central"):
        return None
    return CONTRASTE.format(ano=esperado[0]["ano"], puntos=str(esperado[0]["total"]).replace(".", ","))


def _con_su_contraste(caja: dict) -> dict:
    """Se pone otra vez cada día, después de quitar lo que venció: la frase se va con lo que se esperaba."""
    if "ultimo" not in caja:
        return caja
    dice = _contraste(caja)
    return {**caja, "ultimo": {**_sin(caja["ultimo"], "sinElNino"), **({"sinElNino": dice} if dice else {})}}


def _cadena(x: dict, ultimos: list[dict], hoy: str) -> Optional[dict]:
    if not x.get("firma"):
        return None
    vivas = [c for caja in _con_lo_ultimo(x["cajas"], ultimos) if (c := _caja(caja, hoy))]
    cajas, flechas = _unidas([_con_su_contraste(c) for c in vivas], x["flechas"])
    return {**x, "cajas": cajas, "flechas": flechas} if sum("esperado" in c for c in cajas) >= MINIMO else None


def al_dia(doc: dict, hoy: str) -> dict:
    """El documento con la cadena de hoy. ``ultimos`` ya está en sus cajas: suelto no se muestra."""
    if "arrastre" not in doc:
        return _sin(doc, "ultimos")
    return {**_sin(doc, "ultimos"), "arrastre": [c for x in doc["arrastre"] if (c := _cadena(x, doc.get("ultimos", []), hoy))]}
