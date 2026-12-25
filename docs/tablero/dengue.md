# Dengue por distrito: dónde mirar primero

Cada día, `python/enso/tablero/dengue.py` escribe dos listas para las cuatro semanas que vienen. Son un modelo, no un aviso
oficial, y la página lo dice.

| Lista | Qué responde | Quiénes entran |
|---|---|---|
| **Más casos** (`alto`) | Dónde se esperan más casos | Los 50 distritos con más casos esperados |
| **Puede empezar** (`entra`) | Dónde puede empezar un brote | Distritos con menos de 10 casos en cuatro semanas y 10 % o más de probabilidad de llegar a 30 en las cuatro siguientes |

Son dos porque piden cosas distintas: en la primera hay que atender y cortar la transmisión; en la segunda todavía se puede
llegar antes. Un mapa de casos contesta la primera casi igual de bien. La segunda no la contesta.

Estar fuera de las listas no es estar libre de dengue: en las pruebas, 4 de cada 10 brotes empezaron en un distrito que no
estaba entre los 50 primeros.

## Correrlo

```
pip install -r python/requirements.txt
cd python
python -m enso.tablero.dengue --archivo /tmp/dengue --salida /tmp/dengue/publico
```

Tarda medio minuto. En GitHub lo corre `tablero-dengue.yml` a las 14:20 y a las 20:40 de Lima, y el sitio recoge el resultado
en su publicación de las 23:37 y las 12:17.

## De dónde salen los datos

| Dato | Fuente | Cuándo se lee |
|---|---|---|
| Casos confirmados y probables por distrito y semana de este año | CDC Perú (MINSA), [Sala situacional diaria de dengue](https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue) | Cada día |
| Casos por distrito y semana desde 2018, y temperatura habitual | CDC Perú (MINSA), [Observatorio de Clima y Salud](https://app7.dge.gob.pe/maps2/shiny_observatorio_web/) | Al ajustar el modelo |
| Población, viviendas y servicio de agua | INEI, [Censos Nacionales 2025](https://redatamcpv2025.inei.gob.pe/) | Al ajustar el modelo |

- **El distrito es el lugar probable de infección**, no el de residencia ni el del hospital.
- **No hay muertes aquí.** Las muertes por dengue del tablero salen de otra tabla del CDC ([externo](externo.md)).
- **Cada lectura se comprueba.** La suma de los distritos de cada departamento tiene que dar la tabla nacional de la misma
  sala, con 1 % de tolerancia.
- **De 1 a 4 casos no se da el número.** Es la regla del tablero para todo dato de personas, aunque la sala sí lo publique. La
  semana que corre no se guarda: con tan pocos distritos, el total del país descubriría las casillas tapadas.

## Cómo se calcula

Es un modelo endémico-epidémico, la familia que usan los servicios de vigilancia
([Held y Paul](https://doi.org/10.1002/bimj.201200037)). Los casos esperados son la suma de dos partes:

1. **Lo propio.** Los casos de las últimas 2, 4 y 12 semanas, corregidos por si suben o bajan en el distrito, a su alrededor, en
   el departamento y en el país, y por la época del año.
2. **Lo que entra.** La tasa de los distritos a menos de 60 km, la de su provincia y un fondo si tuvo transmisión en cinco años.
   Cuenta más donde la temperatura habitual de esas semanas favorece al zancudo.

Con esa suma y su dispersión (binomial negativa) sale la probabilidad de llegar a 30 casos. Son 19 coeficientes, guardados en
`python/enso/tablero/datos/den_modelo.json`. Ninguno se eligió a mano.

**El atraso.** Los casos de una semana siguen llegando después de que termina. Se midió con cinco cortes de la sala diaria, del
18 al 24 de diciembre de 2026:

| Días desde que terminó la semana | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 16 | 18 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Parte ya notificada | 64 % | 72 % | 79 % | 82 % | 86 % | 89 % | 93 % | 94,5 % | 95,5 % | 96 % | 96,5 % | 98 % | 100 % |

Una semana entra al cálculo desde el cuarto día, dividida por esa parte. Después de unas tres semanas los totales ya no
suben: bajan algo por los casos que se descartan. Con otra tabla (65 % u 80 % en vez de 72 %), los 50 primeros de hoy son los
mismos y en «puede empezar» cambian unos 5 de 70. La tabla sale de una sola semana de un brote grande; la rama
`data-dengue` guarda cada corte para rehacerla.

**El periodo** son las cuatro semanas completas que siguen a la que corre: de la segunda a la quinta después de la última cerrada.

## Cuánto acierta

Para cada año de 2021 a 2026 se ajustó solo con lo anterior y se pronosticó cada cuatro semanas, viendo la última semana
incompleta: 76 fechas, 789 698 casos y 440 brotes que empezaron. Se compara con lo que cualquiera haría sin modelo: tomar los
distritos con más casos en las últimas cuatro o dos semanas.

| De los 50 primeros | Modelo | Mapa de 4 semanas | Mapa de 2 semanas | Lo máximo posible |
|---|---|---|---|---|
| Parte de los casos del país que cayó ahí | 68,7 % | 66,3 % | 67,7 % | 73,5 % |
| Parte de los brotes que empezaron ahí | 59,5 % | 46,8 % | 51,4 % | |

- **En «más casos» la ventaja es chica:** 2,4 puntos sobre el mapa de casos (entre 0,8 y 3,3). En 2025, un año tranquilo, no hubo.
- **En «puede empezar» es clara:** 12,7 puntos (entre 5,5 y 16,7).
- **Una marca no es una certeza.** De los marcados con 10 a 20 % empezó un brote en 8 de cada 100; con 20 a 30 %, en 20; con 30 % o
  más, en 31.
- **El número esperado es grueso.** Con 300 o más casos esperados, en 8 de cada 10 veces hubo entre la mitad y 2,3 veces lo
  dicho. Por eso cada número va con su rango.
- **«Sube» acertó 59 % de las veces y «baja», 79 %.** «Igual» acertó 26 %, así que no se dice.
- **Con el brote creciendo rápido se queda corto.** En una prueba con los casos hasta el 14 de noviembre de 2026, y ajustado sin
  nada de 2026, el modelo esperaba 11 680 casos en la provincia de Lima y hubo 18 568. Aun así, sus 50 primeros captaron 64,0 %
  de los casos del país, contra 56,6 % del mapa, y encontraron 30 de 49 inicios, contra 20. No se publica un total del país: su
  rango no se ha medido.

Los intervalos salen de remuestrear fechas enteras, porque los distritos de una misma fecha no son independientes. Las pruebas
usan los casos ya corregidos y simulan el atraso. Es más fácil que la realidad, y por eso existe el registro que sigue.

### Lo dicho contra lo que pasó

La primera lista de cada semana se sella en `emitidos/AAAA-SS.json` y no se vuelve a escribir. Dos semanas después de que
termina su periodo se compara con los casos: cuánto captaron los 50 primeros, cuánto habría captado el mapa de ese mismo día y si
el rango se cumplió. La página lo muestra. La primera comprobación será posible el 6 de febrero de 2027; hasta entonces dice «aún
sin comprobar». Con seis semanas comprobadas, si el modelo pierde contra el mapa se abre una incidencia.

**Límite de esa medida.** Si alguien fumiga donde la lista dice, habrá menos casos ahí y parecerá que la lista falló. Para saberlo
hace falta anotar qué se hizo en cada distrito, y ese registro no existe.

## Qué se probó y se descartó

Con 155 fechas de 2015 a 2026 y 679 brotes que empezaron, y cada año pronosticado solo con lo anterior:

| Ruta | 50 primeros: casos | 50 primeros: brotes | Qué se decidió |
|---|---|---|---|
| Índice compuesto con pesos fijos (casos, agua, pobreza, clima) | 3,9 % | 14,2 % | Descartado: casi no acierta |
| Mapa de casos de cuatro semanas | 69,9 % | 57,6 % | La vara que hay que ganar |
| Mapa de casos de dos semanas | 71,1 % | 59,2 % | La vara más difícil |
| Modelo de teoría, versión básica | 71,7 % | 64,2 % | Punto de partida |
| Modelo de teoría con el efecto de la temperatura | 72,5 % | 66,3 % | **Elegido** |
| … con el agua del censo | 72,4 % | 66,3 % | No mejora el orden |
| … con la lluvia y la temperatura de esas semanas | 72,5 % | 65,8 % | No mejora, y su signo cambia de un año a otro |
| Árboles de decisión, solo casos | 72,2 % | 68,5 % | Hasta 5 puntos más en brotes, sin poder explicar cada distrito |
| Árboles de decisión con clima | 72,2 % | 71,1 % | Igual |

- **Los cortes de agua de la SUNASS** (76 mil desde 2020) tampoco se asociaron con más dengue en las semanas siguientes: −0,02
  (entre −0,08 y 0,04). No prueba que no influyan. Los estudios que lo ven hablan de meses, y el registro no trae todos los
  cortes.
- **Que el agua no ordene no quiere decir que no importe.** El agua guardada es donde se cría el zancudo. Cada distrito dice
  cuántas viviendas tienen que guardarla, sin red o sin servicio diario o con seis horas o menos, para saber qué revisar ahí.
- Otros encontraron algo parecido. En [Singapur](https://pmc.ncbi.nlm.nih.gov/articles/PMC6091171/), con 315 barrios, el clima casi
  no sumó una vez conocidos los casos. En la [costa norte del Perú](https://pmc.ncbi.nlm.nih.gov/articles/PMC12588092/), modelar
  ayudó poco con los casos y más con los inicios, aunque con unos 11 inicios la prueba es corta. En
  [más de 180 lugares](https://medrxiv.org/content/10.1101/2024.10.22.24315925.full.pdf) casi ningún modelo ganó a repetir el último
  dato.

## Lo que no hace

- **No está probado que ordenar distritos evite casos o muertes.** No encontramos ningún estudio que lo muestre. Lo probado es
  dónde caen los casos.
- **No reemplaza las alertas del CDC Perú.** La única lista oficial por distrito que encontramos es la de la
  [alerta 001-2026](https://epipublic.dge.gob.pe/uploads/alertas/alertas_20261_09_145341.pdf), del 9 de enero: nombra 33 distritos con
  casos en aumento. En las semanas siguientes captaron 64 % de los casos; los 33 primeros de este modelo, 68 %, y los del mapa, 70 %. Es
  una sola fecha, y aquella lista no buscaba ordenar por número de casos.
- **No dice cuándo ni dónde dentro del distrito.** La fuente no baja de distrito.
- **No mide gravedad, camas ni capacidad de respuesta.**
- **No conoce lo que se hizo:** fumigación, vacunas o recojo de recipientes.
- **No ha visto un año como este.** Cuando los casos superan lo que hubo desde 2018, el modelo extrapola.
- **La probabilidad favorece algo a los distritos con más gente,** porque llegar a 30 casos es más fácil con más personas.
- **No reemplaza a otros puntajes.** Un puntaje por departamento que mezcla peligro, daños y capacidad contesta otra pregunta. Si
  los dos salen juntos, cada uno dice qué ordena.

## Cuando algo falla

Si la sala no responde o su lectura no es creíble, la corrida falla y no toca nada: quedan la lista anterior y su fecha. La
incidencia «La lista de dengue por distrito necesita revisión» se abre con un corte de más de 7 días y con los códigos marcados con
«sí»; se cierra sola.

| Código | Qué pasó | ¿Incidencia? |
|---|---|---|
| `den-sala-caida` | La sala no respondió, cambió o llegó incompleta. No se escribe nada | Tras 7 días |
| `den-lectura-rechazada` | Llegó entera, pero con un corte más viejo, o las semanas ya cerradas bajaron más de 20 %. No se escribe nada | Tras 7 días |
| `den-total-baja` | Las semanas ya cerradas bajaron entre 3 y 20 %. Se usa, y se dice | No |
| `den-suma` | Los distritos de un departamento no suman lo que dice la tabla nacional | No |
| `den-sin-codigo` | Un distrito de la sala no está en la lista de distritos. Sus casos no se cuentan: agréguelo a `OTROS_NOMBRES` de `den_sala.py` | Sí |
| `den-semana-hueco` | Faltan una o dos semanas de las doce que mira el modelo y se estimaron con las de al lado | No |
| `den-silencio` | Un departamento con 100 casos o más bajó a menos de la mitad de una semana a otra. Pasó en 16 de 1 582 semanas desde 2018: lo más probable es que falte notificación | No |
| `den-corte-viejo` | La sala lleva más de 5 días sin un corte nuevo | Tras 7 días |
| `den-modelo-viejo` | El modelo se ajustó hace más de 400 días | Sí |
| `den-peor-que-el-mapa` | Con seis semanas comprobadas o más, el modelo captó menos casos que el mapa | Sí |
| `den-fuera-de-rango` | Con seis semanas comprobadas o más, lo que pasó cayó fuera del rango mucho más de lo previsto | Sí |

## Reajustar el modelo

Una vez al año, cuando el CDC cierre el año anterior, o antes si se abre una de las incidencias con «sí»:

```
pip install -r python/requirements-dengue.txt
cd python
python -m tools.dengue_fuentes observatorio --carpeta /tmp/dengue   # unos 12 minutos
python -m tools.dengue_fuentes censo --carpeta /tmp/dengue
python -m tools.dengue_entrena --carpeta /tmp/dengue --escribir
```

La última orden imprime la comparación con el mapa de casos, año por año. No fusione un ajuste que pierda contra el mapa en las
dos listas. Compare también los coeficientes: uno que cambie de signo pide una explicación antes que un cambio.

## Los archivos de la rama `data-dengue`

| Archivo | Qué es |
|---|---|
| `publico/lista.json` | El documento `tablero-dengue/1` de la página |
| `publico/resumen.json` | `tablero-dengue-resumen/1`: lo mínimo para la línea de «Lo que viene» |
| `casos/AAAA.json` | La última lectura de cada año, con las casillas de 1 a 4 tapadas (`null`) |
| `cortes.json` | El total del país en las diez últimas semanas, en cada corte |
| `emitidos/AAAA-SS.json` | La lista sellada de cada semana |

La historia de la rama conserva cada lectura diaria por distrito, que ninguna fuente guarda: con ella se podrá medir el atraso de
cada departamento por separado.
