# Servicios esenciales: qué se puede saber y de dónde

Electricidad, combustibles líquidos, GLP, gas natural y vías. **Ninguna fuente pública que hayamos encontrado dice cuántos grifos están sin producto.** Aquí está lo que sí
hay, qué mide cada cosa y qué no. Las fuentes se revisaron el 30 de diciembre de 2026.

Los datos ya se leen (`python/enso/tablero/ext_abasto.py`, y `ext_abasto_plazos.py` para los días de cada emergencia). **La vista es una maqueta**: su lugar y sus textos se acuerdan antes de escribirla.

## Qué mide cada fuente

Precio, existencias, ventas, cortes y quejas son cosas distintas. Un precio que sube no dice que falte, y una emergencia declarada no dice que un grifo esté vacío.

| Servicio | Fuente | Qué mide | Cada cuánto | Hasta dónde llega | Se lee sola |
|---|---|---|---|---|---|
| Electricidad | OSINERGMIN, registro de cortes | **Cortes**: inicio, fin, motivo y usuarios | Cada hora | Distrito | Sí, `ext_luz` |
| Vías | MTC, reporte de su centro de emergencias | **Tramos** interrumpidos y restringidos | Dos veces al día | Tramo | Sí, `ext_mtc` |
| Combustibles, GLP, gas natural y electricidad | MINEM, normas en gob.pe | **Emergencias declaradas** y terminadas, y su causa si la dicen | Cuando sale una; se mira cada hora | Departamento, o todo el país | Sí, `ext_minem` y `ext_abasto` |
| Los mismos | OSINERGMIN y MINEM, noticias en gob.pe | **Lo que dice la autoridad** sobre el abastecimiento, con su título | Sin horario; se mira cada hora | Lo que nombre el título | Sí, `ext_abasto`. Falta verla responder: vea «Sin comprobar» |
| Combustibles, GLP y GNV | OSINERGMIN, último precio de cada grifo | **Precio** | Dos veces al día | Provincia | En la PR #501 |
| Combustibles líquidos | OSINERGMIN, demanda nacional | **Ventas** del mes, ya pasadas | Mensual, en PDF | País | No: llega tarde para una escasez |
| Combustibles líquidos y GLP | OSINERGMIN, inventario diario de cada grifo (R. C. D. 60-2026-OS/CD) | **Existencias** | Diaria, para OSINERGMIN | Grifo | No: no hallamos dónde se publique |
| Combustibles, GLP y GNV | Facilito, de OSINERGMIN | Grifos que **sí tienen**, según la prensa desde marzo de 2026 | No lo dice | Distrito | No: no hallamos sus condiciones para leerlo con un programa |
| **Días de abastecimiento** | Ninguna que encontráramos | | | | |

## Qué se muestra y qué no

* **La medida más honesta hoy** es en cuántos departamentos rige una emergencia de ese producto, con su causa. No se llama escasez.
* **La que convendría tener** es cuántos grifos de un departamento muestran un producto frente a los que suelen venderlo. Saldría de Facilito o de los inventarios, con permiso de
  OSINERGMIN.
* **Que no haya emergencia no quiere decir que haya producto.** A fines de diciembre de 2026 la prensa informó de grifos sin GLP en Arequipa y Tacna por los derrumbes en la
  Panamericana Sur, y no hallamos una emergencia de GLP para esos lugares, aparte de la preventiva de todo el país. Por eso combustibles y GLP dicen «s/d», nunca cero ni «normal».
* **Las preventivas van aparte.** La R. M. 490-2026 (combustibles y GLP) y el D. S. 034-2026-EM (electricidad) rigen en todo el país por lo que El Niño pueda causar.
* **Un hueco se dice.** La búsqueda del MINEM trajo la norma que terminó una emergencia de gas natural el 21 de diciembre y no la que la empezó. Del 12 al 20 se ve «no se sabe».
* **La causa solo sale del resumen de la norma.** Si no la dice con palabras que se reconocen, se enlaza la norma y no se supone ninguna.

## Cómo se cuenta una emergencia

La lista y las barras de cada día salen de las mismas fechas.

| Caso | Qué se hace |
|---|---|
| «Por cinco días a partir del 5» | Va del 5 al 9, aunque la norma salga el 2 |
| Una ampliación | Mueve el último día. El primero no cambia |
| Una terminación | Cierra solo el producto y los lugares que nombra, desde el día en que rige |
| Una terminación que no dice cuál de dos | Desde ese día, «no se sabe» |
| Una norma sin texto, o con la fecha rota | Se nombra en `motivo`, y desde ese día ningún cero se da por cierto |
| Una norma ya leída que la búsqueda deja de traer | Sigue contando: se guarda un año. El registro avisa si debía venir |
| «Gas» a secas en el título de una nota | Va en GLP y en gas natural |

### Cuándo es cero y cuándo no se sabe

| La lista de normas | Lo que se dice |
|---|---|
| Llegó entera, hubo otra lectura en los tres días anteriores y ninguna emergencia sigue abierta | 0 |
| Llegó cortada, vacía o no llegó | «s/d» y el motivo. Si hay una lectura de hasta 72 horas antes, se muestra esa con su fecha |
| Es la primera, o la primera en más de tres días | «s/d» hasta la siguiente lectura, una hora después. Las emergencias halladas igual salen una por una |

Una lista a la que le falta la norma más nueva se ve igual que una completa. Solo se nota al compararla con otra. Vale para este bloque y para la cifra «Emergencias abiertas».
Si dos lecturas seguidas llegan con la misma norma de menos, no hay con qué notarlo hasta que la búsqueda la traiga.

## La vista, en maqueta

Cifras del 25 y el 26 de diciembre de 2026.

![La vista en una computadora de 1366 por 768](img/servicios-computadora.webp)

En teléfono, cada servicio es una ficha: [maqueta](img/servicios-telefono.webp).

| Qué se toca | Qué hace |
|---|---|
| El título de «Servicios esenciales», en la primera pantalla | Abre esta vista |
| «Ver cortes por departamento», «Ver tramos», «Ver precios por provincia» | Abre la página que ya existe de cada uno |
| «Ver la norma» | Abre la norma en gob.pe |
| «Buscar grifos en Facilito» | Abre la página de OSINERGMIN |
| Un día de las barras | Dice el día y su cifra, también con el teclado |

## Sin comprobar

* La búsqueda de noticias de OSINERGMIN en gob.pe no se pudo abrir desde donde se escribió esto. Es la misma que ya responde al robot para otras entidades. Si no responde, la fila
  dice qué falta y el registro avisa con `tablero-fuente-caida`.
