# Si la lluvia corta la vía en otro departamento, ¿sube más la comida fresca en la ciudad que queda detrás?

Efectos, 2 de enero de 2027. Lo pidió Métodos. **Esta parte se escribió y se subió antes de mirar ningún precio alrededor de un corte por lluvia.** Lo que salga va abajo, y lo de arriba no se toca.

## Qué se mide

La misma cuenta que ya se hizo con las [protestas](efectos-resultados.md), con los cortes por derrumbe, huaico o río.

* **El corte:** una vía nacional interrumpida del todo, de Provías, en la ruta usual de la ciudad y **en otro departamento**, después de seis semanas sin ninguno. Así lo que pasa en la ciudad no es la causa.
* **El precio:** el oficial del puesto, de 12 alimentos frescos, en 19 ciudades. No entran las siete que repiten el precio de semanas atrás, ni lo que cada ciudad manda a Lima.
* **La cifra que decide:** cuánto subió en esa semana y la siguiente, frente a las dos de antes, **menos lo que subió en las seis ciudades más cercanas con la vía abierta**.
* **Por qué contra las cercanas y no contra el país:** la misma lluvia daña el campo de toda la región, y eso encarece también a las vecinas. Comparar con ciudades lejanas le cargaría al corte lo que hizo la lluvia.
* **Años:** de 2019 a 2025, los mismos que ya se abrieron para las protestas. 2026 lo abre Validación si esto pasa.

## Cuántos hay, y qué se alcanza a ver

18 episodios, con 32 comienzos en ciudades con precio. Contado con cortes de otras campañas enteras, sin mirar los verdaderos.

| | Se vería 8 de cada 10 veces desde |
|---|---|
| **Contra las seis más cercanas (la que decide)** | **2,4 %** |
| Contra las vecinas a menos de 400 km | 3,2 % |
| Contra todo el país | 2,3 % |

En Colombia, con 1 200 derrumbes, la subida fue de 0,5 a 0,9 %. **Lo más probable es que no se vea.** Lo que sirve entonces es el tope: «si sube, es menos de tanto».

## Qué es pasar y qué es fallar

**Pasa** si supera a 95 de cada 100 fechas falsas **y** cumple las cinco:

1. Es de 2 % o más. Menos que eso puede salir sin que el corte haga nada.
2. Las semanas de antes, medidas igual, dan menos de la mitad.
3. Sin ninguno de los episodios, uno por uno, conserva el signo.
4. Contra las vecinas a menos de 400 km, conserva el signo.
5. En el camino de **otra** ciudad, que no debería moverla, da menos de la mitad.

**Falla** si no: se escribe el rango, y el tope es su extremo de arriba. Nunca «no pasa nada».

**Qué se dirá, en cualquiera de los dos casos:** es un corte como los que hubo, casi todos de pocos días. De uno de semanas no dice nada: hay siete episodios en siete años, y uno pone 64 de cada 100.

Programa: `python -m enso.cadenas.efectos_ciudad_lluvia DATOS`. Sin más, dice qué se vería y no mira ningún corte verdadero.

# Lo que salió

Pendiente.
