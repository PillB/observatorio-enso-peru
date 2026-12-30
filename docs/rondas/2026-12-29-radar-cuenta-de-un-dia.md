# 2026-12-29 · Cómo le fue un día al pronóstico de radar

El propietario prendió el pronóstico de Piura por un día y pidió ver cómo le fue. El examen que había junta un mes y necesita 8 días de lluvia para dar una nota.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con un día no hay nota posible. Sí hay una cuenta: cuántos lugares anunció, en cuántos llovió, y cuántos habría acertado sin mover la lluvia | Sin prueba: razonamiento |
| R1 | El programa de la Mac no guarda lo que envía. Se rehace con las imágenes guardadas y el mismo cálculo. La primera versión usaba todas; en el ensayo en la Mac, 17 de 69 habían llegado más de 25 minutos tarde, casi todas recuperadas a la tarde: juzgaba pronósticos que nadie vio. Ahora cada uno se rehace solo con las que ya habían llegado, y sale cuando salió de verdad | `test_solo_usa_lo_que_ya_habia_llegado`, `test_el_movimiento_se_mide_solo_con_las_que_habia`, `test_dos_que_llegan_juntas_son_un_solo_pronostico_con_la_mas_nueva` |
| R2 y R3 | Contra el satélite, cada 10 minutos y con otra resolución, o contra el mismo radar. Se cuenta contra el radar, que es lo que se movió. Lo que eso no ve es un eco que no sea lluvia: para eso está `radar_ecos.py` | Abajo |
| R4 | Con la Mac dormida no se sabe qué pasó: esos ratos no cuentan ni como acierto ni como error, y se dice cuánto duraron. Una imagen que llega 70 minutos tarde no acierta lo que ya pasó. Lo que se anunció antes de prenderlo tampoco entra | `test_con_la_computadora_dormida_no_se_inventa_lo_que_paso`, `test_una_imagen_que_llega_tarde_no_acierta_lo_que_ya_paso`, `test_lo_que_llego_antes_que_la_imagen_no_cuenta_como_llegada`, `test_solo_cuenta_lo_de_ese_rato` |
| R5 y R6 | `radar_dia.py`, con las reglas de `radar_examen.py` para saber qué se vio. Se cuenta en las capitales de distrito, que es lo que lista la página | `test_radar_dia.py` |
| R7 | Lluvias inventadas de las que se sabe la respuesta: si cruzan, moverlas acierta más; si no se mueven, igual; si se apagan, lo anunciado es error. Con diez cambios a propósito en el código falla al menos una prueba, y sin cambiar nada pasan todas. Tres de los diez pasaban al principio, y se corrigieron las pruebas | `test_radar_dia.py` |
| R8 | Ensayo en la Mac del propietario con las primeras 10 horas: 105 segundos con dos procesos, sin atrasar a los otros programas. Falta correrlo con el día entero y la versión corregida | Pendiente |

Ninguna compensación nueva.
