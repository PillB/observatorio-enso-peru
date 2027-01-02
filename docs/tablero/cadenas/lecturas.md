# «Ruta de los alimentos» (`#/publico/cadenas`): lo que la pantalla no dice y hay que saber

La pantalla muestra solo lo que está medido, con su fecha, su unidad, su fuente y qué es «lo usual». Lo que falta medir, lo que no pasó una prueba y lo que no se
puede concluir va aquí. Un test revisa que ninguno de esos textos vuelva a la pantalla (`tablero-cadenas-origen.test.mjs`, «ningún texto de la pantalla habla de
cómo se hizo»).

## Dónde se abre

Desde cada alimento de «Alimentos» que tiene ruta: papa, limón, cebolla, zanahoria y tomate. En la lista, «De dónde viene» debajo del nombre; en la tarjeta
que dice que algo llega menos, «De dónde viene la papa»; en la ficha, el botón «Ruta de los alimentos». No tiene entrada en el menú principal. «Ruta» solo se leía como un mapa de carreteras, y «De dónde
viene» solo, después de una frase que nombra también al zapallo, no decía de cuál de los dos era. Lo decidió P el 1 de enero de 2027. **Lo que se paga:** quien no abre «Alimentos» no sabe que existe, y quien busca «todos los alimentos a la vez» entra por uno de ellos
y toca «Todo el camino».

## Todo el camino, la pantalla que abre

Responde una sola pregunta: dónde está el problema hoy, y de qué alimento. Cada alimento es una fila con cinco estaciones, en el orden de su viaje: chacra, camino, llegada a Lima, mercado
mayorista y puesto. Tocar una lleva a su vista. Sin el `suele` de los diez precios no se ofrece, y la ruta se abre por «De dónde llega».

**De dos bocetos quedó uno.** El otro era una tabla de colores de cinco por cinco. Se rechazó por tres razones. Primero, un solo color para grados, tantos por ciento y veces pide una escala común
que nadie midió: 4,5 °C no es «más» ni «menos» que 85 %. Segundo, no se ve que algo viaja, y esta ruta se cuenta con flujos que pasan por un tubo. Tercero, no hay qué mover al contar las 26 semanas. Sus cifras
están en la tabla de abajo. Con los dos bocetos desenfocados, los tubos perdían el cierre de la cebolla: por eso el tubo es más grueso y la parte cerrada va teñida hasta Lima.

Lo que la pantalla no dice y hay que saber:

* **Son dos tramos que no se tocan**, y entre ellos hay aire: lo que llega y lo que cuesta. Ninguna cuenta nuestra dice cuánto del precio es de la llegada, del calor o de la vía. El orden es el del
  viaje, y no el de las causas.
* **El vidrio es lo usual.** Del lado de lo que llega, el tubo entero son las toneladas usuales de cuatro semanas. Del lado del precio, la franja gris es una vez lo usual y el alto es a cuántas veces
  está. La escala es la misma en las cinco filas y en las 26 semanas: la fija el precio más alto de todas.
* **Qué se enciende.** Un precio, fuera de su `suele`, donde quedan 8 de cada 10 semanas corrientes. Lo que llegó, con la misma vara de «De dónde llega». La vía y el calor, desde 10 kilos de cada 100.
  El calor que hace todos los años no suma para encender. La lluvia, si pasó su raya y de ahí llega algo: entonces va en lugar del calor.
* **En la chacra va qué parte de lo que llegó en cuatro semanas sale de donde ahora hace más calor del que le conviene al cultivo.** Antes iban los grados del lugar más caliente, y 4 de 4 lectores los
  leyeron contra lo usual; además era Chiclayo, que manda 1 de cada 200 tomates. Ahora el ancho quiere decir lo mismo en las tres primeras estaciones. Los grados y sus fechas, de la provincia que más manda de las
  que pasan, van en la tabla y en voz alta. No dice que por eso llegue menos.
* **Lo desteñido de la chacra es lo que viene de donde no hay dato:** las provincias que juntan valle y sierra, cuya temperatura no es la de ninguna de las dos, y las que no se miden. De la cebolla es el 85 %,
  que es Arequipa. Las medidas que están bajo su límite vienen en `limites[].frescas`; si el documento no las trae, solo se destiñen las que juntan valle y sierra. La
  tabla las nombra (`sinDecir`): Huánuco no es «fresca» ni pasa el límite, porque tiene campos tibios y fríos. Antes se desteñía el 86 % de la zanahoria, que
  sale de Huancayo, donde sí se mide y hay 14,6 °C contra un límite de 24. Si no hay calor de más y de la mitad o más no se sabe, va «s/d»; si lo hay, el
  cuadro dice también de cuánto no hay dato: con «13 %» solo, se leía «está bien».
* **El calor de hoy no tocó lo que llegó hoy.** En la cebolla, la zanahoria y el tomate es calor de cuando florecen o engordan, y cuenta para lo que se coseche después: así va en la clave, en la tabla y en voz alta.
  Con «viene de provincias con calor de más», 3 de 4 lectores decían de primera intención «se malogró el 72 %». En la
  papa son las noches que tuvo lo que ya se cosechó. Puede saltar de una semana a otra: Pisco carga con 30 de los 72 kilos del tomate y pasa el corte por 0,6 °C.
* **La papa va con las noches de la que se cosechó en esas semanas**, que son de meses antes: «hubo calor de más», y al tocarla se abre esa cosecha, no la de hoy.
* **El mismo «9 % menos» se enciende en el tomate y no en la cebolla**, porque cada uno tiene su ordinario. El que no se enciende lo dice: «dentro de lo ordinario».
* **El titular sale de una regla**, y cada frase compara cosas de la misma clase: arriba, el precio más caro contra lo usual; abajo, la parte más grande que falta o que viene de una vía cerrada. Si ningún
  precio está caro, sube la llegada; si llega bien, el más barato. No hay una nota que mezcle las cinco estaciones. El marco negro señala en el dibujo lo que nombran las dos frases.
* **Lo caro manda sobre lo barato.** El limón estuvo 60 % más barato en octubre y eso es un problema para quien lo siembra; no sale en el relevo de abajo, que solo cuenta quién estuvo más caro. Se ve en su tubo.
* **El calor y las vías solo se saben de hoy.** En las semanas de antes ese tramo va desteñido, arriba dice «sin dato», y al llegar a hoy aparecen los dos.
* **«Hoy» vale hasta cuatro días después del último precio**, que es lo que dura un feriado largo. Desde el quinto, la pregunta va en pasado y dice hace cuántos días.
* **Las veces van aquí con un decimal**, porque se compara un alimento con otro: 1,9 y 1,8. En las otras vistas van enteras, «unas 4 veces», por lo que dice abajo «Las veces van sin decimales».
* **El precio dice de qué variedad es, si no es el mismo nombre del alimento**: «S/ 5,38, papa blanca». En «Alimentos» el de la papa junta todas las variedades (S/ 4,65 ese mismo día), y sin el nombre los dos parecían no
  coincidir. Lo que va tras la coma, «en bolsa», queda en el documento.
* **«Al por mayor» abre «De dónde llega»**, que es donde está ese precio. «Del mayorista al puesto» se abre con el del puesto: quien tocaba «4,3 veces» caía en «unas 2 veces».
* **Abajo, el nombre y su cifra van bajo la barra más alta**, que es de la que hablan. El de hoy va siempre: en un teléfono no se leía y 2 de 2 lectores creyeron que lo más caro de hoy era la zanahoria.
* **La última semana y hoy no miden lo mismo.** Las semanas son del índice, que junta las variedades; hoy es el último día de la variedad que se nombra. Las dos van contra lo usual de lo suyo.
* **La historia dura 4,7 segundos** y el titular cambia con ella. Se pensó en una entrada animada al abrir y no se hizo: retrasaría la respuesta. Sin movimiento quedan la barra y el relevo, que
  cuentan lo mismo quietos.
* **Casi siempre habrá algo encendido.** Por construcción, 2 de cada 10 semanas corrientes quedan fuera de su `suele`, y son diez precios.
  Por eso el titular nombra el que está más lejos, y no cuántos están encendidos.

### Los que tienen más probabilidad de subir

Sale de `pronosticos[].alza` (K23) y va al final, con el día en «hoy». Nombra solo a los que pasan lo usual por 10 puntos, y siempre con lo usual al lado: la rayita de cada barra. Es la probabilidad de que la semana entera cueste 5 % más en el
puesto, no cuánto subiría. Más de 40 de 100 se dice «unas 40»: arriba de ahí, en su examen dijo 46 y pasó 31. Si ninguno trae `alza`, no se dice nada: no es que ninguno vaya a subir, es que esa semana no se sabe.

Si la traen y ninguno destaca: «Esta semana ninguno se aparta mucho de lo usual». No dice «ninguno tiene más probabilidad», porque alguno puede estar de 1 a 9 puntos arriba.

## «¿De dónde dejó de llegar?»

* **No dice por qué llegó menos.** Es una resta entre lo que mandó cada lugar y lo que suele mandar en esa época. Tampoco dice cuánto del precio se debe a lo que
  llegó: ese enlace todavía no está medido.
* **«Mientras tanto»** pone al lado el calor, las vías cortadas y el diésel de esas semanas. No llevan flecha, ni pregunta, ni entran por un tubo, porque su efecto
  en este alimento no está medido. Las hipótesis están en `enlaces[].motivo` del documento. La lluvia en los valles de origen no sale: su fuente no está conectada.
* **El lugar** es desde donde se despachó la carga. Casi siempre es donde se cosechó, no siempre.
* **El camino** de cada lugar a Lima es el más rápido en el mapa de carreteras. Nadie anotó por dónde va cada camión. Una vía cortada no es un camión detenido: puede
  haber pase por horas, o carga que salió antes. Por eso la pantalla dice cuánto manda ese lugar, nunca cuánto dejó de llegar por el corte.
* **Cuánto pesa una vía cortada** es la mayor de dos partes: la de esta época en otros años y la de las últimas cuatro semanas. El aviso de arriba sale desde 10 %.
  Arequipa suele mandar 4 % de la papa y en diciembre mandó 13 %: con la primera sola, el corte de la Panamericana Sur no avisaba.
  En palabras va la de las cuatro semanas de la tabla (`caminos[].origenes[].suele`): la zanahoria de Huancayo es 36 % ahí y 64 % alrededor del reporte, y dos cifras de «lo que suele» en una página no se entienden.
* **El corte no explica el alza, y el aviso lo dice con fechas.** El aviso rojo va encima de «El precio subió de golpe» y 4 de 4 lectores los unían. Si el día de mercado anterior al primer corte ya costaba 25 % más que
  cuatro semanas antes, va: «Antes del corte el precio ya había subido: el 24 dic, S/ 4,10 el kilo; el 3 dic, S/ 2,88». Sale de los precios de cada día (`consumo-*.visitas.mayor`), solo si son de la misma variedad que
  el titular (`yaHabiaSubido`). Es el último día antes del corte y no el más caro: después del corte también subió, de 3,73 a 5,38, y escoger el pico lo escondería.
* **Un reporte de vías con más de tres días** sigue en la pantalla, en gris, en pasado y con su fecha. Si desapareciera, parecería que la vía ya abrió.
* **Lo que llegó y los precios** vencen a los 14 días. Desde ahí todo va en pasado y junto a la fecha dice hace cuántos días es.
* **Lo usual** es un promedio en toneladas y una mediana en precios, de las mismas cinco semanas de los cinco años anteriores. Los precios de cada año
  se llevan a soles de la semana que se compara, con el índice de precios al consumidor de Lima (BCRP, PN38705PM; no el de alimentos, que tiene la papa adentro). Sin eso, la
  papa saldría en 3,8 veces lo usual y son 3. El índice sale un mes después: mientras tanto vale el último. El precio de hoy y la línea de dos años van en lo que se pagó.
  Al lado del precio de un día va lo usual de esa misma variedad en la época de ese día; en la tira de semanas, el de todas las variedades juntas.
* **Las toneladas usuales crecen con Lima.** El promedio de cinco años cubre la época y no la tendencia: de mayo de 2023 a junio de 2026 una semana cualquiera de los cinco salía 6,5 %
  por encima, y una escasez parecía menor. Se corrige con **un solo crecimiento para todos** (`crecimiento.py`): la mediana, entre 77 alimentos, de cuánto creció lo que llegó en
  las 52 semanas que terminan 26 antes contra esas mismas de los cinco años anteriores. El 21 de diciembre de 2026 es 4 %. Los lugares crecen igual y siguen sumando el total.
  * **Por qué no uno por alimento.** Toma por nuevo nivel un mal año del propio alimento: el limón de 2024, normal después del 2023, salía 16 % por encima. El error de los cinco:
    10,7 % sin corregir, 9,7 con el de cada uno y 9,2 con el de todos, que además gana en los cinco.
  * **Lo que cuesta.** La papa crece más que el resto: su escasez se ve 3 o 4 puntos menor de lo que puede ser. Para un alimento fuera de los cinco hay que volver a mirarlo.
  * **El piso.** Nunca menos que la tendencia de todos los años. Si la emergencia dura un año más, lo que llega de menos no se vuelve lo usual. Un cambio de más de dos años, sí.
  * **Fin de año.** Cada Navidad y cada Año Nuevo llega cerca de 13 % menos. La semana de Navidad se compara con semanas de Navidad, la de Año Nuevo con las suyas y las demás sin
    ninguna de las dos. En los cinco, lo usual se pasaba 7 puntos en Navidad y 15 en Año Nuevo; así, 2 y 4. Lo de cuatro semanas casi no cambia: la papa pasa de −17 a −18. De los
    otros feriados no se ve que llegue menos (`efectos-feriados.md`), y en los precios apartar el fin de año no acierta más.
  * **En los precios no se hace:** las dos correcciones que se probaron subían el error.
* **Las veces van sin decimales**: «unas 3 veces». Según se use la mediana o el promedio, la papa da 3,4 o menos, y un decimal promete más de lo que se sabe.
* **En la tira de semanas** lo gris es siempre lo usual de esa semana del año: sube y baja con la temporada. Lo de este año va encima, en azul o en negro, y lo que pasa
  de lo usual, en azul oscuro, igual que en los tubos.
* **Las mismas semanas de cada año** (`atras`) son toneladas como llegaron, sin llevarlas al tamaño de ahora: así se ve también cuánto crece cada lugar. Una región abierta en sus
  provincias no lleva esa figura.
* **«Hace 26 semanas o más que llega más que lo usual»** sale desde ocho semanas seguidas y si el cambio pasa de 5 %. Dice que no es de ahora, no que vaya a seguir.
  Con «Van 26 semanas…» hubo lectores de prueba que creyeron que se hablaba del precio.
* **«En épocas tranquilas llega hasta 9 % más»** sale si el cambio se sale de ahí. Es el corte de `suele` del lado del cambio: 9 de cada 10 semanas no pasan de ahí, medido hasta el 28 de junio de 2026. Del lado
  al que ese alimento casi nunca va, la frase es «casi nunca llega menos que lo usual». Si algo es noticia se decide con los dos cortes, no con la frase.
* **De dónde salen los datos:** la página pide `/data/cadenas/cadenas.json`, lo último que armó el robot. Si no llega o no pasa `documento.js`, usa la copia que se
  publicó con el sitio y deja el motivo en la consola. Abierta, vuelve a preguntar cada media hora, nunca cambia a un documento más viejo y no interrumpe la historia.
* **Un salto** es un cambio de 25 % o más entre el promedio de la última semana entera y el último día. Cuando lo hay, abre la pantalla.
* **Sin pronóstico, «Lo que viene» no sale.** El motivo queda en `pronosticos[].motivo`. En su lugar no va lo que el alimento suele costar: junto a un limón de S/ 5,47,
  «suele costar S/ 1,56» se lee como que va a volver ahí, y leído así se equivoca 84 % más que el modelo (Validación). Ese precio va con el gris, que es de otros años.
* **La franja de lo que viene** no es de un modelo: su centro repite el precio del último día con que se hizo. Cuántas veces acertó, en todos los años y en las últimas
  semanas, está en `pronosticos[].acierto` y no en la pantalla. La que deja de acertar la retira el documento cada lunes. De un alimento con varias variedades, los extremos
  van en % contra el último precio y no en soles: ese índice nadie lo pagó. De uno con una sola, como el limón, van en soles.
* **Si el mapa no carga**, el motivo va a la consola y la página se lee entera sin él. Lo que no llegó a saberse de un día o de una semana es «s/d», nunca 0 (regla de
  `AGENT.md`); lo que no se contaba en la semana que se mira no sale.
* **En papel** sale como se ve en la pantalla, achicado por el navegador, con la fecha en que se imprimió. Está mirado en el PDF de Chromium, no en una impresora.

### Otras 50 veces al doble de lo usual

Al pie, mirando hoy, en el alimento que lleva un mes al doble de lo usual (`caras`, K21, [metodos.md](metodos.md), sección 8). Una marca por vez, quieta: las que a los seis meses costaban lo de siempre o menos, las que no llegaban al
doble y las que seguían ahí. Suman todas.

- Las tres primeras frases van juntas y del mismo tamaño, la de El Niño en su propio renglón: las que tardan en crecer, como la papa, vuelven más despacio, y casi todas se contaron con un El Niño más débil que el de ahora. Sin eso, la primera tranquiliza de más. «Las dos últimas» va debajo, a la vista.
- No hay línea que baje ni fecha: es lo que pasó otras veces, no cuándo volverá este. Se va sola a los seis meses (`seisMeses`), y el documento la quita antes si el precio vuelve o si este año deja de parecerse a los otros.
- Nunca al lado del limón.

### Cuando llega menos

Debajo de «Mientras tanto», mirando hoy. Son las dos frases de `menosLlega`, siempre juntas, y un dibujo sin cifras: el precio contra el de antes de la falta, a una, dos, tres y cuatro semanas. La franja es el
rango de 95 % y cada semana va pareja, porque nadie midió lo que pasa dentro de ella.

- Es de otras 25 verduras en promedio y solo va junto: no es el pronóstico del alimento que se mira. Por eso el título es «Otras 25 verduras: cuando llega menos» (con «Cuando llega menos», 4 de 4 lectores lo tomaron
  por el precio de la zanahoria), la frase empieza por ahí y el dibujo no lleva números. La raya y la franja llevan nombre al pie.
- El dibujo es de una falta de **una sola semana**. Si al alimento le falta 10 % o más en la última semana o en las cuatro últimas, o no se sabe cuánto llegó, van solo las frases: mientras sigue corto, el precio
  sigue subiendo, y la línea que baja diría lo contrario.
- Al lado del limón no sale: su alza vino por otro lado.

### Detrás de otros cierres por protesta

Dentro del aviso rojo, las dos frases de `bloqueos`: con pocos días no se ve que suba la comida fresca, y con semanas sí subió en unas ciudades y en otras casi no. La segunda cuenta las diez ciudades, las que pasaron de 30 % y las que no, dice aparte que el precio oficial de Cusco casi no se actualizó aunque las familias sí pagaron más, y nombra a Juliaca, que dejó de
informar: con un ejemplo de cada lado, los lectores preguntaban cuántas. «Tres de diez» es lo que pasó esa vez, no una probabilidad, y nadie sabe por qué en unas sí y en otras no. Van solo si el reporte del ministerio escribe
que es una protesta (`protesta: true` en el corte) y mientras ese reporte valga. Ese corte dice además «por una protesta»: con las dos frases solas, 4 de 4 no sabían si este lo era. Si no lo escribe, la pantalla no dice que no lo sea: callado no es un no.
* **Con la letra grande va de pie.** El mapa, la lista, los tubos y Lima caben de costado en 68 letras. Con menos (una laptop con la letra al 150 %), esta vista va como en un teléfono: de costado, el precio quedaba
  fuera de la pantalla. Las demás ya cabían.

## En lugar de la papa

Sale de `sustitutos` ([sustitutos.md](sustitutos.md)), dentro de «De dónde llega» y solo en el alimento que la trae. Casi siempre viene vacía y el botón no sale.

* **Las dos mitades van juntas en todas partes:** en el titular, las dos resaltadas; en el dibujo, lado a lado. «Cuesta la tercera parte» sola manda a comprar lo que no hay.
* **Lo que falta de papa cae sobre el camote y la yuca, y al caer se angosta:** alimentan más, y bastan menos toneladas (`falta.bastaria`). Los dos tubos van en la misma escala. La raya negra es lo más que trajeron
  nunca los dos juntos: lo que bastaría la pasa de largo. Sin ella, 3600 toneladas al lado de 2600 parecen alcanzar, y esas 3600 ya se las come alguien. Son tres marcas y ningún porcentaje: «73 % más» se leía como
  lo que subió. Un documento sin esa cuenta pide las mismas toneladas que faltan.
* **Dice «calorías» y no «energía», que 4 de 4 lectores pensaron primero que era luz, gas o combustible, ni «alimentarse lo mismo»:** la yuca tiene menos proteína que la papa.
* **El precio va por calorías, y el kilo solo en la tabla.** El del kilo es el promedio de las variedades, que nadie pagó: el 31 de diciembre da 5,46 y la papa blanca, que es la de las otras vistas, costó 5,38.
* **«Sin descontar la cáscara»** son el plátano y el olluco: la FAO no da cuánto se bota. Costarían más de lo que dice su barra.
* **La página no aconseja.** Dice quién recomendó alternar la papa, qué día y con qué, y enlaza la nota.
* **El movimiento es uno solo:** lo que falta cae una vez, en menos de dos segundos. Quien pide menos movimiento lo encuentra abajo.

## Comer lo básico

Es el final del camino: lo que los alimentos, juntos, cuestan en los mercados de cada departamento. Sale de `basicos` (K17, [pronostico-canasta.md](pronostico-canasta.md)).

* **Primero lo que ya pasó, después el rango.** En el ensayo del 4 de enero de 2027 el rango cruzaba el cero en los 16 departamentos que hablan: solo, la pantalla habría dicho 16 veces «puede subir o bajar».
  Lo que ya cambió (`yaCambio`) se contó, y es la noticia. Ese campo es opcional: mientras no venga firmado, la vista va con los rangos solos.
* **Nunca se suman.** El rango se cuenta contra las cuatro semanas que terminaron, y la cabecera dice «desde ahí». El tubo del que se mira lo dibuja así: 100 es lo de antes, sube con lo que pasó y se abre desde ahí.
* **Se ordena por lo que ya pasó, no por el rango.** Ordenar rangos se leería como «estos pasarán de 10 %», que se probó y no se sabe. Sin `yaCambio` van por su nombre. El mapa tampoco pinta rangos.
* **Las dos columnas van en la misma escala,** para que 1 % mida lo mismo. Lo que pasó va lleno y con su orilla; lo que puede pasar, claro y a los dos lados del cero.
* **Naranja es «más de lo que suele cambiar ese departamento»,** no «subió»: en Apurímac 2 % es lo de siempre. Lo ordinario va en gris: en celeste se confundía con «más barato». El más oscuro, desde 10 %, el corte de la pantalla Alimentos.
* **El que calla dice por qué en su renglón:** «sin pronóstico» (fue «cambia demasiado» unas horas del 2 de enero: se leía como una alarma; el porqué va entero debajo, al abrirlo), «último precio, 18 dic», «pocos precios» o «precio repetido». Este último es donde el SIEA repite el precio semanas enteras: ahí tampoco se dice lo que ya cambió, porque un «0 %» sería que nadie lo volvió a preguntar. El tubo del que se mira dice lo mismo, donde se abriría (U4). Con «s/d» en Piura, la que más subió, 4 de 4 lectores creyeron que era un descuido. Si falta lo que ya cambió, se dice al mirarlo. Los otros motivos son del trabajo y no salen (`calla`, en `basico-dice.js`).
* **En soles, del que se mira:** «De cada S/ 100 que costaba…». Redondea el producto de lo que ya cambió y de cada lado del rango. Con los porcentajes ya redondeados sale S/ 1 distinto en 9 de 15 departamentos, así que
  quien multiplique a mano los del dibujo puede no llegar a la misma cifra. En su examen, el rango en soles contuvo 79 de cada 100 casos, y 75 donde la comida ya había subido más de lo usual. Las frases con porcentajes quedan en «Con detalle».
* **«Lo básico» se explica bajo el titular:** nadie sabía qué alimentos son.
* **El titular cuenta las cuatro semanas de ahora contra las cuatro anteriores,** con esas palabras: «En cuatro semanas subió 18 %» se leía como de una punta a la otra del mes.
* **Dice «en los mercados de Piura», y nunca cuánto pagan o sienten las familias.** Lo único que dice de ellas va pegado a los soles, a la vista de todos: «Lo que pagan las familias suele cambiar menos que los precios de los mercados.»
  La frase y su fuente (INEI, Enaho 2022 a 2024) las firmó Validación; es una asociación: ni por qué, ni cuánto menos. Cuando un departamento se aparta de los demás, los precios de SIEA cambian unas tres veces más que el índice del INEI. En la encuesta de hogares del INEI de 2022 a 2024, en el que SIEA
  daba como el que más subió cada mes, los mercados subieron 10,2 % en promedio y las familias pagaron 1,6 % más (de 0,2 a 3,1), contado dos veces y por separado.
* **No va:** una probabilidad de pasar de 10 %, la cifra del medio, ni «subirá».

## Del mercado mayorista al puesto

* **S/ 1 al por mayor suele ser S/ 1,06 en el puesto a las tres semanas** ([efectos-resultados.md](efectos-resultados.md), E7). El rango de 0,72 a 1,40 es el del
  promedio de siete años y cinco alimentos, no el de un caso.
* **Un caso se aparta mucho más.** En las alzas de 15 % o más en cuatro semanas (2019-2025, cinco alimentos, visitas que se traslapan), el puesto había subido entre
  −0,26 y 1,95 soles por cada sol en 8 de cada 10 visitas.
* **Lo que falta pasar no avisa de lo que viene.** La diferencia entre lo que subió el mayorista y lo que subió el puesto explica cerca de 1 % de lo que hace el
  puesto en las tres semanas siguientes. Es una cuenta exploratoria del diseño, no un resultado firmado.
* **Los dos precios no se restan.** No son de la misma variedad ni de los mismos días, y la diferencia no es la ganancia de nadie.
* **El tubo** sale de una línea que es el precio de la primera visita que se mira: lo que subió va hacia arriba y lo que bajó, hacia abajo, en soles y con la misma escala en los
  cinco. Cada punta cambia en su propia fecha: nada viaja de una a la otra, porque lo medido dice que van juntas y no que una empuje a la otra. Una banda centrada, tan gruesa como
  el cambio, se descartó: seis de seis lectores la tomaron por la cantidad de alimento. Un tubo a medio llenar, también: se leía «falta que llegue».
* **La frase del promedio («cuando el mayorista cambia S/ 1…») va en la ventana de la tabla.** Junto a un alimento se leía como lo que le va a pasar. En los 28 casos desde 2019 en que el
  tomate estaba como a fines de 2026 (10 % o más arriba al por mayor y menos de un tercio de eso en el puesto), la semana siguiente el puesto subió más de 5 céntimos en 17 y 50 o
  más en 3; el caso del medio fue +0,08. Es una cuenta exploratoria.
* **«Sigue en 93 % más que lo usual».** Lo que bajó y está caro lleva las dos cosas: con el signo solo se leía como un error.
* **El orden** es por lo que cambió en el puesto, del que más subió al que más bajó. El nivel del precio al por mayor no sale en la fila: al lado del precio del puesto invita a
  restarlos.
* **Un precio vale siete días** para esa vista. Más viejo, ese día es «s/d», o va con su fecha si es el último que hay.
* **El abanico de lo que viene** se abre desde el precio de hoy en el puesto, con la misma escala del tubo, y solo en la última visita. En la pantalla
  la franja es «lo más probable»; cuántas veces queda ahí el precio (7 u 8 de cada 10 en el puesto, 8 al por mayor, según Validación; si el alimento ya viene subiendo, lo que traiga `acierto.subiendo`, que en el examen fue 7) va en «La tabla y cómo se cuenta», porque a 6 de 6
  lectores los frenó («¿veces de qué?»). Un alimento sin pronóstico deja ese
  sitio en blanco: lo que costó ese mes otros años, puesto ahí, se leía como su pronóstico (4 de 6 lectores y, con otras palabras, 4 de 4). Ya va «lo usual» bajo el precio. No se dice «cae entre», que se leía como que el precio baja.
* **«Más grueso, cambió más el precio del kilo»** va antes de los tubos. Leído después, 3 de 3 lectores ya habían tomado el grosor por la cantidad de comida.
* **Si la fuente calla**, el último pronóstico sigue mientras hable de días que no han pasado, y dice «Sale de los precios hasta el…» cuando esos precios ya vencieron (`maxDias`).
  En la tira de las semanas va en su fecha: si llegaron semanas nuevas, quedan encima de la franja y se ve por dónde iba el precio. Con su última semana pasada, desaparece.

## En la chacra

Sale de `limites` ([contrato.md](contrato.md), K13; [cultivos.md](cultivos.md)). Si el documento no lo trae, la vista no se ofrece.

* **Nada dice que por el calor llegue menos a Lima ni que cueste más.** Eso no se sabe. La vista va primera en el menú porque la chacra va antes que el camión, no porque mande. En
  «De dónde llega», el calor es un renglón de «Mientras tanto», lejos de los tubos: lo que iba junto a un tubo se leía como la causa de lo que no llegó.
* **Un alimento a la vez**, y de los que trae la ruta. El maíz choclo y el camote tienen límite en el documento y no salen: no tienen ruta.
* **Qué regla se muestra.** La que se ve en una cosecha (la papa de la costa); si no, la que se está pasando con el cultivo en esa etapa; si no, la de la etapa de ahora. Las demás
  van en «La tabla y los estudios», con su estudio.
* **El titular** es del lugar que más se pasa entre los que en un año normal no lo pasan. Si todos lo pasan cada año, el que más. Las filas sí van de más a menos.
* **Naranja claro**: lo que también se pasa en un año normal. Sullana pasa los 22 °C de la cebolla casi todo el año y ahí se siembra igual: el límite es donde un estudio empieza a
  ver daño, no donde la planta muere.
* **Gris claro**: menos de 2 % de la siembra del año está en la etapa que ese calor daña. Ahí el calor no cuenta, ni para el titular ni para el mapa.
* **«Le conviene», no «aguanta».** Con «aguanta», un lector entendió que pasado el límite la planta se muere. Rinde menos, o da peor.
* **Más cerca de 0,9 °C del límite** no se dice que lo pasa: es lo que yerra la temperatura estimada de una semana.
* **Cuánto rinde** va solo en la papa, por hectárea y «según estudios»: es la única regla cuya pérdida se sostuvo en el Perú. El rango es el del estudio contra lo usual de esos
  meses. Con noches más calientes que las de cualquier estudio (21,7 °C) no hay peor caso, y se dice «al menos». La
  barra es lo que se pierde, como su texto. Lo que se cosecha este mes o después va en «rendiría».
* **Donde no se pasa del límite no se dice cuánto rinde.** Decía «lo de siempre» en la provincia de Arequipa. Lo que se sabe es de la región entera: en octubre de 2026 rindió 25,6 t/ha contra 34 a 36
  de 2019 a 2022, y nadie lo mide por provincia. En Arequipa y Huaura la temperatura junta el valle con las chacras altas, y su fila lo dice. «Arequipa» a secas se
  leía como la región entera: una provincia que se llama como su región dice «Provincia de Arequipa».
* **Los meses de la papa** son los de la cosecha, y su temperatura, la de las noches en que formó los tubérculos. La altura es qué parte de lo sembrado en la campaña se cosecha ese
  mes en la región del lugar que se mira. Va en gris: en naranja, 6 de 6 dudaron si era calor o cosecha. Las noches llevan sus fechas (`desde` y `hasta` de cada cosecha); sin
  ellas, la mayoría creyó que eran las de ahora: una cosecha sin fechas no se muestra, y el renglón de «De dónde llega» no sale, porque al lado van las noches de estas semanas.
* **Las 26 semanas** son del lugar que se mira, contra lo usual y contra el límite. Lo que pasa del límite no va en naranja: el cultivo no siempre estaba en la etapa que ese calor
  daña. La papa no las lleva, porque se mira por cosechas.
* **`cuidado` y `confianza` no salen**: son notas del trabajo. Están en [cultivos.md](cultivos.md).

## En el camino

Sale de `viaje`, en los orígenes de `caminos` ([contrato.md](contrato.md), K11; [flete.md](flete.md)). La vista se ofrece solo si algún origen tiene su vía cortada en el reporte de hoy y otra por donde
dar la vuelta. Con el reporte vencido no hay «hoy», y desaparece.

* **Es una cuenta, no un efecto medido**: kilómetros por precio del galón. No dice que el alimento cueste más, ni que eso sea todo el flete. El diésel de un viaje sube más del doble, y el kilo lleva unos
  céntimos más: por eso van las dos cosas, y la barra es lo que cuesta el kilo.
* **Lo que suman por ir juntos** es lo naranja. No hay un acelerador escondido: son más kilómetros y cada uno cuesta más. Con una llave cerrada no existe.
* **Contra qué se compara**: el viaje por la vía de siempre al precio de `antes.fecha`. Cuando haya un año de precios será el de 52 semanas antes. El día sale del dato y no está escrito en la página.
* **Si el diésel bajó, o subió menos de 5 %**, no es una segunda causa. Queda el camino largo solo, contra el de siempre al precio de hoy, y se dice a cuánto está el galón.
* **Los céntimos son un rango de dos camiones**: el que gasta poco y vuelve cargado, y el que gasta mucho y vuelve vacío. La punta baja de uno no se suma con la alta del otro.
* **Todos los alimentos con caminos tienen su botón.** El limón viene por una vía cerrada sin otra, y se dice eso. Sin su botón, 3 de 4 lectores supusieron que no le pasaba nada.
* **Cuánto viene de ahí** va siempre: «un kilo de papa» se leía como toda la papa, y de Arequipa llega el 13 %. Si nadie escogió alimento, se abre con el que más pesa.
* **«Con la vía abierta»** es lo que costaría menos hoy: los kilómetros de más al precio de hoy. No es el total menos la parte del camino largo, que está al precio de antes.
* **«El galón viene bajando»** sale si cuesta menos que hace cuatro semanas y 5 % menos que lo más caro desde la fecha con que se compara. Con «diésel caro» solo, nadie sabía si subía o bajaba.
* **Las cifras de un dirigente transportista** (S/ 17 000 de flete) no van: es una sola fuente y no dice de cuántas toneladas.
* **Ya no está en «Mientras tanto»** la vía cortada: va en el aviso de arriba, en las compuertas y aquí. La lluvia y los bloqueos, que no se ven en lo que llega, tampoco.

## Un precio que subió de golpe

Sale de `avisos` ([contrato.md](contrato.md), K14; [metodos.md](metodos.md), sección 5), en «Del mayorista al puesto», al lado de las líneas del alimento que subió. Desde el precio de «De dónde
llega» hay un botón que lleva ahí. Dura una semana, que es lo que se contó, y después se va sola aunque no llegue otro documento.

* **No dice nada del alimento que subió.** Son 142 alzas de otras 31 verduras. Por eso va aparte y no en el lugar de «lo más probable», donde se leería como el pronóstico del limón.
* **Diez hilos y no un porcentaje.** Salen juntos, como de un tubo, y se abren en los que subieron, los que casi no cambiaron (menos de 10 % para cualquier lado) y los que bajaron. Al lado
  van los de una semana cualquiera: sin ellos, nadie sabe si 5 de cada 10 es mucho.
* **El tamaño va antes del dibujo.** Al pie, 2 de 4 ya se habían ido con «5 bajaron». Y «3,7 veces» lleva al lado el precio en soles: junto al «88 % más» del puesto parecían dos cuentas del mismo precio.
* **De qué tamaño fueron las otras.** Con «un alza así», 6 de 6 preguntaron de cuánto: el dibujo dice «subir 50 % o más», y si esta llegó a 2,5 veces lo usual o más, que es mucho mayor.
  Hasta 5 de cada 100 que llegaron a tanto son «casi ninguna», y con cero, «ninguna». De cada alza cuenta el más alto de sus dos primeros días: el apio llegó a 8,6 veces y el nabo a 4,9.
* **Las cifras tienen rango**: 5 es de 4 a 6, y 2, de 1 a 3, al 95 %. Está en la tabla y no en el dibujo, que solo puede tener hilos enteros.
* **En 2026 bajaron menos**: 3,3 de cada 10, dentro del rango escrito antes, con solo 9 alzas.
* **Mientras se mira una visita de antes del alza, su sitio queda vacío**, para que las líneas no cambien de ancho.

## Los próximos meses, en la chacra

Sale de `limites[].casos` ([contrato.md](contrato.md), «Los tres casos»). Está al lado de «Calor» y «Lluvia». Sin la firma de quien valida no viene en el documento, y entonces el botón no sale.

* **Son tres calores que ya se vieron, y no un pronóstico:** lo usual, 1998 y 1983. Ninguna frase dice cuál es más probable. Una cuenta con el mar que espera el ENFEN se probó contra las
  noches de agosto a noviembre de 2026 y se quedó 2 °C corta en los valles de Lima: por eso no está.
* **El titular trae siempre los dos años,** y dice que son de El Niño: quien no los vivió no lo sabe. Con 1983 solo, arriba y en la provincia que más pierde, se leía como el que viene, y eso nadie lo sabe.
* **Lo primero es lo que dejarían de mandar los valles de la costa** (`casos.lima`): de cada 100 kg de papa que entran a Lima, mes por mes de setiembre a diciembre, cada provincia por lo que perdería. Con 1983, de 2 a 7.
  No dice «faltarían»: en 2026 esos valles mandaron 40 % menos, las demás regiones mandaron más y solo diciembre quedó corto. Eso va debajo, con la frase del documento (`casos.lima.paso.frase`), que se renueva sola cada
  temporada. Ese 11 % de diciembre es contra seis años sin calor; el «18 % menos» de las otras vistas, las cuatro últimas semanas contra los cinco últimos años: no van en la misma vista. El 23 % de la hectárea de
  Barranca, solo arriba, se leía como lo que faltaría en los mercados. Si el documento no trae esa suma, el titular es el de la hectárea.
* **En la papa los dos años van a la vez**, con el mismo tamaño y sin botones. Con uno marcado, 4 de 4 lectores apostaban a que venía ese. Lo usual no es un tercer dibujo: es el tubo entero.
* **Sembrar en mayo o en julio:** dos frases que van juntas o no van. Con noches como las de 1983, mayo pierde mucho más que julio; con las de 2026, que ya se cosecharon, los dos perdieron lo mismo. La primera
  sola se lee «siembre en julio». Van al pie de los tubos de esa provincia: bajo el titular, que habla de Lima, cada porcentaje era de otra cosa. Van del mismo tamaño, cada una en su renglón: la de 2026, en gris y chica, se leía al final, y para julio es la peor de las dos. No se aconseja nada. Si en cada punta las dos cifras de 2026 se llevan un punto o menos, se dicen como una sola, la más ancha. Si una de las cuatro
  empieza en 0 no va ninguna frase: quedan Lima, Barranca, Cañete, Huaral y Huaura.
* **En los otros alimentos, cada botón ya trae su respuesta.** Los tres se comparan sin tocar nada.
* **Cuánto calor fue se dice con la cifra del lugar.** «Aflojó desde abril» era cierto de Lima a Ica y falso en Sullana, donde 1998 siguió igual de abril a julio. Para la papa va lo de sus noches, de la siembra
  que menos tuvo a la que más; para los otros, el promedio de los cuatro primeros meses que vienen.
* **Diciembre no decide estas siembras.** Bajo la respuesta va desde qué mes se distinguieron 1983 y 1998 en ese lugar (`anos[].separan`) y qué noches cuentan para las siembras; cuando esas noches empiezan, la
  segunda frase sale sola. Donde esos dos años ya se distinguían antes (`separan` en `null`: Nazca, Arequipa), no se dice nada. La cifra de este año contra las mismas semanas de esos dos (7 °C sobre lo usual en
  Barranca en diciembre de 2026, 3,6 en 1982) se queda en «La tabla»: arriba, 4 de 4 lectores apostaban a que viene 1983.
* **Hoy solo sale la papa.** Los otros cuatro entran cuando su archivo los traiga; el calendario se prueba con datos inventados.
* **De enero a marzo no hay casos en los cultivos que van por mes.** Este verano ya va más caliente que esos dos: «enero como en 1998» sería una buena noticia falsa. El calendario empieza en abril.
* **La papa, en tubos.** Cada mes de siembra es un tubo tan grueso como lo que se siembra en él; las noches van en la boca, con un anillo que crece con los grados que pasan de 15 (naranja desde la primera décima: a 15,3 °C el tubo ya pierde); el morado es lo que se
  pierde. Van derechos, y la cifra de todos va encima de cada año. La primera versión cruzaba los morados por detrás de los verdes; la segunda los llevaba hacia un tronco, y 3 de 4 lectores creyeron
  que algo subía.
* **El grueso dice cuánto importa cada siembra.** Abril perdería de 19 a 64 % y es 1 de cada 100 hectáreas de la temporada (de abril a setiembre); mayo carga con el 42 % de lo que se pierde en Barranca.
* **La cifra de todas juntas** (`juntas`) viene hecha y firmada: supone que una hectárea rinde lo mismo en cualquier mes, y eso se miró aparte. Si falta, cada año va sin cifra y el titular habla de la siembra que
  más pierde.
* **`parte` es la de la región**, no la de la provincia, y de abril a julio no es todo el año (en Lima, 61 de cada 100 hectáreas): la cifra que las junta dice «todo lo sembrado de abr a jul». Los meses salen de las siembras
  que vienen, y cambian solos.
* **Los otros cuatro, en un calendario.** No hay una pérdida que se sostenga en el Perú: se dice en qué meses pasaría su límite y no cuánto se perdería. Lo claro pasa también en un año normal; lo gris está al borde,
  a menos de 0,9 °C, que es lo que yerra la temperatura.
* **Primero va donde más cambiaría lo que llega a Lima**: lo que se pierde en el peor de los tres, o los meses que se suman a los de siempre, por los kilos que manda. Con Chiclayo arriba, que manda 1 de cada
  100 kg de cebolla, 4 de 4 lectores preguntaron por qué. El orden no cambia al pasar de un calor a otro, y cada provincia dice cuánto manda. La papa, en los meses de esas cosechas
  (`abasto`): de la temporada en que menos mandó a la que más, porque las últimas 26 semanas son de otros meses. «s/d» es la provincia que el mercado no nombra y cuya papa entra a nombre de otra (Islay).
  Sin `abasto`, lo de las 26 semanas del documento; si manda menos de 2 de cada 100 kg, no trae su cifra, y se dice así.
* **Lo que mandan juntas las que rendirían menos ya no se dice.** «Juntas: 23 a 41 kg» iba al pie de la lista, y 4 de 4 lectores iban a responder eso a cuánta papa le faltará a Lima. La cifra buena es la de
  `casos.lima`: de 2 a 7.
* **La fuente es «SENAMHI», sin el nombre de la serie** (PISCOt): 2 de 4 lectores preguntaron qué es.
* **De una provincia que mezcla valle y sierra no se dice nada, ni su temperatura.** Con 15,6 a 18,6 °C y sin barras, 4 de 4 lectores entendieron que la cebolla de Arequipa no tiene problema de calor. «Como cada año», de Huaura, no lo creyó ninguno de 4 lectores, y con razón: su promedio es más frío que el del valle. Van
  al final, sin barra, y no se pueden escoger. Con la cebolla pesa: Arequipa manda 60 de cada 100 kg. Por eso la línea de abajo dice cuánto mandan las otras.
* **«Demasiado calor» es 0,9 °C sobre el límite o más**, que es como cuenta el documento. «8 de 12 meses sobre 22 °C» era falso al lado de un 22,6. Lo que pasa por menos va en gris, y lo claro sale solo en los
  meses que cuentan en un año normal: así el dibujo y el botón dicen el mismo número.
* **Con la letra al doble, en un teléfono**, los tubos pasan a renglones y el calendario a una lista por provincia con los meses que pasan.

## La lluvia, en la chacra

Sale de `repeticiones` ([contrato.md](contrato.md), K15; [metodos.md](metodos.md), sección 5). Hoy trae una: la lluvia de Sullana y el limón.

* **Van juntas y no se sabe si una trae a la otra.** La barra de lluvia no toca el tubo, no hay flecha, y ninguna frase dice «por la lluvia». El calor también cambia en esos años.
* **No dice qué va a pasar este año**, ni con un signo de pregunta. Dice cuánto ha llovido, cuánto llevaban los otros a esa fecha y, cuando se sepa, cómo salió lo que se escribió el 1 de enero
  de 2027, con las dos cifras y sin «pasó» ni «no pasó» (`ahora.apuesta`): mira lo que llegó a Lima, y la cosecha del país, que va al lado, puede ir por su cuenta.
  La segunda medida ([metodos.md](metodos.md)) no sale: no cuenta como otra vez, y dos medidas juntas hacen más fácil acertar por suerte.
* **La regla va como la firmaron, sin porcentaje.** A la derecha de cada año va cuánto hubo de menos en miles de toneladas: es lo de ese año, no lo que se espera.
* **Noviembre y diciembre van claros** porque no entran en la suma. En 2026 cayeron 593 mm en esos dos meses: con 400 en el título, 4 de 6 lectores de prueba creyeron que la
  raya ya había pasado. Por eso la frase dice primero de qué año son y que no entran, y cada fila lleva bajo esas barras el año anterior.
* **También faltó en dos años de poca lluvia,** 2000 y 2013, tanto como en los más suaves de los seis. 2000 es de antes de la lluvia que se dibuja, y se dice igual. La frase viene firmada (`secos.frase`) y no sale si los datos dejan de sostenerla.
* **El tubo es lo usual de cada mes**, y por eso es recto: la cosecha cambia mucho de un mes a otro y eso no es noticia.
* **En 2017 la cosecha ya venía baja antes de la lluvia**, y la fila lo dice: no todo lo que hubo de menos ese año empezó con ella. Sale en cualquier año con todos los meses de enero a julio
  por debajo de 85 % de lo usual; hoy, solo en 2017. En la fila de este año no: en noviembre y diciembre de 2026 ya había llovido fuerte. No se sabe por qué venía baja, y la fila no lo dice.
* **Lo morado es lo mismo que en la papa**: lo que hubo de menos. Azul y morado se parecen para quien no distingue el rojo; no se tocan, uno es barra y el otro hueco, y cada año trae su cifra.
* **Con cuál se abre**: un alimento con calor y lluvia abre en la lluvia, salvo que hoy tenga más calor del que le conviene. El otro está a un toque.
* **Cada enero alguien vuelve a contar.** Si el año nuevo pasó la raya y la frase no lo nombra, la ronda se detiene y se queda con lo anterior.

### El canal del riego

Sale de `riego` ([contrato.md](contrato.md), K20): un canal que riega una parte del limón y lleva más de una semana casi sin agua en una época en que suele llevar más. Va en su propio recuadro, debajo de los años.

- **Es un hecho y no toca el dibujo de la cosecha:** ninguna flecha ni tubo va del canal al limón. En los cortes de antes el precio no se movió con él, y por eso ahí no se habla del precio.
- **Las dos frases van siempre juntas y con cualquier cantidad de texto.** La primera sola se lee «al limón le falta agua», y en esas semanas le cayeron unos 390 mm. El valle con más limón de Piura riega de otra
  represa.
- Una barra por día, y el día sin medir, en blanco: un cero diría que no llevó nada. Lo usual va semana por semana, porque de enero a febrero casi se triplica.
- Por qué se cortó va con quién lo cuenta y qué día. Si no hay quien lo cuente, no se dice.
- Se esconde al pasar `vence`, unos días después de lo último medido, aunque la página esté abierta.

## El Niño en 2027

Sale de `duracion` (la tabla mes a mes del ENFEN y los tres caminos) y de `calendario` (cada siembra, sus meses de riesgo y su cosecha). Sin `duracion` vigente la vista no se ofrece; sin `calendario` queda solo lo del ENFEN.

- **Lo que se espera manda en los tres caminos.** El titular empieza siempre por «Se espera que El Niño termine…», la vista se abre ahí y las dos rayas de esos meses no se mueven. Nadie tiene que salir diciendo que
  dura todo el año.
- **El titular lleva las dos posibilidades del último mes de la tabla**, la de que siga (38 de 100 en setiembre) y la de que siga fuerte (5). Con la segunda sola parecía que pasar de agosto fuera casi imposible.
  Es el mismo con los tres botones, y los botones no llevan número: se leía como la posibilidad del botón, y el ENFEN no da una por camino.
- **Y una frase firmada, mientras de la mayoría no se sepa:** «De la papa, la cebolla y el tomate que se cosechan hasta entonces, se sabe poco todavía». Con la fecha sola, tres de cuatro lectores simulados se iban tranquilos. Sale si dos de cada tres casillas o más no tienen respuesta, desde este mes
  hasta el último en que se espera que termine (`seSabePoco`; el 2 de enero, 17 de 24). Mientras sale, las dos posibilidades van justo debajo, más chicas. Nombra los alimentos del dibujo: es la cuenta de esos y de ninguno más.
- **Cada botón dice con qué calor se calcula** («Con el calor de 1998») y no a qué año se parece: «como El Niño de 1998» se leía como que iba a ser igual de dañino.
- **Cuántos meses seguidos lleva cálido el mar** (`calido`) es del mar frente a la costa, el ICEN del IGP, y no de la tabla del ENFEN. La frase es firmada y se imprime entera; las tres varas son sus mismas cifras. Cuenta los meses cálidos de cualquier fuerza; los 8 de «Del mar a la gente» son los de fuerza extraordinaria, de 2026 a 2027. Coinciden en la cifra y no son los mismos.
- **Cuál es el que se espera lo decide la fecha del ENFEN**, no un nombre fijo: el que termina a un mes, a lo más, de lo que dice el comunicado. Si ninguno queda tan cerca, el más próximo se llama «lo más parecido a lo
  que se espera». Si el comunicado no pone mes, manda el último en que es más probable que siga a que no (50 de 100 o más).
- **El tercer camino se llama «Todo 2027», y no es un tope.** Se llamó «el peor caso» hasta el 1 de enero de 2027. Con 2023 escondido, las noches de verdad pasaron del camino más caluroso en 9 de 36
  casillas ([resultado](cultivos-2023.md)): no es el techo de lo que puede pasar. Se va solo con 1 de 100 o menos de que siga fuerte.
- **Lo primero que se lee de un alimento es de dónde vendría con más calor del que le conviene**, y en qué cosechas: «Papa. Con lo que se espera, haría más calor del que le conviene en Barranca, Lima, Cañete y Huaura, en lo que se
  cosecha de setiembre a noviembre». Va una sola vez, arriba de su dibujo; en un teléfono, debajo de los botones. Donde no pasa ninguno, se dice de qué cosechas se sabe: las que dependen de este verano no son un «no».
- **De ningún alimento se dice cuánto dejaría de llegar ni cuánto menos rendiría cada mes.** La papa lo llevaba («de cada 100 kg… dejarían de mandar», «rendirían de 10 a 40 % menos», lo morado de los tubos). La cadena acertó lo que
  rindió cada hectárea en 2023, pero no los kilos ni los meses. Si el documento lo vuelve a traer, la página no lo escribe, y hay una prueba de eso.
- **La tabla del ENFEN termina en setiembre y el dibujo lo dice ahí**: vacío, se leía como que ya había terminado.
- **El camino largo nunca va solo**: lo que se espera va encima, con la misma letra. Las frases van en condicional.
- **El camino de todo 2027 junta dos años**: 1983 de enero a agosto y 2015 de setiembre a diciembre, porque 1983 se enfrió antes de terminar. Repetir 2026 tal cual no es un camino, y no se dice.
- **Cada casilla son los 100 kg enteros** que llegan a Lima **ese mes** (`mes`), y lo anaranjado, cuánto vendría de donde haría más calor del que le conviene. No es cuánto menos llegaría. Va en palabras, y siempre con «calor»: un «83», y después un «casi todo», se leyeron como lo que se iba a perder. Los cortes: 100, todo; desde 75, casi
  todo; desde 60, la mayoría; desde 40, la mitad; desde 15, una parte; menos, muy poco. Las cifras van en la tabla. Lo que pasa cualquier año (`siempre`) va pálido y dice «como siempre».
- **«Sin calor de más» no es que se salve.** En 1998 se cosechó 21 % menos tomate, que no pasa su límite en ningún mes. Por eso cada alimento lleva debajo lo que el país cosechó esos años.
- **Lo que no se sabe va a rayas**, con su porqué: «sin dato» son los meses de los que `calendario` no trae cuenta (en la papa, de marzo a agosto), y «según el calor de este verano», los que dependen de un verano que no ha pasado. En blanco, o lisos, se leía como que no pasaba nada.
- **Las casillas sin calor de más van en gris, no en verde.** En verde se leía «buena cosecha». El verde queda para lo que ya volvió.
- **La aceituna va primera**: es la única con una pérdida que ya se vio otras veces, y abajo del todo no la leían.
- **El renglón que presenta las casillas termina en «No es cuánto se pierde».** Un lector sumó lo anaranjado como pérdida.
- **Una sola casilla, a todo el alto**, es una cosecha que ya está decidida (`decidida`): su calor ya pasó y es la misma en los tres caminos.
- **Lo que depende del verano** es igual en los tres caminos: va una sola vez, sin cifra. No es «s/d» ni un cero.
- **Los alimentos van del que más alcanza el camino más largo al que menos**, sumando lo que pesa cada cosecha en el año. Esa suma no se escribe.
- **El mar y el campo van juntos** porque no se calientan a la vez: el mar es el del camino elegido (`mar`, el ICEN) y el campo, los grados sobre lo usual en los valles que siembran. De enero a marzo van en blanco: este
  verano ya va más caliente que los dos años de los caminos, y con sus cifras el camino largo parecería empezar más frío (`piso`).
- **El limón no lleva meses**: su renglón dice solo lo que el país cosechó en 1998 y 1983, sin casilla ni raya. La cuenta de sus flores no salió con 2023, y su lluvia no dice cuánto se perdería. En un teléfono, su botón abre esa frase
  y no queda el dibujo de otro. Debajo, lo que duraría El Niño lleva su título: al lado de la aceituna «no se entendía qué tenía que ver».
- **Lo que costó cada alimento en 1998** va en su propio cuadro, sin las rayas de este año y en gris, el color de lo que ya pasó: debajo de los meses de 2027 se leía como un pronóstico. Es el Mercado Mayorista N.° 1 de Lima, del INEI, y
  cambia con el alimento que se mira: con las doce verduras juntas, setiembre ya parecía normal, y la papa costaba más del doble. El limón no está en ese cuadro: con él van las doce, y lo dice. Se redondea de 5
  en 5 porque lo usual son solo dos años, 1995 y 1996. Del doble para arriba la casilla va encendida del todo, la misma vara para todos. Sus dos frases van siempre con la fila: la segunda es 2023, que fue distinto.
- **Por qué la papa costó el doble si se cosechó más** (`caro.cosecha`) va debajo de su fila, solo con la papa: cuatro lectores lo preguntaron. Es la cosecha del país según el INEI, en miles de toneladas: de enero a abril, 862 en 1997 y 1251
  en 1998; de julio a setiembre, 274 y 201; en el año, 2397 y 2589. Es un solo año, y otro mercado que el de hoy. K22 vuelve a sacar los dos porcentajes y el mes desde el que ya estaba cara.
  En la fila de su cosecha 1998 dice «algo más», sin cifra: el INEI y el ministerio dan 8 y 1 %, y «de 1 a 8 %» se leía como el rango de un pronóstico.
- **Lo que se sembró en otros años** (`siembra`) son tres frases que van siempre juntas, cada una con lo que cambió delante (lluvia, calor, precio). Sus cuatro varas están en la tabla: al lado de las frases nadie sabía por qué una iba llena y tres huecas. La llena no toca el cero.
- **La campaña más seca va pegada a la frase de la lluvia** (`siembra.seca`, firmada): sola, «suele ser 4 % menor» se lee como lo que cae en una sequía. Su vara, bajo la de la lluvia, lleva dos marcas: lo que fue (lleno) y
  lo que suele ser con esa lluvia (una raya). Lo que va de una a otra va punteado y sin nombre: la lluvia sola no lo explica, y qué fue no se sabe.
- **«Ver el año mes a mes»** tapa lo que no ha llegado y lo descubre en 4,8 segundos; no está si la persona pidió menos movimiento. Las cifras no ruedan: aparecen.
- Con la letra al doble, en un teléfono, las cifras no caben en su mes: salen del dibujo y van escritas debajo, las del alimento que se mira.
- **No hay precio ni cosecha de 2027**, y la pantalla no lo explica. Los modelos lo intentaron con la historia entera y no salió. Las dos frases firmadas, siempre juntas: «Seis o nueve meses antes, ni
  sabiendo cómo venía El Niño se pudo decir la cosecha o el precio de la comida mejor que con lo usual de cada mes y lo que ya venía pasando. Eso no quiere decir que El Niño no haga daño.»
  Las cifras, en [`pronostico-nino.md`](pronostico-nino.md).

### Del mar a la gente

Sale de `arrastre` (K25), firmada. Cada cifra la publicó alguien; aquí no se calcula ni se suma nada. La vista se ofrece con seis cajas o más con su cifra de 2027: con menos, ya no es lo que se espera. El 2 de febrero vencen
los precios y la pobreza, y el 31 de marzo casi todo lo demás: si nadie la renueva, se va sola.

- **Lo que una caja pesa en la economía va antes de sus barras.** La pesca abre con «es menos de 1 de cada 100 soles de lo que produce el país»: debajo, 64 y 74 solos se leían como el tamaño del golpe al país. Las palabras de la frase no cambian.
- **Las cajas no se suman.** Lo que pierden la pesca, las fábricas y el campo ya está dentro de lo que pierde la economía.
- **Los dos años de este El Niño van juntos**, 2026 y 2027: con 2027 solo, 1998 parecía peor. En la pesca, el golpe grande es el de 2026.
- **Los empleos de la pesca también llevan los dos años** (`esperado.otroAno`): 81 000 en 2026 y 20 000 en 2027, de la misma fuente. No se suman: la fuente no dice que sean personas distintas. Debajo del nombre va quién lo calcula, el gremio de la
  pesca, y no la unidad, que el nombre ya dice: «−20 000» solo se repitió como un hecho.
- **Solo tres tubos van a su medida**, los que entran a la economía, y son los de color. Los grises van todos del mismo grueso: uno más grueso se leía como más daño. La raya dice cómo se sabe; «van juntos» no lleva punta,
  porque nadie mostró que uno traiga al otro.
- **Una cifra de unos meses dice cuáles.** «Más de 10» es de enero y febrero de 2027, no del año. Los casos de dengue de 2023 llegan hasta noviembre.
- **Lo que sube lleva «+».** De +13,2 a más de +10 la comida no baja: sube más despacio.
- **El titular suma los dos años**, cada suma con su autor: 2,3 el Banco Central y 2,7 el Ministerio de Economía. Con un «entre» por año, los lectores sumaban lo menor con lo menor, y salía una cifra que nadie publicó.
- **En soles** (`esperado.enSoles`) es producción que se deja de hacer, no el costo de lo que se destruye. Lo calculó el Instituto Peruano de Economía en octubre, y se va con lo demás que se espera.
- **La barra de 2027 de la economía junta tres cuentas**: 1,2 es del Banco Central, 1,5 del Ministerio de Economía y 1,7 de BBVA Research; lo dice el renglón debajo de su dibujo. Ese dibujo es solo del Banco Central, y por eso termina en 1,2.
- **La cifra de un El Niño más largo** la tienen solo la fruta para exportar y la economía, cada una de una sola fuente, y la frase va entera: la de la economía cuenta también con que al mundo le vaya mal.
- **Lo que se pescó las otras veces** (`otrasVeces`, en la caja de la pesca): cada vez que el mar siguió cálido dos medios años seguidos, cuánto se pescó en el segundo, de cada 100 toneladas de esos mismos meses sin mar cálido. Un medio año va de abril a
  setiembre o de octubre a marzo, y es cálido con tres meses o más de un ICEN mayor de 0,5. Son cinco casos de cuatro El Niño: dice lo que pasó, no lo que pasará. K25 cuenta la frase desde los casos, que van uno por uno en la tabla, con qué es «lo usual». Vence el 20 de mayo de
  2027, cuando sale el dato de marzo: de octubre de 2026 a marzo de 2027 sería la sexta vez. Al renovar la cadena a fines de marzo, esta frase no se renueva con ella: se cuenta otra vez. Va aparte, con su título, «Otras veces»: seguida de «subiría 14,9 %», dos lectores de dos las vieron chocar
  (una es toda la pesca contra 2026, y la otra, la anchoveta contra lo usual). Tampoco va al lado de cuándo mejoraría la pesca, que lo dicen otros: una cosa no desmiente a la otra. Debajo van los años, sacados de los casos («dos veces entre 1997 y 1998»: seguidos se leían como el mismo El Niño contado dos veces), y por dónde va esta vez; «si dura hasta marzo» se va el 31 de marzo.
- **«Lo dice quien se nombra aquí»** es lo que alguien dice con su nombre y sin una cuenta publicada. Decía «alguien lo dice, sin contarlo», y se leía que nadie había contado los empleos, que sí cuenta el gremio. En la clave dice «alguien lo dice, con su nombre», porque ahí todavía no se nombra a nadie. Al abrir una caja no va entre paréntesis: la frase ya empieza con «Según…».
- **La pesca va en lo que queda de cada 100 que producía el año antes de El Niño**: 64 en 2026 y 74 en 2027, contra 2025, al lado de 1998 (contra 1996), 1983 (contra 1981) y 2023 (contra 2022). Con «−0,1 puntos» en el dibujo, lo primero que se leía
  era «no es grave». Con «−36» y después «−26», tres de tres lectores contaron dos caídas. Con «si antes producía 100: 64, 74», dos de dos lo dijeron bien a la primera. La barra entera son los 100. Es una cuenta y no lo que El Niño hizo: por eso dice «cuánto
  produce». 2017 no va: el año de antes también fue El Niño. Los 0,1 puntos quedan en su frase.
- **En la economía, 2026 también es un rango** («de −1,1 a −1,2»): la otra cifra es una entrada de `otrosEsperado` con `cuando` de ese año. Cada una va con su año, y debajo se dice de quién es. Con un solo −1,1 al lado de un −1,7 se sumaba 2,8, y el Ministerio dice 2,7.
- **Los puntos son contra un año sin El Niño.** La pesca y las fábricas dicen «lo que le quita a la economía del país, en puntos» al abrirlas, en la tabla y para quien escucha, mientras todo lo que llevan quite; si algo sumara, vuelven a «puntos del PBI». La economía dice «puntos del PBI, por El Niño». En el dibujo no cabe, y las tres se quedan en «puntos del PBI». Con «por El Niño» no bastaba: cuatro lectores de cuatro veían dos barras iguales de −0,1 sobre «caería 35,7 %» y «subiría 14,9 %» sin entender cómo. Por
  eso la frase de la pesca empieza con cuánto pesa en la economía, y va pegada a las barras.
- **Si la condición no cabe al lado de la cifra, el renglón no va** en la caja y queda solo 2026: nunca la cifra sola ni la condición cortada. Se lee al tocarla.
- **Una cifra con condición va con ella**: «−20 000 si pescan tarde» en la caja (decía «si empieza tarde», y preguntaban qué), y «si la pesca empieza tarde» al abrirla, en la tabla y para quien escucha. Tres lectores la repitieron como un hecho. Si la frase trae una condición que `CONDICIONES` no tiene, la cifra no se dibuja y se queda en la frase.
- **«El país crece, pero menos que sin El Niño»** (`ultimo.sinElNino`) va debajo de lo último medido del país: «produjo 3,0 % más» junto a lo que El Niño quita se leía como que no quita nada. Sale solo si el país crece, con la cifra del Banco Central para 2026. Se va el día en que vence lo que se espera, también en una página que quedó abierta.
- **Lo último contado** (`ultimo`) va aparte cuando está en otra unidad. Es lo que ya pasó, y nunca comparte vara con lo que se espera.
- **La línea del campo** mide los puntos que le quita a la economía (0,3 en 2026 y 0,4 en 2027, del Banco Central), y su caja, cuánto cambia la producción. Los puntos se leen al tocarla.
- **La lluvia ya contada** es de un lugar y de un día: la caja dice cuáles.
- **Lo que mejoraría se dice con su sujeto** («La economía mejoraría…»): sin él, se dudaba si era la economía o El Niño.
- **En un teléfono** las cajas llevan una palabra y las cifras salen al tocarlas.
- **Con «Esencial»** quedan el titular, el dibujo, las cifras, con qué se une cada caja y cuándo mejoraría. Las frases que explican vienen desde «Breve», aquí y en «Siembras y cosechas».

### Cómo se adapta el campo

Sale de `adaptacion` (K27) y no aparece sin firma. Lo que se sembró (lo de ahora que no es «lo dice») va antes y en su propio cuadro, «¿Cuánto se sembró?»: debajo de «¿Cómo se adapta?», dos lectores entendieron que se sembró menos por El Niño, y nadie lo mostró. Solo esas cifras, que son oficiales, van en negrita. Son hechos que otros publicaron, en dos columnas, agricultores y empresas, y ninguno aconseja. Lo de ahora caduca; lo que pasó otra vez, no, pero si solo queda eso el cuadro se va. Al tocar una caja de la cadena se marca lo
que le toca y lo demás se queda: la diferencia entre unos y otras solo se ve con las dos columnas. Qué no dicen esas cifras está en [`contrato.md`](contrato.md).

### La aceituna después de un invierno cálido

Sale de `aceituna` (K29), en «¿Qué pasó en otros años?», y no aparece sin firma. Dice qué se cosechó después de los tres inviernos con el mar más cálido, y que el de 2026 fue igual al mayor. **No dice cuánto se cosechará en 2027:** el 30 de noviembre, cuando eso se sabe, la frase se va sola.

- **Un cuadro con las tres cosechas,** cada una con cuántos grados más que lo usual tuvo el mar el invierno de antes, y qué año fue. Van con esas palabras: «3,6 °C» solo se leería como la temperatura del mar. El marco de cada barra es lo usual.
- **No lleva un renglón para la cosecha de 2027.** Uno vacío al lado de los otros tres se leería como un pronóstico.
- **En un teléfono, los cinco alimentos van antes del dibujo.** La lista está a tres pantallas, y dos personas que viven de la aceituna cerraron la página en «de cada 100 kg de papa». Debajo de los botones va la frase del que se toca: junto a su dibujo quedaba fuera de la pantalla, y «el toque casi no hizo nada». «Aceituna» trae ahí mismo su cuadro, y las demás cosechas se van mientras está escogida; antes bajaba hasta el final de la página, y el título quedaba a media pantalla, debajo de la papa. En un teléfono el cuadro está solo ahí, y el renglón de la lista lleva a él. En una pantalla ancha no hay botones: la lista ya está a la vista.
- **En la lista de las cosechas tiene su renglón,** el último, con un enlace que baja al cuadro: quien compra aceitunas cerraba la página al ver «Limón, Papa, Cebolla, Tomate». Lleva su razón («al año siguiente de un invierno con el mar muy cálido»): sin ella se juntaba con «el calor de 1998» del dibujo. Y dice cómo fue el invierno de 2026: quien no lo encontró ahí lo mandó como una suposición suya. Está firmado sin meses, sin color, sin barra y sin casilla. Si un lector lo toma por lo que pasará en 2027, el renglón se va y queda el cuadro.
- **Las barras son grises,** como todo lo de otros años. El rojo queda para lo que se espera de este.

### Cuánto tarda en volver

Sale de `vuelta` (K28) y no aparece sin firma. Todo lo que dice ya pasó: **no es un pronóstico de este El Niño**, y por eso el eje cuenta años desde el golpe y no lleva fechas.

- **El titular dice lo más rápido y lo que más tardó.** Con lo primero solo se leía «en un año todo vuelve». Debajo va lo que seguía mal y lo que no vuelve. Esa línea lleva las palabras firmadas de tres
  renglones (`CON_SUS_PALABRAS`, en `vuelta.js`): «seguían así los precios» no decía si altos o bajos. Cada uno va con sus años, del que menos lleva al que más. Un renglón nuevo no entra en ella hasta que tenga las suyas.
- **«Volvió, en toneladas»:** de otra manera se entendía que también volvieron el trabajo y lo que se ganaba. Lo dice solo si todas las frases del grupo hablan de toneladas.
- **La pesca de anchoveta va dos veces, seguidas, cada una con sus años:** en 2023 volvió en uno y de 2014 a 2017, en cuatro. Una sola engaña para un lado o para el otro. Los cuatro años cuentan desde que bajó, con El Niño todavía ahí.
- **Cómo termina cada vara es lo que se sabe:** la marca verde es que volvió; la que se deshace, que seguía así la última vez que alguien miró, y no que siga; la flecha, que no vuelve.
- **No todas se cuentan desde lo mismo:** las más, desde el año del golpe; los precios, desde que El Niño empieza. Lo lleva escrito cada vara. Comparar dos con distinto comienzo es solo aproximado.
- **Un año es lo más corto que se puede ver,** porque casi todas las cifras son de un año entero. «Volvió en un año» pudo ser en menos.
- **El crecimiento del país no está:** lo que tarda no lo separó nadie de lo demás que pasó esos años.
- **«Ver año por año»** destapa las varas de izquierda a derecha en menos de cinco segundos. No está si la persona pidió menos movimiento.
