# 2026-12-30 · Un aviso rojo del SENAMHI podía esperar 25 horas para llegar al sitio

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El sitio se publica dos veces al día y cuando se une un cambio. Del 23 al 30 de diciembre, sin contar las publicaciones por cambios de código, 88 avisos de ríos y meteorológicos esperaron 5,6 horas de mediana, 13 en 1 de cada 10 y 25,4 el peor. GitHub empezó la corrida de las 12:17 entre las 15:52 y las 20:05, y la de las 23:37 entre las 6 y las 8:36. El 30 a las 17:18 faltaban cuatro avisos, tres de ellos naranjas. Ya pasó con los pronósticos de 24 horas (`2026-12-28-pronostico-nuevo-publica.md`) | `el 30 de diciembre faltaban tres hidrológicos y el meteorológico 548, con su fuerza` |
| R1 | Meta: que un aviso naranja o rojo llegue en la vuelta siguiente del tablero, sin publicar de más, y que se sepa si uno no entra. Puertas G2 y G6. Roles QRE, SEC, DOM | `python/tests/js/avisos-faltan.test.mjs`, escrita con respuestas de verdad |
| R2 | `aviso_hidro_pub` trae los avisos vigentes con número, nivel (1 a 3) y hora de emisión. `view_aviso` da un aviso por número; el siguiente no existe hasta que sale. El fin de un sistema de alerta, según el Marco de Sendái que cita la OMM, es que la gente pueda actuar «con tiempo suficiente» ([boletín 71-1](https://wmo.int/resources/wmo-bulletin/wmo-bulletin-vol-71-1-2022/communicating-life-saving-action-enhancing-messaging-early-warnings-systems)) | `test_los_avisos_que_se_comparan_son_los_que_lee_el_sitio` |
| R3 | Abajo, en «Rutas comparadas» | La simulación con 101 avisos emitidos del 14 al 30 de diciembre |
| R4 | Siete formas de fallar, abajo | Abajo |
| R5 | `.github/scripts/avisos-faltan.cjs` compara; `pronostico-turno.cjs` decide; `observatory.yml` recibe `motivo` y lo pone en su título | `python/tests/js/pronostico-turno.test.mjs`, `test_la_publicacion_que_se_pide_lleva_su_motivo_en_el_titulo` |
| R6 | 27 mutaciones a mano en los dos guiones (umbrales, topes, filtros, cierre de la incidencia): las 27 hacen fallar una prueba | Las dos pruebas de Node |
| R7 | Se simuló: capa caída, HTTP 503, respuesta sin la lista, avisos sin número, nivel que no se entiende, numeración que empieza de nuevo en enero y título del sitio cambiado. En todas se avisa o se pide de más; en ninguna se dice «no falta nada» | `una capa que cambió se avisa y no pasa por «no falta nada»`, `en enero la numeración empieza de nuevo y el aviso 1 no se pierde` |
| R8 | Sin comprobar hasta que esté en `main`: cuánto pasa de verdad entre la emisión y el sitio. Falta: sismos, tsunamis, oleajes y volcanes siguen esperando la publicación (T841) | no test: es una revisión del sitio ya publicado |

## Rutas comparadas

Se simularon con la hora de emisión de 90 avisos de ríos y 11 meteorológicos, y una vuelta del tablero cada 80 minutos, que es lo medido.

| Ruta | Naranja o rojo: mediana y peor | Publicaciones de más al día | Por qué sí o por qué no |
|---|---|---|---|
| Como hoy, dos horarios y el equipo del Perú | 4,5 h y 9,5 h si GitHub no se atrasa más que siempre; medido, 5,8 h y 22,3 h | 0 | Un aviso de crecida pierde sentido a las 6 horas |
| Más horarios en `observatory.yml` | Sin garantía | 2 a 4 | GitHub atrasa el de las 12:17 de 3 a 8 horas: otro llegaría igual de tarde |
| Publicar en cada vuelta | Hasta 1,4 h | 18 | Cada publicación ocupa unos 9 minutos, y casi siempre sin nada nuevo |
| Pedir si falta algo, tope 8, amarillo junto | 0,8 h y 3,4 h | 3,1 | El peor día un naranja espera por el tope |
| **Pedir si falta algo, tope 12, amarillo junto** | **0,8 h y 1,4 h** | **3,4; 10 el peor día** | Elegida |
| Que el navegador lea el SENAMHI | Al abrir la página | 0 | Cada visita cargaría al SENAMHI, y el Boletín, los correos y el mapa seguirían viejos |

## Decision red team

1. El sitio pierde un aviso y se publica todo el día. Fixed: tres veces por aviso y una incidencia, `si el sitio sigue sin un aviso después de tres publicaciones por él, deja de pedir y abre una incidencia que lo nombra`.
2. Uno que no entra deja esperando a otro que recién sale. Fixed: `uno perdido no frena la publicación de otro que recién sale`.
3. Un aviso con fecha de emisión anterior a la hora en que aparece se da por perdido sin haberlo intentado. Fixed: los intentos se cuentan por su clave en el título de la corrida, no por hora, `para darlo por perdido no cuentan las que fallaron, las de otro aviso, ni un número que solo empieza igual`.
4. El motivo viaja a un comando y alguien escribe ahí otra cosa. Fixed: `test_la_publicacion_que_se_pide_lleva_su_motivo_en_el_titulo` exige que no llegue a ningún trabajo.
5. El 1 de enero la numeración vuelve a 1, y un número menor que el último parecería ya visto. Fixed: `en enero la numeración empieza de nuevo y el aviso 1 no se pierde`.
6. Se cierra la incidencia porque el SENAMHI no respondió. Fixed: `la incidencia no se repite, suma los nuevos y se cierra cuando el sitio los tiene; si no se pudo mirar todo, sigue abierta`.
7. Un número menor que el último del sitio se perdió en el lector y nadie lo busca. Gap: se mira solo hacia adelante; lo cubre la validación diaria de los datos, que va aparte.
8. La lista de ríos llega vacía y se da por «no falta ninguno». Pasó: el 31 de diciembre a las 7:09 faltaban ocho, y a las 8:30 la vuelta dijo «ninguno» con el sitio aún sin publicar. De 36 lecturas entre las 14:45 y las 15:00, 11 llegaron vacías, hasta dos seguidas. Fixed: `la lista de ríos que llega vacía se vuelve a pedir antes de decir que no falta ninguno`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T840 | 2026-12-30 | Publicar por cada aviso nuevo, hasta 12 veces en 24 horas | De 3 a 4 publicaciones más al día, de unos 9 minutos, cada una con su revisión posterior de cerca de una hora | La revisión de una publicación en espera la reemplaza la siguiente, y las máquinas de GitHub no cuestan en un repositorio público | Si un día llega al tope, o si las PR esperan máquina por esto |
| T841 | 2026-12-30 | Solo los avisos del SENAMHI | Un sismo, un oleaje o un tsunami siguen esperando la publicación | Son otras fuentes, con otra forma de saber qué es nuevo; va en otra PR | Con esa PR |
| T842 | 2026-12-30 | Se mira lo que falta, no lo que sobra | Un aviso que el SENAMHI canceló o bajó sigue en el sitio hasta la publicación siguiente | Exagera, no calla. En ríos, la baja llega como un aviso nuevo y sí se publica | Si se ve un aviso retirado más de medio día |
| T843 | 2026-12-30 | La espera depende del reloj del tablero | Con n8n y Cloudflare detenidos, GitHub da una vuelta cada 4 a 8 horas y la espera vuelve a ser la de hoy | Los dos relojes ya tienen su aviso | Si `api/tablero/salud` pasa de 3 horas |
| T1913 | 2026-12-31 | Una lista de ríos vacía se pide hasta seis veces, cada 10 segundos, y después se cree | Si las seis llegan vacías por la falla, ese aviso espera la vuelta siguiente; fuera de la temporada de lluvias cada vuelta tarda 50 segundos más | Si las fallas fueran independientes, con 1 de cada 3 sería 1 de cada 700 vueltas; tratarla como caída dejaría avisos y una incidencia abiertos todo el invierno | Si se ven tres vacías seguidas |
