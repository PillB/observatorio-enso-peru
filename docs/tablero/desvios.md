# Desvíos, rutas alternas y planes de contingencia en el mapa de «Cómo amaneció»

El botón «Desvíos», debajo del mapa, muestra por dónde ir cuando una vía se cierra. Viene apagado. En el país sale cuántas rutas tiene cada departamento; al tocar uno, sus rutas, con una marca donde está el cierre.

**No son avisos.** Una marca no dice que hoy haya un cierre: la mayoría son planes para cuando lo haya. Por eso no usan los colores de los niveles y no cambian ninguna cifra, titular ni color del mapa.

## Los tres tipos

Se separan por lo que son y no por cómo los llame cada institución, porque cada una usa la misma palabra para cosas distintas.

| Tipo | Qué es |
|---|---|
| Desvío | Rodear un punto cerrado sin dejar la zona |
| Ruta alterna | Llegar al mismo lugar por otra carretera |
| Contingencia | Un servicio que se corta o cambia, un pase por horas o un cierre previsto |

## De dónde sale cada ruta

1. **La lista revisada a mano**, `public/assets/capas/desvios.json`. La página la pide recién al encender la capa.
2. **El reporte diario del MTC**, que ya lee el robot: cuando la fila de una vía cerrada trae «Ruta alterna», sale sola, con la fecha del reporte.

## Qué se leyó el 30 de diciembre de 2026

Hasta las 17:41, y el mapa de Sutran a las 22:30. Las notas se leyeron en la web; ninguna trae coordenadas.

| Dónde | Qué hay | Qué falta |
|---|---|---|
| Lima y Callao, buses | La ATU anunció 21 puntos el 23 y 24 de diciembre y [publicó sus mapas](https://x.com/ATU_GobPeru/status/2135749073952981391) el 23 | Los mapas muestran 20, y están los 20. El que falta no se pudo identificar |
| Lima, corredores y Metropolitano | Desvíos y recortes anunciados del 20 al 22 de diciembre | En los corredores la nota nombra algunas calles y termina en «entre otras»: la página lo dice |
| Los otros 23 departamentos | Se buscó en los 23, dos veces y por separado: la segunda, en las notas de octubre a diciembre de gob.pe, que incluyen a las municipalidades. Con las del mapa de Sutran, 21 tienen al menos una ruta o la ven pasar | Amazonas y Loreto no tienen ninguna en la lista; el MTC escribió una para Jamalca, en Amazonas, y llega con su reporte. El grupo «Tumbes - Piura» de Sutran solo trae rutas de Piura |
| Mapa de Sutran | 20 grupos de rutas alternas. La Carretera Central y Lima a Arequipa ya estaban; de los otros 18 van 30 rutas, todas «Sin confirmar» | Siete no van: abajo dice cuáles y por qué |
| Tumbes | El puente aéreo de la Fuerza Aérea y el cruce en botes entre Talara y Lobitos o El Ñuro | No hay paso por tierra. No se encontró el horario del buque anunciado |
| Cierres sin desvío | 21, con su fuente | Uno más, Tarapoto a Yurimaguas, no se publica: no quedó una dirección que se pueda abrir |

### Las 30 rutas del mapa de Sutran que nadie confirmó

El [mapa de Sutran](https://alertasviales.sutran.gob.pe/) nombra sus rutas alternas y los pueblos por donde van. Su servicio de datos contesta que no hay acceso autorizado, así que **sus líneas no se copian**: aquí se leyó el texto público del mapa y cada recorrido se trazó de nuevo sobre las calles de OpenStreetMap. Pueden no coincidir metro a metro con las de Sutran.

Van con el estado «Sin confirmar» porque nadie más confirmó que hoy estén abiertas, y el propio mapa puede ir atrasado: ese día seguía marcando la Carretera Central, que el ministro había dado por abierta el 26. Cada una dice el día y la hora en que se leyó, y pide preguntar antes de ir.

- **La que usa una vía que Sutran marca cortada lleva `interrumpida`.** Son seis: Pisco a Huancayo, tres de Piura y dos de Huancavelica. Su línea va a puntos y no se ofrece para rodear otro cierre. Ese corte no pasa a la lista de vías cerradas: lo dice una sola fuente.
- **Siete no van.** Jauja a San Ramón por la JU-104 y por Tarma, dos hacia Villa de Arma, Canta a Villa de Pasco, Soritor a Rioja y Tambogrande a Chulucanas. Las seis primeras usan una vía que el mismo mapa marca interrumpida, y en Tambogrande no había paso ese día.
- **Las dos de Huancavelica ya se habían leído en la prensa.** Van una sola vez cada una. Una prueba compara todas las líneas del país, dos a dos, y no deja dibujar la misma con otro nombre.
- **La Quebrada Honda de Sutran es la de Huancayo**, PE-3S km 118 a 126, y no la de Arequipa.

## El dibujo de cada recorrido

Al abrir una ruta con línea se ve su plano. Hay de dos clases:

- **En la ciudad:** las 19 rutas de la ATU, que son sus 20 puntos. Cada sentido lleva su línea, sus flechas, dónde empieza y dónde vuelve a su ruta. Se puede resaltar un sentido y acercar el plano.
- **Entre ciudades:** 38 rutas, sobre el contorno del país. También salen como líneas en el mapa; al tocar una se abre su ventana. El trazo dice qué tan segura es, y la leyenda nombra solo los que se ven:

| Trazo | Qué es |
|---|---|
| Línea llena | Se usa hoy |
| A rayas | Un plan, o una indicación que falta confirmar hoy |
| Delgada y cortada en tramos cortos | Nadie confirmó que esté abierta. También va así un estado que la página no conoce |
| A puntos | Tiene un corte: un cierre en su misma vía, o `interrumpida` |

`claseVia` lo decide una sola vez, y el mapa y la ventana usan lo mismo.

«Plano de Lima y Callao» abre los 20 puntos juntos. El plano no sabe en qué ventana está: `planos.js` recibe dónde dibujarse (`sitio`), y se puede mudar de lugar sin tocar lo demás.

### Cómo se trazó

Ninguna fuente publica coordenadas: los mapas de la ATU son dibujos. Nadie dibujó una línea a mano. En `python/tools/trazos_desvios.json` está por qué puntos pasa cada ruta y qué calles nombra el plan, y `trazado.py` busca el camino entre ellos en las calles de OpenStreetMap: respeta el sentido de cada calle, no entra en la ciudad al paso a desnivel que se inunda y prefiere las calles que el plan nombra.

Se comprobó de tres maneras:

1. **Otro buscador de caminos**, OSRM, con los mismos puntos: entre 95 y 100 % de cada línea cae a menos de 12 m de la suya. Angamos hacia el este coincide en 81 %; lo demás va por el carril de al lado, a 13 m o menos.
2. **El dibujo de la ATU**, puesto encima con sus esquinas como referencia: cada zona cae donde debe. En los puntos del eje norte el dibujo está corrido hasta 270 m, así que ahí solo sirve para ver el sentido y las calles.
3. **El texto de la ATU**, calle por calle: una prueba revisa que cada línea pase por las calles que nombra.

Donde no coinciden, el plano lo dice:

| Dónde | Qué pasa |
|---|---|
| La Marina con Brasil | El dibujo va por General Salaverry y la rotula «Gregorio Escobedo». La línea sigue el texto: Juan de Aliaga y Gregorio Escobedo |
| Gambetta con la Panamericana Norte | El texto manda por Copacabana y Playa Hermosa hacia Ancón; el dibujo, de norte a sur. Van los dos. Hacia el Callao, el retorno en la avenida Próceres lo dedujimos |
| Nombres | Agustín La Rosa Lozano, Salvador Allende, Guadalupe y las auxiliares tienen otro nombre en OpenStreetMap |
| Separadora Industrial | En OpenStreetMap la calzada por donde va la línea termina en Velasco y sigue la de enfrente, por el puente: la línea se corta ahí. El texto dice «ambos sentidos» y el dibujo solo muestra uno: el de sur a norte lo dedujimos |

**Una línea no pasa dos veces por el mismo tramo.** Si pasa, un punto quedó mal puesto: en la calzada de enfrente, y entonces la línea da la vuelta a la manzana para tocarlo, o lejos de la carretera, y entonces entra y sale. `sin_vueltas` detiene el armado y dice en qué ruta y entre qué dos puntos. Así se encontraron tres errores que ya estaban dibujados: Benavides hacia el norte recorría 215 m dos veces, y de Cañete a Huancayo y de Lima a Arequipa la línea entraba a un pueblo y volvía. Entre ciudades, un punto puede llevar su propio `radio`, en metros: cuánto se puede apartar de él la carretera.

### Qué no lleva línea

- Los corredores y alimentadores: la nota no nombra todas las calles, o el servicio solo se corta.
- Ilo a Tacna: la nota nombra pueblos, y entre Ilo y El Fiscal el mapa solo muestra la vía que la Policía pide evitar.
- Las rutas que llegan del reporte del MTC.
- Los tramos que le faltan al mapa de calles. Palma de Espino a Mamahuaje va en dos pedazos, y Sausacocha a Calemar y Tzomaveni a Puerto Anapati acaban en el río: no se dibuja un puente que no se ve.

La ventana de esas rutas lo dice.

### Las vías cerradas y las rutas, juntas

«Vías cerradas» es otra opción de la capa y se puede ver a la vez que las rutas. Pone una cruz en el centro del distrito de cada vía cerrada o con límite, según el reporte del MTC, la lista revisada a mano y las rutas en uso. Al tocarla se ve por dónde ir, o que no se encontró una ruta.

De cada carretera trazada se sabe por qué distritos pasa y con qué código de vía. Si un cierre cae en uno de esos distritos y en la misma vía, la página dice que **la ruta alterna también tiene un cierre**, la línea va a puntos y esa ruta no se ofrece para rodear otra vía: se nombra con «No vaya por aquí». Si el cierre no dice su vía, dice que hay un cierre en ese distrito y que no se sabe si es la misma. Si dice otra, no se avisa. El MTC escribe algunas vías por su nombre («Interoceánica Sur», «Carretera Central»): cada nombre vale por todos sus códigos. Donde el mapa de calles no trae el código de la vía, no se puede descartar y se avisa como posible. Cada línea acaba a la entrada de la ciudad, hasta 2,5 km antes del punto: el distrito de cada punta va sin código, así que un cierre ahí también sale como posible. De una ruta sin confirmar a veces solo se sabe la provincia del cierre: entonces no se ofrece para un distrito de esa provincia, porque puede ser por otra vía. Solo sirve para las 38 rutas con línea entre ciudades: la que no tiene línea, o el día en que no llega el reporte del MTC, lo dice en su ventana.

### Licencia y cómo rehacerlo

Las calles son de OpenStreetMap, con licencia ODbL 1.0. Cada plano dice «Trazado nuestro sobre las calles de © colaboradores de OpenStreetMap» y la fecha de los datos. Los archivos de `public/assets/capas/desvios/` son una base derivada y siguen con esa licencia.

Se bajaron el 30 de diciembre de 2026 de la copia de Overpass de `maps.mail.ru`, porque `overpass-api.de` y `download.geofabrik.de` cortaron la conexión. Las líneas de Benavides, Separadora con El Sol, Cañete a Huancayo y Lima a Arequipa se corrigieron el 31 de diciembre con las mismas calles, tomadas de la copia de OpenStreetMap del 16 de diciembre que publica [Overture Maps](https://docs.overturemaps.org/guides/transportation/), porque los servidores de OpenStreetMap ya no respondieron desde aquí. Rehechas con esa copia, 37 de las 41 líneas de la ciudad salen idénticas y las corregidas caen a menos de 2 m de las calles ya publicadas; por eso solo cambian esas cuatro y la fecha de los planos sigue siendo la del 30.

Las 30 rutas del mapa de Sutran se trazaron con esa misma copia del 16 de diciembre. Cada una lleva su fecha (`osm`), y su plano la dice.

Las calles no van en el repositorio (45 MB, y 14 MB las de esas 30). Para rehacer los planos:

```
cd python
python -m tools.build_trazos_desvios --vias CARPETA
```

`CARPETA` lleva seis archivos `.json.gz`: `lima-callao`, `peru-autopistas`, `peru-troncales-primarias-secundarias`, `terciarias-centro`, `caminos-alternos` (las 30 de Sutran) y `puntos-departamentos` (este solo para revisar). Cada uno es `{"fecha_osm", "vias": [{"id", "n": [nodos], "g": [[lon, lat]], "t": {etiquetas}}]}`.

En `trazos_desvios.json`, una carretera puede llevar `red` (con qué archivo de calles se traza, si no es el de todas), `sigue` (los puntos de otro pedazo, donde falta la vía) y puntos sin nombre, que solo guían la línea y no salen en la página.

## Cómo se dice qué tan al día está

| Dice | Cuándo |
|---|---|
| Solo si se cierra | Un plan. Vale 45 días desde su fecha |
| Indicada | Alguien mandó usarla por un cierre. Vale tres días desde la última nota que lo confirma (`confirmada`, o `fecha`) |
| Con restricción | Se usa, pero no es un paso libre: por horas, por turnos, solo livianos o con un corte en la misma ruta. Vale tres días |
| Sin confirmar | Hay motivos para dudar de que hoy se pueda pasar. No cambia con los días: hay que volver a mirar |
| Todavía no se abre | Se anunció y no está lista |
| De un cierre anterior | Fue la medida de otro cierre. Queda como referencia, no como indicación |
| Puede haber cambiado | Pasó su plazo, su fecha no se entiende o es de un día que no llegó, o su estado no se conoce |

**Lo que vale por días lleva el día en que se vio.** «Indicada» a secas es de hoy. Desde el día siguiente dice «Indicada el 30 dic; falta confirmar hoy», con el color de lo atrasado. Un cierre que pasó su plazo dice «Cerrado el 24 dic; puede haber cambiado», para que nadie lo lea como abierto. Los planes de temporada no se confirman cada día.

La lista entera dice cuándo se revisó. Si pasan más de tres días sin que nadie la revise, pide preguntar antes de salir.

- **Lo que no viene de una autoridad dice «no oficial».** Es el caso de las rutas que dan gremios, vecinos o la prensa.
- **Toda restricción va junto a la ruta.** `aviso` la dice en 60 letras o menos y sale en la lista, al lado del nombre, y al pasar por la marca. `ojo` la explica y sale antes que el recorrido, en la ventana y en la tabla. Una ruta con uno lleva el otro. Ejemplo: en Piura se mandó a la gente al puente Bolognesi, pero el plan de la ciudad lo cierra desde 1900 m³/s y el río pasó esa medida. La página no lo presenta como paso seguro.
- **Si la misma entidad dice dos cosas, van las dos.** En el bypass de Gambetta con la Panamericana Norte, el mapa de la ATU da un sentido y el texto de su nota, el contrario. La página lo dice y pide confirmarlo.
- **Una ruta puede pasar por donde otra pide no ir.** De Ilo a El Fiscal, el mapa solo muestra la Costanera Norte, que la Policía recomendó evitar el 30 de diciembre. La ruta de Ilo a Tacna lo advierte.
- **Lo que dedujimos se dice.** Que las rocas de Cocachacra o las obras de Santa Rosa estén en una ruta sale de su kilómetro, no de una nota. Que la ruta de Ilo a Tacna use la Costanera Norte sale del mapa.
- **Una ruta del reporte del MTC va como la escribió el MTC.** La ventana dice que no se revisó si en ella hay otro cierre.
- **Un departamento sin rutas dice cuándo se buscó.** Que no salga ninguna no prueba que no exista.

## Qué pasa cuando algo llega mal

`desvios-lee.js` revisa la lista campo por campo antes de usarla. La página y la prueba usan la misma regla, así que un error se ve antes de publicar.

| Qué pasa | Qué se ve | Qué queda en la consola |
|---|---|---|
| Una ruta o un cierre tiene un campo que no se entiende | Sale todo lo demás, y la lista nombra lo que se apartó | Cada campo malo, qué tenía que ser y qué trajo |
| Falta una parte de la lista, no trae ninguna ruta o no se entiende ninguna | «La lista de desvíos no cargó» | Todas las partes que faltan |
| La red falla o no contesta en un minuto | Queda la última copia, con la hora en que se leyó | El motivo, una vez mientras no cambie |
| Una hora del reporte del MTC no se entiende | Sus vías siguen en el mapa, con «Puede haber cambiado» y «La fuente no dice el día» | Nada |
| A un plano le falta una parte | «El plano no cargó», con un botón para volver a pedirlo. El recorrido escrito sigue debajo | Nada |
| El color del mapa no tiene dato | El mapa sigue, sin color y con sus desvíos, y lo dice | Nada: lo dice esa capa |
| Llega un campo nuevo que la página no conoce | Nada cambia | Nada |

La lista se vuelve a pedir cada 30 minutos, porque un televisor deja la página abierta por días. Si falló, se pide al minuto siguiente.

Cada semana `tools.check_links` abre las páginas de donde salió cada ruta. Una que ya no existe abre un aviso para el equipo, que dice que se busque otra fuente o se pase la ruta a «Sin confirmar».

## Cómo se actualiza

A mano, en `desvios.json`. Cada ruta lleva: `id`, `tipo`, `estado` (`previsto`, `indicada`, `limitada`, `duda`, `abriendo`, `pasada`), `lugar`, `codigo` (distrito o provincia del cierre), `pasa` (otros departamentos que atraviesa), `porque`, `sentidos`, `vehiculos`, `emisor`, `oficial` (`false` si no lo es), `fecha`, `confirmada`, `fuentes`, `aviso`, `ojo`, `nota` e `interrumpida` (`true` si quien la publica marca cortado un tramo suyo; siempre con `ojo`). Un sentido con `parcial` nombra solo algunas calles; con `lista`, sus piezas no son un orden de paso.

Al revisar la lista se cambia también `revisado`, y `confirmada` en cada ruta que se volvió a ver. Ninguna fecha puede pasar de `revisado`.

`tablero-desvios.test.mjs` revisa que cada una esté completa, con una fuente que se pueda abrir y un lugar que el mapa conozca. No puede revisar que sea verdad: eso lo hace quien lee la fuente.
