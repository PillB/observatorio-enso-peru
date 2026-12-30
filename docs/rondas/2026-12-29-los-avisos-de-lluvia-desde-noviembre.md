# 2026-12-29 · Los avisos de lluvia desde noviembre

El Tablero solo decía qué avisos de lluvia rigen hoy. Ahora la fila `avisos-lluvia:PE` trae también cuántos empezaron cada día desde el 1 de noviembre
y qué días hubo alguno en rojo.

| Del 1/11 al 28/12 de 2026 | Desde el 1/11 | 28 días | 7 días |
|---|---|---|---|
| Avisos de lluvia que empezaron | 41 | 22 | 6 |
| Días con algún aviso rojo | 44 | 25 | 5 |

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Pedido del otro equipo: recuperar los avisos desde el 1 de noviembre, contando cada uno una vez | Los avisos 441 a 544 de 2026 |
| R1 | Meta: decir cuánto llovió de aviso en la temporada sin contar tres veces uno de tres días. Roles: DOM, QRE, UXA | Las de R5 |
| R2 | Se leyeron los 104 una vez, con pausas. En naranja o rojo hubo 57 de 58 días: no distingue nada. En rojo, 44 | `test_desde_noviembre_hubo_41_avisos_y_44_dias_en_rojo` |
| R3 | Rutas: sumar los vigentes de cada día, leer los 104 en cada corrida, o guardar un resumen. **Elegida:** el resumen | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_avisos_dias.py` anota cada aviso con su día de inicio y sus días en rojo | `test_un_aviso_cuenta_el_dia_en_que_empieza_y_cada_dia_que_estuvo_en_rojo`, `test_dos_avisos_en_rojo_el_mismo_dia_son_un_dia_y_la_cuenta_termina_ayer` |
| R6 | El código 7 es friaje y se contaba como lluvia. El [8 de noviembre](https://ahora.com.pe/nacional/senamhi-decimoquinto-friaje-selva-noviembre) llegó uno a la selva: son los avisos 459 y 460 | `test_un_friaje_no_es_un_aviso_de_lluvia` |
| R7 | La cuenta se hizo de dos maneras, por los niveles de cada mapa y por los distritos que pintaba cada hora, y da lo mismo | `test_desde_noviembre_hubo_41_avisos_y_44_dias_en_rojo` |
| R7 | Revisión automática del PR: una falla a mitad de la lectura perdía avisos, y con la memoria perdida los no leídos salían como cero. Las dos eran ciertas | `test_un_aviso_leido_antes_de_una_falla_no_se_pierde_de_la_cuenta`, `test_sin_memoria_en_enero_no_hay_cuenta_hasta_leer_los_que_faltan` |
| R7 | Lo halló pillb1: el límite de la referencia decía 544 y el archivo termina en el 541. Ahora sale del archivo | `test_lo_que_el_archivo_no_trae_despues_de_su_ultimo_numero_queda_pendiente` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. Un aviso cancelado o reemplazado infla la cuenta. Fixed: si el SENAMHI cerró todos sus días no cuenta, aunque ya se hubiera anotado (`test_un_aviso_cerrado_entero_no_cuenta_aunque_ya_se_hubiera_anotado`).
2. El robot deja de leer unos días. Fixed: cada aviso trae sus días, y al volver se leen los 15 números anteriores. Mientras tanto se dice cuántos
   días faltan (`test_si_la_lectura_falla_la_cuenta_queda_y_dice_cuantos_dias_le_faltan`).
3. Se pierde la memoria del robot. Fixed: relee los avisos que faltan, diez por corrida, y no da ninguna cuenta hasta tenerlos todos. Una falla ahí no toca
   los avisos de hoy (`test_mientras_falta_uno_la_cuenta_no_sale_y_los_avisos_de_hoy_si`).
4. No hay con qué comparar con 2025. Trade-off T536.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T535 | Una ampliación cuenta como otro aviso, porque lleva otro número | La cuenta de avisos sube sin que haya otra lluvia. Los días en rojo no cambian |
| T536 | No se compara con el año pasado | No se leyó 2025, y no se sabe si sus mapas tienen la misma forma |
| T537 | Con un solo aviso sin leer, la cuenta de la temporada no se actualiza | Si su mapa no se lee nunca, hay que agregarlo a mano. A cambio, un hueco no sale como un cero |
