# Un solo dato de camas para el país, y la próxima semana aparte de lo que ya pasó

La tarjeta «Sistema sanitario» daba tres cuentas de camas, dos de ellas de camas libres, y ninguna decía cómo está el país. Y el pronóstico semanal de cada número solo se encontraba en su ventana, dentro de la pantalla de los datos duros.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «4826 camas libres» no dice si es mucho o poco. Una pantalla de hechos y una de proyecciones se leen mejor que las dos cosas en la misma tarjeta | `camas: un solo dato de todo el país, qué parte está ocupada y cuántas quedan; sin el panel, sin dato y no cero` |
| R1 | La tarjeta lleva el porcentaje de camas ocupadas en el país y cuántas quedan. Las de dengue pasan a la ventana del tema. Zonas y departamentos están en la página de camas | La misma prueba |
| R2 | Cómo estamos es de hoy: un promedio de dos meses no dice si hay sitio. No cambia con el periodo, y lo dice | `las camas del país son las de hoy en cualquier periodo, y su lista va del departamento más lleno al menos` |
| R3 | Otras rutas. El departamento más lleno al lado del país: dos cifras de lo mismo, y la primera se leía como si fuera la del país. Un tablero nuevo de pronósticos: «Lo que viene» ya es esa pantalla | `test_lo_que_viene_lleva_la_proxima_semana_y_entra_en_cada_pantalla` |
| R4 | Maneras de equivocarse, abajo | `las camas se comparan con el mismo día de la semana anterior, y no con ayer; sin ese día, no se comparan` |
| R5 | `proxima-semana.js` toma el pronóstico que ya lleva la ventana de cada número y lo pone en «Lo que viene»: dos en la tarjeta de su tema, y todos, con su rango y sus días, al abrirla | `cada tema lleva la próxima semana de sus números, con la misma cifra que la ventana de cada uno` |
| R6 | Ocho mutaciones: las libres por las ocupadas, el cambio sin el total de ese día, el promedio del periodo, la lista sin orden, un pronóstico que falta, las camas libres repetidas, los nombres del periodo y la tarjeta sin tope. Cada una hace fallar su prueba | Los archivos `tablero-cinco-temas`, `tablero-periodo-lugares` y `tablero-proxima-semana` |
| R7 | De 390 a 1920 px, con letra normal y ancha, nada se encima ni se sale | `test_lo_que_viene_lleva_la_proxima_semana_y_entra_en_cada_pantalla` |
| R8 | Un número que todavía no junta semanas no se nombra; aparece solo cuando las tiene | `el que todavía no se puede pronosticar no se nombra, y un tema sin ninguno no lleva el renglón` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Un día informan menos hospitales y parece que hay menos camas libres | Fixed: compara qué parte está ocupada, no cuántas. Sin el total de ese día no hay flecha. `las camas se comparan con el mismo día de la semana anterior, y no con ayer; sin ese día, no se comparan` |
| El país va bien y un departamento está lleno | Fixed: la tarjeta cuenta cuántos departamentos van en rojo, y la lista empieza por el más lleno. `las camas del país son las de hoy en cualquier periodo, y su lista va del departamento más lleno al menos` |
| El pronóstico cambia según el periodo que se eligió en la otra pantalla | Fixed: sale del número de hoy. `no depende del periodo que se eligió en la otra pantalla` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1913 | Las camas para dengue ya no están en la tarjeta | Siguen en la ventana del tema, en el mapa y en la página de camas, y dan su color |
| T1914 | La tarjeta de «Lo que viene» da el pronóstico sin su rango | El rango está al abrir el tema; en la tarjeta pasaba a otro renglón |
