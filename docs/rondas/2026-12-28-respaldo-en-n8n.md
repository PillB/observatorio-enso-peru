# 2026-12-28 · Un segundo respaldo del pronóstico de tormentas, al lado de n8n

**Pedido.** El propietario quiere que el n8n del proyecto, que administra un colega, sea respaldo del pronóstico que corre en Google Cloud. Qué es, cómo se instala y qué no cubre están
en [tormentas.md](../tormentas.md#el-respaldo-al-lado-de-n8n); las seis objeciones, en su decisión D12.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 a R2 | Se leyó qué puede correr n8n, qué permiten los términos de GitHub Actions y cómo se turnan hoy Google y la Mac. Cinco caminos; queda un contenedor aparte que n8n llama por HTTP | D12, con las páginas leídas |
| R3 | El respaldo calla, ensaya o envía, y dice cuál de las tres hizo | `test_una_vez_por_semana_el_respaldo_envia_para_probar_que_puede`, `test_sin_imagen_nueva_no_dice_que_envio_ni_que_callo` |
| R4 | Dos respaldos a la vez. Antes, el que llegaba segundo daba una falla por un documento que ya estaba al día | `test_dos_respaldos_a_la_vez_no_se_estorban_ni_pierden_la_cuenta`, `test_que_le_ganen_es_una_falla_salvo_para_un_respaldo` |
| R5 | Una vuelta que se mata, se traba o se queda sin memoria no deja mudo al programa que contesta, ni pasa por buena la anterior | `test_tormentas_servidor.py` |
| R6 | El flujo avisa al empezar y cada 6 horas. La memoria propia de n8n se descartó al principio, porque su guía dice que solo se guarda si la corrida termina bien, y estas fallan a propósito; la cuenta la llevaba el contenedor. En la revisión se vio que alcanza: la primera vuelta que ve un problema termina bien, y ahí queda anotado desde cuándo | `n8n/test/tormentas-respaldo.test.mjs` |
| R7 | Todo junto: el contenedor, el flujo importado en n8n 2.44.4 y 1.123.85, la NOAA de verdad y un tablero de mentira. Con la protección de n8n contra pedidos internos prendida, sin el permiso el flujo dice por qué no llega | `nube/tormentas/prueba-n8n.sh`, en `tablero-tormentas.yml` |
| R8 | 34 errores puestos a propósito: 19 en el programa, 10 en el flujo y 5 en la clave. Tres se escaparon la primera vez: dos pruebas miraban de menos, y una condición del flujo sobraba y se quitó. Ahora se ven los 34 | Las de arriba |
| R8, revisión | Tres lecturas independientes y una cuarta que las puso a prueba: 18 observaciones, 15 en pie. Están abajo, juntas por su causa | Las que nombra cada una |

## Lo que encontró la revisión

- **La prueba no se parecía al sitio.** El tablero de mentira contestaba siempre lo último, y el de verdad guarda lo leído un minuto. Por eso pasaba la de los dos respaldos, y en el sitio el segundo habría dicho
  «falla». Ahora el tablero de mentira guarda lo leído, y la respuesta sale del propio rechazo, sin leer otra vez.
- **Un «no» del tablero se tomaba por bueno sin mirar cuál.** Una clave rechazada podía pasar por «hay uno más nuevo», y a Google también se le perdonaba. Solo vale el que dice qué documento más nuevo tiene, y solo para un respaldo, o para un pronóstico que quedó sin enviar de una vuelta anterior. Eso último lo mostró
  `prueba.sh` en GitHub: al perder su memoria y seguir con la copia, Google reenvía uno viejo (`test_uno_que_quedo_de_antes_se_descarta_si_ya_hay_otro_mas_nuevo`).
- **«No pude leer» era lo mismo que «no hay nada».** Una lectura fallida reemplazaba la cuenta de aciertos publicada por la del respaldo, y así quedaba. Ahora se prueba tres veces y vale lo último leído
  (`test_si_no_se_puede_leer_lo_publicado_vale_lo_de_la_vuelta_anterior`).
- **Encenderlo dos veces seguidas decía que Google se había detenido** (`test_despues_de_un_ensayo_calla_aunque_lo_publicado_sea_suyo`).
- **Los avisos seguían tres reglas distintas.** Una falla que va y viene daba hasta 32 correos por día; un sitio caído seis horas, ninguno. Hay una sola regla para todos los problemas, y el peor caso probado son 8 por día.
- **La guía no alcanzaba para instalarlo.** Con el n8n en la red `bridge` de Docker, el contenedor no arranca: se comprobó con Docker, y también que la red aparte lo resuelve. Faltaba decir que la clave vale desde la publicación siguiente, y cómo se anula.
- **Un despliegue anterior del sitio [sigue abierto en su propia dirección](https://developers.cloudflare.com/pages/configuration/preview-deployments/)**, y un secreto que cambia vale solo desde el despliegue siguiente: en los de antes una clave anulada seguiría sirviendo. No se probó en el sitio. Por si acaso, la ingesta ya no atiende en esas direcciones.
- **`prueba-n8n.sh` habría borrado el respaldo instalado**, porque usa sus mismos nombres, y corría con la imagen vieja si ya había una. Ahora se niega, y arma siempre la imagen.

Después, otros 40 errores puestos a propósito en lo que cambió: se vieron todos. Y el flujo activo en n8n 2.44.4, con vueltas de un minuto y el sitio sin contestar: la primera terminó bien, y la segunda y la tercera avisaron.

**Qué falta saber.** Si el servidor del colega corre contenedores y cuánta memoria tiene libre: se le preguntó en el PR 234. Si no puede, queda el flujo que solo mira y avisa. Nada de esto
corrió todavía en su servidor.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T380 | 2026-12-28 | Un segundo respaldo corre en el servidor de n8n de un colega, con su propia clave, y envía un pronóstico de verdad una vez por semana para probar que puede | La clave queda en un servidor que no es del propietario. Una vez por semana, hasta 15 minutos, la página muestra su cálculo. No se actualiza solo: hasta que alguien lo haga corre la versión con que se instaló | Google y la Mac pueden faltar a la vez: la Mac hizo 168 vueltas de unas 315, y el periodo de prueba de Google termina el 29 de marzo de 2027 | Al decidir si se paga Google, en marzo de 2027, o si el ensayo falla dos semanas seguidas |
