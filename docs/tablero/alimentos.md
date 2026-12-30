# Alimentos y cosechas: qué sube, dónde, y si el departamento entero está crítico

Página pública `#/publico/alimentos`. En el menú va entre «Cómo amaneció» y «Lo que viene». Solo trata de alimentos: precio, ingreso a
Lima y producción. **Los umbrales y los tonos son criterio del equipo, no de una institución.**

Son tres secciones, una al lado de otra: variaciones críticas, mapa y alimentos que más subieron. Debajo va el detalle de un departamento.

## Variaciones críticas

| Tarjeta | Qué muestra | Desde cuándo sale |
|---|---|---|
| Departamento en conjunto | El promedio de lo que cambió en el mes el precio de sus alimentos | Siempre: si ninguno llega a crítico, lo dice y nombra al que más se acerca |
| Dos alzas de precio | Las dos mayores del mes, de ciudades y alimentos distintos | 30 %, con 5 registros o más en cada mes y confirmada al por mayor con 20 % o más |
| Carne | La mayor alza del mes | 20 %, con 5 días o más en cada mes |
| Ingreso a Lima | El alimento de 10 000 toneladas o más que más cayó en un año | 15 % |

Al tocar un departamento de una tarjeta, el mapa compara ese alimento entre departamentos, con el que se tocó en borde grueso.

### ¿Está crítico el departamento entero?

Un alimento que se dispara no vuelve crítico a un departamento. La papa subió 99 % en Jaén y los alimentos de Cajamarca, en promedio, 4 %.

* **La cuenta:** promedio del cambio del mes de todos sus alimentos, con el mismo peso y **sin el que más subió**, para que uno solo no decida.
  Hacen falta 15 alimentos o más. «Todas las carnes» y la res para sancochado no entran, porque cada carne ya cuenta.
* **Los cortes:** crítico desde 10 %; en vigilancia desde 5 %. El Programa Mundial de Alimentos llama «alto» a un alza de 10 % o más de un mes a
  otro en el costo de una canasta ([Global Market Monitor](https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md)). Aquí
  no hay pesos de consumo: el corte es una guía y no la misma medida. El 5 % es criterio del equipo.
* **Al 28 de diciembre de 2026** solo Piura está crítico (+13,9 %; 10 de 23 alimentos suben 10 % o más). En vigilancia: Tacna, Lambayeque, Loreto y Junín.
  Con cualquier corte entre 8 y 13 % el resultado es el mismo.

## El mapa

| Vista | Qué pinta |
|---|---|
| Presión sobre los alimentos (la primera) | 0 a 100 puntos: alza del precio más baja de la producción, en un año. Cada 1 % vale 2,5 puntos, hasta 50 por lado. Lo que mejora suma 0 |
| Todos los alimentos | El cambio en conjunto de arriba, con cuatro tonos |
| Un alimento | Su cambio del mes. Entran los que tienen dato en cinco departamentos o más |
| Un alimento, envío a Lima | Toneladas de más o de menos frente a los mismos días del año anterior |

Un departamento sin dato lleva trama, nunca cero, y la página dice el motivo de cada uno: Amazonas, Cusco, San Martín y Tumbes no tienen precio
en diciembre; Áncash y Puno tienen uno o dos días. Si un departamento tiene varias ciudades, el mapa usa la que queda en la mitad y dice las otras.

## Cómo se lee la lista

* **No es un promedio de todo el Perú.** Son 21 ciudades de 18 departamentos y el Callao.
* **Precio:** el promedio del kilo en cada ciudad; se muestra la ciudad que queda en la mitad.
* **Mes y año:** el cambio de cada ciudad; se muestra el que queda en la mitad. No es la resta entre dos precios de la tabla.
* **Semana:** los últimos 7 días frente a los 7 anteriores, por departamento, con las mismas variedades y solo donde hay dato en las dos semanas. Se
  dice en cuántos sube y en cuántos baja. Si el cambio de la mitad es 0 pero más de la mitad se movió, dice «mixto» y no «sin cambio».
* **Asterisco:** pollo, res, cerdo y oveja se comparan con el 18 al 30 de noviembre, porque su serie empieza ahí. No tienen dato de hace un año.

## Los datos

`public/assets/tablero/alimentos/precios.json` (`tablero-alimentos/2`) es **una foto extraída el 30 de diciembre de 2026**, preparada fuera de
este repositorio: aquí entran solo cifras ya agregadas. Todavía no hay un programa que la renueve.

| Fuente del MIDAGRI | Qué da | Llega a | Vence a los |
|---|---|---|---|
| SIEA, abastecimiento y precios | Precio al consumidor y al por mayor | 28 de diciembre | 10 días |
| SISAP Ciudades | Carnes y la semana | 28 de diciembre | 10 días |
| SIEA, ingreso a los mercados mayoristas de Lima | Toneladas por alimento y por departamento | 29 de diciembre | 10 días |
| SIEA, valor de la producción | Cultivos para comer, a precios constantes; preliminar | octubre | 100 días |

* Una fuente vencida sigue a la vista con «Atrasado» y su fecha, y el titular lo dice.
* De la producción se sacaron los cultivos de exportación o industria, los pastos y la crianza.
* **Entrar menos a Lima no prueba que falte:** puede haberse vendido en otro lugar.
* Algunas ciudades no reportan todos los días. Piura llega al 23 de diciembre.

`alimentos-documento.js` revisa el documento antes de dibujar. Si falta un departamento, una fecha o una cifra que hace falta, la página dice cuál.

## «Personalizar»

Declara tres secciones y la lista de variaciones críticas, como pide [subpestanas.md](subpestanas.md). Lo que se quita es el sitio («La mayor alza de
precio») y no el alimento: sigue valiendo cuando el alimento cambia. Plegada, la tira nombra todas, también la que se quitó. No declara `rango`:
esos colores son de los niveles oficiales y aquí no hay ninguno.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `publico/alimentos-documento.js` | Revisa el documento y el mapa antes de usarlos |
| `publico/alimentos-modelo.js` | Tonos, puntos, vigencia y textos. Sin HTML |
| `publico/alimentos-vistas.js` | Dibuja |
| `publico/alimentos.js` | Pide el documento, atiende los toques y revisa cada hora qué se atrasó |
| `menu.js` | El menú de pantallas de las dos cabeceras |

    node --test python/tests/js/tablero-alimentos.test.mjs
    cd python && python -m pytest tests/test_tablero_publico_alimentos.py
