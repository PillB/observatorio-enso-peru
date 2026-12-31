# Las opciones de «Personalizar», todas juntas

Pedido del propietario del 30 de diciembre de 2026: probar con Playwright todas las combinaciones de «Personalizar», que se apliquen bien
y que nada se desborde, se pise ni choque con otro estilo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Cada opción tenía su prueba; ninguna las cruzaba | `test_cada_diseno_con_cada_estilo_se_aplica_entra_y_no_pisa_nada` |
| R1 | Que nadie arme una vista que se rompa, y que la sala, que nadie toca, entre siempre. Papeles: UXA, QA y accesibilidad | La misma, y `test_en_la_sala_entra_con_cada_estilo_marcas_y_periodo` |
| R2 | Con todo son millones. Se corrieron las 8.064 de diseño, estilo, plegadas, marcas y periodo en cuatro pantallas; y 404 mezclas en las que aparece cada trío posible de 14 factores (también indicadores, fórmulas, cálculo del color, orden, quitados, anchos, modo, letra y tamaño) | Sin prueba: es la medición. Lo que halló queda en las de esta tabla |
| R3 | Cinco salidas para la página que crecía. 1: achicar la letra (baja de lo legible). 2: dejar que crezca (tapa «Lo próximo» y vacía las columnas). 3: arreglar cada diseño por separado (son 36 parejas). 4: quitar textos. Elegida 5: que toda vista propia se corra por dentro, como ya lo hacía «Con departamentos» | `test_con_muchos_cambios_y_dos_plegadas_la_pagina_no_crece` |
| R4 | Qué podía fallar: que la prueba diera por bueno lo que no mira, que el arreglo tocara la vista de siempre, que el teléfono se corriera de lado | `test_cada_diseno_con_cada_estilo_se_aplica_entra_y_no_pisa_nada` a 390 px, y las `test_tablero_*` que ya había |
| R5 | `tablero.css`, `tablero-estilos.css`, `pantalla1.js` y `personalizar.js` | `test_tablero_combinaciones.py` |
| R6 | La primera clase nueva se llamaba igual que otra y corría el teléfono de lado 1.190 px: se renombró a `tb-cabe`. El detector de encimados contaba texto recortado y dio una falla falsa: se corrigió. Con los temas más anchos en la sala, la flecha de «neumonía» caía sobre el renglón de abajo | `test_cada_diseno_con_cada_estilo_se_aplica_entra_y_no_pisa_nada`, `test_la_marca_de_subio_o_bajo_no_tapa_nada` |
| R7 | T710 a T712. La revisión halló una vista que entraba y se escondía: se midieron 72 vistas por pantalla con y sin el lugar de la barra | `test_lo_que_entra_sin_el_lugar_de_la_barra_se_ve_entero` |
| R8 | Falta medir en Safari y Firefox. «Lectura» llegó a main mientras se hacía esta ronda, y se cruzó con lo demás en 342 mezclas por pantalla | `test_con_lectura_agrandada_las_pestanas_no_se_cortan_ni_la_pagina_se_corre_de_lado`; Safari y Firefox, sin prueba: no están en este equipo |

## Qué fallaba

| Falla | Dónde | Ahora |
|---|---|---|
| La página era más alta que la pantalla, hasta 347 px | Diseños «Ya ocurre y puede pasar» y «Sin lista», marcas o dos secciones plegadas | Cada sección se corre por dentro |
| «Vista personal: …» ocupaba hasta doce renglones y empujaba todo hacia abajo | Con tres cambios o más | Dice «6 cambios»; cuáles, al pasar por encima y en la ventana que abre |
| El título de un tema pisaba al del tema de al lado | «Números arriba» y «Tabla por departamento», con marcas | Parte en dos renglones |
| «falta otro dato» pisaba «promedio 1,47» | Color por promedio, con letra ancha | Parte en dos renglones |
| Los botones de periodo se salían de «Frente externo» | Con marcas, en una columna angosta | Bajan de renglón |
| En la sala se cortaba el último renglón, hasta 63 px | «Desde el 1 nov» y «Último mes», con marcas o en «Prensa» y «Señal». Con letra ancha, también sin elegir nada | El mapa cede ancho a los temas |
| «1 vencido» salía negro sobre negro, y la franja negra se salía 4 px | «Señal», con una sección plegada | Se lee, y la franja mide lo que su sección |
| El ámbar tenía 2,93 de contraste, y el mínimo es 3 | «Fichas», en claro | 3,2 |
| Las pestañas quedaban en una columna de 70 px, cortadas | «Lectura» agrandada y con más espacio, con «Frente externo» plegado | Bajan a su propio renglón |
| Los últimos 61 px de «Frente externo» quedaban escondidos sin decirlo. Lo halló la revisión de pillb1 en este mismo cambio | «Prensa» con «Hoy», a 1920×1080 | El lugar de la barra se reserva solo si la lista se corre (T710) |
| El botón de un tema fuera de la vista decía «Ámbar», y no que un rojo de adentro no cuenta. Lo halló la revisión de Codex, como las tres filas que siguen | Con otro método o pesos | Lo dice, y también si falta otro dato |
| Plegar algo en «Lo que viene» hacía que «Cómo amaneció» se corriera por dentro | «Medidas» o el mapa de allá, plegados | Cada pantalla mira solo lo suyo |
| «Novedad siguiente» dejaba la novedad tapada en su lista | Con «Repaso de novedades», en una vista propia | La lista se corre hasta ella |
| Pasar la letra de 150 a 200 % achicaba el titular de 32,4 a 30,4 px | Teléfono de 320 px, con más espacio | El límite vale en todos los tamaños (T712) |
| La vista de siempre quedaba unos 3 px más alta que la ventana: la regla que baja los periodos de renglón valía para todas. Se halló al volver a correr `test_con_lo_que_va_hasta_hoy_la_pantalla_entra`, y se corrigió después de unir el #490 | Con letra ancha, a 1920×1080 | La regla vale solo en una vista propia |
| La página se corría de lado hasta 55 px en un teléfono | «Lectura» al doble, con vista personal | El rótulo y el titular entran en el ancho |

## Cómo se comprueba

`python/tests/test_tablero_combinaciones.py`, con los datos del 29 de diciembre. Se quitó cada arreglo por separado, 21 en total, y además se hizo que las marcas no llegaran
a la pantalla: en las 22 veces falla al menos una prueba.

También se corrieron una vez, sin dejar prueba propia porque no hallaron fallas: «Lo que viene» (288 combinaciones de estilo, orden, plegadas y marcas en
cinco tamaños); cada control de la ventana, tocado, deshecho, recargado y devuelto a la vista original; pasar de una vista a otra contra abrir
la página con la segunda; y papel y sala contra la vista de siempre.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T710 | Toda vista propia se corre dentro de cada sección | Que la página crezca | Un tema puede quedar fuera de la vista; el renglón «Fuera de la vista» dice cuál y lo lleva ahí. El lugar de la barra se reserva solo cuando hace falta. La vista de siempre no cambia |
| T711 | En la sala, el mapa de «Cómo amaneció» pasa de 38 a 30 partes de 100 | Achicar la letra, que allí no baja de 24 px | El mapa se ve algo más chico, también sin personalizar nada |
| T712 | En un teléfono y con más espacio, el titular se limita al ancho de un teléfono | Partir «Panamericana» en dos renglones | Ese titular crece algo menos que el resto del texto |

## Qué puede fallar

* En «Números arriba» y «Tabla por departamento» los temas van siempre enteros (T591). Con cuatro números por tema y fórmulas propias, la página
  todavía crece hasta 43 px a 1100×768, y hasta 70 px en una ventana de 600 px de alto. No se corta ni se pisa nada: se baja.
* En esos dos diseños, en una ventana baja, los números dentro del mapa quedan muy chicos. La lista de al lado los repite.
* En «Prensa», con «Lectura» al doble y más espacio, la página todavía se corre 2 px de lado.
* Si a «Frente externo» le faltan pocos píxeles, al reservar la barra y el renglón de avisos se tapan entre 56 y 125 px del último tema.
  Antes el renglón callaba si se veían todos los títulos; ahora dice «el final de Sistema sanitario ↓».
* Se midió con los datos del 29 de diciembre y con los del día de prueba. Un texto oficial más largo puede ocupar más.
