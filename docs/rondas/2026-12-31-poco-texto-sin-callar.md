# 2026-12-31 · Menos texto sin callar lo que falta

**Pedido.** Que cada tema muestre uno, dos o más indicadores sin descuadrarse, y que un control lleve más o menos texto, hasta quedar en la cifra, su título y su variación. Que se una y se publique.

**De dónde parte.** De #568, de Mirloct: el botón «Quitar» ([ronda](2026-12-31-quitar-numeros-de-un-tema.md)) y «Cuánto texto» ([ronda](2026-12-31-cuantos-numeros-y-cuanto-texto.md)). Aquí va lo que su revisión halló, y su unión con las flechas y el pronóstico.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Por qué no se podía quitar: solo se lograba con «Ninguno», dentro de cada lista, y nada lo decía. #568 ya lo resuelve, y no se hizo una segunda versión | `test_con_quitar_enfermedades_queda_con_dos_claves` |
| R1 | Con menos texto se va el detalle, y nunca un aviso. Papeles: UXA, DOM, DSV y QRE | `tablero-texto.test.mjs`, «lo que cambia qué quiere decir la cifra se dice siempre» |
| R2 | La [guía de tableros de la OSR](https://osr.statisticsauthority.gov.uk/guidance/regulatory-guidance-dashboards/pages/4), que regula las estadísticas oficiales del Reino Unido: las salvedades críticas van a la vista y al principio, y el detalle, en capas de menor relieve | Sin prueba: es la lectura |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Se leyeron los cuatro niveles de cada indicador de los cinco temas, en cuatro periodos y dos días reales, y se comparó qué perdía cada uno. Salieron las fallas de la tabla que sigue | Las de esa tabla |
| R5 | `texto-nivel.js`, `temas-vista.js`, `pantalla1.js`, `personalizar.js` y `tablero.css` | `tablero-texto.test.mjs` y `test_tablero_texto.py` |
| R6 | 4.032 vistas: de uno a seis números, cuatro niveles, seis diseños, cuatro periodos y siete pantallas, sin nada fuera de su sitio. Y seis daños a propósito: cada uno hace fallar una prueba | `test_cada_nivel_con_pocos_y_muchos_numeros_entra_y_no_pisa_nada` guarda un recorrido corto |
| R7 | T1070 a T1072 | Las de la tabla que sigue |
| R8 | Lo que no se resuelve aquí, en Queda | Sin prueba: es lo que falta |

## Qué fallaba

| Falla | Dónde | Prueba |
|---|---|---|
| Desaparecían «sin dato de Piura» y «sin UCI libre: 4 dep.» | «Esencial» y «Breve» | `test_con_poco_texto_lo_que_falta_se_ve_tambien_en_una_pantalla_baja` |
| Desaparecían «1 dejó de medir estando así» y cuántas estaciones están en rojo: quedaba «6 estaciones de río» | «Esencial» y «Breve» | La misma |
| «120.850 casos de dengue», sin decir que es parcial ni, en «Hoy», que se cuenta desde noviembre | «Esencial» | «lo que cambia qué quiere decir la cifra se dice siempre» |
| Los precios seguían en soles y en porcentaje | «Esencial» | «la variación sale de lo que la cifra ya traía…» |
| Al quitar un número en rojo, el renglón «En rojo» no se veía | Portátil, con un periodo elegido y una enfermedad a la vista | `test_quitar_un_numero_en_rojo_no_lo_calla_en_una_portatil` |
| La vista de siempre llevaba una clase de más, y con la letra al 200 % los nombres del control ensanchaban la ventana 49 px. Lo halló `browser` en #568 | Todas; teléfono | Las tres que fallaban allí |
| El cambio salía dos veces: en el texto y al lado de su flecha | Al unir con las flechas | «en un número elegido, el cambio va una vez: al lado de su flecha» |
| Un «;» o un «·» sin nada delante | Al unir con las flechas | «lo que separa no queda suelto cuando no hay nada delante» |

## Decision red team

La decisión: quitar solo lo que se reconoce como otro conteo, y dejar todo lo demás.

Otras rutas:

- Reconocer los avisos por sus palabras y quitar el resto (T1033): así se perdieron los de arriba.
- Una marca de «aviso» en cada fuente: es lo más firme, y toca veinte lugares que otras PR están cambiando hoy.
- Una lista de avisos en una esquina: lejos de su cifra, nadie los junta.

Cómo podría estar mal:

1. Llega un aviso con palabras nuevas. Fixed: se queda a la vista; caso «el SENAMHI cambió su tabla».
2. Un aviso nuevo empieza con un número, como «3 sin leer». Trade-off T1070.
3. El pronóstico alarga lo que se pidió corto. Trade-off T1071.
4. Con los rojos a la vista, la página crece en una portátil. Fixed: la lista se corre por dentro; las 4.032 vistas.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1070 | Reemplaza a T1033: se quita lo que empieza con un número y no trae una palabra de aviso, de quién es el dato o su mes; lo demás se queda | Una frase nueva sin importancia se ve de más, y un aviso nuevo que empiece con un número pide sumar su palabra a `SALVEDAD` | Un renglón de más se nota y se corrige; un aviso de menos, no |
| T1071 | El pronóstico, o que aún faltan datos para darlo, se ve en los cuatro niveles | «Esencial» lleva un renglón más de lo pedido en los números elegidos | Es la otra prioridad de hoy, y con la flecha dice hacia dónde va |
| T1072 | Con números o texto elegidos, los rojos sin cifra se nombran también en una portátil | La lista se corre antes por dentro; «Fuera de la vista» dice qué falta | La ventana promete que quitar un número no quita su alerta |

## Después de la primera corrida de GitHub

| Qué fallaba | Dónde se veía | Con qué se prueba |
|---|---|---|
| Con los temas arriba, la página se pasaba 20 px a 1100 × 768. La letra de GitHub (DejaVu Sans) hace los títulos más altos, y aquí se midió con otra; con «Control» y «Prensa» se pasaba 14 px con cualquier letra, como midió Mirloct. A 1440 × 900, 5 px | «Números arriba» y «Tabla por departamento», con números o texto elegidos | `test_con_los_temas_arriba_la_pagina_entra_tambien_con_una_letra_ancha` |
| Nada avisaba si la flecha, el pronóstico o «aún faltan datos» se perdían en un nivel | Los cuatro niveles | `test_la_flecha_el_pronostico_y_su_aviso_salen_en_los_cuatro_niveles` |
| Al unir con los ríos y huaicos por día (#582), «12 llegaron a rojo» se iba como si fuera otro conteo | «Esencial» y «Breve», con un periodo elegido | `test_con_poco_texto_los_rios_del_periodo_siguen_diciendo_cuantos_llegaron_a_rojo` |

Las tres se quitaron a propósito y cada una hizo fallar su prueba. Además se midieron 192 vistas de «Números arriba» con cuatro números por tema, de 320 a 1440 px y con las dos letras: ninguna tarjeta se corta. El costo del primer arreglo: entre 1100 y 1365 px la lista de temas muestra 32 px menos antes de correrse.

**Queda.** Nadie lo probó con un lector de pantalla de verdad ni con personas. No se midió en Firefox ni en Safari en este equipo.
