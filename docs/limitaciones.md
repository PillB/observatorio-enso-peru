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
  tres meses centrada.
- El estado oficial cambia solo cuando el ENFEN o NOAA publican.

## Profundidad de la termoclina (D20)

- Se calcula con GODAS (ver Metodología §7b) y llega unas dos semanas
  después de cerrado cada mes. Frente a la costa GODAS tiene pocas
  observaciones: el valor de Niño 1+2 es una estimación regional.
- La tabla GRD no dice qué producto usar; la elección del observatorio
  está pendiente de confirmación.

## Datos que no se muestran

- **Pronósticos:** no se reproducen los modelos; se enlaza a los
  pronósticos oficiales del ENFEN y de NOAA.
- **Mapa:** muestra el promedio medido de cada región Niño, no un campo
  interpolado.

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

El portal del ENFEN no responde fuera del Perú (su nombre no resuelve
desde GitHub Actions ni desde n8n), y la réplica de la DHN, cuyo listado sí
responde, pide una verificación humana a los servidores para sus PDF
(también a n8n y al recolector del Perú); esa página se registra y nunca se
intenta pasar. El PDF del comunicado llega entonces de la copia más
reciente del [recolector desde el Perú](servidor-peru.md) (que sí alcanza
el portal), de n8n o de la [consola de documentos](documentos-manuales.md)
y, si no hay, del Internet Archive o del repositorio del IMARPE, que recibe
cada comunicado unos 3 días después
([catálogo de fuentes](catalogo-fuentes.md#cómo-se-obtiene-lo-más-reciente-del-enfen)).
Si ninguna vía funciona, el estado se muestra como vencido y el comunicado
queda pendiente en la consola de documentos.

Las páginas web del SENAMHI y de la ANA no responden a servidores fuera
del Perú; el recolector desde el Perú las descarga cada día a las 21:00 si
está instalado. De ellas el sitio usa solo la tabla de avisos
meteorológicos del SENAMHI (`?p=aviso-meteorologico`), y desde el 17-12-2026
solo como respaldo: ese día la página pasó a ser una aplicación sin filas en
el HTML, y el nivel, la vigencia por día y las zonas por distrito de esos
avisos salen del GeoServer del SENAMHI (IDESEP), que sí responde fuera del
Perú ([mapa-alertas](mapa-alertas.md), [niveles-de-aviso](niveles-de-aviso.md)).
Si el GeoServer no responde o sus mapas no coinciden con el aviso, el aviso
queda «Nivel pendiente» (incidencia `idesep-unread`). La capa de peligro de
incendios forestales del SENAMHI solo se lee de GEOSINPAD (INDECI), que no
responde desde Actions ni desde n8n desde el 17-12-2026: mientras tanto falta. Las demás
páginas del SENAMHI y de la ANA se archivan, pero todavía no alimentan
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
