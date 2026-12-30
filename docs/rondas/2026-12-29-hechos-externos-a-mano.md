# 2026-12-29 · Hechos externos a mano, con su detalle y con acceso aparte

Pedido: que la carga de datos admita, además de lo interno, conteos o hechos para los indicadores externos, con la información que necesita
el detalle de cada tema, y que solo escriba ahí quien tenga ese permiso. El rol `externo` lo trae la rama de cuentas y permisos; esta se
apoya en ella.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas anteriores que tocan: dobles conteos en los daños del COEN, listas cortadas sin decirlo, avisos sin fin. Ya había un tipo «hecho externo» con fuente y vencimiento | `test_tablero_hechos.py` |
| R1 | Meta: lo anotado se ve en el detalle de su tema, distinto de lo oficial, sin sumarse a él y sin abrir nada interno. Puertas: seguridad, datos y uso | `tablero_hechos.test.mjs` |
| R2 | Reproducido antes de cambiar nada: un hecho se guardaba y ninguna pantalla lo mostraba. Causa de fondo: viajaba dentro de lo interno, que en modo `demo` se esconde junto a datos oficiales de verdad | `test_un_hecho_va_de_la_consola_al_detalle_del_tema_enlazado_a_lo_oficial` |
| R3 | Rutas, abajo. Leído: [CAP 1.2](https://docs.oasis-open.org/emergency/cap/v1.2/CAP-v1.2.html) (actualizar y anular con motivo, certeza y vencimiento por separado), la [vigilancia de eventos de la OMS](https://ojs.wpro.who.int/ojs/index.php/wpsar/article/view/625/983) (primero verificar, después evaluar), el [EDAN Perú](https://faolex.fao.org/docs/pdf/per182784anx.pdf) (damnificado y afectado según cómo quedó la vivienda) y la [guía de autorización de OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) (negar por omisión, comprobar en el servidor) | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | Más campos en `registro_externo`; los hechos viajan en su propia pieza, `estado.hechos`; el detalle abre con «Anotado por el equipo»; el lugar se busca por nombre; antes de guardar se avisa de posibles repetidos | `tablero_hechos.test.mjs` y `tablero-anotados.test.mjs` |
| R6 | Ensayo con el documento oficial de hoy, fuera del repositorio: 2750 indicadores. Encontró cuatro fallas que los ejemplos no tenían: lo oficial también trae la clase «manual», dos nombres de lugar repetidos, una cifra anotada que ocupaba el sitio de la oficial y parecidos de más en las víctimas. Comparar cuesta 1,6 ms por hecho | `tablero-anotados.test.mjs` |
| R7 | Deriva simulada: lo oficial sin llegar, lento, con otra forma, con un `id` que ya no existe; registros y pestañas viejas; la lista del INEI caída. Cada caso dice qué pasó y el hecho no se pierde. 29 cambios a propósito en el código: 28 hacían fallar una prueba; el otro enseñó una condición que sobraba, y se quitó | `test_si_lo_oficial_no_responde_se_dice_y_el_hecho_se_guarda_igual` |
| R4 a R7, otra vez | Revisión del otro equipo en el PR 234, con cinco cambios antes de unir. Tres eran la misma falla: se quitaba lo reservado en vez de nombrar lo permitido. Una página vieja borraba los campos nuevos; salía cualquier campo agregado; nota y autor llegaban por listas, historial y CSV, y al buscar esa falla apareció también en el choque entre dos personas; lo que «vio el equipo» iba a todos; y sin `demo` se guardaba como real. 19 cambios a propósito más: todos hicieron fallar una prueba | `tablero_hechos.test.mjs` |
| R4 a R7, tercera vez | Segunda revisión: el rechazo le decía a quien no ve lo interno si un código existe. Para esa cuenta decide solo la forma. También se leen iguales «Nº», los guiones no separables y los caracteres invisibles, y el fin de la oración corta: «Cerró la agencia. 120 viviendas» entra | `tablero_hechos.test.mjs` |
| R7, otra vez | Tercera revisión: aprobado. Con lo interno en demostración, lo que «vio el equipo» no se guarda de verdad. Se ensayó volver a la versión anterior con un hecho en cada tema nuevo: nada falla ni se borra; lo que se pierde de vista está en `docs/tablero/interno.md` | `tablero_hechos.test.mjs` y `test_tablero_hechos.py`; volver atrás, sin prueba fija: se comparó a mano con `cb0f9b89` |
| R6, otra vez | La corrida completa de GitHub encontró 3 fallas con una sola causa: el rótulo «Datos de ejemplo» contaba los hechos como una parte más y pasó a nombrar las tres de siempre; en el teléfono, ese texto largo tapaba un botón. En local se habían corrido solo las pruebas de los archivos tocados. Arreglado en el código, sin tocar las pruebas | `test_si_todo_es_de_ejemplo_se_dice_sin_nombrar_partes` y `test_los_disenos_y_el_armador_cumplen_wcag_segun_axe` |
| R8 | Guías, contrato y lección en `AGENT.md`. El otro equipo repite la revisión de los cinco puntos | Sin prueba: es la entrega |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Un tipo de registro nuevo | Dos formularios para lo mismo, y los hechos ya anotados quedarían en el viejo |
| Un CSV en GitHub | El repositorio es público y no hay permiso por persona, ni historial con autor, ni aviso de repetidos |
| Seguir dentro de lo interno | Es la causa de la falla. Y quien no puede ver lo interno tampoco vería los hechos |
| Meterlos en el documento oficial | Ya no se sabría qué dijo una institución y qué anotó una persona; la ingesta lo rechaza a propósito |
| Esperar a que todo el tablero pase a datos reales | Sin fecha: depende de una aprobación que no es sobre datos públicos |
| Comparar en el servidor | Abrir 1,1 MB en cada guardado no cabe en los 10 ms de cálculo del plan gratuito |
| **Más campos en el mismo tipo, en una pieza aparte, con su propio interruptor apagado** | Elegida |

Que los hechos viajen aparte:

1. Se podría colar algo interno en esa pieza. Fixed: la consulta solo pide `registro_externo` y quita autor, revisión y nota (`tablero_hechos.test.mjs`).
2. Alguien con solo ese permiso podría leer lo interno por otra puerta. Fixed: se probó con estado, listas, historial, CSV y mensajes de error (`tablero_hechos.test.mjs`).
3. Un ejemplo podría aparecer como verdadero. Fixed: `demo` es parte de la clave, y solo viaja `demo = 0`.
4. Un tope escondería hechos. Fixed: van 300 y se dice cuántos faltan. Trade-off T577.
5. Abrir datos reales afloja una regla sin permiso. Fixed: el interruptor nace apagado y solo lo cambia quien administra Cloudflare. Trade-off T570.

Que una persona anote cifras junto a las oficiales:

1. Se contarían dos veces. Fixed: no se suman nunca. Trade-off T571.
2. Un rumor encendería un tema en rojo. Fixed: sin confirmar no lleva color, y el color solo lo pone una institución.
3. El mismo hecho dos veces. Fixed: avisa antes de guardar. Trade-off T572.
4. Un hecho viejo quedaría para siempre. Fixed: `vigenteHasta` es obligatorio, y lo vencido sale a los dos días.
5. Datos de personas en un texto libre. Gap: se rechaza lo que parece un DNI o un celular; un nombre no se detecta, y el formulario pide no ponerlo.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T570 | `TABLERO_HECHOS` nace apagado | Nada de lo que se anote de verdad se ve en producción hasta que alguien ponga `real` en Cloudflare |
| T571 | Lo anotado nunca se suma a lo oficial | Un total del tablero puede quedar por debajo de lo que el equipo ya sabe; las dos cifras se ven, cada una con su fuente |
| T572 | El aviso de repetidos solo sugiere | Puede avisar de más o no ver uno con más de 3 días de diferencia. Esos 3 días son provisionales |
| T573 | La comparación se hace en el navegador | Quien anota baja el documento oficial, 1,1 MB sin comprimir. Si no llega, se guarda sin comparar, y se dice |
| T574 | El formulario tiene siete campos más | Cuatro son opcionales, dos vienen con un valor propuesto y uno, la clase de fuente, hay que elegirlo; los daños se abren aparte |
| T575 | `detalle` se ve en las pantallas y `nota` no | Hay que saber cuál es cuál: lo dice la ayuda de cada campo |
| T576 | Los registros de antes sin nivel se leen «por confirmar» | Alguno estaba confirmado y habrá que editarlo |
| T577 | Viajan los 300 hechos más nuevos | Con más, los otros solo se ven en la consola |
| T578 | La referencia es el `id` del dato oficial | Si la fuente lo cambia, el enlace se pierde: el hecho se sigue viendo |
| T579 | Solo enlaces, sin subir archivos | Si la página de la fuente se borra, el respaldo se pierde con ella |
| T594 | La nota ajena no se ve y se reemplaza al editar | La de antes queda en el historial, para quien ve lo interno. La consola lo dice en el formulario |
| T595 | Un código suelto pasa: de solo letras o cifras, siempre; con letras y cifras, si lo escribe quien no ve lo interno | «La 120 cerró» no se distingue de «120 viviendas», y consultar el catálogo para esa cuenta le diría qué códigos existen. Tampoco se ve uno con cifras que sigue a otro de solo letras: «agencias PIURA y 0500» |
| T596 | Después de «agencia», «sede», «cajero», «almacén» u «oficina» se rechaza cualquier palabra con cifras, sea o no un código | «La agencia 24 horas» hay que escribirlo de otra manera; el mensaje dice qué quitar |
| T597 | Lo que vio el equipo no llega a quien solo ve lo externo | Esa persona tampoco sabe que hay hechos que no ve; quien solo anota puede repetir uno |
