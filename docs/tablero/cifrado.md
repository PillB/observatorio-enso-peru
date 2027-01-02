# Los indicadores del frente interno, cifrados

Cada valor se cifra en el servidor antes de llegar a la base. Quien abra la base o un respaldo no lee la cifra, el nombre del indicador, la unidad ni el
comentario. Quien ve el frente interno lo sigue viendo igual.

## Qué protege y qué no

| | |
|---|---|
| La base, su copia de 7 días (*Time Travel*) y un respaldo exportado | Cifrados con AES-256-GCM. La llave está en otro lugar |
| El camino entre el servidor y la base | El valor ya sale cifrado |
| Un valor cambiado en la base, o copiado a otra fila | No se lee. Se dice cuál es |
| Una fila borrada, o una anterior repuesta entera en su lugar | **No se nota** |
| Qué indicador cambió, cuándo y quién lo escribió | **Queda a la vista**: el identificador, la hora y la cuenta no van cifrados |
| Quien administra Cloudflare o puede publicar el sitio | **Puede leerlos**: su código usa la llave. Por eso esas cuentas necesitan el segundo paso al entrar |
| El viaje entre el navegador y el sitio | HTTPS, y adentro un cifrado propio: un proxy de la empresa que abre la conexión no lee cifras ni contraseñas |
| Un proxy que además **cambia** lo que pasa | **Podría leerlos**: puede entregar otra página en lugar de esta |
| La pantalla, un CSV descargado y la captura de un reporte de problema | **A la vista** |

AES-256 ya resiste lo que se sabe de las computadoras cuánticas: NIST lo pone en su categoría más alta y no pide reemplazarlo
([IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf)). Lo que sí cambia es el acuerdo de llaves de la conexión. Cloudflare lo resuelve con los
[navegadores recientes](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/), y el cifrado del viaje, con todos.

## Ponerlo en marcha

Lo hace quien administra, en la consola: *Indicadores del frente interno → Cifrado*.

1. **Crear la llave.** Se crea en el navegador y se muestra una sola vez.
2. **Guardarla** en el gestor de contraseñas de la empresa, donde la encuentre otra persona. Ahí mismo, los códigos de respaldo del segundo paso de Cloudflare: sin ellos, recuperar la cuenta
   tarda días. Los registros propios, con la fecha de cada valor, se guardan aparte: son la última salida.
3. **Ponerla en Cloudflare:** *Workers & Pages → enso-peru → Settings → Variables and Secrets → Production*, un secreto `TABLERO_CIFRADO`.
   No en *Preview*. Vale desde la publicación siguiente, y desde entonces lo nuevo se guarda cifrado.
4. **Comprobar la copia y cifrar lo que ya estaba.** Se pega la copia guardada; el navegador compara su huella y no la envía. Si es la correcta, cifra lo anterior.
   Al terminar, la base rechaza cualquier indicador sin cifrar.

Los valores sin cifrar siguen 7 días en *Time Travel* (30 con el plan de pago), y en los respaldos que alguien haya exportado: hay que borrarlos.

## El viaje entre el navegador y el sitio

Funciona solo desde que hay llave en `TABLERO_CIFRADO`. En la consola, *Cifrado* dice si esta sesión va así.

- Al ingresar, el navegador y el servidor acuerdan una llave con ML-KEM-768 ([FIPS 203](https://csrc.nist.gov/pubs/fips/203/final)) y ECDH P-256 a la vez: hay que romper los dos.
- La contraseña, lo que se guarda, las listas, el historial, el CSV y las cifras del tablero van cifrados con ella. Los documentos públicos, no.
- La llave queda en ese navegador y no se puede copiar. Una cookie robada, sin ella, no muestra cifras.
- **Sigue a la vista** qué rutas se piden, a qué hora, el tamaño de a 1024 bytes y el identificador de un indicador al ver su historial.
- Lo grabado se podría abrir si después se filtra `TABLERO_CIFRADO`. Al cambiar esa llave, todos ingresan otra vez.
- La consola de lugares (`/admin/`) no lo usa: tiene otro ingreso y no muestra estas cifras.

**Si la red de alguien no lo deja pasar**, se apaga con la variable `TABLERO_CANAL` en `no`, en el mismo lugar de Cloudflare, y publicando otra vez. Todos ingresan de nuevo y el viaje queda solo
con HTTPS. Lo guardado sigue cifrado.

## Si algo falla

Sin la llave que toca no se muestra ni se guarda ningún número. El resto del Tablero sigue.

| Qué se ve | Qué pasó | Qué hacer |
|---|---|---|
| «Falta la llave …» | El secreto se borró o se cambió por otro | Poner otra vez la copia en `TABLERO_CIFRADO` y publicar. Si ya hay una llave nueva, dejar las dos separadas por un espacio |
| «La llave … está mal escrita» | Se pegó cortada o con algo de más | Lo mismo |
| «Un valor guardado está dañado…» | Alguien cambió esa fila en la base | Reponerla desde *Time Travel* o un respaldo. Los otros indicadores siguen. Si la consola ofrece *Empezar de nuevo*, también se puede apartar |
| La incidencia «El Tablero no puede leer los indicadores» | La abre la vigilancia, hasta 6 horas después | La consola, en *Cifrado*, dice cuál de las anteriores es |
| «Vuelva a entrar: las cifras internas ahora viajan con un cifrado propio» | La sesión es de antes, o se borraron los datos del sitio en ese navegador | Ingresar. Si dice que recargue la página, recargarla antes |
| «No se pudo preparar la conexión cifrada» | Un navegador muy viejo, o una red que cambia lo que pasa | Otro navegador u otra red. Si es toda la empresa, apagarlo como dice arriba |
| El sitio no está | | Leerlos sin él, abajo |
| Se perdieron todas las copias de la llave | | **No hay forma de recuperar los valores.** Se empieza de nuevo con los registros propios, abajo |

### Leerlos sin el sitio

```
npx wrangler d1 export enso-tablero --remote --output tablero.sql
cd python && pip install -r requirements-dev.txt
python -m tools.tablero_descifra ../tablero.sql --salida ../indicadores.csv
```

Pide la llave. No usa nada del código del sitio, y una prueba comprueba que lee lo que el sitio cifra. El CSV no va cifrado: hay que borrarlo.

### Empezar de nuevo, si se perdió todo

Sirve con cualquier parte perdida: la llave, las contraseñas o la cuenta de Cloudflare. Hace falta tener los registros propios fuera del sitio, **con la fecha de cada valor**.

1. **Entrar.** Sin las contraseñas de la consola, quien entra a Cloudflare hace otras: `cd python && python -m tools.tablero_cuentas --out <carpeta fuera del repositorio> --cuenta admin1=admin --cuenta jefatura=lectura`,
   y pega `TABLERO_USERS.json` en el secreto `TABLERO_USERS`. Reemplaza a todas las cuentas de ese secreto; las creadas en la consola siguen. Sin la cuenta de Cloudflare, primero
   [se recupera con ellos](https://developers.cloudflare.com/fundamentals/user-profiles/account-recovery/) o se publica el repositorio en una cuenta nueva ([despliegue](../despliegue-cloudflare.md)), con la
   base vacía: se pasa al paso 2 y se salta el 4.
2. **Crear otra llave**, en *Cifrado*. Si la anterior se perdió, el botón está dentro de *La llave se perdió del todo: empezar de nuevo*.
3. **Ponerla en `TABLERO_CIFRADO`**, en lugar de la perdida, y esperar a que se publique.
4. ***Empezar de nuevo.*** Pide la copia de la llave nueva y escribir EMPEZAR. Lo que no se puede leer pasa a la tabla `indicadores_apartados`, y desde ahí se guarda otra vez. Lo que sí se lee se queda.
5. **Pegar los registros** en *Pegar varios a la vez*, desde Excel: tema, indicador, valor, unidad, fecha y hora, comentario, y si subir empeora o mejora. Hasta 5000 por hora.

Si la llave perdida aparece después, `tools.tablero_descifra` lee también lo apartado, desde un respaldo.

### Cambiar la llave

Cuando alguien que la conocía se va, o si pudo verla otra persona. Crear otra con `python -c "import secrets; print('tablero1_' + secrets.token_urlsafe(32))"`, guardarla, y poner en el
secreto **la nueva, un espacio y la anterior**. Después de publicar, *Comprobar la copia y cifrar* pasa lo guardado a la nueva. Entonces se quita la anterior del secreto, pero se conserva
en el gestor mientras haya respaldos de antes. Las publicaciones anteriores del sitio recuerdan el secreto de su día: se borran en *Deployments*.

### Volver a una versión del sitio sin cifrado

Esa versión no sabe leer lo cifrado, y la base no le deja guardar indicadores. Volver solo a una versión que tenga `functions/_lib/tablero-cifrado.js`.

## Cómo está hecho

- `public/assets/js/tablero/canal-base.js` tiene lo que comparten los dos lados del viaje; `canal.js`, el navegador; `functions/_lib/tablero-canal.js`, el servidor, que no guarda nada.
  ML-KEM es de [noble](https://github.com/paulmillr/noble-post-quantum), copiado en `public/assets/js/terceros/` y comparado con los vectores de NIST.
- `functions/_lib/tablero-cifrado.js` cifra y abre; `tablero-cifrado-admin.js` cifra lo que ya estaba; `public/admin/tablero-llave.js` crea la llave y calcula su huella.
- `cuerpo` queda como `{"cif":1,"k":huella,"n":número de un solo uso,"c":cifrado}`. Sigue siendo JSON porque otras consultas leen dentro de esa columna.
- La parte, el tipo, el identificador, la revisión, la hora y la cuenta van atados al valor (datos autenticados de GCM).
- Se rellena de a 256 bytes: el largo no dice la cifra. Un comentario largo sí se nota.
- El número de un solo uso es al azar, de 96 bits. El límite es 2^32 valores por llave ([SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final), 8.3).
- `registros` no admite cambios. Las dos excepciones son cifrar lo guardado y apartar lo que ya no se puede leer: en una transacción se quita el disparador, se cambian las filas y se repone.
