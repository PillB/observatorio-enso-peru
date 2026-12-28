# Las pantallas del tablero

Página `/tablero/`. Las tres primeras pantallas piden una cuenta; los datos públicos se abren sin ella, con el enlace «Ver los datos públicos» del ingreso. Son módulos sin compilación en `public/assets/js/tablero/`; el estado llega de `GET /api/tablero/estado` cada minuto y lo de ayer, de `GET /api/tablero/ayer` cada 30 minutos.

Para verlas todas, cómo se llega de una a otra y señalar dónde va algo nuevo: [el mapa interactivo](mapa/LEEME.md).

| Pantalla | Dirección | Qué responde |
|---|---|---|
| Cómo amaneció | `#/` | Qué dicen las instituciones, cómo está lo propio y qué no cuadra entre los dos |
| Lo que viene | `#/viene` | Lluvia por ciudad a 14 días, riesgo por departamento, señales y medidas. Dos líneas resumen los pronósticos propios: «Próximas 6 horas» (tormentas) y «Dengue, próx. 4 semanas» |
| Detalle | `#/detalle/<tema>` | Una subpestaña por tema: doce de afuera, seis de adentro y dos para decidir |
| Indicadores | `#/indicadores` | Todo lo que se lee, por clase: alertas, riesgos, desempeño y métricas. Cada fila abre su ventana y enlaza su página |
| Datos públicos | `#/publico/<id>` | Dos subpestañas sin cuenta: [Tormentas](../tormentas.md) (`tormentas`, la que se abre primero) y [Dengue por distrito](dengue.md#la-página) (`dengue`) |

Para agregar algo, en cualquiera de ellas: [dónde va y cómo](subpestanas.md).

En las dos primeras, cada persona pliega, ordena y quita secciones y temas, sin perder un aviso: [la vista de cada persona](preferencias.md).

## Reglas que no se ven en el código de una sola función

* **Orden de los lugares.** Primero los departamentos con sedes propias; después, los que tienen más provincias en el peor nivel. En orden alfabético, el departamento más afectado podía quedar escondido detrás de «y 3 más».
* **Solo lo reciente en «Afuera».** Un indicador cuya información tiene más de 7 días (21 en salud, cuyo boletín semanal se ve con hasta 19; 36 en los precios por ciudad, que salen una vez al mes) no
  llena la fila: pasa a «Agravantes», en «Lo que viene» (hasta tres) y al final del detalle del tema. No aplica a lo que tiene nivel, al ENFEN, a lo
  anotado a mano ni a un corte o una vía cerrada que siguen así. Una vía restringida hace más de 7 días sí pasa a agravante. La regla está en `reciente.js`.
* **Crisis, riesgo y agravantes.** «Afuera» separa lo que **ya ocurre** (cortes de agua imprevistos, vías cortadas, emergencia de
  suministro de combustible o gas, protestas, víctimas, un umbral rojo ya superado) de lo que **puede agravarse** (avisos, pronósticos,
  dengue, precios, medicinas). Por eso un aviso rojo del SENAMHI va en riesgo, el primero, y sigue en la cinta y en el titular. En cada
  parte, lo más grave primero y, a igual gravedad, lo más reciente. Se leen hasta nueve filas enteras: una menos con
  «No cuadra» abierta, otra si se quitó algo y dos si la ventana mide 680 px o menos de alto (`completas`). Lo menos grave, lo que no
  tiene novedad y lo que no tiene dato van en una línea, «Además», con su nivel. Las funciones son `grupoDe` y `delGrupo`.
* **Protestas.** Van en crisis solo las ligadas a la emergencia: su título nombra el agua, las lluvias, una vía o un bloqueo, el
  combustible, los alimentos, un saqueo o las medicinas (`ligada`). Las demás van en «Además», y todas siguen en el detalle. Lo pidió el
  equipo el 28 de diciembre de 2026.
* **Combustible y medicinas.** El contrato no tiene esas dimensiones: llegan como transporte y salud, y `temaDe` las separa por su
  familia, o por su texto si se registraron a mano: el de combustible tiene que decir que falta, porque una cisterna volcada es de transporte. Una emergencia de suministro de más de 30 días pasa a agravante.
* **Lo que solo cuenta la prensa** (un grifo sin gasolina) se registra a mano en la consola, con su fuente y su vencimiento, y
  llena la fila si es más reciente que lo automático; si no, la fila suma su lugar. En agua, transporte, combustible, social e
  impacto lo registrado ya ocurrió y va en crisis, con cualquier nivel o sin él. En salud, medicinas y alimentos va en riesgo, salvo que sea rojo.
* **Orden del detalle.** De lo más reciente a lo más antiguo, por día; dentro de un día, el nivel más alto. En transporte, las cerradas van antes que las restringidas. Un total del país que falta se ve de entrada.
* **Lugares en calma.** En el detalle de cada tema, los lugares en cero o sin aviso van plegados en una línea que dice cuántos son («18
  lugares sin cortes ni alertas»). No se pliega lo que falta, un total del país, lo escrito a mano ni un cambio de 0 % (`enCalma`).
* **Rojo propio.** Van en rojo por acuerdo del equipo, no por un nivel oficial: un corte de agua de más de 8 horas seguidas, toda vía
  nacional interrumpida y toda emergencia de suministro de los últimos 30 días. El detalle lo dice.
* **Color de un corte de agua.** Más de 8 horas seguidas, rojo. De 6 a 8, naranja en un distrito de 1500 habitantes por km² o más y
  amarillo en otro. De 4 a menos de 6, amarillo solo en uno denso. Menos, verde. Si falta la densidad y no pasa de 8,
  se dicen las horas, sin color; en el mapa, gris. Si todos los de la fila están en verde o sin color, la fila no lleva nivel y sigue en crisis. Uno imprevisto del que no se conocen las horas va en rojo hasta conocerlas. La cinta cuenta solo los
  que están en rojo. El color propio
  no cambia el titular ni la comparación de «No cuadra»: el indicador sigue con `nivel: null`, y si
  el tema tenía además un nivel oficial menor, o uno que dejó de llegar, la fila lo nombra y el titular lo usa.
* **Vías: tres colores.** Rojo, sin paso (el reporte dice «interrumpido»). Con «restringido», naranja si el reporte dice que se pasa por
  un carril, por horas o de manera limitada, o si el daño es de un puente; amarillo, las demás. Solo el rojo es crisis y entra en la
  cinta. Los colores son del equipo (`COLOR` en `reciente.js`); la SUTRAN usa rojo y naranja, sin amarillo.
* **Lugar.** Un distrito o una provincia siempre va con su departamento: «Ocoña (Arequipa)». Cada vía dice además su kilómetro.
* **La cinta.** Corre arriba de las pantallas solo con lo rojo y vigente: niveles oficiales, cortes de agua en rojo, vías cortadas y emergencias de suministro. Cada rojo lleva escrito de dónde sale
  y quién lo emite: «Oficial», «Modelo», «Registro manual» o «Criterio operativo del tablero» (cortes, vías y suministro). Si un tema tiene rojos de varios orígenes, van por separado. Cada alerta abre
  su detalle. Se detiene con su botón, al pasar el puntero o al enfocarla; con «reducir movimiento» no corre, tampoco si se activa con la página abierta, y sin sesión no se muestra.
  Si dejó de llegar un rojo o una fuente que puede darlo, dice al costado «Puede faltar algún rojo» y de qué tema, aunque lleve otros.
* **Zonas en «Lo que viene».** Con la cinta caben cinco en la tabla de lluvia (antes seis) y tres en la de riesgo; con agravantes, cuatro y dos, salvo con «Riesgo» y «Medidas» plegadas; en una ventana baja, «No cuadra» muestra tres casos y no cuatro; las demás siguen en «Ver las N zonas».
* **Ayer.** Se calcula con las mismas funciones que hoy, sobre el documento de hace 24 horas. Si a ayer le faltaban reportes, se dice; si no hay registros, «Sin dato de ayer». Un documento de ayer que no llega no muestra nada y no frena la pantalla.
* **Lo que subió desde ayer.** Cada fila compara el nivel de sus lugares con el del corte de las 07:00 de ayer: «▲ ayer: sin aviso», o «▲ nuevo en Tumbes» si subieron solo algunos. Si subieron todos, el titular empieza con «Nuevo:». Donde no se sabe cómo estaban, no se dice nada. El ENFEN queda fuera: su estado llega sin el anterior.
* **«Ayer» es ayer.** «Desde ayer» solo acompaña a un dato de hoy; junto a uno más viejo se dice «el día anterior». Una misma lectura repetida no es un cambio.
* **Un boletín por semana o por mes** (salud y conflictos) lleva «corte» sobre su fecha: es hasta dónde llega la edición, no cuándo pasó ni cuándo se publicó. La fila del dengue dice de qué días son sus casos.
* **Una comparación** se lee con su sentido: «38 % más que los cuatro miércoles anteriores», no «38 %».
* **Señales.** De los embalses va el más vacío, con su porcentaje. El de un modelo no se dice: se leería como una probabilidad. Cada una dice quién la da y de cuándo es.
* **Agencias que no atienden.** Su frase lleva departamento, causa, cuándo reabre, quién la reemplaza y sus cajeros caídos. Una reapertura que ya pasó con la agencia cerrada se reclama («debió reabrir el lun 4»). Las sedes salen con su nombre, nunca con su código.
* **Medidas.** Primero las que esperan una decisión (vencidas y propuestas), de la que vence antes a la que vence después. El título dice cuántas propuestas quedan por decidir y las abre todas.
* **Fuentes al día.** Solo cuenta las que lee el robot; las de clase `manual` no, porque nadie espera que respondan solas. Se toca para ver cuáles faltan, su último dato, su plazo y qué tema afectan; lo mismo con «Datos internos vencidos».
* **Peligros.** La lista y su orden salen de `configuracion.peligros`. Cada uno se une a lo que lo observa hoy, al modelo que lo prevé y a la causa con que se anota en el entorno de una sede. El que no tiene fuente lo dice (los aniegos).
* **Para mirar.** Enlaces a radares, mapas y reportes que el robot no puede leer (imágenes, o páginas que no responden fuera del Perú). Un pronóstico comercial se rotula como segunda opinión.
* **Lo que deja de llegar no mejora nada.** Si una fuente que da nivel se atrasa y en su tema no queda otro nivel vigente, su fila dice en qué nivel estaba y dónde, con la hora de ese nivel. Si queda otro, la fila muestra ese, o «Incompleto» si era «Sin peligro», y nombra el aviso que falta o la estación que estaba en naranja o rojo; el último nivel queda en el detalle. El titular pone primero lo que calló si estaba peor que su fila e igual o peor que lo peor confirmado. A los tres días sale del titular y queda en su fila, salvo que otro haya callado después: se dice el más reciente. Si se nombran varios lugares, la hora es la del más viejo. No cuentan como callados un aviso que llegó a su término ni un hecho registrado a mano que venció: si no queda nada vigente, su fila dice que vencieron. Una sede con un aviso sin leer dice «Incompleto» en vez de «Sin peligro»; con un nivel confirmado conserva su color y nombra lo que falta.
* **Todo vencido.** Un bloque interno sin ningún reporte vigente dice «Sin dato» y, debajo, lo último que se supo con su hora; no se compara con ayer. Con una parte vencida, las islas son «al menos».
* **La cifra de un nivel** es del mismo lugar. Un total del país solo acompaña si se sabe qué cuenta, y dice «en todo el Perú». Un hecho registrado a mano muestra lo que se escribió y su propia cifra, nunca la de otro indicador.
* **Un servidor que se cuelga es una falla más.** Todo pedido tiene 20 segundos (`espera.js`). Pasado ese plazo se dice «El servidor no responde», lo último válido queda con su hora y se vuelve a pedir al minuto. Si a los 2 segundos no se sabe si hay sesión, sale el ingreso.
* **La edad corre sola.** Cada minuto se redibuja, haya o no sesión o respuesta, y también al imprimir: «07:00» pasa a «ayer 07:00» y un nivel vencido, a «Atrasado». Desde una hora sin nada nuevo, el aviso dice cuánto hace.
* **Redibujar no molesta.** `redibujo.js` compara y cambia solo los elementos que difieren: lo desplegado, el desplazamiento, el foco y el texto seleccionado se conservan.
* **Salir.** Lo interno se oculta en el acto y después se pide el cierre. Si el servidor no lo confirma, se dice, queda la marca `salida-pendiente-tablero` (la misma de la consola de carga) y se insiste cada minuto: en un televisor nadie aprieta «otra vez». Con la marca puesta, al recargar se cierra la sesión antes de preguntar por ella.
* **En el teléfono** cada casilla de la tabla de lluvia lleva su día, cuatro por renglón: arriba, hoy a día 3; abajo, días 4 a 7. «No cuadra» va antes que «Afuera», también para el teclado y el lector de pantalla. En «Detalle», los temas van en tres renglones que se desplazan a los lados y, al elegir uno, la página baja hasta su título.
* **Agencias en zona naranja o roja.** Cuenta agencias activas, no almacenes ni oficinas, con el nivel más fino que haya para su distrito.
* **Si algo falla.** Queda lo último que llegó, con su hora, y un aviso arriba. Al vencer la sesión se oculta lo interno, aunque no haya red. También avisa si lo externo tiene más de 3 horas o la proyección, más de 36.
* **Modo sala.** Para un televisor: cambia entre las dos pantallas cada 30 segundos, se puede pausar y avisa 15 minutos antes de que venza la sesión.

## Indicadores

Junta lo que ya dicen las otras pantallas y los documentos públicos del sitio (`lecturas.js`); no calcula ningún nivel.

* **Clase.** *Alerta*: un aviso o estado de una institución. *Riesgo (KRI)*: un conteo, un modelo o un criterio propio que puede empeorar. *Desempeño (KPI)*: lo propio y qué tan al día llegan los datos. *Métrica*: cada medida, sin juzgarla.
* **Piura y Lima** van arriba, a todo el ancho, porque son las ciudades con radar (`ciudades.js`). Cada una tiene una línea para la proyección con satélite y otra para la del radar. La del radar dice «Todavía no hay predicción con radar» hasta que exista: el número del satélite no se muestra ahí.
* **Lo nuevo aparece solo.** Un indicador de un lector nuevo sale en «Métricas», bajo su tema, sin tocar el código. Un documento nuevo del sitio pide una línea en `LECTURAS` y su función en `indicadores-sitio.js`.
* **Lo que falta queda en su lugar**, como «Sin dato»; lo viejo, como «Atrasado».
* **El aviso oficial más alto** va en la cabecera de todas las pantallas, también en la sala, si es naranja o rojo y ninguna fila de «Cómo amaneció» lo dice con ese nivel. Ocupa el lugar de «Corte de afuera», que está también en «Fuentes al día». A igual nivel va primero el peligro que deja menos tiempo, y el tsunami antes que todos. Si los avisos no se pudieron leer o tienen más de 12 horas, dice «sin dato»: nunca que no hay.

## Modo sala

Para un televisor que nadie toca. A 1920 × 1080 ninguna letra baja de 24 px (la más chica normal es de 15), y para que entre van menos líneas: cinco temas de «Afuera», primero los de más nivel, y uno que dice qué quedó fuera, también lo que no tiene dato o dejó de actualizarse («Otros 7 temas: 1 en rojo, 6 sin dato»). Un estado oficial sin color, como el del ENFEN, se nombra ahí con su texto y, si es viejo, se dice («ENFEN: Alerta de El Niño Costero, sin actualizar»). Además van dos casos de «No cuadra»; tres ciudades, dos zonas y dos medidas en «Lo que viene». Cuántas son está en `ENTRAN`, en `sala.js`; «Ver las 24 zonas» dice de cuántas. Se guarda lo secundario: notas, señales y las líneas de otros equipos.

Los controles se esconden a los 4 segundos y vuelven al mover el mouse o tocar una tecla. Se sale con «Salir de sala» o con Escape. La hoja impresa desde la sala lleva todos los temas. Los agravantes no salen en «Afuera» de la sala: van en «Lo que viene», a donde pasa sola.

Como nadie lo toca, vuelve solo. Si se recarga o se corta la luz, abre otra vez en la sala, pero sin pantalla completa: el navegador la da solo cuando alguien toca algo. Una pausa se dice en la cabecera con su hora. Una pausa o una ventana abierta se sueltan a los 15 minutos sin mouse ni teclado.

## Datos de ejemplo

Cada documento dice si es inventado (`demo`). Si lo son todos, el rótulo es «Datos de ejemplo»; si no, nombra la parte: «Adentro: datos de ejemplo». Va en la cabecera, en cada panel, ventana y subpestaña que use esa parte, en la sala y en papel; lo que viene solo de instituciones no lo lleva. Mientras lo de afuera sea de verdad, nada inventado entra en «Afuera», ordena avisos o zonas ni cuenta en el titular: los hechos escritos a mano en demostración no se ven.

## En papel

«Imprimir» saca dos hojas A4 apaisadas, una por pantalla, sin importar cuál se mire; desde «Detalle» o «Indicadores» sale solo esa página. Van todos los temas en su orden de siempre, aunque la persona haya acomodado su pantalla. Cada hoja lleva su frase, la fecha completa, el corte y las fuentes al día, los avisos de falla y «DATOS DE EJEMPLO» si corresponde: un papel de ayer sin fecha pasaría por el de hoy. Siempre va el tema claro. En blanco y negro el nivel se lee por su palabra.

## Accesibilidad

`test_tablero_pantallas.py` pasa axe (WCAG 2.2 A y AA) por las dos pantallas, siete subpestañas y la ventana de detalle, en claro y oscuro, a 1366 y 390 px. `test_tablero_personal.py` hace lo mismo con la ventana «Personalizar» y las secciones plegadas. Falta probarlo con un lector de pantalla real.

En la CI, las dos pantallas llenas, el detalle y la salida corren también en Firefox y en Safari (WebKit), con la sesión ya abierta.

La proyección se explica en [prospectiva.md](prospectiva.md).
