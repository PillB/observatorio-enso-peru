# El Niño en caminos enteros

Cuánto puede durar, en mil caminos que devuelven los porcentajes del ENFEN, para que cosechas y precios lo reciban entero. Qué dicen y cómo se usan: [caminos-de-el-nino.md](../tablero/cadenas/caminos-de-el-nino.md). Nada de esto va a la pantalla.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: dar un solo camino del medio como si fuera lo que va a pasar. Los de la pantalla son ejemplos | Sin prueba: es la razón del trabajo |
| R1 | La regla, con tres partes, escrita antes de correr. La primera sale por construcción, y por eso lleva otras dos que sí pueden fallar | `test_devuelven_los_porcentajes_de_cada_mes` |
| R2 | Fuentes: la tabla de la costa del Informe Técnico N.° 23 del ENFEN y el ICEN del IGP desde 1950 | Sin prueba: es lectura |
| R3 | Primer intento: los valores de cada mes por un lado y el enlace por otro. 20 de cada 100 pasos salían mayores que el mayor visto, y había caminos a −4 °C. Se dejó | `test_el_freno_quita_los_pasos_que_nunca_se_vieron` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | Segundo: se sortean caminos con la forma de la historia y se pesan hasta que cuadran con el ENFEN. Una cuenta aparte dice cuánto obliga la tabla: 0,75 de cada 100 pasos | `test_los_meses_van_enlazados_y_no_sueltos` |
| R6 | 10 cambios malos a propósito. No vive ninguno | `test_cadenas_caminos_nino.py` |
| R7 | Si la tabla pide una intensidad a la que ningún camino llega, se detiene y lo dice | `test_si_la_historia_no_llega_a_lo_que_pide_la_tabla_lo_dice` |
| R8 | Falta el juego del Centro Europeo, con su pronóstico del 5 de enero, y volver a correr con el informe del 15 | Sin prueba: es lo que sigue |

### Decision red team

1. **La prueba pedida no puede fallar.** Los caminos se cortan con esos porcentajes. `Fixed:` se escribió así y se sumaron el enlace y los pasos.
2. **Se eligió el enlace después de ver cuál gana.** `Fixed:` la regla decía de antes contra qué se compara y cuándo se detiene. Hay empate con «en orden», y van los dos.
3. **El freno se eligió mirando.** `Accepted:` con 4 quedan 1,5 de cada 100 pasos grandes; con 6, 1,0; con 8, 0,9; con 12, 0,8. Lo cálido de cada mes no cambia ni una décima entre 4 y 12.
4. **De octubre a diciembre parece del ENFEN.** `Fixed:` el resumen separa «delEnfen» de «deLaHistoria», y el documento lo marca en la tabla.
5. **La historia no tiene un diciembre como este.** `Accepted:` no hay otra. Se dice al lado de cada resultado, y la prueba se repite solo con los 17 diciembres cálidos.
6. **Alguien pone «14 de cada 100» en la pantalla.** `Accepted:` no va sin la firma de Validación. Es una cuenta nuestra y otros modelos dan más.
7. **Mil caminos parecen mil casos.** `Trade-off T1:` son 75 años barajados. El documento lo dice al hablar del enlace, y el error se mide por año y no por camino.
