# Limitaciones conocidas

## No es un servicio de alerta

El observatorio reúne y explica datos públicos. Los avisos oficiales en el
Perú son los comunicados del ENFEN; la respuesta ante emergencias la
coordinan INDECI, CENEPRED y los gobiernos regionales y locales. SENAMHI
emite los avisos meteorológicos.

## Retraso de los datos

- La TSM semanal llega con unos días de retraso; los índices mensuales,
  después de cerrar el mes.
- El ICEN se publica con un trimestre de retraso porque es una media de
  tres meses centrada. Si el informe técnico del ENFEN ya trae el valor
  oficial de un mes que falta en el archivo del IGP, se muestra aparte, con su
  cita, y no entra a la serie (`icen-from-informe`).
- El estado oficial cambia solo cuando el ENFEN o NOAA publican.

## Profundidad de la termoclina (D20)

- Se calcula con GODAS (ver Metodología §7b) y llega unas dos semanas
  después de cerrado cada mes. Frente a la costa GODAS tiene pocas
  observaciones: el valor de Niño 1+2 es una estimación regional.
- La tabla GRD no dice qué producto usar; la elección del observatorio
  está pendiente de confirmación.

## Datos que no se muestran

- **Pronósticos de El Niño:** no se reproducen los modelos; se enlaza a los
  pronósticos oficiales del ENFEN y de NOAA.
- **Mapa:** muestra el promedio medido de cada región Niño, no un campo
  interpolado.

## Pronósticos del Tablero

El Tablero sí muestra pronósticos. Ninguno es un aviso oficial.

- **Tormentas** (próximas 6 horas, sin cuenta): es experimental y de este
  proyecto. De cada 10 marcas con 3 horas, 6 o 7 en todo el Perú no ven lluvia
  fuerte en ese punto; en la costa, 8 en el examen. Pronostica lluvia, no
  inundación ni huaico. Desde el 28 de diciembre de 2026 se calcula en Google
  Cloud, con la Mac del propietario de respaldo; si ninguno calcula, la página
  lo dice. Los pronósticos anteriores y la cuenta de aciertos día por día
  están solo en el equipo que calcula; el sitio guarda el último
  cálculo, con el resumen de aciertos
  ([tormentas](tormentas.md#qué-se-guarda-y-cómo-se-corrige)).
- **Dengue por distrito** (próximas 4 semanas, sin cuenta): también es de este
  proyecto. Dice dónde mirar primero; estar fuera de sus listas no es estar
  libre de dengue ([dengue](tablero/dengue.md#lo-que-no-hace)).
- **GLP vehicular por provincia** (a prueba, sin cuenta): también es de este
  proyecto. Dice dónde podría faltar, sin confirmar. No ve un desabastecimiento
  de todo el país, ni balones, gasolina o diésel, y «ninguna señal» no quiere
  decir que haya gas ([glp-senal](tablero/glp-senal.md#qué-mira-y-qué-no)).
- **Lluvia, crecidas y deslizamientos** (con cuenta): son del ECMWF y del
  SENAMHI ([prospectiva](tablero/prospectiva.md)).

## Señal del equipo GRD

La tabla tiene huecos (por ejemplo, entre +0,5 y +1,3 °C de TSM costera).
Esos valores quedan sin clasificar hasta que el equipo los defina. La
política está en estado borrador.

La regla de vientos no se aplica: la política pide confirmarla antes, y el
índice «costero» mide el Pacífico oriental abierto (135°O–120°O), no la costa
del Perú. Se muestra el viento y su dirección, sin color.

## SOI Troup

Se calcula con la base 1951–1992 de las presiones del CPC; BoM usa
1933–1992. La diferencia típica frente a BoM es de 0,7 unidades.

## Acceso a las fuentes

El portal del ENFEN no siempre responde fuera del Perú: en octubre de 2026
su nombre no resolvía desde GitHub Actions ni desde n8n; desde el 30 de
noviembre, como tarde, responde a Actions, y hoy la corrida lo lee directo.
La réplica de la DHN, cuyo listado también responde, pide una verificación
humana a los servidores para sus PDF (también a n8n y al recolector del
Perú); esa página se registra y nunca se intenta pasar. Si el portal vuelve a
cortarse, el PDF del comunicado llega de la copia más reciente del
[recolector desde el Perú](servidor-peru.md), de n8n o de la
[consola de documentos](documentos-manuales.md) y, si no hay, de gob.pe, del
repositorio del IMARPE, que recibe cada comunicado unos 3 días después, o del
Internet Archive
([catálogo de fuentes](catalogo-fuentes.md#cómo-se-obtiene-lo-más-reciente-del-enfen)).
Si ninguna vía funciona, el estado se muestra como vencido y el comunicado
queda pendiente en la consola de documentos.

Las páginas web del SENAMHI y de la ANA no responden a servidores fuera
del Perú; el recolector desde el Perú las descarga cada día a las 21:00 si
está instalado. De esa copia el sitio usa la lista de avisos meteorológicos del
SENAMHI (el servicio de su aplicación; la página `?p=aviso-meteorologico`, sin
filas desde el 17-12-2026, queda de respaldo): da el título, las fechas y el
nivel de cada aviso. Las zonas por distrito y día salen del GeoServer del
SENAMHI (IDESEP), que sí responde fuera del Perú
([mapa-alertas](mapa-alertas.md), [niveles-de-aviso](niveles-de-aviso.md)).
Por eso un aviso emitido después de las 21:00 puede tardar hasta la copia de la
noche siguiente, salvo que lo traigan antes Telegram o los propios mapas.
Si el GeoServer no responde o sus mapas no coinciden con el aviso
(`idesep-unread`), el aviso de la lista conserva su nivel, pero sin zonas: se pinta
entero cada departamento que nombra; uno que no está en la lista queda
«Nivel pendiente».

El portal del COEN del INDECI tampoco responde fuera del Perú desde el
21-12-2026: sus reportes, boletines y PDF llegan solo por el recolector del
Perú, una vez por noche. Cada noche baja hasta 80 publicaciones y vuelve hasta 72
horas atrás; si el equipo pasa más tiempo apagado, queda un hueco y la corrida lo
anota (`coen-feed-gap`).

Las demás páginas del SENAMHI y de la ANA se archivan, pero todavía no alimentan
indicadores. Del IMARPE, el repositorio a veces no alcanza a GitHub Actions
(del 22 de octubre al 22 de diciembre de 2026 el nombre no resolvía fuera del
Perú; desde el Perú responde, según las mediciones del recolector): la sonda
semanal mide cada lunes a quién se lo asigna y, cuando Actions no lo alcanza,
asigna sus búsquedas al recolector del Perú, y desde el kit 2 del recolector
también los paquetes y PDF de cada documento van en su copia; sin ellos, los
PDF llegan por la DHN, el Internet Archive o la consola de documentos. Su
sitio web responde a n8n; a Actions le pide a veces una verificación
anti-robots (2 de 3 lecturas del 26 de octubre de 2026).

## ERSSTv6

NOAA dejó de actualizar ERSSTv5 en 2026. Las series mensuales largas de
Niño 1+2 y 3.4 usan ERSSTv6 de PSL llevado a la base 1991–2020, que no es
idéntico a lo que usa ENFEN para el ICEN; por eso no se publica un ICEN
propio.

## Memoria de desastres

Los límites del catálogo de desastres y de sus indicadores están en
[`memoria-desastres.md`](memoria-desastres.md#límites). Los principales:
un lugar sin registros no es un lugar sin peligro (las fuentes registran
más donde hay más gente y acceso); las fuentes cambian en 2016 y no se
comparan en cantidad; «1 de cada X años» y «probabilidad en 5 años» son
frecuencias del pasado que anticipan poco por distrito (AUC 0,55) y mejor
por provincia (0,75), y la razón de El Niño cuenta lugares con daños, no
la magnitud del daño.
