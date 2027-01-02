# Las imágenes de radar en Google Drive

La computadora que baja las imágenes de radar del SENAMHI las guarda en su disco, con un tope de 5 GB: al llegar borra las más viejas, aunque no haya otra copia
([cómo se guardan](servidor-peru.md#radar-del-senamhi-aparte-del-recolector)). Con esto puesto pasan solas a una carpeta de Google Drive, y de la computadora se borran recién
cuando Drive confirma que las tiene enteras. De ahí las puede leer GitHub.

```
SENAMHI ─► computadora (2 días de originales) ─► paquetes de 6 horas ─► Google Drive ─► GitHub, solo a pedido
                                                 se borran aquí cuando    «Observatorio ENSO»   radar-desde-drive.yml
                                                 Drive dice su huella     radar/PIU/2026/12/…   imprime cuentas, no imágenes
```

## Ponerlo

En macOS, con una copia nueva del repositorio, desde `python/tools`:

| Para | Escribir |
|---|---|
| 1. Actualizar el programa | `python3 radar_senamhi.py --instalar` |
| 2. Ponerlo, paso a paso (unos 5 minutos) | `python3 radar_senamhi.py --drive` |
| 3. A los 15 minutos, ver cómo va | `python3 radar_senamhi.py --estado` |
| Dejarlo (lo que está en Drive sigue ahí, y `--sacar` lo encuentra) | `python3 radar_senamhi.py --drive no` |
| Que GitHub pueda leerlas (opcional) | `python3 radar_senamhi.py --drive github` |

El paso 2 abre script.google.com y va dejando en el portapapeles lo que hay que pegar. Nada cambia hasta que una prueba sube un archivo de una línea, Drive dice su
huella y vuelve a bajar igual. Google pide un permiso, «ver, editar, crear y borrar solo los archivos que usas con esta aplicación»: la puerta no puede ver
el resto de tu Drive. También pide conectarse a un servicio externo, que es el propio Drive.

La carpeta se puede mover, renombrar y mirar. Los paquetes son `.xz` de seis horas: `--sacar PIU 2026-12-22` los trae y deja las imágenes como PNG.

## Cómo funciona

- **La puerta** (`python/tools/drive_puerta.js`) es un programa de Apps Script en la cuenta de la persona. Crea las carpetas, guarda, dice qué hay y con qué huella, y
  devuelve un archivo. No sabe borrar ni reemplazar: si con ese nombre hay otro distinto, se niega, y el nuevo termina en `-2`.
- **Las claves** son dos, al azar, de 256 bits: una sube y lee, la otra solo lee. Están en el llavero de macOS; la puerta lleva solo sus huellas. No pasan por
  la pantalla, el registro ni el repositorio.
- **Borrar de la computadora.** Una vuelta sube. En otra, minutos después, se le pregunta a Drive qué tiene, y se borra solo si la huella SHA-256 que calculó Google
  es la del paquete. Si un día deja de darla, se baja y se calcula aquí.
- **Con Drive parado no se borra nada,** tampoco al pasar los 5 GB. Lo que protege al disco entonces es el otro límite: con menos de 15 GB libres no se baja más.
- **Cuánto ocupa.** Unos 17 MB por día seco: cerca de 6 GB al año, y más con lluvia. Es una estimación. Deja de subir cuando en la cuenta quedan menos de 2 GB, porque
  Gmail usa el mismo espacio y con la cuenta llena deja de recibir correos. Una cuenta gratuita trae 15 GB para todo.

## Si algo falla

Se prueba de nuevo a los 5 minutos, 10, 20… hasta cada 6 horas. `--estado` le pregunta a Drive en ese momento y dice qué hacer. En la pantalla avisa una vez por semana:
enseguida si solo lo puede arreglar una persona, y si no, cuando lleva más de un día.

| Qué dice | Qué hacer |
|---|---|
| «no se pudo llegar a Google Drive», «un error suyo» | Nada: sigue solo |
| «pide iniciar sesión» | En script.google.com, Implementar (Deploy), Administrar implementaciones (Manage deployments): quién tiene acceso tiene que ser cualquiera, sin pedir cuenta de Google (Anyone). Sin la clave, la puerta no hace nada |
| «ya no existe o perdió su permiso», «no reconoce la clave», «es de otra versión» | `--drive` otra vez, **con la misma puerta**: una nueva no puede leer los archivos de la anterior |
| «la carpeta ya no está» | Restaurarla de la papelera de Drive (30 días). Si no se puede, `--drive` hace otra |
| «queda menos de 2 GB» | Liberar espacio, o volver al disco externo con `--disco` |
| «FALTA … paquetes que tendrían que estar en Google Drive» | Alguien los borró o los movió a la papelera: restaurarlos |

Si alguien tuvo acceso a la clave: en script.google.com, archivar la implementación corta la entrada en el momento. Después, borrar del llavero
`io.github.pillb.observatorio-enso.drive` (las dos) y `--drive` otra vez.

## De Drive a GitHub

`--drive github` abre la página de secretos del repositorio y deja en el portapapeles, uno por uno, la dirección y la clave **que solo lee**. Después, en GitHub: Actions,
`radar-desde-drive`, *Run workflow*. Trae los días pedidos, corre `tools/radar_examen.py` y deja el resultado en el resumen de la corrida. Las imágenes son del SENAMHI y el
repositorio es público, así que no se guardan como artefacto ni van a una rama.

En otra computadora, con esas dos variables en el entorno: `python3 python/tools/radar_drive.py CARPETA PIU 2026-12-01 2026-12-31`.

A Cloudflare no va nada de aquí: el tablero recibe el resultado ya calculado ([tormentas](tormentas.md#radar-a-2-horas-qué-se-dice-y-qué-no)), y ninguna pantalla usa las imágenes.

## Por qué así

Se midió un mes simulado, igual para todos: 360 paquetes, un día sin red, dos con la cuenta llena y 5 % de respuestas perdidas.

| Camino | Paquetes perdidos | Veces que hizo falta la persona | Por qué sí o no |
|---|---|---|---|
| La carpeta de Drive para computadoras, como si fuera un disco | 156 de 360 se borraron antes de subir | 0 | «Copiar y volver a leer» lee la copia que está en la misma Mac, no la de Google. Por eso `--disco` ahora se niega si la carpeta es de una nube |
| Iniciar sesión en Google desde el programa (también rclone) | 0 | 3 | Con una aplicación de prueba el permiso [vence a los 7 días](https://developers.google.com/identity/protocols/oauth2#expiration). Publicarla pide [un dominio propio verificado](https://support.google.com/cloud/answer/15549049) |
| Cuenta de servicio | Sin medir | — | [No tiene espacio ni puede ser dueña de archivos](https://developers.google.com/workspace/drive/api/guides/handle-errors) en un Drive personal |
| Cloudflare R2, Google Cloud Storage o una rama de GitHub | Sin medir | — | No es lo que se pidió. Los dos primeros piden otra cuenta con tarjeta, y el repositorio es público |
| **La puerta** | **0, y ninguno repetido** | **0** | Manda 1,33 bytes por cada byte, porque viaja en texto. En la simulación, 1,51 contando los reintentos |

## Qué baja esta computadora, y qué conviene pasar a Drive

| Programa | Cuándo | Qué queda en el disco | ¿A Drive? |
|---|---|---|---|
| Radar del SENAMHI (`radar_senamhi.py`) | Cada 5 minutos, unos 100 MB al día en seco; nunca más de 500 | Hasta 5 GB, y crece unos 17 MB por día seco | **Sí**: es lo único que se junta, y lo viejo se borraba sin otra copia |
| Tormentas (`tormentas_equipo.py`), de respaldo de Google Cloud | Cada 15 minutos, unos 330 MB al día | Unos 40 MB, y los días viejos hasta 500 MB | No: la copia principal está en Google Cloud. Con `--disco` pasan a un disco externo |
| Recolector de cada noche (`peru_collector.py`) | 21:00 | Nada: trabaja en una carpeta de paso, unos 0,5 GB mientras corre (estimado), y sube a `data-peru` | No: ya va directo a GitHub. Parte trae datos de personas, y por Drive sería una copia más |
| Defunciones del SINADEF, dentro del recolector | Con el recolector, unos 690 MB | Nada: se cuenta al pasar y no toca el disco | No, por lo mismo |
| Lista de precios del GLP, dentro del recolector ([cuánto baja](tablero/glp-senal.md#cuánto-baja-el-equipo-del-perú)) | Con el recolector; 300 MB por noche como mucho | Una memoria de 45 días, `.glp-memoria.json`, que se va reemplazando. La lista se cuenta al pasar | No: es por grifo, y solo suben cuentas |
| Cuenta de grifos de la noche (`collector_noche.py`) | 0:20, un Excel de unos 2 MB | Nada: carpeta de paso | No: el Excel trae RUC y direcciones |
| Radar a 2 horas (`radar_vivo.py`) | Cada 5 minutos | Nada: lee lo que bajó el primero | No baja nada |
| Precios de combustibles (`scripts/combustibles-precios.sh`) | A mano o programado, 2 MB | Nada: carpeta de paso | No: el Excel trae RUC y direcciones |
| Comandos sueltos que no están en este repositorio, como el de rutas alternas | A mano, una vez | El de rutas alternas, una carpeta y un `.zip` en `~/Downloads`, con archivos de hasta 60 MB: se pueden borrar después de mandarlos | No: no se repiten |
| Los programas y sus bibliotecas | Al instalar | Unos 300 MB, y registros de 90 días | No: son el programa |

En total, unos 6 GB como mucho. Lo que se gana no es tanto espacio como no perder lo viejo.
