# 2026-12-30 · Combustibles, GLP, gas natural y electricidad, cada uno por su lado

**Pedido.** Que «Servicios esenciales» se pueda abrir y diga qué falta, dónde y por qué, con la fecha de cada dato. Primero las fuentes y su lector; la vista, cuando se acuerde su lugar.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Los cortes de luz y las vías ya se leen. De combustibles y gas solo había un conteo de declaratorias, sin separar el producto. Los precios son de la #501 y la luz en grande, de la #502: no se repiten | Sin prueba: es lectura del código y de las PR abiertas |
| R1 | Meta: por producto, qué emergencia rige, desde cuándo, dónde, por qué y cómo fue cada día. Ninguna fuente pública hallada cuenta grifos sin producto | `test_cada_producto_con_su_emergencia_su_lugar_y_su_causa` |
| R2 | Se leyeron a mano las 25 normas archivadas. Una rige el día después de salir; otra termina una emergencia que la búsqueda no trae; una cubre dos productos y su resumen dice uno | `test_el_gas_natural_dia_por_dia` |
| R3 | Rutas comparadas: filas nuevas (saldrían en pantallas que no las esperan), un archivo aparte (otro vigilante, y menos lecturas al día), armarlo en el navegador (sin historia) o una clave opcional en la fila que ya existe. Se eligió la última: pesa 2 kB y ninguna pantalla cambia | `test_va_en_el_documento_sin_agregar_filas_y_no_sale_en_el_publico` |
| R4 | Equipo rojo: búsqueda caída, 72 horas sin leer, título o texto renombrado, fechas rotas, lugar desconocido, norma anunciada, retroactiva o sin su comienzo | `test_si_una_respuesta_cambia_de_forma_no_se_calla` |
| R5 | El lector, el contrato y su lugar en la corrida | `test_tablero_abasto.py` |
| R6 | Simular la fuente mostró una falla callada en `ext_gobpe`, que usan cinco lectores: si gob.pe renombraba el texto de sus entradas, el MINEM parecía no tener ninguna emergencia. Se corrigió ahí, para los cinco | `test_si_una_respuesta_cambia_de_forma_no_se_calla` |
| R7 | Trece daños a propósito en el código: los trece hacen fallar alguna prueba, y la copia sin tocar pasa. Tres funciones pasaban el techo de 10 y se dividieron | `test_en_setiembre_se_ven_la_de_todo_el_pais_y_la_terminada_un_dia_antes`, entre otras |
| R8 | Las fuentes, la maqueta y lo que no se pudo comprobar, en `docs/tablero/servicios-esenciales.md` | Sin prueba: es documentación |

## Qué se eligió y qué cuesta

| N.º | Decisión | Qué cuesta |
|---|---|---|
| T940 | Combustibles y GLP dicen «s/d», y no un cero de emergencias | La vista tendrá dos servicios sin número grande |
| T941 | Las emergencias preventivas no cuentan en la serie | Quien quiera verlas las tiene en la lista, no en las barras |
| T942 | Un día sin la norma que empezó la emergencia queda sin dato | La serie del gas natural tiene un hueco de nueve días en diciembre |
| T943 | La causa se reconoce con dos frases conocidas, las cisternas y los puertos cerrados | Otras causas saldrán sin decir hasta agregarlas |
| T944 | De las notas se muestra el título, sin decidir si es escasez | La persona tiene que leerlo |
| T945 | Dos pedidos más a gob.pe en cada corrida | Unos segundos. Si no hay tiempo, se dice qué faltó |

**Queda.** Acordar el lugar de la vista. Y una norma que sale un día y rige al siguiente todavía cuenta desde que sale en la cifra «Emergencias abiertas» que ya existe: aquí no se tocó.
