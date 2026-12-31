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

Hasta las 17:41. Las notas se leyeron en la web; ninguna trae coordenadas.

| Dónde | Qué hay | Qué falta |
|---|---|---|
| Lima y Callao, buses | La ATU anunció 21 puntos el 23 y 24 de diciembre y [publicó sus mapas](https://x.com/ATU_GobPeru/status/2135749073952981391) el 23 | Los mapas muestran 20, y están los 20. El que falta no se pudo identificar |
| Lima, corredores y Metropolitano | Desvíos y recortes anunciados del 20 al 22 de diciembre | En los corredores la nota nombra algunas calles y termina en «entre otras»: la página lo dice |
| Los otros 23 departamentos | Se buscó en los 23. 19 tienen al menos una ruta o la ven pasar | Amazonas, Áncash, Loreto y Tumbes no tienen ninguna; en Áncash y Tumbes, Sutran tiene grupos de rutas que no se pudieron leer |
| Cierres sin desvío | 21, con su fuente | Uno más, Tarapoto a Yurimaguas, no se publica: no quedó una dirección que se pueda abrir |

El [mapa de Sutran](https://alertasviales.sutran.gob.pe/) dibuja 20 grupos de rutas alternas. Su servicio de datos contesta que no hay acceso autorizado, así que no se copia: la página enlaza el mapa. Para usar sus líneas hay que pedírselas a Sutran.

## Por qué no se dibuja el recorrido

La página dice las calles y los pueblos por donde se va, y marca dónde está el cierre: el centro del distrito o de la provincia, no el punto exacto. No dibuja la línea. Ninguna fuente publica sus coordenadas: los mapas de la ATU son dibujos, no datos. Una línea hecha a ojo podría mandar a alguien por la calle que no es.

El trazado sobre las calles de OpenStreetMap se revisa aparte y entrará en otro cambio. Entonces cada línea dirá «trazado nuestro» y «© colaboradores de OpenStreetMap», y la ruta cuya descripción no aclare una calle se quedará sin línea.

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
| El color del mapa no tiene dato | El mapa sigue, sin color y con sus desvíos, y lo dice | Nada: lo dice esa capa |
| Llega un campo nuevo que la página no conoce | Nada cambia | Nada |

La lista se vuelve a pedir cada 30 minutos, porque un televisor deja la página abierta por días. Si falló, se pide al minuto siguiente.

Cada semana `tools.check_links` abre las páginas de donde salió cada ruta. Una que ya no existe abre un aviso para el equipo, que dice que se busque otra fuente o se pase la ruta a «Sin confirmar».

## Cómo se actualiza

A mano, en `desvios.json`. Cada ruta lleva: `id`, `tipo`, `estado` (`previsto`, `indicada`, `limitada`, `duda`, `abriendo`, `pasada`), `lugar`, `codigo` (distrito o provincia del cierre), `pasa` (otros departamentos que atraviesa), `porque`, `sentidos`, `vehiculos`, `emisor`, `oficial` (`false` si no lo es), `fecha`, `confirmada`, `fuentes`, `aviso`, `ojo` y `nota`. Un sentido con `parcial` nombra solo algunas calles; con `lista`, sus piezas no son un orden de paso.

Al revisar la lista se cambia también `revisado`, y `confirmada` en cada ruta que se volvió a ver. Ninguna fecha puede pasar de `revisado`.

`tablero-desvios.test.mjs` revisa que cada una esté completa, con una fuente que se pueda abrir y un lugar que el mapa conozca. No puede revisar que sea verdad: eso lo hace quien lee la fuente.
