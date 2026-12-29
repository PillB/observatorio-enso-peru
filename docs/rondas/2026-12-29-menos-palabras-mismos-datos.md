# Menos palabras, los mismos datos (2026-12-29)

Las dos pantallas decían de más, y al recortarlas se habían ido datos que hacían falta. Esta ronda quita lo primero y recupera lo segundo.

## Decisiones

| N.º | Decisión | Alternativas | Lo que se paga |
|---|---|---|---|
| T354 | Un semáforo es su color y su forma, sin palabra: relleno, lo pone una institución; en contorno, el equipo. La palabra queda para el lector de pantalla, y el cálculo, al tocarlo | Palabra corta; solo color | Quien no conoce las formas depende de la leyenda de arriba. Solo color fallaba en grises y con daltonismo |
| T355 | «Proy.» en vez de «Pronóstico», y nada en lo que ya pasó | «Ya ocurre» y «Pronóstico» en todos | La abreviatura se explica al pasar por encima |
| T356 | Cada dato que estaba antes tiene su sitio: crecimiento y acumulado, muertes, damnificados y afectados, alimentos, zonas y lo segundo de cada bloque interno. `tablero-catalogo.json` los lista y `tablero-no-se-pierde.test.mjs` falla si falta uno | Dejarlo a la revisión | Quitar algo a propósito obliga a cambiar también la lista |
| T357 | La maqueta se mide: `test_tablero_maqueta.py` compara las cajas (columnas, encimes, renglones que empiezan con un signo) con cifras de una a seis dígitos | Mirar capturas | Tarda unos 40 s más |
| T358 | Botones y etiquetas ocupan la mitad. La «i» se ve de 12 px y se toca en 24; las capas del mapa miden 18 px con 6 de separación, que es lo que WCAG 2.2 admite. En el teléfono siguen de 44 | Letra también a la mitad, que daba 6 px | En pantalla de escritorio hay que apuntar algo mejor |
| T359 | Por zona se muestra el valor más alto y quién lo tiene | Promedio | Un promedio escondía el departamento peor |
| T373 | Las enfermedades van de a dos por renglón; lo que suman desde noviembre, debajo de su cifra. Una prueba mide esa forma | Un renglón entero por enfermedad: se probó y se descartó porque rompía la forma de los demás temas | «13–19 dic» en vez de «del 13 al 19 dic»; entero, en su ventana |
| T361 | `tools/tablero_mutantes.py` quita una pieza a la vez y exige que alguna prueba falle; antes comprueba que sin quitar nada pasan | Confiar en la cobertura | Unos 4 minutos, a mano y no en cada cambio |
| T362 | Si el reporte de fallecidos se atrasa, su cifra sigue con su fecha | Esconderla, como antes | Puede quedar corta; por eso dice «al menos» |
| T374 | Se queda la letra de ahora | Texto un paso mayor; cifras un paso mayores | Con texto mayor la portátil se pasa 84 px; con cifras mayores, «2026» queda solo en un renglón |
| T375 | El contraste se mide contra los píxeles que hay detrás de cada texto, con `tools/tablero_legible.py`: 4,5 en texto y 3 en texto grande e íconos (WCAG 2.2 AA), en claro y oscuro, con ventanas, plegado, sin dato, en la sala y en el celular | Calcularlo del CSS, que no ve tramas, transparencias ni el mapa | Unos 40 s más de pruebas |
| T376 | El amarillo del semáforo lleva borde oscuro, y el rojo, el ámbar y el verde se separan más en luz | Un amarillo oscuro sin borde: con daltonismo era igual al ámbar | El rojo claro es algo más oscuro que el del mapa |
| T377 | La cifra de un departamento va en la tinta de su tono, con el borde de ese mismo tono | Tinta negra con borde blanco en todos | Sobre los tonos oscuros el número es blanco y en los claros, negro |
| T378 | El kilo de papa va en Servicios esenciales, en el mismo renglón que los alimentos que llegan a Lima; en una portátil, los dos en breve | Un número grande más, que no entraba | En la portátil, «frente a los cuatro lunes anteriores» y la hora se leen en su ventana |
| T379 | Lo dicho por autoridades se abre aparte, desde el pie, y lo primero que dice es que no está comprobado | En el titular o en su tema, como un dato más | Hay que tocar para leerlo; en la sala no sale |
| T396 | El año de los fallecidos sale del nombre que publica el boletín; sin año, va hasta qué día cuenta | El año de la fecha del dato, que en enero ponía 2027 a la semana 52 de 2026 | Si la fuente deja de escribir el año, se lee «hasta el 2 ene» |
| T420 | Camas y dengue por venir se cruzan solo con camas de hoy y en los departamentos del pronóstico; lo que falta se dice | Usar la última cama conocida | Más «s/d» y «al menos» |
| T382 | Lo cercano es hoy y tres días más para la lluvia, los ríos y los deslizamientos, y dice qué días llegaron. Los tres números del dengue son de las cuatro semanas de su pronóstico, y cada uno lleva su periodo | Tomar el peor día de todo el modelo | Lo del quinto día se ve en el mapa y no en la tarjeta |
| T383 | Un cierre sin kilómetro no suma lugares: la cuenta pasa a «al menos» | Contar cada registro, como antes | Puede quedar corta, y por eso un titular menos |
| T384 | En la sala, cada proyección lleva quién y hasta cuándo, los cuatro números sanitarios se ven, y la semana y el año van una vez por tema | La fecha en cada número, que se pasaba 32 px | El crecimiento y lo acumulado no salen en la sala |
| T385 | Tocar la luz la explica y no cambia el mapa; con el teclado la explica el foco de su número | Un botón aparte, que duplicaba las paradas del teclado | Tocar justo la luz no elige el número |
| T421 | En la tarjeta el cambio va con signo («+39 % en 2 sem al 12 dic») y un solo «al menos» cubre fallecidos, damnificados y afectados; el total de estaciones va sin su palabra | Bajar la letra | «subió», «bajó» y «estaciones» quedan en la ventana. De madrugada, con «ayer» en cada hora, la portátil se pasaba 19 px |
| T422 | Si lo primero que trae un modelo es del quinto día, el mapa muestra ese día con su fecha y la tarjeta dice desde cuándo hay dato | «No llegó este pronóstico», que era falso | El mapa y la tarjeta miran días distintos, y los dos lo dicen |
| T423 | En «Lo que viene» la luz es la del peor nivel previsto, lo cuente o no el número, y la tarjeta dice cuántos departamentos van en él. En verde con lluvia fuerte probable no hay luz | Contar solo desde el rojo, que daba «Sin peligro» con ríos en naranja | Un tema puede quedar sin luz aunque su modelo esté en verde |
| T424 | Lo expuesto a ríos en rojo se mira por departamento y día: sin la lista de uno en rojo, «al menos»; sin ninguna, falta | Cero si llegó cualquier día | Menos cifras cerradas cuando el modelo llega a medias |
| T404 | En la sala, la fecha de un número atrasado va al pie del tema, una vez por fecha | Junto a cada nombre: con las cuatro atrasadas la pantalla se pasaba 8 px | Hay que mirar el pie; la trama del número avisa |
| T405 | En la sala, la marca de subió o bajó va debajo de la luz | A la derecha, donde tapaba «leptospirosis»; o más chica, bajo los 24 px que pide la sala | La marca queda lejos del nombre y cerca de la cifra |
| T406 | La trama de «sin dato» se define una vez, en la página | Un id por mapa, que cambiaría el dibujo en cada lectura | Quien use el mapa en otra página tiene que llevar la trama, o verá un gris liso |
| T407 | En la sala, los rojos de departamento van al pie de su tema, los dos primeros con nombre | Junto a cada nombre, donde no entran | Con más de dos, el resto va contado y no nombrado |
| T408 | En papel, la columna de los temas es más ancha y el mapa más angosto, sin las «i» y con letra de 11 px | Una hoja más | El mapa sale más chico; antes se cortaban «Sistema sanitario» y «Entorno» |
| T409 | Con colores forzados, la leyenda y la lista conservan los colores del mapa, y lo elegido usa el del sistema | Marcas nuevas en cada cuadro | Son los únicos colores propios que quedan en ese modo |
| T410 | «Sin peligro» solo si el modelo llegó con los 25 departamentos, todos sus días y a su hora; si no, el tema va sin luz y el mapa dice «sin peligro en los días leídos» | Verde con lo que llegó | Con el modelo atrasado no hay verde aunque todo esté en cero |
| T411 | Una probabilidad fuera de 0 a 1, un nivel que no existe o un lugar que no es de ningún departamento no se muestran | Mostrarlos con una marca | Un rojo con el código dañado no se ve; el recolector ya lo rechaza antes |
| T413 | Verde pide cada departamento y cada día que ese modelo publica (siete el de ríos, tres el de deslizamientos) y la ficha de su corrida. En el mapa, al que le falta un día va con la trama de «Sin dato» | Solo quitar la luz del tema y dejar el departamento en verde con un texto | Un hueco de un día deja ese departamento sin color aunque los otros tres sean tranquilos |
| T414 | Lo expuesto junto a un río en rojo se da por leído solo con una fila en rojo de ese departamento y día | Aceptar cualquier fila | Ninguno conocido: el recolector saca el rojo de esas mismas filas |
| T415 | Los tonos bajos del mapa llevan contorno propio, a 3 a 1 o más contra ellos y contra el fondo, en claro y en oscuro | Subir los tonos | Más líneas a la vista donde hay poco riesgo; subir los tonos borraba la escalera entre niveles |
| T416 | En el teléfono, la «i» se toca en 44 de ancho por 40 de alto y el color del tema en 44 de alto, sin verse más grandes. La luz dentro de una cifra sigue en 24 | Dibujarlos de 44 px | Se pidió que fueran la mitad de chicos; y agrandar la luz de la cifra le quitaría toque a la cifra. Todo cumple los 24 px de WCAG AA |
| T417 | Se quedan «Contar:» y «Dónde coinciden más temas» en el mapa | Borrarlos por repetidos | Dos rótulos más: el primero dice qué hacen las casillas, y el segundo es el único título del mapa en la sala y en papel, donde no hay botones |
| T426 | Si la capa no trae el día elegido, el mapa muestra los días cercanos y su título lo dice: «Deslizamientos, hasta el mar 5; sin dato del dom 10» | Conservar el día y dejar el mapa entero en «Sin dato» | El color no es del día pedido; a cambio, pasar de una capa a otra nunca deja el mapa vacío, y el pedido se recuerda al volver |

## Causa raíz

* **Datos que se perdían al rediseñar.** Las pruebas miraban que la pantalla cupiera y cumpliera reglas, y ninguna tenía la lista de lo que debía estar. Ahora la hay.
* **Pruebas que pasaban sin mirar.** Dos de dieciséis piezas se podían quitar sin que nada fallara: la medida del acumulado aceptaba que no hubiera acumulado, y nadie medía la «i».
* **Una fuente que cambia de forma.** Quince formas raras sobre seis números hallaron tres fallas: un reporte de muertes sin fecha botaba la pantalla entera; los fallecidos por
  huaicos salían en Inundación si faltaban los de lluvias; y un atraso los borraba. Quedan en `tablero-fuentes-raras.test.mjs`.

## Qué puede fallar

* **Una letra más ancha que la nuestra.** Se probó con las dos, a 1366 × 768, 1366 × 625 y 1920 × 1080, y en la sala.
* **Un día sin datos.** «Sin dato» se escribe con palabras: ahí no hay forma que mostrar.
* **Una ventana de menos de 680 px de alto.** Lo segundo de cada bloque interno pasa a su ventana de detalle.
