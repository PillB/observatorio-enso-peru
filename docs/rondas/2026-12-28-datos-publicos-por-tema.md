# 2026-12-28 · Agua, vías, combustible, medicinas, precios y protestas, sin cuenta

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las vistas de agua y vías ya estaban aprobadas en «Detalle», pero solo se veían con cuenta. Se acordó abrir seis temas en «Datos públicos». Electricidad va después | El acuerdo, en el PR 293 |
| R1 | Meta: una persona sin cuenta ve lo mismo que «Detalle», con la fecha de cada fuente. Lo interno y lo anotado a mano no salen | `tablero_publico.test.mjs` |
| R2 | El documento externo solo se leía con cuenta. El sitio se publica dos veces al día: un archivo publicado dejaría los cortes de agua con hasta 12 horas de atraso | `cron` de `observatory.yml` |
| R3 | Rutas: un archivo en cada publicación (viejo), que el navegador lea las ramas de datos (la política de la página no lo permite) o una ruta que filtre el último documento. Elegida: la ruta (T232) | T232 |
| R4 | ¿Y si mañana se agrega una fuente que no debe verse? No sale: la lista dice qué entra, no qué se quita. ¿Y un campo nuevo? Tampoco: se copian solo los del contrato | «entrega solo las fuentes de la lista…» y «un campo que no está en el contrato no sale…» |
| R5 | Un módulo para los seis temas, con las piezas de «Detalle». La respuesta con el día real del 24 de diciembre pesa 87 kB | `tablero-temas.test.mjs`, `test_tablero_temas.py` |
| R6 | En el teléfono las tablas se salían hasta 94 px: ahora cada fila es una ficha. El botón «Mapa» también movía las pantallas con cuenta, que estaban detrás | `test_cada_subpestana_registrada_cumple_la_vara` |
| R7 | La revisión del PR 337 midió 10 ms al leer el documento entero la primera vez, que es todo lo que da Cloudflare por visita. Ahora el robot manda la parte pública ya hecha y la ruta la entrega sin interpretarla (T233). La lista se comprueba al recibirla | `tablero_publico.test.mjs`, `test_tablero_temas.py`, `test_tablero_robot.py` |

## 2026-12-28 · Unión con #293 y lo que quedó pendiente de su revisión

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R3 | `main` ya no separa lo público por el modo del sitio. «publico» sigue la misma regla que «externo»: vale el último documento de verdad, y un ejemplo solo en demostración | Las de `tablero_ingesta.test.mjs` y `tablero_tormentas.test.mjs` |
| R5 | La primera pantalla mide lo dibujado y se acomoda (`encaja.js`): se pasaba 15 px con los datos de esa tarde | `test_un_dia_con_textos_mas_largos_tambien_cabe_y_no_pierde_ningun_tema` |
| R6, revisión automática de #293 | En la sala, cada corte de agua que no entraba salía como un estado oficial. La ventana de «Indicadores» decía «En rojo, .» y, en el celular, un corte sin cifra decía «sin dato conexiones» | Las tres últimas de `tablero-cortes.test.mjs` |
| R6, revisión de #337 | «De cuándo son los datos» repetía el estado de cuando se armó el documento: con el robot detenido, una fuente vencida seguía «Al día». Ahora se calcula con la hora de quien mira | `si el robot se detiene, a los tres días…` |
| R6, revisión de #337 | Si solo fallaba el envío de la parte pública, nadie se enteraba. `salud` da sus horas y la vigilancia abre su aviso; antes del primer envío, no | `si solo falla el envío de la parte pública…` |
| R6, revisión de #337 | Cada cinco minutos se perdía el foco. No se redibuja lo que no cambió, y si cambió, el foco vuelve al mismo enlace o desplegable | `test_la_pestana_del_mapa_queda_en_la_direccion…` |
| R6, revisión de #344 | Con la tabla y la página del MTC caídas a la vez se perdían los tramos ya conocidos. Siguen con su fecha | `test_si_fallan_las_dos_siguen_los_tramos_del_reporte_guardado_con_su_fecha` |
| R8 | El equipo dueño abrió las páginas y «Cómo amaneció» con los datos públicos de las 15:54: caben a 1366 × 768, a 1920 × 1080 y en la sala | Sin prueba: es un informe |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T232 | 2026-12-28 | Los datos públicos por tema salen de una ruta de la API, `GET /api/tablero/publico`, y no de un archivo publicado | Si la base no responde, esas páginas dicen que no llegó el dato. Un archivo seguiría ahí, viejo | Los cortes cambian cada hora y el sitio se publica dos veces al día. La caché de un minuto evita que muchas visitas gasten lecturas de la base | Si la base llega a su límite diario, o si el sitio pasa a publicarse cada hora |
| T233 | 2026-12-28 | El robot arma la parte pública y la manda aparte; el tablero la rechaza entera si algo no debe verse | La lista de fuentes está en dos archivos. Si difieren, las páginas se quedan con el documento anterior | Una prueba falla si las listas difieren. Quitar solo lo que sobra escondería el error del robot | Si otra página pública necesita más fuentes |
