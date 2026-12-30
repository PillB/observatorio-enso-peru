# 2026-12-30 · Las enfermedades, hasta hoy

«Hoy» mostraba en grande los casos de dengue del 13 al 19 de diciembre, y era 29. La lectura estaba al día, pero la tarjeta enseñaba solo la última
semana que ya se había completado. Nuestro equipo pidió ver lo último: lo que ya se tenía más lo nuevo, con confirmados y sospechosos.

| Dengue, leído el 29 de diciembre | Casos |
|---|---|
| Lo que salía en grande: semana del 13 al 19 | 22 231 |
| Lo que sale ahora: 1 de noviembre al 29 de diciembre | 125 296 |
| De esos, confirmados | 57 852 |
| De esos, probables | 67 444 |

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyó la sala del CDC el 29 de diciembre: el corte es el mismo que ya tenía el Tablero. El dengue sale por semana, no por día | Las cifras de arriba |
| R1 | Meta: que el número grande llegue al último corte, sin comparar una semana incompleta con una completa. Roles: DOM, QRE, privacidad | Las de R5 y R6 |
| R2 | La sala da confirmados y probables solo en su figura de tendencia. Los dos suman, semana por semana, lo mismo que la tabla | `test_si_no_suma_lo_de_la_tabla_no_se_separa` |
| R3 | Rutas: la semana en curso sola, la suma de las semanas ya guardadas, o la suma hasta el corte. **Elegida:** la suma hasta el corte | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_a_hoy.py` y `a-hoy.js`. Una consulta más dentro de la misma sesión del CDC, una vez por corte. Si falla, la lectura sigue | `test_suma_todo_hasta_el_corte_y_separa_los_confirmados`, `test_si_la_figura_falla_la_lectura_sigue` |
| R5 | Diarreas, neumonía y respiratorias suman también la semana que su sala ya publicó y todavía se completa | `las de cada semana suman lo que va de la última, solo si es la que sigue` |
| R6 | El color y los porcentajes no cambian con este total | `el cambio sigue siendo entre semanas completas, aunque la suma llegue hasta hoy` |
| R6 | En enero la sala solo trae el año nuevo: diciembre sale de la memoria | `test_en_enero_sigue_sumando_diciembre`, `en enero, la cuenta que llega a diciembre no salta de año` |
| R7 | La tarjeta entra en 1366×768, 1366×600, 1536×730, 1920×1080 y la sala. Con la letra ancha de la CI, «Hoy» se pasaba 38 px y ahora 32 | `test_con_lo_que_va_hasta_hoy_la_pantalla_entra` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. ¿Y si alguien lee el total como los casos de hoy? Fixed: debajo dice «1 nov–29 dic; parcial» y, aparte, la última semana cerrada con sus días.
2. ¿Una flecha de la semana al lado de un total que solo sube? Fixed: en «Hoy» no hay flecha; el cambio va escrito con su fecha.
3. ¿Se puede saber cuántos hubo en una semana de 1 a 4 personas, restando? Fixed: si la semana en curso tiene de 1 a 4, la suma llega al sábado anterior
   (`test_sin_la_semana_en_curso_o_con_menos_de_5_llega_al_sabado`). Los confirmados no se publican semana por semana, salvo la cerrada.
4. ¿Y si falta una semana? Fixed: no hay total del día, porque uno incompleto se leería como la cuenta entera (`test_si_falta_una_semana_no_hay_total`).
5. ¿Y si el CDC cambia la figura? Fixed: si los dos tipos no suman lo de la tabla, no se separan. El total no depende de la figura.
6. ¿Y si una semana de diciembre quedó a medio leer? Fixed: con la regla del cambio de año (#482), a los 28 días ya no se cuenta y no hay total. Si la
   sala semanal corrigió los casos de una semana, los confirmados leídos antes tampoco salen: faltarían
   (`test_diciembre_a_medio_leer_deja_de_contar_a_los_28_dias`, `test_si_otra_sala_corrigio_los_casos_de_una_semana_los_confirmados_de_antes_no_salen`).
7. ¿Y cuando el total deja de darse? Simulado: con la última lectura de 2026 el 31 de diciembre, leptospirosis tiene total el 12 de enero y ya no desde el
   19, porque ninguna otra sala completa sus semanas. Al dengue lo completa la semanal. Fixed: la tarjeta pasa a la última semana y dice «sin total desde
   nov»; la ventana da el motivo, y la sala la nombra aparte. Lo que se paga: ese número baja de golpe, con su explicación al lado.
8. ¿La semana de abajo está completa? No siempre: ya tuvo siete días, pero puede subir. Fixed: dice «13–19 dic: van 22.231».
9. ¿Y si el CDC cambia la figura? El cuadro se va y el robot lo avisa (`test_si_no_suma_lo_de_la_tabla_no_se_separa`).
10. En la sala no se ven las fechas de cada número. Fixed en «Hoy»: el pie dice «Casos parciales desde el 1 nov, al 29 dic; neumonía y diarrea, al 19
   dic». En «Desde el 1 nov» esas fechas agregan un renglón y la pantalla se pasa 30 px: se quedan en la vista normal, donde ahora también dice «parcial».
11. Al abrir el tema, los departamentos van por la última semana debajo de un total desde noviembre: parecían partes de él. Fixed: «Semana 13–19 dic: Lima
   7218…». Y los efectos de «qué cambió» no comparan el total con una sola semana.
12. El mapa sigue por la última semana completa, que es la que permite comparar departamentos. Accepted.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T660 | «Hoy» muestra en grande lo sumado desde noviembre, y la semana cerrada va debajo | El ritmo de la semana se ve más chico |
| T661 | Confirmados y probables van solo en la ventana del número | Hay que abrirla para verlos |
| T662 | Una consulta más al CDC por enfermedad y por corte, en la misma sesión | Unos segundos más de lectura una vez al día |
| T663 | Los departamentos en rojo de una enfermedad van al pie del tema en «Hoy», como en los periodos | Ya no están junto a su cifra |
