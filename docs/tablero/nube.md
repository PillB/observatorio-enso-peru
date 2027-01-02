# Las lecturas de cada 15 minutos, en Google Cloud

**Estado: instalado el 1 de enero de 2027.** Si calla, las lecturas vuelven solas a GitHub, cada 75 a 90 minutos.

Todo lo de afuera del Tablero y «Alimentos» se leen a los minutos 13, 28, 43 y 58 de cada hora. Son los mismos lectores de siempre (`enso.tablero.externo` y
`tools.alimentos_refresca`): solo cambia la máquina que los corre. **Leer cada 15 minutos no hace más nuevo un dato**: hace que lo nuevo se vea a los pocos minutos de
publicado ([frescura](frescura.md)). Lo que se escribe a mano desde un PDF sigue a mano, y la prospectiva sigue con sus cuatro turnos.

**Por qué no en GitHub.** Sus [términos](https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features#actions) no admiten usar Actions como
servidor, y un uso así pone en riesgo la cuenta (T34). Además atrasa u omite los turnos.

## Quién lee cuándo

| Situación | Quién |
|---|---|
| Google al día | Google envía a la base del Tablero, con su propia clave |
| Google calla 45 minutos | GitHub lee y envía en su turno siguiente, como antes |
| Google al día, cada cinco horas y media | GitHub lee sin enviar: abre y cierra las incidencias de cada fuente, copia la memoria y prueba que el respaldo sirve |
| Más de la cuarta parte de las fuentes no le contesta a Google | Google no envía el Tablero, y a los 45 minutos lo cubre GitHub |
| Una fuente de «Alimentos» rechaza a Google | Google no envía «Alimentos», y lo cubre GitHub |

`/data/alimentos/` sirve lo de Google mientras tenga menos de 45 minutos. Si no, compara con la rama `data-alimentos` y sirve lo de quien revisó último, siempre los archivos de uno solo.

## Instalarlo

Lo hace quien tiene la facturación de Google, en [Cloud Shell](https://shell.cloud.google.com), con una línea. En lugar de `COMMIT` va el número entero del commit que se va a instalar: el
instalador corre con los permisos de quien lo pega, y así corre lo que se revisó y no lo último que haya entrado a `main`.

```bash
c=COMMIT; d=$(mktemp -d) && git clone -q --no-checkout --filter=tree:0 https://github.com/PillB/observatorio-enso-peru "$d" && git -C "$d" checkout -q "$c" && bash "$d/nube/tablero/instala.sh" --nuevo
```

1. Crea un proyecto propio, aparte del de las tormentas, con dos cuentas: una que lee y otra que solo puede encenderla.
2. Pone el aviso y el tope de gasto **antes** de correr nada.
3. Hace un **ensayo** de hasta 8 minutos: lee todo, no envía nada y dice qué instituciones no atienden a Google. Si no se pudo leer ni el Tablero ni «Alimentos», no enciende el reloj.
4. Enciende el reloj y muestra una clave, una sola vez. Va en Cloudflare, *Workers & Pages* → `enso-peru` → *Settings* → *Variables and Secrets* → *Production*, como **Secret**, con el
   nombre `TABLERO_NUBE_TOKEN`. Vale desde la publicación siguiente del sitio. Hasta entonces cada vuelta dice `No autorizado` y sigue GitHub.

**Ningún código nuevo corre sin aprobarlo.** Google corre el commit que se instaló, y sigue con ese aunque `main` cambie. Para pasar a otro, quien tiene la cuenta de Google pega esta
línea en Cloud Shell; el instalador la muestra al final, con el proyecto ya escrito:

```bash
gcloud run services update tablero --project=PROYECTO --region=us-east1 --update-env-vars=ENSO_APROBADO=COMMIT
```

1. **Antes,** mirar qué cambia en `https://github.com/PillB/observatorio-enso-peru/compare/ANTERIOR...COMMIT`, que el commit esté en `main` y que sus pruebas hayan pasado.
2. **Después,** la vuelta siguiente baja ese commit (8 MB, unos 3 segundos), lo corre, y el registro dice `programa …, aprobado`. Para volver atrás, la misma línea con el commit de antes.
3. **Si no se aprueba nada,** las lecturas siguen cada 15 minutos con el código de antes. Lo nuevo, como un lector corregido, espera.

Tiene que ser el número entero, de 40 letras y números: `main` o uno cortado no valen, porque pueden pasar a ser otro código. La línea no corre nada del repositorio.

| Protege de | No protege de |
|---|---|
| Que quien cambie `main`, o entre a la cuenta de GitHub, cambie lo que corre en Google o se lleve la clave | Que se apruebe un código malo sin mirarlo |
| Que corra otro código con el número del aprobado: `git` comprueba cada archivo | Quien entre a la cuenta de Google |
| Que un error recién unido a `main` llegue a estas lecturas | Las lecturas de GitHub y las páginas, que siguen lo que haya en `main` |

**Hay que volver a instalar** solo si cambian las bibliotecas (`python/requirements.txt`), el servidor que espera el pedido o el `Dockerfile`; lo primero lo dice el registro.

**Para volver a instalarlo,** o si algo falló a la mitad, la misma línea sin `--nuevo`. No pide nada, no borra nada y nunca crea otro proyecto: desde otra cuenta de
Google se detiene y lo dice.

```bash
c=COMMIT; d=$(mktemp -d) && git clone -q --no-checkout --filter=tree:0 https://github.com/PillB/observatorio-enso-peru "$d" && git -C "$d" checkout -q "$c" && bash "$d/nube/tablero/instala.sh"
```

`--estado` dice cómo le fue en las últimas vueltas, `--clave` hace otra clave y `--quitar` borra el proyecto; GitHub lo cubre solo.

**La clave** abre solo `externo`, `publico` y `alimentos`: no los hechos, ni lo interno, ni las tormentas. Está en Secret Manager y en Cloudflare, en ningún archivo.

## Lo que cuesta

Contra lo que Google da gratis cada mes por cuenta de facturación, con 2 976 vueltas (páginas de [Cloud Run](https://cloud.google.com/run/pricing) y
[Cloud Storage](https://cloud.google.com/storage/pricing) leídas el 31 de diciembre de 2026):

| | Usa | Gratis | Se paga |
|---|---|---|---|
| Procesador, un cuarto, con vueltas de 170 a 200 segundos | 126 000 a 149 000 segundos | 180 000 | 0 |
| Memoria, 512 MB | 253 000 a 298 000 GiB por segundo | 360 000 | 0 |
| Salida a internet, 1,4 MB por vuelta, con lo de las tormentas | 4,8 GB | 1 GB | Unos 0,45 dólares |
| Escrituras en el depósito, con las de las tormentas | 6 000 | 5 000 | Medio centavo |
| Reloj, clave y programa guardado, con lo de las tormentas | 2, 2 y 0,55 GB | 3, 6 y 0,5 GB | Medio centavo |

**Se espera medio dólar al mes.** Lo que no se sabe hasta que corra allá es cuánto dura una vuelta: en GitHub toma de 127 a 155 segundos. Hasta 240 segundos de promedio el procesador es gratis; con 313,
lo que tomó una primera lectura sin memoria, serían unos 1,5 dólares más. La página de precios da aparte lo gratis de los servicios, como este, y lo de los trabajos, como las tormentas, pero no
dice con esas palabras que se sumen. Si no se sumaran, serían hasta 4 dólares más.

Google avisa por correo desde el primer centavo. A los 10 dólares del mes (36 soles), a precio de lista y sin descontar lo gratis, detiene Cloud Run en ese proyecto hasta el mes siguiente; un mes normal son
menos de 5. Es un [tope que corta](https://docs.cloud.google.com/billing/docs/how-to/budgets-spend-caps), no solo un aviso, pero Google dice que no es inmediato, no dice cuánto tarda, y lo gastado mientras tanto se
paga: con una sola máquina encendida sin parar, unos 0,65 dólares por día de procesador y memoria. El tope mira solo Cloud Run; el depósito y el programa guardado quedan fuera. Si el aviso o el tope no se
pueden poner, el instalador no enciende nada. Cada línea del registro dice cuántos segundos tomó: con eso se corrige esta cuenta después del primer día.

## Si algo falla

Cada vuelta deja una línea en el registro, `INFO` o `ERROR`, con la causa. `--estado` las muestra. El vigilante (`tablero-vigila.cjs`) abre una incidencia si pasan 3 horas sin que llegue nada de nadie.

| Lo que dice | Qué pasó | Quién actúa |
|---|---|---|
| `no respondieron N de 46 fuentes. No se envía` | Las instituciones no atienden a Google, o la primera vuelta no alcanzó a leer todo | Nadie si es la primera: la siguiente tiene lo que esta guardó. Si sigue, mirar `faltan` |
| `alimentos: no se envía, lo lee GitHub` | Una fuente rechazó el pedido | El equipo: probar **una vez** desde el Perú con el mismo nombre; si también rechaza, parar |
| `el tablero no guardó …: HTTP 401` o `503` | Falta la clave en Cloudflare, o el sitio no se publicó desde que se puso | Quien instala |
| `con los lectores de la instalación: …` | No se pudo usar el código aprobado. Se leyó y se envió igual, con el del día en que se instaló | Nadie si es una vez. Si dice `instala.sh`, quien instala; si dice `no es un commit entero`, quien aprobó; si dice `no arranca`, el equipo |
| `esta vuelta no recuerda las anteriores` | El depósito no contesta. Se leyó y se envió igual | Nadie; si sigue, mirar los permisos |
| `el documento no cumple el contrato` | Un lector cambió algo | El equipo |
| `no terminó en N segundos`, `faltó memoria` | Un lector se trabó. El otro sigue | El equipo, si se repite |
| `la vuelta no terminó en 540 segundos` | Se trabó entera. La siguiente empieza de cero | El equipo, si se repite |

Los pedidos a las fuentes llevan el mismo nombre genérico que en GitHub (`enso/nombre.py`), sin datos de nadie.

## Archivos y pruebas

| Archivo | Qué hace |
|---|---|
| `python/tools/tablero_nube.py` | Una vuelta, el ensayo y el servidor que espera el pedido |
| `nube/tablero/instala.sh`, `nube/comun.sh` | La instalación; lo segundo lo comparte con las tormentas |
| `functions/_lib/tablero-ingesta.js`, `alimentos-datos.js` | Recibir y servir |
| `.github/scripts/tablero-turno.cjs` | Cuándo cubre GitHub |

    cd python && python -m pytest tests/test_tablero_nube.py tests/test_tablero_instala_nube.py
    node --test python/tests/js/tablero-turno.test.mjs python/tests/js/alimentos-datos.test.mjs
    bash nube/tablero/prueba.sh   # el contenedor entero, con docker y las fuentes de verdad
