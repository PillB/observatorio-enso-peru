# 2027-01-01 · Los indicadores del frente interno se guardan cifrados

**Pedido.** Cifrado poscuántico, guardado y en camino, para los indicadores internos: en la base, en el tablero y en la consola. Que dure, que no deje los datos sin acceso, y que
si falla diga con claridad qué pasó.

**Lo que se hizo.** AES-256-GCM en el servidor, antes de la base, con la llave fuera de ella. Cómo se usa y qué hacer si falla: [cifrado](../tablero/cifrado.md). Exigir una conexión
poscuántica va aparte, cuando la cuenta de ingresos diga a quién dejaría fuera.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se siguió cada lectura y escritura de un indicador. Dos fallas de antes valen aquí: un error que se leía como «sin datos», y una revisión que una versión anterior del sitio borraba | `tablero_cifrado.test.mjs` |
| R1 | Meta: un respaldo de la base no dice el valor, el nombre ni el comentario, y el tablero sí. Miran la revisión: seguridad, operación, datos y accesibilidad | `tablero_cifrado.test.mjs` |
| R2 | NIST IR 8547 (AES-256 queda en la categoría más alta), SP 800-38D (número de un solo uso y su límite), OWASP *Cryptographic Storage* y lo que Cloudflare dice de D1, *Time Travel* y conexiones poscuánticas | `test_tablero_descifra.py`: la huella y el cifrado, rehechos con otra biblioteca |
| R3 | Cinco rutas, abajo. Se midió en *workerd*: abrir 480 valores cuesta unos 7,5 ms de CPU, y el plan gratuito da 10. Por eso se abren hasta 30 valores por indicador y se recuerda lo abierto. Leer solo las 30 revisiones más nuevas perdía la semana anterior con cinco valores al día: se elige por hora, que no va cifrada | `tablero_directos.test.mjs` |
| R4 | Equipo rojo, en la otra tabla | `tablero_cifrado.test.mjs` |
| R5 | El cifrado, la migración, el cuadro de la consola y la herramienta que lee un respaldo sin el sitio | `tablero_cifrado.test.mjs`, `test_tablero_directos.py`, `test_tablero_descifra.py` |
| R6 | Dieciséis cambios a propósito en el código. Catorce los detenían las pruebas; para los otros dos (la revisión sin atar, y guardar a la vista con todo dañado) se agregó un caso. Además se corrió el camino entero sobre la D1 local de Cloudflare: cifrar, guardar, leer y rechazar | `tablero_cifrado.test.mjs` |
| R7 | Se simuló: el secreto borrado, cambiado o cortado, un valor dañado, una migración a medias, una versión anterior del sitio escribiendo, un cambio de llave, un navegador con un intercambio que no se conoce | `tablero_cifrado.test.mjs`, `test_tablero_directos.py` |
| R8 | Informe en la PR. Sin revisar por otra persona, ni probado en la base publicada | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no, o por qué sí |
|---|---|
| Dejarlo como está: Cloudflare ya cifra D1 con AES-256 | Quien entra a la base o exporta un respaldo lo lee todo |
| Cifrar en el navegador, sin que el servidor lea | La más fuerte frente a Cloudflare. Cada persona tendría que llevar la llave, y una olvidada deja los datos sin acceso; la pantalla de la sala no podría abrir sola |
| ML-KEM para lo guardado | Protege un acuerdo de llaves entre dos partes, y aquí escribe y lee el mismo servidor: agrega una llave que se puede perder y no protege más |
| Una llave por valor, envuelta por otra | Sirve con millones de filas. Con unos cientos, cambiar de llave es volver a cifrarlas, y son menos piezas que perder |
| **Una llave en el servidor, y un llavero para cambiarla** | La pérdida de la llave es el único riesgo nuevo: la copia se comprueba antes de cifrar lo que ya estaba |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. El secreto se borra y el sitio vuelve a guardar sin cifrar | Fixed: con algo cifrado y sin su llave no guarda, y la base rechaza lo que no venga cifrado, `tablero_cifrado.test.mjs` |
| 2. Se cifra con una llave de la que nadie tiene copia | Fixed para lo que ya estaba: se pide la copia y se compara su huella, `test_tablero_directos.py`. Lo nuevo sí se cifra desde que se pone el secreto: trade-off T1522 |
| 3. Alguien copia un valor bueno a otra fila, o cambia una letra | Fixed: no abre y se dice cuál es, `tablero_cifrado.test.mjs` |
| 4. Un valor dañado deja sin leer a todos | Fixed: los demás siguen, `tablero_cifrado.test.mjs` |
| 5. La migración se corta a la mitad | Fixed: cada tanda pasa entera o no pasa, y el candado del historial queda puesto, `tablero_cifrado.test.mjs` |
| 6. La falla se lee como «todavía no hay datos» | Fixed: el tablero, la consola y la vigilancia la nombran, `test_tablero_directos.py`, `tablero_cifrado.test.mjs` |
| 7. La llave sale en un pedido, en el navegador guardada o en un registro | Fixed: se mira cada pedido y lo que guarda el navegador, `test_tablero_directos.py` |
| 8. El sitio deja de existir | Fixed: se leen con un respaldo y la llave, `test_tablero_descifra.py` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1520 | 2027-01-01 | El servidor tiene la llave | Quien administra Cloudflare o publica código puede leer los indicadores | Cifrar en el navegador pediría la llave a cada persona y a cada pantalla | Si Cloudflare deja de ser de confianza |
| T1521 | 2027-01-01 | La llave va en un secreto de Cloudflare, no en un equipo dedicado | No hay registro de quién la usó | Un servicio de llaves agrega costo y otra forma de quedarse sin acceso | Si lo pide Seguridad de la Información |
| T1522 | 2027-01-01 | Si se pierden el secreto y su copia, los valores no se recuperan | Hay que escribirlos otra vez | Es lo que hace útil al cifrado. Una puerta de atrás serviría también a otros | Si solo una persona tiene la copia |
| T1523 | 2027-01-01 | El identificador, la hora, la cuenta y la revisión quedan a la vista | Se sabe qué indicador cambió, cuándo y quién, no cuánto | La base los usa para ordenar y para evitar choques | Si un nombre de indicador dice demasiado |
| T1524 | 2027-01-01 | Lo de antes sigue sin cifrar en *Time Travel*, 7 días (30 con el plan de pago) | Durante ese tiempo alguien con la cuenta puede volver a esa copia | Cloudflare no deja borrarla | Pasado el plazo |
| T1525 | 2027-01-01 | No se nota una fila borrada, ni una anterior repuesta entera | Quien escribe en la base puede esconder el último valor | Notarlo pide una cadena de firmas, que se rompe al restaurar un respaldo | Si se sospecha de alguien con acceso a la base |
| T1526 | 2027-01-01 | Cifrar lo guardado quita un momento el candado de `registros` | Es la única escritura que cambia una fila del historial | Agregar copias dejaría la versión a la vista. Va en una transacción | Si aparece otra necesidad de quitarlo |
| T1527 | 2027-01-01 | Se abren hasta 30 valores de cada indicador, no las 60 revisiones más nuevas (cambia T1485 y T1487): los 8 más nuevos, el de una semana antes y el último de cada día. Se eligen entre las 120 revisiones más nuevas | De un día de antes se ve un solo valor en la ventana, y ninguno si el último de ese día se quitó. Con más de 8 al día durante dos semanas, la comparación con la semana anterior pasa a ser con otro valor | Abrir más se acerca al límite de CPU, y elegir entre más gasta las filas que D1 deja leer al día. El historial de la consola sigue entero | Con el plan de pago, o si alguien escribe más de 8 al día |
| T1528 | 2027-01-01 | Un indicador con su valor vigente dañado no se puede escribir hasta reponerlo | Ese indicador espera; los demás no | Escribir encima taparía que alguien lo cambió | Si pasa por una falla y no por una persona |
| T1529 | 2027-01-01 | Con la base cifrada no se puede volver a una versión del sitio sin cifrado | Volver atrás llega solo hasta esta versión | Si no, guardaría a la vista | Nunca |
| T1530 | 2027-01-01 | La cuenta de conexiones por día no se borra | Queda una fila por día y tipo, sin nombres | Son pocas filas | Cuando se exija la conexión poscuántica |
| T1531 | 2027-01-01 | Todavía se aceptan conexiones sin intercambio poscuántico | Lo que alguien grabe hoy de una de ellas podría leerse con una computadora cuántica | Exigirlo sin saber quién queda fuera dejaría a alguien sin el tablero | Con dos semanas de cuentas |
