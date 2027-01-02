# «Cómo se conecta»: la cadena de El Niño a la gente, con lo que otros ya publicaron

Del mar caliente a la lluvia, de ahí a la pesca, el campo, las carreteras y el dengue, y de ahí a los precios, el empleo, la pobreza y el crecimiento. Ninguna cifra es nuestra. Qué trae cada caja, la
regla K25 y los ocho cuidados están en [contrato.md](../tablero/cadenas/contrato.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: un pronóstico viejo que detenía la página entera, y una coincidencia escrita como causa | `test_la_cadena_de_el_nino_pasa_la_revision_cada_dia_que_algo_vence` |
| R1 | Hecho quiere decir: cada cifra con quién, qué día y su cita; lo de 2027 al lado de lo mismo en otro El Niño, en la misma unidad; y que cada caja caduque sola el día que su fuente publica otra | `test_la_revision_mira_la_cadena_que_sale_del_publicador` |
| R2 | 306 cifras leídas en su fuente, una por una. Dos parejas estaban mal al principio: la fruta de 2027 contra un año sin El Niño estaba al lado de una baja de un año al otro, y la comida de 2017 contaba comer fuera | Sin prueba: es lectura, y la tabla con las citas está en la carpeta del proyecto |
| R3 | Al vencer se va la cifra de 2027, no la caja: con el mar fuera el 16 de enero, la cadena se quedaba sin principio | `test_lo_que_vence_se_va_al_dia_siguiente_y_queda_lo_que_ya_paso` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | La regla K25 en la página, `arrastre.py` en el publicador y la parte sin firma: no sale hasta que la validación la revise | `test_sin_firma_no_sale` |
| R6 | 102 cambios malos a propósito en la regla y 29 en el publicador. Vive uno: dos maneras de escribir el mismo redondeo | `cadenas-documento.test.mjs`, `test_cadenas_arrastre` |
| R7 | Si la cadena no pasa la revisión, la ronda la deja fuera y el resto sale. Si quedan menos de seis cajas con algo de 2027, se calla entera; el 1 de abril ya no queda ninguna | `test_con_menos_de_seis_cajas_que_digan_algo_de_2027_la_cadena_se_calla` |
| R8 | La validación abrió las 37 direcciones, encontró las 55 citas y la firmó con diez cambios de frase o de cifra: el más grande, que la pobreza sale de un cálculo de octubre que ya quedó viejo. Después firmó otra versión: con dos rangos del crecimiento, los lectores de prueba sumaban lo menor con lo menor y salía una cifra que nadie publicó, así que ahora van las dos sumas publicadas, cada una con quien la dice. El costo en soles entra en `esperado.enSoles` (11 cambios malos en su regla, ninguno vive). Después del 15 de enero hay que traer lo que diga el ENFEN. En la tercera versión, lo que mejoraría en la segunda mitad de 2027 lleva su condición, «si el clima vuelve a lo normal», y los empleos de la pesca también: los lectores los repetían como hechos. Y debajo de «produjo 3,0 % más» va una frase firmada, «El país crece, pero menos que sin El Niño» | `test_la_firma_vale_solo_para_el_texto_que_se_firmo`, `test_la_frase_del_pais_es_la_que_se_firmo` |

### Decision red team

1. **Se lee como si todo lo malo fuera de El Niño.** `Fixed:` el combustible entra como una caja de afuera, y la pobreza dice solo lo que le suma El Niño (`test_lo_que_viene_de_afuera_no_necesita_que_le_llegue_nada`).
2. **Dos cifras de fuentes distintas se restan, y eso parece lo que cuesta que dure más.** `Fixed:` `porDuracion` solo acepta dos números de una misma fuente. Así salió el 28 % de pobreza, que era de otro modelo.
3. **El 16 de enero la cifra del ENFEN ya es vieja.** `Fixed:` se va sola al día siguiente, en hora de Lima (`test_la_cadena_de_el_nino_pasa_la_revision_cada_dia_que_algo_vence`).
4. **Una flecha dice «causa» y solo van juntos.** `Fixed:` cada clase tiene lo que puede decir. El calor y la fruta para exportar van en una línea sin punta.
5. **La cita puede no estar en la fuente.** `Accepted:` la busca el programa que arma la parte, no la ronda: aquí no están los textos, y las noticias cambian. Cada una trae su enlace.
6. **Lo que calcula un gremio es de parte interesada.** `Accepted:` va punteado y con su nombre en la frase.
7. **Nadie dice cuántos kilómetros de carretera se perderían en 2027.** `Gap:` la caja trae solo 1998 y 2017, y el lado de 2027 queda vacío.
8. **Varias fuentes no anuncian cuándo actualizan.** `Trade-off T1:` se retiran el 31 de marzo, al terminar el verano, aunque sigan valiendo. Preferimos callar antes que dejar una cifra vieja.
