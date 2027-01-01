# 2027-01-01 · La pantalla sin límites, comprobaciones ni pendientes

**Pedido.** Que ninguna ventana, globo de ayuda ni detalle diga lo que el equipo pidió, lo que falta hacer, lo que falta comprobar o aprobar, ni avisos sobre los límites de los datos. Lo que valga va a un documento.
Junto a una cifra se quedan pocas palabras, las que hacen falta para leerla: fecha, fuente, unidad, «sin datos», «no oficial» y «provisional» en los umbrales del Chira.

**Lo que se hizo.** Salieron unos 140 textos de 44 módulos y de cinco lectores de fuentes. Lo que decían está, por tema, en [`docs/tablero/limites-y-pendientes.md`](../tablero/limites-y-pendientes.md).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron todos los textos del código y los que salen en cada ventana con un día de ejemplo | Sin prueba: es lectura |
| R1 | Meta: ningún texto del código ni de las ventanas habla de límites o pendientes | `test_ningun_texto_del_codigo_habla_de_limites_ni_de_pendientes` |
| R2 | Ya existía la prueba que abre cada ventana: se amplió con el mismo patrón | `test_ninguna_ventana_habla_del_proyecto_ni_empieza_con_minuscula` |
| R3 | Dos rutas por parte, en la tabla de abajo | `test_reconoce_los_textos_que_ya_salieron` |
| R4 | Equipo rojo, en la otra tabla | Las de su fila |
| R5 | Cada texto en su módulo y lo que salió en un documento | `test_ningun_texto_del_codigo_habla_de_limites_ni_de_pendientes` |
| R6 | Las páginas públicas, los mapas y el radar | `test_la_pagina_publica_de_cada_tema_tampoco` |
| R7 | Las cifras que pasaron al documento se comparan con su estudio | `test_lo_que_dice_la_pantalla_es_lo_que_dio_el_estudio` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no |
|---|---|
| Plegar los límites en «Más información» | Seguirían en la pantalla, que es lo que se pidió quitar |
| Quitarlos sin guardarlos | Quien mantiene el Tablero los necesita para no leer de más una cifra |
| Revisar solo las ventanas que se abren con el día de ejemplo | Los vacíos, las fallas y varios mapas no salen ese día: por eso también se mira el código |
| **Una frase corta al lado de la cifra y el resto en el documento** | Quien lee ya no ve por qué; ver T1850 |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Una proyección nuestra se lee como aviso oficial | Fixed: conserva «no un aviso oficial» junto a la cifra. `con un pronóstico de radar, cada ciudad dice primero lo del radar y después lo del satélite, cada uno en su fila` |
| «Sin datos» se lee como «no pasa nada» | Fixed: una lectura que falta sale «sin dato», sin color. `sin radar que sirva, la fila lo dice y no dice que no llueve` y `sin documento no dice que no hay tormentas` |
| La probabilidad de lluvia se corrige y nadie se entera | Fixed: se dice que va corregida y cuántas veces pasó. `la probabilidad corregida se dice corregida, con lo que dio el modelo; sin corregir, que va como la da el modelo` |
| La página crece en una laptop de 768 de alto, con la letra de GitHub | Pasó en la primera vuelta: 2 px. Fixed: los rótulos van algo más juntos. `test_con_lo_que_va_hasta_hoy_la_pantalla_entra` y `test_el_mapa_del_dengue_deja_ver_que_departamento_tiene_mas`, también con DejaVu Sans como letra del sistema |
| Las pruebas de navegador no terminan en los 90 minutos del trabajo | Pasó: se cortó al 97 %. Fixed: el límite es de 150. `test_ci_gate.py` |
| El patrón marca comentarios del código o palabras de uso común | Fixed: `test_un_comentario_del_codigo_no_cuenta_y_una_direccion_no_es_un_comentario` y `test_deja_pasar_lo_que_ayuda_a_leer_la_cifra` |
| El patrón no reconoce una frase nueva con otras palabras | Accepted: reconoce las que ya hubo; ver T1852 |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1850 | 2027-01-01 | Los límites de cada dato salen de la pantalla | Quien lee ya no ve, por ejemplo, que menos ingreso a Lima no prueba escasez | Es lo que se pidió; lo que cambia cómo se lee la cifra se queda en pocas palabras | Si alguien toma una cifra por lo que no es |
| T1851 | 2027-01-01 | La lista «Por verificar» se queda | Una palabra parecida a las que salieron | Es el trabajo del turno que usa el Tablero, no un pendiente del proyecto | Si el equipo le cambia el nombre |
| T1852 | 2027-01-01 | La prueba busca frases conocidas | Una idea igual con otras palabras pasa | Una regla más ancha marca textos que sí ayudan a leer | Cuando una revisión encuentre una que pasó |
