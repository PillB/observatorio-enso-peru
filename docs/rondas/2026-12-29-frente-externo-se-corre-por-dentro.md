# 2026-12-29 · «Frente externo» angosta se corre por dentro

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Una persona del equipo informó que, al mover los bordes entre secciones, la página se desbordaba hacia abajo y los datos de «Frente externo» quedaban pegados. T461 lo aceptaba como «un poco»; con el día del 29 de diciembre eran 348 px en 1879 × 996 y 392 px en 1920 × 1080 | `test_angostar_frente_externo_no_alarga…` |
| R1 | Con anchos propios la página no crece, los cinco temas se alcanzan y sus renglones van separados. La vista de siempre no cambia. Papeles: UX, QRE | La misma, que fallaba con el código anterior |
| R2 | [WCAG 2.2, 2.4.11](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum) pide que lo que tiene el foco se vea, y [2.1.1](https://www.w3.org/WAI/WCAG22/Understanding/keyboard) que se llegue con el teclado | `test_con_el_teclado_se_llega_al_ultimo_tema…` |
| R3 | 1: subir el mínimo de «Frente externo» (no deja agrandar el mapa, que era el pedido). 2: juntar o achicar más la letra (es la queja). 3: dejar que corra la página (el mapa y lo interno se estiran y se pierden de vista). Elegida 4: cada sección se corre por dentro | La de R0 |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | Solo `tablero.css` | La de R0 |
| R6 | Cuatro repartos en tres pantallas, con la letra del equipo y con la ancha; y a la vista, con el día del 29 de diciembre, en claro y en oscuro | La de R0 |
| R7 | Un tema o un renglón más alarga la lista y no la página | La de R0 |
| R8 | Falta probarlo con el dedo en una tableta y en Safari y Firefox. No la revisó otra persona | Ninguna |

## Compensaciones

- **T540.** Reemplaza a T461. Con «Frente externo» angosta, los últimos temas quedan debajo y hay que correr la lista: su color no se ve de entrada. Antes también quedaban fuera de la pantalla. La franja roja y el titular no cambian, el estado de El Niño queda fijo al pie, y una sombra dice que hay más.
- **T541.** Los renglones se separan solo cuando la sección es más angosta que la de siempre. En la vista de siempre siguen juntos, porque ahí todo tiene que entrar sin correr nada.
- **T542.** «Números arriba» no cambia: sus temas van en un renglón y no en una columna. Ahí la página todavía puede crecer.

## Decision red team

1. Al llegar un dato nuevo, la lista vuelve arriba. Does not apply: la página cambia solo lo que cambió (`test_mientras_se_arrastra…`).
2. Crece mientras se arrastra y salta al soltar. Fixed: las mismas reglas valen durante el arrastre (`test_mientras_se_arrastra…`).
3. Con el teclado se llega a un botón que no se ve. Does not apply: el navegador lo trae a la vista (`test_con_el_teclado_se_llega_al_ultimo_tema…`).
4. Donde la barra se esconde, nadie sabe que hay más. Fixed: una sombra al pie de las tres secciones, que desaparece al llegar al final (`test_una_sombra_dice…`). La primera versión solo la ponía en «Frente externo»; lo halló la revisión automática.
5. Aparece una barra a lo ancho. Fixed: la prueba mide las tres secciones también de lado (`test_angostar_frente_externo_no_alarga…`).
6. En una ventana baja, una sección plegada no se corre y su texto se sale. Fixed: solo lo que se corre deja de empujar la página; una tira la empuja, como antes. La primera versión fijaba el alto y el estado de El Niño caía 76 px sobre «Lo próximo» en 1100 × 545; lo halló la revisión automática (`test_una_seccion_plegada_no_se_sale…`).
7. Se separan los renglones aunque nadie haya angostado «Frente externo». Fixed: el límite sigue a la ventana y queda entre 45 y 46 partes de 100 (`test_los_renglones_se_separan_solo_si…`). En rem, el ancho de siempre caía adentro.
8. El texto que solo lee un lector de pantalla se sale de la caja y alarga la página. Fixed: la caja lo contiene (`test_en_una_ventana_baja_lo_que_solo_lee…`).
9. La caja recorta el marco del teclado. Fixed: ahí el marco va por dentro (`test_el_marco_del_teclado…`). Los puntos 7 a 9 los halló la revisión automática.
