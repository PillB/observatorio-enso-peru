# Tablero: datos externos

`python -m enso.tablero.externo` arma cada hora el documento `tablero-externo/1` ([contrato](contrato/externo.schema.json)):
lo que dicen hoy las instituciones, para la mitad izquierda de la pantalla «Cómo amaneció». `tablero.yml` lo comprueba y lo
envía a `/api/tablero/ingesta/externo`.

```
cd python
python -m enso.tablero.externo --out /tmp/externo.json --estado /tmp/estado.json --modo demo
python ../docs/tablero/contrato/validar.py externo /tmp/externo.json
```

Salidas: 0, publicó; 1, ninguna fuente respondió (el documento se escribe y lo dice); 2, no pudo correr.

## Reglas

- **Un hueco no es un cero.** Si una fuente no responde o cambió, sus indicadores quedan `sin_dato` con el motivo. Las
  demás no cambian.
- **Un nivel fuera de su escala no se adivina.** Hay una sola tabla de traducción (`ext_base.RANGOS`): el SENAMHI publica
  tres escalas con números parecidos (avisos 1 a 4, SONICS 1 a 3, estaciones −1 a 3).
- **Un bloqueo es un «no».** Un 403 o una página de verificación no se rodea: la fuente pasa a registro manual.
- **De 1 a 4 personas no se da el número.**
- **El color de hoy sale del mapa de hoy.** El de mañana no lo cambia hasta las 00:00 de Lima.

## Fuentes

| Fuente (`id`) | Clase | Vence a las | De dónde sale |
|---|---|---|---|
| `senamhi-avisos` | aviso | 3 h | GeoServer, capa `g_aviso:view_aviso`, por número y día |
| `senamhi-umbrales` | observado | 2 h | GeoServer, `g_umbrales:umbrales_precipitacion` |
| `senamhi-rios` | observado | según el ritmo de cada estación | GeoServer, estaciones hidrológicas |
| `senamhi-embalses` | observado | 7 días | GeoServer, `g_dbphisis:reservorios` |
| `senamhi-quebradas`, `senamhi-expuestos-*` | aviso | 38 h desde las 00:00 de su fecha | GeoServer, grupo `g_acti_quebrada` |
| `senamhi-sonics-vias` | modelo | al terminar el día | GeoServer, SONICS vial: la capa cuyo día es hoy, según `SONICS-PRONOSTICO-0k` |
| `mtc-vias` | reporte | 36 h desde las 00:00 de su fecha | Libro de Excel que el centro de emergencias del MTC sube cada mañana a gob.pe |
| `sunass-cortes` | reporte | 24 h sin un corte nuevo | Buscador público del registro de interrupciones de la SUNASS |
| `midagri-mercado` | reporte | 6 días | Boletín en PDF de cada día hábil, en la página del mes de gob.pe |
| `cdc-diarreas`, `cdc-respiratorias` | reporte | 21 días | Boletines semanales en PDF que enlaza la página de vigilancia del CDC |
| `cdc-leptospirosis` | reporte | 21 días | El mismo tipo de boletín, que baja `tablero-lento.yml` una vez al día |
| `cdc-dengue` | reporte | 13 días | Sala situacional del CDC |
| `defunciones` | reporte | 3 días | `sinadef.appsbi.net`, un sitio independiente que cuenta los datos abiertos del SINADEF. No es una cifra del Minsa |
| `defensoria-conflictos` | reporte | 62 días | Reporte mensual, página HTML |
| `enfen` | reporte | 20 días, o dos días después del comunicado anunciado | Copia publicada por este observatorio |
| `titulares` | reporte | 30 h | Noticias agrupadas por este observatorio |
| `indeci-impacto`, `susalud-camas` | manual | 24 h | Se anotan a mano en la consola |

La consola de datos internos toma la lista de fuentes manuales del propio documento (clase `manual`, con producto y
enlace): no hay otra copia que mantener.

## Rutas comparadas

Medido el 24 de diciembre de 2026 desde un servidor fuera del Perú. Falta repetirlo otros dos días.

| Dato | Ruta | Resultado | Decisión |
|---|---|---|---|
| Dengue | PDF semanal del CDC (SE 49) | 18,55 MB a 11–15 kB/s: más de 20 minutos, y una semana más viejo | No |
| Dengue | Sala interactiva del CDC | 60 s para los 25 departamentos, 66 kB, SE 50; los departamentos suman el total nacional | **Sí**, solo cuando cambia su fecha de corte |
| Impacto humano | Portal del INDECI | No responde fuera del Perú | No |
| Impacto humano | Copia del recolector del Perú | Trae 6 reportes de hechos sueltos de los cerca de 40 diarios: sumarlos contaría de menos | No |
| Impacto humano | Capa de emergencias del INDECI (GEOSINPAD), con la evaluación de daños de cada una | No responde fuera del Perú; al recolector del Perú sí le responde ese servidor. De enero a mayo de 2017 queda a menos del 3 % del balance oficial, pero la copia de noviembre de 2026 no traía daños después de mayo | Falta medir desde el Perú si está al día |
| Impacto humano | Seguimiento del CENEPRED | Responde; el último informe es del 6 al 12 de agosto | No |
| Impacto humano | Acumulados citados en la prensa | Fechas irregulares; el último encontrado es del 20 de marzo | Registro manual |
| Vías | API de la SUTRAN | 403, «Acceso no autorizado»: solo atiende a su propio mapa, y no se rodea | No |
| Vías | Reporte diario del MTC | 2,8 MB en 2 s; 126 tramos, 7 interrumpidos el 24; los cinco últimos se leen y cuadran con su resumen (uno, con un tramo de diferencia) | **Sí**, una vez por reporte |
| Agua | SEDAPAL | Solo Lima y Callao, y sin datos | No |
| Agua | Registro de la SUNASS | 31 días: 12 MB en 23 s, 1 397 cortes; 3 días: 1,5 MB en 9 s | **Sí**: el mes una vez al día y 3 días cada hora |
| Diarreas y respiratorias | Boletines en PDF del CDC (SE 48) | 600 kB en unos 45 s y 200 kB en 17 s; la tabla de los 25 departamentos suma el total | **Sí**, una vez por edición |
| Leptospirosis | Boletín en PDF del CDC (SE 48) | 5,4 MB en 7 min 34 s; las muertes por departamento suman las 92 del texto. Los casos por departamento están solo en una imagen | **Sí**, una vez por edición, en una corrida aparte |
| Alimentos | Boletín diario del MIDAGRI | 800 kB en 1,2 s; se leen 14 de los 15 de diciembre (al del 17 le falta el texto) | **Sí**, una vez por boletín |
| Muertes por toda causa | Archivo del SINADEF en el portal de datos abiertos | 418, página de bloqueo, desde un servidor y desde GitHub Actions, con el nombre propio del robot. No se rodea | No |
| Muertes por toda causa | La copia que enlaza esa ficha, en `drive.minsa.gob.pe` | 403 | No |
| Muertes por toda causa | El archivo diario del Minsa, en `files.minsa.gob.pe` | 403 a un pedido con el nombre propio del robot, desde fuera del Perú. Falta medirlo desde el equipo del Perú y pedirle acceso al Minsa | No |
| Muertes por toda causa | Copia archivada en Zenodo | 1,1 millones de registros, pero acaba en mayo de 2024 | Solo para comparar |
| Muertes por toda causa | `sinadef.appsbi.net` | 45 kB entre tres respuestas, la mayor en 2 s, con datos hasta la víspera; los departamentos suman el total en los 36 meses | **Sí, si el propietario acepta leer la cuenta de un tercero**: ver «Muertes por toda causa» |
| Conflictos | Reporte de la Defensoría | HTML de 3 MB en 1,5 s | **Sí**, una vez por mes |

El mapa de la portada del reporte de la Defensoría no se actualiza: el de setiembre y el de octubre dicen lo mismo. Se lee la
tabla por departamento, y solo si sus filas suman el total nacional.

La aplicación del CDC es irregular: el 24 de diciembre respondió entera en 60 s y, menos de una hora después, dos veces no
terminó en 190 s. Por eso va casi al final de la corrida, se guarda lo que alcanza a llegar, la hora siguiente se pide solo lo que
falta y, si una edición nueva no llega, sigue la anterior con su fecha.

El reporte del MTC cubre solo la red vial nacional, y trae nombres y teléfonos: se leen el departamento y el estado de cada
tramo, nada más. Un corte de agua cuenta entre su inicio y la hora en que la empresa **prevé** reponerlo: el registro no
confirma que haya vuelto. La oficina de Lima de la SUNASS incluye al Callao.

Las diarreas y las respiratorias son episodios, no personas, y las respiratorias son solo de menores de 5 años: el boletín no
siempre lo dice, pero su razón por habitante solo sale con esa población, y se comprueba en cada edición. El ingreso de
alimentos mide el Gran Mercado Mayorista de Lima, no el país, y se compara con el promedio de los cuatro últimos días iguales.
Los datos son de EMMSA; el boletín, del MIDAGRI.

## Muertes por toda causa

Son los certificados de defunción de cualquier causa. **No son muertes por lluvias**: de enero a mayo de 2017 solo 44
certificados nombran una causa de ese tipo, y el INDECI contó 162. Por eso cada cambio dice «causa del cambio no establecida»
(la de cada muerte sí está en su certificado), no hay nivel ni color, y no se mezclan con «Impacto humano» ni con las muertes por dengue, que siguen saliendo del CDC y ya están
dentro de este total.

**Quién cuenta.** El Minsa publica el archivo, pero sus servidores no le responden a este robot. El sitio que se lee dice que
su fuente son esos datos abiertos; no dice quién lo opera ni en qué condiciones se puede usar, y no tiene `robots.txt`. En la
pantalla la fuente es el sitio, no el Minsa, y la frase principal dice «cuenta no oficial». Tres cosas que hay que saber de él:

- **Cómo consigue el archivo.** [Su código](https://sinadef.appsbi.net/analisis/metodologia/) lo baja de `files.minsa.gob.pe`
  presentándose como un navegador, porque ese servidor «responde 403 sin un User-Agent de navegador». Este robot no hace eso.
- **Qué dijo el portal.** Según [la ficha de Zenodo](https://zenodo.org/records/20735474), el 24 de mayo de 2026 el portal anunció
  «el cierre del SINADEF» y dejó las defunciones generales «temporalmente deshabilitada hasta nuevo aviso». El sitio dice haber
  recibido 63 publicaciones desde el 8 de agosto.
- **Qué más publica.** Su análisis de setiembre de 2026 lista 19 muertes una por una, dos de ellas de menores de edad. De aquí
  solo se leen totales por mes y departamento, pero la fuente enlaza a su portada.

El departamento es donde ocurrió la muerte, «no dónde vivía la persona», según el sitio; la copia de Zenodo cuenta por domicilio.
Lo que se comparó, sin nada que cubra 2024 a 2026, que es lo que se ve en pantalla:

| Contra qué | Sitio | Otra fuente | Diferencia |
|---|---|---|---|
| Defunciones registradas en 2023, [Indicadores básicos 2024 del Minsa](https://www.dge.gob.pe/Asis/indbas/2024/04%20indicadores%20basicos%202024%20-%20nivel%20nacional.pdf) | 128 066 | 126 339 | +1,4 % |
| 2017, [copia de Zenodo](https://zenodo.org/records/20735474) | 99 923 | 98 945 | +1,0 % |
| 2019, la misma copia | 129 951 | 114 869 | +13,1 % |
| 2021, la misma copia | 260 692 | 248 313 | +5,0 % |
| 2023, la misma copia | 128 066 | 110 664 | +15,7 % |

Los totales de Zenodo contienen información del SINADEF (Minsa), disponible con la licencia
[Open Data Commons Attribution, ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/).

La edición 2025 de esos indicadores repite 126 339 y le pone el año 2024: es la cifra de 2023. Las diferencias con Zenodo no
están explicadas: esa copia es más vieja, y 24 004 de sus líneas están cortadas por la mitad.

**Qué se compara.** El último mes cerrado contra el mismo mes del año anterior. Un mes se da por cerrado cuando el sitio ya
cargó siete días del siguiente, porque los certificados se registran tarde; ese margen es una suposición y falta medirla.

No se compara con el promedio de varios años, porque la forma de registrar cambió dos veces. El 14 de octubre de 2022 el Reniec
[retiró el acceso de los médicos](https://andina.pe/agencia/noticia-reniec-conoce-las-nuevas-disposiciones-para-emitir-certificado-y-acta-defuncion-914463.aspx)
y los certificados volvieron al papel: ese mes la cuenta bajó de 13 526 a 10 242. Y desde el 1 de mayo de 2024 el certificado
[pide DNI electrónico](https://rpp.pe/politica/gobierno/minsa-implementa-emision-de-certificados-de-defuncion-con-firma-digital-para-evitar-falsificaciones-noticia-1547159):
Lambayeque pasó de 233 muertes en abril a 503 en mayo. Un promedio con meses anteriores a mayo de 2024 mostraría un exceso que
puede ser solo del registro, y por eso ninguna comparación los usa.

Junto a cada cambio va lo que ese mismo cambio dio en los 12 meses anteriores. En noviembre de 2026 las muertes del país
subieron 20 %, y en esos 12 meses el cambio estuvo entre −5 % y 7 %. Madre de Dios subió 33 %, pero ya había tenido un mes
con 47 %. Algún departamento siempre llega a su mayor cambio, así que se dice cuántos fueron antes con la misma cuenta. De
mayo a octubre de 2026 fueron 2, 0, 1, 1, 2 y 5; en noviembre, 9. De enero a abril dio 0, 3, 1 y 0, pero no se cuentan: usan
meses anteriores a mayo de 2024. Son pocos meses y no son independientes: un alza del país mueve a todos a la vez.

**Cuándo no se publica.** Queda sin dato, dice por qué y no sigue la lectura anterior si:

- los departamentos no suman el total, aparece uno desconocido o el mes del país sale de lo creíble (8000 a 60 000 muertes);
- el archivo tiene menos de 1,6 millones de registros, más de 10 millones o 1 % menos que en la última lectura buena;
- algún mes de algún departamento o del país trae menos muertes que en la última lectura buena (más de 10 y más del 1 %), o un
  mes ya cerrado crece demasiado (más de 10 muertes sobre un 10 % en el país o un 25 % en un departamento).

La última lectura buena se recuerda aunque haya fallas de por medio, y el mismo archivo malo se rechaza cada vez que llega. Lo
que esto no atrapa: un archivo incompleto en la primera lectura, cuando no hay con qué comparar, y una cifra falsa puesta a
propósito. Si el registro corrige de verdad un mes hacia abajo, la fuente queda sin dato hasta que alguien suba `VERSION` en
`ext_defunciones.py`: es a propósito, para que lo mire una persona.

Si el sitio no responde, sigue la lectura anterior con su fecha y a los tres días queda «atrasada». Con menos de 50 muertes en
uno de los dos meses no hay porcentaje. Se le pregunta cada seis horas, y las series se piden solo si algo cambió. No se compara
con ayer: los últimos días siempre están incompletos.

## Titulares

Cuentan notas de prensa de las 24 horas anteriores a la publicación del sitio, no hechos comprobados: un mismo huaico sale en
varias. No llevan nivel. Una dimensión se publica si su regla acierta en 85 de cada 100 titulares etiquetados a mano
(`python/tests/fixtures/tablero/titulares-etiquetados.json`). La regla se ajustó con los del 10 al 17 de diciembre y se
midió con todos los que eligió entre el 18 y el 24:

| Dimensión | Aciertos | ¿Se publica? |
|---|---|---|
| Transporte | 44 de 44 | Sí |
| Agua | 6 de 8 | No |
| Social, alimentos | Menos de 20 titulares en 14 días | No |

Son 44 y no 100 porque no hubo más. No se midió cuántos titulares válidos deja fuera. Si solo contaran las notas que dicen
que la vía quedó cerrada, serían cerca de 8 de cada 10: por eso el nombre dice «carreteras afectadas» y no «vías bloqueadas».

## Tamaño

La meta era 300 kB y el documento pesa cerca de 610 kB. La diferencia son los distritos cuyo aviso no es el de su provincia (519 el 24
de diciembre): sin ellos una agencia en amarillo saldría en rojo, porque la provincia lleva el nivel más alto de los suyos.
Si pasa de 900 kB (la ingesta acepta 1 MB), se quitan esos distritos, se dice en la fuente y se registra `tablero-recortado`.

## Memoria entre corridas

`--estado` guarda el corte de las 07:00 de Lima (para «desde ayer»), el último número de aviso, el ritmo de cada estación, la
última sala de dengue, los últimos reportes de conflictos, de vías, de salud, de muertes y del mercado y los cortes de agua abiertos. En Actions vive en la caché. Si se pierde, la corrida siguiente
tarda uno o dos minutos más y no hay «desde ayer» hasta el otro día.

`tablero-lento.yml` baja aparte lo que no cabe en la corrida de cada hora y lo deja en otra caché, que `externo --lento` suma a
la memoria. Si una edición nueva no llega o no se entiende, esa corrida falla, el tablero sigue con la anterior y su fecha, y al
día siguiente se vuelve a intentar.

## Vigilancia

`.github/scripts/tablero-vigila.cjs` pregunta a `/api/tablero/salud` hace cuánto llegó el último documento. Pasadas 3 horas abre
una incidencia y la cierra cuando vuelve a llegar uno. Lo corren `tablero.yml` cada hora, que ve un envío que falla, y
`watchdog.yml` cada 6 horas, que ve si `tablero.yml` dejó de correr.

## Eventos

Cada corrida los deja en su resumen y no abren issues: una fuente que falla una hora y vuelve a la siguiente abriría y
cerraría uno cada vez. La pantalla ya muestra el motivo de cada hueco.

| Código | Significado | Qué hacer |
|---|---|---|
| `tablero-fuente-caida` | La fuente no respondió, bloqueó el pedido o cambió de formato | Leer el motivo; si dura un día, abrir la fuente a mano |
| `tablero-lector-roto` | El lector falló con un error que nadie previó | Es un error del código: guardar la respuesta y agregar el caso a las pruebas |
| `tablero-fila-ilegible` | Una o pocas filas no se leen y las demás sí (hasta 5 %) | Nada, salvo que crezca |
| `tablero-fenomeno-nuevo` | El SENAMHI usa un tipo de aviso sin clasificar; se cuenta como lluvia | Clasificarlo en `ext_senamhi.py` |
| `tablero-distrito-desconocido` | Un distrito de la capa no tiene código del INEI con ese nombre | Agregar el nombre a la tabla de lugares |
| `tablero-recortado` | El documento pasaba de 900 kB y se quitaron los distritos | Nada, si fue un día con avisos en todo el país |

## Cambios de formato

`python -m tools.deriva_tablero` aplica cada cambio conocido (una clave renombrada, otra escala, coma decimal, hora sin zona, capa
vacía, archivo cortado) a cada respuesta archivada. Falla si un indicador vigente cambia de valor sin que nada avise. No puede
ver un cambio que caiga dentro de la misma escala, por ejemplo que el SENAMHI invierta 2 y 3.
