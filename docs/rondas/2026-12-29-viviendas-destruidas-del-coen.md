# 2026-12-29 · Viviendas destruidas, de los reportes del COEN

Pedido del propietario para el Tablero: las casas que se caen, con su lugar. Se había dado por no disponible, y los reportes que el
Tablero ya lee cada hora traen la cifra: el lector de cuadros la entendía y `ext_coen.py` no la pasaba.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas anteriores que toca: las hectáreas quemadas que salían como viviendas (`coen_cuadro.py` ya las separa) y las emergencias contadas dos veces | `test_cuenta_por_pais_departamento_y_distrito_cada_emergencia_una_vez` |
| R1 | Meta: viviendas destruidas por peligro y distrito, como mínimo y con el día de su reporte. Puertas: G1b, G4 y G6. Roles: DOM, DSV, QRE y UXA | `test_viviendas_destruidas_por_lugar_con_el_dia_de_su_reporte` |
| R2 | Medido en los 71 reportes del 24 al 28 de diciembre que estaban en `data-peru`: 67 de lluvias o huaicos, 63 emergencias, 6 con viviendas destruidas y 120 en total (110 por huaicos y deslizamientos, 10 por lluvias). Se compararon con el texto de los seis PDF | Las cifras esperadas de la prueba de R1 se leyeron en el PDF, no en el lector |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | Una cifra más en `ext_coen.py`; en la pantalla, junto a los desaparecidos (`temas.js`), en la lista de lugares (`donde.js`) y dos medidas para «Personalizar» (`medidas.js`) | `las viviendas destruidas van después de los desaparecidos, en su lugar y con el día de su reporte` |
| R6 | Mutaciones escritas a mano: 16 antes de la revisión y 5 después, y con todas falla una prueba. La maqueta se mide con la línea más larga | `test_tablero_maqueta.py` |
| R7 | Si el INDECI cambia el cuadro, el reporte queda sin cifras y la fuente lo dice, como con los fallecidos | `test_si_el_ultimo_cuadro_no_se_entiende_vale_el_anterior` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Capa de emergencias del SINPAD | Tiene destruidas e inhabitables por separado, pero el 28 de diciembre no traía ninguna emergencia desde junio |
| Sumar destruidas e inhabitables | Una inhabitable sigue en pie. El lector las guarda junto con las afectadas y sumarlas diría otra cosa |
| Un número grande propio | La tarjeta no tiene sitio en una portátil, y no hay corte acordado que le dé color |
| **Destruidas, al lado de los fallecidos, como mínimo declarado** | Elegida. Oficial, por distrito y del mismo reporte |

1. Parecería el total del país. Fixed: dice «al menos» y desde qué día, igual que los fallecidos. Trade-off T440: faltan las viviendas
   de emergencias que no tuvieron un reporte nuevo desde el 24 de diciembre.
2. La cifra de un lugar puede ser de días antes que la hora de la tarjeta. Fixed: cada lugar dice el día de sus reportes. Trade-off T441:
   es el día del reporte, y no el de la evaluación: la de Sapillica no dice cuándo se hizo.
3. Un distrito con casas caídas saldría en la lista de fallecidos, con «<5» en el mapa. Fixed: va en la nota, con su departamento
   (`las casas de un lugar que no está en la lista van en la nota, con su departamento y una sola vez, y el lugar no sale con fallecidos`).
4. Un distrito se sumaría otra vez en su departamento, o se perdería lo que no se pudo ubicar. Fixed: del departamento sale solo lo que
   ningún distrito suyo cuenta.
5. Sube también porque se leen más reportes. Fixed: las medidas llevan `alMenos`; no se dividen ni se comparan con ayer.
6. La cifra de un lugar puede bajar: en Ascensión, el Ministerio de Vivienda descartó unas casas que contó la municipalidad. Fixed: la
   nota dice que son cifras preliminares.

7. Si ningún lugar trae fallecidos ni desaparecidos, la nota no se pinta y las viviendas se perderían; lo halló la revisión automática
   del PR. Fixed: van en el texto de la lista vacía (`sin fallecidos ni desaparecidos en ningún lugar, al abrir el número y su tema siguen
   las casas con su distrito y su día`).

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T440 | Un mínimo con los reportes leídos desde el 24 de diciembre | Faltan las viviendas de emergencias sin un reporte nuevo desde ese día |
| T441 | Cada lugar dice el día de su reporte | No es el día en que se evaluó el daño, que el reporte no siempre da |

## La revisión separada

Una sesión que no escribió el código (DOM, DSV, UXA y QRE) aprobó con cambios. Halló que la nota decía «sin fallecidos ni desaparecidos» de
lugares donde podía haberlos, que no traía el departamento (hay cuatro distritos llamados San Pablo), dos mutaciones que ninguna prueba
veía, lo que se perdía de un departamento y un renglón viejo del catálogo. Todo está corregido y con su prueba.
