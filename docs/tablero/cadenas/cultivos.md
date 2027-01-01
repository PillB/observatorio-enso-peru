# Clima y cultivos: lluvia, temperatura, siembras y límites

Lluvia y temperatura de cada semana en las 196 provincias, pesadas por las hectáreas de papa, cebolla, zanahoria, tomate y limón. Dicen qué tiempo hizo donde se siembra,
**no cuánto se perdió**: eso va en [Cuánto aguanta cada cultivo](#cuánto-aguanta-cada-cultivo). Lo que se siembra y se cosecha por departamento está en [su sección](#siembras-y-cosechas-del-midagri). Las series y sus notas van en la carpeta `datos/` del proyecto, no en el repositorio.

## Qué serie usar

| Serie | De dónde sale | Semanas | Para qué |
|---|---|---|---|
| `lluvia.total.pisco` | SENAMHI, [PISCOp v3.0](https://doi.org/10.6084/m9.figshare.32411886.v2), 0,1°, hecha con pluviómetros | 1981 a 2025 | Estimar y saber qué es lo normal |
| `lluvia.total.imerg` | Satélite de la NASA, IMERG, 0,1° | 1998 a la semana pasada | Lo único que llega a hoy. Falla mucho: ver abajo |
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
| IMERG en AWS | El archivo `temporal` termina el 14-9-2026 (versión definitiva); los días recientes están en `spatial` (versión rápida) | Se juntan, y `publicado` cambia ahí |
| GEOS-IT en AWS | No trae ningún día de 2023 | Solo se usa en las semanas que MERRA-2 aún no tiene |
| PISCOt | El archivo diario da a Lima 8 °C de mínima en agosto, todos los años. Su propia normal y el aeropuerto dicen unos 15. En todo el país, de junio a octubre, la mínima sale baja y la máxima alta, hasta 5 °C | `a_nivel` conserva cuánto se aparta cada semana y la pone sobre la normal de cada mes |
| PISCOt | En Huaral y Cañete la máxima salta a +7 °C en agosto de 1997, y la mínima no | Parece falla de una estación: no apoyarse en ese mes |
| CHIRPS y las API de NASA POWER y de HydroShare | Su `robots.txt` no permite esas rutas a un programa | No se usan |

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
| En siembras, «maíz amiláceo» lleva también el choclo, y «arveja» y «haba», la verde | La serie lo dice en su nombre: `maiz-amilaceo-y-choclo` |
| El limón es un árbol | No tiene siembras, solo cosecha y toneladas |

## Cuánto aguanta cada cultivo

`cultivos_limites.csv` tiene 12 reglas: alimento, etapa, límite, cuánto se pierde, qué pasa, qué se vio en el Perú, estudio y enlace. Salen de 77 cifras publicadas (`cultivos_limites_estudios.csv`), fijadas **antes** de mirar rendimientos.
`cultivos_limites.py` dice en qué provincias se pasa cada límite y, para la papa de la costa, en qué mes se vería en la cosecha.

**Solo la papa lleva cifra en la pantalla.** Cuando forma tubérculos, 4 a 8 semanas después de sembrar, pierde cerca de 7 % por cada °C de noche sobre 15 (entre 4 y 13). Se vería unos cinco meses después de sembrar.

| A favor | En contra |
|---|---|
| Región Lima, agosto a diciembre de 2023: 28 % menos por hectárea que de 2017 a 2022, con noches de 17 a 19 °C | Dentro de 2023 los meses no calzan: diciembre rindió peor que agosto, con noches menos calientes |
| Región Lima, 1997: 16 % menos que en 1995 y 1996 | Son dos años. La rancha, el agua y los precios también cambian en un año caliente |
| Ica y Arequipa, 2023: 4 % menos, con noches cerca de 15 °C o menos | Ica, 1997: cuando mucho 27,7 t/ha, contra 27,9 y 32,3 de los dos años anteriores. Se esperaba que no bajara |
| En Lima, los otros cultivos casi no se movieron en 2023 | En setiembre y octubre de 2026 Lima recibió solo 6 % menos papa |

**Qué la tumbaría:** que la región Lima rinda de setiembre a diciembre de 2026 menos de 10 % por debajo de lo usual, o que Ica baje tanto como Lima. La predicción se escribió antes de abrir esas cifras.

| Decisión | Por qué, y qué se paga |
|---|---|
| El estado es «pasa» solo con más de 0,9 °C sobre el límite | Es lo que falla la temperatura estimada en una semana. Se calla algún caso que sí pasa |
| `cuenta` pide que al menos 2 % de lo que se siembra en un año esté en esa etapa | Una noche caliente sin papa en esa etapa no daña papa. Depende de un calendario usual: si este año se sembró en otra fecha, falla |
| La pérdida se da contra un año normal | Donde lo usual ya pasa el límite, esa parte no es nueva |
| Más arriba de lo que probaron los estudios la pérdida no crece, y sale `al_menos` | No se inventa un daño que nadie midió. Con 23 °C de noche puede quedarse corta |
| En la costa solo cuentan las siembras de papa de abril a setiembre | El MIDAGRI da la región junta. De marzo a junio Lima rinde 8 t/ha: esa papa es de la sierra |
| Huaura y Arequipa salen como «costa y sierra» | Su promedio junta valle y altura: no dice lo que pasó en el valle |
| Tomate, zanahoria, cebolla, camote, choclo y limón no llevan cifra | Hasta 2023 no se vio en el Perú que pasar su límite bajara el rendimiento, o no se pudo probar |

## Deslizamientos

`cultivos_umbral.py` trae desde cuántos milímetros por semana son probables, por región: un [estudio del SENAMHI](https://nhess.copernicus.org/articles/23/1191/2023/) con 377 casos del Perú.
Va de 4 a 15 mm en la costa de Cañete al sur y de 93 a 103 mm en la selva central. El estudio suma rachas de días con lluvia, no semanas, y distingue mal en la sierra norte y en la costa norte y centro.
**No se encontró ninguna cantidad publicada desde la que se pare la cosecha o la carga de camiones.**

## Volver a hacerlo

```bash
cd python && pip install -r requirements-cadenas.txt
python -m enso.cadenas.cultivos lluvia CARPETA SALIDA
python -m enso.cadenas.cultivos temperatura CARPETA SALIDA
python -m enso.cadenas.cultivos siembras CARPETA SALIDA
python -m enso.cadenas.cultivos limites CARPETA SALIDA
```

`CARPETA` lleva tres archivos ya armados: `hectareas.csv`, `imerg.npz` y `temperatura.npz`. `cultivos_nasa.recorta` baja los días nuevos de la NASA y `cultivos_aeropuertos` lee los aeropuertos.
Para `siembras`, los Excel van en `boletines/AAAA-MM.xlsx` y `anuarios/AAAA.xls`, con `siea-origen.csv.gz` al lado.
**Falta un programa que arme esos tres archivos solo:** mientras no exista, la corrida semanal no puede ir sin una persona.
