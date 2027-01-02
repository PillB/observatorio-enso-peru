# Límites, comprobaciones y pendientes del Tablero

Aquí va lo que el equipo tiene que saber y la pantalla ya no dice. El Tablero conserva pocas palabras junto a cada cifra: la fecha,
la fuente, la unidad, «sin datos», «no oficial» y «provisional». Una prueba (`python/tests/test_tablero_sin_pendientes.py`) no deja
que estos textos vuelvan a la pantalla.

Regla para escribir un texto nuevo: si explica cómo leer la cifra, va en la pantalla y en pocas palabras. Si dice qué no se pudo
probar, qué falta hacer, quién lo pidió o quién lo tiene que aprobar, va aquí.

## Lluvia prevista

- **La de más de 20 mm va corregida.** Del 13 al 27 de diciembre de 2026, cuando el modelo dijo 60 % o más para los días 1 a 3
  (75 % en promedio), pasó en el pluviómetro 31 de cada 100 veces. Por eso casi nunca se ve más de 50 %: ni cuando todos los
  pronósticos coinciden llueve tanto en cada punto de la celda.
- **Las de 50 y 100 mm van como las da el modelo**, que también suele dar de más. No se corrigen porque ninguna corrección mejoró en
  todos los plazos y bajarlas podría callar un aviso.
- **Un número bajo no es un «no».** El 22 de diciembre de 2026 cayeron 130 mm en Piura y el modelo daba 27 % de pasar de 50 mm con 36
  horas de anticipación.
- El modelo habla de una celda de unos 28 km y el pluviómetro, de un punto: una parte de la diferencia es esa.
- Una fila con menos de 30 casos comparados sale «s/d» en «¿Acierta?»: todavía no se sabe cuánto acierta.
- Los avisos los emite el SENAMHI. El estudio está en [`prueba-lluvia.json`](prueba-lluvia.json).

## Tormentas: satélite

- Es una proyección experimental. Pronostica lluvia, no inundación ni huaico, y no reemplaza los avisos del SENAMHI ni las órdenes de
  Defensa Civil.
- El cálculo corre en una sola computadora. Si está apagada, el pronóstico vence y no se sabe si hay tormentas.
- El satélite no ve toda la lluvia fuerte: puede llover fuerte sin que aparezca.
- La comparación con pluviómetros son dos semanas de una sola temporada, con el modelo ajustado solo hasta octubre. El pluviómetro da
  la lluvia de todo el día: no dice si la hora de la marca fue la correcta.
- Para dar por firme lo comprobado en vivo hacen falta 40 días con lluvia fuerte.
- Donde el examen final salió peor que la prueba larga, se publica el examen.

## Tormentas: radar

- Es un pronóstico experimental. Mueve la lluvia que vio el radar y no sabe de la que nacerá.
- Todavía no está medido cuánto acierta. Sirve para ver hacia dónde va la lluvia, no para decidir solo con esto.
- Un radar queda fuera mientras marque lluvia donde el satélite no ve ninguna. Vuelve a dar horas y lugares cuando se compruebe que lo
  que marca es lluvia.

## Ríos, cauces y huaicos

- «Cauces cerca» solo trae los que tienen nombre y pasan del largo mínimo: faltan quebradas conocidas.
- Un nivel crítico no confirma un desborde. La estación mide el nivel del agua.
- El Tablero se actualiza cada hora: no sirve de alerta temprana y no reemplaza a la del SENAMHI, el INAIGEM o el INDECI.
- Los huaicos ya ocurridos salen de los reportes del COEN y de lo que el equipo registra a mano.
- El total de huaicos es un mínimo: un tramo reparado antes del 20 de diciembre de 2026 no está en la historia.
- En la comparación de desbordes, que no se halle uno confirmado no es lo mismo que ninguno: no prueba que el río no se desborde ahí. Se
  buscaron sobre todo crecidas que llegaron al rojo, así que puede faltar un desborde con menos agua.
- El nivel de aviso sugerido para un río avisa antes que el rojo de hoy. No asegura que avise antes del desborde, y el rojo publicado
  puede haber cambiado después de leerlo.

## Agua

- El retorno es el que anuncia la empresa: no confirma que el agua volvió.
- Los registros seguidos de una misma zona se cuentan como un solo corte: no se sabe si el agua volvió entre uno y otro.
- El corte que parece anotado dos veces, con otro código, cuenta una vez. Se deduce de sus registros y la SUNASS no lo ha confirmado.
- Algunas empresas dejan de registrar: ahí puede haber cortes que no salen. Que no haya una nota de prensa no prueba que haya agua.
- Un corte sin distrito es uno cuya ficha todavía no lo trae.

## Luz

- Las empresas registran con horas de retraso: los cortes de las últimas horas pueden faltar.
- Un corte sin hora de retorno no prueba que siga cortado: la empresa pudo no anotarla.

## Combustible

- Los precios son declarados: no dicen si hay combustible ni qué grifo se quedó sin él. Los de hoy pueden ser otros.
- Que ningún grifo registre un precio no quiere decir que no haya.
- Un cambio pequeño puede venir de que lo declararon otros establecimientos.
- Una emergencia de suministro del MINEM no quiere decir que ya no haya: se prioriza a los hogares.
- La comparación con meses pasados no dice cuánto costará.

## GLP vehicular

- **Es una señal a prueba, sin confirmar.** Con los registros de septiembre a diciembre de 2026 dio cinco señales en 1821 días de
  provincia: cuatro del desabastecimiento de fines de diciembre y una sin explicación conocida. Son pocos casos.
- En febrero de 2027 se revisa si acertó, con los registros de enero y la misma regla. Si no pasa, se apaga la señal; las cuentas por
  provincia se siguen guardando, sin mostrarse, para buscar una regla que sirva en enero de 2028.
- **No ve un desabastecimiento de todo el país.** Compara cada provincia con las demás. Si callan grifos en todo el país, la señal se
  esconde, y no distingue si falló el registro o si falta GLP. Uno nacional que callara a menos de la cuarta parte de los grifos no la
  esconde.
- «Ninguna provincia revisada se aparta del resto del país» no quiere decir que haya GLP: dice que en ninguna callaron muchos más grifos que en el
  resto.
- Un grifo puede callar por un feriado, una falla del registro o un cierre. Por eso se dice «posible».
- No mira balones, gasolina ni diésel. Revisa unas 15 provincias; en las demás hay menos de 12 grifos con GLP.
- Cómo se calcula, de dónde sale y cómo se apaga: [glp-senal.md](glp-senal.md).

## Medicinas

- La Contraloría visita pocos establecimientos: donde no hay nota, no se sabe. Su lista no trae a todos los que tienen faltantes.

## Vías y desvíos

- El resumen de la fuente viene cortado y no lista todas las vías con demora: el detalle está en cada nota.
- Falta revisar los planes de desvío de algunos departamentos: puede haber desvíos que no salen.
- «No se encontró» quiere decir que no vimos un desvío publicado. No prueba que no exista.

## Alimentos

- Que llegue menos a Lima no prueba que falte: el producto pudo venderse en otra ciudad, o directamente a supermercados y molinos. Una
  semana con feriado también trae menos.
- El costo sirve para comparar departamentos. No indica cuánto dinero necesita una familia: faltan el pan, sin precio publicado, y las
  comidas fuera del hogar.
- Un alza con pocos registros de precio conviene confirmarla en el mercado. Un salto de un día puede deshacerse al siguiente.
- Un salto de tres veces o más en la producción se marca «salto atípico»: hay que verificarlo en la fuente.
- Cuando una ciudad deja de reportar un precio, hay que verificar si falta el producto o solo el dato.
- Los primeros lugares donde verificar cosecha, vías y otros destinos de venta son los que bajaron más su envío.
- Si se usan solo los precios diarios del SISAP, Apurímac, Huancavelica, Junín y Piura también son críticos, con un alza algo menor, de
  13 a 14 %; de La Libertad y Tacna falta ese contraste.
- El mes en curso sigue abierto: sus promedios pueden cambiar. El periodo «temporada» todavía no se rehace solo; los otros, sí.
- Los datos diarios empiezan el 18 de noviembre de 2026: no permiten comparar con el año anterior.
- La producción agrícola por departamento es de sus seis alimentos principales, no de todo lo que se vende.
- «Sin nivel» no significa que el departamento esté estable.
- El motivo de un alza sale solo si tiene fuente oficial.

## Diez visores de alimentos

La guía está en [visores.md](visores.md).

- **Las cifras son una foto.** La hizo una persona con las series de trabajo y no se renueva sola. Pasado su plazo, cada visor dice
  «Atrasado». Para que se renueve hace falta un flujo diario que escriba el archivo y lo pase por `tools.tablero_visores`.
- **Ninguno muestra un precio futuro.** Se probaron varios modelos y ninguno le ganó a «el precio sigue igual». Lo que se ve son cuentas de
  veces pasadas, y una cuenta de veces pasadas no es la probabilidad de esta vez.
- **Que dos cosas se muevan juntas no prueba que una cause la otra.** La pantalla separa lo medido de lo supuesto.
- El control del precio mira que una semana no salte de golpe. En Lima, un precio publicado al doble por error puede pasar sin aviso.

| Visor | Qué no dice |
|---|---|
| 1. El motor | Cuánto va a subir ni cuándo. El empujón por juntarse todavía puede ser casualidad |
| 2. Los ríos de comida | Cuánto subiría el precio con el cierre. Las rutas son las más probables, no las que siguió cada camión |
| 3. Las capas del Perú | Cuánto pesa cada capa. Las fechas no son las mismas en todas |
| 4. El país en bloques | Por qué subió. En ciudades con dos o tres variedades el número es menos firme |
| 5. La red de causas | Que una cosa cause la otra, ni cuánto subirá el precio. Las cuentas de sus uniones se rehacen una vez al año |
| 6. El tablero de señales | Cómo se empujan las señales entre sí. Algunas llegan con meses de atraso |
| 7. La cascada | Qué causó la diferencia, ni por qué camino ni en qué día |
| 8. El punto de quiebre | Por qué saltó otras veces. Solo mira dos cosas a la vez |
| 9. La loma del cultivo | Cuántas toneladas se pierden. Falta la papa de la sierra: no hay una estación al día en esa zona |
| 10. La bifurcación | Qué comprar ni cuándo, ni qué medida funciona. Casi todas las veces parecidas son de otros alimentos y por otras causas |

## Dengue

- Cuando un brote crece muy rápido, el modelo se queda corto: conviene usar el orden y el rango, no la cifra sola.
- Estar fuera de las listas no es estar libre de dengue: una parte de los brotes empieza en distritos que no estaban.
- El orden por habitante no se probó aparte: lo probado son los casos esperados.
- El agua no ordena las listas: se probó y no mejoró el pronóstico por distrito.
- No está probado que ordenar distritos evite casos. Lo probado es dónde caen.
- En la realidad cabe esperar algo menos que en la prueba: simula el atraso con que llegan los casos, y la forma del modelo se eligió
  mirando esos mismos años.
- Los mapas del registro en vivo no ven los conteos de 1 a 4 personas. En las pruebas, verlos les dio 1,2 puntos más de los brotes (el de 4 semanas) y 2,4 (el de 2): hay que restarlos de la ventaja del modelo.
- Una lista guardada ya no se puede cambiar.

El método completo está en [`dengue.md`](dengue.md).

## Estaciones de lluvia

- Un pluviómetro que marca cero cuando alrededor llueve es una duda sobre la medida, no una falla comprobada. Mientras dure, su cero no
  prueba que no llovió.
- Donde no hubo días de lluvia no se puede comprobar si el aparato mide.

## Color, avisos y prensa

- El color es un acuerdo del equipo. Un tema sin color no está bien: le falta un dato o el equipo no tiene corte. El verde no garantiza
  que no pase nada.
- Cuando no se pueden leer los avisos oficiales, el Tablero no sabe si hay alguno. Que no haya uno vigente no quiere decir que no haya
  peligro.
- Las emergencias recientes y los avisos del sitio son los que se pudieron leer, no todos los del país.
- El pronóstico de un indicador sale cuando hay cuatro semanas de prueba: con menos no se sabe qué método acierta más.
- Una vía cerrada pudo abrirse después del último reporte. Los fallecidos son un mínimo: puede haber más sin reportar.
- Lo dicho por la prensa no está comprobado y no cambia ninguna cifra ni color.
- Si una fuente no trae datos nuevos, en su página puede haber algo más reciente.
- Cómo se decidió cada umbral está en [`umbrales/`](umbrales/).
