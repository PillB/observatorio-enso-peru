# «Alimentos» con los mandos de «Cómo amaneció»: periodo, indicadores y fórmulas

Pedido de la persona a cargo del 30 de diciembre: mirar los datos desde noviembre, el último mes, la semana y hoy; cambiar las fórmulas; elegir varios indicadores en cada sección, y explicar cada
cifra al pasar por ella. Solo de alimentos. Va sobre la página del PR 496. Guía: `docs/tablero/alimentos-periodos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Había un solo corte, diciembre frente a noviembre. El 30 de diciembre el limón subió 148 % en un día al por mayor en Lima y la página no lo mostraba | `test_el_limon_salta_al_por_mayor_en_lima_antes_que_en_las_ciudades` |
| R1 | Los mismos botones, nombres y ventana que «Cómo amaneció», sin que lo de una pantalla cambie la otra | `test_el_periodo_de_esta_pagina_no_cambia_el_de_como_amanecio` |
| R2 | 176 000 filas diarias del SIEA. Con ellas se rehizo el alza mensual de la papa y coincide con la foto, que se armó aparte. Las fuentes que no entraron están en la guía | `test_diciembre_frente_a_noviembre_sale_igual_que_en_la_foto_mensual` |
| R3 | Alternativas abajo | `test_en_la_semana_se_promedia_y_en_lo_demas_vale_la_ciudad_del_medio` |
| R4 | Revisión en contra, abajo | `test_cada_periodo_cambia_toda_la_pagina` |
| R5 | Cuentas en Python sin red; en la página, un documento con la misma forma y otras cifras, que las vistas dibujan sin saber cuál es. La ventana es común: `mandos-suyos.js` | `tablero-alimentos-periodos.test.mjs` |
| R6 | Cambios a propósito en el código, abajo | `test_una_variedad_que_deja_de_reportarse_no_mueve_el_precio` |
| R7 | En el navegador, a cinco tamaños: cada periodo, medida, indicador, columna, fórmula y globo; sin los archivos nuevos, con datos vencidos y en papel | `test_tablero_alimentos_mandos.py` |
| R8 | Falta quien corra los dos programas cada día: la renovación está en espera. Las cifras de documentos se escriben a mano y vencen | `test_un_dato_general_vencido_dice_atrasado` |

## Alternativas

| Decisión | La otra ruta | Por qué no |
|---|---|---|
| Un archivo con los cuatro cortes ya calculados (62 KB) | Enviar los precios diarios y calcular en el navegador | Son 176 000 filas, y la cuenta quedaría sin las pruebas de Python |
| Derivar otro documento y dibujarlo con las mismas vistas | Una vista por periodo | Cuatro copias que se separan con el primer arreglo |
| Ventana común con lo que cada subpestaña declara | Copiar la de «Cómo amaneció» | La próxima subpestaña la copiaría otra vez |
| Fórmulas con campos fijos | Una celda para escribir, como en Excel | Un error de escritura daría una cifra falsa, y habría que ejecutar texto de la persona |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que «Hoy» se lea como hoy, si las ciudades reportan tres veces por semana | Fixed: la línea de arriba dice el día y cómo reportan |
| Que un domingo parezca escasez en Lima | Fixed: se compara con el mismo día de la semana, y con un día no se declara un alimento en riesgo |
| Que en la semana nadie salga crítico y se lea como que todo está bien | Trade-off T907: el corte es de un mes; la guía y el método lo dicen |
| Que «108 % del sueldo mínimo» se tome por la canasta del INEI | Fixed: dice «Estimado», y su nota, de dónde sale y qué le falta |
| Que alguien esconda una alerta al elegir indicadores | Fixed: los números se agregan y las tarjetas no se reemplazan |
| Que una fórmula guardada ejecute código o deje la página en blanco | Fixed: solo identificadores y números; una que no se entiende se salta |
| Que un archivo nuevo no llegue y se lleve la página | Fixed: se ve el último mes y se dice |
| Que la semana tenga dos cifras: la arveja decía +7,2 % en «Esta semana» y +6,6 % en «Última semana» | Fixed: el cuadro y la columna usan la misma cuenta |
| Que la nota no salga al pasar por la mitad de la celda | Fixed: la marca pasó del número a la celda entera |

## Cambios a propósito

25 cambios en las cuentas, uno por vez: 20 hacían fallar una prueba. Los otros cinco pidieron pruebas nuevas: el básico en riesgo con un solo día y con su corte, el límite justo de una fórmula, la leche por kilo
y no por lata, y una columna sin dato. Con ellas caen los 25.

## Trade-offs

| ID | Decisión | Alternativa | Costo |
|---|---|---|---|
| T905 | Se abre en «Último mes» | «Desde el 1 nov», como «Cómo amaneció» | Las dos pantallas abren en periodos distintos; a cambio, la página del PR 496 no cambia para quien no toca nada |
| T906 | En la semana y hoy, un alza se avisa desde 10 % | 30 %, como en el mes | Más avisos de alzas que se deshacen; se confirma al por mayor |
| T907 | Los cortes del costo de lo básico no cambian con el periodo | Cortes propios para siete días | En una semana casi nunca habrá un departamento crítico |
| T908 | Las series del BCRP se copian a mano | Un lector | Vencen si nadie las escribe; el sitio pide una comprobación que no se rodea |
| T909 | La medida va aparte del alimento en el mapa | Una lista con todas las combinaciones | Un control más |
