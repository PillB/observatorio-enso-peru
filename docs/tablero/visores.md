# Los diez visores de alimentos

Página pública `#/publico/visores`. En el menú va junto a «Alimentos». Son diez dibujos que cuentan, paso a paso, **con qué se mueve el precio de un alimento y qué pasó otras veces**.
La página dice «Análisis propio, no oficial». Ninguno muestra un precio futuro.

Cada visor tiene su dirección: `#/publico/visores/motor`. Al abrir una, se ve lo mismo que quien la envió.

## Qué enseña cada uno

| N.º | Dirección | Qué pregunta contesta | Con qué |
|---|---|---|---|
| 1 | `motor` | ¿Qué empuja el precio, y se empujan entre sí? | Semanas pasadas de 19 alimentos en Lima |
| 2 | `rios` | ¿Por qué caminos entra la comida a Lima, y qué pasa si uno se corta? | Toneladas por origen y rutas calculadas |
| 3 | `capas` | ¿Qué coincide en el mismo lugar: mar, lluvia, campo, vías y precio? | Siete capas de un mismo mapa |
| 4 | `bloques` | ¿Dónde subió más? | Precio mayorista por ciudad |
| 5 | `red` | ¿Cómo viaja un golpe del mar al bolsillo? | Uniones medidas y uniones esperadas, cada una con su trazo |
| 6 | `tablero` | ¿Qué señales están fuera de lo usual? | Todas las señales, cada una con su último dato |
| 7 | `cascada` | ¿De qué región falta comida? | Toneladas de cuatro semanas contra las de hace un año |
| 8 | `quiebre` | ¿Está en un punto donde suele saltar? | Precio y llegadas de semanas pasadas |
| 9 | `loma` | ¿Qué cultivos están fuera de la temperatura que aguantan? | Estaciones del SENAMHI y fichas técnicas |
| 10 | `bifurca` | Después de un salto así, ¿qué pasó otras veces? | Saltos parecidos de otros alimentos |

Los límites de cada uno están en [límites y pendientes](limites-y-pendientes.md#diez-visores-de-alimentos).

## Cómo se usa

* **Los pasos** cuentan una idea cada uno. «Contar la historia» los pasa solos; «Presentar» agranda el dibujo y quita lo demás.
* **Las llaves** cambian un supuesto y el dibujo responde. Lo que sale con una llave movida se dice que es una prueba.
* **Ver las cifras en una tabla** trae los mismos números sin dibujo, para copiarlos o leerlos con un lector de pantalla.
* En el teléfono el dibujo se vuelve más alto y las etiquetas, menos. Con «reducir movimiento» no hay animación.
* El control «Cuánto texto» del Tablero vale aquí también.

## De dónde salen las cifras

Dos archivos en `public/assets/tablero/visores/`:

| Archivo | Qué trae |
|---|---|
| `datos.json` | Las cifras, la fecha de corte y, por cada bloque, de dónde sale, hasta qué día llega y cuántos días aguanta |
| `geografia.json` | Relieve y rutas. Solo cambia si se agrega una ruta o una ciudad |

`python/tools/tablero_visores.py` es la única puerta para cambiar `datos.json`:

```
cd python
python -m tools.tablero_visores ARCHIVO
```

Quita lo que es de trabajo interno, rechaza rutas, correos y enlaces, y no deja que un archivo más viejo pise al publicado.

## Cuando el dato falta o se atrasa

* Cada bloque se compara con el reloj de quien lee. Pasado su plazo dice «Atrasado» y los textos dejan de decir «hoy». El precio y las llegadas aguantan 12 días; las ciudades, 15.
* Si a un visor le falta lo principal, no se dibuja: dice qué falta. Los otros nueve siguen.
* Si el archivo no cumple, se dice con palabras y no se dibuja nada. La página y la prueba llaman a la misma función, `revisa`, en `publico/visores-documento.js`.

## La primera pantalla entra entera

Al abrir un visor no hay que bajar para ver su primera sección. En una laptop es el dibujo con su texto y sus botones; en un teléfono, el título, los pasos y el dibujo, y la explicación sigue debajo.

* `visores-pantalla.js` mide dónde empieza el dibujo y cuánto queda hasta el borde. El dibujo toma ese alto.
* Si el texto o el dibujo no entran, primero se aprieta lo de alrededor (`.vis-apretado`): la tira queda en sus nombres y los títulos se achican.
* En el teléfono el dibujo se achata hasta 400 de alto por 366 de ancho, y recién después se angosta. Más bajo, los rótulos se pisan.
* Si la sección de abajo se ve más del 80 %, el dibujo le cede lo que le falta para verse entera.
* Un teléfono echado no alcanza: ahí el dibujo entra entero después de bajar.

## Cómo cambiarlos de lugar

Una línea de `public/assets/js/tablero/subpestanas.js`:

* Con `antesDe: 2` van en el menú de pantallas, junto a «Alimentos».
* Sin `antesDe` quedan solo entre los «Datos públicos», con la misma dirección.

## Dónde está cada cosa

| Parte | Archivo |
|---|---|
| El montaje y la lectura de los dos archivos | `publico/visores.js` |
| La pantalla: lista, dibujo, pasos, llaves, teclado | `publico/visores-pantalla.js` |
| Los nombres, las preguntas y las notas | `publico/visores-textos.js` |
| Las tablas | `publico/visores-tabla.js` |
| El escenario que da a cada dibujo su tamaño y su tiempo | `publico/visores-escenario.js` |
| Cuánto mide el dibujo para que la primera pantalla entre en la ventana | `publico/visores-cabe.js` |
| Cada dibujo, con sus pasos | `visores/v01-motor.js` a `visores/v10-bifurcacion.js` |
| Lo que comparten: cuentas, colores, relieve | `visores/datos.js`, `base.js`, `relieve.js`, `prismas.js`, `svg.js` |
