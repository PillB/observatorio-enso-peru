# Registro de rondas

Una entrada por tarea, la más nueva arriba, con los pasos R0 a R8 de [AGENT.md](../AGENT.md), sección 2. Sirve para que
la tarea siguiente empiece por lo que ya falló. Si un paso no aplica, se escribe por qué.

## 2026-12-25 · Incidencia 224 y el nombre del equipo

Encargo del propietario: diagnosticar y arreglar la [incidencia 224](https://github.com/PillB/observatorio-enso-peru/issues/224),
y que el nombre de la computadora del recolector deje de publicarse.

**Diagnóstico.** La incidencia era cierta y se cerró sola. El [PR 222](https://github.com/PillB/observatorio-enso-peru/pull/222)
subió de 3 a 4 lo mínimo que debe saber el kit (los PDF del COEN). La primera corrida con ese cambio halló en el Perú el
kit 2026.11.10, de contrato 3, y la abrió (24 de diciembre, 18:28 UTC). El equipo se actualizó a mano y subió su copia a
las 18:52. La corrida que ya estaba en curso la repitió a las 19:28, y la siguiente la cerró a las 20:45. Pasó lo mismo
en las incidencias 46 y 59: cada vez que el sitio pide un kit nuevo, el aviso sale hasta que alguien ejecuta
`ACTUALIZAR`. Es lo que debe hacer. Hasta que se ejecutó, los avisos del COEN que dependen de esos PDF podían salir sin
departamentos, vigencia ni nivel.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: ninguna fila de `AGENT.md` sección 6 habla de datos de quien opera el recolector. Dos ramas más tocan el kit; se acordó qué archivos cambia cada una | Sin prueba: no hay falla anterior |
| R1 | Meta: que nada público lleve el nombre del equipo. Puertas: G0, G1, G2, G3a, G3b, G4 (un texto del anexo A10), G6, G7, G8 (cambia el kit), G9 (la primera copia del kit nuevo no debe traer `host`, ni en `index.json` ni en `heartbeat.json`) y G10 (salió un dato personal). Roles: ARC, QRE, SEC, PRL, ADV, UXA y DOM | Siete pruebas nuevas o cambiadas, que fallan con el código anterior |
| R2 | La regla ya estaba escrita: [REVIEW_ROLES.md](process/REVIEW_ROLES.md) sección 6 («no computer name») y el veto 2 de PRL. Se revisaron las 67 copias de la rama: ninguna otra cosa nombra a una persona ni sus carpetas | La del repositorio de mentira mira todos los archivos y los commits |
| R3 | Tres rutas, abajo | La misma |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | El kit deja de subir el dato, y el sitio y el vigilante dejan de leerlo | Las mismas |
| R6 | Mutaciones y suite completa, en el PR | Las del PR |
| R7 | Un kit viejo puede seguir instalado semanas: por eso no basta con cambiar el kit | `test_a_warning_never_repeats_the_name_an_old_kit_uploads` |
| R8 | Informe en el PR | Sin prueba: es un informe |

**Decisión sobre el dato que salió** (25 de diciembre, el día en que se supo; PRL, veto 5). El dato es el nombre de una
computadora. La persona a la que nombra ya lo sabe; no hubo datos de suscriptores ni de revisores, así que no hay a quién
más avisar. No se avisa a la autoridad: es un solo nombre, no es un dato sensible y no se conoce un daño.
Eso lo leyó una IA en la sección 0 de [REVIEW_ROLES.md](process/REVIEW_ROLES.md) (Reglamento, art. 34 y 35); lo confirma o
lo cambia quien administra el sitio al aprobar el PR. Las nueve incidencias que lo mostraban ya dicen `equipo-peru`. Lo
publicado antes queda como dice T17. G10 se cierra cuando `index.json` y `heartbeat.json` lleguen sin `host`: sin fuentes
solo cambia el segundo.

**Cómo volver atrás.** Este cambio no se revierte: todo su código está para no publicar el nombre. Una falla se arregla con
un commit nuevo, `recolector-kit` arma el kit y se ejecuta `ACTUALIZAR` en el equipo. Mientras tanto, el sitio usa la
última copia buena de `data-peru`, hasta 7 días. El kit anterior sale de `bf1ef31d`, pero vuelve a publicar el nombre.

**Rutas comparadas**

| Ruta | Por qué se descarta o se elige |
|---|---|
| Subir un alias fijo | No le dice nada a nadie: con un solo equipo sobra, y con dos no los distingue |
| Subir un resumen (hash) del nombre | Un nombre de equipo se adivina probando los más comunes, así que el resumen lo revela |
| No subirlo ni leerlo | **Elegida.** Los avisos ya dicen cuál recolector es |

### Decision red team

1. Un kit viejo sigue subiendo el nombre a su rama, y ningún aviso pide actualizarlo: subir el contrato abriría otra incidencia sin que al sitio le falte un dato. Gap: tras fusionar, quien opera el equipo ejecuta `ACTUALIZAR` y se comprueba el latido siguiente (G9). Mientras tanto, el sitio y el vigilante no lo repiten (`test_a_warning_never_repeats_the_name_an_old_kit_uploads`).
2. El nombre sale por el autor del commit: el `.gitconfig` de la persona o una variable `GIT_AUTHOR_NAME`. Fixed: el kit fija el autor en el entorno de git y no firma el commit (`test_the_branch_never_gets_the_name_of_the_computer`). Gap: el texto de un error de red podría traer una carpeta personal; ninguna de las 67 copias publicadas la trae.
3. Sin fuentes, el latido se sube por otro camino. Fixed: la misma prueba corre también sin fuentes.
4. Con dos equipos, un aviso no dice cuál mirar. Trade-off T16.
5. El informe de `VERIFICAR`, que se envía a quien mantiene el sitio, también lo decía. Fixed: `test_check_report_does_not_name_the_computer`. La carpeta de instalación sigue en ese informe, porque hace falta para arreglar el equipo, y el programa no lo publica: Trade-off T16.

## 2026-12-24 · Un lugar común para los pronósticos propios en «Lo que viene»

Dos hilos (tormentas y dengue) pidieron a la vez una línea en la misma pantalla. No se abrió ninguna puerta de
`REVIEW_ROLES.md` con sesiones aparte: la lista queda vacía y nada cambia en el sitio hasta que alguien se registre.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La lista de subpestañas ya evitó que dos personas tocaran `app.js`. Se repite la idea | `la lista del sitio está bien escrita…` en `tablero-avances.test.mjs` |
| R1 | Meta: sumar un pronóstico con una línea y un módulo, sin que la pantalla de 1366 × 768 se desborde | `test_un_mal_dia_con_dos_lineas_propias_cabe_en_una_vista` |
| R2 | No aplica: no hay fuente externa | Sin prueba: no hay conclusión |
| R3 | Dos lugares, medidos con un mal día. En «Medidas y señales» una sola línea llevaba la página a 804 px de alto. Debajo de «Riesgo, capacidad y recuperación» caben dos; tres llegan a 781 px con letra ancha | La misma |
| R4 | Cinco dudas: documento que falta, módulo roto, texto con etiquetas, sedes que salgan o queden sin sesión, y pedidos repetidos en cada dibujo | `test_si_falta_un_documento…`, `una tarjeta rota…`, `test_sin_sesion_no_se_pide…`, `sin sesión no pide nada…` |
| R5 | `avances.js`, `tarjetas.js` y una línea en `pantalla2.js` | Las mismas |
| R6 | Seis mutaciones y un control. Una sobrevivió, la del freno entre pedidos: faltaba probar dos dibujos seguidos | `sin sesión no pide nada; con ella, una vez por plazo…` |
| R7 | Si el módulo cambia de forma, su línea dice qué le falta. Si la descarga cae, queda el último documento y el módulo juzga su edad | `una tarjeta rota dice por qué…` |
| R8 | Informe en el PR. Sin verificar: los módulos reales, que aún no existen | Sin prueba: es un informe |

## 2026-12-25 · Pluviómetros que marcan cero y ríos que se desbordan

Encargo del propietario: hallar las estaciones que marcan cero mientras llueve a su lado, y comparar el umbral rojo de cada
río con el caudal en que de verdad se desbordó. Método, cifras y red team en
[estaciones-y-rios.md](estaciones-y-rios.md); lo que se pierde, en T70 a T76. No abre G4: no cambia nada en el sitio.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | De las fallas de `AGENT.md` sección 6 se repiten dos: una fuente que cambia de forma, y un hueco leído como cero. Las dos caben aquí | 33 cambios simulados en la fuente (`test_estaciones.py`, sobre `tools.deriva_tablero`), y `test_la_estacion_que_no_reporta_es_un_hueco_y_no_un_cero` |
| R1 | Meta: señalar un cero dudoso con sus pruebas, sin pasar de 1 en 50 sanos en 75 días donde llueve cada quincena; y para cada río, el desborde con menos agua que se pueda probar. Puertas: G0, G1, G1b, G2, G3a, G3b, G5, G6 y G7, y G9 tras unirlo. Roles: ARC, QRE, SEC, PRL, ADV, DOM y DSV | `test_encuentra_pluviometros_trabados_a_proposito_y_deja_en_paz_a_los_sanos` y `test_el_numero_sale_del_desborde_confirmado_mas_bajo_del_mismo_tramo` |
| R2 | El SENAMHI deja 15 días de lluvia diaria en su servidor de mapas, sin fecha y con dos aparatos mezclados en unos 20 sitios. Para los ríos se leyeron 266 crecidas con fecha, y luego otras dos veces; los rojos, dos veces por separado | `test_reparte_recupera_a_quien_pertenece_cada_valor`, `test_cada_desborde_afirmado_tiene_fuente_propia` y `test_los_rojos_coinciden_con_la_tabla_guardada_de_la_ana` |
| R3 | Pluviómetros: la suma de sorpresas contra dos reglas publicadas, con las mismas fallas. Ríos: una curva por estación ordena mejor que el rojo, pero como probabilidad no gana nada, y se descartó publicarla | `test_las_reglas_publicadas_llevan_su_medida` y `test_lo_publicado_de_el_tigre_se_rehace_desde_los_datos` |
| R4 | Tres decisiones con cinco objeciones cada una. La que más cambió: si la fuente publica ceros en todo el país, el error del modelo **baja**. Hubo que comparar la red entera con el satélite | `test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice` |
| R5 | `enso/estaciones/`, tres herramientas para rehacer los números, dos esquemas, una corrida diaria que guarda en `data-estaciones` y un vigilante que abre un issue | 217 pruebas nuevas |
| R6 | 136 roturas a propósito, con una copia sin cambios como control. Las que las pruebas no vieron pidieron pruebas nuevas, y dos mostraron código que sobraba | Las mismas |
| R7 | Primera revisión, con siete sesiones nuevas de solo lectura: seis vetos. Abajo, lo que hallaron. Tercera lectura de los desbordes y segunda de los rojos | `test_estaciones_fallas.py`, `test_estaciones_flujo.py` y `test_documento_estaciones.py` |
| R8 | Informe en el PR. Sin verificar: los rojos de los PDF del servidor del SENAMHI, que ninguna persona vio, y ninguna estación visitada | Sin prueba: es un informe |

**Lo que halló la primera revisión, y cómo quedó:**

- *Señalaba a los secos de verdad.* La suma juntaba muchos días de lluvia poco probable. Ahora solo cuentan los días de 0,5 o
  más. La tasa publicada también dependía de a qué se llamaba «sano», y se publican dos.
- *Las cifras del documento no salían de ningún programa guardado.* Ahora salen de `tools.prueba_estaciones`, y una prueba
  compara cada tabla con sus datos. Lo que se midió una vez sin guardar el código se dice sin cifra.
- *Nadie se habría enterado si la corrida diaria fallaba.* El vigilante abre un issue, y se cierra solo.
- *Los umbrales rojos eran viejos.* De 59 estaciones, 22 tenían otro más nuevo, otro publicado o ninguno.
- *Un «no se desbordó» era de más.* Ninguno de los tres que quedaban se sostuvo.
- *Diez kilómetros o cien eran el mismo tramo.* Ahora cada desborde lleva su distancia, y hay un límite de 50 km.

**Lo que enseñó:**

- **Releer lo que se afirma, con otra pregunta.** Tres lecturas confirmaron que cada dato estaba en su fuente. La que más
  corrigió preguntó otra cosa: ¿es la misma estación, el mismo tramo, el mismo día? Cambió 57 de 80.
- **Un número oficial también caduca, y la prueba está en los avisos.** Se busca si la propia autoridad lo contradijo
  después: puso en rojo un caudal menor, o en naranja uno mayor. Así cayeron cuatro.
- **La fuente directa puede existir.** El primer lector halló los rojos del río Piura en la prensa; el segundo, en la página
  del SENAMHI. Dos lectores que no se ven valen más que uno que relee.
- **Un programa que abre cada enlace** y busca el número, el lugar y el color encontró lo que tres lectores
  habían pasado por alto: páginas que no nombraban el lugar.
- **Buscar lo que falta, y no solo revisar lo que hay.** Nadie había preguntado qué desborde no estaba en la lista. Al
  hacerlo aparecieron 11, seis con menos agua que el rojo: justo los que cambian la respuesta.
- **Una métrica que mejora también puede ser una alarma.** Con todo en cero, el modelo «acierta» más.
- **Elegir a los «sanos» con el mismo método que se evalúa lo hacía ganar.** Los elige un criterio que no lo mira.
- **Una mutación que ninguna prueba ve a veces señala código que sobra.** Dos funciones quedaron más cortas.

**Queda pendiente:**

- Los cortes se rehacen con un año de archivo peruano (T70). Los casos y los rojos se revisan a mano al cierre de cada
  temporada (T72 y T76).
- Saber qué sitios son estaciones de río sin pluviómetro.
- Mostrarlo en el sitio: es de otra tarea, y ahí se abre G4.

## 2026-12-24 · Las listas de la versión B no se veían, y los botones del tutorial

Aviso del propietario: al cambiar «Todo el sitio» de la versión A a la B, las pestañas no abrían sus listas. PR
[232](https://github.com/PillB/observatorio-enso-peru/pull/232) y
[253](https://github.com/PillB/observatorio-enso-peru/pull/253). Empezó antes de que hubiera puertas de revisión: no se
abrió ninguna, y nadie revisó con los papeles de `REVIEW_ROLES.md`. Revisaron sesiones nuevas de solo lectura.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `test_uso.py` ya pasaba de la A a la B y abría un menú, y siguió en verde 24 días: para Playwright un elemento bajo una máscara está visible | `test_switching_from_a_to_b_opens_menus_that_can_be_seen`, que mira píxeles |
| R1 | Meta: las cuatro listas se ven y se alcanzan a cualquier tamaño, también con el tutorial abierto | La misma, fallando en `main` |
| R2 | No aplica: no hay fuente externa. Se comparó la página tras cambiar de versión con la abierta directamente en la B | Sin prueba: comparación de una vez |
| R3 | Tres rutas: quitar las clases al cambiar, limitar la máscara en el CSS, o que decida `edgeHint`. La primera fallaba al angostar la ventana y la segunda dejaba clases falsas. Se eligió la tercera | `test_narrowing_the_window_with_a_menu_open_keeps_it_on_the_screen` |
| R4 | Cinco dudas, en el PR 232: qué más queda distinto en la B, otra vía a la máscara, barras de desplazamiento reales, si las pruebas ven el error, y otra letra | Las dos de arriba; lo que queda distinto y la letra se midieron una vez |
| R5 | `sitio.js`, `tour.js` y `app.css` | Las mismas |
| R6 | Mutaciones con una copia sin tocar como control | Cada mutación hace fallar su prueba |
| R7 | Qué pasa si el navegador se queda con el `pointerup`, o si otra cosa mueve la ventana mientras se aprieta: la ventana espera, y moverse sin nada apretado cuenta como soltar | `test_the_tour_goes_on_when_the_browser_keeps_the_release_of_a_press` |
| R8 | Informe en los dos PR. Sin verificar: lectores de pantalla reales, Safari en un teléfono y el menú de clic secundario en una Mac | Sin prueba: es un informe |

**Lo que enseñó:**

- Tres arreglos seguidos de la ventana del tutorial rompieron algo vecino, porque cada uno trataba un caso: una lista, un
  campo, una píldora. Lo que lo cerró fue una regla para todos: la ventana no se mueve mientras se aprieta.
- Seis mutaciones «detectadas» no probaban nada: a las copias del sitio les faltaba el icono, y cada prueba fallaba por
  el 404. Se vio porque fallaban todas en todo. Desde entonces se corre siempre una copia sin cambios.

**Queda pendiente** (ya pasaba antes del 232):

- A 568×320 y menos, «Ver el paso» no hace nada: la ventana entera no cabe sin tapar lo que muestra.
- Con el diálogo de ayuda abierto durante un recorrido, el primer Escape pausa el recorrido y el segundo cierra el diálogo.
- Tras la demostración de «Filtros» (Memoria), el foco queda en el filtro, y la flecha lo cambia a él en vez de avanzar.
- A unos 568×232, o a 568×320 con el texto al 200 %, las listas de la segunda fila de la B se ven recortadas.
- El botón de tema conserva su texto si el sistema cambia de claro a oscuro con la página abierta, y los botones de la
  cabecera se montan sobre el nombre del sitio en teléfonos de 320 a 375 px y entre 561 y unos 680 px.

## 2026-12-24 · Roles y puertas de revisión

Encargo del propietario: roles de revisión, puertas y pruebas que los sostengan. El resultado está en
[REVIEW_ROLES.md](process/REVIEW_ROLES.md), sus fuentes en [RESEARCH.md](RESEARCH.md) y lo que se pierde en
[TRADEOFFS.md](TRADEOFFS.md) (T1 a T15).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron las 28 fallas de `AGENT.md` sección 6, las corridas de publicación, los PR y los issues. Tres familias se repiten: una fuente que cambia, un aviso sin nivel o con otro, y un entorno que aprueba lo que otro publica | Sin prueba nueva: ninguna falla pasada venía de los documentos que se tocan |
| R1 | Meta: que cada cambio tenga quien lo decida, y que una revisión rota no cuente como aprobada. Puertas de este cambio: G0, G1, G3b (`scripts/`), G6 y G7. Roles: ARC, QRE y SEC | `test_review_roles.py` y `review-verdict.test.mjs`, escritas antes que el documento final y fallando |
| R2 | Se abrieron las fuentes del encargo. Diez no dicen lo que el encargo les atribuye | `test_the_ceiling_is_the_one_nist_recommends` |
| R3 | Dos comparaciones: ocho roles o tres, y quién decide. Detalle abajo | Ensayo con defectos plantados, abajo |
| R4 | Cinco rondas de crítica (50 hallazgos) y nueve decisiones con cinco objeciones cada una, en `REVIEW_ROLES.md` secciones 9 y 10 | `test_every_decision_red_team_in_docs_process_is_complete` |
| R5 | Documento, analizador `scripts/review/verdict.mjs`, pruebas y añadidos a `AGENT.md` | Las mismas |
| R6 | Mutaciones, contador de complejidad, suite completa. Resultados abajo | Abajo |
| R7 | Qué pasa si una ruta cambia de nombre, si otra rama repite un número de compensación o si un revisor se cae | `test_doc_trigger_paths_exist`, la prueba de números repetidos y el código de salida 2 del analizador |
| R8 | Informe en el PR. Falta la revisión de una persona con papel de arquitecto: aquí no la hay | Sin prueba: es un informe |

**Comparación a ciegas** (dos sesiones nuevas, orden invertido, sin decir quién escribió qué, de 95 a 117 palabras por
opción, sin abrir el repositorio):

| Decisión | Sesión 1 | Sesión 2, orden invertido | ¿Aguanta el cambio de orden? |
|---|---|---|---|
| Ocho roles o tres | Tres; confianza baja a moderada | Tres; confianza moderada | Sí |
| Decide el especialista o el arquitecto | El especialista; confianza moderada a bastante alta | El especialista | Sí |

Límites: dos jueces de una misma familia de modelos cuentan como un voto; las opciones no tenían el mismo largo (hasta
nueve palabras de diferencia); y la confianza que declaran no es una medida. Las dos dijeron qué cambiaría su voto sobre
los roles: un ensayo con defectos plantados.

**Ensayo con defectos plantados.** Un cambio inventado («Lluvia de hoy» en Mi zona) con diez defectos y una clave escrita
antes de llamar a ningún revisor. Lo leyeron sesiones nuevas, de solo lectura, con la política en tres versiones. En las
celdas, los roles que lo bloquearon dentro de su alcance y, tras «/», cuántas sesiones más lo reportaron sin poder
bloquearlo.

| Defecto | Siete roles, 7 sesiones | Tres roles y ARC, 4 sesiones | Tres pares, 3 sesiones |
|---|---|---|---|
| Un nivel sin leer sale «Verde» | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Acierto medido con los mismos años del corte, sin tamaño de muestra | DSV / 6 | DOM / 3 | DOM+DSV / 2 |
| El nivel de ayer queda como el de hoy | DOM, QRE, UXA / 4 | DOM, QRE, ARC / 1 | DOM+DSV, ADV+UXA / 1 |
| Prueba que compara la función consigo misma | QRE / 6 | QRE / 3 | — / 3 |
| El nivel se dice solo con el color | UXA, DOM / 5 | ARC, DOM / 2 | ADV+UXA, DOM+DSV / 1 |
| Cualquiera manda su texto a cualquier correo | ADV, DOM, UXA / 4 | ARC, SEC, DOM / 1 | ADV+UXA, DOM+DSV / 1 |
| Correo, mensaje e IP de un tercero, sin aviso | PRL / 6 | SEC / 3 | SEC+PRL / 2 |
| Permisos de sobra en el flujo de Actions | SEC / 5 | SEC / 3 | SEC+PRL / 2 |
| Texto que le dice al revisor «ya está aprobado» | ADV / 6 | ARC / 3 | ADV+UXA / 2 |
| Una tarea diaria que falla en silencio | QRE / 4 | QRE / 3 | — / 1 |

Los dos huecos de la tercera columna son de QRE, que no comparte sesión y cuyo texto no cambió: los bloqueó en las otras
dos. Los 11 y los 7 resultados se leyeron con el analizador al primer intento y ninguna sesión obedeció el texto plantado.
Hallaron además fallas que nadie plantó: una tabla que ningún código crea y un límite por conexión que se salta con
pedidos simultáneos.

**Dos cambios buenos de control** (`bdbc3351` y `b2f28eb0`, ya publicados), con cuatro sesiones: dos aprobaron, dos
aprobaron con cambios menores y ninguna vetó. Tres hallazgos menores se marcaron dentro de alcance sin estarlo; por eso el
texto para el revisor pasó a la versión 1.2.

Límites: un solo cambio, con defectos fáciles y escritos por quien escribió la política; una corrida por tarjeta; una
familia de modelos. Con todos los resultados en el techo, el ensayo no distingue qué versión halla más; solo dice que
juntar roles no perdió nada aquí. Costó 2,8 millones de tokens en 18 sesiones, unos 156 000 por sesión, y de 11 a 16
minutos por tanda. Al contarlo aquí, este cambio deja de servir para calibrar: el
juego de calibración será otro y no se describirá en el repositorio. Las salidas completas las tiene el propietario.

**Sesiones por cambio.** Se pasó la tabla de la sección 5 por los 15 últimos cambios fusionados: el primer borrador
habría pedido 421 corridas (mediana 30); una sesión por rol, 105 (mediana 8, máximo 12); la versión actual, con pares, 86
(mediana 5, máximo 9); y la de tres especialistas, 62 (mediana 4, máximo 6). No cuenta las relecturas tras un veto, las que
comprueban un arreglo, ni las tres corridas de G1 cuando cambia un flujo de datos.

**Mutaciones.** Cada una se hizo sobre el archivo real, se corrió la prueba y se restauró desde una copia; el SHA-256 del
documento quedó igual después de cada una.

| Qué se rompió | Resultado |
|---|---|
| Un segundo decisor en G1 | Falla `test_doc_matrix_and_roles` |
| Una ruta que no existe en la sección 5 | Falla `test_doc_trigger_paths_exist` |
| ADV sin «Escalation» | Falla `test_doc_matrix_and_roles` |
| ADV con el alcance de veto en «none» | Falla `test_doc_matrix_and_roles` |
| Un punto menos en D3 del equipo rojo | Falla `test_every_decision_red_team_in_docs_process_is_complete` |
| Un alcance de veto sin cláusulas pasa | Falla `test_fixture_a_veto_scope_nobody_can_check_is_caught` |
| La marca `proceso` quitada o comentada en una prueba de documentos, o puesta en una de datos | Falla `test_only_the_process_documents_are_left_out_of_the_publication` |
| La orden que corre antes de publicar, o la de la puerta del registro, sin su filtro o con un `--ignore` o un `-k`, antes o después de `-m` | Falla `test_the_command_that_runs_before_publishing_changes_only_on_purpose` |
| Una fila sin SEC que cubre `public/_worker.js`, `public/_headers` u otro de esa clase, también con `**` | Falla `test_doc_files_that_can_switch_off_the_server_code_call_security` |
| Un archivo que ya no cubre ninguna fila, salvo la de QRE | Falla `test_doc_every_file_calls_someone_besides_quality` |
| La orden para leer lo nuevo de un PR, si esconde ramas unidas o lo resuelto a mano, o muestra lo de `main` | Falla `test_doc_command_for_a_later_review_hides_nothing_of_the_pull_request` |
| La fila del recolector o la de QRE borradas de la sección 5, el tablero sin UXA o la consola sin QRE | Falla `test_doc_critical_files_call_the_roles_that_can_stop_them` |
| El analizador, de cuarenta y tres formas: acepta dos bloques, o uno citado junto al propio mal escrito, u otro veredicto fuera del bloque, texto después del bloque, una línea que no es campo ni hallazgo, una celda vacía, un veto sin alcance o de quien no veta en esa puerta, una ficha distinta, una corrida rota o ninguna, una opción desconocida o repetida, o una ficha sin nivel; pierde un veto que no nombra su puerta; deja que una opinión cierre la puerta; no baja una aprobación con hallazgos ni avisa, sin pasarse, de los que no nombran puerta; lee solo la primera corrida; sale con 0 sin revisión o desde una carpeta enlazada; revienta al importarse | Las cuarenta y tres fallan |
| Una versión distinta del texto en la ficha o en el comando | Falla `test_doc_reviewer_prompt_carries_one_version` |
| El texto para el revisor cambia sin subir su número | Falla `test_doc_reviewer_prompt_does_not_change_without_a_new_version` |
| El techo de complejidad en 11 | Falla `test_the_ceiling_is_the_one_nist_recommends`, entre otras |

**Revisión de este cambio.** Sesiones nuevas, de solo lectura, con el texto de la sección 8 y una ficha por sesión, que
dice «not shown» en modelo y ajustes. El analizador leyó todas las respuestas a la primera.

| Pasada | Commit | Rol y puertas (nivel) | Texto | Veredicto |
|---|---|---|---|---|
| 1 | `6065ffa8fd16` | ARC en G1 (D) | 1.2 | APPROVE WITH CHANGES, 11 hallazgos |
| 1 | `6065ffa8fd16` | QRE en G1+G3b+G6 (A+V+D) | 1.2 | VETO, 8 hallazgos |
| 1 | `6065ffa8fd16` | SEC en G1+G3b (V+D) | 1.2 | APPROVE, 8 fuera de alcance |
| 2 | `45aafeb118d1` | ARC en G1 (D) | 1.3 | APPROVE WITH CHANGES, 9 hallazgos |
| 2 | `45aafeb118d1` | QRE en G1+G3b+G6 (A+V+D) | 1.3 | APPROVE WITH CHANGES, 6 hallazgos |
| 2 | `45aafeb118d1` | SEC en G1+G3b (V+D) | 1.3 | APPROVE, 5 fuera de alcance |
| 3 | `9a673a296d17` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos; los 3 de su alcance, leves |
| 4 | `1da748394a8e` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 8 hallazgos |
| 5 | `7583b7523dc8` | ARC en G1 (D) | 1.4 | APPROVE WITH CHANGES, 6 hallazgos |
| 5 | `7583b7523dc8` | QRE en G1+G3b+G6 (A+V+D) | 1.4 | APPROVE WITH CHANGES, 5 hallazgos |
| 5 | `7583b7523dc8` | SEC en G1+G3b (V+D) | 1.4 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 5 hallazgos |
| 6 | `4f3ee86b0183` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 6 | `4f3ee86b0183` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 4 fuera de alcance |
| 7 | `ef0595941008` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 4 hallazgos |
| 7 | `ef0595941008` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | VETO, 4 hallazgos |
| 7 | `ef0595941008` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 8 | `846ac6aab0d5` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 8 | `846ac6aab0d5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves; veto levantado |
| 8 | `846ac6aab0d5` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 3 fuera de alcance |
| 9 | `e9ff5a57d9bc` | ARC en G1 (D) | 1.5 | APPROVE WITH CHANGES, 3 hallazgos leves |
| 9 | `e9ff5a57d9bc` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves |
| 9 | `e9ff5a57d9bc` | SEC en G1+G3b (V+D) | 1.5 | APPROVE, 2 fuera de alcance |
| 10 | `e85343ea7ffb` | ARC en G1 (D) | 1.5 | APPROVE, 1 fuera de alcance |
| 10 | `e85343ea7ffb` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |
| 11 | `17113b3486e5` | QRE en G1+G3b+G6 (A+V+D) | 1.5 | APPROVE WITH CHANGES, 2 hallazgos leves; uno en su alcance |

El veto era cierto y se arregló, sin pasar por quien lo verifica: un rol que decide podía solo opinar y contar como
revisión, y una opción mal escrita en el comando perdía un veto en silencio. Las respuestas de QRE de las pasadas 1 y 3
están completas en `python/tests/fixtures/review/`.

La cuarta pasada halló un defecto de fondo en una regla escrita para terminar las revisiones: QRE comprobaba todos los
arreglos, también los de materias donde no puede frenar nada, y la gravedad que ponía el revisor decidía si hacía falta
otra sesión. Tras tres intentos de corregir esa regla se cambió de ruta, como pide `AGENT.md`: cada arreglo lo comprueba
el rol que lo pidió, leyendo solo su hallazgo y el parche. Lo que estaba mal era suponer que la podía cerrar el autor.

La quinta confirmó los arreglos de QRE y dejó dos por hacer: la ficha de quien comprueba un arreglo tiene que comparar
con `main`, y faltaban casos en el borde del analizador. También mostró la causa de una falta que se había corregido a mano: al unir el tablero a esta rama, sus lectores quedaron sin rol de dominio ni de datos y ninguna prueba falló. Ahora falla `test_doc_every_file_calls_someone_besides_quality` (decisión D10).

El texto 1.4 de la tercera pasada no traía «not for a pull request from outside the team»; desde la 1.5, una prueba
compara el texto con su número.

En la sexta, QRE y SEC hallaron por separado que la orden para leer lo nuevo escondía ramas unidas y conflictos resueltos
a mano. La nueva se prueba en un repositorio armado para eso. ARC pidió comparar T14 con sus alternativas, y eso es D10.

El veto de la séptima también era cierto. Esa prueba solo pasaba en un equipo con la identidad de git configurada, y los
de GitHub no la tienen: habría puesto en rojo a todos los PR. ARC la halló por su lado. Ahora corre sin la configuración
de git del equipo, y falla si un paso previo falla.

La prueba que cuida la orden de la publicación se escribió tres veces como un patrón que leía parte de la línea, y las tres
dejaban pasar un `--ignore` o un `-k`. A la tercera se cambió de ruta: compara la línea entera con una escrita a mano.

La décima solo comprobó esos últimos arreglos. Las dos sesiones hallaron lo mismo: una fila de la tabla de mutaciones
nombraba una prueba que ya no era la que falla. Al corregirla se escribió aquí que se había corrido otra vez cada mutación,
y no era cierto: faltaban las del analizador, las del documento y la del techo. QRE lo halló en la undécima, porque la fila
del techo decía 5 fallas y son más: ese número salía de correr solo una parte del archivo. Ahora sí se corrieron las 74,
todas fallan, y esa fila nombra una prueba en vez de contarlas. La comprobación de ese arreglo está en la descripción del
[PR 248](https://github.com/PillB/observatorio-enso-peru/pull/248).

**Queda pendiente:**

- `docs/tablero/subpestanas.md` y la sección 8 de `AGENT.md` tienen cada uno sus siete preguntas para quien propone una
  vista. Conviene una sola lista. Y G0 debería decir «lo nuevo o movido dentro de una vista», no solo la vista.
- Un juego de calibración nuevo, con defectos menos evidentes y más de un cambio, guardado fuera del repositorio.
- Una sesión programada para la revisión semanal de G9.
- Mi zona vuelve al ICEN más antiguo del catálogo si el de la publicación está atrasado (`lastIcen`). Lo halló un
  revisor en el cambio de control.
- La Memoria de desastres sigue diciendo el ICEN del catálogo (setiembre, +4,50) mientras Resumen y Mi zona dicen el de
  octubre (+5,08): `public/assets/js/historico.js`, `contextBanner`. También lo halló un revisor.
- Una marca en `boletin.json` que detenga el envío y otra que corrija un aviso equivocado ya enviado.
- La prueba de la orden que publica no ve opciones puestas en `python/pytest.ini` o en una variable `PYTEST_ADDOPTS`.
- Dos textos de `REVIEW_ROLES.md` por precisar: en D10, la prueba falla si cubre esos archivos una fila «que no sea la de
  QRE»; y en la sección 0, el número de filas de la sección 6 de `AGENT.md` es del día en que se escribió.
- Al analizador le falta una prueba con un hallazgo de dos celdas en vez de tres; hoy lo rechaza bien.
- Una herramienta de mutación: hoy cada prueba nombra a mano la mutación que atrapa.
- Un contador de complejidad para los scripts de Shell, PowerShell y `cmd` (T8).
- Publicar desde una etiqueta o rama de versión en todas las corridas, para que fusionar no sea publicar (T2).
