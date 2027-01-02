# Lo que quedó de «Números que decían otra cosa que su dato»

30 de diciembre de 2026. Otra lectura de `2026-12-30-numeros-que-coinciden.md` encontró tres textos que todavía podían decir algo que el dato no dice, y siete
textos sin prueba.

| Pantalla | Qué daba a entender | Qué dice el dato | Causa |
|---|---|---|---|
| Cómo amaneció, cortes de agua, después de la medianoche | «Subió 12 frente al día anterior: empeoró» | Los de las 16:00 contra los de las 06:18 | La regla de la otra hora (T833) solo miraba «hoy contra ayer» |
| Vías | «Un solo carril» donde «aún no se restablece un carril» | No hay ni ese carril | El lector no veía el «no» |
| Vías | «No pasa todo el tránsito» donde «el equipo atiende por turnos» | Los turnos son de quien trabaja | Solo se conocían «personal», «maquinaria» y «cuadrilla» |
| Mapa de vías | «Rojo, ninguna vía nacional afectada» | Un cierre listado donde el conteo da cero | El texto del cero no miraba el color. No se halló un día real así |

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyeron los cinco hallazgos y qué PR abiertas tocan estos archivos | Sin prueba: es lectura |
| R1 | Que ningún texto diga más de lo que dice su dato, a cualquier hora y con cualquier frase del reporte | Las de R5 |
| R2 | Se miró de dónde sale cada frase: la hora de las dos lecturas, el relato del MTC y sus conteos | Sin prueba: es lectura |
| R3 | Para el carril negado: quitar el límite (la vía bajaba a «con demora», y está peor) o dejar el límite con un texto que sí es cierto. Se eligió lo último | `test_un_carril_o_por_turnos_es_paso_limitado_y_no_solo_demora` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | La hora se agrega a cualquier fecha anterior, no solo a «ayer» | «pasada la medianoche, o con dos días de por medio, los cortes de agua a otra hora siguen sin «empeorar»», en `tablero-numeros-iguales.test.mjs` |
| R6 | Pruebas para los textos que no tenían: el cero de agua y el de combustible, la nota de lluvia, «puntos» en corto, los lugares de Indicadores, los imprevistos y las 23 horas. Cada una falla si se quita lo que mira | `tablero-numeros-iguales.test.mjs`, `tablero-indicadores.test.mjs` |
| R7 | Deriva: los días archivados de vías dan lo mismo que antes | `test_tablero_vias_tabla.py`, `tablero-vias-cuentas.test.mjs` |
| R8 | Este documento. Volver atrás: revertir el commit | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

## Decision red team

1. A la misma hora del día sí hay que comparar, también pasada la medianoche. Fixed: con ese caso en la prueba.
2. «El equipo pesado limpia y hay paso vehicular por turnos» sí es paso por turnos: excluir toda mención de un equipo lo perdía. Fixed: solo cuenta si va entre «paso» y «por turnos».
3. Con el conteo en cero y un cierre listado, decir «1 interrumpido» no cuadraría con el total del país. Accepted: queda el color sin número, y la lista muestra el cierre.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T1914 | 2026-12-30 | Una vía restringida que aún no recupera un carril dice «no pasa todo el tránsito», en naranja | No dice que falta el carril | Bajarla a «con demora» diría que está mejor de lo que está | Si el MTC publica los carriles abiertos |

## Sin comprobar

- Las pruebas con navegador corren en GitHub, no aquí.
