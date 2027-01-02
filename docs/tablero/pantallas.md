# Las pantallas del tablero

Página `/tablero/`. Las tres primeras pantallas piden una cuenta; los datos públicos se abren sin ella, con el enlace «Ver los datos públicos» del ingreso. Son módulos sin compilación en `public/assets/js/tablero/`; el estado llega de `GET /api/tablero/estado` cada minuto y lo de ayer, de `GET /api/tablero/ayer` cada 30 minutos.

Para verlas todas, cómo se llega de una a otra y señalar dónde va algo nuevo: [el mapa interactivo](mapa/LEEME.md).

| Pantalla | Dirección | Qué responde |
|---|---|---|
| Cómo amaneció | `#/amanecio` | Cinco temas con sus números grandes, un mapa que muestra dónde coinciden, y cómo está lo propio |
| Lo que viene | `#/viene` | Los mismos cinco temas con lo que puede pasar, un mapa por pronóstico y día, señales y medidas |
| Detalle | `#/detalle/<tema>` | Una subpestaña por fila: trece de afuera, seis de adentro y tres para decidir |
| Indicadores | `#/indicadores` | Todo lo que se lee, por clase: alertas, riesgos, desempeño y métricas. Cada fila abre su ventana y enlaza su página |
| Datos públicos | `#/publico/<id>` | Subpestañas sin cuenta: tormentas, dengue, agua, vías, combustible, medicinas, precios y protestas. Ver [subpestañas](subpestanas.md) |

Para agregar algo, en cualquiera de ellas: [dónde va y cómo](subpestanas.md).

En las dos primeras, cada persona pliega, ordena y quita secciones y temas, sin perder un aviso: [la vista de cada persona](preferencias.md).

## Los cinco temas

Desde el 28 de diciembre de 2026 «Afuera» se llama **«Frente externo»** y «Adentro», **«Frente interno»**, a pedido del propietario. Los ids del código (`afuera`, `adentro`) no cambiaron: están guardados en la vista de cada persona.

Pedido del propietario del 28 de diciembre de 2026: «Frente externo» se lee de un vistazo, en este orden, y cada dato va en un solo tema.

| Tema | Filas | Sus números | Capas del mapa |
|---|---|---|---|
| Enfermedades | Dengue y leptospirosis, y las demás enfermedades | Casos de la última semana cerrada de dengue, leptospirosis, neumonía de toda la población y diarreas, con sus fallecidos del año. Al abrir: respiratorias en menores de 5 | Dengue frente a su peor semana, casos y fallecidos |
| Inundación pluvial | Lluvia, Ríos y embalses | Estaciones de río en naranja o rojo; provincias con aviso de lluvia | Gente en aviso, Lluvia, Ríos |
| Movimiento en masa (huaicos) | Quebradas, Lagunas glaciares | Tramos de vía dañados por huaico; distritos con aviso | Gente en aviso, Posible huaico, Lagunas glaciares |
| Servicios esenciales | Agua, Electricidad, Transporte, Energía (emergencias de suministro), Alimentos, Problemas sociales | Cortes de agua en curso; cortes de luz en 24 horas; vías nacionales cerradas | Conexiones sin agua, Agua, Electricidad, Vías, Combustible |
| Sistema sanitario | Camas, Medicinas, Impacto humano | Camas libres, libres solo para dengue y ocupadas por dengue; notas por falta de medicinas | Camas ocupadas, Medicinas |

* **Lo que no es de ninguno** (hoy, el estado del ENFEN) va al pie, y ahí cae también una fila que esta página todavía no conoce.
* **Cada número dice si ya ocurre, si es un pronóstico o si es de un modelo**, y su fecha. Al pasar el puntero, enfocarlo o tocarlo se explica qué
  quiere decir cada nivel, con las palabras de quien lo emite (`niveles.js`). Donde la institución no da una probabilidad, se dice que
  no la da: no se pone un porcentaje propio.
* **Un rojo o un naranja nunca queda solo en el detalle.** Si ninguno de los dos números lo explica, o si ese número hoy falta, la
  tarjeta lo nombra debajo (`otrosAltos`). Una laguna glaciar se nombra desde amarillo, a pedido del equipo; las verdes van plegadas en su detalle, con su estado.
* **Subió, bajó o sigue igual.** Al lado del número, ▲, ▼ o – si no cambió. La flecha dice hacia dónde fue y el color, qué tan grande es lo
  que empeora: verde si mejora; gris si no cambia o empeora poco, ámbar si empeora moderadamente y rojo si empeora mucho, según los [umbrales propuestos](umbrales/README.md) (`gradoDe`). Sin una lectura anterior comparable no hay marca (`giro`).
* **Los cortes de luz van en grande, como los de agua**, a pedido del equipo (30 de diciembre de 2026). Con tres cifras queda media fila vacía: ahí van Alimentos y Papa (`tb-al-lado`), y así la tarjeta casi no crece. En una
  ventana de hasta 680 px de alto también va ahí Energía, y todo queda en su versión corta. «En total, 2 aún sin retorno» no dice «sin luz»: una de cada cuatro fallas nunca recibe su hora de retorno, y otras ya la anuncian y todavía no llega. Un dato atrasado de Alimentos o Papa lo dice en cualquier tamaño, con su fecha. Con 0 dice «registrados», porque
  las empresas registran tarde; con una copia, «es una copia»; si solo se atrasó, su motivo. En un periodo se dicen «registros»: una sola falla deja muchos. No tiene semáforo: el equipo no ha acordado un corte.
* **Lo que nadie publica no lleva renglón.** El propietario pidió quitar los avisos de electricidad y de fallecidos por lluvias: cuando haya cifra, entra como un número más. La de electricidad ya llega de OSINERGMIN; si un día no responde, se dice. No cuenta en «Dónde coinciden».
* **Al tocar un tema** se abren sus números con su explicación, sus filas y dónde pasa: departamento y, al abrirlo, provincias. Al tocar una
  fila, sus lugares, su hora y su fuente.

## El mapa

* **Dónde coinciden más temas** es la capa inicial. Cada tema pone de 0 a 3 según su intensidad en el lugar, y se suman: con los cinco,
  de 0 a 15. Un tema cuenta una sola vez, con su peor capa. Es un criterio del Tablero, no un nivel oficial, y «Cómo se cuenta» lo explica.
* **Con un solo tema elegido** el mapa y la leyenda pasan a los tramos de ese tema, con su unidad.
* **El orden de «Lo más crítico»**: más intensidad; si empatan, más temas; luego, más en rojo. La tabla «Ver todos por tema» sigue el mismo.
* **Lo que falta se ve**: un departamento del que no llegó nada va rayado, y un tema que no llegó en ninguna parte se dice una vez. «Ninguno»
  sale solo donde sí se leyó.
* **Una capa por tema o por parte de un tema.** Las que llevan aviso oficial usan su color; las demás, una parte o una tasa en
  tramos fijos, porque con totales Lima siempre saldría peor solo por tener más gente, y con tramos fijos hoy se compara con ayer.
* **Zoom en cuatro pasos**: país, departamento, distrito y ciudad. Se toca el mapa o se elige en las listas; «Alejar» vuelve un paso. De cerca salen los ríos, la capital, las manzanas
  en riesgo del CENEPRED y, en la ciudad, hospitales, comisarías, bomberos, mercados y terminales de OpenStreetMap. No hay calles. Un dato que su fuente da por departamento no cambia al acercarse, y se dice.
* **Cada ventana lleva su mapa**, y su lista deja solo las filas del lugar que se mira, con cuántas son. Lo que solo se sabe del país va sin colores y dice por qué. Es el mismo mapa en «Detalle», «Lo que viene»,
  «Datos públicos», Dengue y Tormentas: una pantalla nueva lo pide con `conMapa` (`zoom-ventana.js`) o `zoom` (`zoom.js`). Inventario y hasta dónde llega cada dato: [ronda del 2 de enero de 2027](../rondas/2027-01-02-mapas-hasta-la-ciudad.md).
* **Si algo falla**: sin los límites del mapa quedan la lista y la tabla, con el motivo; sin los distritos, se pinta por departamento y
  se dice; al volver la conexión se dibuja sin recargar.

**«No cuadra» ya no es una sección.** Es el doble control entre lo de afuera y lo de adentro: «Por verificar N», al pie, abre todos los
casos con lo que hay que hacer. Sigue en «Detalle», y el titular no lo mezcla con lo que pasa afuera.

## Reglas que no se ven en el código de una sola función

* **Orden de los lugares.** Primero los departamentos con sedes propias; después, los que tienen más provincias en el peor nivel. En orden alfabético, el departamento más afectado podía quedar escondido detrás de «y 3 más».
* **Solo lo reciente en «Frente externo».** Un indicador cuya información tiene más de 7 días (21 en salud, cuyo boletín semanal se ve con hasta 19; 36 en los precios por ciudad, que salen una vez al mes) no
  llena la fila: pasa a «Agravantes», en «Lo que viene» (hasta tres) y al final del detalle del tema. No aplica a lo que tiene nivel, al ENFEN, a lo
  anotado a mano ni a un corte o una vía cerrada que siguen así. Una vía restringida hace más de 7 días sí pasa a agravante. La regla está en `reciente.js`.
* **Crisis, riesgo y agravantes.** La ventana de cada tema separa lo que **ya ocurre** (cortes de agua imprevistos, cortes de luz aún sin retorno, vías cortadas,
  emergencia de suministro de combustible o gas, protestas, víctimas, un umbral rojo ya superado) de lo que **puede agravarse** (avisos,
  pronósticos, dengue, precios, medicinas). En cada parte, lo más grave primero y, a igual gravedad, lo más reciente. Las funciones son
  `grupoDe` y `delGrupo`.
* **El titular.** Abre con lo que ya pasó si es grande: 10 fallecidos o más por un peligro, o vías nacionales cerradas en 3 lugares o más de un
  departamento (cuenta lugares: los registros del MTC se superponen), con la institución y la hora al lado. Si no, dice dónde está el aviso más alto. Los cortes están en `hechos.js`.
* **Protestas.** Van en crisis solo las ligadas a la emergencia: su título nombra el agua, las lluvias, una vía o un bloqueo, el
  combustible, los alimentos, un saqueo o las medicinas (`ligada`). Las demás siguen en el detalle. Lo pidió el equipo el 28 de
  diciembre de 2026.
* **Combustible, electricidad y medicinas.** El contrato no tiene esas dimensiones: llegan como transporte, transporte y salud, y `temaDe` las separa por su
  familia, o por su texto si se registraron a mano: el de combustible tiene que decir que falta, porque una cisterna volcada es de transporte. Una emergencia de suministro de más de 30 días pasa a agravante.
* **Lo que solo cuenta la prensa** (un grifo sin gasolina) se registra a mano en la consola, con su fuente y su vencimiento, y
  llena la fila si es más reciente que lo automático; si no, la fila suma su lugar. En agua, electricidad, transporte, combustible, social e
  impacto lo registrado ya ocurrió y va en crisis, con cualquier nivel o sin él. En salud, medicinas y alimentos va en riesgo, salvo que sea rojo.
* **Orden del detalle.** De lo más reciente a lo más antiguo, por día; dentro de un día, el nivel más alto. En transporte, las cerradas van antes que las restringidas. Un total del país que falta se ve de entrada.
* **Lugares en calma.** En el detalle de cada tema, los lugares en cero o sin aviso van plegados en una línea que dice cuántos son («18
  lugares sin cortes ni alertas»). No se pliega lo que falta, un total del país, lo escrito a mano ni un cambio de 0 % (`enCalma`).
* **Rojo propio.** Van en rojo por acuerdo del equipo, no por un nivel oficial: un corte de agua de más de 8 horas seguidas, toda vía
  nacional interrumpida, toda emergencia de suministro de los últimos 30 días y un corte de luz imprevisto, aún
  sin retorno, si afecta a 50 000 usuarios o más, o si pasa de 8 horas y su retorno previsto no ha llegado. El detalle lo dice.
* **Color de un corte de agua.** Más de 8 horas seguidas, rojo. De 6 a 8, naranja en un distrito de 1500 habitantes por km² o más y
  amarillo en otro. De 4 a menos de 6, amarillo solo en uno denso. Menos, verde. Si falta la densidad y no pasa de 8,
  se dicen las horas, sin color; en el mapa, gris. Si todos los de la fila están en verde o sin color, la fila no lleva nivel y sigue en crisis. Uno imprevisto del que no se conocen las horas va en rojo hasta conocerlas. La cinta cuenta solo los
  que están en rojo. El color propio
  no cambia el titular ni la comparación de «No cuadra»: el indicador sigue con `nivel: null`, y si
  el tema tenía además un nivel oficial menor, o uno que dejó de llegar, la fila lo nombra y el titular lo usa.
* **Vías: tres colores.** Rojo, sin paso (el reporte dice «interrumpido»). Con «restringido», naranja si el reporte dice que se pasa por
  un carril, por horas o de manera limitada, o si el daño es de un puente; amarillo, las demás. Solo el rojo es crisis y entra en la
  cinta. Los colores son del equipo (`COLOR` en `reciente.js`); la SUTRAN usa rojo y naranja, sin amarillo.
* **Vías: dos cifras que cuadran.** Al lado del mapa de vías van el tránsito interrumpido y el tránsito restringido, las dos palabras del MTC; debajo, cada vía cerrada,
  sin tocar nada, y la cuenta por departamento o por provincia, que termina en su total. Todas las cuentas salen de los conteos del reporte y no de la lista
  (`capa-vias.js`). Si algo no suma se dice: «Provincia sin precisar» o «El reporte cuenta 15 y la lista trae 14».
* **Vías: cada cierre en su lugar.** Con «Íconos», los mapas de «Cómo amaneció» y de «Alimentos» ponen un triángulo en el punto que da el MTC o, si no lo da, en el centro del distrito, y su
  título dice la vía, el kilómetro y qué la cerró. Tocarlo abre el departamento. La ficha de «Alimentos» nombra además lo cerrado entre Lima y ese departamento, y por dónde ir (`senales.js`, `alimentos-vias.js`).
* **Vías: sin reporte nuevo.** Los feriados el MTC no publica. Sus vías cerradas siguen hasta cinco días, con la fecha del reporte. Donde no traía ninguna va «s/d», no «sin alerta».
* **Lugar.** Un distrito o una provincia siempre va con su departamento: «Ocoña (Arequipa)». Cada vía dice además su kilómetro.
* **La cinta.** Corre arriba de las pantallas solo con lo rojo y vigente: niveles oficiales, cortes de agua en rojo, vías cortadas y emergencias de suministro. Cada rojo lleva escrito de dónde sale
  y quién lo emite: «Oficial», «Modelo», «Registro manual» o «Criterio operativo del tablero» (cortes, vías y suministro). Si un tema tiene rojos de varios orígenes, van por separado. Cada alerta abre
  su detalle. Se detiene con su botón, al pasar el puntero o al enfocarla; con «reducir movimiento» no corre, tampoco si se activa con la página abierta, y sin sesión no se muestra.
  Si dejó de llegar un rojo o una fuente que puede darlo, dice al costado «Puede faltar algún rojo» y de qué tema, aunque lleve otros.
* **«Lo que viene».** Cada tema lleva hasta dos números de un modelo, de hoy a tres días (el dengue, las cuatro semanas de su lista). Tocar un número pinta su
  pronóstico en el mapa; tocar un departamento abre qué se espera ahí, qué está expuesto y sus ciudades día por día. La lluvia se puede ver por día o de los días 8 a 14; ahí va la
  probabilidad del día más alto, no la suma. Con otra capa sin ese día, el mapa vuelve a los días cercanos. Un pronóstico que no llegó dice «s/d». «Riesgo y capacidad por zona» abre la tabla de siempre.
* **Ayer.** Se calcula con las mismas funciones que hoy, sobre el documento de hace 24 horas. Si a ayer le faltaban reportes, se dice; si no hay registros, «Sin dato de ayer». Un documento de ayer que no llega no muestra nada y no frena la pantalla.
* **Lo que subió desde ayer.** Cada fila compara el nivel de sus lugares con el del corte de las 07:00 de ayer: «▲ ayer: sin aviso», o «▲ nuevo en Tumbes» si subieron solo algunos. Si subieron todos, el titular empieza con «Nuevo:». Donde no se sabe cómo estaban, no se dice nada. El ENFEN queda fuera: su estado llega sin el anterior.
* **«Ayer» es ayer.** «Desde ayer» solo acompaña a un dato de hoy; junto a uno más viejo se dice «el día anterior». Una misma lectura repetida no es un cambio.
* **Un boletín por semana o por mes** (salud y conflictos) lleva «corte» sobre su fecha: es hasta dónde llega la edición, no cuándo pasó ni cuándo se publicó. La fila del dengue dice de qué días son sus casos.
* **Una comparación** se lee con su sentido: «38 % más que los cuatro miércoles anteriores», no «38 %».
* **Señales.** De los embalses va el más vacío, con su porcentaje. El de un modelo no se dice: se leería como una probabilidad. Cada una dice quién la da y de cuándo es.
* **Agencias que no atienden.** Su frase lleva departamento, causa, cuándo reabre, quién la reemplaza y sus cajeros caídos. Una reapertura que ya pasó con la agencia cerrada se reclama («debió reabrir el lun 4»). Las sedes salen con su nombre, nunca con su código.
* **Medidas.** Primero las que esperan una decisión (vencidas y propuestas), de la que vence antes a la que vence después. El título dice cuántas propuestas quedan por decidir y las abre todas.
* **Fuentes al día.** Solo cuenta las que lee el robot; las de clase `manual` no, porque nadie espera que respondan solas. Se toca para ver cuáles faltan, su último dato, su plazo y qué tema afectan; lo mismo con «Datos internos vencidos».
* **Derrumbes y deslizamientos.** Se cuentan los tramos de vías nacionales que el MTC da por cerrados, con paso limitado o con demora (estos, de los últimos 7 días) por esa causa. Ninguno no es «sin peligro»: fuera de esas vías nadie lo mide, y la fila lo dice.
* **Peligros.** La lista y su orden salen de `configuracion.peligros`. Cada uno se une a lo que lo observa hoy, al modelo que lo prevé y a la causa con que se anota en el entorno de una sede. El que no tiene fuente lo dice (los aniegos).
* **Para mirar.** Enlaces a radares, mapas y reportes que el robot no puede leer (imágenes, o páginas que no responden fuera del Perú). Un pronóstico comercial se rotula como segunda opinión.
* **Lo que deja de llegar no mejora nada.** Si una fuente que da nivel se atrasa, su fila dice en qué nivel estaba y dónde, con la hora de ese nivel, y el titular la pone primero si estaba igual o peor que lo peor confirmado. A los tres días sale del titular y queda en su fila, salvo que otro haya callado después: se dice el más reciente. Si se nombran varios lugares, la hora es la del más viejo. No cuentan como callados un aviso que llegó a su término ni un hecho registrado a mano que venció: si no queda nada vigente, su fila dice que vencieron. Una sede con un aviso sin leer dice «Incompleto» en vez de «Sin aviso»; con un nivel confirmado conserva su color y nombra lo que falta.
* **Todo vencido.** Un bloque interno sin ningún reporte vigente dice «Sin dato» y, debajo, lo último que se supo con su hora; no se compara con ayer. Con una parte vencida, las agencias que no se pueden abrir por el acceso son «al menos».
* **La cifra de un nivel** es del mismo lugar. Un total del país solo acompaña si se sabe qué cuenta, y dice «en todo el Perú». Un hecho registrado a mano muestra lo que se escribió y su propia cifra, nunca la de otro indicador.
* **Un servidor que se cuelga es una falla más.** Todo pedido tiene 20 segundos (`espera.js`). Pasado ese plazo se dice «El servidor no responde», lo último válido queda con su hora y se vuelve a pedir al minuto. Si a los 2 segundos no se sabe si hay sesión, sale el ingreso.
* **La edad corre sola.** Cada minuto se redibuja, haya o no sesión o respuesta, y también al imprimir: «07:00» pasa a «ayer 07:00» y un nivel vencido, a «Atrasado». Desde una hora sin nada nuevo, el aviso dice cuánto hace.
* **Redibujar no molesta.** `redibujo.js` compara y cambia solo los elementos que difieren: lo desplegado, el desplazamiento, el foco y el texto seleccionado se conservan.
* **Salir.** Lo interno se oculta en el acto y después se pide el cierre. Si el servidor no lo confirma, se dice, queda la marca `salida-pendiente-tablero` (la misma de la consola de carga) y se insiste cada minuto: en un televisor nadie aprieta «otra vez». Con la marca puesta, al recargar se cierra la sesión antes de preguntar por ella.
* **En el teléfono** cada casilla de la tabla de lluvia lleva su día, cuatro por renglón: arriba, hoy a día 3; abajo, días 4 a 7. Los cinco temas van primero, después el mapa. En «Detalle», los temas van en tres renglones que se desplazan a los lados y, al elegir uno, la página baja hasta su título.
* **Agencias en zona naranja o roja.** Cuenta agencias activas, no almacenes ni oficinas, con el nivel más fino que haya para su distrito.
* **Si algo falla.** Queda lo último que llegó, con su hora, y un aviso arriba. Al vencer la sesión se oculta lo interno, aunque no haya red. También avisa si lo externo tiene más de 3 horas o la proyección, más de 36.
* **Sesión vencida.** La página deja de recibir datos: un solo aviso lo dice y pide ingresar, sin culpar a las fuentes. Mientras se mira, pregunta cada 5 minutos si hay sesión (`regreso.js`), y también al volver a la pestaña. Si la hay, sigue sola; si se abrió hace más de una hora, se carga de nuevo y trae el programa publicado, salvo en pantalla completa. Tras «Salir» o sin permiso no pregunta.
* **Un número que venció** queda en «s/d», sin color, y dice «decía 55; no llegó otro» con la hora de esa cifra (`ultimo.js`). Un cero no se repite: se leería como calma.
* **Modo sala.** Para un televisor: cambia entre las dos pantallas cada 30 segundos, se puede pausar y avisa 15 minutos antes de que venza la sesión.

## Indicadores

Junta lo que ya dicen las otras pantallas y los documentos públicos del sitio (`lecturas.js`); no calcula ningún nivel.

* **Clase.** *Alerta*: un aviso o estado de una institución. *Riesgo (KRI)*: un conteo, un modelo o un criterio propio que puede empeorar. *Desempeño (KPI)*: lo propio y qué tan al día llegan los datos. *Métrica*: cada medida, sin juzgarla.
* **Piura y Lima** van arriba, a todo el ancho, porque son las ciudades con radar (`ciudades.js`). Cada una tiene primero la línea del radar, hasta 2 horas, y después la del satélite, hasta 6: lo de uno no se muestra en la línea del otro. La del radar sale desde que hay un pronóstico suyo; si venció o no se pudo leer, lo dice y aclara que eso no significa que no llueva.
* **Las aclaraciones van una vez.** Que no son avisos oficiales lo dice el título del panel, y lo de ejemplo, un rótulo en el panel que lo usa. En la fila queda solo lo que cambia cómo se lee ese número: «Modelo propio», «Criterio del tablero», «Del equipo», «Atrasado» con su fecha. El motivo entero está en la ventana. Qué falta aprobar y con qué se decidió un corte no va en ninguna: está en [umbrales/sustento.md](umbrales/sustento.md) y [umbrales/semaforo.md](umbrales/semaforo.md). Todo cambio en % dice al lado contra qué se compara.
* **Lo nuevo aparece solo.** Un indicador de un lector nuevo sale en «Métricas», bajo su tema, sin tocar el código. Un documento nuevo del sitio pide una línea en `LECTURAS` y su función en `indicadores-sitio.js`.
* **La red de medición** (`indicadores-estaciones.js`) tiene dos filas. Los pluviómetros que marcan cero donde debió llover van en «Desempeño»: es una duda, nunca «malogrado», y la fila cuenta los que no se pueden juzgar. Los ríos que ya se desbordaron por debajo del rojo van en «Riesgos» como «Historia», sin color: el rojo oficial manda y va al lado. `observatory.yml` copia los dos documentos de la rama `data-estaciones` en cada publicación.
* **Los precios de combustible** (`combustibles.js`) son una métrica sin color: la mediana del país de tres combustibles, con su ventana por provincia ([combustibles.md](combustibles.md)).
* **Lo que falta queda en su lugar**, como «Sin dato»; lo viejo, como «Atrasado».
* **El aviso oficial más alto** va en la cabecera de todas las pantallas, también en la sala, si es naranja o rojo y ninguna fila de «Cómo amaneció» lo dice con ese nivel. Ocupa el lugar de «Corte externo», que está también en «Fuentes al día». A igual nivel va primero el peligro que deja menos tiempo, y el tsunami antes que todos. Si los avisos no se pudieron leer o tienen más de 12 horas, dice «sin dato»: nunca que no hay.

## Modo sala

Para un televisor que nadie toca. A 1920 × 1080 ninguna letra baja de 24 px (la más chica normal es de 15), y para que entre se dice con menos palabras: van siempre los cinco temas con sus dos números y, si algo más está en rojo, su nombre; el mapa de «Dónde coinciden» con cinco lugares; el estado del ENFEN, que si es viejo dice «Decía»; cinco departamentos y dos medidas en «Lo que viene». Cuántas son está en `ENTRAN`, en `sala.js`. Se guarda lo secundario: notas, señales y las líneas de otros equipos.

Los controles se esconden a los 4 segundos y vuelven al mover el mouse o tocar una tecla. Se sale con «Salir de sala» o con Escape. La hoja impresa desde la sala lleva todos los temas. Los agravantes no salen en «Frente externo» de la sala: van en «Lo que viene», a donde pasa sola.

Como nadie lo toca, vuelve solo. Si se recarga o se corta la luz, abre otra vez en la sala, pero sin pantalla completa: el navegador la da solo cuando alguien toca algo. Una pausa se dice en la cabecera con su hora. Una pausa o una ventana abierta se sueltan a los 15 minutos sin mouse ni teclado.

## Datos de ejemplo

Cada documento dice si es inventado (`demo`). Si lo son todos, el rótulo es «Datos de ejemplo»; si no, nombra la parte: «Frente interno: datos de ejemplo». Va en la cabecera, en cada panel, ventana y subpestaña que use esa parte, en la sala y en papel; lo que viene solo de instituciones no lo lleva. Mientras lo de afuera sea de verdad, nada inventado entra en «Frente externo», ordena avisos o zonas ni cuenta en el titular: los hechos escritos a mano en demostración no se ven.

## En papel

«Imprimir» saca dos hojas A4 apaisadas, una por pantalla, sin importar cuál se mire; desde «Detalle» o «Indicadores» sale solo esa página. Van todos los temas en su orden de siempre, aunque la persona haya acomodado su pantalla. Cada hoja lleva su frase, la fecha completa, el corte y las fuentes al día, los avisos de falla y «DATOS DE EJEMPLO» si corresponde: un papel de ayer sin fecha pasaría por el de hoy. Siempre va el tema claro. En blanco y negro el nivel se lee por su palabra.

## Accesibilidad

`test_tablero_pantallas.py` pasa axe (WCAG 2.2 A y AA) por las dos pantallas, siete subpestañas y la ventana de detalle, en claro y oscuro, a 1366 y 390 px. `test_tablero_personal.py` hace lo mismo con la ventana «Personalizar» y las secciones plegadas. Falta probarlo con un lector de pantalla real.

En la CI, las dos pantallas llenas, el detalle y la salida corren también en Firefox y en Safari (WebKit), con la sesión ya abierta.

La proyección se explica en [prospectiva.md](prospectiva.md).
