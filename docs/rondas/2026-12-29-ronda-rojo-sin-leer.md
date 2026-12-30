# 2026-12-29 · Con rojo hoy, «Mi zona» y el Asistente ya no dicen que puede haber algo más alto

Ronda de las 19:19 (copia local con los datos publicados el 29 de diciembre), leída como la leería un equipo de respuesta.
Para Piura decía «Nivel más alto hoy: Nivel 4» y, a continuación, que un aviso con el nivel sin leer «puede ser más alto».
El rojo es el nivel máximo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La frase sale en la línea de «Mi zona», en la que se anuncia al elegir un lugar y en la respuesta del Asistente | Captura local |
| R1 | Meta: no insinuar un nivel que no existe, sin dejar de decir que hay un aviso sin leer. Roles: UXA y QRE | Las de abajo |
| R2 | Con rojo hoy, la frase termina en «no se pudo leer»; sin rojo hoy, sigue diciendo que puede ser más alto | `zona.test.mjs` |
| R3 | Rutas: callar el aviso sin leer (se pierde un dato); quitar «puede ser más alto» siempre (falso con naranja); quitarlo solo con rojo hoy. La tercera | La misma |
| R4 | Con un rojo que recién empieza mañana, lo de hoy sí puede ser más alto: la condición mira solo el nivel de hoy | La misma, caso «sin leer» |
| R5 | `zona.js` | La misma |
| R6 | Sin el cambio, la prueba falla | La misma |
| R7 | Sin avisos sin leer, la frase no sale | Las pruebas que ya había |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Decision red team

1. La persona cree que el aviso sin leer ya no importa. Fixed: la frase sigue diciendo que hay un nivel que no se pudo leer.
2. «Umbral rojo» de ríos no es el mismo rojo. Fixed: la página ya explica que «Nivel 4» y «Umbral rojo» son el nivel rojo.
3. Rojo de otra parte del departamento, no de aquí. Fixed: se mira el nivel que el aviso tiene en el lugar.
4. El borde de color cambia. Fixed: ya trataba el rojo como el máximo y no se tocó.
5. Otra página repite la frase. Fixed: se buscó en `public/` y `python/enso/`; no la repite.
