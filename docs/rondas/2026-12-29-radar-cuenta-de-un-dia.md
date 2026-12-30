# 2026-12-29 · Cómo le fue un día al pronóstico de radar

El propietario prendió el pronóstico de Piura por un día y pidió ver cómo le fue. El examen que había junta un mes y necesita 8 días de lluvia para dar una nota.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con un día no hay nota posible. Sí hay una cuenta: cuántos lugares anunció, en cuántos llovió, y cuántos habría acertado sin mover la lluvia | Sin prueba: razonamiento |
| R1 | El programa de la Mac no guarda lo que envía. Se rehace con las imágenes guardadas y el mismo cálculo. La primera versión usaba todas; en el ensayo en la Mac, 17 de 69 habían llegado más de 25 minutos tarde, casi todas recuperadas a la tarde: juzgaba pronósticos que nadie vio. Ahora cada uno se rehace solo con las que ya habían llegado, y sale cuando salió de verdad | `test_solo_usa_lo_que_ya_habia_llegado`, `test_el_movimiento_se_mide_solo_con_las_que_habia`, `test_dos_que_llegan_juntas_son_un_solo_pronostico_con_la_mas_nueva` |
| R2 y R3 | Contra el satélite, cada 10 minutos y con otra resolución, o contra el mismo radar. Se cuenta contra el radar, que es lo que se movió. Lo que eso no ve es un eco que no sea lluvia: para eso está `radar_ecos.py` | Abajo |
| R4 | Con la Mac dormida no se sabe qué pasó: esos ratos no cuentan ni como acierto ni como error, y se dice cuánto duraron. Una imagen que llega 70 minutos tarde no acierta lo que ya pasó. Lo que se anunció antes de prenderlo tampoco entra | `test_con_la_computadora_dormida_no_se_inventa_lo_que_paso`, `test_una_imagen_que_llega_tarde_no_acierta_lo_que_ya_paso`, `test_lo_que_llego_antes_que_la_imagen_no_cuenta_como_llegada`, `test_solo_cuenta_lo_de_ese_rato` |
| R4, después de la revisión | Qué ecos son cerros se decidía con todas las imágenes leídas, también las del rato que se juzga: una lluvia de muchas horas en el mismo sitio habría desaparecido de lo anunciado y de lo que pasó. Ahora solo con las de antes, hasta 7 días (ese día había cuatro y medio), y con menos de 24 horas se dice y no se cuenta. Y con un índice rehecho no se sabe cuándo llegó cada imagen: esas dicen qué pasó, no dan pronósticos y se cuentan aparte. `radar_examen.py` sigue mirando todo junto: con un mes, una lluvia tendría que durar 12 días para pasar por cerro | `test_una_lluvia_que_dura_no_pasa_por_cerro_en_el_dia_que_se_cuenta`, `test_lo_que_es_cerro_se_sabe_solo_con_lo_de_antes_del_rato`, `test_un_indice_rehecho_no_inventa_cuando_llego_cada_imagen`, `test_de_una_sin_hora_de_llegada_no_sale_pronostico_pero_dice_que_paso` |
| R5 y R6 | `radar_dia.py`, con las reglas de `radar_examen.py` para saber qué se vio. Se cuenta en las capitales de distrito, que es lo que lista la página | `test_radar_dia.py` |
| R7 | Lluvias inventadas de las que se sabe la respuesta: si cruzan, moverlas acierta más; si no se mueven, igual; si se apagan, lo anunciado es error. Con dieciséis cambios a propósito en el código falla al menos una prueba, y sin cambiar nada pasan todas. Tres pasaban al principio, y se corrigieron las pruebas | `test_radar_dia.py` |
| R8 | Corrido en la Mac del propietario con las 22 horas del 29 y 30 de diciembre: 149 segundos con dos procesos, sin atrasar a los otros programas. Repetido después de la revisión, en 177 segundos: los mismos números. Abajo | Sin prueba: medición |

## El primer día, Piura (R8)

99 pronósticos rehechos; en la página se vieron 100, porque los dos primeros se juntan. Nunca faltó uno vigente. El 13 % del tiempo la imagen tenía más de 45 minutos. Ocho ratos de más de 20 minutos sin uno nuevo: dos
por la tapa cerrada, y seis entre la 1 y las 8 de la mañana en que el SENAMHI no tenía ninguna imagen más nueva.

| Lluvia de 1 mm/h o más | 30 minutos | 1 hora | 1 hora y media | 2 horas |
|---|---|---|---|---|
| De lo que marcó, llovió | 88 % | 84 % | 83 % | 83 % |
| Lo mismo, dejándola quieta | 88 % | 84 % | 82 % | 79 % |
| De lo que llovió, lo había marcado | 61 % | 54 % | 52 % | 47 % |
| Lo mismo, dejándola quieta | 59 % | 52 % | 46 % | 40 % |

- Mover la lluvia ayuda, y más cuanto más lejos. Con lluvia de 5 mm/h o más no ayudó: dejarla quieta marcó un poco más de lo que llovió en las cuatro ventanas.
- **Lo que no hace es anunciar lluvia nueva.** Llegó a un lugar seco 555 veces y lo había dicho 71. De las 90 que anunció llegaron 71, con 35 minutos de error en la mitad de los casos. Es lo esperable de un
  método que solo mueve lo que ya ve, y es lo que hay que mejorar.
- Dos pronósticos cuentan como puestos al llegar la imagen y salieron más tarde, el de las 18:00 y el de las 8:50: la cuenta no conoce la hora del envío.
- Es un día, y una misma lluvia entra en muchos pronósticos. No es una nota.

## Dos semanas más, y que terminen solas

El propietario eligió dos semanas más, hasta el 13 de enero, y preguntó si aguanta un reinicio.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R1 | El primer día lo sacó un guion suelto que esperaba la hora: un reinicio lo habría borrado y el pronóstico habría seguido sin permiso | Sin prueba: razonamiento |
| R4 y R5 | La fecha va en el archivo de la tarea, que es lo que macOS carga al iniciar sesión. En `estado.json` se perdería si se daña, y el programa seguiría enviando | `test_con_el_estado_danado_la_fecha_no_se_olvida` |
| R6 | Pasada la hora no envía, avisa al que baja imágenes, borra su archivo y recién al final saca su tarea, porque ahí macOS lo corta | `test_pasada_la_hora_no_envia_nada_mas_y_se_quita_aunque_haya_estado_apagada`, `test_si_macos_la_corta_al_quitarse_ya_no_queda_nada_por_hacer` |
| R7 | Con `launchd` de verdad, en una máquina de GitHub: vuelve al cargarse otra vez, y después de quitarse no. Un reinicio completo de la Mac del propietario sigue sin verse | `test_en_macos_de_verdad_vuelve_al_iniciar_sesion_y_despues_de_quitarse_no` |

De paso, cada envío queda anotado con su hora. La cuenta de las dos semanas podrá usar cuándo salió cada pronóstico y no cuándo llegó la imagen (`test_cada_envio_queda_anotado_con_su_hora`).

Ninguna compensación nueva.
