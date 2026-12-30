# 2026-12-30 · Efectos para notar lo que cambia

Pedido del propietario: animaciones, brillos y «rituales» que muestren lo actualizado y llamen la atención sobre lo importante, también en el
mapa, con investigación previa, en «Personalizar» y apagados de siempre. El detalle y las fuentes, en [efectos.md](../tablero/efectos.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que toca: el Tablero se redibuja cada minuto y un efecto atado a un elemento volvería a empezar; ningún dato se guarda en el navegador; otros dos hilos cambian el mismo menú («Aspecto» y «Lectura») y se acordó el lugar | `test_un_rojo_nuevo_queda_marcado_hasta_visto_y_no_vuelve_a_latir` |
| R1 | Meta: apagado, nada cambia; prendido, se nota lo nuevo sin fingir, sin repetir y sin moverse si no se quiere | `test_de_siempre_nada_se_marca_ni_se_mueve_aunque_llegue_un_rojo` |
| R2 | Diez fuentes leídas, entre estudios, normas y un juego. No se pudieron abrir las guías de parpadeo de las salas de control ni ISA-18.2, y no se citan | Sin prueba: es lectura |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `efectos.js`, `efectos-vista.js` y `tablero-efectos.css`; un campo `efectos` en `preferencias.js` que «Volver a la vista original» y «Deshacer» conocen | `tablero-efectos.test.mjs` |
| R6 | 22 mutaciones escritas a mano: con todas falla una prueba. Al principio cuatro pasaban; se arreglaron las pruebas, una línea sobraba y una mostró el fallo 6 de abajo | `test_tablero_efectos.py` |
| R7 | Si falla la lectura, la línea no late. Si se va la sesión, se olvida todo lo pendiente | `test_la_linea_late_una_vez_por_lectura_y_no_si_falla` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Animar toda cifra al cambiar, para todos | Quien no lo pidió vería moverse una pantalla de emergencias, y mostraría cifras intermedias que nadie publicó |
| Un panel de historial aparte | En CHEX no ayudó a quien hacía varias tareas a la vez |
| **Marcas en el sitio, más una barra en el lugar de «Lo próximo»** | Elegida. Va donde ya se mira, la pantalla no crece y se dice en palabras |

1. Todo brilla y nada llama la atención. Fixed: cinco a la vez como máximo, y el rojo nuevo primero.
2. Marea o provoca una crisis a alguien. Fixed: sin movimiento gana siempre, y nada late más de una vez por segundo
   (`test_nada_se_mueve_mas_de_cinco_segundos_ni_mas_de_una_vez_por_segundo`).
3. Un cambio de capa, de periodo o de lo que se cuenta parecería una novedad. Fixed: solo se comparan cuentas iguales
   (`test_cambiar_de_periodo_no_es_una_novedad`).
4. Festejaría muertes. Fixed: los fallecidos no brillan.
5. En el mapa el borde salía blanco, porque `tablero.css` le ganaba, y tapaba la cifra de Tumbes. Lo mostró la captura. Fixed: con su prueba.
6. Al vencer la sesión, el color de «Servicios» perdía lo que venía de adentro y salía como novedad. Fixed: al llegar o irse lo interno se
   empieza de nuevo (`test_al_vencer_la_sesion_no_queda_nada_de_adentro_en_la_barra_ni_en_la_voz`).
7. «Por habitante» pintaba distinto con los mismos datos y salía como novedad; una cifra de provincias se comparaba con una de departamentos si
   nadie la había visto; y un departamento que se quedaba sin dato no se marcaba. Los halló la revisión automática del PR. Fixed: con sus pruebas.
8. Nadie probó con usuarios si ayudan. Gap: preguntarlo en la reunión de diseños.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T660 | El repaso al abrir compara con la lectura anterior de cada fuente, y no con la última visita de la persona | Quien vuelve después de tres días no ve lo que cambió en esos tres días |
| T661 | «Visto» vale solo en esa pantalla y hasta cerrarla | Dos personas, o la sala y una portátil, tienen que verlo cada una |
| T662 | Con novedades, la barra toma el lugar de «Lo próximo» | Quien prende el repaso ve la lluvia prevista después de tocar «Visto», o en «Lo que viene» |
| T663 | La onda sigue solo la capa que se mira | Un cambio en otra capa no se ve en el mapa |
| T664 | En oscuro, el turquesa se parece al tono más alto de «Dónde coinciden» (13 a 15) | Se distingue por el borde grueso con su contorno, no por el color |
| T665 | Se siguen los cuatro periodos en cada dibujo, también con todo apagado, para tener con qué comparar al prenderlos | Unos 25 milésimos de segundo más por dibujo, medidos con el día real del 24 de diciembre |

## La revisión separada

No reviewed by UXA, DSV ni QRE: quien escribió el código no puede revisarlo.
