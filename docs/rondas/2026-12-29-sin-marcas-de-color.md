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

En la sala, sin las marcas la pantalla entra entera también con una letra más ancha. Con las marcas puestas y esa letra, el día de prueba más cargado se
pasa 22 píxeles, igual que antes de este cambio: «camas con dengue» baja a un segundo renglón.

Las marcas que dicen el nivel de un departamento en la lista del mapa, y las de una sección plegada, no se tocan: ahí son el dato.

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
