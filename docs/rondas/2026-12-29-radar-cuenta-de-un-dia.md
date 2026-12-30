# 2026-12-29 · Cómo le fue un día al pronóstico de radar

El propietario prendió el pronóstico de Piura por un día y pidió ver cómo le fue. El examen que había junta un mes y necesita 8 días de lluvia para dar una nota.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con un día no hay nota posible. Sí hay una cuenta: cuántos lugares anunció, en cuántos llovió, y cuántos habría acertado sin mover la lluvia | Sin prueba: razonamiento |
| R1 | El programa de la Mac no guarda lo que envía. Se rehace con las imágenes guardadas y el mismo cálculo; las horas a las que de verdad salió se anotan aparte | Sin prueba: lectura |
| R2 y R3 | Contra el satélite, cada 10 minutos y con otra resolución, o contra el mismo radar. Se cuenta contra el radar, que es lo que se movió. Lo que eso no ve es un eco que no sea lluvia: para eso está `radar_ecos.py` | Abajo |
| R4 | Con la Mac dormida no se sabe qué pasó: esos ratos no cuentan ni como acierto ni como error. Lo que se anunció antes de prenderlo tampoco entra | `test_con_la_computadora_dormida_no_se_inventa_lo_que_paso`, `test_solo_cuenta_lo_de_ese_rato` |
| R5 y R6 | `radar_dia.py`, con las reglas de `radar_examen.py` para saber qué se vio. Se cuenta en las capitales de distrito, que es lo que lista la página | `test_radar_dia.py` |
| R7 | Lluvias inventadas de las que se sabe la respuesta: si cruzan, moverlas acierta más; si no se mueven, igual; si se apagan, lo anunciado es error. Con seis cambios a propósito en el código (no mover, no cortar por la hora, dar por seco lo que no se vio…) falla al menos una prueba, y sin cambiar nada pasan todas | `test_radar_dia.py` |
| R8 | Falta correrlo con el día de verdad | Pendiente |

Ninguna compensación nueva.
