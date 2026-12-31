# Clima y cultivos: qué fuentes hay y en qué quedó

**En pausa desde el 31 de diciembre de 2026, 18:25 de Lima. Todavía no hay ninguna serie, rango ni efecto sobre el rendimiento.** Esto es solo lo que se
encontró al abrir las fuentes. Los dos programas de `python/enso/cadenas/cultivos_*.py` son borradores sin pruebas: no se unen así.

## Fuentes abiertas

| Fuente | Qué da | Hasta | Trampa |
|---|---|---|---|
| SENAMHI, [PISCOp v3.0](https://doi.org/10.6084/m9.figshare.32411886.v2) | Lluvia diaria a 0,1° hecha con pluviómetros del Perú, desde 1981 | 2025 | Se publicó el 14-11-2026: sirve para lo normal y para años pasados, no como dato que se conocía ese día |
| SENAMHI, [PISCOt v1.2 a 0,1°](https://doi.org/10.6084/m9.figshare.35281606.v1) | Temperatura mínima y máxima diaria, desde 1981 | 2025 | Se publicó el 11-12-2026: lo mismo. Hay normales a 0,01° en [mínima](https://doi.org/10.6084/m9.figshare.35335756.v2) y [máxima](https://doi.org/10.6084/m9.figshare.35333323.v2) |
| NASA POWER en AWS, MERRA-2 | Lluvia, temperatura y humedad del suelo, desde 1981 | 30-11-2026 | Celda de unos 50 km: pobre en los Andes |
| NASA POWER en AWS, GEOS-IT | Lo mismo, casi al día | 28-12-2026 | La copia no trae ningún día de 2023, y empieza el 31-12-2021. Es otro modelo que MERRA-2: unir los dos sin calibrar deja un salto |
| NASA POWER en AWS, IMERG | Lluvia de satélite a 0,1°, desde 1998 | 14-09-2026 | Su índice dice 29-12-2026 y la copia no lo trae: **falta la lluvia de satélite de noviembre y diciembre** |
| MIDAGRI, [anuarios de producción agrícola](https://www.gob.pe/institucion/midagri/informes-publicaciones/2730325-compendio-anual-de-produccion-agricola) | 2016 a 2023: siembra, cosecha, producción y rendimiento por departamento; por mes desde 2017 | 2023 | En limón no salió cuadro de cosecha ni de rendimiento de 2020 a 2023, y en 2017 y 2018 no se encontró la hoja |
| MIDAGRI, [El Agro en Cifras](https://www.gob.pe/institucion/midagri/informes-publicaciones/7910469-boletin-estadistico-mensual-el-agro-en-cifras-2026) | Lo mismo para 2024, 2025 y 2026 | octubre de 2026 | 2024 y 2025 van marcados como preliminares |
| INEI, [IV Censo Agropecuario 2012](http://censos1.inei.gob.pe/Cenagro/redatam/) | Hectáreas de cada cultivo por distrito, con riego o en secano | 2012 | Tiene 14 años. Abajo, lo que no cuadra |

## Lo que no se usa

* **CHIRPS** (`data.chc.ucsb.edu`): su `robots.txt` no permite leerlo con un programa. Se leyeron unas listas y tres recortes de prueba antes de verlo.
* **La API de NASA POWER**: su `robots.txt` cierra `/api/`, aunque la propia NASA la ofrece para programas. Los mismos datos están en AWS sin esa duda.
* **Open-Meteo**: respondió que se pasó el límite del día.
* **Las capas de riesgo agroclimático del SENAMHI como mapa de lo cultivado**: su área no parece superficie sembrada. En papa, Puno, que es el primer productor, no sale entre los ocho primeros.

## Lo que falta, en orden

1. Que cuadre el censo. La papa suma 766 000 ha con los asociados, cerca del doble de lo que se esperaba. El archivo «Vraem» repite 49 distritos y no alcanza
   para explicarlo. Faltan además 18 de los 26 archivos de cereales, y rehacer frutales de Loreto y Tacna y hortalizas de Lima, que vinieron con error.
2. Lluvia de noviembre y diciembre de 2026 con más detalle que 50 km.
3. La serie diaria por zona de cultivo, comparada con estaciones. **No se comparó ninguna todavía.**
4. Rangos viables por cultivo y etapa, con su fuente. No se buscó ninguno.
5. Rendimiento por departamento en una sola tabla, y su respuesta al clima. No se empezó.
