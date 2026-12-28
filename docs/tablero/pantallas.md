# Las pantallas del tablero

Página `/tablero/`. Las tres primeras pantallas piden una cuenta; los datos públicos se abren sin ella, con el enlace «Ver los datos públicos» del ingreso. Son módulos sin compilación en `public/assets/js/tablero/`; el estado llega de `GET /api/tablero/estado` cada minuto y lo de ayer, de `GET /api/tablero/ayer` cada 30 minutos.

Para verlas todas, cómo se llega de una a otra y señalar dónde va algo nuevo: [el mapa interactivo](mapa/LEEME.md).

| Pantalla | Dirección | Qué responde |
|---|---|---|
| Cómo amaneció | `#/` | Qué dicen las instituciones, cómo está lo propio y qué no cuadra entre los dos |
| Lo que viene | `#/viene` | Lluvia por ciudad a 14 días, riesgo por departamento, señales y medidas. Dos líneas resumen los pronósticos propios: «Próximas 6 horas» (tormentas) y «Dengue, próx. 4 semanas» |
| Detalle | `#/detalle/<tema>` | Una subpestaña por tema: diez de afuera, seis de adentro y dos para decidir |
| Datos públicos | `#/publico/<id>` | Dos subpestañas sin cuenta: [Tormentas](../tormentas.md) (`tormentas`, la que se abre primero) y [Dengue por distrito](dengue.md#la-página) (`dengue`) |

Para agregar algo, en cualquiera de ellas: [dónde va y cómo](subpestanas.md).

## Reglas que no se ven en el código de una sola función

* **Orden de los lugares.** Primero los departamentos con sedes propias; después, los que tienen más provincias en el peor nivel. En orden alfabético, el departamento más afectado podía quedar escondido detrás de «y 3 más».
* **Ayer.** Se calcula con las mismas funciones que hoy, sobre el documento de hace 24 horas. Si a ayer le faltaban reportes, se dice; si no hay registros, «Sin dato de ayer». Un documento de ayer que no llega no muestra nada y no frena la pantalla.
* **Fuentes al día.** Solo cuenta las que lee el robot; las de clase `manual` no, porque nadie espera que respondan solas.
* **Peligros.** La lista y su orden salen de `configuracion.peligros`. Cada uno se une a lo que lo observa hoy, al modelo que lo prevé y a la causa con que se anota en el entorno de una sede. El que no tiene fuente lo dice (los aniegos).
* **Para mirar.** Enlaces a radares, mapas y reportes que el robot no puede leer (imágenes, o páginas que no responden fuera del Perú). Un pronóstico comercial se rotula como segunda opinión.
* **Lo que deja de llegar no mejora nada.** Si una fuente que da nivel se atrasa y en su tema no queda otro nivel vigente, su fila dice en qué nivel estaba y dónde, con la hora de ese nivel. Si queda otro, la fila muestra ese, o «Incompleto» si era «Sin peligro», y nombra el aviso que falta o la estación que estaba en naranja o rojo; el último nivel queda en el detalle. El titular pone primero lo que calló si estaba peor que su fila e igual o peor que lo peor confirmado. A los tres días sale del titular y queda en su fila, salvo que otro haya callado después: se dice el más reciente. Si se nombran varios lugares, la hora es la del más viejo. No cuentan como callados un aviso que llegó a su término ni un hecho registrado a mano que venció: si no queda nada vigente, su fila dice que vencieron. Una sede con un aviso sin leer dice «Incompleto» en vez de «Sin peligro»; con un nivel confirmado conserva su color y nombra lo que falta.
* **Todo vencido.** Un bloque interno sin ningún reporte vigente dice «Sin dato» y, debajo, lo último que se supo con su hora; no se compara con ayer. Con una parte vencida, las islas son «al menos».
* **La cifra de un nivel** es del mismo lugar. Un total del país solo acompaña si se sabe qué cuenta, y dice «en todo el Perú». Un hecho registrado a mano muestra lo que se escribió y su propia cifra, nunca la de otro indicador.
* **Agencias en zona naranja o roja.** Cuenta agencias activas, no almacenes ni oficinas, con el nivel más fino que haya para su distrito.
* **Si algo falla.** Queda lo último que llegó, con su hora, y un aviso arriba. Al vencer la sesión se oculta lo interno, aunque no haya red. También avisa si lo externo tiene más de 3 horas o la proyección, más de 36.
* **Modo sala.** Para un televisor: cambia entre las dos pantallas cada 30 segundos, se puede pausar y avisa 15 minutos antes de que venza la sesión.

## En papel

«Imprimir» saca dos hojas A4 apaisadas, una por pantalla, sin importar cuál se mire; desde «Detalle» sale solo ese detalle. Cada hoja lleva su frase, la fecha completa, los avisos de falla y «DATOS DE EJEMPLO» si corresponde: un papel de ayer sin fecha pasaría por el de hoy. Siempre va el tema claro. En blanco y negro el nivel se lee por su palabra.

## Accesibilidad

`test_tablero_pantallas.py` pasa axe (WCAG 2.2 A y AA) por las dos pantallas, siete subpestañas y la ventana de detalle, en claro y oscuro, a 1366 y 390 px. Falta probarlo con un lector de pantalla real.

En la CI, las dos pantallas llenas, el detalle y la salida corren también en Firefox y en Safari (WebKit), con la sesión ya abierta.

La proyección se explica en [prospectiva.md](prospectiva.md).
