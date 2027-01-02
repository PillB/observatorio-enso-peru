# 2027-01-02 · Un cifrado propio entre el navegador y el sitio

**Pedido.** Que un proxy de la empresa, de los que abren HTTPS y guardan lo que pasa, no lea las cifras del frente interno. Que resista a las computadoras cuánticas, que dure y que no deje a nadie afuera.

**Lo que se halló.** Lo guardado ya estaba cifrado, pero el viaje solo llevaba HTTPS. Grabando la red se leían la contraseña, la cifra, el nombre y el comentario.

**Causa.** HTTPS protege hasta quien termina la conexión, y un proxy que la abre es quien la termina.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se grabó un día de trabajo sin el canal: aparece todo. Misma clase de falla: dar por cerrado el viaje porque la base estaba cifrada | `test_sin_la_llave_del_sitio_la_misma_grabacion_si_las_ve` |
| R1 | Meta: en la misma grabación no aparece ninguna cifra, comentario, nombre ni contraseña, y se trabaja igual | `test_la_red_no_ve_ni_cifras_ni_contrasenas` |
| R2 | [NIST SP 800-227](https://csrc.nist.gov/pubs/sp/800/227/final): cómo juntar ML-KEM con otro acuerdo. [Soporte en navegadores](https://caniuse.com/mdn-api_subtlecrypto_encapsulatebits): Safari no lo trae. [Cloudflare](https://blog.cloudflare.com/workers-ml-kem-ml-dsa-support/): todavía experimental | Sin prueba: son fuentes |
| R3 | Cinco rutas, abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, en la otra tabla | `tablero_canal.test.mjs` |
| R5 | El canal, su salida de emergencia y los mensajes de quien tiene que ingresar otra vez | `tablero_canal.test.mjs`, `test_tablero_canal.py` |
| R6 | Quince cambios a propósito. Diez los detenían las pruebas; por tres se agregaron casos, uno lo detiene la prueba del navegador y otro solo cambia el mensaje | `tablero_canal.test.mjs` |
| R7 | La API empaquetada, en el motor de Cloudflare con su base local: saludar, ingresar, guardar y leer. ML-KEM, contra los vectores de NIST | `tablero_canal.test.mjs` |
| R8 | Informe en la PR. Sin probar con un proxy de empresa de verdad, en Safari ni en Firefox, ni el tope de CPU ya publicado | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no, o por qué sí |
|---|---|
| Exigir HTTPS poscuántico | Deja afuera a navegadores viejos y a quien pasa por un proxy, y el proxy igual lo lee |
| Cifrar solo la cifra con una llave que escribe cada persona | Un proxy no la vería nunca, pero si se olvida no hay cómo ayudar, y el servidor ya no podría comparar con la semana anterior |
| El ML-KEM del navegador | No está en Safari ni en los Chrome de hace unos meses |
| Guardar la llave de cada sesión en la base | Una tabla más, una lectura más por pedido, y llaves en los respaldos |
| **ML-KEM y ECDH en la página, y la llave cifrada dentro de cada pedido** | Cualquier navegador de estos años, sin tocar la base ni pedir otro secreto |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. El proxy hace fallar el saludo para que la contraseña salga sin cifrar | Fixed: no se manda, y se dice, `tablero_canal.test.mjs` |
| 2. Alguien copia la cookie y pide las cifras | Fixed: sin la llave del navegador responde 401, `tablero_canal.test.mjs` |
| 3. Se adivina la cifra por el tamaño o por la etiqueta de la respuesta | Fixed: se rellena de a 1024 bytes y la etiqueta lleva la llave, `tablero_canal.test.mjs` |
| 4. Una página abierta desde antes ingresa, y la sesión no le sirve | Fixed: se le dice que recargue, y no se abre, `tablero_canal.test.mjs` |
| 5. El ingreso vuelve a aparecer sin decir por qué | Fixed: lo dice, una sola vez, `test_una_sesion_de_antes_pide_ingresar_una_vez_y_sigue` |
| 6. El navegador no deja guardar la llave | Fixed: sirve hasta recargar, `test_si_el_navegador_no_deja_guardar_se_trabaja_igual_hasta_recargar` |
| 7. La red de la empresa no deja pasar algo cifrado que no entiende | Fixed: `TABLERO_CANAL` en `no` lo apaga sin perder nada, `tablero_canal.test.mjs` |
| 8. La llave del sitio está mal escrita y nadie puede ingresar a verlo | Fixed: se ingresa solo con HTTPS, y la consola lo dice, `tablero_canal.test.mjs` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1550 | 2027-01-02 | Un proxy que cambia la página puede leer todo | El canal solo detiene a quien mira y guarda | La página llega por el mismo camino. Evitarlo pide una aplicación instalada | Si se sabe de un proxy que modifica páginas |
| T1551 | 2027-01-02 | El servidor no guarda la llave: vuelve cifrada en cada pedido | Con lo grabado y `TABLERO_CIFRADO` filtrada, se abre lo anterior | Guardarla sumaría una lectura por pedido y llaves en los respaldos | Con el plan de pago |
| T1552 | 2027-01-02 | ML-KEM de una biblioteca sin auditoría independiente | Una falla suya debilitaría esa mitad | Va junto a ECDH del navegador, y coincide con los vectores de NIST | Cuando Safari y Workers lo traigan |
| T1553 | 2027-01-02 | Quien ve cifras ingresa otra vez al publicarse, también los televisores | Un ingreso por navegador; lo escrito sin guardar en una consola abierta se pierde al recargar | Aceptar sesiones sin canal dejaría un camino a la vista | No hace falta |
| T1554 | 2027-01-02 | Siguen a la vista las rutas, las horas y el identificador de un indicador en su historial | Se sabe qué se miró, no cuánto dice | Cambiar las direcciones tocaría toda la API | Si un identificador llega a decir algo reservado |
| T1555 | 2027-01-02 | Si la cookie sigue y se borran los datos del sitio, se ingresa otra vez | Un ingreso más | La llave no debe salir de ese navegador | No hace falta |
