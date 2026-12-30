# 2026-12-30 · Una prueba que se cuelga dice dónde y no gasta la suite

**Pedido.** El punto R14 del relevo: `browser` se cuelga y llega al límite de 75 minutos. Pasó en dos corridas de `ci` del 30 de diciembre y en la suite
de después de publicar, que iba en 98 % sin ninguna falla y se cortó 28 minutos después.

**Lo que se sabe.** Las dos corridas de `ci` se detuvieron en la misma prueba, `test_ningun_enlace_abre_un_archivo_de_datos_sin_decirlo[nuevo]`, en el mismo
proceso y después de las mismas pruebas; al final quedó otra más sin terminar. **La causa no se encontró.** Aquí no se repite: 114 veces, 90 de ellas con diez procesos en cuatro
núcleos, y cuatro veces después de las mismas pruebas que en GitHub. El registro no decía en qué línea esperaba, porque la prueba corre en un greenlet y
`faulthandler` solo ve el del ciclo de eventos. Este cambio hace que la próxima vez lo diga.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron los registros de las dos corridas y el de la suite de después de publicar | Sin prueba: es lectura |
| R1 | Meta: una prueba colgada falla con su nombre y la línea en que esperaba, y las demás terminan. Ninguna se omite, se repite ni se afloja | `test_la_colgada_falla_con_su_nombre_y_las_demas_terminan` |
| R2 | `page.evaluate` no tiene plazo en Playwright. Cuando un proceso muere, pytest-xdist da por fallida su prueba y abre otro proceso | La misma prueba, con pytest-xdist de verdad |
| R3 | Tres rutas, en la tabla de abajo | `test_dice_en_que_linea_esperaba_dentro_del_greenlet` |
| R4 | Equipo rojo, en la otra tabla | Las ocho de `test_colgadas.py` |
| R5 | `python/tests/colgadas.py`, un reloj por prueba | `test_colgadas.py` |
| R6 | Con Chromium de verdad y una página en un bucle sin fin: dice la línea del `evaluate`, falla esa y pasan las otras cuatro. Ocho mutaciones a mano | `test_dice_en_que_linea_esperaba_dentro_del_greenlet` |
| R7 | Si Playwright deja de usar greenlets, queda la pila principal | `test_sin_xdist_lo_escribe_y_no_corta_la_corrida` |
| R8 | Informe en la PR. Queda abierta la causa | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no |
|---|---|
| Subir el límite de 75 minutos | La prueba no termina nunca: solo se pierde más tiempo |
| `pytest-timeout`, o que `faulthandler` termine el proceso | No dicen en qué línea esperaba la prueba, que es lo que falta saber |
| **Un reloj propio que escribe todas las pilas** | Son unas 100 líneas que mantener |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| Corta una prueba sana en una máquina lenta | Trade-off T800: el límite es de 420 segundos, y la más lenta tarda 132 en GitHub |
| Tapa una falla de verdad del sitio | Does not apply: la prueba sale en rojo y `test` también |
| Al terminar el proceso se pierden las pruebas que le tocaban | Fixed: xdist las pasa a otro, `test_la_colgada_falla_con_su_nombre_y_las_demas_terminan` |
| Lo escrito se queda en la salida que pytest guarda, y se pierde al terminar | Fixed: se escribe en la salida original, `test_dice_en_que_linea_esperaba_dentro_del_greenlet` |
| La prueba termina justo cuando suena el reloj, y el proceso se cierra con la siguiente adentro | Fixed: lo halló otra sesión que lo leyó. Un candado y una marca, `test_el_reloj_que_suena_cuando_la_prueba_ya_termino_no_hace_nada` y `test_la_prueba_que_termina_mientras_suena_no_deja_pasar_a_la_siguiente` |
| El reloj falla al mirar los objetos o al escribir, y la prueba sigue colgada | Fixed: lo halló la misma lectura. Termina igual, `test_si_no_se_puede_escribir_igual_termina` |
| Correr pytest desde la raíz del repositorio deja de funcionar | Fixed: lo halló la misma lectura, `test_desde_la_raiz_del_repositorio_tambien_se_juntan` |
| En el equipo de una persona corta toda la corrida | Fixed: sin xdist solo lo escribe, `test_sin_xdist_lo_escribe_y_no_corta_la_corrida` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T800 | 2026-12-30 | Una prueba que pasa de 7 minutos termina en rojo | Una sana que tardara eso fallaría | Es tres veces la más lenta de hoy, y colgada gastaba 75 minutos y la suite entera | Si alguna pasa de 4 minutos en GitHub |
