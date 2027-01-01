# El documento externo, sin el nombre de la escala en cada fila

El tope de la prueba del documento es 580 kB y quedaban 96 bytes: el próximo dato no entraba.

| Ronda | Qué se hizo | Prueba |
|---|---|---|
| R0 | Medir qué pesa en cada fila del documento del 24/12. `nivel.escala` («SENAMHI, niveles de aviso (1 a 4)») suma 43 kB: la misma frase en cada lugar | `test_documento_completo_cumple_el_contrato_y_cabe` |
| R1 | Aceptación: que ninguna pantalla cambie y que entre lo que sigue | «sin el nombre de la escala de cada nivel» en `tablero-sin-vacios.test.mjs` |
| R2 | Buscar quién lo lee: ni la página, ni la consola, ni el servidor | «ninguna página, consola ni servidor lee el nombre» |
| R3 | 1: subir el tope (no gana nada). 2: quitar `original` (17 kB; lo lee el corte de agua). 3: quitar `estado` cuando es «vigente» (28 kB; lo leen muchos sitios, y su falta parecería calma). Elegida 4: quitar `escala` | `test_el_robot_no_escribe_los_campos_vacios_y_no_pierde_nada_mas` |
| R4 | En un paso y no en dos: el servidor que ya está publicado nunca exigió ese campo | «el servidor lo recibe» |
| R5 | `sin_escala` en `ext_publico.py`, para el documento y para su parte pública | `test_la_forma_corta_cumple_el_contrato_y_deja_igual_la_parte_publica` |
| R6 | El tope de la prueba baja a 560 kB, para que el sitio ganado no se gaste sin verlo | `test_documento_completo_cumple_el_contrato_y_cabe` |
| R6 | La prueba que fuerza al robot a quitar distritos ya no lo forzaba, porque el documento cabía: ahora suma 1500 quebradas y no 1200 | `test_solo_se_quitan_las_provincias_que_hagan_falta_y_las_de_aviso_mas_bajo` |
| R6 | Una prueba apartaba las horas de corte por el nombre de su escala: ahora, por su fuente | `test_todo_estado_oficial_sin_color_se_ve_siempre_al_pie_de_los_cinco_temas` |
| R7 | El robot sigue usando la escala por dentro para rechazar un nivel que no conoce | `test_un_nivel_fuera_de_la_escala_no_se_adivina` |
| R8 | Lo que se acepta está abajo | Sin prueba: es el informe |

## Lo que se acepta

- Quien lea `/api/tablero/publico` por su cuenta ya no encuentra `nivel.escala`. Le quedan `rango`, `texto`, `original` y la fuente.
- La proyección (`tablero-prospectiva`) no cambia: es otro documento y no está cerca de su tope.
- No revisado por DOM, DSV ni UXA.
