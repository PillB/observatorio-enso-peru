# 2026-12-28 · El SENAMHI ya tenía 14 departamentos en rojo, y el sitio mostraba 4

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Los pronósticos de 24 horas del SENAMHI (lluvia y quebradas) terminan a las 12:00 y los nuevos salieron hacia las 2:40. La edición de las 2:41 no los alcanzó: 4 departamentos en rojo, y con los datos nuevos son 14. La publicación programada de las 12:17 no había empezado; del 25 al 27, GitHub la empezó entre las 3:52 y las 4:57. Hubo que lanzar una a mano | Las capas leídas cada 3 minutos, y las corridas de `observatory.yml` |
| R1 | Meta: que un pronóstico nuevo se publique poco después de salir, a la hora que salga, sin publicar de más. Puertas G2 y G6. Roles QRE, SEC, DOM | La de R5 |
| R2 | El COEN repitió los pronósticos en diciembre entre las 12:30 y las 4:50 de la tarde: ninguna hora fija sirve para todos los días. La fecha de cada capa se lee con un pedido de menos de 2 kB, y `feed.json` dice la del sitio | Los boletines del COEN de diciembre |
| R3 | Otra hora programada en `observatory.yml`: GitHub la atrasa igual, y una publicación entera dura media hora aunque no haya nada nuevo. Un flujo propio cada 15 minutos: otro horario que vigilar. Elegida: un trabajo aparte en `tablero.yml`, que el reloj de n8n ya pide cada hora | T204 |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `.github/scripts/pronostico-turno.cjs` y el trabajo `pronostico` de `tablero.yml` | `pronostico-turno.test.mjs`; `test_pedir_una_publicacion_va_en_su_propio_trabajo_solo_en_main_y_sin_esperar_al_turno` |
| R7 y R8 | Se mira el primer día con un pronóstico nuevo: cuánto pasa entre la capa y el sitio | Sin prueba: es una revisión del sitio |

## Decision red team

1. El sitio no lee bien la capa y se lanza una publicación cada hora, todo el día. Fixed: tres pedidos por pronóstico, `deja de pedir si ya se pidió varias veces por ese pronóstico, y cuenta solo esos pedidos`.
2. El pedido deja en espera o reemplaza la publicación de un cambio recién unido. Fixed: `espera si hay una publicación en curso o en espera`.
3. El trabajo que lee archivos de internet recibe permiso para lanzar corridas. Fixed: el permiso está solo en `pronostico`, `test_pedir_una_publicacion_va_en_su_propio_trabajo_solo_en_main_y_sin_esperar_al_turno`.
4. Cambia la capa que lee el sitio y esta revisión sigue mirando la anterior. Fixed: `test_las_capas_que_se_comparan_son_las_que_lee_el_sitio`.
5. Una capa que no responde tapa el pronóstico nuevo de la otra. Fixed: `una capa que no responde no tapa a la otra, y sin nada que comparar no pide`.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T204 | 2026-12-28 | La revisión corre con `tablero.yml`, sin horario propio | Mientras el reloj de n8n no esté activo, GitHub da una corrida cada 6 horas, y el pronóstico nuevo puede esperar lo mismo que hoy | Con el reloj se revisa cada hora, y otro horario de GitHub llegaría igual de tarde | Si el reloj de n8n no se activa |
