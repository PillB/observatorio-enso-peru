# Menos texto de alimentos: la tarjeta del costo, sola, y «Servicios esenciales», sin alimentos

Se pidieron dos cosas. El párrafo bajo la cifra de la primera tarjeta de «Alimentos» no da información útil y debe salir. Los alimentos no van en «Servicios esenciales», porque ya tienen su propia ventana.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El párrafo repetía lo que dicen el mapa, la línea de arriba y la «i». En «Servicios esenciales» el ingreso a Lima y la papa repetían la ventana «Alimentos» | `tablero-alimentos-tarjeta.test.mjs` |
| R1 | Terminado: la tarjeta acaba en su cifra, y en «Servicios esenciales» no se lee ni «alimentos» ni «papa» a ningún tamaño | `test_servicios_no_lleva_alimentos_en_ninguna_pantalla` |
| R2 | Quitar solo los dos renglones no alcanza: lo que tiene corte y no se ve se nombra en «En rojo:» y da color. Lo mostró una prueba que ya existía | `tablero-no-se-pierde.test.mjs` |
| R3 | Entre esconderlos con CSS y sacarlos de la cuenta, se sacan: `CON_VENTANA` (`modelo1.js`) dice qué filas tienen su ventana, y de ahí leen el color, los rojos y «Personalizar» | `tablero-cinco-temas.test.mjs` |
| R4 | Revisión en contra, abajo | `tablero-formulas.test.mjs` |
| R5 | Los ocho críticos y cuánto dependen de la papa pasan a la «i» de la tarjeta. Los que no tienen dato siguen arriba de la página y en el mapa | `tablero-alimentos-cifras.test.mjs` |
| R6 | Las cifras de la «i» se cotejan con la misma cuenta hecha aparte que antes revisaba el párrafo | `tablero-alimentos-cifras.test.mjs` |
| R7 | En el navegador, con el día 29 de diciembre: celular, portátil y pantalla grande, hoy y en la última semana | `test_servicios_no_lleva_alimentos_en_ninguna_pantalla` |
| R8 | Lo que está en alerta sin número, como la emergencia de gas, ocupa la media fila que quedó libre cuando no hay fallecidos que la cierren | `tablero-cinco-temas.test.mjs` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Que un precio en rojo ya no ponga en rojo «Servicios esenciales» | Trade-off T1540: se ve en la ventana «Alimentos» y en «Detalle». El 29 de diciembre la tarjeta sigue en rojo por las vías y la energía |
| Que quien había elegido un precio en «Personalizar» lo pierda sin saberlo | Fixed: «Personalizar» avisa que se quitó |
| Que la falta del dato de alimentos deje «Incompleto» a un tema que ya no los muestra | Fixed: no cuenta, y la falta del agua sí |
| Que los críticos dejen de tener nombre | Fixed: están en la «i», en el mapa y en la tira plegada |
| Que los departamentos sin dato parezcan tranquilos | Fixed: se nombran arriba y en el mapa |
| Que quede código sin uso: el renglón sin cifra grande (`enLinea`) y el reparto de los precios (`esPrecio`) | Trade-off T1541: se quedan para no chocar con #622, que toca esos archivos |

## Mutaciones

Cada una se aplicó sola y se deshizo; todas hicieron fallar una prueba.

| Cambio | Archivo de la prueba que falla |
|---|---|
| Un precio en rojo vuelve a nombrarse en la tarjeta | `tablero-formulas.test.mjs` |
| «Personalizar» vuelve a ofrecer alimentos en la tarjeta | `tablero-cinco-temas.test.mjs` |
| La fila de alimentos vuelve a dar color | `tablero-formulas.test.mjs` |
| La falta de alimentos deja incompletos los servicios | `tablero-cinco-temas.test.mjs` |
| Vuelve el párrafo de la tarjeta, vacío | `tablero-alimentos-tarjeta.test.mjs` |
| La «i» deja de nombrar a los críticos | `tablero-alimentos-tarjeta.test.mjs` |
| La emergencia sin número baja un renglón | `tablero-cinco-temas.test.mjs` |
