# 2026-12-29 · Elegir cómo se calcula el color de un tema

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El color de un tema es siempre el peor de sus indicadores. El propietario pidió poder usar el promedio u otra cuenta, dar a cada indicador un peso de 0 a 1 y ver la cuenta al pasar el puntero | `los tres métodos dan lo que sale a mano` |
| R1 | Que cada persona ajuste su vista sin que una alerta desaparezca sin decirlo. Papeles: DAT, UX, QRE | `un rojo que no cuenta o queda promediado se dice…` |
| R2 | Se leyó cómo juntan niveles el JRC de la Comisión Europea, INFORM y los tableros de gestión; abajo | Ninguna |
| R3 | 1: un puntaje de 0 a 100 por tema (parece más exacto de lo que es). 2: «al menos N en rojo» (con temas de 2 a 5 indicadores, N no significa lo mismo). 3: media geométrica (con verde igual a 0, un solo verde lo borra todo). Elegida 4: el peor, el del medio y el promedio, sobre la misma función | La misma de R0 |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `nivel-tema.js` recibe `{metodo, pesos}`; sin ellos da lo de siempre. `elegir-nivel.js` dibuja la parte de la ventana | `sin elegir nada, manda el peor…` |
| R6 | Todas las combinaciones de tres indicadores, cuatro pesos y tres métodos | `ningún método da un color peor que el peor…` |
| R7 | T465 a T470 | Ver abajo |
| R8 | Falta que alguien que no la hizo la use sin ayuda | Ninguna |

## Qué dicen las fuentes

- Un promedio deja que lo bueno tape lo malo, siempre en la misma medida, y necesita cantidades, no solo un orden; sus pesos dicen cuánto de uno compensa a otro, y no
  cuánto importa ([JRC, *Aggregation*, 2023](https://knowledge4policy.ec.europa.eu/sites/default/files/COIN_2023_Step%206.%20Aggregation.pdf), láminas 4, 8 y 9). La mediana con pesos usa
  solo el orden (lámina 13).
- [INFORM Severity](https://drmkc.jrc.ec.europa.eu/inform-index/INFORM-Severity/Methodology) usa el mínimo, el máximo y dos medias según el paso, y no da resultado si falta una de sus tres dimensiones.
- No se halló una fuente sobre promediar rojo, ámbar y verde, ni sobre cuánto exagera «el peor» al sumar indicadores. Dos páginas que se buscaron no abrieron: la de un
  programa de tableros y el estudio del JRC sobre la regla «si uno falla, fallan todos».

## Compensaciones

- **T465.** El promedio pone números a los colores: verde 0, amarillo 0,5, ámbar 1 y rojo 2. Esa distancia la elegimos nosotros. Por eso no es lo de siempre.
- **T466.** Con «El peor de todos», una fracción no cambia nada: el indicador cuenta o no cuenta. La ventana lo dice y no la ofrece.
- **T467.** Lo que pone una institución no lleva peso ni entra en el promedio: si es peor que el resultado, manda.
- **T468.** Un peso de 0 sí puede dejar un tema en verde con un indicador en rojo. Se dice en la cuenta y en la ventana, y la franja de avisos, el titular, el mapa, la sala y el papel no
  siguen la vista de nadie.
- **T469.** Si falta el dato de más de la mitad del peso, se usa el peor de todos y se dice: lo que queda no representa al tema.
- **T470.** Los pesos son de cada navegador: dos personas pueden ver el mismo tema con distinto color. La cabecera dice «color propio en 1 tema».
- **T473.** Los seis precios de alimentos se reparten el peso de un solo indicador, porque miden casi lo mismo. Contados uno por uno, en un promedio valían más que la energía, el agua y las
  vías juntas, y si no llegaban se dejaba de promediar. Los casos y los hospitalizados por una misma enfermedad sí cuentan por separado: quien no lo quiera les baja el peso.

## Decision red team

1. Un promedio esconde un rojo. Fixed: «1 en rojo no se refleja» (`un rojo que no cuenta o queda promediado se dice…`).
2. Alguien baja un aviso oficial. Fixed: `lo de una institución no se baja…`, `test_lo_que_pone_una_institucion_no_ofrece_peso`.
3. Un indicador sin dato cuenta como verde y mejora el promedio. Fixed: `sin dato no es verde…`.
4. Se quitan todos los que tienen color y el tema dice «Sin aviso». Fixed: dice «Sin color» (`si se quita todo lo que tiene color…`).
5. Lo guardado está roto y deja un tema más calmado. Fixed: vuelve al peor de todos (`un cálculo guardado que no se entiende…`).
6. Nadie puede rehacer la cuenta. Fixed: sale escrita con sus números (`la cuenta del promedio se muestra entera…`).

## Revisión de esta parte: una aparte y la ronda 1 de Codex

Quince fallas distintas (diez de la revisión aparte y siete de Codex, dos de ellas las mismas), todas arregladas con su prueba.

- **Un empate exacto daba el color más calmado.** Seis sextos suman 0,9999999999999999. Las tres comparaciones llevan ahora un margen de una milmillonésima (`un empate exacto…`).
- **Con dos secciones plegadas**, la tira del mapa no decía su rojo; la de «Frente externo» callaba un ámbar tapado; y la de «Frente interno», sin sesión, parecía en calma (`test_con_dos_plegadas…`, `test_plegado_dice_tambien…`).
- **El borde para arrastrar** tapaba la flecha que pliega la sección de su derecha, y su estilo alcanzaba a los departamentos del mapa: en un teléfono los quitaba (`test_el_borde_no_tapa…`, `test_el_estilo_del_borde…`).
- **La explicación** decía «Ningún indicador llega a su corte» junto a un rojo tapado, y la división de los precios no cerraba al rehacerla (`un verde con un rojo tapado…`, `la cuenta escrita…`).
- **Lo guardado:** una fórmula nueva heredaba el peso 0 de otra borrada, un método mal escrito pasaba, y lo que se dejaba por no entenderse no se decía (`una fórmula nueva…`, `si se deja una parte…`).
- **Al comparar diseños**, arrastrar un borde guardaba el ancho: ahora no hay borde (`test_al_comparar…`).

## Ronda 2 de Codex

Nada que bloquee: tres importantes y una menor, arregladas con su prueba.

- **Dos pestañas.** Con un aviso de lectura a la vista, el primer cambio borraba lo que otra pestaña acababa de guardar. Ahora siempre se relee, salvo si el navegador no deja guardar (`test_lo_que_otra_pestana_guardo…`).
- **La cuenta escrita** redondeaba su divisor, y al rehacerla podía dar otro color. Un divisor que no es exacto va como suma, y un resultado redondeado lleva «≈» (`rehacer la cuenta escrita…`).
- **La tira del mapa** decía «0 dep. en alerta» con un solo departamento con dato. Ahora dice cuántos de 25 (`la tira angosta del mapa…`).
- **Un peso de una fórmula que ya no está** se dejaba sin decirlo (`un peso que se deja…`).

## Ronda 3 de Codex

Nada que bloquee: tres importantes, que ya estaban en el sitio, y una menor. Todas arregladas con su prueba.

- **«Deshacer estos cambios»** borraba también lo que otra pestaña había cambiado. Ahora quita solo lo de esa ventana (`deshacer quita lo de esta ventana…`, `test_deshacer_en_la_ventana…`).
- **Lo que no se pudo guardar** se perdía al llegar un cambio de otra pestaña. Se vuelve a poner encima y se guarda en cuanto se puede (`lo que no se pudo guardar…`).
- **Una lectura que falla un momento** hacía que el cambio siguiente borrara la vista guardada (`si un momento no se puede leer…`).
- **Un segundo dedo** movía el borde que había tomado el primero (`test_un_segundo_dedo…`).

## Ronda 4 de Codex

Nada que bloquee: tres importantes y dos menores, arregladas con su prueba. Las dos primeras las trajo el arreglo de la ronda 3.

- **Lo que no se pudo guardar** se anotaba como una operación que retenía datos internos después de salir y que podía dar error. Ahora se guarda solo la diferencia entre dos vistas, sin ningún dato (`salir con algo sin guardar…`, `los cambios seguidos…`).
- **Un dedo que se suelta fuera de la hoja** dejaba la pantalla a medio arrastrar (`test_un_dedo_que_se_suelta…`).
- **Un indicador con dos niveles**, el del equipo y el de una institución, se contaba dos veces: «1 de 2» donde el sitio decía «1 de 1». Se cuenta una vez y se explica en dos renglones (`un indicador con regla del equipo…`).
- **Con todos los temas en verde**, la tira angosta no decía nada (`con dos secciones plegadas y todos los temas en verde…`).

## Ronda 5 de Codex

No lo publicaría sin arreglar tres fallas importantes, todas de ajustes personales y ninguna de un color o una cifra; más una menor. Arregladas con su prueba.

- **Dos pestañas sobre el mismo tema** perdían un peso, o «Deshacer» lo dejaba puesto. El método y cada peso se juntan ahora por separado (`dos pestañas que tocan el mismo tema…`).
- **Dos fórmulas con el mismo nombre**, armadas en dos pestañas, se confundían. Se juntan una por una (`las fórmulas se juntan una por una…`).
- **Una fórmula guardada que esta versión no entiende** dejaba su lugar en el tema, y la siguiente aparecía ahí sin que nadie la eligiera. Ya estaba en el sitio (`una fórmula rota…`).
- **La lista «No cuentan»** no decía si lo apagado era el criterio del Tablero o el nivel de la institución (`un indicador con regla del equipo…`).

Todo lo de juntar vistas pasó a `deshacer.js`, con 4000 casos al azar: con una sola pestaña, «Deshacer» deja la vista de antes; con dos, lo que queda siempre se puede leer.

- **T474.** Si dos pestañas eligen a la vez los indicadores del mismo tema, se ven los de la que guardó primero. La fórmula de la otra no se pierde: queda en la lista de «Personalizar».

### Comprobación de cierre

Los cuatro arreglos de la ronda 5 quedaron bien, pero el nombre de una fórmula borrada («f1») pasaba a la siguiente. Con dos pestañas, una tarjeta podía mostrar una cuenta que nadie eligió ahí.
Ahora cada fórmula tiene un nombre que no se repite, y las guardadas con «f1» siguen valiendo (`una fórmula borrada no le deja su nombre a otra…`, `con una colisión en la vista…`).

- **T475.** Si al juntar dos pestañas hay más de doce fórmulas, quedan doce, y al volver a abrir se dice que una parte no se pudo leer.
