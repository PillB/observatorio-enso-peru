# Alimentos: que se vea y se use como «Cómo amaneció»

Sobre `896e1d21`. Se compararon las dos pantallas con las mismas cuatro ventanas, dos letras, seis estilos en claro y en oscuro, el modo sala y el papel.
Reglas y fuentes: `docs/tablero/alimentos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las piezas, los colores, los números del mapa, la leyenda, los bordes que se arrastran y «Personalizar» ya son los mismos. Lo distinto está abajo | `test_se_lee_en_cada_estilo` |
| R1 | Que pasar de una a otra no pida aprender nada, y que ningún texto diga más de lo que la cifra es. Papeles: UXA y dominio | `test_cada_seccion_empieza_en_un_renglon_y_ninguna_tapa_a_la_que_sigue` |
| R2 | La vara es la pantalla de al lado y no una guía de fuera: se midieron letra, alto, margen y desborde de cada pieza en las dos | Sin prueba: es la medida |
| R3 | Para el tapado a 1366 × 600: subir el alto mínimo de la fila o dejar que las secciones se encojan. Se eligió encoger, porque lo primero saca las secciones de la ventana | `test_lo_de_arriba_entra_en_la_pantalla_y_nada_se_sale` |
| R4 | Tres maneras de equivocarse, abajo | Las de arriba |
| R5 | Una sola regla de estilo para la cabecera de las tres secciones; el conteo de ciudades sale del archivo | `cada alimento dice de cuántas ciudades sale su cambio…`, en `tablero-alimentos.test.mjs` |
| R6 | Se leyó cada texto contra lo que su cifra mide | `Ayacucho dice que su costo no incluye pollo…`, en `tablero-alimentos.test.mjs` |
| R7 | Un pescado se elige, se comparte el enlace y se recarga: antes volvía a la papa | `test_abre_en_el_alimento_que_mas_subio_y_tocar_otro_trae_su_ficha` |
| R8 | Falta lo que toca a la página anfitriona, abajo | Sin prueba: es trabajo siguiente |

## Una al lado de la otra

| Qué | «Cómo amaneció» | Alimentos, antes | Aquí |
|---|---|---|---|
| Título de cada sección | Un renglón, con sus mandos al lado | Dos renglones, con el selector debajo | Fixed: un renglón |
| Pie de las secciones a 1366 × 600 | Se ve | «Esta semana» tapaba la fuente y los departamentos sin dato | Fixed |
| Enlaces dentro de una frase | El mismo alto que la frase | Renglones con distinta separación | Fixed |
| Departamentos sin dato | Una vez | Arriba, en la primera tarjeta y en el mapa | Fixed: arriba con sus nombres, en el mapa con su motivo, y en la tarjeta solo cuántos |
| De cuántas ciudades sale una cifra | Lo dice cada una | «21 ciudades» en todas | Fixed: 18 en pollo, 16 en res, 11 en oveja |
| Desplazarse | No hace falta: el detalle abre una ventana | La ficha y el departamento van debajo | Gap: abrirlos en la misma ventana que usa «Cómo amaneció» |
| Modo sala | Letra grande, sin controles | No tiene: al entrar vuelve la letra chica | Gap: es de la página anfitriona |
| Barra de avisos en rojo, «Imprimir» y «Salir» | Sí | No | Gap: es de la página anfitriona |

## Tres maneras de equivocarse

1. Que la cabecera en un renglón se corte con una letra ancha. Fixed: la prueba mide que nada se salga, y las capturas se hicieron también con letra ancha.
2. Que al encogerse el mapa no se lean sus números a 1366 × 600. Does not apply: la sección se desliza, como ya hacía.
3. Que alguien busque los departamentos sin dato en la tarjeta y no los halle. Trade-off T866.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T866 | La primera tarjeta dice «Son 8 de 19 departamentos con dato» y no repite cuáles faltan | Nombrarlos también ahí | Quien solo lee la tarjeta tiene que mirar la línea bajo el título |
| T867 | Los selectores no llevan su rótulo a la vista; lo dice su opción y lo lee el lector de pantalla | «Ver en el mapa» y «Ordenar por» en otro renglón | La primera vez se entiende por lo que dice la opción |
| T868 | `sin` en el costo de un departamento dice qué básico quedó fuera | Deducirlo de `nota: "pocos"` | Quien haga el lector tiene que escribirlo: res, cerdo y oveja también tienen pocos días en Ayacucho y no son básicos ahí |
