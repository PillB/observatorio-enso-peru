# Lecturas de la copia del INDECI (GEOSINPAD) de los avisos del SENAMHI, 23 a 29 de diciembre de 2026

Lo que respondió `geosinpad.indeci.gob.pe` al recolector del Perú en sus 13 corridas de esos días (rama `data-peru`), byte a byte y sin
repetir respuestas iguales (el nombre lleva el comienzo de su SHA-256). `lecturas.json`: hora de cada lectura (UTC), capa y archivo. La del
30 a las 02:00 UTC es un error 400 del servidor.

`senamhi-quebradas-2026-12-28T2127Z.json.gz`: lo que dio el GeoServer del SENAMHI (IDESEP) dos minutos después de la lectura de las 21:25
UTC del 28 (rama `data-archive`, `news-senamhi-quebradas/2026-12-28-b4fc38055433.json`), sin sus filas repetidas: 1175 de 11964.

Son datos públicos del SENAMHI y del INDECI. Los usa `tests/test_respaldos.py`.
