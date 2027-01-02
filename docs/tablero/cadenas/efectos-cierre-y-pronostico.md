# Cuando una protesta cierra la vía, ¿el precio de Lima sale más alto que lo que se pronosticó antes?

Efectos, 2 de enero de 2027. Son las pruebas S4 y S5 del plan para unir los modelos.
**Esta parte se escribió y se subió antes de mirar ningún precio ni ninguna tonelada alrededor de un cierre.** Lo que salga va abajo, y lo de arriba no se toca.

## Qué se mide

* **El cierre:** una vía nacional cerrada del todo por una protesta, con su fecha, de Provías. De marzo de 2019 a diciembre de 2023. Nada de 2024 en adelante.
* **Cuánto le toca a cada alimento:** qué parte de lo que llegó a Lima en las ocho semanas de antes venía de orígenes cuya ruta usual pasa por ahí. 37 alimentos frescos.
* **El pronóstico hecho antes:** el último precio mayorista conocido el lunes de esa semana. Es la regla simple que hoy lleva la pantalla; ningún modelo le ganó en su examen.
* **Lo que se aparta:** el precio medio de esa semana y la siguiente, menos ese pronóstico. Un salto de más de 50 % se deja en 50 %.
* **La cifra:** cuánto más se aparta el precio si **todo** lo que llega de un alimento viniera por la vía cerrada, contra los demás alimentos de la misma semana. Así no cuenta un paro que encarece todo a la vez.
* **Fechas falsas:** los cierres de otras campañas enteras, de julio a junio, con su mapa. Mil veces.

## Cuántos hay, y qué se alcanza a ver

Hay 50 semanas con al menos un alimento que recibe 5 % o más por una vía cerrada, en **17 episodios** separados por más de cuatro semanas; los cierres de un mismo paro son uno solo. Son 326 casos, y a cada uno le toca, en promedio, 38 %. El plan pedía diez o más. Con fechas falsas:

| | Desvío del azar | Se vería 8 de cada 10 veces desde |
|---|---|---|
| Precio, contra los otros alimentos (la que decide) | 1,9 % | **5,4 %** |
| Precio, sin comparar | 1,4 % | 3,8 % |

Lo que se espera, si los dos pasos que ya medimos fueran ciertos: 12 % menos de ese origen y 4,6 % más de precio por cada 10 % menos dan **5,5 %**. Justo en el borde. Lo que se publicó en Colombia es más chico: [cerca de 2 % en
Bogotá](https://www.banrep.gov.co/en/publications-research/working-papers-regional-urban-economics/impact-closures-bogota-villavicencio) en los meses en que se cierra la vía a Villavicencio, y 0,8 % en el país. **Un efecto de ese tamaño aquí no se vería.**

## Qué es pasar y qué es fallar

**S4 pasa** si la cifra supera a 95 de cada 100 fechas falsas **y** cumple las tres:

1. Sin comparar con los otros alimentos, el signo es el mismo.
2. En las dos semanas de antes del cierre, medidas igual, la cifra es menos de la mitad. Si no, el precio ya venía subiendo.
3. Sin ninguno de los 17 episodios, uno por uno, cambia de signo.

**Falla** si no supera a 95 de cada 100. Entonces se escribe el rango y «una subida de menos de 5 % no se vería», nunca «no pasa nada». Si supera a 95 y no cumple las tres, «no se ve».

**No va a la página aunque pase.** Es la pregunta número 16: para la pantalla haría falta pasar 99 de cada 100 y que Validación la repita.

**S5, el camino directo contra los eslabones.** El directo es la cifra de S4. El otro es un producto: cuánto menos llega a Lima de ese alimento, con la misma cuenta y las mismas fechas falsas, por 0,46 (de 0,32 a 0,60), que es lo que suele subir un precio por cada uno por ciento que deja de llegar.

La regla es la de Métodos, que atacó la primera: dos rangos anchos se parecen siempre, así que mirar si se tocan premia no saber.

* **Pasa** si la diferencia entre los dos caminos, sorteando los mismos 17 episodios a la vez en los dos, tiene el cero adentro **y** su rango de 95 % mide menos de la mitad de la cifra directa a cada lado.
* **Si no, «no se puede saber», y el producto no se publica nunca.**
* **Ya se sabe que casi no puede pasar:** si la cifra directa fuera 5,5 %, la diferencia tendría que conocerse con ±2,7 puntos, y el azar solo de la directa ya mide ±3,7. Se corre igual para dejar las dos cifras escritas una al lado de la otra.

## Lo que ya vi, y por eso no cuenta a favor

* Con 36 salidas y 20 episodios, el origen que queda detrás de una protesta manda 12 % menos esa semana y la siguiente, de 35 % menos a 11 % más. No se distingue de cero.
* En las ciudades que quedan detrás, la comida fresca no se ve subir con un cierre corto: 0,9 % (de −0,4 a 2,1).
* En el paro de marzo y abril de 2022 los precios subieron 16 a 18 % en todo el país, con corte y sin corte. En el bloqueo del sur de 2022-23 subieron mucho en tres ciudades del sur.
* **No he visto** el precio mayorista de Lima alrededor de los cierres por protesta.

## Por qué puede salir cerca de cero aunque un cierre encarezca

Nadie sabe cuánto duró cada cierre. Faltan las vías en concesión antes de 2023, que son casi toda la Panamericana cerca de Lima y la Carretera Central. El camión puede esperar o dar la vuelta. Y el precio de un cierre que se vio venir ya subió antes del lunes.

---

# Lo que salió

Abierto una vez, el 2 de enero de 2027, a las 00:58 de Lima, después de subir lo de arriba (`37fe0402c`).

| | Cifra | 95 de cada 100 | Supera a | Con la regla |
|---|---|---|---|---|
| **S4. Precio, contra los otros alimentos** | **2,6 %** | −1,1 a 6,7 | 91,5 de 100 | **Falla:** pedía 95 |
| Precio, sin comparar | 6,0 % | 2,7 a 8,2 | 100 de 100 | Va para el mismo lado |
| Las dos semanas de antes | −0,7 % | −5,6 a 5,1 | – | No venía subiendo |
| Sin uno de los episodios | 2,1 a 3,2 % | – | – | No cambia de signo |
| **S5. Por los eslabones** | 3,0 % | – | – | **No se puede saber.** La diferencia con el directo es −0,4 (−3,7 a 4,0) y la regla pedía ±1,3 |

**S4: no se ve, y una subida de menos de 5 % no se vería.** El rango deja lugar a lo que se publicó en Colombia y a lo que dicen nuestros eslabones.

**El 2,6 % puede quedarse corto** (lo vio Métodos al revisar). Se compara con los otros alimentos de la misma semana. Si la gente deja el que falta y compra los otros, esos también
suben, y esa parte se resta. Con estos datos no se puede separar cuánto es.

**S5: el producto de eslabones no se publica.** Da casi lo mismo que el directo, y eso no prueba nada: con rangos así, casi cualquier par se parece.

* **El 6,0 % sin comparar no es el efecto del cierre.** En esas semanas sube toda la comida fresca, también la que no viene por la vía cerrada. Puede ser el mismo paro en otras vías, el diésel o la época. Usarlo sería contar como efecto lo que les pasó a todos.
* Salen 16 episodios y no 17: aquí entran también los alimentos a los que les toca menos de 5 %, y dos episodios se juntan.

## Lo que apareció sin buscarlo, y no aguantó

Para S5 había que medir cuánto menos llega. Salió **6,5 % menos (de 12,5 a 2,5)**, más que con 999 de 1 000 fechas falsas. La regla no le había puesto veredicto, así que se atacó antes de decirlo:

| Ataque | Qué sale |
|---|---|
| Las dos semanas de **antes** del cierre | Ya llegaba 3,9 % menos (8,8 a 0,8) |
| Sin las semanas del bloqueo del sur, de diciembre de 2022 a marzo de 2023 | 3,5 % menos, igual que antes de un cierre. El precio queda en 1,2 % |
| Sin todo ese episodio, de setiembre de 2022 a febrero de 2023 | 1,8 % menos |

**No es un efecto de «cerrar la vía»: es un caso, el bloqueo largo del sur.** Coincide con lo que ya dice la página: por pocos días no se ve; por semanas, sí.

Programas: `revision/sistema/efectos-s4-s5/`, en la carpeta del proyecto. Cuando Provías o el reporte diario del MTC junten cierres largos de una vía que carga, esta misma cuenta se puede repetir.
