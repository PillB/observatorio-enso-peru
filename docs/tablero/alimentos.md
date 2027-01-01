# Alimentos y cosechas: qué sube, dónde, y si el departamento entero está crítico

Página pública `#/publico/alimentos`. En el menú va entre «Cómo amaneció» y «Lo que viene». Solo trata de alimentos: precio, ingreso a
Lima y producción. **Los umbrales y los tonos son criterio del equipo, no de una institución.**

**El título es el sello:** «Alimentos: reporte al 28 dic 2026». Sale de `datosHasta` de la fuente de precio y no del reloj de quien mira. La fuente da el
día, no la hora. Debajo van la fecha de las otras series y los departamentos sin dato.

**Los cuatro periodos, los indicadores y las fórmulas propias** están en [alimentos-periodos.md](alimentos-periodos.md). Lo de esta guía es el último mes, con el que abre.

Son tres secciones, una al lado de otra: variaciones críticas, mapa y precio y abastecimiento por alimento. Debajo van lo de esta semana, la ficha de un
alimento y el detalle de un departamento. Entre las secciones y esta semana va la franja de indicadores.

## Variaciones críticas

| Tarjeta | Qué muestra | Desde cuándo sale |
|---|---|---|
| Costo mensual de alimentos básicos por persona | Cuánto cuestan al mes los alimentos que consume al menos la mitad de los hogares del departamento, y cuánto varió | Siempre: si ninguno llega a crítico, lo dice y nombra el mayor cambio |
| Básico en riesgo | Un alimento que come la mitad de los hogares del Perú o más, que sube y del que llega menos a Lima | 10 % de alza en el mes y 5 % menos de ingreso a Lima |
| Dos alzas de precio | Las dos mayores del mes, de ciudades y alimentos distintos | 30 %, con 5 registros o más en cada mes y confirmada al por mayor con 20 % o más |
| Carne | La mayor alza del mes | 20 %, con 5 días o más en cada mes |
| Ingreso a Lima | El alimento de 10 000 toneladas o más que más cayó en un año | 15 % |

Cada tarjeta tiene una «i» que abre su nota. Empieza por cómo leer la cifra, sigue con qué la explica y qué conviene revisar, y termina con el
sustento. Una línea que no ayuda a leer o a decidir no va. Es el mismo globo de los números de «Cómo amaneció»; los textos están en
`publico/alimentos-notas.js`.

Al tocar un departamento de una tarjeta, el mapa compara ese alimento entre departamentos, con el que se tocó en borde grueso.

### ¿Está crítico el departamento entero?

Un alimento que se dispara no vuelve crítico a un departamento si ahí se come poco. Por eso la cuenta pesa cada alimento por lo que se come.

* **Básico:** lo que comió en 15 días al menos la mitad de los hogares del departamento, según la Enaho 2025 del INEI (33 702 hogares; el
  departamento con menos muestra, Madre de Dios, tiene 603). Son entre 12 y 18 alimentos por departamento. El pan también es básico, pero ningún
  tablero publica su precio y no entra.
* **La cuenta:** kilos por persona al mes de cada básico, por su precio de diciembre; lo mismo con el de noviembre; se comparan las dos sumas. Los
  kilos no cambian. La leche va por lata de 395 g y el aceite por botella de 900 ml (0,83 kg): se convierten. Hace falta el precio de 4 de cada 5 básicos.
* **Los cortes:** crítico desde 10 %; en vigilancia desde 5 %. El Programa Mundial de Alimentos llama «alto» a un alza de 10 % o más de un mes a
  otro en el costo de una canasta ([Global Market Monitor](https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md)). El 5 % es
  criterio del equipo.
* **Al 28 de diciembre de 2026** hay ocho críticos: Apurímac (+17,0 %), Piura (+16,7 %), Junín, Huancavelica, La Libertad, Pasco, Lambayeque y Tacna.
* **La papa decide casi todo.** Con su precio quieto, solo Piura seguiría crítico. El precio de la papa junta variedades baratas
  y caras: si la que se come costara 40 % menos que ese promedio, Tacna quedaría en vigilancia (+9,4 %) y los otros siete seguirían críticos.
* **La pantalla dice cuánto depende de un alimento.** Es la incidencia de los índices de precios: se deja quieto el precio del que más empuja y se vuelve a
  sumar. Sin el alza en papa, Apurímac pasa de +17,0 % a +2,5 % y solo Piura (+13,1 %) seguiría en nivel crítico. `alimentos-costo.js` hace la cuenta.
* **Un mes contra el anterior no quita la estación.** El PMA (ALPS) y la FAO (IFPA) comparan con lo usual de ese mes en 3 a 5 años, y esa historia no está
  en el archivo. Como contraste, con los mismos kilos, comer lo básico cuesta entre 26 % y 43 % más que hace un año en los ocho críticos (sin contar las carnes ni la leche, que no tienen dato de hace un año): no es solo la estación.
* **No es la canasta básica del INEI** ni dice cuánto gasta un hogar: los soles suponen que se come en casa lo mismo que en 2025.

**Básico sin reporte:** tuvo precio en noviembre y ninguno en diciembre, en una ciudad que sí reporta otros alimentos. Avisa para verificar y no prueba
que falte. Si no hay ninguno, como en esta foto, la tarjeta no dice nada.

## El mapa

| Vista | Qué pinta |
|---|---|
| Un alimento (la primera: el que más subió) | Su cambio del mes. Entran los que tienen dato en cinco departamentos o más |
| El mismo alimento, con «Medida» (`/papa-anual`, `/papa-soles`) | Su cambio en un año, o cuánto cuesta frente al departamento que queda en la mitad |
| Una cosecha en riesgo (`/arroz-en-riesgo`) | Qué parte del cultivo pone el SENAMHI en riesgo alto o muy alto este mes |
| Costo de alimentos básicos (`/costo`), como dato general | La variación de arriba, con cuatro tonos: no subió, sin alerta, en vigilancia y crítico |
| Un alimento, envío a Lima | Toneladas de más o de menos frente a los mismos días del año anterior |

**Por qué no se usa la mediana de los alimentos.** En un mes la mayoría de precios casi no cambia. Con la mediana, Apurímac salía en 0 aunque la papa subió
58 % y comer lo básico costaba 17 % más. Se comprobó con los precios diarios del SISAP, que dan la misma lectura: de +13 % a +14 % en Apurímac,
Huancavelica, Junín y Piura. Pasco y Lambayeque dan +9,5 %, justo debajo del corte de 10 %.

Un departamento sin dato lleva trama, nunca cero, y la página dice el motivo de cada uno: Amazonas, Cusco, San Martín y Tumbes no tienen precio
en diciembre; Áncash y Puno tienen uno o dos días. Si un departamento tiene varias ciudades, el mapa usa la que queda en la mitad y dice las otras.

Cuando un departamento es crítico con una fuente y no con la otra, la página dice «en el límite» en su tarjeta, en el mapa y en su detalle. Sale de `otraFuente`,
en su `conjunto`: hoy lo traen Lambayeque y Pasco.

## La ficha de un alimento

Al tocar un alimento cambian el mapa y su ficha: precio, cuánto llega a Lima, de dónde llega y producción, cada uno con su fuente y su fecha. El pescado no
tiene mapa, porque solo Lima y Callao publican precio, pero sí ficha. El origen sale de los seis alimentos principales que la fuente da por departamento y
muestra los que aportan 5 % o más: puede faltar alguno, y la ficha lo dice.

**El motivo.** Cada tarjeta y cada ficha tienen una línea para la causa. Se escribe en `motivo`, dentro de la variación o del alimento, con `texto`, `fuente`,
`url` y `fecha`; si falta uno, la página no carga. Sin `motivo` dice «Motivo sin confirmar»: que un alimento empuje el alza o que un lugar envíe menos no es la
causa. Hoy ninguno la tiene.

## Esta semana

Lo del mes son series oficiales. Lo de los últimos siete días va aparte, con sus fechas: los tres alimentos que más subieron y los tres que más bajaron, desde
0,5 %, y los hechos de `hechos` (`texto`, `fuente`, `url`, `fecha`). Sin ninguno, lo dice.

## Lo que se eligió mientras no lo decidan los expertos

Son elecciones para no dejar la página a medias, no acuerdos. Cada una se cambia en un solo sitio.

| Pregunta | Por ahora | Qué se pierde | Dónde se cambia |
|---|---|---|---|
| ¿Qué alimentos? | Los 26 que trae el archivo, con bonito y jurel | El pescado solo tiene precio en Lima y Callao | `alimentos` en `precios.json` |
| ¿Qué precio ordena la lista? | El que paga la gente en el mercado | El mayorista suele moverse antes: se puede ordenar por él y tiene su tarjeta | `ORDENES` en `alimentos-tabla.js` |
| ¿Lista corta o todos? | Todos los que trae el archivo, ordenados por alza, por lo que menos llega a Lima, por un año o por el alza al por mayor | Es más larga | `alimentos()` en `alimentos-tabla.js` |
| ¿Quién es crítico si las fuentes no coinciden? | Manda la que está completa (SIEA) y se avisa «en el límite» | Dos de los ocho pueden no serlo | `CRITICO` en `alimentos-modelo.js` y `otraFuente` en `precios.json` |

## Cómo se lee la lista

* **No es un promedio de todo el Perú.** Son 21 ciudades de 18 departamentos y el Callao.
* **Precio:** el promedio del kilo en cada ciudad; se muestra la ciudad que queda en la mitad.
* **Mes y año:** el cambio de cada ciudad; se muestra el que queda en la mitad. No es la resta entre dos precios de la tabla.
* **Semana:** el promedio simple de los departamentos, los últimos 7 días frente a los 7 anteriores, con las mismas variedades y solo donde hay dato en
  las dos semanas. No es la mediana, porque en una semana la mayoría de precios no varía y daría 0. En cuántos sube y baja sale al pasar el puntero.
  Con `periodos.json` es el promedio de las ciudades, la misma cuenta de «Última semana»; el cuadro «Esta semana» y la columna dicen lo mismo.
* **Llega a Lima:** cambio de las toneladas frente a los mismos días de noviembre. Si un alimento sube 10 % o más y llega 5 % menos o peor, lo dice al lado.
* **Pescado (†):** se comparan los mismos mercados de Lima y Callao en las dos fechas; el año, solo Lima. El jurel no tiene mercados suficientes para dar un cambio.
* **Asterisco:** pollo, res, cerdo, oveja y leche se comparan con el 18 al 30 de noviembre, porque su serie empieza ahí. No tienen dato de hace un año.
* **Qué variedades entran.** Leche: solo la lata de 395 g; la leche fresca se vende por litro y cuesta menos, y promediarlas daba un precio que nadie paga. En
  Ayacucho solo hay precio de leche fresca, y en Junín la lata tiene precio (S/ 4,50) pero solo dos días en diciembre, sin cambio del mes: los dos costos van
  sin leche. Las demás juntan todas sus variedades, que sí van por kilo: papa (siete), plátano (bellaco, isla,
  seda y palillo), fideos (tallarín y a granel). El aceite es la botella de 900 ml. Un cambio en qué variedades se reportan puede mover el promedio.

## Los datos

`public/assets/tablero/alimentos/precios.json` (`tablero-alimentos/3`) es **una foto extraída el 30 de diciembre de 2026**, preparada fuera de
este repositorio: aquí entran solo cifras ya agregadas. Todavía no hay un programa que la renueve.
El 31 de diciembre se corrigió «Llega a Lima» de huevos, leche, fideos y plátano: el SIEA no había terminado de cargar el 28 y el 29. Cada cifra de esa columna se
comprueba con la suma de sus días (`test_tablero_alimentos_llegada.py`).

| Fuente del MIDAGRI | Qué da | Llega a | Vence a los |
|---|---|---|---|
| SIEA, abastecimiento y precios | Precio al consumidor y al por mayor | 28 de diciembre | 10 días |
| SIEA, mercados de Lima y Callao | Pescado | 28 de diciembre | 10 días |
| SISAP Ciudades | Carnes, lata de leche y la semana | 28 de diciembre | 10 días |
| SIEA, ingreso a los mercados mayoristas de Lima | Toneladas por alimento y por departamento | 29 de diciembre | 10 días |
| SIEA, valor de la producción | Cultivos para comer, a precios constantes; preliminar | octubre | 100 días |

El consumo sale de la encuesta de hogares del INEI (Enaho 2025, módulos 601 y Sumaria) y vence a los 600 días de cerrar su año. Aquí entran solo los
kilos por persona de cada departamento; los datos de los hogares no se copian.

* Una fuente vencida sigue a la vista con «Atrasado» y su fecha, y la línea bajo el título lo dice.
* De la producción se sacaron aceituna, arándano, café, cacao, espárrago, algodón, los pastos y la crianza. Uva, palta, mango y caña de azúcar sí cuentan, aunque
  también se exporten o vayan a la industria.
* **Entrar menos a Lima no prueba que falte:** puede haberse vendido en otro lugar.
* Algunas ciudades no reportan todos los días. Piura llega al 23 de diciembre: lleva `hasta` en su departamento y la página lo dice junto a su cifra.

`alimentos-documento.js` revisa el documento antes de dibujar. Si falta un departamento, una fecha o una cifra que hace falta, la página dice cuál.
También rehace el costo de cada departamento con sus kilos y precios: un alimento renombrado, otra unidad o una cifra que ya no cuadra detienen el
dibujo, y se dice dónde. **Los textos comparan diciembre con noviembre de 2026:** con precios de otro mes la página falla a propósito, para que quien
escriba el lector cambie los dos juntos (`MES`).

## «Personalizar»

Declara tres secciones y la lista de variaciones críticas, como pide [subpestanas.md](subpestanas.md). Lo que se quita es el sitio («La mayor alza de
precio») y no el alimento: sigue valiendo cuando el alimento cambia. Plegada, la tira nombra todas, también la que se quitó. No declara `rango`:
esos colores son de los niveles oficiales y aquí no hay ninguno.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `publico/alimentos-documento.js` | Revisa el documento y el mapa antes de usarlos |
| `publico/alimentos-modelo.js` | Tonos, vigencia y textos. Sin HTML |
| `publico/alimentos-costo.js` | El costo por alimento: comprueba la cifra y dice de cuál depende |
| `publico/alimentos-vistas.js` | Dibuja las tarjetas, el mapa y el departamento |
| `publico/alimentos-tabla.js` | Dibuja la lista de alimentos y sus columnas |
| `publico/alimentos-ficha.js` | Dibuja el título, la semana y la ficha de un alimento |
| `publico/alimentos-notas.js` | La nota de cada tarjeta y de cada cifra. Solo textos |
| `publico/alimentos.js` | Pide el documento, atiende los toques y revisa cada hora qué se atrasó |
| `menu.js` | El menú de pantallas de las dos cabeceras |

    node --test python/tests/js/tablero-alimentos.test.mjs
    AUDITA=1 node --test python/tests/js/tablero-alimentos-cifras.test.mjs   # cada cifra que se ve, contra el archivo
    cd python && python -m pytest tests/test_tablero_publico_alimentos.py
