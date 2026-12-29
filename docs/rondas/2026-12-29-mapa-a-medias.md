# El mapa de «Dónde coinciden», cuando un tema llega a medias

Salió de la revisión automática del PR 377, y se comprobó leyendo el código y con una prueba.

| Qué pasaba | Qué hace ahora | Prueba |
| --- | --- | --- |
| Si llegaba «Ríos» y no «Aviso de lluvia», Inundación contaba como leída y el mapa podía verse más tranquilo de lo que se sabe | El pie del mapa dice «Falta: aviso de lluvia.» | «un tema leído a medias dice qué capa falta…» |

**Lo que se cede.** La falta se dice por capa y para todo el país. Un departamento sin una de las dos capas, cuando la capa sí llegó, no lleva
aviso propio: varias fuentes nunca informan de todos los departamentos, y el aviso saldría siempre. Plegado, el mapa nombra solo los temas que
faltan enteros, y solo si ninguno está en alerta: en la portátil no cabe otro renglón.
