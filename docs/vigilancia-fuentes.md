# Vigilancia de fuentes nuevas

Hay capas y mapas oficiales que podrían mejorar el sitio, pero nadie los ha visto contestar hora tras hora. Durante 14 días se les
pide un dato por hora, junto a las fuentes que hoy se usan, y se anota qué pasó. Al final, cada una dice si sirve o no con
criterios escritos **antes** de empezar. Nada de esto cambia el sitio.

La lista, los criterios y su porqué están en [`data/vigilancia/fuentes.json`](../data/vigilancia/fuentes.json). Una vez que empieza, los
criterios no se tocan: si uno resulta mal pensado, se dice en el informe y se empieza otra vigilancia.

## Qué cuenta como «igual de buena que la de hoy»

Tiene que cumplir todo lo de su fila, con al menos 250 de las 336 rondas medidas. Las horas de atraso y de edad se cumplen en nueve de
cada diez mediciones.

| Fuente en prueba | Se compara con | Qué se le pide |
|---|---|---|
| Caminos departamentales expuestos al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Caminos vecinales expuestos al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Lugar de cada centro poblado expuesto al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Lugar de cada colegio expuesto al aviso de quebradas | Vía nacional expuesta al aviso de quebradas (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 98 % de la muestra ubicada en el Perú |
| Pronóstico de ríos | Estaciones de río (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; su última fecha siempre está por delante; al menos 10 fechas distintas; 80 % de las estaciones de la de hoy |
| Descargas eléctricas observadas | Ninguna | contesta 95 de cada 100 veces; datos de 1 h o menos; al menos 100 fechas distintas; 50 % de la muestra ubicada en el Perú |
| Pronóstico de rayos a 30 minutos | Ninguna | contesta 95 de cada 100 veces; datos de 1 h o menos; al menos 100 fechas distintas; 50 % de la muestra ubicada en el Perú |
| Pronóstico de rayos a 60 minutos | Ninguna | contesta 95 de cada 100 veces; datos de 1 h o menos; al menos 100 fechas distintas; 50 % de la muestra ubicada en el Perú |
| Aviso meteorológico, versión 2 | Aviso meteorológico (el de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; nunca detrás de la de hoy; 90 % de las fechas de la de hoy; 95 % de los avisos conocidos |
| Focos de calor, satélite NOAA-21 | Focos de calor, satélite NOAA-20 (los de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; datos de 12 h o menos; no más de 3 h detrás de la de hoy; 80 % de las fechas de la de hoy; 50 % de los focos de la de hoy en el Perú |
| Sismos, resumen semanal del USGS | Sismos, consulta del USGS (la de hoy) | contesta 95 de cada 100 veces; no más de 2 puntos menos que la de hoy; datos de 0,5 h o menos; 99 % de los sismos de la de hoy desde magnitud 4,5 |
| Mapa de vías del MTC | Ninguna | contesta 95 de cada 100 veces |
| Mapa de Provías Nacional | Ninguna | contesta 95 de cada 100 veces |

- **Centros poblados y colegios:** el tablero ya lee esas dos capas cada hora, solo para el total nacional. Lo que se prueba es si
  también traen bien el lugar de cada uno.
- **Sismos, resumen semanal:** empieza en magnitud 4,5 y la consulta de hoy, en 4. Aunque cumpla, solo puede ser un respaldo.
- **Mapas del MTC y de Provías Nacional:** son páginas, sin un archivo de datos conocido. Aquí solo se sabe si contestan desde GitHub.
  Aunque contesten, falta encontrar sus datos y leer sus condiciones.
- **La SUTRAN no está:** su servicio ya se negó.

El veredicto es uno de cinco: «como la de hoy», «contesta; faltan sus datos», «no alcanza», «faltan datos» o «detenida», con el motivo.

## Qué se anota en cada medición

Una línea por fuente y por hora en `rondas/AAAA-MM-DD.jsonl`, en la rama `data-vigilancia`:

| Campo | Qué dice |
|---|---|
| `contesta`, `estado`, `clase`, `motivo` | Si llegó un dato que se pudo leer, el código HTTP, la clase de falla (las de `enso/reach.py`) y por qué |
| `fecha`, `desde`, `edad_h` | La fecha más nueva y la más vieja que traen los datos, y cuántas horas tiene la más nueva |
| `filas`, `bytes`, `ms`, `huella` | Cuántas filas declara, cuánto pesó, cuánto tardó y una marca para notar si cambió |
| `atraso_base_h`, `filas_mas_que_base`, `cobertura` | En qué se aparta de la fuente de hoy, medida en la misma ronda |

`resumen.md` y `resumen.json` se rehacen en cada ronda. `muestras/` guarda la primera respuesta de cada capa: sus campos no se conocían.

## Cómo pide

- **Dónde:** en GitHub Actions (`vigilancia-fuentes.yml`), que para un repositorio público no cuesta. Desde ahí ya contestan el SENAMHI, el
  USGS y FIRMS. En la computadora del Perú habría que instalar una tarea nueva, porque hoy trabaja solo de noche.
- **Cuándo:** una ronda por hora de reloj. Cada corrida mide la hora en que empieza, espera y mide la siguiente. La lanza el final de
  cada lectura del tablero, porque GitHub cumple pocos de sus propios horarios.
- **Cuánto:** 18 pedidos por hora, 12 al SENAMHI con al menos un segundo entre uno y otro. Donde se puede, se piden pocas filas o solo lo que
  cambió. Ninguna respuesta pasa de 8 MB.
- **Con qué nombre:** el del observatorio, y con las reglas de `robots.txt` del resto del proyecto ([catalogo-fuentes](catalogo-fuentes.md)).
  Sin claves ni cuentas.
- **Si dicen que no:** un 401, 403, 407 o 451, un «no autorizado», una verificación antirobots o, en la NASA y el USGS, un `robots.txt` que lo
  prohíbe terminan la vigilancia de esa fuente. En los servidores del Estado peruano `robots.txt` no decide. Queda anotado en `estado.json` y no se busca otra ruta. Una verificación detiene a todas las de ese servidor.

## Empezar, detener y terminar

- **Empieza** con la primera ronda en `main`: al fusionar el cambio que trae el flujo. Esa ronda escribe `inicio` y `fin` en `estado.json`.
- **La primera ronda se mira a mano.** De varias capas no se conocían los campos, y la dirección de NOAA-21 se dedujo de la de NOAA-20. Un
  404 ahí es un error de esta lista, no de la fuente.
- **Para detenerla**, Actions → vigilancia-fuentes → «Disable workflow».
- **Termina sola** a los 14 días: las corridas ya no piden nada. Con el informe hecho, se borran el flujo, su línea en
  `.github/scripts/watchdog.cjs` y sus filas en [infraestructura](infraestructura.md) y [operaciones](operaciones.md). La rama se queda.

Para rehacer el resumen, sin red, con una copia de la rama en `CARPETA`:

```bash
cd python && python -m tools.vigila_fuentes resumen --archivo CARPETA
```

## Lo que no puede decir

- Dos semanas de verano no dicen cómo se porta una fuente en una emergencia ni en otra estación.
- Una hora sin zona se lee como hora de Lima. Si una capa la escribe en UTC, su edad saldrá cinco horas corrida: se ve en su muestra.
- De las capas grandes se ubica solo una muestra de hasta 100 filas, siempre las primeras.
