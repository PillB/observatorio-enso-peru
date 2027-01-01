# «Cómo se conecta», ronda 4 de los pronósticos: qué alimentos van a costar más en el puesto esta semana

De cinco alimentos, cuántas de cada 100 veces la semana costará 5 % más que el último precio conocido, al lado de cuántas suele pasar. El diseño, lo que se pide en el examen y todas las cifras están en
[pronostico-alza.md](../tablero/cadenas/pronostico-alza.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: la alerta de 10 % en lo básico, que acertaba menos que la frecuencia de antes, y una cifra de esta misma pregunta (32 %) que salió de mezclar dos versiones de los datos | `test_con_dos_versiones_de_los_datos_se_detiene` |
| R1 | Hecho quiere decir: fallar menos que decir siempre lo usual, que los nombrados suban de verdad más que lo usual, y que 30 de cada 100 sean 30 | `test_los_limites_son_los_que_se_escribieron` |
| R2 | El mayorista no distingue quién va a subir (orden 54 de 100); el puesto sí, a una semana (68) | Sin prueba: es lectura de lo ya medido |
| R3 | Qué se pide, en un commit anterior a abrir 2024 a 2026 (`ef6d371da`). En los años de elegir: falla 10,2 % menos, y los nombrados suben 44 de 100 contra 17 | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_alza.py`, con los cuantiles que ya se sellan. No hay modelo nuevo | `test_dice_la_probabilidad_desde_el_ultimo_precio_y_ve_si_subio` |
| R6 | 65 cambios malos a propósito, los 65 detectados. Siete vivieron al principio: el freno con el rango entero en vez de su mitad, tres límites del examen y uno de la página en su valor justo | `test_para_seguir_se_le_pide_menos_que_para_entrar` |
| R7 | Si la lista falla, el pronóstico sale igual. Si deja de ganarle a lo usual en 104 lunes, se apaga y el sello dice por qué | `test_si_la_lista_falla_los_pronosticos_salen_igual`, `test_la_que_dejo_de_servir_se_apaga_sola_y_dice_por_que` |
| R8 | Pasó el examen de la validación en 150 lunes de 2024 a 2026: falla 7,5 % menos que lo usual, y los nombrados suben 31 de 100 contra 16. Va en el sello del lunes | `test_con_la_firma_de_las_alzas_el_sello_las_lleva_y_sin_ella_no` |

### Decision red team

1. **Casi toda la ganancia es de 2023.** `Accepted:` en 2022 fue 3,5 %, y su intervalo toca el cero. En el examen, 2024 solo tampoco agrega nada claro; 2026 solo, 8,9 %.
2. **Esas semanas del examen ya se abrieron una vez, para los rangos.** `Gap:` nadie miró ahí esta pregunta, pero no son intactas. Las que empiezan el 4 de enero de 2027 sí, y se sellan.
3. **Los 10 puntos se escogieron entre tres, mirando 2022 y 2023.** `Accepted:` con 15 salía la mitad de nombres y acertaba poco más.
4. **Más de la mitad de los nombrados no sube.** `Accepted:` se dice la probabilidad con lo usual al lado, nunca «va a subir». Si no se nombra a nadie, se dice eso.
5. **Se pierde a los que más se movieron.** `Accepted:` el freno de la firma los deja sin pronóstico, y sin pronóstico no hay probabilidad.
6. **Apagarse sola con 104 lunes es lento, y una lista que no sirve queda prendida 15 de cada 100 veces.** `Accepted:` pedirle más apagaría también a una buena: a la de un año tranquilo como 2022 ya la apaga la mitad de las veces.
7. **Lo usual cuenta la semana recién terminada, que viene a medias.** `Fixed:` entra al lunes siguiente (`test_lo_usual_es_lo_que_ya_se_sabia_ese_lunes`).
8. **«Ninguno destaca» y «hoy no se sabe» se ven igual.** `Fixed:` en el primer caso cada pronóstico trae su `alza` y la página lo dice; en el segundo no la trae ninguno y no se dice nada ([contrato.md](../tablero/cadenas/contrato.md)).
