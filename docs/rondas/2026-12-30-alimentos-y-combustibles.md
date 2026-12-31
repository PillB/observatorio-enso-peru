# Alimentos y cosechas, entre «Cómo amaneció» y «Lo que viene»

Propuesta en borrador. Reglas y fuentes: `docs/tablero/alimentos.md`. La primera versión, «Alimentos y combustibles», juntaba cinco temas
(vías, canasta, combustible, producción y clima). Esta la reemplaza; aquella queda en el historial de la rama.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se pidió que la página trate solo de alimentos y diga qué sube, dónde, y si el departamento entero está crítico | `test_sale_entre_las_dos_pantallas_y_se_va_y_se_vuelve_por_el_mismo_menu` |
| R1 | Quien coordina ve primero una variación con alimento y lugar; la toca y compara departamentos. Papeles: UXA, dominio y datos | `test_tocar_el_departamento_de_una_tarjeta_compara_ese_alimento_en_el_mapa` |
| R2 | El MIDAGRI publica precio por ciudad, ingreso a Lima y producción. Entran solo cifras agregadas | `test_la_foto_no_lleva_lo_que_no_es_publico` |
| R3 | 1: sumar las tarjetas a la página de cinco temas (mezcla vías y combustible con precios). 2: otra subpestaña más (el menú ya no cabe en una línea). Elegida 3: reemplazarla en el mismo lugar | `test_sin_cuenta_se_ofrecen_las_dos_vecinas` |
| R4 | Qué podía fallar: abajo | `una fuente vence al terminar su plazo…`, en `tablero-alimentos.test.mjs` |
| R5 | Documento, modelo, dibujo y módulo en archivos separados | `en el menú va entre…`, en `tablero-alimentos.test.mjs` |
| R6, en conjunto | Una alerta de un alimento se leía como si todo el departamento estuviera crítico. Cada tarjeta dice ahora las dos cosas | `que un alimento se dispare no vuelve crítico…`, en `tablero-alimentos.test.mjs`; `test_el_departamento_critico_en_conjunto_abre_su_mapa_y_el_selector_guarda_el_foco` |
| R6, lo que se come | El promedio daba el mismo peso a la papa y al ajo. Ahora pesa el consumo de cada departamento (Enaho 2025). Se probó sin papa: solo Piura seguiría crítico, y la documentación lo dice | `la foto publicada cuadra…` y `la tarjeta de básico en riesgo…`, en `tablero-alimentos.test.mjs` |
| R6, semana | «Sin cambio» escondía movimientos y «mixto» no se entendía. Se muestra el promedio de los departamentos, con un decimal | `la semana es siempre un porcentaje…`, en `tablero-alimentos.test.mjs` |
| R6, ceros | El mapa pintaba 0 donde la papa subió 58 %: usaba la mediana de los alimentos y el cambio de un año. Ahora abre con el costo de lo básico en el mes, y los puntos también lo usan. Comprobado con los precios diarios del SISAP | `en el mapa del costo, con casi todo quieto…`, en `tablero-alimentos.test.mjs` |
| R6, notas | La nota daba el criterio estadístico y no una explicación. La leyó alguien que no la escribió y marcó 20 puntos. Ahora dice cómo leer la cifra, qué la explica y qué revisar | `cada tarjeta abre su propia nota…` y `la nota del costo dice…`, en `tablero-alimentos.test.mjs`; `test_cada_tarjeta_abre_su_nota_dentro_de_la_ventana_y_escape_la_cierra` |
| R6, pruebas | Hallaron que la tira plegada no nombraba al departamento crítico y que «Mapa general» salía blanco sobre blanco en el estilo Señal | `una tarjeta que se quita sale de la lista…`, en `tablero-alimentos.test.mjs`; `test_se_lee_en_cada_estilo` |
| R6, enfoque en el alimento | La revisión del PR pidió que la página trate del alimento: título con la fecha del dato, mapa por alimento, escasez junto al precio, ficha, motivo y semana. Se quitó el puntaje de costo y producción: casi todo era precio | `el mapa abre con el alimento que más subió…`, `la lista se ordena por alza o por lo que menos llega…`, `la ficha de un alimento junta…` y `esta semana va aparte…`, en `tablero-alimentos.test.mjs`; `test_abre_en_el_alimento_que_mas_subio_y_tocar_otro_trae_su_ficha` |
| R6, empate | Apurímac (17,3) y Piura (16,8) se leen «+17 %» en el mapa y la tarjeta nombraba solo a Apurímac | `dos departamentos que se leen con la misma cifra…`, en `tablero-alimentos.test.mjs` |
| R7 | T760 a T769 y T861 a T867 | Las de arriba |
| R8 | Falta un programa que renueve la foto y que los expertos revisen los umbrales | Sin prueba: es trabajo siguiente |

## Qué puede fallar

1. La foto se vuelve vieja y alguien la toma por el estado de hoy. A los 10 días el titular lo dice y cada fuente lleva «Atrasado».
2. Un departamento sin dato parece estar bien. Lleva trama y su motivo.
3. «Crítico» se toma por un aviso oficial. La página dice que es criterio del equipo y no usa los colores de los avisos.
4. Se toma la cifra por un promedio de todo el Perú. La lista dice cuántas ciudades son y explica la cuenta con un ejemplo.
5. Se toma el costo de lo básico por la canasta del INEI. La página dice que no lo es y qué deja fuera: el pan y la comida fuera de casa.
6. Que entre menos arroz a Lima se lee como escasez. La tarjeta dice que no la prueba.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T760 | Crítico por el costo de comer lo básico, pesado con los kilos por persona de cada departamento, desde 10 % | Promedio con el mismo peso, sin el que más subió | La papa decide casi todo, y su precio junta variedades baratas y caras |
| T761 | La primera tarjeta sale aunque nadie llegue a crítico | Esconderla | Ocupa sitio en un mes tranquilo |
| T762 | La página de cinco temas se reemplaza entera | Dejar las dos | Se pierde la suma de vías, combustible y clima en un solo lugar; vías y combustible tienen su propia subpestaña |
| T763 | Sin sesión, el menú ofrece las dos pantallas vecinas | Esconderlas | Llevan al ingreso |
| T764 | Entra como borrador con una foto | Esperar al lector | Hay que decir su fecha en todas partes |
| T765 | La semana es un promedio de departamentos | La mediana, como en mes y año, o la palabra «mixto» | Un solo departamento con un salto grande mueve la cifra; mes y año siguen con la mediana |
| T766 | Seis departamentos quedan sin puntaje, con su motivo | Estimarlos con sus vecinos | El mapa tiene huecos |
| T767 | Si falta un departamento en el documento, la página falla y dice cuál | Mostrarlo como «sin dato» | Un documento incompleto deja la página sin lista |
| T768 | El mapa usa la ciudad que queda en la mitad y dice las otras | La que más subió | Cajamarca sale en +23 % aunque Jaén subió 99 % |
| T769 | Las secciones no declaran `rango` | Pintar de rojo la tira plegada | Plegada, la alerta se lee en el texto y no en un color |
| T861 | El mapa abre con el alimento que más subió; el costo queda como dato general | Abrir con el costo por departamento | Los ocho críticos se leen en la tarjeta y no en el mapa |
| T862 | Sale el puntaje de costo y producción | Dejarlo como una vista más | Ya no hay un mapa que junte precio y cosecha |
| T863 | Sin fuente, «Motivo sin confirmar» | Escribir como causa el alimento que empuja o el lugar que envía menos | Hoy todas las tarjetas lo dicen |
| T864 | El pescado entra con precio de Lima y Callao | Esperar a tener más ciudades | Bonito y jurel no tienen mapa |
| T865 | Pollo en la lista pasa a +6,4 %, la mediana de 18 ciudades. Reemplaza el +7,3 % de T857 | Contar Ayacucho, que tiene un solo día de precio en noviembre | Ayacucho queda sin cambio del mes para el pollo |
| T866 | La leche es solo la lata de 395 g del SISAP. El tablero la promediaba con la leche fresca y la página la llamaba lata | Un precio por cada tipo de leche | El costo de Ayacucho y el de Junín van sin leche (Junín pasa de +15,4 % a +16,5 %) y no hay cambio de un año |
| T867 | El aceite se dice por botella de 900 ml y se convierte a kilos en el costo | Seguir llamándolo kilo | El costo supone 0,92 kg por litro |
