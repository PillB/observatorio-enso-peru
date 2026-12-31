# Flechas y pronóstico al personalizar: segunda vuelta

Une lo de los PR #574 y #576 (otro equipo) y corrige lo que les faltaba. El pedido del dueño, del 31 de diciembre: «when you in personalizar menu
change the indicador for another we no longer see the up and down arrows», el cambio al lado de la flecha con su referencia, un pronóstico de la
semana próxima con el método que mejor funcione en cada indicador, y un aviso chico donde todavía no hay datos.

| Ronda | Qué se hizo | Prueba |
|---|---|---|
| R0 | Medir los 79 indicadores del menú en cada periodo, con el documento real del 29/12. En «Hoy» tenían flecha 3 en `main`, 14 en #574 y 23 aquí. En «Desde el 1 nov», que es como abre la página, #574 no sumaba ninguna: 19, 19 y 33 | `tablero-tendencia-indicador.test.mjs` |
| R1 | Aceptación: elegir la ocupación de cuidados intensivos y ver flecha, cifra y referencia en los cuatro periodos | «sin 2025 para comparar, el elegido conserva la flecha» en `tablero-tendencia-indicador.test.mjs` |
| R2 | Validar con orígenes que avanzan en el tiempo y contra el método ingenuo: [Hyndman, FPP3, 5.10](https://otexts.com/fpp3/tscv.html). Ya estaba en #574 y se conserva | «constante» y «tendencia» en `tablero-tendencia-indicador.test.mjs` |
| R3 | Un total del año siempre sube. Sin flecha, el error que reportó el dueño seguía; con la del total, siempre diría que empeora. Va la de lo nuevo por semana, y lo dice | «un total del año lleva la flecha de sus casos nuevos» |
| R4 | Rojo antes: domingos y feriados. Las camas de dengue en UCI se comparaban contra ayer, y un domingo informan menos hospitales | «las camas no se comparan contra ayer», «la flecha de un feriado lo dice» |
| R5 | La referencia dice la comparación de verdad (`contraQueCorto`); lo que se lee va en `pronostico-vista.js`, sin palabras del programador | «la referencia al lado del cambio», «no lleva palabras del programador» |
| R6 | En Chromium, a 1366 y a 390 px, con recarga | `test_personalizar_no_pierde_flecha_y_pronostico_en_uci` |
| R7 | Las semanas de antes de noviembre van aparte: ninguna suma de la temporada las cuenta. Una serie que se corta vuelve al aviso de que faltan datos, y una que crece pasa sola al pronóstico | `test_previos_son_las_semanas_seguidas_de_antes_y_solo_en_el_pais`, «la elegibilidad se activa sola» |
| R8 | Lo que no se hizo está abajo | Sin prueba: es el informe |

## Las dos fallas de #574 en la CI

- `test_personalizar_no_pierde_flecha_y_pronostico_en_uci`: la página volvía a leer todo después de recargar y pasó de los 5 s que espera la
  prueba. La copia de la pantalla del error ya traía la flecha. Ahora la prueba espera a que la página termine de leer (`asentada`).
- `test_agrandada_la_flecha_no_tapa_la_i`: no era la flecha. La prueba tocaba el tema y dejaba el puntero quieto; al correrse la ventana, quedaba
  sobre un número y se abría su explicación. Con las tarjetas más altas cayó en otro sitio. Con el puntero fuera no hay nada tapado, y en `main`
  tampoco: la prueba aparta el puntero, espera a que esa explicación se cierre y sigue midiendo lo mismo.

## El pronóstico hablaba de otra medida que el número

Lo encontró Mirloct al revisar #588: «2491 cortes de agua nuevos · Próx. sem. ≈ 30,9» parecía una caída. En un periodo, el agua y las vías cuentan los que
empezaron, y su historia es de los que siguen abiertos. Al recorrer todos los indicadores en los cuatro periodos salió otra igual: «120.850 casos de
dengue · ≈ 25.833», un total de semanas al lado de una sola. Ahora dice «≈ 30,9 en curso» y «≈ 25.833 más»; en «Última semana» no lleva «más», porque los
dos son de una semana. La prueba «en cada periodo, el pronóstico mide lo mismo» los recorre todos, con historia de sobra para que ninguno se calle.

## Lo que se acepta

- La flecha y el pronóstico ocupan uno o dos renglones en cada número elegido. En 1366 × 768, con tres temas cambiados, el último queda fuera de la
  vista, y la página lo nombra («Fuera de la vista»).
- En los números de siempre, la tarjeta no cambia: su pronóstico se lee en la «i».
- La historia de cada enfermedad y de cada precio empezaba en octubre o noviembre, y con 8 o 9 semanas no se podía probar ningún método. Las semanas de
  antes ya estaban en la memoria del robot y en `data/tablero/series-referencia.json`: ahora van en `previos`, hasta 26, solo para el pronóstico.
  Con el documento del 29/12 pasan de 8 a 16 los indicadores con pronóstico; las enfermedades se suman cuando el robot publique el campo.
- Diarrea, neumonía e infecciones respiratorias pueden seguir sin pronóstico: su sala publica con unas tres semanas de atraso, y no se estima tan lejos.
- En cebolla, tomate y zanahoria gana repetir el último valor. Es lo que se muestra, y la ventana lo dice.
- El error se mide en las mismas semanas con que se elige el método: es un poco optimista. No es un rango.
- Los avisos oficiales, los mapas de modelos y las notas de prensa no llevan pronóstico estadístico.
- La cifra de «Bajó 0,3» en los precios ahora es su porcentaje.
- No revisado por DOM, DSV ni UXA.
