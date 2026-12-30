# Versiones del sitio, selector y analítica de uso

El sitio tiene dos versiones con el mismo contenido. Sirven para saber, con
datos, cuál resulta más cómoda.

| | A · Clásica | B · Agrupada |
|---|---|---|
| Navegación | Las trece pestañas en una fila (en el teléfono se desliza) | Cinco secciones con submenú: Inicio, El Niño, Lugares, Datos y Asistente; bajo la cabecera, las pestañas de la sección actual |
| Secciones largas de consulta | Desplegadas | Plegadas con una vista previa y «Mostrar toda la sección» |
| Listas de más de 15 entradas | Completas | Las 12 primeras y «Ver N más» |

Nada se quita en la B: todo sigue a un clic, el tutorial abre lo que tiene
que mostrar y al imprimir sale todo desplegado.

| Sección de la B | Pestañas |
|---|---|
| Inicio | Resumen, Boletín |
| El Niño | El Niño Costero, Pacífico, Océano y atmósfera, Historia |
| Lugares | Mi zona, Noticias, Memoria de desastres, Mapa |
| Datos | Datos, Metodología |
| Asistente | Asistente |

Lo que la B pliega (`FOLD` en `public/assets/js/sitio.js`): en Resumen, «¿Qué
significa para el Perú?» y «Fuentes oficiales»; en Boletín, cómo llega el
correo; en Historia, los impactos documentados; en Memoria de desastres, los
cuatro análisis a fondo y «Fuentes, método, límites y descargas»; en
Noticias, «Descargas y estado de los feeds»; en Metodología, la arquitectura,
«Cómo funciona» y el glosario.

## Quién ve cada versión

- En el sitio publicado en Cloudflare, la primera visita recibe A o B al azar
  (experimento `sitio` de `ab.js`, con las mismas reglas que los mapas: si un
  día hay una ganadora, 4 de cada 5 primeras visitas la reciben y el resto
  sale del sorteo parejo entre A y B). Qué gana lo decide solo la primera
  visita sorteada de cada navegador (si abrió una segunda pestaña), no las
  visitas de quien ya eligió ni las de un enlace `?sitio=`: ver
  [mapa-alertas.md](mapa-alertas.md#analítica-anónima-y-decisión).
  `sitio.js` no espera `/api/ab/defaults` antes de asignar, así que en la
  práctica la versión del sitio sale casi siempre del sorteo parejo.
- En local y en el espejo de GitHub Pages, que no tienen servidor de
  analítica, se ve la A mientras la persona no elija otra.
- El botón **Versión** de la cabecera dice cuál se está viendo y deja
  cambiarla. La elección queda en ese navegador (`localStorage`).
- En las pestañas con versiones propias (Noticias, Memoria de desastres,
  Boletín) el mismo botón deja cambiar también la del mapa.
- `#/datos?sitio=B` muestra la B a quien abre el enlace sin cambiar su
  elección ni contarla.

## Qué se mide

Al ocultarse o cerrarse la página, el navegador manda a `/api/uso/e` un
resumen de la visita desde el envío anterior:

| Medida | Qué cuenta |
|---|---|
| `sesion` | Sesiones nuevas (30 minutos sin actividad cierran una sesión) |
| `visita` | Qué número de visita de ese navegador era, en tramos: 1, 2, 3-5, 6-10, 11+ |
| `vuelta` | Para quien vuelve, los días desde la visita anterior: hoy, 1-7, 8-30, 31+ |
| `vista` | Veces que se abrió cada pestaña |
| `seg` | Segundos en cada pestaña con la página visible y en uso; sin tocar nada en 60 s el reloj se detiene |
| `abrir` | Secciones plegadas o listas cortadas que se abrieron (versión B) |
| `cambio` | Versiones que se cambiaron: `sitio:A>B`, `mapa:A>C`… |

El servidor (`functions/_lib/uso.js`) solo suma esos números por día y
versión del sitio en la tabla `uso_daily` de la base D1 de la consola.

El Tablero estratégico (`/tablero/`) es otra página y no manda esta medición.

## Privacidad

- No hay cookies, identificador de visitante, IP, página de origen ni huella
  del navegador. La tabla tiene cinco columnas: día, versión, medida, clave y
  número.
- El contador de visitas vive en el navegador de cada persona
  (`enso-uso-visitas`); al servidor solo llega el tramo.
- No se usa ningún servicio de terceros: la página solo puede conectarse a
  su propio origen (`connect-src 'self'`).
- Con «No rastrear», Global Privacy Control o la casilla **No participar en
  la medición** del selector no se manda nada. Al desmarcarla se vuelve a medir
  desde la siguiente carga de la página: lo que se hizo mientras valía el «no»,
  también en otra pestaña abierta, no se manda, y esas visitas no entran en la
  cuenta de cuántas van. La versión que se eligió entonces sí se cuenta
  después, como la de cualquiera que la usa.
- Con el modo de pruebas (`?pruebas=1`, ver [qa-reportes.md](qa-reportes.md)) tampoco se manda nada: son visitas de quien
  prueba el sitio, no de quien lo usa.
- Un navegador que no deja guardar (los datos de sitios bloqueados, o sin
  espacio) tampoco se mide: quien dijera que no tendría que repetirlo en cada
  visita, y cada visita contaría como la primera de otra persona. Por eso los
  números de abajo son solo de navegadores que sí guardan. El selector lo dice
  bajo la casilla, y ahí se ve siempre la primera versión, sin sorteo.
- Una ventana privada, o un navegador que borra los datos al cerrarse, sí
  guarda mientras está abierto: se mide, cada visita cuenta como la primera de
  alguien y el «no» se olvida al cerrar. Desde la página no se distingue de
  una primera visita.
- El servidor solo acepta envíos del propio sitio, valida cada campo contra
  listas cerradas (un texto que no está en la lista no se guarda), limita los
  segundos por pestaña y envío a 1800 y las filas por día a 30 000.

## La página de resultados

`/admin/analitica.html`, con la misma cuenta de la consola de revisores
(«Ingresar» en la cabecera del sitio y luego **Analítica**). Muestra, para 7,
30 o 90 días y comparando A con B:

- sesiones, proporción de quienes vuelven, tiempo en uso y pestañas por
  sesión, con una lectura en una frase (no compara con menos de 30 sesiones
  por versión);
- sesiones por día;
- dónde se pasa el tiempo y qué pestañas se abren;
- visitas repetidas y hace cuánto fue la anterior;
- qué versiones se cambian (cuántos pasan de A a B y de B a A);
- qué secciones plegadas de la B se abren, para saber si algo no debería
  estar plegado;
- los experimentos de los mapas y del sitio con su decisión.

La lectura (`/api/uso/stats`) pide la sesión de la consola: sin ella responde
401.

## Cómo leerlo

Más tiempo no es mejor por sí solo: en la B hay menos que recorrer para
llegar a lo mismo. Conviene mirar juntas tres cosas: si la gente vuelve más
con una versión, hacia cuál se cambian quienes prueban las dos, y si en la B
alguna pestaña se abre menos que en la A (lo que el menú esconde) o alguna
sección plegada se abre casi siempre (lo que no debería plegarse).

## Cambios aplicados a las dos versiones (30 de noviembre de 2026)

Un barrido del sitio en vivo con Playwright (13 pestañas × versiones A y B × escritorio y teléfono, con la medición
apagada en el navegador del barrido) tocó 2 008 controles: ningún error de JavaScript, ninguna petición fallida y
ningún botón sin efecto. Lo que sí encontró, y se cambió **en las dos versiones a la vez** (así no sesga la
comparación del experimento `sitio`, pero sí puede mover su métrica `use` en las dos: quien ve los avisos de su
lugar en el Resumen abre menos veces una segunda pestaña; al comparar con datos de antes del cambio, cortar en esa
fecha):

| Problema | Cambio |
|---|---|
| En el teléfono, versión A, la pestaña actual quedaba fuera de la fila (en `#/asistente`, a 1 320 px de una pantalla de 390) | La fila se desliza hasta la pestaña actual al cambiar de pestaña y al enfocarla con el teclado (solo con el teclado: moverla al tocar haría que el dedo se levante sobre la pestaña de al lado); el borde con pestañas ocultas se desvanece (`keepInView`, `edgeHint` en `sitio.js`) |
| En el Resumen, la respuesta (estados del ENFEN y de NOAA) empezaba a 570 px en un teléfono de 664 px de alto | Los estados van antes del panel de vigencia; cada tarjeta de estado ya lleva su fecha y «Dato actual no disponible» si venció |
| Quien vuelve a ver su distrito tenía que buscarlo cada vez (pestaña, escribir, elegir) | El Resumen dice los avisos de hoy de su último lugar de Mi zona ([mi-zona](mi-zona.md)), que ya se guardaba solo (#152) |
| Nombres de departamento y resúmenes de avisos del boletín a 22 px de alto; casillas de 13 px | Mínimo de 24 × 24 px (WCAG 2.2, 2.5.8) |

**Un error de ese cambio, corregido el 24 de diciembre de 2026.** El desvanecido es una máscara, y una máscara no
pinta nada fuera de la caja de su elemento. Al pasar de la A a la B con el selector, la fila (el mismo elemento)
conservaba el de la A y los cuatro menús de la B, que cuelgan fuera de ella, se abrían sin verse hasta recargar la
página o cambiar el tamaño de la ventana. La barra con las pestañas de la sección sí se veía. Lo mismo pasaba en la B
al angostar la ventana con el menú «Datos» abierto. Ahora la fila agrupada nunca se desvanece (`edgeHint`) y el menú
abierto se vuelve a medir al cambiar el tamaño o desplazar la página (`placeMenu`). De paso se corrigieron otras tres
formas de no ver las listas o el selector: las últimas pestañas quedaban bajo la pantalla en un teléfono acostado, la
ventana del tutorial tapaba lo que se abría desde la cabecera, y el panel de versiones se salía por la izquierda entre
561 y 680 px.

Para leer el experimento `sitio` entre el 30 de noviembre y la publicación de este arreglo:

- **Visitas de quien eligió la B viniendo de la A.** La vio rota en esa visita. Pueden salir peores de lo que serían el
  `leave`, el `keep` y el `use` de la B y, en `/api/uso`, sus segundos y pestañas, `cambio` de la B a la A, `visita` y
  `vuelta`. Para esas medidas, cortar en la fecha del arreglo.
- **La decisión (`rview`, `ruse`).** A quien le tocó la B abrió la página ya en la B y vio los menús, salvo que en esa
  visita fuera a la A y volviera o angostara la ventana con «Datos» abierto: esas cuentan en contra de la B. Quien
  recibió la A y cambió a la B en su primera visita cuenta en contra de la A. No hay un contador de cuántas fueron; los
  `cambio` de la A a la B son el tope de estas últimas.

## Pruebas

`python/tests/test_uso.py` y `python/tests/js/uso.test.mjs`: la API con una
D1 de mentira (validación, origen, topes, sesión para leer), las trece
pestañas en la B sin desbordes en cuatro anchos, el selector, el teclado, la
vista previa por enlace, el envío de una visita y la página de resultados.
`python/tests/test_browser.py` comprueba que los menús de la B se ven de verdad
(la pantalla cambia al ocultar cada enlace) al llegar desde la A y al angostar
la ventana, y que caben en un teléfono acostado; `python/tests/test_tour.py`,
que la ventana del tutorial no los tapa.

## «Cómo leer esto»

En las dos versiones, cada gráfico, mapa y tabla lleva una clave de lectura
plegable (`public/assets/js/leer.js`): qué se ve, qué quiere decir cada
color, cómo leer los valores y la escala (qué es normal, qué favorece a El
Niño o a La Niña) y qué no concluir. Las etiquetas de color dicen además su
significado al pasar el puntero. Las guías repiten umbrales que el sitio ya
publica (ICEN, RONI, tabla GRD); no clasifican nada. Para agregar una, se
añade una entrada a `GUIDES` con el id del título de la sección.
