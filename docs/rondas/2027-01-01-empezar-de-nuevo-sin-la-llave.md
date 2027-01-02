# 2027-01-01 · Empezar de nuevo si se pierden todas las llaves

**Pedido.** Si se pierden todas las llaves y el acceso, ¿hay una forma confiable de empezar de cero con los registros propios?

**Lo que se halló.** No la había. Con la llave perdida, el sitio no deja guardar ningún indicador, tampoco con una nueva: así evita guardar a la vista o con una llave sin copia. Cifrar y
cambiar de llave también se niegan. La documentación decía «hay que escribirlos otra vez», y la consola no dejaba.

**Causa.** Se probó perder la llave y reponerla, no perderla del todo.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se repitió la pérdida con una llave nueva puesta: 503 en cada guardado. Mismo tipo de falla: una salida escrita en la documentación y nunca ejecutada | `tablero_cifrado.test.mjs` |
| R1 | Meta: con la base de antes, una llave nueva y un Excel, el tablero vuelve a mostrar los valores con sus fechas y su comparación con la semana anterior | `test_perdidas_todas_las_llaves_se_empieza_de_nuevo_pegando_los_registros` |
| R2 | [NIST SP 800-57, parte 1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf) B.3.4: la llave de lo guardado debe tener respaldo mientras haya algo cifrado con ella. Por eso esto es la última salida y no reemplaza a las dos copias. [Cloudflare](https://developers.cloudflare.com/fundamentals/user-profiles/account-recovery/index.md): sin el segundo paso ni sus códigos, recuperar la cuenta tarda de tres a cinco días, y por facturación pide un pago hecho | Sin prueba: son fuentes |
| R3 | Cuatro rutas, abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, en la otra tabla | `tablero_cifrado.test.mjs` |
| R5 | *Empezar de nuevo* en la consola, una séptima columna al pegar, la herramienta lee lo apartado y el paso a paso | `tablero_cifrado.test.mjs`, `tablero_directos.test.mjs`, `test_tablero_descifra.py` |
| R6 | Siete cambios hechos a propósito en el código. Seis los detenían las pruebas; para el otro (cuál queda como vigente) se amplió un caso. El camino entero, también en la D1 local de Cloudflare | `tablero_cifrado.test.mjs` |
| R7 | Se simuló: la llave aparece después, se pierden dos de tres en medio de un cambio, la base falla a la mitad, la página quedó vieja | `tablero_cifrado.test.mjs`, `test_si_la_llave_aparece_tambien_lee_lo_apartado` |
| R8 | Informe en la PR. Sin probar en la base publicada, ni la recuperación de una cuenta de Cloudflare | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no, o por qué sí |
|---|---|
| Borrar los indicadores a mano en la base | Hay que quitar dos candados con SQL, sin revisión y en el peor momento. Si la llave aparece, ya no hay qué leer |
| Una base nueva | Pierde también los reportes, las cuentas y el registro de uso |
| Una lista de llaves perdidas, y que cada consulta las salte | Cada lectura y cada escritura de hoy y de mañana tendría que acordarse. La que se olvide vuelve a bloquear |
| **Pasar lo ilegible a otra tabla, en una transacción** | Lo demás no cambia: las tablas quedan como si nunca hubiera estado. No se borra nada |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. Alguien lo aprieta cuando la llave solo está mal puesta | Fixed: solo `admin`, con la copia de la llave nueva y escribiendo EMPEZAR. Si la llave aparece, se lee de un respaldo, `tablero_cifrado.test.mjs` |
| 2. Se aparta algo que sí se podía leer | Fixed: solo lo de llaves que no están o lo roto; lo demás vuelve a ser lo vigente, `tablero_cifrado.test.mjs` |
| 3. La página quedó abierta desde antes y faltan otras llaves | Fixed: no cambia nada y pide recargar, `tablero_cifrado.test.mjs` |
| 4. Falla a la mitad | Fixed: no cambia nada y el candado del historial sigue puesto, `tablero_cifrado.test.mjs` |
| 5. Al pegar, un indicador que mejora al subir queda en rojo | Fixed: la séptima columna lo dice, `tablero_directos.test.mjs` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1540 | 2027-01-01 | Empezar de nuevo saca filas de `registros`, que no admite borrados | Una segunda excepción a ese candado | Sin ella, una llave perdida cierra los indicadores para siempre. Las filas quedan en otra tabla | Si aparece otra necesidad de quitarlo |
| T1541 | 2027-01-01 | Si la llave aparece, lo apartado no vuelve solo | Hay que leerlo de un respaldo y pegarlo | Volver a mezclarlo con lo que se escribió después daría dos historias del mismo indicador | Si llega a pasar |
| T1542 | 2027-01-01 | Lo que no esté en los registros propios se pierde | El historial de quién corrigió qué no se reconstruye | Nadie tiene otra copia de eso | Si se guarda una descarga cada tanto |
| T1543 | 2027-01-01 | Un valor con una letra cambiada, cuya llave sí está, no se aparta (sigue T1528) | Hace falta un respaldo para ese indicador | Hallarlo obliga a abrir todo el historial, y el plan gratuito da 10 ms | Con el plan de pago |
