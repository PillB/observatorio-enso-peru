# 2027-01-01 · Las pruebas de después de publicar se cortaban sin que fallara ninguna

**Pedido.** El del 31 de diciembre: que las pruebas y la publicación tarden menos, sin perder ninguna comprobación. Es lo que faltó en
[las pruebas de cada PR](2026-12-31-pruebas-mas-rapidas.md).

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | El 1 de enero la suite de después de publicar abrió la incidencia 618 sin que fallara ninguna prueba. La primera vez el navegador llegó a su límite de 75 minutos con el 85 % hecho, todavía sin el cambio de la PR 610. La segunda, ya con él, GitHub apagó la máquina a los 56 minutos, con el 98 % hecho. Las tres corridas anteriores tardaron 57, 56 y 66 minutos | `test_una_suite_que_no_termino_no_pasa_por_buena` |
| R1 | Meta: las mismas pruebas sobre el sitio publicado, cada una una vez, y el resultado en menos de la mitad del tiempo | `test_corren_las_tres_partes_y_el_aviso_espera_el_informe_de_cada_una` |
| R2 | En GitHub un grupo de turnos puesto en un trabajo con partes vale para cada parte por separado; puesto en el trabajo que [llama a otro flujo](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows), vale para todas juntas | Sin prueba: es lectura |
| R3 | Rutas: subir otra vez el límite (sigue lento, y una máquina apagada pierde una hora); partir el trabajo dentro del mismo flujo (las partes de dos publicaciones se mezclarían en la espera); partirlo en un flujo aparte, que es lo elegido | Sin prueba: es la comparación |
| R4 | Equipo rojo, abajo | Las de la tabla |
| R5 | `pruebas-del-sitio.yml`: las unitarias en una máquina y el navegador en tres, a la vez. Los cuatro informes se reúnen en el aviso | `test_antes_de_publicar_solo_corre_el_nucleo_y_despues_todo` |
| R6 | Cada cambio a propósito hace fallar una prueba: una parte menos, un informe que nadie espera, y mirar otra vez el trabajo «pruebas» para saber si la suite terminó | Las de R1 y R4 |
| R7 | Si cambia el número de partes en un solo lugar, la prueba falla | `test_corren_las_tres_partes_y_el_aviso_espera_el_informe_de_cada_una` |
| R8 | Este flujo solo corre en `main`: el tiempo se mide en la primera publicación después de unir la PR | Sin prueba: es un informe |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Una parte no corre o no deja su informe, y la incidencia se cierra como si todo pasara | Fixed: `test_una_suite_cortada_no_se_calla_aunque_la_otra_diga_que_fallo` |
| Las partes de una publicación esperan turno por separado y se mezclan con las de otra | Fixed: el turno es uno, el del trabajo que llama al flujo. `test_una_corrida_reemplazada_no_le_quita_el_turno_a_otra` |
| El aviso ya no reconoce que una publicación más nueva terminó, porque los trabajos cambian de nombre | Fixed: mira si empezó el trabajo «aviso», que GitHub no lista hasta que la suite termina. `test_el_resultado_que_llega_despues_del_de_otra_publicacion_no_lo_pisa` |
| El flujo nuevo recibe secretos o permiso de escritura | Fixed: `test_las_pruebas_corren_sin_secretos_ni_permiso_de_escritura` |
| GitHub apaga una máquina | Accepted: abre la incidencia como ahora, pero se pierde un tercio y no todo |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1123 | 2027-01-01 | La suite de después de publicar usa cuatro máquinas a la vez y no una | Unos 5 minutos más de máquina por publicación, en prepararlas, y tres turnos más en la cola compartida con los PR | El resultado llega antes y un corte pierde menos | Si los PR esperan más de 20 minutos por equipo |
