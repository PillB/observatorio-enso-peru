# 2027-01-01 · Las cuentas de GLP se guardan cada noche, del Excel que ya se baja

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El 30 y el 31 de diciembre se perdieron: el Excel solo trae el último registro de cada grifo, y nadie guardó una copia. El mismo día 1, la lista diaria de OSINERGMIN quedó vacía a las 7:25. Lo que ya falló aquí y vuelve a tocar: un archivo vacío leído como cero, un archivo dañado que se pisó, y un robot que se detuvo sin que nadie lo notara | `test_un_archivo_que_no_es_el_excel_no_guarda_nada_y_la_rama_sigue` |
| R1 | El propietario pidió preparar el borrador, «robusto, con los casos raros y las fallas previstas». Papeles: DOM, DSV, PRL, QRE, SEC. Queda hecho si cada falla de la tabla de abajo tiene una prueba y los precios nunca dependen de esto | La tabla de fallas |
| R2 | El reloj del Excel es el de Lima: un archivo bajado a las 11:28 traía registros hasta las 10:59. Se rehace cada hora en punto: las cuatro lecturas que tenemos terminan a las 9:00:06, 9:59:47, 10:59 y 12:00:07. Por eso la mejor hora es poco después de la medianoche, y no antes | `test_17_21_una_copia_es_de_la_noche_mas_cercana_tambien_en_ano_nuevo_y_bisiesto` |
| R3 | Otros caminos: guardar el Excel entero (trae RUC y direcciones), un flujo nuevo en GitHub (sería otro pedido a OSINERGMIN), o sumarlo a las cuentas que salen de la lista diaria (otro archivo, otra máquina y otra rama: si esa lista se vacía, como hoy, caen las dos). Se eligió contar dentro del script que ya baja el Excel | `test_31_los_precios_suben_igual_falle_o_no_la_cuenta`: los mismos dos pedidos |
| R4 | Las objeciones, abajo | Las pruebas que se nombran |
| R5 | La cuenta en un módulo sin red ni archivos; leer, esperar y subir en otro; un vigilante propio; un interruptor. El commit se arma sin tocar la copia de trabajo, encima del que se leyó y sin forzar | `test_una_noche_sube_con_su_padre_y_sin_tocar_los_precios_ni_la_copia_de_trabajo` |
| R6 | Las pruebas encontraron cuatro fallas del programa antes de subirlo: un interruptor con una lista lo tumbaba; si git se colgaba, la limpieza tapaba el motivo; una noche apartada por un salto de verdad no volvía a entrar nunca; y una hora guardada en el año 1 lo tumbaba en vez de tomarse por dañada. Después se rompió el programa a propósito de 101 maneras. Las pruebas no vieron 10; se agregaron las que faltaban y ahora las ven todas | `test_34_un_interruptor_que_no_se_entiende_no_se_toma_por_encendido`, `test_31_git_colgado_se_corta_solo`, `test_19_un_salto_espera_y_entra_solo_cuando_el_numero_nuevo_se_confirma`, `test_26_29_solo_pasan_fechas_codigos_y_cuentas` |
| R7 | Se simularon grifos inventados con su historia entera, que el Excel no tiene, y se comparó cada día rehecho con la verdad: la copia de la medianoche da el número exacto, y las de una, dos y tres noches después dan un rango que siempre lo contiene | `test_20_el_rango_de_un_dia_rehecho_siempre_contiene_la_verdad` |
| R8 | Falta la primera corrida con el archivo de verdad, y decidir qué computadora corre el script a las 0:20. Volver atrás: `{"activo": false}` en `config/glp-noche.json`, o recuperar la última copia buena como dice la guía | `test_lo_danado_no_se_pisa_y_la_vuelta_atras_de_la_guia_lo_recupera` |

## Lo que puede fallar

La lista se escribió antes que el programa. El número está en el nombre de cada prueba.

| N.º | Qué puede fallar | Qué pasa |
|---|---|---|
| 1, 2, 3 | Archivo vacío, cortado, o una página web en su lugar | No se guarda nada, nunca un cero. Los precios siguen |
| 4 | OSINERGMIN se niega (403) | El script se detiene donde siempre. Ni se cuenta ni se pide otra vez |
| 5, 22 | El mismo archivo durante días, o una corrida doble | No inventa una noche ni hace otro commit. El vigilante avisa por la fecha |
| 6 | Fechas futuras, un reloj que pasa a UTC, o la máquina con la hora atrasada | Se rechaza y dice por qué |
| 7 | Una sola fila con fecha futura | Queda fuera y se cuenta. La noche no se mueve |
| 8 | Un archivo que retrocede | Llena su propia noche. No toca las otras ni una copia mejor |
| 9 | Una columna cambia de nombre o falta | Se rechaza y la nombra |
| 10 | Columnas en otro orden, o sin la del precio | Las mismas cuentas |
| 11 | El GLP cambia de nombre | Se rechaza: muy pocos grifos |
| 12 | Una provincia cambia de nombre | Hasta 2 % de los grifos, solo en el total del país. Más, se rechaza |
| 13 | Un grifo repetido, o mudado de provincia | Cuenta una vez, por su registro más nuevo |
| 14 | Cambian los códigos de los grifos | Las mismas cuentas: no se guardan |
| 15 | Filas incompletas o fechas escritas de otra forma | Hasta 1 %, fuera y contadas. Más, se rechaza |
| 16 | Domingos y feriados | Se guardan como son. La cuenta no juzga: al lado está el total del país para comparar. Sin prueba: no hay código que los trate |
| 17 | Año nuevo y 29 de febrero | Las noches siguen de largo |
| 18 | El Excel empieza de cero en enero | Se rechaza: muy pocos grifos. Lo guardado queda |
| 19 | El total de grifos salta más de 20 % | La noche espera. Si el número nuevo sigue más de siete días, entra solo con las que esperaban |
| 20 | Una noche sin copia | Un hueco, nunca un cero. Se rehace con las siguientes, marcado como estimado |
| 21 | Una corrida tarde, o varias en un día | Queda una por noche, la más cercana a la medianoche, y dice si le faltaban horas |
| 23 | Dos máquinas escriben a la vez | Quedan las dos noches |
| 24 | Sin red, o la rama no existe | La noche espera en la máquina y va con la siguiente. No crea la rama |
| 25 | Se corta a la mitad | La rama queda como estaba o completa. Probado cortando cada paso |
| 26, 33 | Lo guardado está dañado, o alguien lo borró | No se pisa ni se empieza de cero. El vigilante avisa |
| 27 | Una copia que espera está dañada | Se aparta y se dice. Las otras suben |
| 28 | Años de historia | 400 noches, menos de 2 MB |
| 29 | Un nombre, RUC, dirección o código de grifo | No cabe: solo pasan fechas, códigos de provincia y cuentas. Tampoco en los mensajes |
| 30 | Alguien ve enero antes de juzgarlo | Nada sube hasta el 15 de febrero, y la pantalla no dice provincias |
| 31 | La cuenta falla o git se cuelga | Los precios suben igual. Cada paso de git se corta al minuto |
| 32 | Deja de correr y nadie lo nota | Aviso a las 72 horas. Se cierra solo |
| 34 | Hay que apagarla | Un interruptor. No borra nada, no avisa, y al encender continúa |

## Decision red team

1. Una provincia callada se lee como falta de gas. Fixed: no sale en ninguna pantalla ni entra en la regla; el archivo y la guía dicen que son registros de precio (`test_la_guia_dice_lo_mismo_que_el_programa`).
2. El número rehecho se toma por exacto. Fixed: lleva `"estimado": true`, un mínimo y un máximo, y la hora hasta la que llega el archivo (`test_20_el_rango_de_un_dia_rehecho_siempre_contiene_la_verdad`, `test_21_si_al_dia_le_faltaban_horas_lo_dice`).
3. Las cuentas de una provincia chica señalan a un negocio. Fixed: con menos de 12 grifos van solo en el total (`test_cuenta_por_provincia_hace_cuantos_dias_registro_cada_uno`).
4. Un error aquí deja al sitio sin precios. Fixed: el script sigue, falle como falle (`test_31_los_precios_suben_igual_falle_o_no_la_cuenta`).
5. El límite de 20 % esconde una crisis. Fixed: el total cuenta grifos inscritos, hayan callado o no; una crisis los cambia de columna y no del total (`test_cuenta_por_provincia_hace_cuantos_dias_registro_cada_uno`).
6. Si nadie corre el script de noche, todo esto no guarda nada. Gap: el vigilante avisa cuando se detiene, no cuando nunca empezó. Trade-off T943.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T935 | 2027-01-01 | Las cuentas van en `data-combustibles`, al lado de los precios, y no en una rama propia | Dos programas escriben en la misma rama. Si alguien la fuerza, la historia se pierde | No pide otro permiso ni otra rama; el script suma un commit y vuelve a juntar si otro se adelantó | Si el flujo de n8n cambia su forma de subir |
| T936 | 2027-01-01 | Hasta el 15 de febrero las copias quedan solo en la máquina que las hizo | Si esa máquina falla en enero, esas noches se pierden | Enero se juzga a ciegas, y este repositorio es público | El 15 de febrero de 2027 |
| T937 | 2027-01-01 | Se cuentan todos los grifos con un registro en 30 días, no solo los habituales | No da la misma cifra que la regla de la señal: incluye a los que registran de vez en cuando | Saber quién es habitual pide seguir a cada grifo 28 días, y aquí no se guarda ninguno | Si se quiere usar para algo más que rehacer un día |
| T938 | 2027-01-01 | Un total que salta más de 20 % espera una semana | Si el cambio era de verdad, la rama se atrasa siete días; no se pierde ninguna noche | Un archivo a medias es más probable que un cambio así de un día para otro | Si ocurre |
| T943 | 2027-01-01 | Este cambio no instala nada en ninguna computadora | Sin alguien que corra el script a las 0:20 no hay cuentas, y el vigilante no puede avisar de lo que nunca empezó | Instalar en una computadora es decisión de su dueño. El flujo de n8n es del colega | Al decidir quién lo corre |
| T944 | 2027-01-01 | Las provincias con menos de 12 grifos solo van en el total | De ellas no se puede rehacer ningún día | La cuenta señalaría a un negocio, y la regla tampoco las juzga | No se revisa |
| T945 | 2027-01-01 | No se junta con las cuentas que saldrán de la lista diaria | Dos archivos parecidos en dos ramas | Salen de archivos distintos, en máquinas distintas: si uno se vacía, queda el otro. Esa cuenta es exacta y esta no | En febrero de 2028 |

Not reviewed by DOM, DSV, PRL, QRE, SEC.
