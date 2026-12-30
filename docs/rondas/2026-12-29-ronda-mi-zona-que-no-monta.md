# 2026-12-29 · «Mi zona» no llegó a montarse desde Noticias: causa sin hallar

`test_ningun_enlace_abre_un_archivo_de_datos_sin_decirlo` falló dos veces en el CI (PR 473 y 477, que no tocan el sitio):
al pasar de `#/noticias?vista=cuencas` a `#/zona?area=20`, `#zn-hoy` no apareció en 20 s y el servidor no registró ningún
pedido de Mi zona.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El registro del CI no dice en qué dirección quedó la página, qué pintó ni si hubo un error: una falla dentro de la espera se llevaba los errores | Registro de la corrida 52667507059 |
| R1 | Meta: hallar la causa; si no, que la próxima falla la diga. Roles: QRE | Las de abajo |
| R2 | El paso del CI, 240 veces con la CPU frenada de 1 a 8 veces y pausas distintas, la mitad con la letra del CI: ninguna falló | Guion temporal, no se sube |
| R3 | Rutas: alargar el plazo (esconde la falla); reintentar (igual); decir qué había al fallar. La tercera | La de R6 |
| R4 | Sospechosos, leídos y sin camino que lo explique: `replaceState` sin dirección en `lib/ruta.js` (conserva la que hay) y `keepChoiceInLink` en `sitio.js` (solo corre al elegir una versión) | Lectura, no una prueba |
| R5 | `test_mapa_y_noticias.py` (`abre`) | La de R6 |
| R6 | Forzando la falla (un selector que no existe) salen la dirección, el título pintado y los errores | A mano |
| R7 | La dirección y los errores se imprimen antes de leer la página: quedan aunque la página esté colgada (en ese caso la lectura del título puede no contestar) | Sin prueba |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

Cómo leer la próxima falla:

- Dirección de Noticias: algo la reescribió.
- Dirección de Mi zona, título de Noticias y un error: falló el cambio de vista.
- Dirección de Mi zona, título de Noticias y ningún error: el cambio de dirección no se atendió o la página quedó ocupada.
- Título de Mi zona: la tarjeta de hoy no necesita datos, así que hay que mirar una falla al montar o un lugar sin reconocer.

## Decision red team

1. Esto se toma como arreglo y la falla sigue. Fixed: el título y el PR dicen que la causa no se halló.
2. El diagnóstico cambia el resultado de la prueba. Fixed: solo corre cuando ya falló, y vuelve a lanzar la falla.
3. El diagnóstico tapa la falla original. Fixed: sus propios errores se atrapan.
4. Imprime datos privados en un registro público. Fixed: los datos de la prueba son sintéticos.
5. La falla la sufre una persona y esperar otra la deja. Accept: no hay reproducción; queda anotada para la siguiente ronda.
