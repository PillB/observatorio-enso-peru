# El mapa de «Dónde coinciden», cuando un tema llega a medias

Salió de la revisión automática de los PR 366 y 377, y se comprobó leyendo el código y con una prueba.

| Qué pasaba | Qué hace ahora | Prueba |
| --- | --- | --- |
| Si llegaba «Ríos» y no «Aviso de lluvia», Inundación contaba como leída y el mapa podía verse más tranquilo de lo que se sabe | El pie del mapa dice «Falta: aviso de lluvia.» | «un tema leído a medias dice qué capa falta…» |
| Plegado, el mapa decía «0 departamentos con un tema en alerta» sin nombrar lo que no llegó | Dice «en lo que sí llegó» y cuántas capas faltan. Con algún departamento en alerta no lo agrega, porque en la portátil no cabe otro renglón: se lee al abrir el mapa | la misma |
| Si una cifra cambiaba sin cambiar de color, al señalar el departamento se leía la anterior | El dibujo se rehace también cuando cambia lo que dice | «una cifra que cambia sin cambiar de color…» |

**Lo que se cede.** Falta se dice por capa y para todo el país. Un departamento sin una de las dos capas, cuando la capa sí llegó, no lleva
aviso propio: varias fuentes nunca informan de todos los departamentos, y el aviso saldría siempre.
