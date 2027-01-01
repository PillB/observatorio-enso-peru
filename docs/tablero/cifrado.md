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
| La pantalla, y un CSV descargado | **A la vista** |

AES-256 ya resiste lo que se sabe de las computadoras cuánticas: NIST lo pone en su categoría más alta y no pide reemplazarlo
([IR 8547](https://nvlpubs.nist.gov/nistpubs/ir/2026/NIST.IR.8547.pdf)). Lo que sí cambia es el acuerdo de llaves de la conexión, y de eso se encarga Cloudflare con los
[navegadores recientes](https://developers.cloudflare.com/ssl/post-quantum-cryptography/pqc-support/). La consola cuenta cuántos ingresos llegan así.

## Ponerlo en marcha

Lo hace quien administra, en la consola: *Indicadores del frente interno → Cifrado*.

1. **Crear la llave.** Se crea en el navegador y se muestra una sola vez.
2. **Guardarla** en el gestor de contraseñas de la empresa, donde la encuentre otra persona.
3. **Ponerla en Cloudflare:** *Workers & Pages → enso-peru → Settings → Variables and Secrets → Production*, un secreto `TABLERO_CIFRADO`.
   No en *Preview*. Vale desde la publicación siguiente, y desde entonces lo nuevo se guarda cifrado.
4. **Comprobar la copia y cifrar lo que ya estaba.** Se pega la copia guardada; el navegador compara su huella y no la envía. Si es la correcta, cifra lo anterior.
   Al terminar, la base rechaza cualquier indicador sin cifrar.

Los valores sin cifrar siguen 7 días en *Time Travel* (30 con el plan de pago), y en los respaldos que alguien haya exportado: hay que borrarlos.

## Si algo falla

Sin la llave que toca no se muestra ni se guarda ningún número. El resto del Tablero sigue.

| Qué se ve | Qué pasó | Qué hacer |
|---|---|---|
| «Falta la llave …» | El secreto se borró o se cambió por otro | Poner otra vez la copia en `TABLERO_CIFRADO` y publicar. Si ya hay una llave nueva, dejar las dos separadas por un espacio |
| «La llave … está mal escrita» | Se pegó cortada o con algo de más | Lo mismo |
| «Un valor guardado está dañado…» | Alguien cambió esa fila en la base | Reponerla desde *Time Travel* o un respaldo. Los otros indicadores siguen |
| La incidencia «El Tablero no puede leer los indicadores» | La abre la vigilancia, hasta 6 horas después | La consola, en *Cifrado*, dice cuál de las anteriores es |
| El sitio no está | | Leerlos sin él, abajo |
| Se perdieron las dos copias de la llave | | **No hay forma de recuperar los valores.** Hay que escribirlos otra vez |

### Leerlos sin el sitio

```
npx wrangler d1 export enso-tablero --remote --output tablero.sql
cd python && pip install -r requirements-dev.txt
python -m tools.tablero_descifra ../tablero.sql --salida ../indicadores.csv
```

Pide la llave. No usa nada del código del sitio, y una prueba comprueba que lee lo que el sitio cifra. El CSV no va cifrado: hay que borrarlo.

### Cambiar la llave

Cuando alguien que la conocía se va, o si pudo verla otra persona. Crear otra con `python -c "import secrets; print('tablero1_' + secrets.token_urlsafe(32))"`, guardarla, y poner en el
secreto **la nueva, un espacio y la anterior**. Después de publicar, *Comprobar la copia y cifrar* pasa lo guardado a la nueva. Entonces se quita la anterior del secreto, pero se conserva
en el gestor mientras haya respaldos de antes. Las publicaciones anteriores del sitio recuerdan el secreto de su día: se borran en *Deployments*.

### Volver a una versión del sitio sin cifrado

Esa versión no sabe leer lo cifrado, y la base no le deja guardar indicadores. Volver solo a una versión que tenga `functions/_lib/tablero-cifrado.js`.

## Cómo está hecho

- `functions/_lib/tablero-cifrado.js` cifra y abre; `tablero-cifrado-admin.js` cifra lo que ya estaba; `public/admin/tablero-llave.js` crea la llave y calcula su huella.
- `cuerpo` queda como `{"cif":1,"k":huella,"n":número de un solo uso,"c":cifrado}`. Sigue siendo JSON porque otras consultas leen dentro de esa columna.
- La parte, el tipo, el identificador, la revisión, la hora y la cuenta van atados al valor (datos autenticados de GCM).
- Se rellena de a 256 bytes: el largo no dice la cifra. Un comentario largo sí se nota.
- El número de un solo uso es al azar, de 96 bits. El límite es 2^32 valores por llave ([SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final), 8.3).
- `registros` no admite cambios. Cifrar lo guardado es la única excepción: en una transacción se quita el disparador, se cambian las filas y se repone.
