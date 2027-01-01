# Umbrales propuestos: bajo, medio y alto, y qué cambio es grande

Pedido del equipo (30 de diciembre de 2026): que cada indicador diga desde cuánto su nivel es bajo, medio o alto, y desde cuánto un
cambio merece una flecha ámbar o roja, con el sustento a la vista. **Son propuestas: el equipo todavía no las aprueba.** El semáforo no cambia:
sigue con sus reglas (`cortes-gravedad.js`), que juntan cantidad y crecimiento.

## Dónde se ven

- **Tablero.** La flecha de cada número y la de cada tema: verde si mejora; gris si no cambia o empeora poco, ámbar si empeora moderadamente y roja si empeora mucho. En la ventana
  de cada número, «Qué es bajo, medio y alto». Con qué se decidió cada uno está en [`sustento.md`](sustento.md) y, para el semáforo, en
  [`semaforo.md`](semaforo.md): son para quien revisa los cortes y ya no salen en la pantalla.
- **Página de los expertos** (`umbrales-del-semaforo.html`). La propuesta va en gris dentro de cada casilla y se escribe
  encima. El sustento va al pie de cada ficha. Lo escrito se guarda aparte de «Los cortes» y viaja con «Exportar o importar».

## Cómo se decide un nivel

En este orden: un corte oficial (`oficial`); una fuente publicada (`publicada`); la historia del propio indicador (`historia`): el medio se pasó 1 de
cada 4 veces y el alto, 1 de cada 20 (percentiles 75 y 95); una cuenta a partir de otro dato (`derivada`); y, si no hay nada, un juicio nuestro que lo
dice (`juicio`). Todos, menos las reglas, dicen además qué habría pasado con ese corte en la historia que hay.

Un total del año nunca baja: se compara con otros años en la misma fecha, o se deriva de otro corte. Los daños por lluvias y huaicos se juzgan por
semana, con las 276 semanas de noviembre a abril desde 2016.

## Cómo se decide un cambio

Se comparan todos los pares de un día, una semana, cuatro semanas y un año que caben en la historia, y se toman los mismos percentiles 75 y 95 de lo que empeora.
Un dato que ya es un porcentaje cambia en puntos.

- Con menos de 20 comparaciones no se usa ese plazo: vale el más cercano.
- Subir la mitad siempre es medio y duplicarse siempre es alto. Menos de 5 % no se marca, ni menos de 10 % en rojo; la demanda eléctrica máxima usa 1 % y 3 %.
- Con pocos casos antes se compara contra un mínimo: de 1 a 2 no es «el doble». El texto de la flecha distingue la magnitud usada para el umbral de la diferencia observada.
- Sin historia se usa cuánto cambia una cuenta por azar (Poisson): 1,28 y 1,96 veces √(2 ÷ x).

## Los archivos

| Archivo | Qué hace |
|---|---|
| `propuestas.mjs` | Qué se propone para cada indicador, con su fuente. **Es lo único que se escribe a mano** |
| `calcula.mjs`, `sustento.mjs` | La cuenta, y el párrafo escrito con los mismos números |
| `genera.mjs`, `documentos.mjs` | Escriben `umbrales.json`, `umbrales-datos.js` (en el Tablero), `sustento.md` y `semaforo.md`. Con `--revisa` solo comparan |
| `saca-datos.mjs` | Saca `datos.json`, las series con que se calcula, de la página de los expertos |
| `historia.py` | Saca `historia.json` del catálogo de emergencias y de los reportes 251, 262 y 270 de la Defensoría |
| `pon-umbrales.mjs`, `pagina.js`, `pagina.css` | Ponen el bloque en la página de los expertos |

Para cambiar un umbral: edite `propuestas.mjs` y corra `node docs/tablero/umbrales/genera.mjs`. Para poner al día la página, parta de su última versión **sin**
este bloque, que vive en la rama `claude/project-thread-jo4znn` y no en `main` porque pesa casi 9 MB:

```
node docs/tablero/umbrales/saca-datos.mjs pagina.html   # si trae datos nuevos
node docs/tablero/umbrales/genera.mjs
node docs/tablero/umbrales/pon-umbrales.mjs pagina.html pagina-con-umbrales.html
```

La página ya publicada no se parte de cero: las fichas de «Alimentos» se agregan o se ponen al día sobre ella, y el bloque de umbrales se rehace entero. Los cortes que guardaron
los expertos no se tocan, porque cada uno vive con el nombre de su ficha.

```
(cd python && python -m tools.alimentos_historia /tmp/semanas.json)     # dos años del SIEA, un minuto
cd docs/tablero/auditoria/umbrales
node historia-alimentos.mjs /tmp/semanas.json                           # la foto: alimentos-historia.json
node pon-alimentos.mjs publicada.html fichas.html --solo-fichas
node ../../umbrales/saca-datos.mjs fichas.html && node ../../umbrales/genera.mjs
node pon-alimentos.mjs publicada.html con-alimentos.html && node arreglos.mjs con-alimentos.html nueva.html
node prueba-pagina.mjs publicada.html nueva.html
```

## Lo que falta saber

- No se pudieron abrir y por eso no se citan: el artículo de Bortman sobre el canal endémico, la nota técnica de percentiles del SENAMHI y los
  boletines en PDF del CDC. Con ellos se revisarían enfermedades y lluvia.
- El caudal en Sullana usa un corte nuestro, 1800 y 2500 m³/s, que el equipo aceptó como provisional el 31 de diciembre de 2026 (`auditoria/umbrales/chira.mjs` lo pone en su
  ficha). Descansa en pocos casos y falta que lo confirme un ingeniero del río. Los de Poechos salen de él y no se probaron aparte. Las hectáreas inundadas no tienen ni historia ni fuente.
- El COEN que lee el Tablero trae menos reportes que el catálogo: sus daños por semana pueden quedar un nivel por debajo.
