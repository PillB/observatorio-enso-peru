# 2026-12-28 · Un segundo respaldo del pronóstico de tormentas, al lado de n8n

**Pedido.** El propietario quiere que el n8n del proyecto, que administra un colega, sea respaldo del pronóstico que corre en Google Cloud. Qué es, cómo se instala y qué no cubre están
en [tormentas.md](../tormentas.md#el-respaldo-al-lado-de-n8n); las seis objeciones, en su decisión D12.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 a R2 | Se leyó qué puede correr n8n, qué permiten los términos de GitHub Actions y cómo se turnan hoy Google y la Mac. Cinco caminos; queda un contenedor aparte que n8n llama por HTTP | D12, con las páginas leídas |
| R3 | El respaldo calla, ensaya o envía, y dice cuál de las tres hizo | `test_una_vez_por_semana_el_respaldo_envia_para_probar_que_puede`, `test_sin_imagen_nueva_no_dice_que_envio_ni_que_callo` |
| R4 | Dos respaldos a la vez. Antes, el que llegaba segundo daba una falla por un documento que ya estaba al día | `test_dos_respaldos_a_la_vez_no_se_estorban_ni_pierden_la_cuenta`, `test_que_haya_uno_publicado_no_tapa_una_clave_que_no_sirve` |
| R5 | Una vuelta que se mata, se traba o se queda sin memoria no deja mudo al programa que contesta, ni pasa por buena la anterior | `test_tormentas_servidor.py` |
| R6 | El flujo avisa al empezar y cada 6 horas. La memoria propia de n8n se descartó: su guía dice que solo se guarda si la corrida termina bien, y estas fallan a propósito. La cuenta la lleva el contenedor | `n8n/test/tormentas-respaldo.test.mjs` |
| R7 | Todo junto: el contenedor, el flujo importado en n8n 2.44.4 y 1.123.85, la NOAA de verdad y un tablero de mentira. Con la protección de n8n contra pedidos internos prendida, sin el permiso el flujo dice por qué no llega | `nube/tormentas/prueba-n8n.sh`, en `tablero-tormentas.yml` |
| R8 | 34 errores puestos a propósito: 19 en el programa, 10 en el flujo y 5 en la clave. Tres se escaparon la primera vez: dos pruebas miraban de menos, y una condición del flujo sobraba y se quitó. Ahora se ven los 34 | Las de arriba |

**Qué falta saber.** Si el servidor del colega corre contenedores y cuánta memoria tiene libre: se le preguntó en el PR 234. Si no puede, queda el flujo que solo mira y avisa. Nada de esto
corrió todavía en su servidor.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T350 | 2026-12-28 | Un segundo respaldo corre en el servidor de n8n de un colega, con su propia clave, y envía un pronóstico de verdad una vez por semana para probar que puede | La clave queda en un servidor que no es del propietario. Una vez por semana, hasta 15 minutos, la página muestra su cálculo. No se actualiza solo: hasta que alguien lo haga corre la versión con que se instaló | Google y la Mac pueden faltar a la vez: la Mac hizo 168 vueltas de unas 315, y el periodo de prueba de Google termina el 29 de marzo de 2027 | Al decidir si se paga Google, en marzo de 2027, o si el ensayo falla dos semanas seguidas |
