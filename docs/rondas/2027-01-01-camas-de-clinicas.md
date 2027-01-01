# 2027-01-01 · Las camas de las clínicas privadas

**Pedido.** Seguir buscando cuántas camas tienen las clínicas y, si hay una fuente, sumarla al tablero.

**Qué entra.** La fuente `clinicas-camas`: las camas que informaron los establecimientos privados el último mes publicado, del país y de cada departamento. En noviembre de 2026, 6 868 camas en 317
establecimientos. La tarjeta que la muestra va en otro cambio.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La ronda de las camas de EsSalud dejó la cuenta de 2020 como la última legible. El portal de datos de SUSALUD tiene una por mes, y solo responde en el Perú | `test_suma_las_camas_de_los_privados_sin_los_dos_de_essalud` |
| R1 | Meta: las camas instaladas del último mes, con su mes y cuántos establecimientos informaron. Roles: DOM, DSV, QRE, ARC | `test_suma_las_camas_de_los_privados_sin_los_dos_de_essalud` |
| R2 | Desde una computadora en el Perú se abrieron los recursos de salud, la producción en hospitalización, el F500.2 y el RENIPRESS de ese portal | `test_el_mes_con_cero_delante_es_el_mismo` |
| R3 | Rutas, abajo | `test_el_registro_le_dice_al_equipo_del_peru_que_baje_el_ultimo_mes` |
| R4 | Objeciones, abajo | `test_un_archivo_que_cambio_no_da_camas` |
| R5 | `ext_clinicas.py`, con su ritmo, su ficha en el catálogo y su entrada en el registro | `test_el_robot_la_lee` |
| R6 | Leídos los 15 meses de septiembre de 2025 a noviembre de 2026: entre 6 423 y 7 156 camas. El diccionario las define como «camas hospitalarias habilitadas». 17 cambios puestos a propósito. Uno, no mirar el total de filas, no lo veía ninguna prueba: hoy sí. La suma por departamento da el total del archivo entero, 7 267 en 319, con Barton y Kaelin | `test_un_archivo_que_cambio_no_da_camas` |
| R7 | Si un mes no llega o no se entiende, sigue el anterior con su mes y se avisa | `test_el_archivo_se_baja_una_vez_y_si_falla_sigue_el_mes_anterior` |
| R7 | Si el recolector conservó la copia de otra noche, también se avisa. Lo vio la revisión automática del cambio | `test_si_el_recolector_conservo_una_copia_de_otra_noche_se_avisa` |
| R8 | Este registro. Sin revisar por DOM, DSV, QRE ni ARC | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Programar la descarga en el recolector del Perú | Obliga a actualizar ese equipo |
| Una copia puesta a mano cada mes | Se olvida, y nadie lo nota |
| **Una regla del registro que ese equipo ya sabe seguir** | Elegida: de la página toma el archivo del mes mayor. Empieza sola cuando el sondeo confirma que el portal no responde fuera |

1. Se cuentan dos veces las camas de Barton y Kaelin. Fixed: EsSalud ya las cuenta. `test_los_dos_que_no_cuentan_estan_en_el_libro_de_essalud`.
2. Un error de tipeo cambia el total: una clínica informó 220 601 camas. Fixed: con más de 300 no se cuenta y se avisa. `test_una_cantidad_imposible_no_se_cuenta_y_se_avisa`. Uno más chico pasa: Trade-off T1893.
3. Se leen como camas libres. Fixed: no llevan denominador ni color, y su ficha dice que son las instaladas.
4. Se usa la hospitalización (D1) para decir qué tan llenas están. Rejected: en noviembre solo 83 clínicas, con 2 148 camas
   de 6 868, traen camas, días-cama y estancias que cuadran entre sí; ahí la ocupación media del mes fue 56 %. Del resto no
   se sabe, y ninguna da las camas libres de hoy.
5. En 2027 la página es otra. Trade-off T1894.
6. El archivo trae «NE_0001» y «NE_0002» en vez de números, y el diccionario de SUSALUD no dice qué significan. Gap: esas filas cuentan como sin camas; en noviembre eran 4 privadas.

| N.º | Fecha | Qué se acepta | Qué cuesta | Por qué | Cuándo se revisa |
|---|---|---|---|---|---|
| T1893 | 2027-01-01 | Un error de hasta 300 camas en una clínica entra en la suma | En un departamento chico se nota | No hay con qué saber si una clínica creció o se equivocó | Si un departamento salta de un mes a otro |
| T1894 | 2027-01-01 | La página de 2027 se agrega a mano cuando exista | Sin ella, diciembre de 2026 sería el último mes, y desde mediados de marzo saldría «atrasado» | No se sabe todavía qué dirección tendrá | A fines de febrero de 2027 |
