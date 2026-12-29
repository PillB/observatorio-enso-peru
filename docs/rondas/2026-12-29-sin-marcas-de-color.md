# El Tablero abre sin las marcas de color

Pedido del propietario del 29 de diciembre de 2026: que los cuadrados y rombos de «propuesta del equipo» y «aviso oficial» no se vean al abrir, para una
vista más limpia, y revisar las explicaciones y anotaciones.

## Qué cambió

* Al abrir, ninguna tarjeta de «Cómo amaneció» ni de «Lo que viene» lleva marca, y no está su clave arriba. Los números usan ese espacio.
* La barra de color al costado de cada tema se queda: dice su peor nivel.
* «Personalizar», «Marcas de color», las vuelve a mostrar, tal como estaban. También valen en la sala.
* Lo que solo decía la marca va en palabras: «8 dep. en rojo», «En rojo: hospitalizados por dengue», «1 de 1».
* Al pasar por un número sale cómo se calculó su color, su corte, de quién es y si eso ya ocurre. Antes hacía falta acertarle a la marca. Con el teclado sale igual, y la «i» no cambió.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T480 | Sin marcas de siempre, y una casilla para verlas | Quitarlas: quien no distingue los colores perdería la forma para siempre | De un vistazo ya no se sabe qué número está en rojo, solo qué tema. Se sabe al pasar por él, en su «i» o prendiendo las marcas |
| T481 | Las marcas se quedan en papel y con los colores del sistema (alto contraste) | Ocultarlas en todas partes | La hoja impresa no se ve igual que la pantalla. En papel no se puede pasar por un número, y con esos colores la barra del tema pierde el suyo |
| T482 | La casilla vale también en la sala, aunque lo demás de «Personalizar» no | Una sala sin forma de verlas | Quien las prende en ese equipo las deja prendidas en su sala |
| T483 | «Propuesta del equipo, no un aviso oficial» va una vez al final del cálculo de un tema, y no en cada indicador; lo que pone una institución dice cuál | Repetirlo hasta once veces | Hay que llegar al final para leerlo |
| T484 | «¿Qué tan probable?» solo en los pronósticos | «Es un hecho informado, no un pronóstico» en cada hecho | Ninguno: «¿Ya pasa?» ya lo contesta |
| T493 | Diarreas, neumonía y respiratorias no llevan flecha ni «mejoró» mientras su semana todavía recibe casos; va el cambio de las dos últimas semanas completas | «▼ −7 %, mejoró», que comparaba una semana a medias: la siguiente ya era más alta | Con el boletín de hoy ninguna enfermedad lleva flecha |
| T494 | «9 cerrados» junto a los tramos dañados por huaico, y al pasar dice que también cuentan entre los cerrados | Dos números que se podían sumar: 16 y 15 son 22, no 31 | Un dato más en ese renglón |
| T495 | El agua nombra el departamento cuya empresa dejó de anotar, y al pasar dice cuál y desde cuándo | Un total que parecía de todo el país | Un renglón más en una portátil |
| T496 | Camas con dengue dice al pasar cuántas están en sus unidades y cuántas en otros servicios | «198 libres» parecía toda la capacidad en uso | No se ve en la tarjeta: no cabe |
| T497 | Los cortes de luz de 24 horas van «al menos» | Una cuenta que sigue subiendo, dicha como final | Ninguno |
| T498 | Las camas se comparan con el mismo día de la semana anterior, y no con ayer; si uno de los dos fue feriado, se dice | Los domingos y feriados declaran menos hospitales: las libres bajaron 50 de 52 domingos sin que faltaran camas | Las camas con dengue y las de sus unidades quedan sin flecha: el documento no trae su historia por día |
| T499 | Camas libres dice cuántos departamentos no tienen ninguna de UCI, y al pasar, cuáles | El país en verde los escondía | Un renglón más |
| T500 | Medicinas dice al pasar que la visita suele ser anterior a la nota | «30 días» parecía la fecha de la falta | Solo se lee al pasar |
| T501 | «Sin dato de Piura», «sin UCI libre» y dónde están las camas con dengue se dicen también al mirar un periodo | El total desde noviembre, que es lo que se ve al abrir, los borraba | En una pantalla de menos de 640 píxeles de alto van solo en la «i» |
| T550 | Si faltan reportes del COEN por leer, lo dicen la tarjeta de fallecidos y la fuente del titular | 64 donde ayer había 90, sin decir por qué | Tres palabras más en ese renglón |
| T551 | La flecha de las camas busca el día por su fecha | Exigir que la historia llegue hasta hoy: solo llega hasta ayer, y la flecha desaparecía | Ninguno |

En la sala, la pantalla entra entera con una letra más ancha, con las marcas o sin ellas. Con ellas, antes el día de prueba más cargado se pasaba 22
píxeles: «camas con dengue» bajaba a un segundo renglón. La clave dice ahí «oficial» y «del equipo», para que quepa junto al periodo que se mira.

Las marcas que dicen el nivel de un departamento en la lista del mapa, y las de una sección plegada, no se tocan: ahí son el dato.

T493 a T501 salen de una auditoría de los indicadores hecha con el otro equipo. No cambian ningún corte.

## Lo que se halló al leer todas las explicaciones

* «Sin dato», en la leyenda de «Dónde coinciden», abría «Esta página todavía no conoce «coinciden»».
* Agua, vías y camas decían «un acuerdo del equipo» y, en el mismo número, «una propuesta que el equipo todavía no acuerda».
* «Rojo en el país = 15» no decía quince qué, y un precio de Lima decía «en el país».
* «Camas libres» se explicaba con el título «Camas ocupadas».
* Se nombraban unas banderas ⚑ que ya no existen.
* «Dónde coinciden más temas» pasó de siete párrafos a siete renglones cortos, con las mismas reglas.

## Cómo se probó

`test_tablero_marcas.py` abre la página a 1366 × 768, 1366 × 600, 1920 × 1080 y 390 × 844, con dos letras, en sala, en papel y con alto contraste, y toca y pasa por los números.
`tablero-explicaciones.test.mjs` lee todas las explicaciones: que digan algo, que no se contradigan y que no pierdan sus reglas.

## Qué puede fallar

* Quien estaba acostumbrado a la marca puede creer que ya no hay color por número. La casilla y la explicación al pasar lo cubren, pero nadie lo anuncia en la pantalla.
* En un teléfono no se puede pasar por un número: su color está en la «i».
