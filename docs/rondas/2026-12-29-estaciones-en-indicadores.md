# 2026-12-29 · La revisión de estaciones, en «Indicadores»

`estaciones.yml` ya guardaba cada noche qué pluviómetros marcan cero sin explicación y qué ríos se desbordaron antes del rojo, pero nadie lo veía en el sitio.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los dos documentos están en `data-estaciones` y ningún flujo los publicaba | |
| R1 | Meta: una fila y una ventana por documento, sin que ninguna parezca un aviso de hoy | «los ríos desbordados bajo el rojo son historia…» |
| R3 | Copiar los documentos al sitio (elegida), pasarlos por el corte del tablero (pide cuenta y su robot no los necesita) o recortarlos al copiar (otro formato que mantener) | |
| R5 | Un paso en `observatory.yml`, dos lecturas y `indicadores-estaciones.js` | `test_cada_documento_llega_al_sitio_por_su_lado` |
| R6 | Cinco mutaciones en la pantalla; todas hacen fallar una prueba | `tablero-indicadores.test.mjs` |
| R7 | Sin rama, con un documento dañado, con uno que falta, con otra forma y con más de dos días | Las mismas y «la revisión de pluviómetros con más de dos días…» |
| R8 | Visto en Chromium a 1433 y a 390 px con los documentos completos del 28-12. En el teléfono el motivo quedaba fuera de la ventana: las tablas pasaron de cuatro columnas a dos | Sin prueba: es un informe |

De paso, los cortes de luz (#338) salían con el texto de uno solo como título. Llevan ya el nombre del conjunto, y una prueba recorre todas las listas de hechos para que la próxima no lo repita.

## Decision red team

1. «Marca cero» se lee como «está malogrado». Fixed: la ventana dice que es una duda; la prueba rechaza la palabra.
2. «3 con cero dudoso» hace creer que los demás están bien. Fixed: la fila dice de cuántos no se puede saber.
3. Un desborde de 2017 se lee como de hoy. Fixed: etiqueta «Historia», sin color de nivel, y la ventana empieza por ahí.
4. El caudal del desborde se toma por un umbral nuevo. Fixed: el rojo oficial va al lado, con su enlace. La propuesta de este observatorio (#391) sale solo en la ventana, después del rojo, y dice que no es oficial.
5. El caudal medido se lee como el caudal con que el río empezó a salir (lo halló la revisión automática del PR 415: en Chosica, los 116 m³/s son el pico y el agua ya estaba afuera). Fixed: el encabezado sigue `salida`.
6. Un documento dañado se publica. Fixed: cada uno se comprueba y va por su lado.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T442 | 2026-12-29 | El tablero pide, con la sesión abierta, los dos documentos completos de estaciones | Unos 480 KB sin comprimir por visita, aunque nadie abra «Indicadores» | Es un solo formato, el que valida `docs/estaciones/`; se piden cada 12 horas | Si alguien se queja de la demora con datos móviles |
