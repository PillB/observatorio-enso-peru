# La mediana par de los combustibles es el promedio de los dos del medio

El contrato decía «mediana» y no cómo partir un número par de grifos. El redondeo del banquero deja S/ 10,10 donde half-up deja 10,11. La lectura diaria seguía en la computadora de un colega.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con 10,10 y 10,11, el banquero da 10,10 (el 0 es par) y half-up da 10,11. Con 10,12 y 10,13, 10,12 frente a 10,13 | `test_la_mediana_par_promedia_los_dos_del_medio_y_el_cinco_sube` |
| R1 | Un número par usa el promedio de los dos precios del medio, al céntimo, y el 5 sube. Es la mediana del manual del NIST | `test_la_mediana_par_promedia_los_dos_del_medio_y_el_cinco_sube` |
| R2 | [NIST/SEMATECH e-Handbook, 1.3.5.2](https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm): con un número par, el promedio de los dos centrales. El percentil sigue sin interpolar, en el lugar que ya decía el contrato | `test_el_percentil_es_un_precio_de_la_lista_en_el_lugar_escrito` |
| R3 | Publicar solo el precio de más arriba, o el del banquero, sin decirlo. Se rechazó: un céntimo de diferencia no puede depender del redondeo que nadie escribió | `test_la_mediana_par_promedia_los_dos_del_medio_y_el_cinco_sube` |
| R4 | Que el 5 % justo detenga la lectura; que un NO entre en ese 5 %; que un grifo solo publique su precio; que ese precio desaparezca también del país; que un producto desconocido de 19 filas detenga y la gasolina 84, de 30, no; que dos precios del mismo grado a la misma hora se promedien; que un gasohol y una gasolina de S/ 2 a la vez tumben el archivo | `test_el_cinco_por_ciento_cuenta_los_increibles_y_no_los_marcados_no` |
| R5 | La cuenta quedó en `combustibles_precios.py`. El Excel se lee por el nombre de la columna. RUC, razón social y dirección no se copian | `test_la_hoja_no_copia_el_ruc_ni_la_direccion` |
| R6 | Mutación: cambiar half-up por el redondeo par hace fallar 10,11 y 10,13. Sacar el precio del grifo solo de la mediana del país la baja de 10,12 a 10,11 | `test_el_unico_grifo_no_lleva_precio_y_el_pais_si_lo_cuenta` |
| R7 | Un precio de hace 30 días entra; uno de un segundo más, no. Callao y Fitzcarrald tienen alias. Un nombre que no está en el ubigeo detiene la lectura, no se tira la provincia | `test_un_precio_de_hace_30_dias_entra_y_uno_de_un_segundo_mas_no` |
| R8 | La renovación de cada día sigue necesitando una máquina: Actions no baja el Excel (un 403 detiene el flujo). El script de la Mac hace esa bajada y deja un commit con padre, sin forzar la rama | `test_callao_y_fitzcarrald_encuentran_su_codigo` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Redondear al par y publicar un céntimo de menos | Fixed: `test_la_mediana_par_promedia_los_dos_del_medio_y_el_cinco_sube` |
| Contar los NO dentro del 5 % y frenar una lectura buena | Fixed: `test_el_cinco_por_ciento_cuenta_los_increibles_y_no_los_marcados_no` |
| Publicar el precio del único grifo de una provincia | Fixed: `test_el_unico_grifo_no_lleva_precio_y_el_pais_si_lo_cuenta` |
| Copiar el RUC o la dirección al archivo público | Fixed: `test_la_hoja_no_copia_el_ruc_ni_la_direccion` |
| Bajar el Excel desde el runner, o reintentar un 403 | Does not apply: el script se detiene. No hay un paso de Actions que lo pida |
| Promediar gasohol y gasolina, o tumbar el archivo porque uno declaró S/ 2 | Fixed: queda el gasohol; el S/ 2 se cuenta como no creíble. En diésel queda el B5 S-50. `test_si_declara_gasohol_y_gasolina_a_la_vez_queda_el_gasohol` |
| Tratar el reloj sin zona como hora de Lima y rechazar el archivo (C4) | Trade-off escrito en `docs/tablero/combustibles.md`: se estampa Z, como la lectura de las 09:00:06Z |
