# Datos del Perú para «cadenas»

Precios, toneladas que entran a Lima y de dónde vienen, vías, peajes, diésel y semanas de crisis. Las series van en la carpeta `datos/` del proyecto, **no en el repositorio**: aquí están el código
que las arma, la forma que tienen y por qué se decidió así. Cada archivo tiene al lado su nota (`siea.md`, `via.md`, `crisis.md`…), con la dirección, la licencia, los años, los huecos y las
correcciones de la fuente.

## La forma

Un `.csv.gz` por fuente, con cinco columnas: `serie,lugar,fecha,valor,publicado`. `datos_base.escribe` revisa cada fila y no deja nada a medias: si una no cumple, queda el archivo anterior.

* **`serie`**: `grupo.variable` y, si hace falta, `.detalle`. En minúscula, sin tildes y con guiones: `precio-mayor.papa`, `via.interrumpidas.mtc`.
* **`lugar`**: el UBIGEO del departamento (2 dígitos) o de la provincia (4), `lima-mayor` para los mercados mayoristas de Lima, o `PE`.
* **Un hueco no se escribe.** Un cero solo sale si la fuente informó ese día y no hubo nada.
* **`publicado`** es el primer día en que alguien pudo leer el dato. Cuando la fuente no guarda versiones es un supuesto, y la nota lo dice. Cuenta los feriados fijos y la Semana Santa: un precio del
  jueves 31 de diciembre de 2026 es del lunes 4 de enero.

## Qué hay y cómo se rehace

| Archivos | Código | Se rehace |
|---|---|---|
| `siea-ingreso`, `-ingreso-variedad`, `-origen`, `-precio-lima`, `-precio-ciudad` | `datos_siea.py`, `datos_canasta.py`, `datos_diario.py` | Con un comando, o solo las últimas semanas: abajo |
| `via-bloqueos` (Defensoría) | `datos_protestas.py` | A mano: baja los PDF y saca sus cuadros con `pdfplumber` |
| `via-estado` (COEN, MIMP y MTC) | `datos_vias.py`, `datos_coe.py`, `datos_hoy.py` | Lo nuevo está en la rama `data-vias-mtc`. Lo viejo ya no cambia |
| `via-peajes` (MTC y OSITRAN) | `datos_peajes.py` | Cada trimestre, de dos registros abiertos |
| `provias-emergencias`, `via-provias` (Provías Nacional, 2018 a 2026) | A mano, una vez | No se rehace: su archivo solo responde desde el Perú, y nada programado lo pide |
| `semanas-crisis`, `crisis` | `datos_crisis.py` | Sale de las vías y de la lluvia |
| `combustible-diesel`, `mercado-diario` (MINEM y BCRP) | `datos_combustible.py` | El diésel de hoy lo lee el Tablero cada día |
| `emergencias`, `cultivo-danado`, `emergencias-lista` (INDECI) y `seguro-agricola` (MIDAGRI) | `datos_emergencias.py`, `tools/cadenas_emergencias.py` | Con un comando, cuando se vuelva a cosechar el catálogo (`public/assets/historico/eventos.zip`). Hoy llega al 27 de octubre de 2026 |
| `cultivo-perdido`, `perdidas-lista` (INDECI, base abierta, 2003 a junio de 2026) | `datos_perdidas.py`, `tools/cadenas_emergencias.py --perdidas` | Dos veces al año, cuando el INDECI la actualice: se baja a mano y se corre un comando |
| `precio-chacra` (MIDAGRI, 2017 a octubre de 2026): por mes, alimento y departamento, la primera cifra y la de cierre | `datos_chacra.py`, `tools/cadenas_chacra.py` | Cada mes: se baja a mano el [boletín](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026), se guarda como `2026-11.zip` y se corre un comando |
| `insumo-campo` (MIDAGRI, 2018 a octubre de 2026): fertilizantes, jornal y tractor por mes y departamento | `datos_insumos.py`, `tools/cadenas_chacra.py` | Con el mismo comando y el mismo zip que `precio-chacra` |
| `emmsa` (EMMSA, julio de 2012 a 2018): precios y toneladas de Lima antes de que empiece el SIEA | `datos_emmsa.py`, `tools/cadenas_emmsa.py` | No hace falta: ya no cambia. La fuente llega a octubre de 2005, y el comando sigue desde donde se dejó, dos pedidos por día de mercado |
| `emmsa-leido.csv`: el precio que dijo EMMSA cada día, desde enero de 2027 | `tools/cadenas_emmsa_diario.py` | Hay que leerlo todos los días: su sistema pisa lo anterior y no se puede pedir después. No alimenta ninguna pantalla |
| `agua` (AUTODEMA desde 1986 y PECHP desde 2016): represas, ríos y canales de riego de Arequipa y Piura | `datos_agua.py`, `tools/cadenas_agua.py` | Con un comando, que pide solo lo nuevo |
| `pechp-riego`, el canal de Poechos a Piura en el kilómetro 29,9, para la lista `riego` | `datos_riego.py`, `tools/cadenas_refresca.py` | Cada ronda pide el último informe y los que falten. La historia hasta el 29 de diciembre de 2026 viene con el código |
| `duracion` (ENFEN, Informe Técnico): cuánto le da a cada intensidad en la costa, mes por mes, para la lista `duracion` | `datos_duracion.py`, `tools/cadenas_refresca.py` | Cada ronda mira la copia que el observatorio ya publica (`data/sources/enfen-comunicados.json`); al ENFEN no se le pide nada más. Si el sitio se atrasa, con los dos PDF y `tools/cadenas_enfen.py` |
| `calido`, dentro de `duracion` (ICEN del IGP): cuántos meses seguidos pasó el mar de la costa de 0,5, y cuántos serían si acaba cuando dice el ENFEN o llega a diciembre | `datos_calido.py`, `tools/cadenas_refresca.py` | De la copia que el observatorio ya publica (`data/sources/igp-icen.json`). Si el IGP se atrasa, si el mar dejó de estar cálido o si una corrección cambia cuánto duraron los más largos, la frase se quita y la tabla del ENFEN sigue |
| `ultimos` (INEI, Producción nacional): lo último medido en el campo, la pesca y todo el país. `valor` son los últimos doce meses contra los doce anteriores; `delMes`, el último mes contra el mismo de un año antes; `dice`, la frase con los dos | `datos_inei.py`, `tools/cadenas_refresca.py` | Cada ronda mira [la lista de informes](https://www.inei.gob.pe/biblioteca-virtual/boletines/produccion-nacional/1/) y baja el PDF más nuevo. Sale el 15 del segundo mes; si al terminar el que sigue no salió otro, se quita y el estado lo dice |
| `ultimos-industria` (BCRP): lo mismo, de la industria que procesa pescado, azúcar, metales y petróleo | `datos_ultimos.py`, `tools/cadenas_refresca.py` | Cada ronda pide su índice (PN01763AM) y su cambio de cada mes (PN01721AM), suma los doce meses y comprueba un número con el otro. Sale hacia el día 23 del segundo mes. Sin respaldo: el INEI no publica sus doce meses |
| `ultimos-precios` (INEI, Informe de precios): cuánto más que hace un año cuesta en Lima la comida que se compra para la casa | `datos_inei.py`, `tools/cadenas_refresca.py` | Igual, de [su lista](https://www.inei.gob.pe/biblioteca-virtual/boletines/informe-de-precios/1/). Sale el primer día del mes que sigue |
| `ultimos-trabajo` (INEI, mercado laboral): la gente que trabaja en el campo, la pesca y la minería, los últimos cuatro trimestres contra los cuatro anteriores | `datos_hogares.py`, `tools/cadenas_refresca.py` | Cada ronda mira [la lista en gob.pe](https://www.gob.pe/institucion/inei/colecciones/6107-empleo-a-nivel-nacional-y-ciudades). Sale el 15 de febrero, mayo, agosto y noviembre. Las tres actividades van juntas: el INEI no las separa |
| `ultimos-vida` (INEI, condiciones de vida): de cada cien personas, cuántas viven donde la comida no da las calorías que necesitan (el «déficit calórico» del INEI), y cuántas un año antes | Los mismos | De [su lista](https://www.gob.pe/institucion/inei/colecciones/6059-condiciones-de-vida), el informe más nuevo y el de hace un año. Sale hacia el 20 de marzo, junio, setiembre y diciembre |
| `python/enso/data/cadenas/feriados.csv`, 2019 a 2027 | `datos_feriados.py` | A mano, una vez al año: cada día lleva su norma. Pedir un año que falta detiene la lectura |
| `rutas-a-lima` (OpenStreetMap) | `tools/cadenas_rutas.py` | Cuando cambie el mapa |
| `vias.json`, `diesel.json` y `caminos.json`, partes de la pantalla | `tools/cadenas_hoy.py`, `datos_hoy.py`, `datos_caminos.py` | En cada ronda, de `data-vias-mtc` y `data-combustibles` |

```
cd python && python -m tools.cadenas_datos --crudo CARPETA --sale CARPETA
```

Baja lo que falta, vuelve a leer los últimos 60 días y escribe las cinco del SIEA. La primera vez son unos 420 pedidos, cerca de diez minutos; con lo bajado, tres. Lo que la fuente corrige no se pierde: la
lectura y la serie anteriores pasan a `antes/` con su hora, para saber qué decía el día en que se hizo un pronóstico. Con lo bajado el 31 de diciembre de 2026 repite una por una las 7,9 millones de
cifras entregadas ese día.

**Desde el 1 de enero de 2027 el índice de Lima no cambia de escala ni de pesos**: sigue en los soles de 2026 y pesa las variedades con las toneladas de 2025, para que la emergencia no entre en los
pesos. Un pronóstico de diciembre y su resultado de enero se comparan tal cual. Lo que cuesta: si en 2027 cambia de verdad la variedad que come Lima, el índice tardará en verlo; los precios de cada
variedad van aparte y sí lo muestran. Los mercados habituales de 2027 también son los de 2026: si uno cierra, el alimento se queda sin cifra, y se nota, en vez de bajar en silencio.

## La lectura de todos los días

La ronda (`docs/tablero/cadenas/operacion.md`) llama a tres funciones. Ninguna junta nada con la historia, ninguna necesita una computadora propia, y las tres se detienen con la causa escrita antes que
entregar algo a medias.

| Función | Qué lee | Qué devuelve |
|---|---|---|
| `tools.cadenas_datos.lee_siea(cliente, desde, hoy)` | El tablero del SIEA, desde cinco días antes de `desde` | Las filas de los cinco archivos desde ese día, sin el día en curso |
| `tools.cadenas_hoy.caminos_y_vias(trae, historia, hoy)` | La rama `data-vias-mtc` y la historia de toneladas y origen | `vias` y `caminos` |
| `tools.cadenas_hoy.diesel(trae, hoy, antes)` | La rama `data-combustibles` | `diesel`, con el punto de hoy añadido a la serie de ayer |

Cinco semanas salen en unos diez segundos con **las mismas cifras que los ocho años**: 84 030 de 84 030, comparadas una por una el 1 de enero de 2027. Lo que pide toda la historia (los mercados habituales, el
peso de cada variedad, con qué se compara su precio) está en `python/enso/data/cadenas/siea-fijo.json.gz`, que la corrida completa escribe. Se rehace solo si se decide cambiar los pesos o aceptar un nombre
nuevo; no cada semana.

**Qué se revisa, y de dónde sale cada tope.** Cada regla se pasó por lo que la fuente hizo de 2019 a 2026.

| Si la fuente… | Qué pasa | Cuántas veces habría saltado |
|---|---|---|
| no responde, responde otra cosa o cambia de modelo | Se detiene, con el cuadro y la fecha | — |
| le cambia el nombre a un campo | Se detiene y dice cuál: el tablero contesta «200» y lo nombra dentro | — |
| le cambia el nombre a una variedad, a un mercado o a una provincia | Se detiene y dice los dos nombres, al tercer día. En una ciudad que no es Lima sale solo ese alimento de esa ciudad | 102 en el cambio de fines de 2023 y enero de 2024; unas 9 en los demás años |
| le cambia el nombre a un alimento entero | Sin ningún nombre suyo, parecería que entraron 0 toneladas. El cero espera a que el alimento vuelva, y al tercer día se detiene | Ninguna: a uno que entra a diario nunca le faltaron tres días con sus mercados informando |
| calla un cuadro entero más de siete días | Se detiene | Ninguna. En Lima no faltó un solo día; en las ciudades, tres seguidos como mucho |
| trae un mercado en cero, o repite carga por carga las de la víspera | Ese mercado no informó ese día: no es un cero | Ninguna |
| trae filas de mañana | No entran, y se avisa | Ninguna |
| cuenta una cantidad de cortes y lista otra | Se detiene: los dos archivos no son del mismo reporte | — |
| da el diésel a la mitad o al doble de ayer | Se detiene: parece otra unidad. En la peor racha, marzo de 2026, subió 54 % en cuatro semanas | Ninguna |

Otra unidad en el SIEA, meses reescritos o una serie que falta los ve la junta (`refresco.py`), que es quien tiene lo anterior.

**Lo que se paga.** Un cambio de nombre se ve recién al tercer día: los dos primeros, una variedad puede faltar en su índice, y se corrige sola al volver a leer las cinco semanas. Una variedad nueva de verdad no
entra en el índice hasta que alguien rehaga lo fijo; su precio tampoco sale aparte. Y el diésel depende de un flujo que corre en la computadora de un colega (`docs/tablero/combustibles.md`): si se apaga, a
los catorce días se detiene y lo dice.

## Cuando la primera fuente calla

Buscamos otra publicación oficial de cada cifra de la que depende la página, y la comparamos cifra por cifra antes de pensar en usarla. Leída el 1 de enero de 2027, con el nombre genérico del programa y sin
pasar ninguna comprobación de las que piden ser una persona.

| Cifra | Segunda fuente | Qué tan cerca está | Cuándo sale |
|---|---|---|---|
| Precio y toneladas del mercado mayorista | [Reporte del Gran Mercado](https://www.gob.pe/institucion/midagri/colecciones/335-reporte-de-ingreso-y-precios-en-el-gran-mercado-mayorista-de-lima), MIDAGRI: un PDF por día hábil. `tools.cadenas_respaldo.lee_boletin` | 6 181 de 6 184 precios iguales en 86 días de 2023 a 2026. Ya en series, los cinco alimentos de la página fueron iguales los 49 días de 2026 que se compararon | El mismo día, entre las 9:00 y las 17:00. Uno de cada cinco, con uno o más días de atraso |
| Índice de precios de Lima | [Excel del INEI](https://www.inei.gob.pe/estadisticas/indice-tematico/price-indexes/), de donde lo copia el BCRP. `tools.cadenas_respaldo.lee_ipc` | 96 de 96 meses; uno difiere en el cuarto decimal | El primer día del mes que sigue |
| Producción del campo, la pesca y todo el país | Series abiertas del BCRP: el índice (PN01755AM, PN01758AM, PN01770AM) y su cambio de cada mes (PN01713AM, PN01716AM, PN01728AM). `datos_ultimos.py` | Octubre de 2026 y sus doce meses, iguales | Hacia el día 23 del segundo mes, ocho después que el INEI. Por eso entra solo cuando lo del INEI ya venció: antes, la página volvería un mes atrás |
| Toneladas del Gran Mercado | [Su operador, EMMSA](https://rpdiarios.emmsa.com.pe/view/precios/precios.php), todos los días desde octubre de 2005 | En 96 días, 167 927 t de papa contra 167 914. **Su precio es otra encuesta:** se aparta 10 % en papa, 19 % en cebolla y 37 % en limón. No se mezcla con el del SIEA | El precio, antes de la una de la mañana; las toneladas, después |
| Precio en el puesto | **Ninguna.** Ni el INEI, ni Indecopi, ni la municipalidad publican uno diario o semanal | — | El SIEA lo deja de traer en Lima casi todos los eneros: volvió el 20 en 2023, el 15 en 2025 y el 21 en 2026. Las otras ciudades volvieron entre el 3 y el 5 |

**Lo que el reporte del MIDAGRI no da:** de dónde vino cada carga, las ciudades, lo que entra por otro mercado (arroz, aceite, casi toda la fruta) y el sábado. Del domingo da las toneladas y no el precio,
porque sin el sábado no se sabe si es una copia. Un alimento sale solo si están todas las variedades que pesan en él: son 40.

**Cómo entra en la ronda** (`enso/cadenas/reemplazo.py`). Se le pregunta al reporte solo si el SIEA no responde desde ayer o antes y falta un día, o si faltan dos aunque responda. La pregunta
corta son dos páginas; los PDF se bajan si salió uno más, y otra vez al día siguiente, que es cuando lo de ese día ya se cuenta. Lo que dice va aparte, en `respaldo/` de la rama, y de ahí solo los días que siguen al último del SIEA:

| | Con el reporte |
|---|---|
| El último precio al por mayor y los días sueltos de toneladas | Siguen. La línea de la fuente dice desde qué día son del reporte. No trae los sábados |
| Las semanas, lo de cada región, los cambios de cuatro semanas | Se quedan en la última semana entera del SIEA. El reporte no dice de dónde vino la carga |
| El pronóstico, su sello y su firma, las alzas de golpe, el flete | No lo ven: nadie midió esas cuentas con él |
| La historia y `revisiones.csv` | No lo ven. Cuando el SIEA vuelve, manda él y no queda ninguna «corrección» |

Un pronóstico publicado sí se compara con el último precio, venga de donde venga: si se salió de su rango, se retira ese mismo día.

**Se ensayó cortando el SIEA** con los datos de verdad, del 10 al 23 de diciembre y del 8 al 25 de enero de 2026, los cinco alimentos, una ronda al día, y comparando con la página que habría salido sin el corte:

| En 32 días sin SIEA | |
|---|---|
| El último precio de la papa, igual al del SIEA y del mismo día | 21 días |
| De un día antes o del viernes | 11 días: el primero de cada corte, y los domingos y lunes, porque falta el sábado. El sábado 12 de diciembre la papa bajó de 3,48 a 1,93 soles y la página no lo habría dicho |
| Un precio distinto para un mismo día, en los cinco | Ninguno |
| Toneladas de un día suelto | 134 cifras iguales de 135. El tomate del 18 de diciembre: 331 t en el reporte y 334 en el SIEA |
| Semanas, regiones y cambios de cuatro semanas | Los mismos que sin reporte |
| Al volver el SIEA | La misma página que sin el corte, y ninguna corrección anotada |

El 1 de enero de 2027 se repitió con la red de verdad y el SIEA cortado a mano: 11 pedidos, 7 reportes, y el precio del 31 de diciembre. Tres horas después, 2 pedidos y ningún reporte.

**Un respaldo que nadie prueba falla el día que hace falta.** `python -m tools.cadenas_respaldo --datos CARPETA` lee las dos segundas fuentes, las compara con la historia y termina con error si menos de 95 %
de las cifras se parecen. Tarda medio minuto.

## Trampas de las fuentes

| Fuente | Trampa | Qué se hace |
|---|---|---|
| SIEA, toneladas | No escribe ceros: un mercado que no informó se ve igual que uno donde no entró nada | El día sale solo si informaron todos los mercados habituales del alimento |
| SIEA, precios | Casi todos los domingos y feriados repite los del día anterior | El día en que un mercado repite 95 % de sus precios no sale |
| SIEA, ciudades | En enero de 2024 cambió los nombres de variedades | `RELEVOS` las une y descuenta lo que una cuesta de más que la otra |
| SIEA, los envases | Un envase sin precio viene en 0 y baja el promedio | El 0 no cuenta |
| Reporte del Gran Mercado, MIDAGRI | Le faltan variedades que sí pesan: olluco redondo, manzanilla, hierba luisa y maíces. El olluco saldría 28 % más bajo | Esos alimentos no salen de ahí |
| Reporte del Gran Mercado, MIDAGRI | Si falta un renglón, el alimento parecería haber entrado en cero. El 16 de diciembre de 2026 el PDF pegó «acelga» al título | El renglón pegado se lee, y a un alimento incompleto le falta el día |
| Defensoría | El archivo de octubre de 2025 trae el reporte de marzo de 2024. Desde septiembre de 2026 ya no hay lista con fechas | El mes sale de las fechas de sus filas; después de agosto no se inventa nada |
| Boletín del COEN | Cambió de forma dos veces, y a veces mira un solo departamento | `miro` dice cuáles miró: de los demás no se escribe un cero |
| Cuadro del MIMP | Deja en blanco los ceros: «Pasco 1 13 14» puede ser una vía interrumpida o una restringida | Se lee por la posición, y si sus sumas no dan no se usa (10 de 308) |
| Registro de peajes del MTC | 838 meses en 0 son peajes que no cobraron, no vías sin camiones | No se escriben |
| Cosecha de limón del INEI, 2000-2006 | Cada informe mensual corrige los anteriores: agosto de 2001 pasó de 5,9 a 9,4 mil t de un informe al siguiente | Va la de un informe de fin de ese año o posterior, que trae los doce meses ya corregidos. Desde 2007 se usa la del BCRP, que es la misma cosecha: en 2007 se apartan 3 % o menos de enero a noviembre |
| Diésel del BCRP | Es un índice sin la inflación | Se le devuelve con el IPC y se lleva a soles con los meses en común con el MINEM |
| MINEM y OSINERGMIN | Uno es el promedio de los grifos y el otro su mediana: el salto entre ambos no existió | Nunca en una misma línea |
| Reporte de vías del MTC | Cuenta cortes, no vías: una sola carretera puede sumar once | La pantalla dice «cortes» |
| Reporte de vías del MTC | Escribe «PE-1N» en tramos de Arequipa, donde la Panamericana es la Sur, y a veces pone primero el kilómetro de la concesión | El departamento decide cuál es; el kilómetro es el de la vía nacional |
| Archivo de Provías | No trae las vías en concesión antes de febrero de 2023, y después a medias: falta el puente de Chancay, de febrero de 2025. La fecha de término es la del paso normal, no la de la reapertura | Sirve para comparar años en vías que no son concesión, no para decir cuántos cortes hubo |
| SINPAD del INDECI | Dice cuándo pasó cada emergencia, no cuándo la registraron | Se estima con su código, que corre, y con la fecha del reporte del COEN |
| SINPAD del INDECI | Cada año se registran más: por lluvia, 3 677 en 2019 y 12 005 en 2025 | La cantidad no mide el golpe; para eso van las hectáreas |
| SINPAD del INDECI | Solo una emergencia de cada ocho trae hectáreas | Si hubo emergencias y ninguna las trae, la semana no sale: no es un cero |
| Base abierta del INDECI | En una de cada siete emergencias lo perdido y lo afectado son la misma cifra | Van en dos series. Sumarlas cuenta dos veces |
| Base abierta del INDECI | Hasta 2024 escribe la fecha con el día primero y desde 2025 con el mes primero | El nombre del mes, que viene aparte, tiene que coincidir. Si no, se detiene |
| Base abierta del INDECI | Antes de 2015 registró poco: 276 hectáreas perdidas en todo 2009 | No se comparan años por el total |
| «El agro en cifras», MIDAGRI | El título del cuadro puede mentir: el de abril de 2022 dice abril y trae marzo; el de septiembre de 2026 dice «enero 2025 - setiembre 2026» y trae septiembre | Manda la fila nacional, que tiene que ser la del mes en el otro cuadro del mismo Excel. Si no, la edición no entra |
| «El agro en cifras», MIDAGRI | Precios mal tecleados: todo Cajamarca por 2,4 en octubre de 2019, papa a 12 soles en la chacra de Cusco en julio de 2026 | Se quita la región que salta entera (1,7 veces) y el precio que salta solo (5 veces), y se dice cuáles |
| «El agro en cifras», MIDAGRI | En la pandemia, 15 veces una región repite todos sus precios del mes anterior, hasta el cuarto decimal: nadie los recogió (Huánuco, de febrero a mayo de 2020) | Se quitan de la primera cifra si repite la mitad de sus promedios y al menos cinco. En la de cierre ya están corregidos |
| «El agro en cifras», MIDAGRI | Un 0 es que no hubo precio | No sale |
| «El agro en cifras», insumos | Una columna que repite la del mes anterior, ocho veces, y un cuadro del tractor que trae los jornales | Con 8 de cada 10 precios idénticos es una copia, y no sale |
| EMMSA, precios | Su sistema se escribe encima: al corregir un día, el cambio cae en ese mismo día de los meses anteriores del año. El 7,14 del limón del 30 de diciembre de 2026 está también en los 30 de abril a noviembre | `mezcla` mide cada año, y 2015 y 2016 no salen. En los demás se quita el precio que desentona y trae un extremo de ese día de un mes posterior. El último mes del año es confiable; las toneladas, siempre |
| EMMSA | Es otra encuesta que la del SIEA: el limón se aparta 37 % | Las toneladas de las dos hacen una sola serie; los precios no se pegan |
| EMMSA | Hasta el 25 de octubre de 2012 es el mercado de La Parada, y el tomate llegó a Santa Anita de a pocos hasta junio de 2014 | La nota lo dice, y el tomate empieza en julio de 2014 |
| AUTODEMA | Un medidor detenido repite el mismo número meses, y dos represas vinieron con el nombre cambiado un día | De una racha de más de 60 días queda el primero; un salto que al día siguiente vuelve no sale |
| AUTODEMA | La lluvia de Condoroma de 2005 a 2007 es evaporación: «llueve» los 365 días | El año en que llueve más de la mitad de los días de junio a agosto no sale |
| PECHP | Cuando cierran el canal de Derivación, su salida queda en blanco y no en cero. En el kilómetro 29,9 sigue la medida: de 0,1 a 2,5 m³/s en 36 de los 37 días en que pasó | No se escribe un cero. Salen las tres medidas del canal, y si hay riego se mira en `riego.derivacion-km29`. Los otros tres canales no tienen con qué comprobarlo |
| PECHP | El informe sale uno o dos días después del día que mide, y en los feriados tarda más: el 1 de enero de 2027 a las diez de la mañana el último era el del 30 de diciembre, que habla del 29. Algunos días viene sin el kilómetro 29,9, y de noviembre a diciembre de 2023 faltaron 23 días seguidos | La pantalla dice de qué día es la cifra. Un día en blanco no es un cero. A los cinco días de lo último medido el canal sale de la pantalla; si los informes siguen llegando sin él, el estado dice desde cuándo, y si no llega ninguno, que no responde |
| PECHP, el corte del 8 de diciembre de 2026 | Los diarios coinciden en qué tapa la toma del canal, barro y palizada, y no en quién los llevó: unos dicen que las lluvias ([Correo, 12 de diciembre](https://diariocorreo.pe/edicion/piura/no-hay-agua-para-la-poblacion-declaran-en-emergencia-el-sistema-chira-piura-por-obstruccion-de-captacion-en-poechos-noticia/)) y otros, que la represa soltó de golpe ([Norte Sostenible, 18 de diciembre](https://nortesostenible.com/piura-podria-quedarse-sin-agua-durante-meses-por-emergencia-en-poechos-cuando-se-restableceria-el-servicio/)). En los informes, Poechos pasó de 102 a 34 hm³ entre la mañana del 6 y la del 7 | La pantalla dice qué tapó la toma y no por culpa de quién |
| PECHP, el volumen de Poechos | Una represa que salta y al día siguiente vuelve suele ser una cifra mal escrita, y así quitamos nueve días. Siete eran de verdad: crecidas de 2017 y descargas de 2026 de 22 a 68 hm³ en un día | El día se queda si el mismo informe dice que cambió eso. Los otros dos siguen fuera: se movió 48 y 100 hm³, y el informe dice 3 y 2 |
| ENFEN, Informe Técnico | La tabla de la costa cambia de número en cada informe: fue la 10 en el N.° 22 y la 7 en el N.° 23. En la misma página está la del Pacífico central | Se reconoce por el título (región Niño 1+2) y por las intensidades: solo la costa tiene «extraordinaria», y solo el centro, «muy fuerte». Si no cuadra, se detiene y dice qué título encontró |
| ENFEN, comunicado | Cambia el PDF después de publicarlo. El primer comunicado 23 de 2026 no traía el enlace al informe, y el sitio siguió con el N.° 22 | Con el código viene el N.° 23, leído aparte. Vale el más nuevo de los dos, y la ronda avisa que el sitio está atrasado |
| ENFEN, cuándo acaba | Lo dice con otras palabras cada vez, y a veces solo dice que bajará. De los comunicados 17 a 23 de 2026, tres nombran el mes en que acaba | Solo cuenta «finalizando entre julio y agosto de 2027» o «se extendería hasta julio de 2027». «Disminuiría hasta junio» no dice que ahí acabe. Sin un mes, va en `null`, y la ronda avisa |
| ICEN, cuánto duró cada El Niño | Depende del corte: 1997-98 dura 17 meses con más de 0,5, 19 con 0,4 y 16 con 1. A setiembre de 1998 le faltó una centésima | Con menos de 20 meses no se dice «ninguno duró tanto» |
| BCRP, varias series a la vez | Las devuelve en otro orden que el pedido, y los meses desordenados si una empieza después. Leídas por posición, la pesca queda en todo el país | Cada una se busca por su nombre y los meses se ordenan |
| BCRP, industria primaria | No es la «fabril primaria» del INEI: en octubre de 2026, −12,9 % y −13,7 %. Campo, pesca y total sí son iguales | Va solo la del BCRP, que trae también sus doce meses |
| INEI, lo que se produjo en un mes | El mes suelto no dice cómo va el año: en octubre de 2026 el campo dio 9,7 % menos y en doce meses, lo mismo. Y se corrige: los doce meses hasta agosto pasaron de 1,4 a 2,6 % en el campo, porque los sectores rehacen sus cifras en marzo, junio, setiembre y diciembre | Va lo de doce meses, con el mes al lado |
| INEI, nombre de los informes | No dice el mes: el de precios de noviembre de 2026 es «boletin-de-precios.pdf», y «produccion-nacionalsetiembre2026.pdf» salió en noviembre | Se toma el de fecha más nueva de la lista, y el mes se comprueba adentro |
| INEI, renglones del PDF | El lector parte palabras («AL IMENTOS», febrero de 2026), y pegar las cifras al peso cambia el número: «24,95 18,54» se leía «24,951 8,54» | Se comparan sin espacios, con los decimales exactos de cada columna. En 40 informes, 140 de 140 cifras iguales a las de otro lector |
| INEI, precio de los alimentos | Hay tres cifras parecidas. Octubre de 2026: la comida para la casa en Lima, 6,0 %; en todo el país, 5,5 %; en Lima junto con lo que se come fuera, 5,3 % (la del BCRP) | Va la primera. La tercera se mueve menos, porque los restaurantes suben despacio: al lado de la primera parecería una baja |
| INEI, calorías | La cifra de un trimestre recién publicada no es la del año ya corregida: 2015 pasó de 32,4 a 23,9 %. Y entre el segundo y el tercer trimestre de 2018 saltó de 36,3 a 30,0 | La página compara dos recién publicadas, con un año entre ellas. Si el cambio no pasa de 2,6 puntos, el error de la encuesta, dice «casi las mismas» |
| INEI, calorías | La encuesta sale tres meses tarde. La de julio a setiembre de 2026 es de antes del salto de los precios: «casi las mismas», al lado del 13 % de diciembre, parecía decir que el salto no hizo daño | La frase dice cuánto subía la comida en el último mes de la encuesta y cuánto sube ahora, y se rehace con cada informe de precios |
| INEI, trabajo | En 2022 cambió de encuesta, y desde entonces junta el campo, la pesca y la minería. Por departamento, el error va de 16 a 25 % | Solo todo el país, doce meses contra doce. Si el cambio no pasa de 5,2 %, el error de la encuesta, van las dos cantidades y no se dice «más» ni «menos» |
| INEI, biblioteca | Se atrasa: el informe de condiciones de vida salió en gob.pe el 24 de diciembre de 2026, y ocho días después la biblioteca seguía con el anterior | Estos dos se buscan en gob.pe. Los de producción y precios, todavía en la biblioteca |
| BCRP, encuesta de expectativas | La serie abierta es de «los próximos 12 meses» (PD12912AM, PD38048AM). La de un año fijo, como 2027, solo está en páginas que no se dejan leer | No reemplaza a un pronóstico de 2027, ni dice cuánto resta El Niño |
| Seguro agrícola | El umbral de daño para pagar cambió de 40 % en 2009 a entre 52 y 56 % desde 2020 | Se compara entre departamentos de una campaña, no entre años lejanos |

## Decisiones, y lo que se les puede objetar

| Decisión | La objeción más fuerte | Por qué se queda, y qué la cambiaría |
|---|---|---|
| Un índice del precio de Lima, con las variedades pesadas por las toneladas del año anterior, y desde 2027 por las de 2025 | Nadie pagó ese precio | Un promedio simple salta cuando una variedad falta un día. Van también los precios de cada variedad, sin tocar |
| Quitar los días copiados | El precio pudo repetirse de verdad | Con 95 % de los precios de un mercado iguales a la vez, no. El limón de los miércoles, que sí cambió una vez, se dejó |
| Tres días de bloqueo por semana, o tres vías cortadas a la vez, hacen una semana de crisis | Los números son nuestros | Se fijaron antes de ver ningún error de pronóstico, y no se tocan por el resultado. Otra regla es otra lista, no un ajuste |
| La ruta a Lima es la más rápida de un mapa | Nadie la vio pasar | No hay un registro público de por dónde va cada camión. Coincide con el desvío que dio el MTC en diciembre de 2026 (Urcos y Abancay). Un conteo de garitas la reemplazaría |
| Un corte cuenta si coinciden vía y provincia, y a menos de 5 km de la ruta | El punto del MTC puede estar mal puesto | Solo por la provincia, un corte en otra vía quitaría el paso a quien no va por ahí. El 31 de diciembre los 22 cortes traían vía, kilómetro y punto |
| «Otro camino» es uno que va por otra provincia y tarda menos del doble | Un camión puede aceptar más, o usar una trocha | El doble deja dentro el desvío oficial y fuera ir de Piura a Lima por Tarapoto. Donde no hay, la pantalla no debe decir «sin salida» |
| No se dice qué es lo usual del diésel | Un lector quiere comparar | OSINERGMIN se guarda desde febrero de 2026: en un año se podrá |
| Una provincia sale si mandó 0,5 % o más; lo de las demás va en `.resto` | Casi nadie mirará ese resto | Con él las partes suman el total todos los días, y se nota si falta un origen |
| El día en que se supo cada emergencia es una estimación | Nadie lo anotó | Contra 9 000 reportes del COEN con fecha, 9 de cada 10 caen ese día o antes. Solo se usa desde 2021, cuando el 99 % ya estaba registrado al martes siguiente |
| El precio en chacra va en dos series, la primera cifra y la de cierre | Son dos números para lo mismo | Una de cada doce primeras cifras cambia más de 10 % un año después. Probar un modelo con la de cierre le daría algo que nadie tenía |
| «Lo corriente» de un precio es de 0,6 a 1,7 veces lo usual al por mayor, y de 0,9 a 1,5 en el puesto (`suele`): ahí quedan 8 de cada 10 semanas | Es tan ancho que solo avisa cuando el precio casi se duplica, y sale de cuatro años y medio, de diciembre de 2021 a junio de 2026 | Así se mueven: la zanahoria estuvo a 1,8 veces lo usual una semana de cada diez. No es una promesa para el año que sigue: con lo sabido hasta 2023, el 2024 dejó fuera de 1 a 46 semanas de cada 100, según el alimento. Un día suelto no se aparta más que su semana (0,65 a 1,74 contra 0,65 a 1,72 en la papa blanca), así que el mismo rango sirve para los dos |
| No se suman las hectáreas que pasan del 70 % de un distrito | El tope es nuestro | Son cinco, y dos son más grandes que el distrito entero. En la lista siguen, marcadas |

## Lo que no hay

* Bloqueos de la Defensoría con fecha desde septiembre de 2026. Los de Provías llegan a diciembre, sin las vías en concesión.
* Emergencias después del 27 de octubre de 2026, y hectáreas dañadas después de junio. El portal del INDECI responde solo desde el Perú.
* Los días en que cerró el mercado mayorista: su operador no los publica. En el SIEA tiene carga en 2 921 de los 2 922 días de 2019 a 2026.
* Por dónde viajó cada carga, ni lo que se perdió en el camino.
* Una segunda fuente del precio en el puesto.
* El precio en chacra de las últimas semanas: el MIDAGRI lo publica unos dos meses después. Sirve para medir cuánto queda entre la chacra y Lima, no para pronosticar.
* Cuánto tardó de verdad en publicarse cada precio antes de diciembre de 2026.

Lo que esperamos de 2027, escrito antes de saberlo, está en [pronosticos-2027.md](pronosticos-2027.md).

Las pruebas están en `python/tests/test_cadenas_datos*.py`, con pedazos de los boletines publicados en `python/tests/fixtures/cadenas`.
