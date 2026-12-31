# Combustibles: qué sube, dónde y desde cuándo

Página pública `#/publico/combustibles`. En el menú va entre «Alimentos» y «Lo que viene». **Los cortes y los tonos son criterio del equipo, no de una institución.**

No es la página [`#/publico/combustible`](combustibles.md), que trae las emergencias del MINEM y el precio de cada provincia. Esta trata de cuánto
**cambió** el precio, y enlaza a la otra. Por provincia solo muestra el cambio, para no repetir ese cuadro.

## Qué se ve

| Parte | Qué muestra |
|---|---|
| Mayor alza por combustible | Una tarjeta por combustible: el departamento que más subió, de cuánto a cuánto, el país y cuántos departamentos suben |
| Precio por departamento | El mapa: el combustible que más subió en cada uno o uno solo, con su cambio o su precio |
| Evolución del precio | Diciembre día por día, o 2026 por semana, de un departamento y del país. Se lee con el puntero o con las flechas del teclado |
| Precios por departamento | Todos los combustibles de un departamento, en los cuatro plazos, y el cambio de sus provincias |
| Cuadros de apoyo | Todos los cambios, precio mayorista en planta, demanda y existencias en refinerías, promedio semanal histórico y cotización internacional |

Los botones de periodo cambian todo a la vez. Los títulos no cambian: lo elegido se dice en la línea de abajo.

## Cómo se calcula

* **Precio:** de cada establecimiento, su último precio declarado en los 30 días anteriores al cierre de ese día. La cifra es la mediana. Donde hay gasolina y gasohol,
  cuenta la que declaró después. Se descartan los precios imposibles.
* **Cambio:** la misma cuenta al cierre de dos días: uno, 7 o 28 días antes, o el 4 de noviembre, que es la primera fecha de la serie en ese mes.
* **Quién entra:** desde 5 establecimientos. Con menos, el archivo no trae el lugar: con uno solo, la mediana sería su precio. `revisa` rechaza un archivo que lo traiga.
* **Quién encabeza una tarjeta:** desde 11 establecimientos en las dos fechas. Con menos, el cambio puede ser de unos pocos. **Desde noviembre** no se cumple del todo: la serie no trae el conteo del 4 de noviembre, solo que son 5 o más. Ahí se mira el del 30 de diciembre, y la página lo dice bajo las tarjetas y en la nota.
* **Niveles:** en un día o una semana, leve desde 0,5 %, moderada desde 2 % y severa desde 5 %. En cuatro semanas o desde noviembre, 0,5, 5 y 10 %. En las semanas que el MINEM publicó
  desde mayo de 2024, el alza mayor de un departamento llegó a 2 % en 29 de cada 100 casos y a 5 % en 9 de cada 100.
* **Cotización internacional:** en el diésel acierta el sentido del precio local 79 de cada 100 veces, contra 57 si solo se sigue su tendencia. En el GLP no aporta.

## De dónde sale

| Fuente | Hasta | Vence |
|---|---|---|
| OSINERGMIN, registro de precios de 2026 | 30 dic 2026 | 2 días |
| PETROPERÚ, lista de precios en planta | 31 dic 2026 | 7 días |
| OSINERGMIN, boletín semanal | 27 nov 2026 | 14 días |
| MINEM, existencias y ventas | 31 oct 2026 | 65 días |
| MINEM, promedio semanal por departamento | 12 nov 2026 | 14 días |
| BCRP, petróleo WTI | 29 dic 2026 | 7 días |

El documento es `public/assets/tablero/combustibles/visor.json`, con el esquema `tablero-combustibles/1`. **Es una foto: no se renueva sola.** Al vencer, cada fuente dice
«Atrasado» y los cuadros siguen con su fecha. El registro de OSINERGMIN lo baja una persona desde su página; el documento solo recibe medianas y conteos, sin
RUC, nombre ni dirección de ningún establecimiento. Renovarla es volver a armar ese archivo.

## Qué falta y por qué

* GLP en Apurímac, Loreto, Madre de Dios y Puno, y gasolina premium en Loreto: menos de 5 establecimientos lo registran. OSINERGMIN no dice por qué.
* GNV: solo hay en Callao, Ica, La Libertad y Lima.
* Enero de 2026: la cuenta mira 30 días atrás y el registro empieza ese mes.
* Existencias de plantas y grifos: no se publican.

## Los archivos

`publico/combustibles.js` monta y escucha; `-documento.js` revisa el archivo; `-modelo.js` hace las cuentas; `-vistas.js` y `-detalle.js` dibujan; `-linea.js` es el gráfico;
`-piezas.js`, las tablas con filtros; `-notas.js`, los globos.

    node --test python/tests/js/tablero-combustibles-visor.test.mjs
    cd python && python -m pytest tests/test_tablero_publico_combustibles.py
