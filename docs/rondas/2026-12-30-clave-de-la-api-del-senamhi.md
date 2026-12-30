# 2026-12-30 · El recolector del Perú guarda lo que da la API del SENAMHI con clave

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El SENAMHI aprobó la cuenta el 29 de diciembre. Desde el 23 el sitio sabe leer sus avisos meteorológicos con clave, pero en GitHub Actions, que cambia de dirección en cada corrida: la API contestaría 403. El 29 SONICS no traía el día de hoy | `test_a_failing_api_says_why` |
| R1 | Meta: guardar cada noche respuestas reales de lo que hoy se deduce o falta, sin tocar ninguna fuente que ya funciona. Listo cuando el recolector las suba y la clave no salga del equipo. Puerta G3a: roles PSE y ADV | `test_el_recolector_sube_las_respuestas_y_nunca_la_clave`, `test_el_recolector_sin_clave_queda_como_antes` |
| R2 | Guía 1.4.0 de la API (`servicios.senamhi.gob.pe/api/management/catalog`) y manual de la plataforma, leídos desde el Perú el 29 de diciembre: 30 rutas, una consulta por segundo, 401, 403 y 429 con su motivo. No hay caudal de modelo: no reemplaza a SONICS. El formulario de registro que se ve hoy no pide direcciones IP y el manual no dice dónde cambiarlas | Los ejemplos de la guía son los datos de `test_senamhi_copia.py` |
| R3 | GitHub Actions y Cloudflare: sin dirección fija. n8n: es de otra persona, y la clave no se comparte. Google Cloud con dirección fija: cuesta y hay que registrarla. Elegida: el equipo del recolector, que ya corre cada noche en el Perú y guarda ahí otra clave | `test_si_la_cuenta_no_tiene_paso_no_se_gastan_mas_consultas_ni_se_guarda_la_respuesta` |
| R4 | Cinco formas de fallar, abajo | Abajo |
| R5 | `enso/senamhi_copia.py`, `tools/senamhi_clave.py` y tres líneas en el recolector | `test_con_clave_guarda_cada_ruta_y_el_detalle_de_cada_rio_en_aviso` |
| R6 | Ocho cambios puestos a propósito, uno por uno: seguir redirecciones, no cortar con 403, guardar lo que repite la clave, no mirar el sobre, quitar la pausa, quitar el tope de ríos, no tapar la clave en el registro y guardar una clave rechazada. Las pruebas notaron los ocho | `test_la_clave_no_viaja_a_otro_servidor`, `test_no_pasa_de_una_consulta_por_segundo_ni_de_cuarenta_rios` |
| R6, segunda | La revisión automática del PR halló dos fallas: un `Location` que `httpx` no puede armar cortaba la corrida entera antes de subir nada, y los pedidos no pasaban por `Robots.allowed` ni esperaban el `Crawl-delay`. La clave de verdad contestó 200 desde la Mac del propietario | `test_un_location_que_httpx_no_puede_armar_no_corta_la_corrida`, `test_espera_lo_que_pide_el_servidor_y_una_verificacion_lo_detiene` |
| R7 | Si la API cambia de forma, pide otra clave o cambia la dirección del equipo, la entrada de esa noche dice el código y el sitio sigue igual, porque todavía no la lee | `test_un_error_del_servicio_no_impide_leer_lo_demas`, `test_se_detiene_al_acabarse_el_plazo_y_con_el_servidor_caido` |
| R8 | El recolector entero no se probó con la clave de verdad: la pone el propietario en su equipo. Falta comparar la copia con las fuentes de hoy y, si coincide, leer de ella el fin de cada aviso de río. No lo revisó ningún otro rol | Sin prueba: es un informe |

## Decision red team

Decisión: la clave vive en el equipo del recolector y la copia es nocturna.

1. La clave viaja a otro servidor en una redirección, porque `httpx` solo quita la cabecera `Authorization`. Fixed: no se sigue ninguna, `test_la_clave_no_viaja_a_otro_servidor`.
2. La respuesta del 403 trae la dirección de la casa y se publica en `data-peru`. Fixed: de lo que no es 200 solo queda el código, `test_si_la_cuenta_no_tiene_paso_no_se_gastan_mas_consultas_ni_se_guarda_la_respuesta`.
3. El proveedor de internet cambia la dirección y la clave deja de valer. Trade-off T606: se ve en el código 403 de la copia y el sitio no depende de ella.
4. Un aviso de río cambia varias veces al día y la copia es de las 21:00. Trade-off T607.
5. La guía dice una cosa y la API contesta otra. Fixed: solo se guarda lo que trae el sobre de la guía, `test_no_se_guarda_lo_que_repite_la_clave_ni_lo_que_no_es_el_sobre`, y ningún lector del sitio la usa todavía.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T606 | 2026-12-30 | La clave se usa desde una conexión de casa, cuya dirección puede cambiar | Las noches con otra dirección no hay copia de la API | El sitio no depende de ella, y las otras máquinas no tienen dirección fija o son de otra persona | Si el sitio empieza a leerla |
| T607 | 2026-12-30 | La copia es una por noche, con la corrida que ya existe | No sirve para avisos que duran horas | Primero hay que ver respuestas reales; una tarea cada hora gastaría unas 200 consultas de las 1.000 del día | Al comparar la primera semana de copias |
