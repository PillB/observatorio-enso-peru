# Clima y cultivos: lluvia, temperatura, siembras y límites

Lluvia y temperatura de cada semana en las 196 provincias, pesadas por las hectáreas de papa, cebolla, zanahoria, tomate y limón. Dicen qué tiempo hizo donde se siembra,
**no cuánto se perdió**: eso va en [Cuánto aguanta cada cultivo](#cuánto-aguanta-cada-cultivo). Lo que se siembra y se cosecha por departamento está en [su sección](#siembras-y-cosechas-del-midagri). Las series y sus notas van en la carpeta `datos/` del proyecto, no en el repositorio.

## Qué serie usar

| Serie | De dónde sale | Semanas | Para qué |
|---|---|---|---|
| `lluvia.total.pisco` | SENAMHI, [PISCOp v3.0](https://doi.org/10.6084/m9.figshare.32411886.v2), 0,1°, hecha con pluviómetros | 1981 a 2025 | Estimar y saber qué es lo normal |
| `lluvia.total.imerg` | Satélite de la NASA, IMERG, 0,1°, [versión rápida](#las-dos-versiones-del-satélite) | Junio de 2000 a la semana pasada | Lo único que llega a hoy. Falla mucho: ver abajo |
| `temperatura.*.pisco` | SENAMHI, [PISCOt v1.2.1](https://doi.org/10.6084/m9.figshare.35281606.v1), 0,1° | 1981 a 2025 | Estimar y saber qué es lo normal |
| `temperatura.*.estimada` | Cálculo propio: aeropuertos y modelo de la NASA | 2012 a la semana pasada | 2026 en la costa. En la sierra casi no mejora a lo normal |

Con `-papa`, `-tomate` y demás al final, la misma serie pesada por un solo alimento. **Nunca se une una serie con otra:** el cambio de fuente parecería un cambio del tiempo.

## Cuánto se le puede creer

* **El satélite deja de ver buena parte de la lluvia fuerte.** Del 13 al 29 de diciembre de 2026, en 68 casos los pluviómetros de una provincia juntaron en una semana lluvia como para deslizamientos; el satélite, en los mismos puntos,
  llegó a esa cantidad en 29. En Huarochirí midieron 31 mm y él vio 12. Por eso `cultivos_aparatos.py` decide en cada provincia si se muestra su cifra, si va con aviso o si no va.
* **Las lluvias muy fuertes de PISCO tampoco coinciden siempre con las de un aeropuerto:** en la sierra, entre 24 y 57 % de las semanas más lluviosas.
* **La temperatura estimada** se comprobó dejando fuera un año cada vez, de 2012 a 2025. En los valles de Barranca a Cañete yerra unos 0,9 °C por semana. En años calurosos se queda corta: entre 0,5 y 0,7 °C en las máximas de 2023.
* **2026 queda fuera de lo que aprendió:** desde julio la costa está más caliente que en cualquier semana de 2012 a 2025.
* **Los pesos son del censo de 2012.** Una zona que empezó a sembrar después no cuenta.

## Trampas de las fuentes

| Fuente | Trampa | Qué se hace |
|---|---|---|
| REDATAM del INEI (censo) | Con dos pedidos a la vez devuelve la tabla de otro departamento. El último distrito lleva pegado el resumen de todo | Se pide de a uno, se comprueba el departamento y se corta en el «Total» |
| PISCO | Las dos versiones salieron en noviembre y diciembre de 2026: nadie las tuvo antes | `publicado` lo dice. Ningún examen de pronóstico puede usarlas como dato de ese día |
| IMERG en AWS | Hasta el 30 de setiembre de 2025 trae la versión definitiva y desde el día siguiente la rápida, en el mismo archivo y sin decirlo | La historia se rehízo entera en la rápida: [Las dos versiones del satélite](#las-dos-versiones-del-satélite) |
| GEOS-IT en AWS | No trae ningún día de 2023 | Solo se usa en las semanas que MERRA-2 aún no tiene, llevado a lo que MERRA-2 diría (`_cosido`) |
| PISCOt | El archivo diario da a Lima 8 °C de mínima en agosto, todos los años. Su propia normal y el aeropuerto dicen unos 15. En todo el país, de junio a octubre, la mínima sale baja y la máxima alta, hasta 5 °C | `a_nivel` conserva cuánto se aparta cada semana y la pone sobre la normal de cada mes |
| PISCOt | En Huaral y Cañete la máxima salta a +7 °C en agosto de 1997, y la mínima no | Parece falla de una estación: no apoyarse en ese mes |
| CHIRPS y las API de NASA POWER y de HydroShare | Su `robots.txt` no permite esas rutas a un programa | No se usan |

## Las dos versiones del satélite

La NASA calcula la misma lluvia dos veces: la **rápida**, al día siguiente, y la **definitiva**, meses después y corregida con pluviómetros. **La definitiva terminó el 30 de setiembre de 2025** y no hay otra:
[la que sigue, la 08, se anunció para fines de 2026](https://gpm.nasa.gov/data/news/update-imerg-v08-transition-schedule-aug-2026) y el 1 de enero de 2027 no estaba en su catálogo. Lo que se lee cada día es la rápida. Hasta el 1 de enero de 2027 se comparaba con una historia en la definitiva.

**Cómo se supo.** Se bajó la rápida de todos los años ([SERVIR, de la NASA y USAID](https://climateserv.servirglobal.net/)) y se comparó celda por celda con el archivo de la NASA. De junio de 2000 a setiembre de 2025
coinciden de 32 a 79 de cada 100 celdas por mes; desde octubre de 2025, las 100.

| Qué cambia | Cuánto |
|---|---|
| La lluvia de un año en la costa norte y centro | De 0,7 a 2,2 veces la definitiva. En los campos de limón de Sullana, de enero a abril de 2023, 834 mm contra 519 |
| La de un año en la sierra y la selva | De 0,8 a 1,9 veces; en la suma de 24 años, de 3 a 6 % más |
| Desde cuántos mm por semana hace daño | En la costa sube: en el limón de Sullana, de 58 a 73. En la sierra casi no cambia |
| «Alimentos bajo lluvia dañina», 65 semanas desde octubre de 2025 | 9 de 325 cifras. La mayor, la papa del 16 de marzo de 2026: de 60,5 a 82,3 % de lo que llega a Lima. Las tres últimas de 2026, ninguna |
| La raya de 400 mm del limón | Nada: los mismos cuatro años la pasan, y ninguno queda entre 328 y 510 mm |

| Decisión | Por qué, y qué se paga |
|---|---|
| Toda la historia va en la rápida, y no corregida con un factor | De un año a otro la razón va de 0,7 a 2,2: no hay factor que sirva. Se pierden 1998, 1999 y medio 2000, con El Niño de 1998 adentro |
| Se usa la menos exacta de las dos | Con la rápida se encuentran 35 de cada 100 semanas de lluvia dañina de los pluviómetros (PISCO, 2000 a 2025), y con la definitiva 26. De lo que marcan, aciertan 31 y 33 de cada 100. Ninguna ve bien la lluvia fuerte |
| 41 días se toman del archivo de la NASA | SERVIR no los tiene: mayo de 2024, la primera semana de junio de 2014 y tres sueltos. 40 están en la definitiva; son meses secos en la costa |
| Si la NASA cambia de versión, la lluvia se detiene y lo dice | `cultivos_version.py` pregunta su catálogo en cada ronda. La 08 cambiaría las cantidades sin avisar. Mientras tanto sigue lo último bueno, con su fecha |

**Cuando salga la versión 08:** `python -m enso.cadenas.cultivos_rapida CARPETA` rehace la historia (unos 50 minutos) y se detiene si no es la misma versión que la de hoy. Después `cultivos lluvia` y `cultivos aprende`,
`efectos_entrega` para `lluvia-que-hace-dano.json`, la lluvia de `limon-lluvia.json`, y al final `VERSION` en `cultivos_version.py`. Lo que cambie pide otra firma.

## Siembras y cosechas del MIDAGRI

`cultivos_boletin.py` lee los cuadros por región del [boletín mensual](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) y del [anuario](https://www.gob.pe/institucion/midagri/informes-publicaciones/2730325-compendio-anual-de-produccion-agricola);
`cultivos_siembras.py` saca lo de cada mes. Hay siembras desde agosto de 2016 y cosechas desde enero de 2017, hasta octubre de 2026. Cada mes lleva dos cifras: la primera, con el día en que salió, y la de cierre, un año después (`-cierre`).

**No sirven para avisar de lo que va a llegar.** Hasta 2023, sembrar más o menos de lo usual en un departamento no cambió lo que mandó a Lima de 3 a 5 meses después: coinciden 0,05 sobre 1 (rango de 95 %, de −0,01 a 0,10; 1 400 casos).
Solo en zanahoria se ve algo (0,35). Tampoco coinciden las toneladas que el MIDAGRI da por cosechadas ese mismo mes (0,03). Sirven para saber **cuándo** siembra y cosecha cada lugar.

| Trampa | Qué se hace |
|---|---|
| El cuadro trae el acumulado de la campaña, no el mes | Se resta la edición anterior. Si sale negativo, ese mes no se dice |
| Una región que no informó aparece con cero o casi | 750 casos van en `cultivos-siembras-dudosas.csv`. En los 67 que se pueden contrastar con el mercado, la mitad mandó a Lima 101 % o más de lo usual: el campo existía |
| La primera cifra no siempre crece: 23 de 100 suben más de 10 % y 11 de 100 bajan más de 10 % | Una primera cifra se compara solo con primeras cifras |
| Las ediciones de diciembre de 2019 y enero de 2020 traen solo un mes | Se descartan solas: más de la mitad de sus acumulados baja |
| La cifra de cierre de un mes puede venir incompleta | Contra el cuadro 2.2.04 del INEI, nueve de cada diez meses quedan a menos de 3 %. No cuadran trigo de agosto de 2018 (89 % menos), papa de diciembre de 2023 (22 % menos), olluco de diciembre de 2024 (23 % menos), ajo de agosto y setiembre de 2024 y camote de enero a mayo de 2020. Para el país entero, mejor la del INEI |
| En siembras, «maíz amiláceo» lleva también el choclo, y «arveja» y «haba», la verde | La serie lo dice en su nombre: `maiz-amilaceo-y-choclo` |
| El limón es un árbol | No tiene siembras, solo cosecha y toneladas |

## Cuánto aguanta cada cultivo

`cultivos_limites.csv` tiene 12 reglas: alimento, etapa, límite, cuánto se pierde, qué pasa, qué se vio en el Perú, estudio y enlace. Salen de 77 cifras publicadas (`cultivos_limites_estudios.csv`), fijadas **antes** de mirar rendimientos.
`cultivos_limites.py` dice en qué provincias se pasa cada límite y, para la papa de la costa, en qué mes se vería en la cosecha.

**Solo la papa lleva cifra en la pantalla.** Cuando forma tubérculos, 4 a 8 semanas después de sembrar, pierde cerca de 7 % por cada °C de noche sobre 15 (entre 4 y 13). **Esa cifra sale de estudios, casi todos de otros países: no se midió aquí.** Se vería unos cinco meses después de sembrar. Su palabra es `asociacion`, no `efecto`.

| A favor | En contra |
|---|---|
| Región Lima, agosto a diciembre de 2023: 28 % menos por hectárea que de 2017 a 2022, con noches de 17 a 19 °C | Dentro de 2023 los meses no calzan: diciembre rindió peor que agosto, con noches menos calientes |
| Región Lima, 1997: 16 % menos que en 1995 y 1996 | Son dos años. La rancha, el agua y los precios también cambian en un año caliente |
| Ica, 2023: 4 % menos, con noches de menos de 15 °C | Ica, 1997: cuando mucho 27,7 t/ha, contra 27,9 y 32,3 de los dos años anteriores. Se esperaba que no bajara |
| En Lima, los otros cultivos casi no se movieron en 2023 | Arequipa rindió 16 % menos en setiembre y octubre de 2023 y 15 % menos en los de 2026, sus dos únicas bajas en diez años. De sus valles solo Islay, con 15 % de la papa, pasó los 15 °C: la regla espera de 4 a 6 % |
| **Setiembre y octubre de 2026, región Lima: 18 % menos** (23,5 t/ha contra 28,6), lo más bajo de diez años. Se había escrito antes de mirar: cerca de 21 %. Ica, 2 % más; se esperaba 0 | En setiembre casi no bajó (5 %) y en octubre bajó 35 %, con solo 177 hectáreas |
| | **Noviembre de 2024, región Lima: 30 % menos con noches normales,** y la cifra no cambió un año después. Diciembre salió en 18 t/ha y se corrigió a 54; ninguna de las dos se parece a lo de siempre (32) |
| | **Setiembre a diciembre de 2017 y de 2018, región Lima: 17 y 12 % menos,** con noches normales (14,9 y 14,3 °C en Barranca de mayo a setiembre; en 2023, 18,2). En 2023 fue 34 % menos. Son cifras de cierre, contra 2019 a 2022; lo repitió quien valida |

**No sirve para decir cuántas toneladas llegarán a Lima.** En esos dos meses las hectáreas cosechadas bajaron mucho más que el rendimiento, y aun así a la ciudad llegó más papa que lo usual (de 7 a 16 % más, según los años con que se compare): otras regiones mandaron más.

**Que Lima vuelva a bajar no prueba la regla.** De setiembre a diciembre de 2024 la primera cifra decía 28 % menos, sin calor; un año después, 16 % más. Lo que sí puede hacer una cosecha es desmentirla.

**Qué la tumbaría:** que la región Lima rinda de setiembre a diciembre de 2026 menos de 10 % por debajo de lo usual, o que Ica baje tanto como Lima. Faltan noviembre y diciembre. **Eso ya lo mira un programa:** ver [La cosecha de cada mes](#la-cosecha-de-cada-mes).

**Qué tumbaría el límite de 15 °C:** que Arequipa rinda en noviembre y diciembre de 2026 al menos 8 % menos que lo usual (36,8 t/ha). La regla espera 1 % menos, y de 2017 a 2022 el peor año fue 7 % menor. Las dos predicciones se escribieron antes de abrir las cifras.

| Decisión | Por qué, y qué se paga |
|---|---|
| El estado es «pasa» solo con más de 0,9 °C sobre el límite | Es lo que falla la temperatura estimada en una semana. Se calla algún caso que sí pasa |
| `cuenta` pide que al menos 2 % de lo que se siembra en un año esté en esa etapa | Una noche caliente sin papa en esa etapa no daña papa. Depende de un calendario usual: si este año se sembró en otra fecha, falla |
| La pérdida se da contra un año normal | Donde lo usual ya pasa el límite, esa parte no es nueva |
| Con noches más frescas que lo usual, la pérdida es 0 | En Lima, Huaral, Barranca e Islay un año normal pasa los 15 °C por poco, y la cuenta daba hasta 7 % más de cosecha. Nadie probó que un año fresco dé más. Lo que se deja de decir es eso |
| Más arriba de lo que probaron los estudios la pérdida no crece, y sale `al_menos` | No se inventa un daño que nadie midió. Con 23 °C de noche puede quedarse corta |
| En la costa solo cuentan las siembras de papa de abril a setiembre | El MIDAGRI da la región junta. De marzo a junio Lima rinde 8 t/ha: esa papa es de la sierra |
| En papa, Huaura y la provincia de Arequipa llevan solo su valle (`valle`) | La mitad de la papa de Huaura crece en la sierra, a 7 °C de noche en agosto, y el promedio escondía el valle, a 15. Cuentan los distritos que el INEI llama costa (`cultivos-valles.csv`: de 12 a 1 620 m). Se paga que de la otra parte no se dice nada: son la mitad de las hectáreas de Huaura y 4 de cada 5 de Arequipa, con noches muy lejos de 15 °C |
| En los demás cultivos, Huaura y Arequipa siguen como «costa y sierra» | Su promedio junta valle y altura: no dice lo que pasó en el valle. Ninguno lleva cifra de pérdida |
| «Arequipa» es la provincia, no la región | Islay, el valle caliente de la misma región, va aparte: tiene el 15 % de su papa. Para sumar un lugar a una regla: la tabla, y `aprende`. Su historia sale del archivo de inicio aunque la ronda ya ande |
| Tomate, zanahoria, cebolla, camote, choclo y limón no llevan cifra | Hasta 2023 no se vio en el Perú que pasar su límite bajara el rendimiento, o no se pudo probar |
| El limón dice que florece poco sin noches frescas, y no dice que se cosechará menos | De 13 cosechas de verano, de 2009 a 2021, las que vinieron tras los inviernos de noches más calientes no fueron menores (correlación +0,20; se había escrito que tenía que ser −0,5). Lo que sí acompaña a las caídas es la lluvia fuerte de enero a abril en Piura: 1983, 1998 y 2017. El invierno de 2026 fue más caliente que todos esos |

### Las provincias frescas

La tabla solo mira los lugares donde el límite puede pasarse, y la pantalla decía «sin dato» de Huancayo, que pone 64 de cada 100 kilos de zanahoria. `cultivos_frescas.py` mira a las demás que mandan al menos 0,5 % de lo que llegó a
Lima en 24 meses: 21 entre papa, tomate, zanahoria y cebolla (`cultivos-frescas.csv`).

| Decisión | Por qué, y qué se paga |
|---|---|
| El promedio de la provincia no basta | La papa de Huánuco va de un valle tibio a la sierra alta: promedia menos de 15 °C, y su parte más baja ha llegado a estar 5,9 °C por encima de ese promedio. A cada provincia se le suma ese exceso (`de_mas`: el mayor de cuatro semanas desde 2012, sin contar el 5 % de hectáreas más calientes). Huánuco y Ambo quedan en «no se sabe» |
| Se mira medio año, no hoy | Lo que se cosecha hoy formó tubérculos hace meses. Un mes caliente de agosto le quita lo fresca hasta febrero |
| Con 0,9 °C de holgura, lo que falla la temperatura | Se calla de alguna que sí está fresca |
| Hoy no se dice ninguna de las nueve de tomate y cebolla | A siete el censo de 2012 casi no les vio ese cultivo: no se sabe a qué altura está. Santa y Cañete se miden, y sus campos estuvieron cerca del límite |

Probado mes por mes de 2019 a 2026: las ocho de papa y las dos de zanahoria salieron frescas en los 92 meses con dato, también en 2023 y 2026. Es una cuenta con la temperatura estimada, que en la sierra casi no mejora a lo normal
(ver arriba): sirve porque a sus promedios les faltan más de 4 °C, no para decir cuánto se calentó una de ellas.

## Tres casos para lo que viene

`cultivos_casos.py` responde qué pasaría con las siembras que siguen si las noches fueran como las de un año usual, como las de 1998 o como las de 1983. Son los años en que terminaron los dos
El Niño extraordinarios de 1981 a 2023: en las noches de Lima, 1998 bajó a 1 °C sobre lo usual en mayo, y 1983 siguió entre 3 y 4 °C hasta julio. A cada semana que falta se le pone la temperatura que hubo esos mismos días de ese año (SENAMHI, PISCOt), y la pérdida es la misma
cuenta de arriba.

**Papa de la provincia de Lima,** cuánto menos que en un año normal. Entre paréntesis, el rango del estudio:

| Se siembra en | Se cosecha en | De cada 100 ha que la región siembra de abril a setiembre | Como en 1998 | Como en 1983 |
|---|---|---|---|---|
| Abril | Setiembre | 1 | −7 % (−4 a −13) | −33 % (−18 a −62) |
| Mayo | Octubre | 11 | −1 % (0 a −2) | −24 % (−14 a −45) |
| Junio | Noviembre | 22 | −1 % (0 a −2) | −7 % (−4 a −14) |
| Julio | Diciembre | 27 | 0 | −3 % (−2 a −5) |
| **Las cuatro juntas** | | 61 | **−1 %** (0 a −1) | **−9 %** (−5 a −17) |

**Las cuatro juntas en los nueve lugares,** como en 1998 y como en 1983: Huaura, solo el valle, −6 y −15 % (−9 a −29); Barranca, −2 y −12; Huaral, 0 y −10; Cañete, −1 y −10; Lima, −1 y −9; Islay, 0 y −7; Nazca, 0 y −3; Ica,
0 y −2. En la provincia de Arequipa nada: con las noches de 1983, La Joya, Vítor y Siguas llegan a 11,6 °C.

**Hasta marzo los dos años iban casi iguales.** En los valles de Lima se llevaban de 0 a 0,9 °C; en abril, de 1,6 a 2,2; en mayo, de 2,8 a 3,3 (`anos`). Hasta entonces las noches no dicen a cuál se parece este. En Nazca y en
la provincia de Arequipa no se dice desde cuándo se separan: en enero de 1998 las noches iban 1,0 y 1,7 °C por delante de las de 1983.

**De los lugares que podrían perder salió el 34, 41, 35 y 23 %** de la papa que llegó a Lima de setiembre a diciembre de 2023 a 2026 (`abasto`; va dentro la sierra de Huaura). No es lo que faltaría: otras regiones también mandan. La
provincia de Arequipa no suma porque no pierde en ningún caso: mandó otros 5, 6, 5 y 10 de cada 100, y a su nombre llega la papa de Islay.

**Los valles de la costa dejarían de mandar de 2 a 7 de cada 100 kg de los que entran a Lima de setiembre a diciembre con noches como las de 1983, y menos de 1 con las de 1998** (`lima`). Es la pérdida de cada lugar y mes por lo que ese lugar mandó, en cada una de esas
cuatro temporadas: de la que menos a la que más. Nadie manda más para cubrirlo en esa cuenta, y en 2026 otros lugares sí mandaron más (ver [Lo que llegó de verdad en 2026](#lo-que-llegó-de-verdad-en-2026)). La papa de Islay no entra: el mercado no la nombra.

Lo que más se pierde es lo que casi no se siembra. Lo de enero y febrero de 2027 ya está decidido por noches que pasaron. Otro programa, hecho por quien valida, da lo mismo en los nueve
lugares: la mayor diferencia es de 0,08 puntos.

| Decisión | Por qué, y qué se paga |
|---|---|
| Años de verdad, no un pronóstico | Lo primero que se hizo fue pasar lo que espera el ENFEN a grados de noche. Quien valida lo probó con agosto a noviembre de 2026, que nadie había abierto: se quedaba corto unos 2 °C en los valles de Lima. Se descartó, con sus cifras. Se paga que la pantalla no dice cuál de los tres es más probable |
| Solo dos años calientes | Son los dos que hay. 1983 no es un techo: en las cuatro semanas hasta el 27 de diciembre de 2026, las noches de los campos de papa de Lima iban 5,6 °C sobre lo usual; en esas semanas de 1982, 2,9, y en las de 1997, 3,2. Eso va en `ahora` y se renueva cada semana. El mar también está más caliente (ICEN provisional de 5,2 en noviembre; lo más de 1983 fue 4,3) |
| «Un grado más» se dice con la regla, sin cifra por provincia | Cada grado sobre 15 quita 7 % (de 4 a 13). Quien tenga otro pronóstico de noches puede hacer la cuenta |
| Lo usual es de esos mismos días | Por mes, mayo entero pesa lo mismo que su última semana, que es más fresca: a lo sembrado en abril le cambiaba hasta 2 puntos. En `lugares` y `cosechas` lo usual sigue siendo del mes, y puede diferir hasta 0,35 °C |
| Las cosechas de un lugar se juntan por hectáreas sembradas | Supone que una hectárea rinde lo mismo sembrada en cualquiera de esos meses. De 2017 a 2023, de setiembre a diciembre, Lima rindió de 28 a 30 t por hectárea, Ica de 33 a 35 y Arequipa de 34 a 37. La parte de cada mes es de la región, no de la provincia |
| Solo lo que se cosecha de aquí a un año | La de agosto y setiembre, 39 de cada 100 ha, entra cuando falte menos |
| Los demás cultivos no salen todavía | La firma dice qué alimentos cubre, y hoy es la papa. Cuatro lectores de prueba leyeron «8 de 12 meses» de cebolla en Chiclayo, que manda a Lima menos de 1 %. Vuelven cuando la lista vaya por lo que cada lugar manda y se cuente la línea que de verdad se cuenta (23 °C, no 22). Solo dirán en qué meses: no tienen una pérdida que se sostenga en el Perú |
| Esos meses van de abril a diciembre | Lo pidió quien valida. En diciembre de 2026 el tomate de Barranca iba 6,3 °C sobre lo usual, contra 3,1 y 3,5 en esas semanas de 1997 y 1982: «enero como en 1998» diría que no pasa su límite, y sí lo pasaría. El verano que ya empezó lo dice el calor de hoy |

**La firma** está en `cultivos-casos.json`. Sin ella no sale nada: si la cuenta cambia, se borra y se pide otra vez. La primera, del 1 de enero de 2027, repitió con otro programa las cosechas, las juntas, `ahora` y los
1 332 valores por mes; se borró al separar los valles. La segunda, del mismo día, repitió todo otra vez con los dos valles, la parte del año, `anos` y `abasto`, y cubre solo la papa. Pidió dos cambios, ya hechos: `separan` en blanco donde 1998 iba delante, y la
provincia de Arequipa fuera de la suma de `abasto`.

### Lo que llegó de verdad en 2026

La misma cuenta, con las noches que hubo en 2026: de setiembre a diciembre los valles dejarían de mandar de 3 a 11 de cada 100 kg. Como esos meses ya pasaron, se puede comparar. Papa que mandaron los valles de Lima (Lima, Barranca,
Cañete, Huaral y Huaura), contra el promedio de esos meses de 2023 a 2025; diciembre, hasta el 30:

| | Lo que la regla espera | Lo que mandaron | Toda la papa que llegó a Lima |
|---|---|---|---|
| Setiembre | de 13 a 43 % menos | 40 % menos | 6 % más |
| Octubre | de 11 a 36 % menos | 7 % más | 2 % más |
| Noviembre | de 15 a 48 % menos | 32 % menos | 10 % menos |
| **Diciembre** | de 15 a 48 % menos | **81 % menos** | 18 % menos |

**Diciembre no lo explican las noches.** De cada 100 kg que suelen llegar faltaron 27 de los valles de Lima, y los demás lugares pusieron 9 más: por eso la ciudad quedó en 18 menos. Contra 2019 a 2022, 2024 y 2025, diciembre
da lo mismo (81 % menos) y octubre, 11 % menos.

**La temporada entera, año por año.** Lo que mandaron los valles de Lima de setiembre a diciembre contra el promedio de los otros años sin 2023 ni 2026, y lo que la regla esperaba con las noches de ese año:

| | 2019 | 2020 | 2021 | 2022 | **2023** | 2024 | 2025 | **2026** |
|---|---|---|---|---|---|---|---|---|
| Esperaba, % | 0 | 0 | 0 | 0 | **−17** (−10 a −32) | 0 | 0 | **−24** (−14 a −45) |
| Mandaron, % | −4 | +22 | +3 | −13 | **−19** | +3 | −10 | **−49** |

Los dos años calurosos son los dos más bajos. 2023 cabe en lo esperado; 2026 queda apenas fuera. **2023 tampoco es una prueba:** −19 está cerca de lo que pasa sin calor (−13 en 2022). Lo repitió quien valida.

**Lo que los valles dejan de mandar no es lo que falta en Lima.** Con Ica y Nazca, los siete valles de la cuenta mandaron 40 % menos que lo usual de setiembre a diciembre de 2026; las demás regiones,
14 % más, y a Lima entró 6 % menos papa. El mes corto fue diciembre: 18 % menos. Por eso la pantalla ya no dice «faltarían», y debajo va esa cuenta, que se hace sola con las toneladas de cada temporada (`paso`).

**La vara es la de «De dónde llega».** Antes se comparaba con seis años sin calor, y diciembre salía 11 % menos aquí y 18 % menos en la otra pantalla: los lectores de prueba no sabían cuál decir. Con «lo usual» (los cinco años
anteriores, por lo que creció el mercado) hay una sola cifra.

**Que cada hectárea rinda menos por el calor no alcanza para explicar diciembre, y la pantalla lo dice** (`paso.calor`). Cuatro de cuatro lectores de prueba se fueron pensando que el calor es la razón. Los siete valles mandaron 78 % menos, y
la regla, con las noches que hubo, quita de 14 a 47 %. No dice que el calor no tenga que ver: la regla habla de lo que rinde una hectárea, no de cuántas se sembraron ni de cuándo se sacó la papa. La frase sale sola si, quitando lo más que da la
regla, todavía falta 40 % o más de lo que quedaba; en diciembre de 2026 falta 58 %. Por azar pasaría en una temporada de cada cien. Las palabras y la vara son de quien valida (filas 98 y 99 de sus veredictos).

La regla cuenta lo que una noche calurosa le quita al tubérculo. No cuenta la papa que se perdió entera ni la que no se sembró. De lo primero hubo este año: en julio, en Quilmaná (Cañete), agricultores
[destruyeron su papa por una plaga que le atribuyen al calor](https://canaln.pe/actualidad/canete-agricultores-destruyen-cultivos-papa-plaga-agravada-cambio-climatico-n493564), y uno de ellos habla de unas 100 ha en el valle. Cuánto pesa
en diciembre no se sabe, y la noticia no dice qué plaga es. `Gap:` el MIDAGRI publica en febrero cuántas hectáreas se cosecharon en diciembre; ahí se verá si faltó papa por hectárea o faltaron hectáreas.

| Decisión | Por qué, y qué se paga |
|---|---|
| La cuenta con las noches de 2026 no sale en la pantalla | Pondría «de 3 a 11» al lado de un 18 medido que tiene otra parte sin explicar. Se paga que el lector no ve cuánto de este año son las noches |
| Los casos de 1998 y 1983 dicen «solo por el calor» y «dejarían de mandar» | Un año así puede quitar más, y otras regiones pueden cubrirlo. Las dos cosas pasaron en 2026 |
| A Lima entró «lo usual» hasta 5 % más o menos, y se nombra solo el peor mes, si entró 10 % menos o peor | A quien compra le importa cuándo falta. Se paga que noviembre de 2026, 7 % menos, no se nombra |
| «Lo usual» es el de toda la página, con 2023 adentro | Un mes tiene una sola cifra en todas las pantallas. Se paga que 2023 fue caluroso y lo de 2026 se ve un poco menos malo |
| Un mes son las semanas cuyo domingo cae en él | Así diciembre de 2026 son las mismas cuatro semanas de «De dónde llega». Se paga que los últimos cuatro días del año cuentan en enero |
| `calor` solo sale cuando el calor no alcanza | Si alcanza, el lector ya lo supone. Se paga que una caída en un año fresco sale sin explicación, y que la vara sale de seis temporadas |
| De dónde falta papa se dice con toneladas (`origenes`), no con la regla | Lo que falta hoy sale de los valles que tuvieron noches calurosas. Eso dice de dónde, no por qué |

### ¿Conviene sembrar más tarde?

**No lo aconsejamos ni lo desaconsejamos.** Tres de cuatro lectores de prueba lo concluyeron solos: «siembra en junio o julio, y no en abril o mayo». Lo que se puede decir es lo que hace el calor solo: con noches como las de 1983,
una hectárea de Barranca sembrada en mayo rendiría de 16 a 52 % menos, y una sembrada en julio, de 4 a 11 %. **Con noches como las de 2026, las dos habrían perdido lo mismo: de 15 a 48 %.** Quien valida firmó las dos frases
juntas. La primera sola se lee como «siembre en julio», y el año pasado ese consejo no habría servido: en Huaral, Cañete y Lima lo sembrado en julio habría perdido más que lo de mayo (la temperatura de 2026 es estimada).

| Lo que esa cuenta no mira | Lo que se sabe |
|---|---|
| Cuánto cambiaría | Poco: de cada 100 ha que la región Lima siembra de abril a setiembre, 12 son de abril y mayo. Las demás ya se siembran después |
| El precio cuando se cosecha | No tiene un signo. Por mayor en Lima, el de diciembre contra el de setiembre fue de −54 % (2024) a +56 % (2023), de 2019 a 2025. Si muchos siembran a la vez, cae: en enero de 2025 en Cañete [ofrecían el kilo a unos S/ 0,20](https://gestion.pe/economia/agricultores-de-papa-en-crisis-midagri-apunta-a-descordinacion-de-gobiernos-regionales-canete-noticia/) tras «una excesiva siembra» |
| El agua, la rancha y las plagas | No se midieron aquí. El calor también trae plagas |
| El calor del final | La regla mira de 4 a 8 semanas después de sembrar. Lo sembrado en agosto y setiembre madura en verano |

### Decision red team

1. **La temperatura del valle solo sale de menos hectáreas.** `Gap:` 748 en Huaura y 324 en Arequipa, del censo de 2012. En la provincia de Arequipa no cambia la respuesta: le faltan más de 3 °C para llegar al límite.
2. **Un mes o una cosecha queda a medias, o una semana no se pudo leer.** `Fixed:` se repitió cada tres meses de 2020 a 2030 y la revisión de la página pasó en todas. Una semana que nadie leyó no vuelve a abrir una cosecha ya decidida.
3. **Alguien lee 1983 como el peor caso.** `Fixed:` no lo es, y `ahora` pone al lado cuánto más calientes van las noches que en esas semanas de 1982.
4. **El rango parece decir todo lo que puede pasar.** `Gap:` es solo el del estudio. La pantalla tiene que decirlo al lado.
5. **La temperatura de 1983 sale de menos estaciones que la de hoy.** `Gap:` no se midió cuánto cambia. En los años calientes de 2015 y 2023, la estimación de hoy y el PISCOt difieren 0,4 °C o menos.
6. **En los años que vienen habrá otro año caliente que mirar: este.** `Gap:` cuando el SENAMHI publique 2027, se suma a `ANOS` y se aparta otra vez (`python -m enso.cadenas.cultivos_casos`). Es a mano, una vez.

## 2027, según cuánto dure El Niño

P lo pidió el 1 de enero de 2027: cuánto puede durar, qué hace con las siembras y el peor caso de todo el año. `cultivos_calendario.py` lo cuenta para papa, cebolla, tomate, zanahoria y limón, y deja la lista `calendario`.

| Camino | Con el calor de | Por qué |
|---|---|---|
| Hasta julio o agosto | 1998 | Es lo que espera el ENFEN. Aquel terminó en agosto |
| Hasta noviembre | 1983 | Es lo que duró aquel |
| Todo 2027, el peor caso | 1983 hasta agosto y 2015 desde setiembre | Nunca pasó entero. El mar de esos meses de 2015 iba 2,0 a 2,2 °C sobre lo usual, como la más calurosa de las 15 corridas del ECMWF. En los cinco valles de Lima, las noches de setiembre a diciembre iban 2,4, 1,6, 1,6 y 1,1 °C sobre lo usual, contra 0,8, 0,9, 0,3 y 0,6 en 1983 |
| El tope, que no es un camino | 1983 hasta junio y 2026 desde julio | Ningún pronóstico llega ahí. Va en una frase |

**De cada 100 kg que llegan a Lima ese mes, cuántos vendrían de lugares que pasan su límite** (al 1 de enero de 2027; los meses que faltan salen igual que un año usual, ya se decidieron o dependen de este verano):

| Se siembra (el limón, florece) | Se cosecha | 1998 | 1983 | Todo 2027 | Año usual |
|---|---|---|---|---|---|
| Limón, mayo | setiembre | 83 | 99 | 99 | 4 |
| Limón, junio | octubre | 6 | 100 | 100 | 6 |
| Limón, julio | noviembre | 13 | 87 | 87 | 0 |
| Limón, agosto | diciembre | 20 | 20 | 20 | 0 |
| Papa, abril | setiembre | 6 | 22 | 22 | 1 |
| Papa, mayo | octubre | 1 | 16 | 16 | 0 |
| Papa, junio | noviembre | 3 | 29 | 29 | 0 |
| Papa, julio | diciembre | 0 | 2 | 28 | 0 |
| Papa, agosto | enero de 2028 | 0 | 0 | 11 | 0 |
| Papa, setiembre | febrero de 2028 | 0 | 3 | 5 | 0 |
| Cebolla, marzo | julio | 5 | 19 | 19 | 1 |
| Cebolla, abril | agosto | 9 | 14 | 14 | 9 |
| Cebolla, mayo | setiembre | 12 | 22 | 22 | 0 |
| Cebolla, agosto | diciembre | 0 | 0 | 2 | 0 |
| Tomate, todas | julio a diciembre | 0 | 0 a 1 | 0 a 1 | 0 |

**Lo que cosechó el país en esos dos años, contra el anterior** (INEI, con cifras del Ministerio de Agricultura):

| | 1998 | 1983 |
|---|---|---|
| Limón | −36 %, con 7 % más hectáreas | −31 %, con 7 % menos |
| Papa | de +1 a +8 %, con 8 % más | −23 %, **con 22 % menos hectáreas**: cada una rindió casi igual |
| Cebolla | +10 %, con 3 % más | −11 %, con 10 % menos |
| Tomate | −21 % (Ica, −44 %) | sin dato |
| Zanahoria | −4 % | sin dato |

* **Limón:** florece en mayo con noches de más de 20 °C en los tres caminos. Lo de junio y julio depende de cuánto dure. Pasar el límite no es perder esa parte: el invierno caliente de 2015 no trajo menos limón.
  La lluvia es lo que más cambió: con 28 mm o más en una semana, de enero a abril, de 86 a 100 de cada 100 kg venían de provincias que la tuvieron; en un año usual son 16, 40, 39 y 18. Son los milímetros de los deslizamientos: no dice que dañen el limón.
* **Papa:** de setiembre a diciembre los valles dejarían de mandar a Lima de 0 a 1 de cada 100 kg con 1998, de 2 a 7 con 1983, de 2 a 8 si durara todo el año y de 2 a 13 con el tope. Lo que se siembra en abril pasa sus semanas de riesgo en mayo y junio,
  justo en el segundo pico del mar. Los valles que pasan perderían de 9 a 29 % en lo de setiembre, de 15 a 48 % en lo de octubre y de 5 a 18 % en lo de noviembre. 72 de cada 100 kg vienen de donde esta regla no mira, casi todo de la sierra.
* **Cebolla:** Arequipa manda 69 de cada 100 kg y no pasa en ningún camino.
* **Tomate:** casi ningún campo pasa. No es una buena noticia: el de 1998 cayó 21 %. Esta cuenta solo mira un calor, y por eso va siempre con lo que se cosechó entonces.
* **Zanahoria: no sale.** Da cero en todo, y 65 de cada 100 kg vienen de donde no hay límite puesto: ese cero no habla de ellos.

**La sierra:** ni 1983 ni 1998 trajeron ahí más semanas de lluvia dañina que otros años. Lo de 1983 fue sequía: de enero a marzo llovió 74 % de lo usual donde se siembra la papa que llega a Lima, el cuarto verano más seco de 45, y de setiembre a diciembre,
72 %, el tercero. En 1998 llovió lo de siempre, y la papa del país no bajó (PISCO v3, cada provincia con lo que manda).

### ¿Cambiaron los agricultores lo que siembran?

Hectáreas que las oficinas agrarias informaron en todo el país, cada campaña contra el promedio de las cinco anteriores. No son lo que se sembró: son lo que se informó.

| Campaña | Papa | Cebolla | Tomate | Zanahoria |
|---|---|---|---|---|
| 2016-17, El Niño costero | 0 % | −7 % | 0 % | sin dato |
| 2022-23, seca, y con El Niño al final | −5 % | −8 % | 0 % | +3 % |
| 2023-24 | +3 % | +9 % | +22 % | +5 % |
| 2025-26, primeras cifras | −1 % | −1 % | +3 % | −9 % |

* **La papa de 2023-24 va con la cifra del INEI** (cuadro 2.2.04, también del MIDAGRI). Con la de cierre de aquí saldría +1 %: a diciembre de 2023 le falta la quinta parte. En las otras campañas y en cebolla y tomate las dos dan lo mismo, a menos de 1 punto.
* **El mes en que se siembra no se movió.** La papa de la región Lima se siembra, en promedio, entre fines de junio y comienzos de julio: 7,2 en 2017, 7,0 en 2023 y 6,9 en 2026 (7 es julio), contra 6,7 a 7,2 en los demás años desde 2018. El SENAMHI cuenta que en 2023 el calor
  atrasó labores en la costa; en cifras por mes no se ve.
* **En agosto y setiembre de 2026 se informó 12 % menos papa** que el promedio de 2021 a 2025, primeras cifras contra primeras cifras; 10 % sin los departamentos que casi no informaron, y bajan 9 de 13. Con octubre es 8 %. El maíz de la sierra, 25 % menos. El IPE publicó 20 y 46 %: con las series de aquí no sale.
* **1997-98 no va.** El libro del INEI dice 5 % menos papa sembrada, pero esa columna termina en abril (`datos/campo-viejo.md` en la carpeta del proyecto).
* Lo que se siembra no ha avisado de lo que llega a Lima ([arriba](#siembras-y-cosechas-del-midagri)). Si la sequía o el calor lo mueven lo responde el equipo de efectos.

| Decisión | Por qué, y qué se paga |
|---|---|
| Lo que ya se midió va tal cual, y solo lo que falta se llena con otro año | Cada semana que pasa, los tres caminos se juntan. Se paga que la cifra de una siembra cambia cada lunes |
| De enero a marzo no se dice nada hasta que pase | Diciembre de 2026 ya va más caluroso que el de 1982 y el de 1997: «como en 1998» sería una buena noticia falsa. Se paga que media tabla de cebolla, tomate y zanahoria sale en blanco hasta abril |
| `pasa` va sobre todo lo que llega a Lima ese mes | Sobre la papa de la costa sola, setiembre decía 51 con 1983 y se leía como la mitad de la papa de Lima. Son 22 |
| De la siembra a la cosecha, un número fijo de meses por alimento | 5, 4, 5 y 4: el que mejor junta lo sembrado y lo cosechado de 2016 a 2025. Con calor la planta se apura, y aquí no |
| Lo que manda cada lugar es el promedio de los últimos cuatro años enteros | 2026 entra, con los valles mandando menos: pesa un poco menos lo que más calor pasa |
| Ninguna cifra suma el año entero | En la papa saldrían «1, 6 y 8 kg» al lado de «de 0 a 1, de 2 a 7 y de 2 a 8»: dos cosas distintas casi con los mismos números. En el limón, «25 de cada 100 kg» se leería como lo que va a faltar. Se paga que nadie puede ordenar los alimentos con un solo número |
| Lo que se pierde es de los que pasan su límite, no de toda la siembra | Con los que no pierden nada adentro, «16 de cada 100 kg perderían de 6 a 19 %». Pierden de 15 a 48 % |
| La lluvia fuerte se cuenta por sus milímetros, aunque sea lo de siempre en esa época | Antes se pedía además que fuera rara, y lo usual salía de 5 a 14: El Niño parecía peor de lo que es |
| Una semana pasada que nadie pudo leer no cuenta | Llenarla con 1983 sería decir un camino de lo que ya fue. Se paga que ese promedio sale de menos días |
| Solo la papa dice cuánto se pierde | Es la única pérdida que se sostuvo con datos del Perú |
| No se pone el tercer camino en `limites[].casos` | La pantalla de los tres casos ya está firmada y se entiende con dos años de verdad. El peor caso vive en una sola pantalla |
| Lo que mandan esos lugares puede apartarse de «De dónde llega» hasta 6 puntos de más y la mitad de menos | Una cuenta es de cuatro años enteros y la otra de cinco; de 2022 a 2026 nunca se pasó de 4. De menos falta más porque un lugar que no sembró en su mes no está en ninguna siembra: la zanahoria, hasta 22 puntos. Lo que falte por menos lo ve la ronda, en el renglón que sigue |
| Un alimento no sale si sus lugares mandan 2 kg de cada 100 más o menos que cuando se firmó | Sin Huaral y Barranca, o sin la temperatura de Nazca, todo lo demás cuadra y la cifra baja sola. Probado quitándolos: papa, tomate y cebolla salen de la lista y el estado dice quién falta. Un lugar con semanas sueltas sin leer sigue, con el promedio de las que hay; con más de tres seguidas, no. Se paga que un mes sin la temperatura de Nazca deja la papa fuera hasta que vuelva |

### Decision red team

1. **El peor caso se lee como lo que se espera.** `Fixed:` el orden es fijo, con el del ENFEN primero, y la página rechaza otro (K24). Sin la tabla del ENFEN no sale ninguno. El tope no es un camino y su frase tiene que decir que ningún pronóstico lo da.
2. **Un 0 se lee como «no pasa nada».** `Fixed:` cada alimento trae lo que se cosechó en 1998 y en 1983, y sin eso la página no lo acepta. Un alimento casi en cero del que se mira menos de la mitad tampoco entra. `Gap:` son dos casos, contra un solo año anterior.
3. **Lo que ya pasó se lee como un pronóstico.** `Fixed:` `decidida`, y un mes que ya pasó tiene que salir igual en los tres caminos.
4. **Alguien siembra o deja de sembrar por esto.** `Gap:` no se aconseja, pero se puede leer así: con 1983 lo de julio sale casi limpio, y si dura todo el año, no.
5. **2027 pasa y nadie cambia el año.** `Fixed:` el 1 de enero de 2028, a la medianoche de Lima, sale del documento, y la página lo rechaza si quedara (probado con esa fecha). `Gap:` seguir en 2028 pide decidir otros caminos: es a mano.
6. **El ENFEN cambia su pronóstico el 15 de enero.** `Gap:` los números de la tabla se renuevan solos; qué año se parece a lo esperado lo decide una persona.
7. **De enero a marzo, 1983 y 1998 se leen como el peor caso y son menos.** `Fixed:` ese calor va en blanco, y hasta el 31 de marzo el calendario lleva la frase «Hasta marzo, el mar estaría más caliente que en 1983 y en 1998»: sin ella no entra. `Gap:` la lluvia de esos meses sí es la de esos años, y la pantalla tiene que decirlo.
8. **La cuenta sirve hoy y la página la rechaza en julio.** `Fixed:` se simularon las rondas de 2027, semana por semana, con un año inventado y semanas sin leer: la página aceptó todas, los tres caminos se juntan a medida que se mide, y el 1 de enero de 2028 se calla. La primera vez un valle salía un mes entero por una sola semana sin leer.

**¿Se habría visto venir 2023 con 2023 escondido?** La pregunta, con qué es pasar y qué es fallar en cada cultivo, está en [cultivos-2023.md](cultivos-2023.md). **Salió a medias:** acierta
que la hectárea rinde menos en la región Lima, y no cuánto, ni qué meses, ni lo calurosas que serían las noches.

## La cosecha de cada mes

`cultivos_cosecha.py` mira en cada ronda si salió una edición nueva de «El Agro en Cifras» y suma ese mes de Lima, Ica y Arequipa a `midagri-papa.csv.gz`. `cultivos_rinde.py` escribe con eso la última parte de «En el Perú», y juzga
la cifra de pérdida: en un año en que las noches hacían esperar 15 % menos o más, si Lima baja menos de 10 % o Ica baja tanto como Lima, **la cifra, las cosechas y la suma de Lima salen solas de la pantalla** y se dice por qué.
De 2019 a 2026 solo 2023 y 2026 tuvieron noches así; 2023 no la desmintió (34 % menos en Lima, 4 % en Ica).

| Decisión | Por qué, y qué se paga |
|---|---|
| Lo usual es de 2019 a 2022, todas las hectáreas juntas | Son los años con primera cifra, y se compara primera con primera. Con los cierres de 2017 a 2022, lo usual de Lima de setiembre a diciembre sale igual: 30,3 t/ha |
| La cifra de cierre manda en cuanto sale | La primera puede estar muy mal. Se paga que la pantalla puede quitar la cifra en febrero y volver a ponerla un año después |
| No se exige nada a un año de noches normales | Si baja sin calor, no es culpa de la regla. Se paga que la frase fija de «En el Perú» tiene que decir que eso también pasa |
| Se retira sola, sin esperar a quien valida | Dejar de decir es lo prudente. Volver a ponerla pide su firma |
| Puede quitar una cifra buena: cerca de 1 vez en 5 | Sin calor, Lima se mueve unos 12 puntos de un año a otro, y una pérdida verdadera de 21 % se vería como menos de 10. Es el error más barato (lo midió quien valida) |
| Una cosecha de 4 a 90 t/ha se cree | Fuera de ahí es otra unidad o columna, y la fuente sale con su falla. Diciembre de 2024, 54, pasa: está mal, y así lo publicó el ministerio |

Comprobado con el boletín de verdad: se le quitaron a la historia setiembre y octubre de 2026, los volvió a leer de la página y las 24 cifras salieron iguales.

## Una apuesta escrita antes: el arroz de Piura

Escrita el 1 de enero de 2027. Importa porque el arroz es lo más barato que se come en lugar de la papa ([sustitutos.md](sustitutos.md)).

El canal que riega el Medio y Bajo Piura está casi seco desde el 8 de diciembre de 2026 (1,9 m³/s el día 29, contra unos 15 de lo corriente), porque la toma de Poechos
[se tapó con barro y ramas](https://diariocorreo.pe/edicion/piura/no-hay-agua-para-la-poblacion-declaran-en-emergencia-el-sistema-chira-piura-por-obstruccion-de-captacion-en-poechos-noticia/). De enero a marzo se siembra casi
todo el arroz grande de Piura: de 29 187 a 40 888 ha en los nueve años de 2017 a 2025 (cifra de cierre; promedio, 36 560). La junta de usuarios
[dice que no se sembrarán unas 11 000](https://eltiempo.pe/local/lluvias-dejan-sin-trabajo-a-21-mil-agricultores/).

* **Se apuesta:** de enero a marzo de 2027 se sembrarán **menos de 29 000 ha**, cerca de 25 600.
* **Se pierde** si la cifra de cierre llega a 29 187 o más. También si el canal vuelve en enero: entonces la apuesta no prueba nada y se dice así.
* **Manda la cifra de cierre,** que sale en 2028. La primera, de mayo de 2027, no basta: en 2020 dijo 15 224 y se corrigió a 33 899.
* No sale en la pantalla.

## Deslizamientos

`cultivos_umbral.py` trae desde cuántos milímetros por semana son probables, por región: un [estudio del SENAMHI](https://nhess.copernicus.org/articles/23/1191/2023/) con 377 casos del Perú.
Va de 4 a 15 mm en la costa de Cañete al sur y de 93 a 103 mm en la selva central. El estudio suma rachas de días con lluvia, no semanas, y distingue mal en la sierra norte y en la costa norte y centro.
**No se encontró ninguna cantidad publicada desde la que se pare la cosecha o la carga de camiones.**

## Al día sin una persona

La ronda de cada tres horas (`ronda.py`) llama a `cultivos_diario.lee_clima`. Baja unas cinco semanas en 11 segundos, y da lo mismo que el cálculo largo.

| Fuente | Cuándo sale un día | Cuándo está entera una semana | Si se atrasa |
|---|---|---|---|
| Lluvia, IMERG de la NASA | Al día siguiente, a mediodía | El lunes a mediodía | Con más de 4 días sale `caida` |
| Temperatura, GEOS-IT de la NASA | A los tres días | El martes en la noche | Con más de 6 días sale `caida`. De julio a diciembre de 2026 tardó hasta 11 |
| Temperatura, aeropuertos | El mismo día | El lunes | Con menos de 12 de los 23 aeropuertos no se estima |

`enso/data/cadenas/` lleva lo que la ronda no puede calcular sola:

| Archivo | Qué es |
|---|---|
| `clima-receta.json` | Cuánto pesa cada aeropuerto y cada celda de la NASA en cada provincia: 18 kB en vez de ocho años de descargas |
| `clima-inicio.csv.gz` | Las semanas ya leídas, del 31 de diciembre de 2018 al 21 de diciembre de 2026. La primera ronda parte de ahí |
| `midagri-papa.csv.gz` | La papa cosechada cada mes en Lima, Ica y Arequipa desde 2017, con la primera cifra y la de cierre |
| `cultivos-frescas.csv` | Las provincias que mandan a Lima y no están en una regla, cuánto mandan y cuánto más caliente llega a estar su parte baja |
| `clima-usual.csv`, `cultivos-calendario.csv` | Lo usual de 1991 a 2020, y cuánto se siembra cada mes |
| `cultivos-calendario-entonces.json` | La lluvia que hizo daño en los campos de limón en 1983, 1998 y 2015, y lo que se cosechó en el país en 1983 y 1998 contra el año anterior |
| `cultivos-casos-calor.csv.gz` | Las semanas de agosto de 1982 a diciembre de 1983, de agosto de 1997 a diciembre de 1998 y de setiembre a diciembre de 2015, en los campos que miran las reglas, con lo usual de esos mismos días |
| `cultivos-casos.json` | La firma de los tres casos, y la del calendario, alimento por alimento |
| `clima-umbral-dano.csv`, `clima-provincias-servibles.csv` | Hectáreas y milímetros de daño por provincia, y dónde se le cree al satélite |

`cultivos_pantalla.arma` hace con eso la lista `limites` del documento.

| Decisión | Por qué, y qué se paga |
|---|---|
| Solo salen semanas con sus siete días | Con tres días la temperatura falla hasta 0,8 °C, y la lluvia de tres días no se compara con la de siete. Lo de esta semana se ve recién el lunes o el martes |
| Una fuente rota detiene la lectura, con su nombre, su campo y su día | Lo último bueno sigue en la pantalla con su fecha. No hay cifra nueva hasta que se arregle |
| Un día que falta hace menos de 14 días detiene; uno más viejo deja su semana en blanco | A GEOS-IT le falta todo 2023: esperar un día que no va a llegar dejaría la ronda parada para siempre |
| Un día de lluvia sin 1 mm en todo el Perú no se cree | El más seco desde 1998 tuvo 5,6 mm en alguna celda: un día en cero es un archivo vacío |
| Se acepta que la NASA corrija todas las semanas de una vez (`junta(…, reescritas=1.0)`) | El 17 de agosto de 2026 rehízo desde el 1 de julio. Si un día las corrige mal, entran: quedan anotadas en `revisiones.csv` |
| La última semana de MERRA-2 cambia al pasar a GEOS-IT, hasta 1 °C | En los años que no vieron, los dos fallan lo mismo (0,9 °C) |

**Cuando el SENAMHI publique otro PISCOt, a mano:** los lunes la ronda le pregunta a figshare si ya salió uno más largo y lo dice en su registro. No es cada año: el que llega a 2020 salió en mayo de 2023 y el que llega a 2025, en diciembre de 2026.

**La receta aguanta la espera.** Error en 2025, en °C (raíz del error cuadrático medio de todos los distritos), según hasta qué año aprendió:

| Aprendió de 2012 a | Mínima | Mínima, valles de Lima | Máxima | Máxima, valles de Lima |
|---|---|---|---|---|
| 2017 | 0,96 | 0,78 | 1,14 | 1,17 |
| 2021 | 0,89 | 0,75 | 1,10 | 1,17 |
| 2024 | 0,85 | 0,74 | 1,09 | 1,13 |

Siete años sin aprender le quitan una décima. Por eso volver a hacerla sigue a mano: cambia cifras firmadas, y quien valida las mira antes.

### Decision red team

1. **Una fuente responde bien y trae otra cosa.** `Fixed:` unidad, rango, día vacío, día copiado y rejilla movida (`test_cadenas_diario.py`).
2. **La receta se separa del cálculo largo.** `Fixed:` una prueba estima distrito por distrito y compara; una lectura real dio lo mismo en 489 de 495 cifras, y las otras 6 redondean a la décima de al lado.
3. **Los 23 aeropuertos cambian poco a poco y nadie lo nota.** `Gap:` se cuentan, no se comprueba si uno mide mal. El efecto de uno solo es de décimas.
4. **Iowa deja de publicar los aeropuertos.** `Gap:` la temperatura se detiene y el estado lo dice. No hay una segunda fuente.
5. **Se probó desde la máquina de trabajo, no desde GitHub.** `Gap:` los dos servidores podrían rechazar a los de GitHub. Se sabrá en la primera ronda.

## Volver a hacerlo

```bash
cd python && pip install -r requirements-cadenas.txt
python -m enso.cadenas.cultivos aprende CARPETA SALIDA
python -m enso.cadenas.cultivos lluvia CARPETA SALIDA
python -m enso.cadenas.cultivos temperatura CARPETA SALIDA
python -m enso.cadenas.cultivos siembras CARPETA SALIDA
python -m enso.cadenas.cultivos limites CARPETA SALIDA
```

`CARPETA` lleva tres archivos ya armados: `hectareas.csv`, `imerg.npz` y `temperatura.npz`. `cultivos_nasa.recorta` baja los días nuevos de la NASA y `cultivos_aeropuertos` lee los aeropuertos.
Para `siembras`, los Excel van en `boletines/AAAA-MM.xlsx` y `anuarios/AAAA.xls`, con `siea-origen.csv.gz` al lado.
`aprende` usa además `clima-temperatura-pisco[-alimento].csv.gz`, lo ya entregado de lluvia y temperatura estimada, `cultivos-siembras.csv.gz`, `clima-provincias-servibles.csv` y `siea-origen.csv.gz`. `limites`, lo que lee la ronda.
`imerg.npz` lo arma `python -m enso.cadenas.cultivos_rapida CARPETA`, y `temperatura.npz`, `python -m enso.cadenas.cultivos_piscot CARPETA`. Los dos piden `h5py` (`requirements-estaciones.txt`) y ninguno hace falta para la ronda.

`cultivos_piscot` busca en figshare la edición más larga, baja 2,4 GB y comprueba la huella de cada archivo; luego los aeropuertos, MERRA-2 y GEOS-IT. Con lo ya bajado tarda unos cuatro minutos. Corrido el 1 de enero de 2027 dio lo mismo
que lo hecho a mano en cada uno de los 1 891 distritos y 782 semanas, y `aprende` sacó la misma receta, letra por letra.
