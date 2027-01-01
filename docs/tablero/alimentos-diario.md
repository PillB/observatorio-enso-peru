# Alimentos al día: de dónde sale cada precio y cómo leerlo sin una persona

Guía para el lector que reemplace la foto fija de «Alimentos» (`precios.json`). Todo lo de aquí se comprobó el 30 de diciembre de 2026 desde
una máquina de GitHub, que es donde correría. El código que ya lee está en `python/enso/tablero/alimentos_siea.py`, `alimentos_diario.py` y
`alimentos_revision.py`. Desde el 31 de diciembre el SIEA ya se lee solo para [los periodos y los indicadores](alimentos-periodos.md#cómo-se-renueva);
falta el cuadro del último mes.

## Por qué

La página usa una copia hecha a mano que llega al 28 de diciembre. Dos ejemplos de lo que eso esconde:

* **Limón:** al por mayor en Lima pasó de S/ 1,94 a S/ 5,47 por kilo del 29 al 30 de diciembre. El boletín lo atribuye a hectáreas perdidas por
  exceso de agua en Sullana y Tambogrande. La página dice +1,8 % en el mes.
* **Zanahoria:** la página dice +20,8 % en el mes. Los últimos 7 días contra los mismos 7 de cuatro semanas antes dan +4,9 % al consumidor, y al
  por mayor en Lima bajó 24 % desde el 2 de diciembre. Subió, y ya bajó.

## La fuente que cubre casi todo

**El tablero público de abastecimiento y precios del SIEA (MIDAGRI)** trae los 26 alimentos de la página (con #496 en `896e1d21`), con las
carnes y con el bonito y el jurel en Lima y Callao. Es un Power BI sin
usuario, igual que el de camas (`ext_camas.py`). Con las consultas de `alimentos_siea.py`:

| Tabla | Qué da | Ritmo | Desde |
|---|---|---|---|
| `PRECIOS_MAYO_MINO1` | Precio por kilo, al por mayor y al consumidor, por ciudad, alimento y variedad | Lunes, miércoles y viernes. Cada ciudad se atrasa por su cuenta | 2019 |
| `PRECIOS` | Precio al por mayor en Lima, por mercado y variedad | Cada día; el mismo día ya trae parte | Sin medir |
| `ABASTECIMIENTO` | Toneladas que entran a los mercados de Lima, por mercado y grupo | Cada día | Sin medir |

**Cómo se comprobó**

* Los precios de Lima se compararon con los de los boletines en PDF, 11 alimentos en 19 días: 209 de 209 iguales. El plátano difiere en 0,02 en 11 de 25 días. En toneladas, iguales las de papa,
  zanahoria, tomate, limón, choclo, ajo, yuca y arveja en los cuatro días mirados.
* Con el promedio simple de variedades por ciudad y la mediana de ciudades salen los precios de `precios.json`: papa 5,62 y 5,62; pollo 11,17 y
  11,15; oveja 22,72 y 22,72. Las diferencias, en «Lo que falta decidir».

**Hasta qué día llega cada ciudad** (consumidor, leído el 30 de diciembre): Andahuaylas y Lambayeque al 30; Arequipa, Ayacucho, Callao, Jaén,
La Libertad, Lima, Madre de Dios, Pasco, Puno y Tacna al 28; Junín al 24; Cajamarca, Ica, Loreto, Moquegua, Piura y Ucayali al 23; Huancavelica al 21;
Huánuco al 18; Chota al 14; Áncash al 7. Amazonas y Tumbes se quedaron en el 27 de noviembre, San Martín en el 23, Juliaca en el 28 de octubre y
Cusco en el 14 de octubre.

## Las que confirman o llegan antes

| Fuente | Qué da | Ritmo | Dónde |
|---|---|---|---|
| Resumen diario (MIDAGRI) | 148 precios al por mayor en Lima, ya por kilo, de los últimos 8 días. **De la página trae 12:** papa, zanahoria, cebolla, zapallo, camote, ajo, tomate, limón, yuca, choclo, arveja y plátano | Día hábil | [gob.pe, colección 338](https://www.gob.pe/institucion/midagri/colecciones/338) |
| Gran Mercado Mayorista (GMML) | Precio y toneladas de verduras y tubérculos. `ext_precios.py` ya lee cinco, y el pollo del de aves | Día hábil | [335](https://www.gob.pe/institucion/midagri/colecciones/335) |
| Mercado de Frutas N° 2 (MMF2) | Precio y toneladas de fruta | Día hábil y sábado | [14](https://www.gob.pe/institucion/midagri/colecciones/14) |
| Mercado de Productores de Santa Anita | Arroz, azúcar, fideos, aceite, leche, huevos, frijol y lenteja | Día hábil | [18](https://www.gob.pe/institucion/midagri/colecciones/18) |
| Aves | Pollo al por mayor y al consumidor en Lima, toneladas, y jurel y bonito | Día hábil | [4](https://www.gob.pe/institucion/midagri/colecciones/4) |
| Huevo | Toneladas y precio | Día hábil | [89379](https://www.gob.pe/institucion/midagri/colecciones/89379) |
| Arroz | Precio y toneladas (estas, solo dibujadas en un gráfico) | Día hábil | [370](https://www.gob.pe/institucion/midagri/colecciones/370) |
| PRODUCE, mercados pesqueros | Precio al por mayor de seis especies en Lima y Callao y seis en regiones; toneladas de todo el pescado junto | Día hábil, publicado entre 0 y 7 días después | [producempresarial.pe](https://www.producempresarial.pe/en/category/pesca-acuicultura/artesanal-om/artesanal-reportes/) |

**El resumen solo no basta:** da 12 de los 26 alimentos en un PDF. Con el de productores y el de aves se llega a 21, sin las carnes. El SIEA da los 26
con una consulta por tabla. Por eso va primero, y los PDF quedan para confirmar.

## Trampas

| Qué pasa | Qué se hace |
|---|---|
| **Un mes de ciudades pasa de 30 000 filas** y el SIEA lo manda cortado, sin error | Se pide de a dos semanas (`tramos`). `filas` falla si la respuesta trae `RT` |
| El número del modelo del SIEA cambia si vuelven a publicar el informe | Se vuelve a leer, como en `ext_camas.py`. De esa respuesta solo se toma el número del modelo |
| La nota del tablero dice que las ciudades reportan lunes, martes y miércoles; los datos son de lunes, miércoles y viernes | Se mira la fecha de cada dato |
| El precio va por bolsa (45 kg), cajón (23), ciento (42 kg el choclo), saco (49) o lata | Se divide por los kilos de la misma fila. Si el envase dice otra cosa, la lectura se detiene |
| «Huevos rosados, bandeja 14 kilos»: el precio **ya es por kilo** | No se divide; el boletín de huevo trae la misma cifra en «S/ x kg» |
| La leche va por lata y el aceite de Santa Anita por litro | La unidad viaja con el dato |
| El resumen repite el precio los domingos y feriados | Nadie lo tomó ese día: no cuenta como dato nuevo |
| El boletín de arroz del 30 de diciembre da 149,0 al Superior Despuntado; ese es el precio del Extra | Se usa el del mercado de productores |
| Las toneladas de huevo de los últimos días están incompletas: el 1 de diciembre pasó de 226 a 255 | Vale el boletín más nuevo; el último día se marca incompleto |
| Las toneladas de un solo día engañan: limón, 1190 el 21 y 170 el 23 de diciembre | Se comparan promedios de 7 días |
| PRODUCE escribe «Especie» o «Especies», pone las fechas en uno o dos renglones y a veces 0.0 donde no hay precio | Las tres formas tienen su muestra. 0.0 es vacío |
| PRODUCE corrige: tres precios del 26 de noviembre cambiaron en un reporte y volvieron en el siguiente | Vale el reporte más nuevo |
| El servidor de PRODUCE manda solo su certificado, sin los intermedios | Faltan dos en `data/ca-intermedios.pem`: Let's Encrypt YR1 (`http://yr1.i.lencr.org/`) y Root YR (`http://yr.i.lencr.org/`). No se apaga la verificación |
| SISAP Ciudades (`sistemas.midagri.gob.pe`) no respondió en ningún intento desde GitHub | No hace falta: el SIEA trae lo mismo, carnes incluidas |

## Qué comparar

Hoy la lista ordena por diciembre contra noviembre. Con los datos del SIEA al 28 de diciembre, al consumidor, mediana de ciudades y la misma variedad:

| Alimento | Semana (7 días contra los 7 anteriores) | **Cuatro semanas (7 días contra los mismos 7 de cuatro semanas antes)** | Mes (como hoy) |
|---|---|---|---|
| Papa | +0,5 % | **+38,2 %** | +36,4 % |
| Zanahoria | 0,0 % | **+4,9 %** | +20,8 % |
| Pollo | +1,3 % | **+7,9 %** | +7,7 % |
| Cebolla | 0,0 % | **+7,1 %** | +15,8 % |
| Limón | 0,0 % | **+3,9 %** | +1,5 % |
| Arveja verde | +4,6 % | **+4,1 %** | −5,0 % |

**Propuesta: ordenar por cuatro semanas y poner la semana al lado, para decir si sigue subiendo.**

* El mes promedia lo de hoy con lo de hace 30 días: por eso la zanahoria aparece segunda cuando ya bajó, y la arveja baja cuando sube.
* La semana sola no sirve para ordenar: en 40 de cada 100 series no cambió nada.
* Es la misma regla que ya usa el Tablero para los precios de Lima (`ext_precios.py`), así que las dos pantallas dirían lo mismo.
* **Lo que se pierde:** pierde precisión donde una ciudad reporta poco, y no quita la estación. Hay historia desde 2019 para comparar con lo usual
  de cada época, como hacen el PMA y la FAO; eso queda para después.

Reglas para la pantalla: el periodo va al lado de cada número; el orden, el mapa, las tarjetas y el detalle usan el mismo; cada ciudad dice la fecha de su
último precio; una semana sin medir dice «sin dato» y nunca 0; mayorista y minorista no se mezclan.

## Pescado

Va por especie y nunca como un solo «pescado». PRODUCE lo da al por mayor (el 28 de diciembre, bonito S/ 14,50 en Lima y Callao, S/ 8,50 una semana
antes). Al consumidor el SIEA solo trae bonito en Lima y Callao (S/ 16,76 en Lima el 28) y jurel en Lima (hasta el 18). #496 ya los muestra así,
desde otro tablero del SIEA que separa cada mercado; conviene leer uno solo de los dos. El precio de PRODUCE es mayorista y no se mezcla con ese. **Toneladas por especie: no se halló ninguna fuente diaria.** La más frecuente es
el [boletín mensual de pesca de PRODUCE](https://www.producempresarial.pe/octubre-2026-boletin-estadistico-de-pesca/), que sale unos dos meses después: el de octubre se publicó el 30 de diciembre. Da las toneladas de
seis especies en Villa María del Triunfo y seis en Ventanilla (bonito, 1711 y 2415 en octubre).

## La revisión de cada día

`alimentos_revision.revisa` compara lo leído con lo que se esperaba y con el último dato bueno, y dice por nombre qué falta y por qué:

| Caso | Qué hace |
|---|---|
| Un alimento, una especie, un mercado o una ciudad no llegó | Sigue con su último precio y su fecha, y se avisa: «sin reporte desde el 29/12». No sale un alimento menos en silencio |
| Un cuadro perdió una fila o cambió de unidad | La lectura de ese boletín se detiene y nombra la fila |
| Un salto de 1,5 veces o más | **Se publica** y se marca para otra lectura. Pasó 3 veces en 480 pasos diarios. El limón de hoy es uno |
| Un cambio de 8 veces o más | Se retiene: es otra unidad. El mayor salto real de 833 pasos fue 2,8 |
| Dos boletines del mismo día no coinciden, o la misma serie trae dos valores | Se retiene hasta saber cuál es |
| La fecha retrocede o no avanza | Se retiene, o se avisa cuántos días lleva (`no_avanza`) |

Los dos cortes salen de medir, no de un acuerdo: si cambian, se vuelven a medir. La revisión general de todos los indicadores se está
preparando aparte; conviene que esta sea una de sus reglas y no un segundo sistema.

## Cómo partirlo

1. **El lector del SIEA** con su historia. Publica donde hoy está `precios.json` recién cuando entre el punto 2. Va en el trabajo `alimentos` de `tablero.yml`, como una
   fuente más de `tools/alimentos_refresca.py`: pregunta cada 15 minutos si el SIEA cambió y lee entero solo entonces.
2. **La pantalla:** periodos iguales, fecha por ciudad y fuera la fecha fija. En #496 (`896e1d21`), con precios de
   diciembre la página sigue igual el 1 de enero y desde el 8 dice «Atrasado». Con el primer precio de enero deja de dibujarse y dice por qué, por
   `MES = '2026-12'` en `alimentos-documento.js`. Esta PR tiene que entrar antes que el primer dato de enero.
3. **La revisión diaria** y su aviso.
4. **Los boletines** como segunda lectura de Lima y para llegar el mismo día.
5. **El pescado** de PRODUCE, con sus dos certificados.

**Terminado quiere decir:** corre solo cada día hábil; los 26 alimentos, con toneladas donde hay; cada dato con su fecha, lugar, nivel y unidad; lo último
bueno se queda con «sin reporte desde…»; un cambio de forma o una fila perdida avisa; nada copiado a mano; y las pruebas del 30 de diciembre pasan.

## Lo que falta decidir

* **Qué variedades entran.** Con todas, estos no dan lo mismo que la página: plátano 4,05 (página 3,43), leche 4,20 (3,75), fideos 6,21 (5,91). Lo sabe
  quien preparó `precios.json`.
* **Cuántos días puede tener un precio** antes de decir «Atrasado» en una ciudad que reporta tres veces por semana. Propuesta: 10, como hoy.
* **Desde cuándo guardar.** Para comparar con lo usual de cada época harían falta tres años o más.

## Pruebas

`python/tests/test_tablero_alimentos_diario.py`, con boletines y respuestas reales del 30 de diciembre en `fixtures/tablero/alimentos-diario/`.
El resumen y los boletines se comparan entre sí: son dos documentos distintos con los mismos precios.
