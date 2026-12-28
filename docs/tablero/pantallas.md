# Las pantallas del tablero

Página `/tablero/`, con ingreso. Son módulos sin compilación en `public/assets/js/tablero/`; el estado llega de `GET /api/tablero/estado` cada minuto y lo de ayer, de `GET /api/tablero/ayer` cada 30 minutos.

Para verlas todas, cómo se llega de una a otra y señalar dónde va algo nuevo: [el mapa interactivo](mapa/LEEME.md).

| Pantalla | Dirección | Qué responde |
|---|---|---|
| Cómo amaneció | `#/amanecio` | Qué dicen las instituciones, cómo está lo propio y qué no cuadra entre los dos |
| Lo que viene | `#/viene` | Lluvia por ciudad a 14 días, riesgo por departamento, señales y medidas |
| Detalle | `#/detalle/<tema>` | Una subpestaña por tema: doce de afuera, seis de adentro y dos para decidir |
| Datos públicos | `#/publico/<id>` | Subpestañas sin cuenta: tormentas, dengue, agua, vías, combustible, medicinas, precios y protestas. Ver [subpestañas](subpestanas.md) |

Para agregar algo, en cualquiera de ellas: [dónde va y cómo](subpestanas.md).

## Reglas que no se ven en el código de una sola función

* **Orden de los lugares.** Primero los departamentos con sedes propias; después, los que tienen más provincias en el peor nivel. En orden alfabético, el departamento más afectado podía quedar escondido detrás de «y 3 más».
* **Solo lo reciente en «Afuera».** Un indicador cuya información tiene más de 7 días (21 en salud, cuyo boletín semanal se ve con hasta 19; 36 en los precios por ciudad, que salen una vez al mes) no
  llena la fila: pasa a «Agravantes», en «Lo que viene» (hasta tres) y al final del detalle del tema. No aplica a lo que tiene nivel, al ENFEN, a lo
  anotado a mano ni a un corte o una vía cerrada que siguen así. Una vía restringida hace más de 7 días sí pasa a agravante. La regla está en `reciente.js`.
* **Crisis, riesgo y agravantes.** «Afuera» separa lo que **ya ocurre** (cortes de agua imprevistos, vías cortadas, emergencia de
  suministro de combustible o gas, protestas, víctimas, un umbral rojo ya superado) de lo que **puede agravarse** (avisos, pronósticos,
  dengue, precios, medicinas). Por eso un aviso rojo del SENAMHI va en riesgo, el primero, y sigue en la cinta y en el titular. En cada
  parte, lo más grave primero y, a igual gravedad, lo más reciente. Se leen nueve filas enteras; lo menos grave, lo que no tiene
  novedad y lo que no tiene dato van en una línea, «Además». Las funciones son `grupoDe` y `delGrupo`.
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
* **Zonas en «Lo que viene».** Con la cinta caben cinco en la tabla de lluvia (antes seis) y tres en la de riesgo; con agravantes, cuatro y dos; las demás siguen en «Ver las N zonas».
* **Ayer.** Se calcula con las mismas funciones que hoy, sobre el documento de hace 24 horas. Si a ayer le faltaban reportes, se dice; si no hay registros, «Sin dato de ayer». Un documento de ayer que no llega no muestra nada y no frena la pantalla.
* **Fuentes al día.** Solo cuenta las que lee el robot; las de clase `manual` no, porque nadie espera que respondan solas.
* **Peligros.** La lista y su orden salen de `configuracion.peligros`. Cada uno se une a lo que lo observa hoy, al modelo que lo prevé y a la causa con que se anota en el entorno de una sede. El que no tiene fuente lo dice (los aniegos).
* **Para mirar.** Enlaces a radares, mapas y reportes que el robot no puede leer (imágenes, o páginas que no responden fuera del Perú). Un pronóstico comercial se rotula como segunda opinión.
* **Lo que deja de llegar no mejora nada.** Si una fuente que da nivel se atrasa, su fila dice en qué nivel estaba y dónde, con la hora de ese nivel, y el titular la pone primero si estaba igual o peor que lo peor confirmado. A los tres días sale del titular y queda en su fila, salvo que otro haya callado después: se dice el más reciente. Si se nombran varios lugares, la hora es la del más viejo. No cuentan como callados un aviso que llegó a su término ni un hecho registrado a mano que venció: si no queda nada vigente, su fila dice que vencieron. Una sede con un aviso sin leer dice «Incompleto» en vez de «Sin peligro»; con un nivel confirmado conserva su color y nombra lo que falta.
* **Todo vencido.** Un bloque interno sin ningún reporte vigente dice «Sin dato» y, debajo, lo último que se supo con su hora; no se compara con ayer. Con una parte vencida, las islas son «al menos».
* **La cifra de un nivel** es del mismo lugar. Un total del país solo acompaña si se sabe qué cuenta, y dice «en todo el Perú». Un hecho registrado a mano muestra lo que se escribió y su propia cifra, nunca la de otro indicador.
* **Agencias en zona naranja o roja.** Cuenta agencias activas, no almacenes ni oficinas, con el nivel más fino que haya para su distrito.

## En papel

«Imprimir» saca dos hojas A4 apaisadas, una por pantalla, sin importar cuál se mire; desde «Detalle» sale solo ese detalle. Cada hoja lleva su frase, la fecha completa, los avisos de falla y «DATOS DE EJEMPLO» si corresponde: un papel de ayer sin fecha pasaría por el de hoy. Siempre va el tema claro. En blanco y negro el nivel se lee por su palabra.

## Accesibilidad

`test_tablero_pantallas.py` pasa axe (WCAG 2.2 A y AA) por las dos pantallas, siete subpestañas y la ventana de detalle, en claro y oscuro, a 1366 y 390 px. Falta probarlo con un lector de pantalla real.

En la CI, las dos pantallas llenas y el ingreso, el detalle y la salida corren también en Firefox y en Safari (WebKit).

La proyección se explica en [prospectiva.md](prospectiva.md).
