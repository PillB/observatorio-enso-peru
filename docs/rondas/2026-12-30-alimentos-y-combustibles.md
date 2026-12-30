# Alimentos y combustibles, entre «Cómo amaneció» y «Lo que viene»

Propuesta en borrador. Reglas y fuentes: `docs/tablero/alimentos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se pidió una página de alimentos y combustibles en ese lugar del menú, con los estilos del Tablero | `test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu` |
| R1 | Quien coordina la emergencia decide a qué departamento mandar primero y por qué vía. Papeles: UXA, dominio y datos | `test_un_tema_cambia_el_mapa_un_departamento_su_detalle_y_la_direccion_guarda_los_dos` |
| R2 | Los datos por departamento existen en cinco instituciones. Se dejó fuera lo que no es público o fue leído a mano | `test_la_foto_no_lleva_lo_que_no_es_publico` |
| R3 | 1: una fila más en «Cómo amaneció» (no cabe a 1366 × 768). 2: una pantalla con cuenta (esconde datos públicos). 3: solo en «Datos públicos» (no es el lugar pedido). Elegida 4: subpestaña pública con lugar en el menú | `test_sin_cuenta_se_ofrecen_las_dos_vecinas` |
| R4 | Qué podía fallar: abajo | `con las vías atrasadas el tema se ve…`, en `tablero-alimentos.test.mjs` |
| R5 | Modelo, dibujo y módulo en archivos separados; `menu.js` para las dos cabeceras | `en el menú va entre…`, en `tablero-alimentos.test.mjs` |
| R6 | La revisión halló que un tema sin dato sumaba 0, que la escala llegaba a 15 sin que nada pudiera pasar de 11, y que combustible salía en verde con la emergencia nacional vigente. Las pruebas hallaron un naranja con 2,8 a 1 en la fila elegida | `un tema sin dato no vale cero…`, `el peor caso posible llega al tono más oscuro…` y `con la emergencia nacional…`, en `tablero-alimentos.test.mjs`; `test_se_lee_en_cada_estilo` |
| R6, segunda revisión | Al vencer las vías, Tumbes bajaba del puesto 1 al 13 y al 18; tres entradas restringidas salían en verde; sin Tumbes en el archivo, la lista de 24 parecía completa; una dirección mal escrita rompía la página; en papel la lista salía cortada | `que las vías venzan no baja…`, `todas las entradas restringidas…` y `si falta un departamento…`, en `tablero-alimentos.test.mjs`; `test_una_direccion_mal_escrita_no_rompe_la_pagina`; `test_en_papel_sale_la_lista_entera_y_como_se_calcula` |
| R6, cierres | Se preguntó de dónde salía el cierre de la PE-4B. Al cotejar cada cierre con el libro del MTC del 30, la PE-4B ya figuraba restringida y la PE-1S entre Nazca y Caravelí estaba cerrada sin respaldo del MTC. Se corrigió: son 5 | `test_solo_figura_cerrada_la_entrada_que_el_mtc_da_por_interrumpida` |
| R6, canasta | La ficha de los expertos daba S/ 2370 en Lima y esta página, S/ 2420: la página usaba solo la capital. Ahora junta la capital y sus provincias | `la foto publicada cuadra…`, en `tablero-alimentos.test.mjs` |
| R6, vías | Las vías eran una foto que nadie renovaba. Ahora se leen de la tabla del MTC al publicar. Al hacerlo se vio que el camino más corto de Talara a Tumbes salía por una vía departamental y no por la Panamericana: el puente Pariñas quedaba a 6 km. El camino ahora sigue las rutas nacionales, y aparecieron tres entradas restringidas que faltaban | `test_con_el_reporte_del_30_salen_cerradas_las_cinco_que_dice_el_libro` |
| R6, «Personalizar» | La página declara sus secciones y usa las piezas de «Cómo amaneció». Al agregarla, su nombre largo sumaba un renglón a la lista de vistas del mapa interactivo, y el diagrama ya no entraba en 1366 × 768: ahí va el nombre corto del menú | `test_personalizar_pliega_quita_y_se_guarda_solo_para_esta_pantalla`, `test_las_vias_en_rojo_se_ven_aunque_las_quiten`; `plegada, cada sección dice…`, en `tablero-alimentos.test.mjs`; `test_accesible_y_sin_desbordar` |
| R7 | T760 a T769 | Las de arriba |
| R8 | Falta que los otros cuatro temas se renueven solos y que los expertos revisen los umbrales | Sin prueba: es trabajo siguiente |

## Qué puede fallar

1. La foto se vuelve vieja y alguien la toma por el estado de hoy. El titular dice la fecha, la página lo revisa cada hora, y un cierre vencido sigue contando como «sin confirmar».
2. Un lugar sin dato parece estar bien. Se mide sobre lo que se sabe y lleva asterisco.
3. El nivel se toma por un aviso oficial. Va en contorno, con otras palabras, y la página lo dice.
4. Una entrada figura abierta y no lo está: el MTC publica con retraso, y solo se miran rutas nacionales.
5. La canasta se toma por un precio observado. Dice «Estimación».
6. Quien no tiene cuenta toca «Cómo amaneció» y encuentra el ingreso.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T760 | El orden y el tono usan la parte alcanzada de lo que se sabe | La suma a secas | Hay que explicar el asterisco; un lugar con pocos datos y uno alto sube |
| T761 | Combustible vale 1 en todo el país mientras rija la emergencia nacional | Dejarlo en 0 con una nota | Suma lo mismo a todos y no ayuda a distinguirlos |
| T762 | Lo que no tiene entrada nacional abierta va primero aunque otro sume más | Solo la suma | Tumbes puede ir antes que un lugar con más temas en alerta |
| T763 | Sin sesión, el menú ofrece las dos pantallas vecinas | Esconderlas | Llevan al ingreso |
| T764 | Entra como borrador con una foto | Esperar al lector | No se fusiona en ese lugar hasta que el lector exista |
| T765 | Una vía cerrada sigue contando aunque el reporte venza | Sacarla de la suma, como los demás temas | Puede quedar una alerta de más hasta el próximo reporte |
| T766 | Con una vía menor en el mapa se dice «muy alta probabilidad de aislamiento» | «Aislado» | Es menos corto que lo que declaró el Gobierno, y se citan los dos |
| T767 | Si falta un departamento, la página falla y dice cuál | Mostrarlo como «sin dato» | Un documento incompleto deja la página sin lista |
| T768 | Las vías se leen al publicar el sitio, y cada tramo se ubica por sus coordenadas | Un indicador nuevo en el documento del Tablero, que obliga a cambiar su contrato y las pantallas que listan vías; o ubicarlo por distrito y ruta, que da cierres falsos | Se renueva dos veces al día y no cada hora |
| T769 | Quitar un tema lo saca de la lista y no de la suma | Que también saliera de la suma | Dos personas ven el mismo orden de departamentos, pero alguien puede no entender por qué suma algo que no ve |
