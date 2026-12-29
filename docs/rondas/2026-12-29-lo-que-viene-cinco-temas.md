# 2026-12-29 · «Lo que viene» en los cinco temas, con mapa por pronóstico y por día

Pedido del propietario del 28 de diciembre: la misma forma de [«Cómo amaneció»](2026-12-28-tablero-cinco-temas.md), pero hacia adelante y hasta donde
alcancen los datos.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La pantalla tenía dos tablas por zona, que no decían qué tema empeora ni dónde. Hay pronóstico de lluvia, ríos, deslizamientos y dengue; no lo hay de agua, luz, alimentos ni camas | «sin ningún pronóstico, cada número y cada capa dicen «sin dato»…» |
| R1 | Meta: en una vista, qué puede empeorar por tema, dónde y qué día. Un modelo nunca se lee como un aviso ni como un hecho. Roles: DOM, DSV, UXA, QRE | «un modelo que llegó a medias, atrasado o viejo lo dice…» |
| R2 | Se revisó qué trae cada modelo y hasta qué día llega ([la prospectiva](../tablero/prospectiva.md)) | `test_con_los_modelos_de_verdad_cada_tema_lleva_el_peor_nivel_de_la_tabla_de_zonas` |
| R3 | Tres formas: agregar un mapa a las dos tablas (no entraba en una portátil), una línea de tiempo por tema (solo la lluvia tiene 14 días), o las tarjetas y el mapa de la primera pantalla. Ganó la tercera | `test_lo_que_viene_cabe_en_cada_orden_y_pliegue` |
| R4 | Tres decisiones con sus objeciones, abajo | Abajo |
| R5 | `porvenir.js` decide y `porvenir-vista.js` dibuja; las tablas por zona quedan en una ventana | `tablero-porvenir.test.mjs` |
| R6 | En el navegador cayeron 25 pruebas. Trece eran un defecto de la pantalla: con las medidas más largas se salía hasta 80 px, y se arregló dando más ancho a esa columna. Las demás contaban las tarjetas de las dos pantallas o medían la distribución anterior | `test_un_mal_dia_cabe_en_una_vista_sin_texto_cortado` |
| R7 | Modelo sin llegar, a medias, atrasado y viejo; lista de dengue vencida; mapa sin límites; días que una capa no trae | Las de `tablero-porvenir.test.mjs` |
| R8 | Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Decision red team

**1. Qué número lleva cada tema.** Alternativas: el riesgo en una escala propia de 0 a 100 (nadie puede decir de dónde sale) o el texto del modelo. Elegida:
contar lugares o cosas, con su plazo al lado.

1. Se lee como un hecho. Fixed: cada nivel dice «modelo», y el panel, «Lo que puede pasar».
2. Lo expuesto se suma entre días y sale el doble. Fixed: «lo expuesto se suma entre departamentos en un mismo día y nunca entre días».
3. Un cero que es una falla. Fixed: «sin ningún pronóstico, cada número y cada capa dicen «sin dato»…».
4. Un día en rojo más allá de tres días no se cuenta. Trade-off T340.
5. «Servicios esenciales» solo mira vías, y parece que no habrá cortes de luz ni de agua. Trade-off T341.

**2. El color de la lluvia.** Alternativas: los colores de los avisos (parecería un aviso del SENAMHI) o la cantidad de lluvia (dice cuánto, no qué tan
seguro). Elegida: la probabilidad de pasar de 20 mm en un día, en azul.

1. El departamento toma el valor de su ciudad más alta. Fixed: la lista nombra la ciudad, «el mapa toma la ciudad más probable del departamento…».
2. Un departamento sin ciudad del modelo parece seco. Fixed: «Sin dato» va con trama en la leyenda.
3. Los días 8 a 14 se leen como la probabilidad de la semana. Fixed: «los días 8 a 14 dan la probabilidad del día más alto…».
4. «60 %» se toma por 60 de 100 aciertos. Trade-off T342.
5. Al cambiar de capa el mapa queda vacío, porque esa no llega al día elegido. Fixed: vuelve a los días cercanos, «al pedir un día solo ese».

**3. Las camas.** Alternativas: proyectar la ocupación (no hay un modelo probado) o callar. Elegida: contar dónde las camas para dengue ya están casi llenas y
además se espera más dengue.

1. Se lee como pronóstico de camas. Fixed: el texto dice las dos cosas que cruza.
2. Sin la lista de camas diría cero. Fixed: «camas casi llenas: solo donde además viene más dengue…».
3. Una lista de dengue vencida. Fixed: «el dengue: una lista vencida no se muestra…».
4. 85 % es un corte del Tablero. Fixed: el número lo escribe en su nombre.
5. Cuenta departamentos, y el problema puede ser de un hospital. Trade-off T343.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T340 | 2026-12-29 | Los números cuentan de hoy a tres días; lo demás se ve al elegir otro día | Un rojo del quinto día no está en la tarjeta | Más allá los modelos aciertan menos, y mezclar plazos en una cifra no se puede explicar | Si se mide el acierto por día y se sostiene |
| T341 | 2026-12-29 | «Servicios esenciales» cuenta los km de vía junto a ríos en rojo, y las emergencias con fecha futura van en texto | No hay pronóstico de cortes de agua o luz ni de alimentos | Ninguna fuente pública lo da, y no se inventa | Cuando una fuente o un modelo probado lo dé |
| T342 | 2026-12-29 | El mapa muestra la probabilidad tal como la da el modelo | Puede fallar más o menos de lo que dice | Corregirla pide más días comparados con pluviómetros | Cuando el acierto medido esté en la pantalla |
| T343 | 2026-12-29 | Camas y dengue se cruzan por departamento | No dice qué hospital | La lista pública de camas se lee mejor por departamento | Si se agrega el detalle por hospital |
| T344 | 2026-12-29 | Las tablas por zona pasan a una ventana | Dos toques para verlas | En la pantalla quitaban el lugar del mapa, y repetían lo que dicen las tarjetas | Si alguien las busca y no las halla |
| T345 | 2026-12-29 | El titular nombra primero una vía principal cerrada (Panamericana, Carretera Central, Interoceánica) y después el departamento con más lugares | Un departamento con más cierres en rutas locales queda en la lista y no en el titular | Con los datos del 28 de diciembre, cuatro cierres en rutas de Piura tapaban la Panamericana Sur cerrada en Arequipa | Si otra vía resulta más grave por su tránsito |
| T346 | 2026-12-29 | «Entorno» dice en cuántos lugares hay vías nacionales cerradas en cada departamento con agencias, con Piura y La Libertad primero | No dice si a una agencia no se llega: el MTC no lo sabe, y las vías regionales y locales no están | Hasta ahora el acceso dependía solo de que alguien lo revisara en el sitio; así se ve dónde preguntar primero | Si se carga la ruta de cada agencia |
| T353 | 2026-12-29 | Si llegaron los niveles de ríos y ninguna fila de lo expuesto, los centros de salud y los km de vía en rojo son 0 | Si el modelo cambiara y dejara de listar lo expuesto, se leería 0 | Los dos salen de la misma lectura, y el modelo solo lista lo que tiene algo expuesto | Si cambia la capa de SONICS |
