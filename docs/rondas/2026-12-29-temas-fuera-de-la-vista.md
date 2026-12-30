# 2026-12-29 · Lo que queda fuera de la vista se nombra, con su color

Sigue a [«Frente externo» angosta se corre por dentro](2026-12-29-frente-externo-se-corre-por-dentro.md). Al revisarla se midieron 648
combinaciones de diseño, ventana, letra, anchos y secciones plegadas. Quedaban dos cosas.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | 1: con la sección en 34 %, de 1 a 4 temas quedan debajo, y uno era «Servicios esenciales» en rojo. La sombra dice que hay más, no que es rojo. 2: «Números arriba» y «Tabla por departamento» crecían hasta 181 px sin tocar nada, y hasta 514 px al plegar «Frente externo», con 500 px vacíos al lado. Eso ya pasaba antes | `test_el_renglon_muestra_el_rojo…`, `test_con_los_temas_arriba…` |
| R1 | Un renglón al pie de la lista nombra cada tema que no se ve, con su luz y hacia dónde está; un toque lleva a él. En esos dos diseños la página no crece desde 1280 × 600. Papeles: UX, QRE | Las de R0 |
| R2 | [NN/g](https://www.nngroup.com/articles/illusion-of-completeness/): 6 de 8 personas no notaron que había más abajo; hay que decirlo con claridad. [Baymard](https://baymard.com/blog/inline-scroll-areas): una zona que se corre dentro de la página se usa muy poco, salvo en paneles al lado de otros. [SINTEF](https://www.sintef.no/globalassets/project/hfc/documents/ya-711-principles-for-alarm-systems-design.pdf): el estado crítico queda siempre a la vista. [Regla de axe](https://dequeuniversity.com/rules/axe/4.11/scrollable-region-focusable): lo que se corre se alcanza con el teclado | `test_el_renglon_muestra_el_rojo…` |
| R3 | 1: dejar que crezca la página (T461; el mapa se pierde de vista). 2: solo la sombra (esconde el rojo). 3: «Debajo: 2 temas, 1 en rojo» (no dice cuál, y al correr la lista también faltan temas arriba). 4: subir el mínimo (quita el mapa grande, que era el pedido). Elegida 5: nombrarlos, en las dos direcciones | La de R0 |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `fuera-de-vista.js` decide cuáles; `pantalla1.js` los dibuja; `app.js` avisa que se dibujó | `tablero-fuera-de-vista.test.mjs` |
| R6 | Seis diseños, nueve repartos y cinco ventanas de 1100 × 545 a 1920 × 1080, con las dos letras. Al quitar cada pieza, su prueba falla: el aviso del alto, el de correr la lista, el alto fijo, el de después de dibujar, el salto, el orden, el color y la barra acostada | `test_el_renglon_nombra…`, `test_con_los_temas_arriba…` |
| R7 | Un tema nuevo entra solo al renglón. Un dato nuevo no lo borra. Si la fuente cambia y la lista crece o se achica, se mide otra vez | `test_el_renglon_sigue_al_borde…`, `test_el_renglon_no_sale_si_todo_se_ve…` |
| R8 | La revisión automática y la del equipo que informó el problema van en el PR. Falta el dedo en un iPad y mirarlo con las personas que lo usan | Ninguna |

## Qué falló en el proceso

T461 aceptó que la página creciera «un poco». Se midió con un día más liviano que el del 29 de diciembre y solo en algunos diseños. La
persona que lo usó encontró 392 px. Desde ahora estas pruebas recorren los diseños con el día de verdad y con la letra ancha.

El PR se envió con cinco archivos de pruebas de navegador y no con los demás del tablero: la prueba de los seis diseños, que cuenta como salido
lo que queda bajo el borde, falló en GitHub media hora después. Un cambio de estilo del tablero corre todos los `test_tablero_*` antes de enviarse.

## Compensaciones

- **T590.** Mientras la lista no entre entera, el renglón ocupa el alto de los cinco nombres, dos líneas en 1366 × 768, aunque en ese momento nombre uno. A cambio, la lista no se mueve al correrla.
- **T591.** Reemplaza a T542. En «Números arriba» y «Tabla por departamento», el mapa y «Frente interno» se corren por dentro si no entran, con su sombra. En una ventana de 600 px el mapa mide unos 98 px de alto.
- **T592.** Reemplaza a T429. «Con departamentos» corre su lista siempre, y no solo con anchos propios: a 1280 × 600 la página se deslizaba hasta 52 px. Ahí «Sistema sanitario» queda debajo, y el renglón lo dice.
- **T593.** Por debajo de 600 px de alto (1100 × 545) la página todavía se desliza en varios diseños. Achicar más la letra la haría difícil de leer.

## Decision red team

1. El renglón cambia de alto al correr la lista y corta el último tema justo al llegar. Fixed: el alto es uno solo (`test_el_renglon_nombra…`, `test_angostar_frente_externo…`). Pasó en la primera versión, que además nombraba un tema menos en «Columnas» a 1920 × 1080 con la letra ancha.
2. Llega un dato mientras se lee el final, y la lista salta o el foco se pierde. Fixed: se mide sin esconder el renglón, y antes que el mapa (`test_el_renglon_sigue_al_borde…`).
3. Al tocarlo se corre la página y se pierde el titular. Fixed: se corre solo la lista (`test_el_renglon_muestra_el_rojo…`).
4. Al plegar, un renglón vacío o un nombre cortado. Fixed: sin nada abierto queda una barra acostada, y su alto pasa al mapa (`test_con_los_temas_arriba…`).
5. Donde no falta nada queda una raya que parece un error. Fixed: la sombra va 2 px adentro; se vio en el motor de Safari (`test_donde_no_falta_nada_no_queda_una_raya…`).
6. El aviso del cambio de alto cambia el alto que observa, y Safari da un error en la página. Fixed: se mide en el cuadro siguiente (`test_medir_el_renglon_no_vuelve_a_llamar…`). Salió al probar en el motor de Safari; Chromium y Firefox no lo informan.
7. Al correrse por dentro, un texto que de verdad no se alcanza pasa por uno que se alcanza. Fixed: la medida de los seis diseños acepta solo lo que su caja recorre (`test_todos_los_disenos_dicen_lo_mismo…`).
