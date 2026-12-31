# 2026-12-31 · El control de los niveles lee la lista de distritos

**Pedido.** Volver a publicar. La corrida del 30 de diciembre a las 22:55, con los PR 519 y 545, se detuvo en
`test_mi_zona_dice_el_nivel_del_distrito`: en Chachapoyas (010101) Mi zona decía nivel 1 y el control, 2. El sitio siguió con la edición de las 22:10.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se armaron otra vez los avisos con las respuestas del SENAMHI que guardó el sitio a las 22:31, con `main` y con el código de antes del PR 545, y se compararon Mi zona y el control en los 1891 distritos. Antes: iguales en todos. Con el 545: distintos en 1057 (806 dicen 1 y 2; 251 dicen 2 y 3) | `test_mi_zona_y_el_control_dan_lo_mismo_en_los_1891_distritos` |
| R1 | Meta: que coincidan en todos sin que el control dé menos cuando la lista no está entera | Las de R0 y R4 |
| R2 | Causa: el aviso naranja nombra 641 distritos y Chachapoyas no está (tiene 5 quebradas en amarillo). El control solo leía «Amazonas». Hasta el 545 la lista salía cortada en 600, Mi zona no podía descartar a nadie y los dos daban el nivel del departamento | `test_el_caso_real_chachapoyas_es_amarillo_y_leimebamba_naranja` |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | El control lee la lista por su cuenta, sin el código del sitio, solo si cada fila trae código y entre todas suman las quebradas del título. Si no, vale el departamento entero | `test_con_la_lista_incompleta_vale_todo_el_departamento` |
| R5 | Un departamento que el aviso nombra y la lista no trae cuenta entero, y ningún departamento baja en las tres ediciones guardadas | `test_un_departamento_que_el_aviso_nombra_y_la_lista_no_trae_cuenta_entero`, `test_leer_la_lista_no_baja_el_nivel_de_ningun_departamento` |
| R6 | Daños a propósito: sin leer la lista, sin mirar el total, sin mirar los códigos y sin los departamentos enteros. Cada uno hace fallar una prueba | Las de R2, R4 y R5 |
| R7 | La edición de esa noche queda guardada, y la revisión con navegador la mira en cada PR | `test_nucleo.py`, edición «2026-12-31» |
| R8 | Lo que no se resuelve aquí, en los Gap de abajo | Sin prueba: es lo que falta |

## Decision red team

La decisión: corregir el control y no el sitio. En las listas del SENAMHI de esa noche, Mi zona daba el nivel del distrito, y el control, el de todo su departamento.

Otras rutas:

- Revertir el 545: Mi zona y el control coinciden otra vez, pero 251 distritos en naranja salen en rojo, 806 en amarillo salen en naranja, y el mapa pierde distritos. Volver solo al tope de 600 no alcanza: siguen distintos los 251.
- Que el control acepte uno o dos niveles de diferencia: dejaría pasar un nivel de menos de verdad.
- Que use la función de Mi zona: si esa función se equivoca, se equivocan los dos y nadie avisa.

Cómo podría estar mal:

1. La lista está incompleta y el distrito que falta sale sin aviso. Fixed: con una fila sin código o si la suma no cuadra, vale el departamento.
2. El título y la lista se equivocan igual, porque los dos salen de la misma lectura. Gap: el control no ve la fuente. Lo cubren las pruebas del lector.
3. Una fila repetida suma de más. Fixed: el control pide la suma exacta. Mi zona acepta una suma mayor, así que ahí no coincidirían y no se publicaría. Trade-off T998.
4. El aviso de lluvia intensa del COEN trae provincias y no quebradas. Accepted: no trae nivel, y no cambia ninguna cuenta.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T998 | La suma de la lista tiene que ser exactamente la del título | Una fila repetida detiene la publicación hasta que alguien la mire | Es mejor detenerse que dar por entera una lista que no cuadra |
| T999 | La edición guardada se armó otra vez con el código de hoy y trae solo los avisos de lluvia y de quebradas de esa noche | No es la edición completa que se iba a publicar | Tiene el caso real entero (los 1891 distritos), y la edición completa solo está dentro de la corrida que falló |

**Queda.** No cambia ninguna página ni ningún dato del sitio.
