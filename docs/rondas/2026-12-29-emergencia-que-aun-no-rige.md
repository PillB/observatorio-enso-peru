# 2026-12-29 · Una emergencia de suministro que todavía no rige

Hallazgo 2 de la auditoría de indicadores en el PR 234 (pillb2), confirmado por el otro equipo. El Tablero daba por abierta, y en rojo, la
emergencia eléctrica del D. S. 034-2026-EM. Su artículo 3.1 dice que rige «del 1 de enero al 31 de mayo de 2027».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: el plazo de esta norma no está en la búsqueda del MINEM y se anotó a mano en `_RIGE`, pero solo se usaba su final | `test_la_emergencia_del_sistema_electrico_sale_con_su_plazo_y_en_todo_el_pais` |
| R1 | Meta: no cuenta ni da rojo antes de su primer día, no desaparece, y ese día entra sola. Roles: DOM, QRE y UXA | `test_una_emergencia_que_empieza_otro_dia_se_lista_y_no_cuenta_hasta_ese_dia_de_lima` |
| R2 | Leídas las dos normas. La R. M. 490-2026, artículo 1: «hasta ocho (8) meses, contado a partir del día siguiente de la publicación»; El Peruano la publicó el 18/11/2026. Rige del 19/11/2026 al 18/07/2027 | `test_la_emergencia_de_combustibles_de_noviembre_dura_ocho_meses_desde_el_dia_siguiente_a_su_publicacion` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_minem.py`: `_empezo`, el conteo y la familia `emergencia-anunciada`. En la pantalla, esa familia es del tema Combustible, sin color; «Lo que viene» la sigue leyendo | `una emergencia que aún no empieza no da rojo ni pinta el mapa, y no se dice que no hubo ninguna nueva` |
| R6 | El límite se prueba a las 23:59:59 y a las 00:00 de Lima, con la búsqueda respondiendo y caída | Las cuatro combinaciones de la prueba de R1 |
| R7 | Si la búsqueda no responde el 1 de enero, la norma guardada entra igual: el día se compara con la hora de la corrida | La misma prueba, con la fuente caída |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Quitarla de la lista hasta el 1 de enero | «Lo que viene» dejaría de anunciarla |
| Que cada pantalla lea la fecha del nombre | Son seis sitios que tendrían que acordarse. Uno olvidado da rojo otra vez |
| **Otra familia hasta su primer día** | Elegida. Lo que da rojo busca `emergencia-suministro` y no la encuentra |

1. Al salir de la lista, la fila diría «no declaró emergencias nuevas», y sí declaró una. Fixed: dice que la última aún no empieza.
2. El conteo del 1 de enero baja de 3 a 2 hoy y vuelve a subir sin norma nueva. Trade-off T510: es lo que pasa en realidad.
3. «Hasta ocho meses» puede terminar antes. Trade-off T511: se usa el último día posible; si otra norma la termina, sale ese día.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T510 | El conteo es de las que rigen hoy | Sube el 1 de enero sin que haya una norma nueva |
| T511 | La R. M. 490-2026 se da por abierta hasta el 18/07/2027 | Si el riesgo pasa antes sin una norma que la termine, seguiría abierta |
