# 2026-12-28 · Un cero que no es cero, y la emergencia eléctrica

Encargo del propietario: que los indicadores muestren la gravedad, con sus fuentes al día.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Piura salía con 0 cortes de agua. La EPS Grau no anota en la SUNASS desde el 11 de diciembre. El sistema eléctrico nacional está en emergencia desde un decreto del 27 y no salía | Sin prueba: es una medición |
| R1 | Meta: no decir cero cuando no se sabe, y mostrar la emergencia eléctrica con su plazo. Roles: DOM, DSV, QRE | `test_el_cero_de_una_empresa_que_dejo_de_anotar_no_es_un_cero` |
| R2 | 17 mil cortes en 14 meses: con 8 cortes al mes y 14 días de silencio calla una de 47 empresas; con 4 al mes, cuatro | Sin prueba: es una medición |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_sunass.py` recuerda qué anotaba cada empresa; `ext_minem.py` entiende el decreto, que ya venía en su búsqueda y se descartaba | `test_tablero_externo_servicios.py`, `test_tablero_crisis.py` |
| R6 | 16 mutaciones escritas a mano: con todas falla una prueba | La de cada regla |
| R7 | Una memoria de antes de este cambio se rehace sola | `test_una_memoria_sin_empresas_se_rehace` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Poner en Piura el número de la prensa | No es una cuenta de cortes y no tiene fecha regular |
| Dejar el cero con una nota | El mapa pintaría a Piura en calma |
| **Sin dato, con la empresa y la fecha** | Elegida. Dice lo que se sabe |

1. Una empresa puede callar porque de verdad no tuvo cortes. Fixed: solo cuenta la que anotaba seguido, y vuelve a dar número apenas anota.
2. En un departamento con dos empresas, la que calla deja sin dato a la otra si no tiene cortes abiertos. Gap: no se sabe el total de ahí.
3. El total del país suma solo a quienes anotan. Fixed: la fuente nombra a las empresas que callan.
4. El plazo del decreto está escrito a mano. Gap: si una norma lo amplía, la búsqueda la trae y hay que anotar el plazo nuevo.
