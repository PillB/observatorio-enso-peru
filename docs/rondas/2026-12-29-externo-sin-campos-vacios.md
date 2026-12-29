# El documento externo sin sus campos vacíos (29 de diciembre de 2026)

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con la historia desde noviembre, el documento de cada hora pesa 1412 kB a las 3:15 p. m. Desde 1450 kB el robot quita distritos para que la ingesta lo acepte | Sin prueba: registro de la corrida |
| R1 | Que nadie pierda distritos por el peso, y que lo que falta no se lea como calma | `un campo que no vino es «no se sabe»…` |
| R2 | En el documento de la 1:12 p. m., la séptima parte son campos escritos como `null`. Sin ellos pasa de 1323 a 1130 kB | `las dos formas de un documento dan la misma pantalla…` |
| R3 | 1: subir el tope (la base de datos tiene el suyo). 2: guardar menos historia (es lo que se pidió). Elegida 3: no escribir los vacíos, con otra versión del contrato | Las tres de `tablero-sin-vacios.test.mjs` |
| R4 | Abajo | Las que se nombran |
| R5 | La pantalla, el servidor, el validador y la parte pública aceptan `tablero-externo/2`. El robot todavía escribe `/1` | `el externo entra en su forma corta; los demás no tienen otra` |
| R6 | De cuatro cambios puestos a propósito, las pruebas notaron los cuatro | Las de arriba |
| R7 | T527 y T528 | Ver abajo |
| R8 | Falta que el robot escriba `/2`. Va en otro PR, cuando este ya esté publicado | Ninguna |

## Compensaciones

- **T527.** Va en dos pasos. Si el robot escribiera `/2` antes de publicar esto, la pantalla y el servidor lo rechazarían.
- **T528.** Una pantalla abierta desde antes no conoce `/2`: se queda con su último documento, lo avisa y hay que recargarla una vez. Con el mismo número de versión habría leído mal los campos que faltan.

## Decision red team

1. Un campo que falta por error se lee como vacío. Fixed: solo pueden faltar cinco, y `valor`, `estado` y `datosHasta` se exigen siempre. Un dato que falta sin su `motivo` se rechaza igual.
2. Un cero se confunde con un vacío. Fixed: solo se quita `null` (`un campo que no vino es «no se sabe»…`).
3. Un nivel mal escrito pasa por ausente. Fixed: se rechaza en las dos formas (`el servidor acepta un nivel que no vino solo en la forma corta…`).
4. La parte pública cambia de forma sin avisar. Does not apply: sigue escribiendo todos sus campos.
